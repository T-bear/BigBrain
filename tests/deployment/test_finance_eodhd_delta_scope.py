"""Only small synthetic SQLite key/header fixtures; no production transport."""
import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('eodhd_scope', ROOT / 'scripts/diagnostics/finance-eodhd-delta-scope.py')
scope = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scope)
OLD = 'eodhd-' + '1' * 16
NEW = 'eodhd-' + '2' * 16


class EodhdScopeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary.name) / 'fixture.db'
        self.writer = sqlite3.connect(self.path)
        self.writer.execute('PRAGMA journal_mode=WAL')
        self.writer.execute('CREATE TABLE finance_schema_migrations(version INTEGER PRIMARY KEY)')
        self.writer.execute('INSERT INTO finance_schema_migrations VALUES(99)')
        for table, key in scope.PARENTS.items():
            columns = set(scope.STATES.get(table, ())) | set(scope.HEADERS.get(table, ())) | {key}
            integer = table in ('acquisitions', 'research_operational_incidents', 'research_operations')
            declaration = key + (' INTEGER PRIMARY KEY AUTOINCREMENT' if integer else ' TEXT PRIMARY KEY')
            declaration += ''.join(',' + column + ' TEXT' for column in sorted(columns - {key}))
            declaration += ',result_json TEXT'
            self.writer.execute('CREATE TABLE ' + table + '(' + declaration + ')')
        for table, key in scope.CHILDREN.items():
            extra = ',provider TEXT,product TEXT,instrument_id TEXT' if table == 'observations' else ''
            self.writer.execute('CREATE TABLE ' + table + '(' + key + ' TEXT,ordinal INTEGER,event_json TEXT'
                                + extra + ',PRIMARY KEY(' + key + ',ordinal))')
            if table == 'observations':
                self.writer.execute('CREATE INDEX ix_observations_source ON observations(provider,product,instrument_id,revision_id)')
        self.writer.execute('INSERT INTO revisions(revision_id) VALUES(?)', (OLD,))
        self.writer.execute("INSERT INTO feature_revisions(revision_id,source_revisions_json) VALUES('feature-old',?)", (json.dumps([OLD]),))
        self.writer.execute("INSERT INTO research_runs(run_id,state,idempotency_key) VALUES('research-old','Completed','schedule-old')")
        self.writer.execute("INSERT INTO acquisitions(provider_symbol,outcome) VALUES('SPY.US','success')")
        self.writer.execute('DELETE FROM acquisitions')
        self.writer.commit()
        self.baseline_connection = self.read_connection()
        self.baseline = scope.inventory(self.baseline_connection)
        self.baseline_connection.close()

    def tearDown(self):
        self.writer.close()
        self.temporary.cleanup()

    def read_connection(self):
        connection = sqlite3.connect(self.path.as_uri() + '?mode=ro', uri=True)
        connection.execute('PRAGMA query_only=ON')
        connection.execute('BEGIN')
        return connection

    def append_qualified(self):
        self.writer.execute('INSERT INTO revisions(revision_id) VALUES(?)', (NEW,))
        self.writer.execute("INSERT INTO feature_revisions(revision_id,source_revisions_json) VALUES('feature-new',?)", (json.dumps([OLD, NEW]),))
        self.writer.execute("INSERT INTO backtest_runs(run_id,market_revisions_json,feature_revision_id,result_json) VALUES('backtest-new',?,'feature-new',?)",
                            (json.dumps([NEW]), 'unread-old-or-new-body'))
        self.writer.execute("INSERT INTO robustness_evaluations(evaluation_id,market_revisions_json,feature_revision_id) VALUES('robust-new',?,'feature-new')",
                            (json.dumps([OLD, NEW]),))
        self.writer.commit()

    def capture(self):
        connection = self.read_connection()
        try:
            return scope.capture_scope(connection, self.baseline)
        finally:
            connection.close()

    def test_new_ids_and_eodhd_only_lineage_candidates_are_reported_without_body_reads(self):
        self.append_qualified()
        result = self.capture()
        self.assertEqual([NEW], result['scope']['newEodhdRevisionCandidates'])
        self.assertEqual(['feature-new'], result['scope']['eodhdOnlyScienceCandidates']['feature_revisions'])
        self.assertEqual(['backtest-new'], result['scope']['eodhdOnlyScienceCandidates']['backtest_runs'])
        self.assertEqual(['robust-new'], result['scope']['eodhdOnlyScienceCandidates']['robustness_evaluations'])
        self.assertFalse(result['scope']['childDataRowsRead'])
        self.assertFalse(result['scope']['fullNativeRowsExported'])
        self.assertFalse(result['scope']['researchDependencyClosureVerified'])
        self.assertEqual('PENDING', result['scope']['observationEntitlementRowCheck'])
        self.assertNotIn('unread-old-or-new-body', json.dumps(result))

    def test_original_large_event_body_column_is_denied_even_with_known_run_id(self):
        self.writer.execute("INSERT INTO backtest_events VALUES('old-run',1,'must-never-be-read')")
        self.writer.commit()
        connection = self.read_connection()
        try:
            scope.capture_scope(connection, self.baseline)
            with self.assertRaises(sqlite3.DatabaseError):
                connection.execute("SELECT event_json FROM backtest_events WHERE run_id='old-run'").fetchall()
            with self.assertRaises(sqlite3.DatabaseError):
                connection.execute('SELECT result_json FROM backtest_runs').fetchall()
        finally:
            connection.close()

    def test_held_or_mixed_lineage_is_not_selected(self):
        self.append_qualified()
        self.writer.execute("INSERT INTO revisions(revision_id) VALUES('google-held')")
        self.writer.execute("INSERT INTO backtest_runs(run_id,market_revisions_json,feature_revision_id) VALUES('held',?,'feature-old')",
                            (json.dumps(['google-held']),))
        self.writer.execute("INSERT INTO backtest_runs(run_id,market_revisions_json,feature_revision_id) VALUES('mixed',?,'feature-old')",
                            (json.dumps([NEW, 'google-held']),))
        self.writer.commit()
        result = self.capture()['scope']
        self.assertEqual(['held'], result['nonEodhdScienceExcluded']['backtest_runs'])
        self.assertEqual(['mixed'], result['mixedScienceRejected']['backtest_runs'])
        self.assertEqual(['backtest-new'], result['eodhdOnlyScienceCandidates']['backtest_runs'])

    def test_missing_feature_dependency_is_explicitly_unresolved(self):
        self.append_qualified()
        self.writer.execute("UPDATE backtest_runs SET feature_revision_id='absent-feature' WHERE run_id='backtest-new'")
        self.writer.commit()
        result = self.capture()['scope']
        self.assertEqual(['backtest-new'], result['featureDependencyUnresolved']['backtest_runs'])
        self.assertEqual([], result['eodhdOnlyScienceCandidates']['backtest_runs'])

    def test_actual_sequence_counter_is_preserved_instead_of_max_existing_id(self):
        result = self.capture()['currentInventory']
        self.assertIn(['acquisitions', 1], result['actualSequences'])
        self.assertEqual([], result['keys']['acquisitions'])

    def test_existing_state_changes_are_visible(self):
        self.writer.execute("UPDATE research_runs SET state='Failed' WHERE run_id='research-old'")
        self.writer.commit()
        self.assertEqual(['research-old'], self.capture()['scope']['changedExistingStateKeys']['research_runs'])

    def test_missing_baseline_parent_key_blocks_incomplete_scope(self):
        self.writer.execute('DELETE FROM revisions WHERE revision_id=?', (OLD,))
        self.writer.commit()
        with self.assertRaises(ValueError):
            self.capture()

    def test_committed_wal_and_one_live_snapshot(self):
        self.append_qualified()
        connection = self.read_connection()
        try:
            current = scope.inventory(connection)
            self.writer.execute("INSERT INTO revisions(revision_id) VALUES(?)", ('eodhd-' + '3' * 16,))
            self.writer.commit()
            result = scope.collect_scope(connection, self.baseline, current)
            self.assertEqual([NEW], result['newEodhdRevisionCandidates'])
        finally:
            connection.close()

    def test_unprotected_connection_is_rejected(self):
        connection = sqlite3.connect(self.path)
        try:
            connection.execute('BEGIN')
            with self.assertRaises(ValueError):
                scope.inventory(connection)
        finally:
            connection.close()

    def test_authorizer_denies_macro_lock_writes_and_attachment(self):
        connection = self.read_connection()
        try:
            scope.inventory(connection)
            for sql in ('SELECT * FROM macro_observations', 'SELECT * FROM finance_scientific_lease',
                        "UPDATE revisions SET revision_id='wrong'", "ATTACH ':memory:' AS other"):
                with self.subTest(sql=sql), self.assertRaises(sqlite3.DatabaseError):
                    connection.execute(sql).fetchall()
        finally:
            connection.close()

    def test_fixed_time_budget_expires_at_fifteen_seconds(self):
        self.assertEqual(15, scope.TIME_LIMIT_SECONDS)
        with mock.patch.object(scope.time, 'monotonic', return_value=100.0) as clock:
            budget = scope.Budget()
            self.assertEqual(115.0, budget.deadline)
            clock.return_value = 114.999
            budget.add([])
            self.assertEqual(0, budget.progress())
            clock.return_value = 115.001
            with self.assertRaises(ValueError):
                budget.add([])
            self.assertEqual(1, budget.progress())

    def test_two_megabyte_cap_remains_independent_of_fifteen_seconds(self):
        self.assertEqual(2000000, scope.MAX_BYTES)
        with mock.patch.object(scope.time, 'monotonic', return_value=100.0):
            budget = scope.Budget()
            budget.bytes = 2000000
            with self.assertRaises(ValueError):
                budget.add('x')
            self.assertEqual(115.0, budget.deadline)

    def test_identical_inventory_bytes_at_five_and_fifteen_seconds(self):
        results = []
        for seconds in (5, 15):
            connection = self.read_connection()
            try:
                with mock.patch.object(scope, 'TIME_LIMIT_SECONDS', seconds):
                    results.append(scope.encoded(scope.inventory(connection)))
            finally:
                connection.close()
        self.assertEqual(results[0], results[1])

    def test_cumulative_headers_above_two_mb_fit_separate_sixteen_mb_guard(self):
        budget = scope.Budget()
        for _ in range(8):
            budget.add('x' * 300000, header=True)
        self.assertGreater(budget.header_bytes, 2000000)
        self.assertLess(budget.header_bytes, 16000000)
        self.assertEqual(0, budget.bytes)
        budget.add([])
        self.assertEqual(2, budget.bytes)

    def test_header_sixteen_mb_limit_is_enforced(self):
        self.assertEqual(16000000, scope.HEADER_READ_MAX_BYTES)
        budget = scope.Budget()
        budget.header_bytes = scope.HEADER_READ_MAX_BYTES
        with self.assertRaises(ValueError):
            budget.add([], header=True)
        self.assertEqual(0, budget.bytes)

    def test_headers_share_the_whole_fifteen_second_deadline(self):
        with mock.patch.object(scope.time, 'monotonic', return_value=100.0) as clock:
            budget = scope.Budget()
            clock.return_value = 110.0
            budget.add('header-one', header=True)
            self.assertEqual(115.0, budget.deadline)
            clock.return_value = 115.001
            with self.assertRaises(ValueError):
                budget.add('header-two', header=True)
            self.assertEqual(115.0, budget.deadline)

    def test_single_sqlite_header_value_still_has_two_mb_limit(self):
        self.append_qualified()
        self.writer.execute("UPDATE backtest_runs SET market_revisions_json=? WHERE run_id='backtest-new'", ('x' * 2000001,))
        self.writer.commit()
        with self.assertRaises(sqlite3.DataError):
            self.capture()

    def test_scope_output_still_has_two_mb_limit(self):
        with mock.patch.object(scope, 'inventory', return_value={'tooLarge': 'x' * 2000001}):
            with mock.patch.object(scope, 'collect_scope', return_value={}):
                with self.assertRaises(ValueError):
                    scope.capture_scope(None, {})

    def test_scope_header_output_is_byte_identical_at_five_and_fifteen_seconds(self):
        self.append_qualified()
        results = []
        for seconds in (5, 15):
            connection = self.read_connection()
            try:
                with mock.patch.object(scope, 'TIME_LIMIT_SECONDS', seconds):
                    results.append(scope.encoded(scope.capture_scope(connection, self.baseline)))
            finally:
                connection.close()
        self.assertEqual(results[0], results[1])

    def test_budget_and_key_limit_do_not_publish_partial_scope(self):
        with mock.patch.object(scope, 'MAX_KEYS', 0):
            with self.assertRaises(ValueError):
                self.capture()
        with mock.patch.object(scope, 'MAX_BYTES', 1):
            with self.assertRaises((ValueError, sqlite3.DataError)):
                self.capture()


if __name__ == '__main__':
    unittest.main()
