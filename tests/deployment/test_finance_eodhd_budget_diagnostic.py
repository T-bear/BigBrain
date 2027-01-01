"""Only wrapper observations around synthetic failures; limits/query stay pinned."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('transport_fixture', ROOT / 'tests/deployment/test_finance_eodhd_scope_readonly_transport.py')
fixture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fixture)
transport = fixture.scope_transport


class ScopeBudgetDiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.base = fixture.EodhdScopeTransportTests()
        self.base.setUp()
        self.source = (ROOT / 'scripts/diagnostics/finance-eodhd-delta-scope.py').read_text()

    def tearDown(self):
        self.base.tearDown()

    def execute(self, source, diagnostic=True, database=None):
        code = transport.helper_code(self.base.fixture.baseline, source,
                                     str(database or self.base.fixture.path), budget_diagnostic=diagnostic)
        result = subprocess.run([sys.executable, '-I', '-B', '-c', code],
                                input=self.base.baseline_bytes(), check=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        self.assertEqual(b'', result.stderr)
        self.assertNotIn(b'PRIVATE_ROW_OR_EXCEPTION', result.stdout)
        return json.loads(result.stdout), result.stdout

    def test_time_failure_is_distinguished_when_bytes_are_within_limit(self):
        source = self.source + """
def capture_scope(connection, baseline):
    budget=Budget()
    budget.deadline=time.monotonic()-1
    budget.add(['PRIVATE_ROW_OR_EXCEPTION'])
"""
        report, _ = self.execute(source)
        observed = report['budgetDiagnostic']
        self.assertEqual('SCOPE_INCOMPLETE', report['status'])
        self.assertTrue(observed['available'])
        self.assertLessEqual(observed['budgetBytes'], observed['byteLimit'])
        self.assertFalse(observed['bytesExceededAtCapture'])
        self.assertTrue(observed['timeExpiredAtCapture'])
        self.assertGreaterEqual(observed['elapsedSecondsAtCapture'], 15)
        self.assertEqual(15, observed['timeLimitSeconds'])
        self.assertNotIn('table', observed)

    def test_bytes_failure_is_distinguished_with_unexpired_clock(self):
        source = self.source + """
def capture_scope(connection, baseline):
    budget=Budget()
    budget.bytes=MAX_BYTES
    budget.add(['PRIVATE_ROW_OR_EXCEPTION'])
"""
        report, _ = self.execute(source)
        observed = report['budgetDiagnostic']
        self.assertTrue(observed['available'])
        self.assertGreater(observed['budgetBytes'], observed['byteLimit'])
        self.assertEqual(2000000, observed['byteLimit'])
        self.assertTrue(observed['bytesExceededAtCapture'])
        self.assertFalse(observed['timeExpiredAtCapture'])

    def test_both_exceeded_are_reported_without_claiming_which_was_first(self):
        source = self.source + "\ndef capture_scope(connection, baseline):\n budget=Budget();budget.bytes=MAX_BYTES;budget.deadline=time.monotonic()-1;budget.add(['PRIVATE_ROW_OR_EXCEPTION'])\n"
        report, _ = self.execute(source)
        observed = report['budgetDiagnostic']
        self.assertTrue(observed['bytesExceededAtCapture'])
        self.assertTrue(observed['timeExpiredAtCapture'])
        self.assertNotIn('cause', observed)
        self.assertNotIn('firstLimit', observed)
        self.assertNotIn('reason', observed)

    def test_only_known_inventory_table_at_pinned_add_line_is_reported(self):
        source = self.source + """
_approved_budget_init=Budget.__init__
def _consume_budget(self):
    _approved_budget_init(self)
    self.bytes=MAX_BYTES
Budget.__init__=_consume_budget
"""
        report, _ = self.execute(source)
        self.assertEqual('revisions', report['budgetDiagnostic']['table'])
        self.assertTrue(report['budgetDiagnostic']['bytesExceededAtCapture'])

    def test_nonbudget_failure_has_no_row_sql_path_or_invented_budget(self):
        report, body = self.execute(self.source, database=self.base.root / 'PRIVATE_ROW_OR_EXCEPTION.db')
        self.assertEqual('FileNotFoundError', report['exceptionType'])
        self.assertEqual({'available': False}, report['budgetDiagnostic'])
        self.assertNotIn(str(self.base.root).encode(), body)

    def test_invalid_budget_metadata_is_not_serialized(self):
        source = self.source + """
def capture_scope(connection, baseline):
    budget=Budget()
    budget.bytes='PRIVATE_ROW_OR_EXCEPTION'
    budget.add(['PRIVATE_ROW_OR_EXCEPTION'])
"""
        report, _ = self.execute(source)
        self.assertEqual('TypeError', report['exceptionType'])
        self.assertEqual({'available': False}, report['budgetDiagnostic'])

    def test_header_guard_diagnostic_has_separate_whitelisted_counter_and_flag(self):
        source = self.source + "\ndef capture_scope(connection, baseline):\n budget=Budget();budget.header_bytes=HEADER_READ_MAX_BYTES;budget.add(['PRIVATE_ROW_OR_EXCEPTION'],header=True)\n"
        report, _ = self.execute(source)
        observed = report['budgetDiagnostic']
        self.assertTrue(observed['available'])
        self.assertTrue(observed['headerReadCall'])
        self.assertGreater(observed['headerReadBytes'], 16000000)
        self.assertEqual(16000000, observed['headerReadByteLimit'])
        self.assertTrue(observed['headerReadBytesExceededAtCapture'])
        self.assertEqual(0, observed['budgetBytes'])
        self.assertFalse(observed['bytesExceededAtCapture'])
        self.assertFalse(observed['timeExpiredAtCapture'])
        self.assertEqual(report, transport.validate_budget_diagnostic(json.dumps(report).encode()))

    def test_default_does_not_observe_frame_locals_or_add_diagnostic_fields(self):
        source = self.source + """
