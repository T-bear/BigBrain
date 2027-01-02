"""Small synthetic RO-WAL fixtures only. No transport/source operations."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import unittest
from unittest import mock

import test_finance_eodhd_delta_scope as fixtures

scope, OLD, NEW = fixtures.scope, fixtures.OLD, fixtures.NEW

ROOT = Path(__file__).resolve().parents[2]


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts/diagnostics' / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


native = load('native_qualification', 'finance-eodhd-native-qualification.py')
accepted = load('native_accepted_identity', 'finance-runtime-readonly.py')


class NativeQualificationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.EodhdScopeTests()
        self.fixture.setUp()
        self.writer = self.fixture.writer
        # Additional names come from native schema99 C# definitions, not an
        # assumption that a self-generated fixture proves production schema.
        additions = {
            'revisions': ('checksum TEXT', 'observation_count INTEGER', 'payload_count INTEGER'),
            'feature_revisions': ('value_count INTEGER', 'checksum TEXT'),
            'acquisitions': ('rows INTEGER',),
            'shadow_predictions': ('instrument_id TEXT',),
            'risk_evaluations': ('instrument_id TEXT',),
            'observations': ('policy TEXT',),
            'feature_values': ('instrument_id TEXT', 'source_revision_id TEXT', 'definition_id TEXT',
                               'definition_version TEXT', 'definition_fingerprint TEXT'),
            'robustness_run_references': ('run_id TEXT',),
            'research_run_experiments': ('experiment_id TEXT',),
        }
        for table, columns in additions.items():
            existing = {row[1] for row in self.writer.execute('PRAGMA table_info(' + table + ')')}
            for column in columns:
                if column.split()[0] not in existing:
                    self.writer.execute('ALTER TABLE ' + table + ' ADD COLUMN ' + column)
        self.writer.execute('CREATE TABLE payloads(checksum TEXT PRIMARY KEY,path TEXT,created_utc TEXT)')
        self.writer.execute('CREATE TABLE feature_definitions(definition_id TEXT,version TEXT,fingerprint TEXT,definition_json TEXT,'
                            'PRIMARY KEY(definition_id,version,fingerprint))')
        # Actual runtime table definitions, including real PK order:
        self.writer.execute('CREATE TABLE market_observation_clock(singleton INTEGER PRIMARY KEY CHECK(singleton=1),watermark_ticks INTEGER NOT NULL)')
        self.writer.execute('CREATE TABLE market_observation_receipts(id TEXT PRIMARY KEY,logical_identity TEXT NOT NULL,ingested_ticks INTEGER NOT NULL,checksum TEXT NOT NULL,receipt_json TEXT NOT NULL)')
        self.writer.execute('CREATE TABLE observation_mapping_manifests(id TEXT PRIMARY KEY,recorded_ticks INTEGER NOT NULL,checksum TEXT NOT NULL,manifest_json TEXT NOT NULL)')
        self.writer.execute('CREATE TABLE observation_mapping_receipts(receipt_id TEXT PRIMARY KEY,manifest_id TEXT NOT NULL)')
        self.writer.execute('INSERT INTO market_observation_clock VALUES(1,123)')
        self.writer.execute("INSERT INTO market_observation_receipts VALUES('receipt','logical',123,'checksum','{}')")
        self.writer.execute("INSERT INTO observation_mapping_manifests VALUES('mapping',122,'checksum','{}')")
        self.writer.execute("INSERT INTO observation_mapping_receipts VALUES('receipt','mapping')")
        self.writer.execute('INSERT INTO research_operations(singleton,updated_utc) VALUES(1,?)', ('baseline-clock',))
        self.writer.commit()
        self.baseline = self.capture_inventory()
        c = self.fixture.read_connection()
        try:
            self.runtime_base = {table: accepted.table_identity(c, table) for table in native.RUNTIME}
        finally:
            c.close()
        self.fixture.append_qualified()
        checksum = 'sha256:' + '2' * 64
        self.writer.execute('UPDATE revisions SET checksum=?,observation_count=1,payload_count=1 WHERE revision_id=?', (checksum, NEW))
        self.writer.execute("INSERT INTO acquisitions(provider_symbol,outcome,checksum,revision_id,rows) VALUES('SPY.US','success',?,?,1)", (checksum, NEW))
        self.writer.execute("INSERT INTO payloads VALUES(?,?,'native-acquired-time')", (checksum, '/finance-data/eodhd-payloads/' + checksum[7:] + '.json'))
        self.writer.execute("INSERT INTO observations(revision_id,ordinal,provider,product,instrument_id,policy) VALUES(?,1,'EODHD','Free',?,?)",
                            (NEW, scope.INSTRUMENTS[0], scope.POLICY))
        self.writer.execute("UPDATE feature_revisions SET value_count=1,checksum='featurechecksum' WHERE revision_id='feature-new'")
        self.writer.execute("INSERT INTO feature_definitions VALUES('sma','1','fp','unread-definition-json')")
        self.writer.execute("INSERT INTO feature_values(revision_id,ordinal,instrument_id,source_revision_id,definition_id,definition_version,definition_fingerprint) VALUES('feature-new',1,?,?,'sma','1','fp')", (scope.INSTRUMENTS[0], NEW))
        self.writer.execute("INSERT INTO backtest_events VALUES('backtest-new',1,'unread-new-event')")
        self.writer.execute("INSERT INTO backtest_events VALUES('old-run',1,'unread-old-event')")
        self.writer.execute("INSERT INTO robustness_run_references(evaluation_id,ordinal,run_id) VALUES('robust-new',1,'backtest-new')")
        self.writer.commit()
        self.captured = self.capture()

    def tearDown(self):
        self.fixture.tearDown()

    def capture_inventory(self):
        c = self.fixture.read_connection()
        try:
            return scope.inventory(c)
        finally:
            c.close()

    def capture(self):
        c = self.fixture.read_connection()
        try:
            result = scope.capture_scope(c, self.baseline)
            return {'format': 'finance-eodhd-scope-source-v1', 'status': 'SCOPE_CAPTURED', 'result': result}
        finally:
            c.close()

    def qualify(self, connection=None):
        c = connection or self.fixture.read_connection()
        try:
            return native.qualify(c, self.baseline, self.captured, self.runtime_base, scope)
        finally:
            if connection is None: c.close()

    def append_research(self):
        self.writer.execute("INSERT INTO research_runs(run_id,idempotency_key,state,completed_utc) VALUES('run-new','opportunity-new','Completed','native-time')")
        self.writer.execute("INSERT INTO research_hypotheses(hypothesis_id) VALUES('hypothesis-new')")
        self.writer.execute("INSERT INTO research_experiments(experiment_id,hypothesis_id,robustness_evaluation_id,state,run_id) VALUES('experiment-new','hypothesis-new','robust-new','Completed','run-new')")
        self.writer.execute("INSERT INTO research_schedule_opportunities(opportunity_id,state,research_run_id,completed_utc) VALUES('opportunity-new','Completed','run-new','native-time')")
        self.writer.execute("INSERT INTO research_run_experiments(run_id,ordinal,experiment_id) VALUES('run-new',0,'experiment-new')")
        self.writer.execute("INSERT INTO shadow_predictions(prediction_id,provider,source_revision_id,feature_revision_id,state,operating_mode) VALUES('shadow-new','EODHD',?,'in-memory-feature','Pending','RESEARCH')", (NEW,))
        self.writer.execute("INSERT INTO shadow_outcomes(outcome_id,prediction_id,source_revision_id) VALUES('outcome-new','shadow-new',?)", (NEW,))
        self.writer.execute("INSERT INTO risk_evaluations(evaluation_id,shadow_prediction_id,source_revision_id,feature_revision_id,operating_mode) VALUES('risk-new','shadow-new',?,'in-memory-feature','RESEARCH')", (NEW,))
        self.writer.execute("UPDATE shadow_predictions SET instrument_id=? WHERE prediction_id='shadow-new'", (scope.INSTRUMENTS[0],))
        self.writer.execute("UPDATE risk_evaluations SET instrument_id=? WHERE evaluation_id='risk-new'", (scope.INSTRUMENTS[0],))
        self.writer.commit()
        self.captured = self.capture()

    def test_terminal_research_closure_preserves_native_inmemory_feature_ids(self):
        self.append_research()
        result = self.qualify()
        self.assertEqual('METADATA_QUALIFIED', result['status'])
        self.assertEqual([['run-new', 'experiment-new', 0]], result['researchRunLinks']['run-new'])
        self.assertEqual(['shadow-new'], result['selectedParentKeys']['shadow_predictions'])

    def test_shadow_and_risk_instruments_outside_admitted_watchlist_block(self):
        self.append_research()
        for table in ('shadow_predictions', 'risk_evaluations'):
            with self.subTest(table=table):
                self.writer.execute('UPDATE ' + table + " SET instrument_id='unqualified-instrument'")
                self.writer.commit()
                with self.assertRaisesRegex(native.Incomplete, 'ScientificInstrumentUnqualified'):
                    self.qualify()
                self.writer.execute('UPDATE ' + table + ' SET instrument_id=?', (scope.INSTRUMENTS[0],))
                self.writer.commit()

    def test_missing_run_link_blocks_research_closure(self):
        self.append_research()
        self.writer.execute('DELETE FROM research_run_experiments')
        self.writer.commit()
        with self.assertRaisesRegex(native.Incomplete, 'UnlinkedExperiment'):
            self.qualify()

    def test_nonterminal_run_blocks_research_closure(self):
        self.append_research()
        self.writer.execute("UPDATE research_runs SET state='Running' WHERE run_id='run-new'")
        self.writer.commit()
        with self.assertRaisesRegex(native.Incomplete, 'ResearchRunNotTerminal'):
            self.qualify()

    def test_unknown_experiment_robustness_is_not_inferred_qualified(self):
        self.append_research()
        self.writer.execute("UPDATE research_experiments SET robustness_evaluation_id='unknown' WHERE experiment_id='experiment-new'")
        self.writer.commit()
        with self.assertRaisesRegex(native.Incomplete, 'ExperimentClosureIncomplete'):
            self.qualify()

    def test_wrong_acquisition_instrument_is_rejected(self):
        self.writer.execute("UPDATE acquisitions SET provider_symbol='GOOG.US' WHERE revision_id=?", (NEW,))
        self.writer.commit()
        with self.assertRaisesRegex(native.Incomplete, 'AcquisitionInstrumentMismatch'):
            self.qualify()

    def test_wrong_acquisition_row_count_is_rejected(self):
        self.writer.execute('UPDATE acquisitions SET rows=2 WHERE revision_id=?', (NEW,))
        self.writer.commit()
        with self.assertRaisesRegex(native.Incomplete, 'AcquisitionRowCountMismatch'):
            self.qualify()

    def test_native_rights_counts_children_and_runtime_match_without_bodies(self):
        result = self.qualify()
        self.assertEqual('METADATA_QUALIFIED', result['status'])
        self.assertEqual(1, result['observationRights'][NEW]['count'])
        self.assertEqual({'backtest-new': 1}, result['childCounts']['backtest_events'])
        self.assertEqual([['sma', '1', 'fp']], result['requiredFeatureDefinitions'])
        self.assertTrue(result['researchDependencyClosureVerified'])
        self.assertFalse(result['fullNativeRowsExported'])
        self.assertFalse(result['releaseAuthority'])
        self.assertNotIn('unread-', json.dumps(result))
        self.assertTrue(all(v['matchesQualifiedBaseline'] for v in result['runtimeTables'].values()))

    def test_runtime_identity_is_byte_identical_to_accepted_native_algorithm(self):
        result = self.qualify()
        for table, value in result['runtimeTables'].items():
            self.assertEqual(self.runtime_base[table]['sha256'], value['identity']['sha256'])

    def test_new_science_cohort_is_incomplete_not_silently_dropped(self):
        self.writer.execute("INSERT INTO backtest_runs(run_id,market_revisions_json,feature_revision_id) VALUES('new-unreviewed',?,'feature-new')", (json.dumps([NEW]),))
        self.writer.commit()
        result = self.qualify()
        self.assertEqual('OBSERVED_SCOPE_CHANGED', result['status'])
        self.assertIn('new-unreviewed', result['freshScope']['newParentKeys']['backtest_runs'])
        self.assertNotIn('childCounts', result)
        self.assertFalse(result['researchDependencyClosureVerified'])

    def test_existing_scientific_state_change_is_incomplete(self):
        self.writer.execute("UPDATE research_runs SET state='Failed' WHERE run_id='research-old'")
        self.writer.commit()
        with self.assertRaisesRegex(native.Incomplete, 'ExistingScientificStateChanged'):
            self.qualify()

    def test_fresh_operations_clock_allowed_and_preserved_in_same_snapshot(self):
        self.writer.execute("UPDATE research_operations SET updated_utc='fresh-clock' WHERE singleton=1")
        self.writer.commit()
        result = self.qualify()
        self.assertIn('fresh-clock', json.dumps(result['currentInventory']['stateHeaders']['research_operations']))

    def test_all_three_exact_operations_clocks_may_change_since_capture(self):
        self.writer.execute("UPDATE research_operations SET last_scheduler_evaluation_utc='fresh-scheduler',last_success_utc='fresh-success',updated_utc='fresh-update'")
        self.writer.commit()
        self.assertEqual('METADATA_QUALIFIED', self.qualify()['status'])
        self.assertEqual({'last_scheduler_evaluation_utc', 'last_success_utc', 'updated_utc'}, set(native.OPERATIONS_CLOCKS))

    def test_operations_failure_fields_since_capture_require_explicit_disposition(self):
        for column, value in (('last_failure_utc', 'new-failure-time'),
                              ('consecutive_operational_failures', 2), ('last_failure_reason', 'new-failure-reason')):
            with self.subTest(column=column):
                self.writer.execute('UPDATE research_operations SET ' + column + '=?', (value,))
                self.writer.commit()
                result = self.qualify()
                self.assertEqual('OBSERVED_SCOPE_CHANGED', result['status'])
                self.assertIn(column, result['protectedOperationsFieldsChanged'])
                self.assertFalse(result['researchDependencyClosureVerified'])
                self.writer.execute('UPDATE research_operations SET ' + column + '=NULL')
                self.writer.commit()

    def test_operations_comparison_uses_captured_source_not_old_qualified_baseline(self):
        self.writer.execute("UPDATE research_operations SET last_failure_reason='captured-source-reason'")
        self.writer.commit()
        self.captured = self.capture()
        self.writer.execute("UPDATE research_operations SET updated_utc='new-clock-only'")
        self.writer.commit()
        self.assertEqual('METADATA_QUALIFIED', self.qualify()['status'])
        self.writer.execute("UPDATE research_operations SET last_failure_reason='later-reason'")
        self.writer.commit()
        self.assertEqual('OBSERVED_SCOPE_CHANGED', self.qualify()['status'])

    def test_operations_singleton_drift_never_qualifies(self):
        self.writer.execute('UPDATE research_operations SET singleton=2')
        self.writer.commit()
        with self.assertRaises(ValueError):
            self.qualify()

    def test_wal_snapshot_remains_coherent_when_writer_commits_after_first_inventory(self):
        c = self.fixture.read_connection()
        try:
            scope.inventory(c)
            self.writer.execute("INSERT INTO backtest_runs(run_id,market_revisions_json,feature_revision_id) VALUES('later',?,'feature-new')", (json.dumps([NEW]),))
            self.writer.commit()
            self.assertEqual('METADATA_QUALIFIED', self.qualify(c)['status'])
        finally:
            c.close()

    def test_wrong_observation_policy_blocks_qualification(self):
        self.writer.execute("UPDATE observations SET policy='held-policy'")
        self.writer.commit()
        with self.assertRaisesRegex(native.Incomplete, 'ObservationRightsInvalid'):
            self.qualify()

    def test_disallowed_instrument_cannot_be_ignored_by_selector(self):
        self.writer.execute("UPDATE observations SET instrument_id='held-instrument'")
        self.writer.commit()
        with self.assertRaisesRegex(native.Incomplete, 'ObservationCoverageIncomplete'):
            self.qualify()

    def test_revision_count_mismatch_blocks_qualification(self):
        self.writer.execute('UPDATE revisions SET observation_count=2 WHERE revision_id=?', (NEW,))
        self.writer.commit()
        with self.assertRaisesRegex(native.Incomplete, 'ObservationCoverageIncomplete'):
            self.qualify()

    def test_acquisition_checksum_identity_cannot_be_substituted(self):
        self.writer.execute("UPDATE acquisitions SET checksum=? WHERE revision_id=?", ('sha256:' + '3' * 64, NEW))
        self.writer.commit()
        # This is an existing acquisition header change relative to baseline?
        self.captured = self.capture()
        with self.assertRaisesRegex(native.Incomplete, 'AcquisitionQualificationFailed'):
            self.qualify()

    def test_missing_feature_definition_blocks_full_closure_claim(self):
        self.writer.execute('DELETE FROM feature_definitions')
        self.writer.commit()
        with self.assertRaisesRegex(native.Incomplete, 'DefinitionMissing'):
            self.qualify()

    def test_feature_referencing_held_market_fails_qualification(self):
        self.writer.execute("UPDATE feature_values SET source_revision_id='held'")
        self.writer.commit()
        with self.assertRaisesRegex(native.Incomplete, 'FeatureSourceInvalid'):
            self.qualify()

    def test_robustness_reference_to_unknown_backtest_blocks(self):
        self.writer.execute("UPDATE robustness_run_references SET run_id='not-in-qualified-scope'")
        self.writer.commit()
        with self.assertRaisesRegex(native.Incomplete, 'RobustnessRunClosure'):
            self.qualify()

    def test_changed_runtime_rows_require_disposition_and_are_native_coded(self):
        self.writer.execute('UPDATE market_observation_clock SET watermark_ticks=124')
        self.writer.commit()
        result = self.qualify()
        self.assertEqual('RUNTIME_DISPOSITION_REQUIRED', result['status'])
        row = result['runtimeTables']['market_observation_clock']
        self.assertEqual(['integer', '124'], row['currentRowMetadata'][0]['watermarkTicks'])
        self.assertEqual([['integer', '1']], row['currentRowMetadata'][0]['primaryKey'])
        self.assertFalse(result['runtimeDispositionComplete'])

    def test_runtime_diff_emits_only_whitelisted_metadata_not_unknown_payload(self):
        record = {'version': 'finance-market-observation-daily-v1', 'provider': 'Alpaca',
                  'dataset': 'iex-historical-1Day-raw', 'policy': {'id': 'accepted-policy', 'version': 'v1'},
                  'value': {'close': 'unknown-provider-value-must-not-leak'}, 'extra': 'no-raw-field'}
        self.writer.execute('UPDATE market_observation_receipts SET receipt_json=?', (json.dumps(record),))
        self.writer.commit()
        result = self.qualify()
        text = json.dumps(result)
        self.assertNotIn('unknown-provider-value-must-not-leak', text)
        self.assertNotIn('no-raw-field', text)
        row = result['runtimeTables']['market_observation_receipts']['currentRowMetadata'][0]
        self.assertEqual(['text', 'Alpaca'], row['sourcePolicyMetadata']['provider'])
        self.assertEqual('RUNTIME_DISPOSITION_REQUIRED', result['status'])

    def test_old_proof_adapter_checks_match_admission_and_schema_columns(self):
        proof = {'scope': 'OLD_QUALIFIED_ISOLATED_INPUTS_ONLY_NOT_PRODUCTION',
                 'databaseIdentitiesUnchanged': True, 'tables': {}}
        for table, item in self.runtime_base.items():
            proof['tables'][table] = {'status': 'MATCH', 'leftSha256': item['sha256'],
                'rightSha256': item['sha256'], 'columns': len(item['columns']), 'rows': item['rowCount'],
                'admission': [{'rows': item['rowCount'], 'fieldBytes': 100}] * 2}
        parsed = native.runtime_baseline_from_proof(proof)
        self.runtime_base = parsed
        self.assertEqual('METADATA_QUALIFIED', self.qualify()['status'])
        proof['tables']['market_observation_clock']['rightSha256'] = '0' * 64
        with self.assertRaisesRegex(native.Incomplete, 'RuntimeBaselineProofInvalid'):
            native.runtime_baseline_from_proof(proof)

    def test_runtime_admission_at_101_rows_is_not_reported_complete(self):
        self.writer.executemany('INSERT INTO market_observation_receipts VALUES(?,?,?,?,?)',
                                [('id'+str(i), 'logical', i, 'checksum', '{}') for i in range(100)])
        self.writer.commit()
        with self.assertRaisesRegex(native.Incomplete, 'RuntimeAdmissionRowsExceeded'):
            self.qualify()

    def test_runtime_two_megabyte_cap_stops_cursor_before_100_large_json_rows(self):
        c = self.fixture.read_connection()
        consumed = []
        raw = 'x' * 1_100_000
        class StreamingConnection:
            def execute(inner, sql, args=()):
                if sql.startswith('SELECT ') and 'FROM main."market_observation_receipts"' in sql:
                    def rows():
                        for ordinal in range(100):
                            consumed.append(ordinal)
                            yield ('receipt-' + str(ordinal), 'logical', ordinal, 'checksum', raw)
                    return rows()
                return c.execute(sql, args)
        try:
            with self.assertRaisesRegex(native.Incomplete, 'RuntimeAdmissionBytesExceeded'):
                native.runtime_identity(StreamingConnection(), scope, scope.Budget(),
                                        'market_observation_receipts', self.runtime_base['market_observation_receipts'])
            self.assertEqual([0, 1], consumed)
        finally:
            c.close()

    def test_runtime_admission_still_enforces_two_megabytes(self):
        self.writer.execute("UPDATE market_observation_receipts SET receipt_json=?", ('x' * 2_000_001,))
        self.writer.commit()
        with self.assertRaises((native.Incomplete, sqlite3.DataError)):
            self.qualify()

    def test_authorizer_denies_result_event_macro_lease_and_write_reads_after_metadata(self):
        c = self.fixture.read_connection()
        try:
            self.qualify(c)
            for sql in ('SELECT result_json FROM backtest_runs', 'SELECT event_json FROM backtest_events',
                        'SELECT * FROM macro_observations', 'SELECT * FROM finance_scientific_lease',
                        "UPDATE research_operations SET updated_utc='wrong'", "ATTACH ':memory:' AS other"):
                with self.subTest(sql=sql), self.assertRaises(sqlite3.DatabaseError):
                    c.execute(sql).fetchall()
        finally:
            c.close()

    def test_fixed_fifteen_second_deadline_is_shared_not_reset_per_stage(self):
        with mock.patch.object(scope.time, 'monotonic', return_value=100.0) as clock:
            original = scope.collect_scope
            def expire(*args, **kwargs):
                result = original(*args, **kwargs)
                clock.return_value = 115.001
                return result
            with mock.patch.object(scope, 'collect_scope', side_effect=expire):
                with self.assertRaises(ValueError):
                    self.qualify()

    def test_unprotected_connection_is_rejected(self):
        c = sqlite3.connect(self.fixture.path)
        try:
            c.execute('BEGIN')
            with self.assertRaises(ValueError):
                self.qualify(c)
        finally:
            c.close()


if __name__ == '__main__':
    unittest.main()
