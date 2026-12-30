"""Only synthetic SQLite fixtures; no production files, Docker or provider calls."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('govinfo_export', ROOT / 'scripts/diagnostics/finance-govinfo-native-export.py')
exporter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(exporter)


class NativeExportTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.root.chmod(0o700)
        self.path = self.root / 'fixture.db'
        self.writer = sqlite3.connect(self.path)
        self.writer.execute('PRAGMA journal_mode=WAL')
        self.writer.execute('CREATE TABLE finance_schema_migrations(version INTEGER PRIMARY KEY)')
        self.writer.execute('INSERT INTO finance_schema_migrations VALUES(99)')
        for table, columns in exporter.COLUMNS.items():
            definition = ','.join('"' + name + '" TEXT' for name in columns)
            keys = ','.join(exporter.KEYS[table])
            self.writer.execute('CREATE TABLE ' + table + '(' + definition + ',PRIMARY KEY(' + keys + '))')
        for pack, revision, count, artifact in exporter.PACKS:
            acquired = '2026-12-29T04:30:01.1234567+00:00'
            candidate = ('bls-govinfo-candidate-' + artifact[:16], exporter.PROVIDER,
                         'https://www.govinfo.gov/app/details/example', pack + '.json', 'sha256:' + artifact,
                         acquired, 'PublicDomainGovernmentTables', 'https://www.govinfo.gov/about/policies',
                         '["CPIAUCSL","UNRATE"]', 'sha256:schema', 'PASS', 'PROMOTED', revision)
            self.writer.execute('INSERT INTO macro_candidates VALUES(' + ','.join('?' for _ in candidate) + ')', candidate)
            normalized = 'sha256:' + revision[12:] + '0' * 48
            self.writer.execute('INSERT INTO macro_revisions VALUES(?,?,?,?,?,?)',
                                (revision, exporter.PROVIDER, normalized, '2026-12-29T04:30:02+00:00',
                                 exporter.EVIDENCE, 'PASS'))
            for index in range(count):
                row = (revision, 'CPIAUCSL' if index % 2 else 'UNRATE', f'2015-{index:04}', None if index == 0 else str(index),
                       '2015-03-01T00:00:00Z', acquired, '2015-01-01', '2015-12-31',
                       'sha256:' + artifact, exporter.EVIDENCE, exporter.PROVIDER, 'Us', 'Percent', 'Monthly', None, None)
                self.writer.execute('INSERT INTO macro_observations VALUES(' + ','.join('?' for _ in row) + ')', row)
        self.writer.execute('CREATE TABLE prohibited(secret TEXT)')
        self.writer.execute("INSERT INTO prohibited VALUES('must not export')")
        self.writer.commit()

    def tearDown(self):
        self.writer.close()
        self.temporary.cleanup()

    def read(self, **kwargs):
        return json.loads(exporter.export_bytes(self.path, **kwargs))

    def test_exact_seven_native_metadata_including_legitimate_q1_and_nulls(self):
        data = self.read()
        self.assertTrue(data['complete'])
        self.assertFalse(data['qualifiedCopyCompared'])
        self.assertEqual([7, 7, 1118], [table['rowCount'] for table in data['tables']])
        observations = data['tables'][2]
        q1 = [row for row in observations['rows'] if row[0] == ['text', 'bls-govinfo-170137cc481dd9ab']]
        self.assertEqual(78, len(q1))
        self.assertEqual(['text', '2026-12-29T04:30:01.1234567+00:00'], q1[0][5])
        self.assertIn(['null'], q1[0])
        self.assertNotIn('must not export', json.dumps(data))
        self.assertNotEqual(data['packs'][0]['rawArtifactSha256'], data['tables'][1]['rows'][0][2][1])

    def test_scoped_identity_matches_accepted_native_table_coding(self):
        spec = importlib.util.spec_from_file_location('accepted_reader', ROOT / 'scripts/diagnostics/finance-runtime-readonly.py')
        accepted = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(accepted)
        data = self.read()
        connection = sqlite3.connect(self.path.as_uri() + '?mode=ro', uri=True)
        try:
            connection.execute('PRAGMA query_only=ON')
            connection.execute('BEGIN')
            for table in data['tables']:
                self.assertEqual(accepted.table_identity(connection, table['table'])['sha256'], table['sha256'])
        finally:
            connection.close()

    def test_missing_table_blocks(self):
        self.writer.execute('DROP TABLE macro_candidates')
        self.writer.commit()
        with self.assertRaises((ValueError, sqlite3.DatabaseError)):
            self.read()

    def test_raw_artifact_pins_are_complete_sha256(self):
        self.assertEqual(7, len(set(pack[1] for pack in exporter.PACKS)))
        for pack in exporter.PACKS:
            self.assertRegex(pack[3], r'^[a-f0-9]{64}$')

    def test_committed_wal_is_visible_and_database_and_wal_not_written(self):
        before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.path, Path(str(self.path) + '-wal'))}
        self.assertEqual(1118, self.read()['tables'][2]['rowCount'])
        after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.path, Path(str(self.path) + '-wal'))}
        self.assertEqual(before, after)

    def test_single_snapshot_survives_concurrent_later_commit(self):
        original = exporter.rows_for
        committed = []
        def interleaved(connection, table, column, values, budget):
            result = original(connection, table, column, values, budget)
            if not committed:
                self.writer.execute("UPDATE macro_observations SET value='later-value'")
                self.writer.commit()
                committed.append(True)
            return result
        with mock.patch.object(exporter, 'rows_for', side_effect=interleaved):
            data = self.read()
        self.assertNotIn('later-value', json.dumps(data))
        self.assertIn('later-value', json.dumps(self.read()))

    def test_extra_held_rows_outside_selected_revisions_are_excluded(self):
        row = list(self.writer.execute('SELECT * FROM macro_observations LIMIT 1').fetchone())
        row[0] = 'held-fred-or-google'
        row[10] = 'FRED'
        self.writer.execute('INSERT INTO macro_observations VALUES(' + ','.join('?' for _ in row) + ')', row)
        self.writer.commit()
        self.assertNotIn('held-fred-or-google', json.dumps(self.read()))

    def test_wrong_linked_candidate_blocks(self):
        self.writer.execute("UPDATE macro_candidates SET candidate_id='unapproved' WHERE canonical_revision_id=?", (exporter.PACKS[0][1],))
        self.writer.commit()
        with self.assertRaises(ValueError):
            self.read()

    def test_missing_revision_blocks(self):
        self.writer.execute('DELETE FROM macro_revisions WHERE revision_id=?', (exporter.PACKS[0][1],))
        self.writer.commit()
        with self.assertRaises(ValueError):
            self.read()

    def test_wrong_provider_or_passivity_blocks(self):
        self.writer.execute("UPDATE macro_candidates SET promotion_decision='HELD'")
        self.writer.commit()
        with self.assertRaises(ValueError):
            self.read()

    def test_new_column_or_missing_table_blocks(self):
        self.writer.execute('ALTER TABLE macro_candidates ADD COLUMN surprise TEXT')
        self.writer.commit()
        with self.assertRaises(ValueError):
            self.read()

    def test_schema_version_mismatch_blocks(self):
        self.writer.execute('UPDATE finance_schema_migrations SET version=100')
        self.writer.commit()
        with self.assertRaises(ValueError):
            self.read()

    def test_byte_and_time_budget_block_without_output(self):
        with self.assertRaises(ValueError):
            self.read(byte_limit=100)
        with self.assertRaises((ValueError, sqlite3.DatabaseError)):
            self.read(seconds=0.000000001)
        self.assertEqual([], list(self.root.glob('export*')))

    def test_symlink_database_blocks(self):
        link = self.root / 'link.db'
        link.symlink_to(self.path)
        with self.assertRaises(ValueError):
            exporter.export_bytes(link)

    def test_authorizer_denies_attach_write_checkpoint_and_other_tables(self):
        connection = sqlite3.connect(self.path.as_uri() + '?mode=ro', uri=True)
        try:
            connection.set_authorizer(exporter.authorize)
            for sql in ("SELECT * FROM prohibited", "ATTACH ':memory:' AS other",
                        "UPDATE macro_candidates SET provider='bad'", "PRAGMA wal_checkpoint",
                        "PRAGMA journal_mode=DELETE"):
                with self.subTest(sql=sql), self.assertRaises(sqlite3.DatabaseError):
                    connection.execute(sql).fetchall()
        finally:
            connection.close()

    def test_exclusive_private_complete_publication(self):
        body = exporter.export_bytes(self.path)
        output = self.root / 'export.json'
        exporter.save_exclusive(output, body)
        self.assertEqual(body, output.read_bytes())
        self.assertEqual(0o600, output.stat().st_mode & 0o777)
        with self.assertRaises(FileExistsError):
            exporter.save_exclusive(output, body)
        self.assertEqual([], list(self.root.glob('.govinfo-incomplete-*')))

    def test_nonprivate_output_directory_and_existing_symlink_block(self):
        body = exporter.export_bytes(self.path)
        self.root.chmod(0o755)
        with self.assertRaises(ValueError):
            exporter.save_exclusive(self.root / 'export.json', body)
        self.root.chmod(0o700)
        link = self.root / 'export.json'
        link.symlink_to(self.path)
        with self.assertRaises(FileExistsError):
            exporter.save_exclusive(link, body)

    def test_missing_or_symlinked_wal_sidecar_blocks_before_sqlite_open(self):
        sidecar = Path(str(self.path) + '-shm')
        moved = self.root / 'saved-shm'
        sidecar.rename(moved)
        try:
            with mock.patch.object(exporter.sqlite3, 'connect') as connect:
                with self.assertRaises(ValueError):
                    self.read()
                connect.assert_not_called()
            self.assertFalse(sidecar.exists())
            sidecar.symlink_to(moved)
            with mock.patch.object(exporter.sqlite3, 'connect') as connect:
                with self.assertRaises(ValueError):
                    self.read()
                connect.assert_not_called()
            sidecar.unlink()
        finally:
            moved.rename(sidecar)

    def test_stdout_cli_emits_only_bounded_package_without_output_file(self):
        result = subprocess.run([sys.executable, '-I', '-B', str(ROOT / 'scripts/diagnostics/finance-govinfo-native-export.py'),
                                 '--database', str(self.path), '--stdout'], check=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        self.assertLessEqual(len(result.stdout), exporter.MAX_BYTES)
        self.assertEqual(exporter.export_bytes(self.path), result.stdout)
        self.assertEqual(b'', result.stderr)
        self.assertEqual([], list(self.root.glob('export*')))

    def test_native_cell_coding_retains_all_sqlite_types(self):
        self.assertEqual([['null'], ['integer', '42'], ['real', (1.25).hex()], ['text', 'å'], ['blob', '00ff']],
                         [exporter.typed(value) for value in (None, 42, 1.25, 'å', bytes((0, 255)))])


if __name__ == '__main__':
    unittest.main()
