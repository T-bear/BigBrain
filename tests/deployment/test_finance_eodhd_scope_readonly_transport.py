"""Small closed/WAL fixtures and mocked Docker only; no actual source capture."""
from contextlib import ExitStack
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


scope_transport = module('eodhd_transport', ROOT / 'scripts/diagnostics/finance-eodhd-scope-readonly-transport.py')
scope_fixture = module('scope_fixture', ROOT / 'tests/deployment/test_finance_eodhd_delta_scope.py')
docker_fixture = module('docker_fixture', ROOT / 'tests/deployment/test_finance_govinfo_readonly_transport.py')


class EodhdScopeTransportTests(unittest.TestCase):
    def setUp(self):
        self.fixture = scope_fixture.EodhdScopeTests()
        self.fixture.setUp()
        self.root = Path(self.fixture.temporary.name)
        self.baseline_folder = self.root / 'baseline'
        self.baseline_folder.mkdir(mode=0o700)
        self.baseline_path = self.baseline_folder / 'qualified-schema99.db'
        target = sqlite3.connect(self.baseline_path)
        self.fixture.writer.backup(target)
        target.close()
        self.baseline_path.chmod(0o600)
        self.identity = scope_transport.closed_identity(self.baseline_path)
        self.base_sha = hashlib.sha256(self.baseline_path.read_bytes()).hexdigest()
        self.complete = {'status': 'COMPLETE', 'schemaVersion': 99, 'workingCopySha256': self.base_sha,
                         'workingCopyIdentity': list(self.identity), 'nativeComparison': {'nativeMetadataMatch': True}}
        body = json.dumps(self.complete).encode()
        complete_path = self.baseline_folder / 'complete.json'
        complete_path.write_bytes(body)
        complete_path.chmod(0o600)
        self.complete_sha = hashlib.sha256(body).hexdigest()
        self.fixture.append_qualified()
        self.report = {'format': 'finance-eodhd-scope-source-v1', 'status': 'SCOPE_CAPTURED',
                       'result': self.fixture.capture()}
        self.fake = docker_fixture.FakeDocker(json.dumps(self.report).encode())
        self.fake.stdin_open = True
        original_helper = self.fake.helper
        def interactive_helper():
            value = original_helper()
            value['Config']['OpenStdin'] = self.fake.stdin_open
            return value
        self.fake.helper = interactive_helper
        self.input_calls = []
        self.folder = self.root / 'evidence'
        self.folder.mkdir(mode=0o700)

    def tearDown(self):
        self.fixture.tearDown()

    def pins(self):
        stack = ExitStack()
        for key, value in {'BASE_FOLDER': self.baseline_folder, 'BASE_SHA': self.base_sha,
                           'BASE_IDENTITY': self.identity, 'BASE_COMPLETE_SHA': self.complete_sha}.items():
            stack.enter_context(mock.patch.object(scope_transport, key, value))
        return stack

    def run_transport(self):
        # The unchanged 4a1c operator-directory guard has its own UID-portability
        # tests. Mock that boundary here; retain real private-file baseline checks.
        with self.pins():
            with mock.patch.object(scope_transport.transport, 'private_directory', side_effect=lambda path: Path(path)):
                return scope_transport.run(self.folder, self.fake.call, self.stdin_call)

    def stdin_call(self, *args, input_data, timeout=30):
        self.input_calls.append((args, input_data))
        self.assertEqual(('start', '--attach', '--interactive', self.fake.cid), args)
        return self.fake.call('start', '--attach', self.fake.cid, mutation=True, timeout=timeout)

    def baseline_bytes(self, baseline=None):
        return scope_transport.collector.encoded(baseline or self.fixture.baseline) + b'\n'

    def test_closed_baseline_inventory_reuses_receipt_without_full_file_rehash(self):
        with self.pins():
            result = scope_transport.baseline_inventory()
        self.assertEqual(self.fixture.baseline, result)
        self.assertEqual(self.identity, scope_transport.closed_identity(self.baseline_path))

    def test_stale_baseline_metadata_refuses_before_helper_creation(self):
        info = self.baseline_path.stat()
        os.utime(self.baseline_path, ns=(info.st_atime_ns, info.st_mtime_ns + 1000000))
        with self.assertRaisesRegex(scope_transport.transport.Blocked, 'ClosedBaselineChanged'):
            self.run_transport()
        self.assertEqual([], self.fake.calls)

    def test_helper_executes_one_wal_snapshot_without_body_values(self):
        source = (ROOT / 'scripts/diagnostics/finance-eodhd-delta-scope.py').read_text()
        code = scope_transport.helper_code(self.fixture.baseline, source, str(self.fixture.path))
        result = subprocess.run([sys.executable, '-I', '-B', '-c', code], check=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, input=self.baseline_bytes())
        self.assertEqual(b'', result.stderr)
        parsed = scope_transport.validate_result(result.stdout, self.fixture.baseline)
        self.assertEqual([scope_fixture.NEW], parsed['scope']['newEodhdRevisionCandidates'])
        self.assertNotIn(b'unread-old-or-new-body', result.stdout)

    def test_failed_helper_reports_type_and_frames_without_private_path(self):
        source = (ROOT / 'scripts/diagnostics/finance-eodhd-delta-scope.py').read_text()
        missing = self.root / 'private-sensitive-source.db'
        code = scope_transport.helper_code(self.fixture.baseline, source, str(missing))
        result = subprocess.run([sys.executable, '-I', '-B', '-c', code], check=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, input=self.baseline_bytes())
        report = json.loads(result.stdout)
        self.assertEqual('SCOPE_INCOMPLETE', report['status'])
        self.assertEqual('FileNotFoundError', report['exceptionType'])
        self.assertNotIn(b'private-sensitive-source', result.stdout)
        self.assertNotIn(b'No such file', result.stdout)
        self.assertEqual(b'', result.stderr)

    def test_readonly_arguments_and_root_inventory_consumer_hash_contract(self):
        receipt = self.run_transport()
        self.assertEqual('SCOPE_CAPTURED', receipt['status'])
        self.assertFalse(receipt['fullNativeRowsExported'])
        creation = next(args for args, _ in self.fake.calls if args[0] == 'create')
        self.assertIn('--read-only', creation)
        self.assertIn('--interactive', creation)
        self.assertEqual(1, len(self.input_calls))
        self.assertEqual(len(self.input_calls[0][1]), receipt['inputBytes'])
        self.assertEqual(hashlib.sha256(self.input_calls[0][1]).hexdigest(), receipt['baselineInventorySha256'])
        self.assertNotIn('--rm', creation)
        self.assertIn('type=volume,source=' + scope_transport.transport.VOLUME
                      + ',target=/finance-data,readonly,volume-nocopy', creation)
        saved = self.folder / 'source-result.json'
        self.assertEqual(self.fake.body, saved.read_bytes())
        stored = json.loads(saved.read_bytes())
        inventory = stored['result']['currentInventory']
        contract = receipt['sourceInventory']
        self.assertEqual(hashlib.sha256(saved.read_bytes()).hexdigest(), contract['packageSha256'])
        self.assertEqual(hashlib.sha256(scope_transport.collector.encoded(inventory)).hexdigest(),
                         contract['inventorySha256'])
        self.assertEqual(['result', 'currentInventory'], contract['inventoryFieldPath'])
        persisted_receipt = json.loads((self.folder / 'receipt.json').read_bytes())
        persisted_contract = persisted_receipt['sourceInventory']['queryContract']
        canonical = json.dumps(persisted_contract, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), contract['queryContractSha256'])
        connection = self.fixture.read_connection()
        try:
            actual = scope_transport.collector.inventory(connection)
            self.assertEqual(scope_transport.collector.encoded(inventory), scope_transport.collector.encoded(actual))
        finally:
            connection.close()
        for path in self.folder.iterdir():
            self.assertEqual(0o600, path.stat().st_mode & 0o777)
            self.assertNotIn(b'never-publish', path.read_bytes())

    def test_incompressible_baseline_over_128k_uses_stdin_not_code_argument(self):
        large = dict(self.fixture.baseline)
        large['testOnlyPadding'] = os.urandom(180000).hex()
        body = self.baseline_bytes(large)
        self.assertGreater(len(body), 131072)
        source = (ROOT / 'scripts/diagnostics/finance-eodhd-delta-scope.py').read_text()
        code = scope_transport.helper_code(large, source, str(self.fixture.path))
        self.assertLess(len(code.encode()), 120000)
        self.assertNotIn(large['testOnlyPadding'], code)
        result = subprocess.run([sys.executable, '-I', '-B', '-c', code], input=body, check=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        self.assertEqual('SCOPE_CAPTURED', json.loads(result.stdout)['status'])
        self.assertEqual(b'', result.stderr)

    def test_baseline_input_retains_two_mb_cap_despite_larger_header_guard(self):
        large = dict(self.fixture.baseline)
        large['testOnlyPadding'] = 'x' * 2000001
        source = (ROOT / 'scripts/diagnostics/finance-eodhd-delta-scope.py').read_text()
        with self.assertRaisesRegex(scope_transport.transport.Blocked, 'BaselineInputBudgetExceeded'):
            scope_transport.helper_code(large, source)

    def test_partial_or_wrong_stdin_hash_is_structured_incomplete(self):
        source = (ROOT / 'scripts/diagnostics/finance-eodhd-delta-scope.py').read_text()
        code = scope_transport.helper_code(self.fixture.baseline, source, str(self.fixture.path))
        body = self.baseline_bytes()
        for invalid in (body[:-1], b'x' + body[1:]):
            with self.subTest(length=len(invalid)):
                result = subprocess.run([sys.executable, '-I', '-B', '-c', code], input=invalid, check=True,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
                self.assertEqual('SCOPE_INCOMPLETE', json.loads(result.stdout)['status'])
                self.assertEqual(b'', result.stderr)

    def test_missing_stdin_profile_is_rejected_before_start(self):
        self.fake.stdin_open = False
        with self.assertRaisesRegex(scope_transport.transport.Blocked, 'ScopeStdinConfigurationChanged'):
            self.run_transport()
        self.assertEqual([], self.input_calls)

    def test_stdin_docker_call_keeps_fixed_daemon_and_cleans_context_environment(self):
        response = subprocess.CompletedProcess([], 0, stdout=b'{}', stderr=b'')
        with mock.patch.dict(os.environ, {'DOCKER_HOST': 'tcp://untrusted', 'COMPOSE_FILE': '/other'}):
            with mock.patch.object(scope_transport.subprocess, 'run', return_value=response) as call:
                scope_transport.docker_stdin('start', '--attach', '--interactive', 'helper', input_data=b'baseline')
        args, kwargs = call.call_args
        self.assertEqual(['docker', '--host', 'unix:///var/run/docker.sock', 'start', '--attach', '--interactive', 'helper'], args[0])
        self.assertEqual(b'baseline', kwargs['input'])
        self.assertFalse(any(key.startswith(('DOCKER_', 'COMPOSE_')) for key in kwargs['env']))

    def test_failed_scope_keeps_structured_result_but_no_success_receipt(self):
        self.fake.body = json.dumps({'format': 'finance-eodhd-scope-source-v1', 'status': 'SCOPE_INCOMPLETE',
                                     'exceptionType': 'ValueError', 'frames': [{'function': 'need', 'line': 1}]}).encode()
        with self.assertRaisesRegex(scope_transport.transport.Blocked, 'SourceScopeIncomplete'):
            self.run_transport()
        self.assertTrue((self.folder / 'source-result.json').exists())
        self.assertTrue((self.folder / 'intent.json').exists())
        self.assertFalse((self.folder / 'receipt.json').exists())

    def test_isolation_drift_blocks_before_source_start(self):
        self.fake.modify_helper = lambda value: value['Mounts'][0].update(RW=True)
        with self.assertRaisesRegex(scope_transport.transport.Blocked, 'HelperMountsChanged'):
            self.run_transport()
        self.assertNotIn('start', [args[0] for args, _ in self.fake.calls])

    def test_api_change_after_capture_has_no_success_receipt(self):
        self.fake.change_after = True
        with self.assertRaisesRegex(scope_transport.transport.Blocked, 'ApiOrVolumeChangedDuringScopeRead'):
            self.run_transport()
        self.assertTrue((self.folder / 'source-result.json').exists())
        self.assertFalse((self.folder / 'receipt.json').exists())

    def test_uncertain_start_is_retained_without_retry_or_removal(self):
        self.fake.uncertain = True
        with self.assertRaises(docker_fixture.transport.Uncertain):
            self.run_transport()
        self.assertEqual(1, sum(args[0] == 'start' for args, _ in self.fake.calls))
        self.assertNotIn('rm', [args[0] for args, _ in self.fake.calls])
        self.assertTrue((self.folder / 'intent.json').exists())
        self.assertFalse((self.folder / 'receipt.json').exists())

    def test_load_executes_verified_bytes_even_if_path_is_replaced_after_hash(self):
        path = self.root / 'code.py'
        approved = b"VALUE='approved-bytes'\n"
        path.write_bytes(b"VALUE='unverified-path-replacement'\n")
        with mock.patch.object(scope_transport, 'checked_source', return_value=(path, approved)):
            result = scope_transport.load('code.py', hashlib.sha256(approved).hexdigest())
        self.assertEqual('approved-bytes', result.VALUE)
        self.assertIn(b'unverified-path-replacement', path.read_bytes())

    def test_checked_source_reads_once_and_returns_the_pinned_body(self):
        path = self.root / 'code.py'
        approved = b"VALUE='approved-bytes'\n"
        replacement = b"VALUE='unverified-second-read'\n"
        path.write_bytes(approved)
        original = Path.read_bytes
        calls = []
        def change_after_read(value):
            body = original(value)
            if value == path:
                calls.append(value)
                value.write_bytes(replacement)
            return body
        with mock.patch.object(scope_transport, '__file__', str(self.root / 'transport.py')):
            with mock.patch.object(Path, 'read_bytes', change_after_read):
                actual_path, body = scope_transport.checked_source('code.py', hashlib.sha256(approved).hexdigest())
        self.assertEqual(path, actual_path)
        self.assertEqual(approved, body)
        self.assertEqual(1, len(calls))
        self.assertEqual(replacement, path.read_bytes())


if __name__ == '__main__':
    unittest.main()