def capture_scope(connection, baseline):
    budget=Budget()
    budget.bytes=MAX_BYTES
    budget.add(['PRIVATE_ROW_OR_EXCEPTION'])
"""
        report, _ = self.execute(source, diagnostic=False)
        self.assertNotIn('budgetDiagnostic', report)
        self.assertEqual('SCOPE_INCOMPLETE', report['status'])

    def diagnostic_call(self, report):
        self.base.fake.body = json.dumps(report).encode()
        with self.base.pins():
            with mock.patch.object(transport.transport, 'private_directory', side_effect=lambda path: Path(path)):
                return transport.run(self.base.folder, self.base.fake.call, self.base.stdin_call, budget_diagnostic=True)

    def failure_report(self):
        source = self.source + "\ndef capture_scope(connection, baseline):\n budget=Budget();budget.bytes=MAX_BYTES;budget.add(['PRIVATE_ROW_OR_EXCEPTION'])\n"
        return self.execute(source)[0]

    def test_failed_scope_diagnostic_checks_after_identity_before_saving_receipt(self):
        receipt = self.diagnostic_call(self.failure_report())
        self.assertEqual('DIAGNOSTIC_SAVED', receipt['status'])
        self.assertFalse(receipt['scopeCaptured'])
        self.assertFalse(receipt['releaseAuthority'])
        self.assertEqual(2, self.base.fake.api_reads)
        self.assertEqual(2, self.base.fake.volume_reads)
        intent = json.loads((self.base.folder / 'intent.json').read_bytes())
        self.assertEqual('scope-budget-failure-diagnosis', intent['purpose'])
        self.assertTrue(intent['budgetDiagnostic'])
        self.assertEqual('a277a298a0df3241e179af15d9c1dbb010d9933e47e5885ed5292261ded8120d',
                         intent['priorFailureResultSha256'])

    def test_nonreproduced_failure_retains_complete_ordinary_scope_for_reuse(self):
        report = self.base.report
        receipt = self.diagnostic_call(report)
        self.assertEqual('SCOPE_CAPTURED', receipt['status'])
        self.assertIn('sourceInventory', receipt)
        self.assertFalse(receipt['fullNativeRowsExported'])
        saved = self.base.folder / 'source-result.json'
        self.assertEqual(json.dumps(report).encode(), saved.read_bytes())
        self.assertEqual(2, self.base.fake.api_reads)
        self.assertEqual(2, self.base.fake.volume_reads)
        self.assertNotIn('budgetDiagnostic', json.loads(saved.read_bytes()))

    def test_failed_scope_with_after_api_drift_has_no_diagnostic_receipt(self):
        self.base.fake.change_after = True
        with self.assertRaisesRegex(transport.transport.Blocked, 'ApiOrVolumeChangedDuringScopeRead'):
            self.diagnostic_call(self.failure_report())
        self.assertFalse((self.base.folder / 'receipt.json').exists())

    def test_oom_state_blocks_diagnostic_receipt(self):
        def oom(value):
            if self.base.fake.completed:
                value['State']['OOMKilled'] = True
        self.base.fake.modify_helper = oom
        with self.assertRaisesRegex(transport.transport.Blocked, 'HelperExportFailed'):
            self.diagnostic_call(self.failure_report())
        self.assertFalse((self.base.folder / 'receipt.json').exists())

    def test_diagnostic_metadata_rejects_unknown_table_and_additional_fields(self):
        report = self.failure_report()
        report['budgetDiagnostic']['table'] = 'PRIVATE_ROW_OR_EXCEPTION'
        with self.assertRaises(transport.transport.Blocked):
            transport.validate_budget_diagnostic(json.dumps(report).encode())
        del report['budgetDiagnostic']['table']
        report['budgetDiagnostic']['value'] = 'PRIVATE_ROW_OR_EXCEPTION'
        with self.assertRaises(transport.transport.Blocked):
            transport.validate_budget_diagnostic(json.dumps(report).encode())

    def test_query_contract_tracks_fixed_time_and_pinned_collector(self):
        self.assertEqual('f81c1136cd26aa099679d1b4e53a43393c907f4f016bcc4bd66c47b3b49b5f1a', transport.COLLECTOR_SHA)
        contract = transport.query_contract()
        self.assertEqual(15, contract['timeLimitSeconds'])
        self.assertEqual(2000000, contract['maxBytes'])
        self.assertEqual(16000000, contract['headerReadMaxBytes'])
        self.assertTrue(contract['sharedWholeScopeDeadline'])
        self.assertEqual(transport.COLLECTOR_SHA, contract['collectorSha256'])
        import hashlib
        canonical = json.dumps(contract, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), transport.query_contract_sha256())


if __name__ == '__main__':
    unittest.main()
