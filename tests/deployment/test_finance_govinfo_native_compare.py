"""Native all-field comparison on closed tiny fixtures; no production access."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import unittest

import test_finance_govinfo_native_export as fixtures

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('govinfo_compare',
    ROOT / 'scripts/diagnostics/finance-govinfo-native-compare.py')
compare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compare)


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.NativeExportTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.body = fixtures.exporter.export_bytes(self.fixture.path)
        self.digest = hashlib.sha256(self.body).hexdigest()

    def seal(self):
        self.fixture.writer.close()
        self.fixture.path.chmod(0o600)
        self.assertFalse(Path(str(self.fixture.path) + '-wal').exists())
        return self.fixture.path

    def test_exact_native_fields_match_without_modifying_closed_copy(self):
        path = self.seal()
        before = path.read_bytes()
        result = compare.compare(path, self.body, self.digest)
        self.assertTrue(result['comparisonComplete'])
        self.assertTrue(result['nativeMetadataMatch'])
        self.assertFalse(result['finalProductionReconciliation'])
        self.assertEqual([7, 7, 1118], [t['actualRows'] for t in result['tables']])
        self.assertEqual(before, path.read_bytes())
        self.assertFalse(Path(str(path) + '-wal').exists())
        self.assertFalse(Path(str(path) + '-shm').exists())

    def test_legitimate_q1_missing_is_a_measured_difference(self):
        revision = 'bls-govinfo-170137cc481dd9ab'
        self.fixture.writer.execute('DELETE FROM macro_candidates WHERE canonical_revision_id=?', (revision,))
        self.fixture.writer.execute('DELETE FROM macro_revisions WHERE revision_id=?', (revision,))
        self.fixture.writer.execute('DELETE FROM macro_observations WHERE revision_id=?', (revision,))
        self.fixture.writer.commit()
        result = compare.compare(self.seal(), self.body, self.digest)
        self.assertTrue(result['comparisonComplete'])
        self.assertFalse(result['nativeMetadataMatch'])
        self.assertEqual([1, 1, 78], [t['missingRows'] for t in result['tables']])

    def test_equal_counts_and_import_hash_do_not_hide_acquired_metadata_difference(self):
        self.fixture.writer.execute("UPDATE macro_candidates SET acquired_utc='old-fixture-time'")
        self.fixture.writer.execute("UPDATE macro_observations SET acquired_utc='old-fixture-time'")
        self.fixture.writer.commit()
        result = compare.compare(self.seal(), self.body, self.digest)
        self.assertFalse(result['nativeMetadataMatch'])
        self.assertEqual([7, 0, 1118], [t['mismatchedFields'] for t in result['tables']])
        self.assertEqual([0, 0, 0], [t['missingRows'] for t in result['tables']])

    def test_nullable_provenance_fields_are_compared(self):
        self.fixture.writer.execute("UPDATE macro_observations SET quote_currency='SEK'")
        self.fixture.writer.commit()
        result = compare.compare(self.seal(), self.body, self.digest)
        self.assertEqual(1118, result['tables'][2]['mismatchedFields'])

    def test_active_wal_copy_is_rejected_before_connection(self):
        with self.assertRaises(ValueError):
            compare.compare(self.fixture.path, self.body, self.digest)

    def test_changed_package_or_table_identity_cannot_pass(self):
        path = self.seal()
        with self.assertRaises(ValueError):
            compare.compare(path, self.body, '0' * 64)
        data = json.loads(self.body)
        data['tables'][0]['rows'][0][5] = ['text', 'changed']
        changed = fixtures.exporter.encoded(data)
        with self.assertRaises(ValueError):
            compare.compare(path, changed, hashlib.sha256(changed).hexdigest())

    def test_changed_layout_or_schema_is_incomplete_not_match(self):
        self.fixture.writer.execute('ALTER TABLE macro_candidates ADD COLUMN surprise TEXT')
        self.fixture.writer.commit()
        with self.assertRaises(ValueError):
            compare.compare(self.seal(), self.body, self.digest)

    def test_symlink_copy_is_rejected(self):
        path = self.seal()
        link = path.with_name('alias.db')
        link.symlink_to(path)
        with self.assertRaises(ValueError):
            compare.compare(link, self.body, self.digest)

    def test_private_package_is_required(self):
        path = self.fixture.root / 'native.json'
        path.write_bytes(self.body)
        path.chmod(0o644)
        with self.assertRaises(ValueError):
            compare.private_file(path, fixtures.exporter.MAX_BYTES)
        path.chmod(0o600)
        self.assertEqual(len(self.body), compare.private_file(path).st_size)


if __name__ == '__main__':
    unittest.main()
