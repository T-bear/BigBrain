"""Native metadata transport: synthetic WAL + mocked Docker, never production."""
from contextlib import ExitStack
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

import test_finance_eodhd_native_qualification as fixtures
import test_finance_govinfo_readonly_transport as docker_fixtures

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('native_metadata_transport',
        ROOT / 'scripts/diagnostics/finance-eodhd-qualification-readonly-transport.py')
driver = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(driver)


class QualificationTransportTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.NativeQualificationTests()
        self.fixture.setUp()
        self.package = {'baseline': self.fixture.baseline,
                        'captured': {**self.fixture.captured, 'result': {'scope': self.fixture.captured['result']['scope'],
                            'currentInventory': {
                                'stateColumns': {'research_operations': fixtures.scope.STATES['research_operations']},
                                'stateHeaders': {'research_operations': self.fixture.captured['result']['currentInventory']['stateHeaders']['research_operations']}}}},
                        'runtimeBaseline': self.fixture.runtime_base}
        self.report = {'format': 'finance-eodhd-native-metadata-source-v1', 'status': 'METADATA_CAPTURED',
                       'result': self.fixture.qualify()}
        self.fake = docker_fixtures.FakeDocker(driver.collector.encoded(self.report))
        helper = self.fake.helper
        def interactive():
            value = helper()
            value['Config']['OpenStdin'] = True
            return value
        self.fake.helper = interactive
        self.folder = Path(self.fixture.fixture.temporary.name) / 'evidence'
        self.folder.mkdir(mode=0o700)
        self.volume = driver.transport.volume_identity(self.fake.volume)
        self.api = driver.transport.api_identity(self.fake.api, self.volume)

    def tearDown(self):
        self.fixture.tearDown()

    def pins(self):
        stack = ExitStack()
        stack.enter_context(mock.patch.object(driver, 'inputs', return_value=(self.package, self.api)))
        stack.enter_context(mock.patch.object(driver.transport, 'private_directory', side_effect=lambda path: Path(path)))
        stack.enter_context(mock.patch.object(driver.previous, 'closed_identity', return_value=driver.previous.BASE_IDENTITY))
        return stack

    def stdin_call(self, *args, input_data, timeout):
        self.assertEqual(('start', '--attach', '--interactive', self.fake.cid), args)
        self.assertEqual(driver.collector.encoded(self.package) + b'\n', input_data)
        self.assertEqual(30, timeout)
        return self.fake.call('start', '--attach', self.fake.cid, mutation=True, timeout=timeout)

    def run_transport(self):
        with self.pins():
            return driver.run(self.folder, self.fake.call, self.stdin_call)

    def test_exact_isolated_helper_stops_and_both_after_identities_precede_receipt(self):
        receipt = self.run_transport()
        self.assertEqual('METADATA_QUALIFIED', receipt['status'])
        self.assertEqual(2, self.fake.api_reads)
        self.assertEqual(2, self.fake.volume_reads)
        self.assertTrue(self.fake.completed)
        self.assertFalse(receipt['bodyRowsExported'])
        create = next(args for args, _ in self.fake.calls if args[0] == 'create')
        self.assertIn('--interactive', create)
        self.assertIn('--read-only', create)
        self.assertEqual(1, create.count('--mount'))
        for path in self.folder.iterdir():
            self.assertEqual(0o600, path.stat().st_mode & 0o777)
        self.assertNotIn('never-publish', (self.folder / 'receipt.json').read_text())
        self.assertNotIn('unread-', (self.folder / 'source-result.json').read_text())

    def test_helper_generated_from_pinned_code_runs_same_single_synthetic_wal_snapshot(self):
        code = driver.helper_code(self.package, str(self.fixture.fixture.path))
        result = subprocess.run([sys.executable, '-I', '-B', '-c', code],
                                input=driver.collector.encoded(self.package) + b'\n',
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=True)
        self.assertEqual(b'', result.stderr)
        checked = driver.validate(result.stdout, self.package['baseline'])
        self.assertEqual('METADATA_QUALIFIED', checked['result']['status'])
        self.assertNotIn(b'unread-', result.stdout)
        self.assertLess(len(code.encode()), 120000)

    def test_helper_input_sha_mismatch_yields_safe_failure_without_source_values(self):
        code = driver.helper_code(self.package, str(self.fixture.fixture.path))
        body = driver.collector.encoded(self.package) + b'\n'
        result = subprocess.run([sys.executable, '-I', '-B', '-c', code], input=body.replace(b'baseline', b'baselinE', 1),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=True)
        report = driver.validate(result.stdout, self.package['baseline'])
        self.assertEqual('METADATA_INCOMPLETE', report['status'])
        self.assertNotIn(str(self.fixture.fixture.path), result.stdout.decode())
        self.assertNotIn(b'unread-', result.stdout)

    def test_changed_scope_is_saved_incomplete_with_after_identity_chain(self):
        self.fixture.writer.execute("INSERT INTO backtest_runs(run_id,market_revisions_json,feature_revision_id) VALUES('later',?,'feature-new')",
                                    (json.dumps([fixtures.NEW]),))
        self.fixture.writer.commit()
        self.report['result'] = self.fixture.qualify()
        self.fake.body = driver.collector.encoded(self.report)
        receipt = self.run_transport()
        self.assertEqual('OBSERVED_SCOPE_CHANGED', receipt['status'])
        self.assertEqual(2, self.fake.api_reads)
        self.assertFalse(receipt['bodyRowsExported'])

    def test_safe_failure_saved_only_after_helper_stopped_and_after_api_check(self):
        self.fake.body = driver.collector.encoded({'format': 'finance-eodhd-native-metadata-source-v1',
            'status': 'METADATA_INCOMPLETE', 'exceptionType': 'Incomplete',
            'frames': [{'function': 'qualify', 'line': 200}]})
        receipt = self.run_transport()
        self.assertEqual('METADATA_INCOMPLETE', receipt['status'])
        self.assertEqual(2, self.fake.api_reads)
        self.assertTrue(self.fake.completed)

    def test_api_drift_prevents_complete_receipt_even_on_structured_failure(self):
        self.fake.change_after = True
        self.fake.body = driver.collector.encoded({'format': 'finance-eodhd-native-metadata-source-v1',
            'status': 'METADATA_INCOMPLETE', 'exceptionType': 'Incomplete', 'frames': []})
        with self.assertRaisesRegex(driver.transport.Blocked, 'ApiOrVolumeChanged'):
            self.run_transport()
        self.assertTrue((self.folder / 'source-result.json').exists())
        self.assertFalse((self.folder / 'receipt.json').exists())

    def test_overlay_mount_on_api_db_rejects_before_helper_create(self):
        self.fake.api['Mounts'].append({'Type': 'bind', 'Source': '/private/other',
                                      'Destination': driver.transport.DATABASE, 'RW': True})
        with self.assertRaises(driver.transport.Blocked):
            self.run_transport()
        self.assertFalse(any(args[0] == 'create' for args, _ in self.fake.calls))

    def test_writable_helper_mount_is_rejected_before_start(self):
        def modify(value):
            value['Mounts'][0]['RW'] = True
        self.fake.modify_helper = modify
        with self.assertRaises(driver.transport.Blocked):
            self.run_transport()
        self.assertFalse(self.fake.completed)
        self.assertFalse((self.folder / 'receipt.json').exists())

    def test_incomplete_folder_cannot_be_automatically_reused(self):
        (self.folder / 'intent.json').write_text('{}')
        with self.assertRaisesRegex(driver.transport.Blocked, 'ExistingQualificationEvidence'):
            self.run_transport()
        self.assertEqual([], self.fake.calls)

    def test_uncertain_start_retains_intent_and_helper_no_retry_or_cleanup(self):
        self.fake.uncertain = True
        with self.assertRaises(docker_fixtures.transport.Uncertain):
            self.run_transport()
        self.assertTrue((self.folder / 'intent.json').exists())
        self.assertTrue((self.folder / 'helper-identity.json').exists())
        self.assertFalse((self.folder / 'receipt.json').exists())
        self.assertEqual(1, sum(args[0] == 'start' for args, _ in self.fake.calls))
        self.assertFalse(any(args[0] in ('rm', 'restart', 'stop', 'exec') for args, _ in self.fake.calls))

    def test_output_over_two_megabytes_is_rejected(self):
        with self.assertRaisesRegex(driver.transport.Blocked, 'QualificationOutputBudgetExceeded'):
            driver.validate(b' ' * 2_000_001, self.package['baseline'])

    def test_source_pins_reject_modified_qualifier_before_create(self):
        with self.pins(), mock.patch.object(driver.previous, 'checked_source', side_effect=ValueError('CodeChanged')):
            with self.assertRaises(ValueError):
                driver.run(self.folder, self.fake.call, self.stdin_call)
        self.assertEqual([], self.fake.calls)


if __name__ == '__main__':
    unittest.main()
