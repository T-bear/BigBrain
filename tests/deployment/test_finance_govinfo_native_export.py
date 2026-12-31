"""Only synthetic SQLite fixtures; no production files, Docker or provider calls."""
import datetime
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


def native_fixture_rows(pack, revision, artifact, acquired):
    # Mirror accepted GovInfoMacroArchive.Parse against the exact repository
    # artifact. The former synthetic fixture incorrectly put the whole-pack SHA
    # into every observation; native Parse uses each release's artifactSha256.
    path = ROOT / 'tests/BigBrain.Api.Tests/Fixtures' / ('govinfo-bls-' + pack + '.json')
    body = path.read_bytes()
    if hashlib.sha256(body).hexdigest() != artifact:
        raise AssertionError('AcceptedGovInfoFixtureChanged')
    releases = json.loads(body)['releases']
    rows = []
    for index, release in enumerate(releases):
        boundary = datetime.datetime.fromisoformat(release['conservativeAsOfBoundaryUtc'])
        if boundary.utcoffset() != datetime.timedelta(0) or boundary.microsecond != 0:
            raise AssertionError('AcceptedGovInfoBoundaryChanged')
        known = boundary.strftime('%Y-%m-%dT%H:%M:%S') + '.0000000+00:00'
        start = boundary.date().isoformat()
        end = '9999-12-31' if index + 1 == len(releases) else releases[index + 1]['archiveRecordedDate']
        for field, series, unit in (('cpiAllItemsSeasonallyAdjusted', 'CPIAUCSL', 'Index 1982-1984=100'),
                                    ('unemploymentRateSeasonallyAdjusted', 'UNRATE', 'Percent')):
            for period, value in release[field].items():
                rows.append((revision, series, period, value, known, acquired, start, end,
                             'sha256:' + release['artifactSha256'], exporter.EVIDENCE,
                             exporter.PROVIDER, 'Us', unit, 'Monthly', None, None))
    return rows


def fixture_normalized_hash(rows):
    # Exact invariant DateOnly/decimal/DateTimeOffset:O shape of the accepted
    # HashWithFormat producer for these pinned fixtures, not a culture parser.
    def date(value):
        return datetime.date.fromisoformat(value).strftime('%m/%d/%Y')
    lines = [f'{row[1]}|{date(row[2])}|{row[3]}|{row[4]}|{date(row[6])}|{date(row[7])}|{row[8]}'
             for row in sorted(rows, key=lambda row: (row[1], row[2], row[4]))]
    return 'sha256:' + hashlib.sha256('\n'.join(lines).encode()).hexdigest()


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
            rows = native_fixture_rows(pack, revision, artifact, acquired)
            self.assertEqual(count, len(rows))
            source = json.loads((ROOT / 'tests/BigBrain.Api.Tests/Fixtures' / ('govinfo-bls-' + pack + '.json')).read_bytes())
            source_url = ';'.join('https://www.govinfo.gov/app/details/' + release['issue'] for release in source['releases'])
            stem = 'govinfo-bls-' + pack
            schema_hash = 'sha256:' + hashlib.sha256((exporter.PROVIDER + '|' + stem + '|v1').encode()).hexdigest()
            candidate = ('bls-govinfo-candidate-' + artifact[:16], exporter.PROVIDER,
                         source_url, stem + '.json', 'sha256:' + artifact,
                         acquired, 'PublicDomainGovernmentTables', 'https://www.govinfo.gov/about/policies',
                         '["CPIAUCSL","UNRATE"]', schema_hash, 'PASS', 'PROMOTED', revision)
            self.writer.execute('INSERT INTO macro_candidates VALUES(' + ','.join('?' for _ in candidate) + ')', candidate)
            normalized = fixture_normalized_hash(rows)
            self.assertEqual(revision, 'bls-govinfo-' + normalized[7:23])
            self.writer.execute('INSERT INTO macro_revisions VALUES(?,?,?,?,?,?)',
                                (revision, exporter.PROVIDER, normalized, '2026-12-29T04:30:02+00:00',
                                 exporter.EVIDENCE, 'PASS'))
            for row in rows:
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

    def test_release_pins_are_derived_from_exact_accepted_native_artifacts(self):
        for pack, revision, count, artifact in exporter.PACKS:
            rows = native_fixture_rows(pack, revision, artifact, '2026-12-29T04:30:01.1234567+00:00')
            grouped = {}
            for row in rows:
                key = (row[4], row[8], row[6], row[7])
                grouped[key] = grouped.get(key, 0) + 1
            self.assertEqual(exporter.RELEASES[pack], tuple((*key, count) for key, count in grouped.items()))
            self.assertEqual(count, sum(grouped.values()))
            self.assertTrue(all(row[8] != 'sha256:' + artifact for row in rows))
            self.assertEqual(revision, 'bls-govinfo-' + fixture_normalized_hash(rows)[7:23])

    def test_whole_pack_hash_cannot_replace_native_per_release_hash(self):
        _, revision, _, artifact = exporter.PACKS[0]
        self.writer.execute('UPDATE macro_observations SET artifact_hash=? WHERE revision_id=?',
                            ('sha256:' + artifact, revision))
        self.writer.commit()
        with self.assertRaises(ValueError):
            self.read()

    def test_known_other_release_hash_at_wrong_boundary_is_rejected(self):
        pack, revision, _, _ = exporter.PACKS[0]
        first, second = exporter.RELEASES[pack][:2]
        self.writer.execute('UPDATE macro_observations SET artifact_hash=? WHERE revision_id=? AND knowledge_time_utc=?',
                            (second[1], revision, first[0]))
        self.writer.commit()
        with self.assertRaises(ValueError):
            self.read()

    def test_unknown_release_hash_is_rejected(self):
        self.writer.execute('UPDATE macro_observations SET artifact_hash=? WHERE revision_id=?',
                            ('sha256:' + '0' * 64, exporter.PACKS[0][1]))
        self.writer.commit()
        with self.assertRaises(ValueError):
            self.read()

    def test_per_release_realtime_interval_drift_is_rejected(self):
        self.writer.execute('UPDATE macro_observations SET realtime_end=? WHERE revision_id=?',
                            ('2000-01-01', exporter.PACKS[0][1]))
        self.writer.commit()
        with self.assertRaises(ValueError):
            self.read()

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
