"""Native diagnostic uses synthetic SQLite; transport calls are mocked."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('transport_fixture', ROOT / 'tests/deployment/test_finance_govinfo_readonly_transport.py')
fixture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fixture)
transport = fixture.transport


class NativeDiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.base = fixture.ReadonlyTransportTests()
        self.base.setUp()
        self.source = (ROOT / 'scripts/diagnostics/finance-govinfo-native-export.py').read_text()

    def tearDown(self):
        self.base.tearDown()

    def execute_fixture_wrapper(self, database):
        code = transport.native_diagnostic_code(self.source, str(database))
        result = subprocess.run([sys.executable, '-I', '-B', '-c', code], check=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        self.assertEqual(b'', result.stderr)
        self.assertLessEqual(len(result.stdout), 8192)
        return result.stdout, json.loads(result.stdout)

    def test_native_control_failure_reports_only_exception_type_and_pinned_frame_lines(self):
        self.base.fixture.writer.execute('UPDATE finance_schema_migrations SET version=100')
        self.base.fixture.writer.commit()
        body, report = self.execute_fixture_wrapper(self.base.fixture.path)
        self.assertEqual('NATIVE_CONTROL_FAILED', report['status'])
        self.assertEqual('ValueError', report['exceptionType'])
        line = next(number for number, text in enumerate(self.source.splitlines(), 1)
                    if "require(connection.execute('SELECT max(version)" in text)
        self.assertIn({'function': 'read_snapshot', 'line': line}, report['nativeFrames'])
        self.assertEqual({'format', 'status', 'exceptionType', 'nativeFrames'}, set(report))
        self.assertNotIn(str(self.base.fixture.path).encode(), body)
        self.assertNotIn(b'NativeExportIncomplete', body)
        self.assertNotIn(b'SELECT', body)
        _, namespace = transport.reviewed_exporter(diagnostic=True)
        self.assertEqual(report, transport.validate_diagnostic(body, namespace))

    def test_os_exception_does_not_expose_private_path_or_message(self):
        secret_path = self.base.fixture.root / 'private-sensitive-name.db'
        body, report = self.execute_fixture_wrapper(secret_path)
        self.assertEqual('FileNotFoundError', report['exceptionType'])
        self.assertEqual('NATIVE_CONTROL_FAILED', report['status'])
        self.assertNotIn(b'private-sensitive-name', body)
        self.assertNotIn(b'No such file', body)

    def test_no_failure_observed_is_a_diagnostic_not_native_data_or_qualification(self):
        body, report = self.execute_fixture_wrapper(self.base.fixture.path)
        self.assertEqual('NO_NATIVE_FAILURE_OBSERVED', report['status'])
        native_body = fixture.native.exporter.export_bytes(self.base.fixture.path)
        self.assertEqual(hashlib.sha256(native_body).hexdigest(), report['packageSha256'])
        self.assertEqual(len(native_body), report['bytes'])
        self.assertEqual({'format', 'status', 'bytes', 'packageSha256'}, set(report))
        self.assertNotIn(b'CPIAUCSL', body)
        self.assertNotIn(b'acquired_utc', body)
        self.assertNotIn(b'complete', body)

    def set_failure_report(self):
        report = {'format': 'finance-govinfo-native-diagnostic-v1', 'status': 'NATIVE_CONTROL_FAILED',
                  'exceptionType': 'ValueError', 'nativeFrames': [{'function': 'require', 'line': 53}]}
        self.base.fake.body = json.dumps(report).encode()
        return report

    def test_diagnostic_intent_binds_purpose_and_wrapper_without_native_package(self):
        report = self.set_failure_report()
        receipt = self.base.run_transport(diagnostic=True)
        self.assertEqual('DIAGNOSTIC_SAVED', receipt['status'])
        self.assertFalse(receipt['releaseAuthority'])
        self.assertFalse(receipt['qualifiedCopyCompared'])
        self.assertNotIn('packageSha256', receipt)
        folder = self.base.folder
        self.assertFalse((folder / 'native-package.json').exists())
        self.assertEqual(report, json.loads((folder / 'diagnostic-result.json').read_bytes()))
        intent = json.loads((folder / 'intent.json').read_bytes())
        self.assertEqual('native-control-failure-diagnosis', intent['purpose'])
        creation = next(args for args, _ in self.base.fake.calls if args[0] == 'create')
        self.assertEqual(hashlib.sha256(creation[-1].encode()).hexdigest(), intent['diagnosticWrapperSha256'])
        self.assertIn('--read-only', creation)
        self.assertIn('type=volume,source=' + transport.VOLUME + ',target=/finance-data,readonly,volume-nocopy', creation)
        self.assertEqual(transport.EXPORT_SHA, intent['exporterSha256'])

    def test_first_failed_attempt_directory_is_preserved_and_refused_without_docker(self):
        folder = self.base.folder
        (folder / 'intent.json').write_bytes(b'original intent')
        (folder / 'helper-identity.json').write_bytes(b'original helper')
        with self.assertRaisesRegex(transport.Blocked, 'ExistingEvidenceRequiresManualReview'):
            self.base.run_transport(diagnostic=True)
        self.assertEqual(b'original intent', (folder / 'intent.json').read_bytes())
        self.assertEqual(b'original helper', (folder / 'helper-identity.json').read_bytes())
        self.assertEqual([], self.base.fake.calls)

    def test_diagnostic_still_refuses_shadow_mount_before_create(self):
        self.set_failure_report()
        self.base.fake.api['Mounts'].append({'Type': 'bind', 'Source': '/other',
                                            'Destination': transport.DATABASE, 'RW': True})
        with self.assertRaisesRegex(transport.Blocked, 'ApiFinanceFilesShadowed'):
            self.base.run_transport(diagnostic=True)
        self.assertNotIn('create', [args[0] for args, _ in self.base.fake.calls])

    def test_diagnostic_timeout_keeps_intent_and_never_retries(self):
        self.base.fake.uncertain = True
        with self.assertRaises(transport.Uncertain):
            self.base.run_transport(diagnostic=True)
        self.assertEqual(1, sum(args[0] == 'start' for args, _ in self.base.fake.calls))
        self.assertTrue((self.base.folder / 'intent.json').exists())
        self.assertFalse((self.base.folder / 'receipt.json').exists())
        self.assertFalse((self.base.folder / 'diagnostic-result.json').exists())

    def test_diagnostic_rejects_unexpected_message_values_and_bad_frame_metadata(self):
        _, namespace = transport.reviewed_exporter(diagnostic=True)
        report = self.set_failure_report()
        report['message'] = 'sensitive value'
        with self.assertRaises(transport.Blocked):
            transport.validate_diagnostic(json.dumps(report).encode(), namespace)
        del report['message']
        report['nativeFrames'][0]['line'] = 99999
        with self.assertRaises(transport.Blocked):
            transport.validate_diagnostic(json.dumps(report).encode(), namespace)


if __name__ == '__main__':
    unittest.main()
