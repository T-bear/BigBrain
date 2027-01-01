"""Small isolated fixtures only: no 51-GB copy, Docker, root or production."""
from contextlib import ExitStack
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


builder = module('qualified_builder', ROOT / 'scripts/diagnostics/finance-govinfo-qualified-working-copy.py')
fixture = module('transport_fixture', ROOT / 'tests/deployment/test_finance_govinfo_readonly_transport.py')


class QualifiedWorkingCopyTests(unittest.TestCase):
    def setUp(self):
        self.base = fixture.ReadonlyTransportTests()
        self.base.setUp()
        self.base.run_transport()
        self.source = self.base.fixture.root / 'small-sealed.db'
        connection = sqlite3.connect(self.source)
        self.base.fixture.writer.backup(connection)
        for table in builder.native.COLUMNS:
            connection.execute('DELETE FROM ' + table)
        connection.execute('CREATE TABLE preserved(id INTEGER PRIMARY KEY AUTOINCREMENT, value TEXT)')
        connection.executemany('INSERT INTO preserved(value) VALUES(?)', [('keep',), ('removed-last-id',)])
        connection.execute('DELETE FROM preserved WHERE id=2')
        connection.commit()
        connection.close()
        self.source.chmod(0o400)
        self.destination = self.base.fixture.root / 'working-copy'
        self.destination.mkdir(mode=0o700)
        self.package = self.base.folder / 'native-package.json'
        self.receipt = self.base.folder / 'receipt.json'
        self.old_bytes = self.source.read_bytes()

    def tearDown(self):
        self.base.tearDown()

    def run_builder(self, **overrides):
        values = {'SOURCE': self.source, 'BASE_BYTES': self.source.stat().st_size,
                  'BASE_SHA': hashlib.sha256(self.source.read_bytes()).hexdigest(),
                  'PACKAGE': self.package, 'RECEIPT': self.receipt,
                  'PACKAGE_SHA': hashlib.sha256(self.package.read_bytes()).hexdigest(),
                  'RECEIPT_SHA': hashlib.sha256(self.receipt.read_bytes()).hexdigest()}
        values.update(overrides)
        with ExitStack() as stack:
            for name, value in values.items():
                stack.enter_context(mock.patch.object(builder, name, value))
            return builder.run(self.destination)

    def test_exact_1132_inserts_preserve_source_other_data_schema_and_actual_sequence(self):
        result = self.run_builder()
        self.assertEqual('COMPLETE', result['status'])
        self.assertEqual(1132, result['logicalInsertedRows'])
        self.assertFalse(result['releaseAuthority'])
        self.assertEqual(self.old_bytes, self.source.read_bytes())
        target = self.destination / builder.FILENAME
        with sqlite3.connect(target.as_uri() + '?mode=ro&immutable=1', uri=True) as connection:
            self.assertEqual([7, 7, 1118], [connection.execute('SELECT COUNT(*) FROM ' + table).fetchone()[0]
                                           for table in builder.native.COLUMNS])
            self.assertEqual([(1, 'keep')], connection.execute('SELECT * FROM preserved').fetchall())
            self.assertEqual([('preserved', 2)], connection.execute('SELECT * FROM sqlite_sequence').fetchall())
            self.assertEqual([('must not export',)], connection.execute('SELECT * FROM prohibited').fetchall())
        complete = json.loads((self.destination / 'complete.json').read_bytes())
        self.assertTrue(complete['schemaHistoryAndSequencePreserved'])
        self.assertTrue(complete['nativeComparison']['nativeMetadataMatch'])
        self.assertEqual(result['workingCopySha256'], hashlib.sha256(target.read_bytes()).hexdigest())
        self.assertFalse(complete['finalProductionReconciliation'])
        for suffix in ('-wal', '-shm', '-journal'):
            self.assertFalse(Path(str(target) + suffix).exists())

    def test_capacity_is_checked_before_copy_from_current_observation(self):
        with mock.patch.object(builder.shutil, 'disk_usage', return_value=shutil._ntuple_diskusage(100, 99, 1)):
            with mock.patch.object(builder, 'copy_base') as copy:
                with self.assertRaises(ValueError):
                    self.run_builder()
                copy.assert_not_called()
        self.assertEqual([], list(self.destination.iterdir()))

    def test_wrong_base_pin_retains_incomplete_copy_and_original_bytes(self):
        with self.assertRaises(ValueError):
            self.run_builder(BASE_SHA='0' * 64)
        self.assertTrue((self.destination / 'intent.json').exists())
        self.assertTrue((self.destination / builder.FILENAME).exists())
        self.assertFalse((self.destination / 'complete.json').exists())
        self.assertEqual(self.old_bytes, self.source.read_bytes())

    def test_stale_source_identity_aborts_before_sql_inserts(self):
        original = builder.copy_base
        def changed_after_copy(target, before):
            original(target, before)
            info = self.source.stat()
            os.utime(self.source, ns=(info.st_atime_ns, info.st_mtime_ns + 1_000_000))
        with mock.patch.object(builder, 'copy_base', side_effect=changed_after_copy):
            with mock.patch.object(builder, 'insert_native') as insert:
                with self.assertRaises(ValueError):
                    self.run_builder()
                insert.assert_not_called()
        self.assertFalse((self.destination / 'complete.json').exists())
        self.assertEqual(self.old_bytes, self.source.read_bytes())

    def test_any_present_native_revision_blocks_without_replacing(self):
        self.source.chmod(0o600)
        with sqlite3.connect(self.source) as connection:
            connection.execute('INSERT INTO macro_revisions VALUES(?,?,?,?,?,?)',
                               (builder.native.PACKS[0][1], 'BLS-GOVINFO', 'old', 'old', 'PointInTimeCausal', 'PASS'))
        self.source.chmod(0o400)
        before = self.source.read_bytes()
        with self.assertRaises(ValueError):
            self.run_builder()
        self.assertEqual(before, self.source.read_bytes())
        self.assertFalse((self.destination / 'complete.json').exists())

    def test_candidate_key_collision_with_null_revision_blocks_before_insert(self):
        self.source.chmod(0o600)
        data = json.loads(self.package.read_bytes())
        row = tuple(builder.decode(cell) for cell in data['tables'][0]['rows'][0])
        row = (*row[:-1], None)
        with sqlite3.connect(self.source) as connection:
            connection.execute('INSERT INTO macro_candidates VALUES(' + ','.join('?' for _ in row) + ')', row)
        self.source.chmod(0o400)
        with self.assertRaises(ValueError):
            self.run_builder()
        self.assertFalse((self.destination / 'complete.json').exists())

    def test_missing_or_unqualified_receipt_refuses_before_copy(self):
        data = json.loads(self.receipt.read_bytes())
        data['status'] = 'INCOMPLETE'
        self.receipt.write_text(json.dumps(data))
        with mock.patch.object(builder, 'copy_base') as copy:
            with self.assertRaises(ValueError):
                self.run_builder()
            copy.assert_not_called()
        self.assertEqual([], list(self.destination.iterdir()))

    def test_missing_receipt_refuses_before_copy(self):
        missing = self.receipt.with_name('missing-receipt.json')
        with mock.patch.object(builder, 'copy_base') as copy:
            with self.assertRaises(FileNotFoundError):
                self.run_builder(RECEIPT=missing)
            copy.assert_not_called()
        self.assertEqual([], list(self.destination.iterdir()))

    def test_wrong_package_hash_refuses_before_copy(self):
        with mock.patch.object(builder, 'copy_base') as copy:
            with self.assertRaises(ValueError):
                self.run_builder(PACKAGE_SHA='0' * 64)
            copy.assert_not_called()

    def test_noncanonical_typed_cell_cannot_be_inserted(self):
        for cell in (['integer', '01'], ['real', 'nan'], ['blob', 'FF'], ['null', 'extra']):
            with self.subTest(cell=cell), self.assertRaises(ValueError):
                builder.decode(cell)

    def test_restart_or_incomplete_directory_is_preserved_and_refused(self):
        (self.destination / 'intent.json').write_bytes(b'old incomplete intent')
        with mock.patch.object(builder, 'copy_base') as copy:
            with self.assertRaises(ValueError):
                self.run_builder()
            copy.assert_not_called()
        self.assertEqual(b'old incomplete intent', (self.destination / 'intent.json').read_bytes())

    def test_closed_comparison_failure_never_publishes_complete(self):
        with mock.patch.object(builder.comparison, 'compare', return_value={'comparisonComplete': True, 'nativeMetadataMatch': False}):
            with self.assertRaises(ValueError):
                self.run_builder()
        self.assertTrue((self.destination / builder.FILENAME).exists())
        self.assertFalse((self.destination / 'complete.json').exists())
        self.assertEqual(self.old_bytes, self.source.read_bytes())

    def test_authorizer_denies_other_writes_deletes_updates_ddl_and_attach(self):
        with sqlite3.connect(self.base.fixture.path) as connection:
            connection.set_authorizer(builder.authorize)
            for sql in ("UPDATE macro_candidates SET provider='wrong'", "DELETE FROM macro_observations",
                        "INSERT INTO prohibited VALUES('wrong')", "DROP TABLE macro_candidates",
                        "ATTACH ':memory:' AS other"):
                with self.subTest(sql=sql), self.assertRaises(sqlite3.DatabaseError):
                    connection.execute(sql)


if __name__ == '__main__':
    unittest.main()
