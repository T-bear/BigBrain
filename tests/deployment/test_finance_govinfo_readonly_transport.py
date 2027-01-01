"""Mocked Docker only. All native bytes come from the synthetic macro fixture."""
import copy
import importlib.util
import json
import os
from pathlib import Path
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


transport = module('govinfo_transport', ROOT / 'scripts/diagnostics/finance-govinfo-readonly-transport.py')
native = module('govinfo_fixture', ROOT / 'tests/deployment/test_finance_govinfo_native_export.py')


class FakeDocker:
    def __init__(self, body):
        self.body = body
        self.calls = []
        self.cid = 'd' * 64
        self.completed = False
        self.api_reads = 0
        self.volume_reads = 0
        self.change_after = False
        self.uncertain = False
        self.modify_helper = lambda value: None
        self.modify_later_api = lambda value: None
        self.volume = {'Name': transport.VOLUME, 'Driver': 'local', 'Scope': 'local', 'Options': None,
                       'CreatedAt': '2026-01-01T00:00:00Z',
                       'Mountpoint': '/var/lib/docker/volumes/' + transport.VOLUME + '/_data'}
        self.image = {'Id': 'sha256:' + 'c' * 64, 'RepoDigests': [transport.BACKUP_IMAGE],
                      'Config': {'Env': ['PATH=/usr/bin'], 'Volumes': None}}
        self.api = {'Id': 'a' * 64, 'Image': transport.API_IMAGE,
                    'State': {'Running': True, 'Restarting': False, 'Health': {'Status': 'healthy'},
                              'StartedAt': '2026-12-30T04:14:04.039500302Z'},
                    'Config': {'User': '1654:1654', 'Labels': {'org.opencontainers.image.revision': transport.API_REVISION},
                               'Env': ['Finance__Eodhd__DatabasePath=' + transport.DATABASE, 'Secret=never-publish']},
                    'Mounts': [{'Type': 'volume', 'Name': transport.VOLUME, 'Source': self.volume['Mountpoint'],
                                'Destination': '/finance-data', 'RW': True}]}

    def call(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        if args[:2] == ('volume', 'inspect'):
            self.volume_reads += 1
            return json.dumps([self.volume]).encode()
        if args == ('inspect', transport.API_NAME):
            self.api_reads += 1
            value = copy.deepcopy(self.api)
            if self.api_reads > 1:
                self.modify_later_api(value)
                if self.change_after:
                    value['Id'] = 'b' * 64
            return json.dumps([value]).encode()
        if args[:2] == ('image', 'inspect'):
            return json.dumps([self.image]).encode()
        if args[0] == 'create':
            self.name = args[args.index('--name') + 1]
            self.code = args[-1]
            return self.cid.encode() + b'\n'
        if args == ('inspect', self.cid):
            return json.dumps([self.helper()]).encode()
        if args == ('start', '--attach', self.cid):
            if self.uncertain:
                raise transport.Uncertain('SyntheticInterrupted')
            self.completed = True
            return self.body
        raise AssertionError('Unexpected mocked Docker operation')

    def helper(self):
        value = {'Id': self.cid, 'Name': '/' + self.name, 'Image': self.image['Id'],
                 'Config': {'User': '1654:1654', 'Entrypoint': ['python3'], 'Cmd': ['-I', '-B', '-c', self.code],
                            'Env': self.image['Config']['Env'], 'Volumes': None, 'ExposedPorts': None,
                            'Tty': False, 'OpenStdin': False},
                 'State': {'Running': False, 'Restarting': False, 'Pid': 0,
                           'Status': 'exited' if self.completed else 'created', 'ExitCode': 0,
                           'OOMKilled': False, 'Error': ''},
                 'Mounts': [{'Type': 'volume', 'Name': transport.VOLUME, 'Source': self.volume['Mountpoint'],
                             'Destination': '/finance-data', 'RW': False}],
                 'HostConfig': {'NetworkMode': 'none', 'ReadonlyRootfs': True, 'Privileged': False,
                                'CapDrop': ['ALL'], 'SecurityOpt': ['no-new-privileges'],
                                'Memory': 256 * 1024 * 1024, 'MemorySwap': 256 * 1024 * 1024,
                                'NanoCpus': 1_000_000_000, 'PidsLimit': 32,
                                'RestartPolicy': {'Name': 'no', 'MaximumRetryCount': 0},
                                'AutoRemove': False, 'LogConfig': {'Type': 'none', 'Config': {}},
                                'IpcMode': 'private'}}
        self.modify_helper(value)
        return value


class ReadonlyTransportTests(unittest.TestCase):
    def setUp(self):
        self.fixture = native.NativeExportTests()
        self.fixture.setUp()
        self.folder = self.fixture.root / 'transport'
        self.folder.mkdir(mode=0o700)
        self.body = native.exporter.export_bytes(self.fixture.path)
        self.fake = FakeDocker(self.body)

    def tearDown(self):
        self.fixture.tearDown()

    def run_transport(self, diagnostic=False):
        # The production operator is UID 1000. A CI runner can have another UID;
        # model that operator and only its synthetic evidence-directory owner.
        original_stat = Path.stat
        def operator_directory_stat(path, *args, **kwargs):
            info = original_stat(path, *args, **kwargs)
            if path == self.folder:
                fields = list(info)
                fields[4] = 1000
                return os.stat_result(fields)
            return info
        with mock.patch.object(transport.os, 'geteuid', return_value=1000):
            with mock.patch.object(Path, 'stat', operator_directory_stat):
                return transport.run(self.folder, self.fake.call, diagnostic=diagnostic)

    def test_operator_fixture_is_independent_of_runner_uid_and_directory_owner(self):
        original_stat = Path.stat
        def runner_directory_stat(path, *args, **kwargs):
            info = original_stat(path, *args, **kwargs)
            if path == self.folder:
                fields = list(info)
                fields[4] = 1001
                return os.stat_result(fields)
            return info
        with mock.patch.object(transport.os, 'geteuid', return_value=1001):
            with mock.patch.object(Path, 'stat', runner_directory_stat):
                self.assertEqual(1001, os.geteuid())
                self.assertEqual(1001, self.folder.stat().st_uid)
                self.assertEqual('PASS', self.run_transport()['status'])
                self.assertEqual(1001, os.geteuid())
                self.assertEqual(1001, self.folder.stat().st_uid)

    def test_production_directory_guard_still_rejects_nonoperator_uid(self):
        with mock.patch.object(transport.os, 'geteuid', return_value=1001):
            with self.assertRaisesRegex(transport.Blocked, 'EvidenceDirectoryInvalid'):
                transport.private_directory(self.folder)
        self.assertEqual([], self.fake.calls)

    def test_production_directory_guard_still_rejects_another_owner(self):
        original_stat = Path.stat
        def other_owner_stat(path, *args, **kwargs):
            info = original_stat(path, *args, **kwargs)
            if path == self.folder:
                fields = list(info)
                fields[4] = 1001
                return os.stat_result(fields)
            return info
        with mock.patch.object(transport.os, 'geteuid', return_value=1000):
            with mock.patch.object(Path, 'stat', other_owner_stat):
                with self.assertRaisesRegex(transport.Blocked, 'EvidenceDirectoryInvalid'):
                    transport.private_directory(self.folder)
        self.assertEqual([], self.fake.calls)

    def test_only_exact_readonly_helper_is_started_and_evidence_is_private(self):
        result = self.run_transport()
        self.assertEqual('PASS', result['status'])
        self.assertFalse(result['releaseAuthority'])
        self.assertEqual([7, 7, 1118], [item['rowCount'] for item in result['tables']])
        operations = [call[0][0] for call in self.fake.calls]
        self.assertEqual(['volume', 'inspect', 'image', 'create', 'inspect', 'start', 'inspect', 'volume', 'inspect'], operations)
        creation = next(args for args, _ in self.fake.calls if args[0] == 'create')
        self.assertIn('--read-only', creation)
        self.assertNotIn('--rm', creation)
        self.assertIn('type=volume,source=' + transport.VOLUME + ',target=/finance-data,readonly,volume-nocopy', creation)
        self.assertEqual(transport.BACKUP_IMAGE, creation[-5])
        self.assertEqual(30, next(kwargs['timeout'] for args, kwargs in self.fake.calls if args[0] == 'start'))
        for path in self.folder.iterdir():
            self.assertEqual(0o600, path.stat().st_mode & 0o777)
            self.assertNotIn(b'never-publish', path.read_bytes())
        self.assertEqual(self.body, (self.folder / 'native-package.json').read_bytes())

    def test_existing_intent_prevents_any_docker_operation(self):
        (self.folder / 'intent.json').write_text('{}')
        with self.assertRaises(transport.Blocked):
            self.run_transport()
        self.assertEqual([], self.fake.calls)

    def test_wrong_predecessor_refuses_before_mutation(self):
        self.fake.api['Config']['Labels']['org.opencontainers.image.revision'] = 'unknown'
        with self.assertRaisesRegex(transport.Blocked, 'ApiBaselineChanged'):
            self.run_transport()
        self.assertNotIn('create', [args[0] for args, _ in self.fake.calls])
        self.assertFalse((self.folder / 'intent.json').exists())

    def test_missing_database_path_is_unknown_and_refused(self):
        self.fake.api['Config']['Env'] = []
        with self.assertRaisesRegex(transport.Blocked, 'ApiDatabasePathChanged'):
            self.run_transport()
        self.assertNotIn('create', [args[0] for args, _ in self.fake.calls])

    def test_volume_source_drift_refuses_before_mutation(self):
        self.fake.volume['Mountpoint'] = '/different'
        with self.assertRaises(transport.Blocked):
            self.run_transport()
        self.assertNotIn('create', [args[0] for args, _ in self.fake.calls])

    def assert_api_shadow_refused(self, destination):
        self.fake.api['Mounts'].append({'Type': 'bind', 'Source': '/different-data',
                                        'Destination': destination, 'RW': True})
        with self.assertRaises(transport.Blocked):
            self.run_transport()
        self.assertNotIn('create', [args[0] for args, _ in self.fake.calls])
        self.assertFalse((self.folder / 'intent.json').exists())

    def test_extra_db_mount_blocks_before_create(self):
        self.assert_api_shadow_refused(transport.DATABASE)

    def test_extra_wal_mount_blocks_before_create(self):
        self.assert_api_shadow_refused(transport.DATABASE + '-wal')

    def test_extra_shm_mount_blocks_before_create(self):
        self.assert_api_shadow_refused(transport.DATABASE + '-shm')

    def test_parent_alias_mount_blocks_before_create(self):
        self.assert_api_shadow_refused('/finance-data/subdirectory/..')

    def test_root_ancestor_mount_blocks_before_create(self):
        self.assert_api_shadow_refused('/')

    def test_normalized_db_destination_alias_blocks_before_create(self):
        self.assert_api_shadow_refused('//finance-data/other/../eodhd-market-memory.db')

    def test_normalized_wal_destination_alias_blocks_before_create(self):
        self.assert_api_shadow_refused('/finance-data//./eodhd-market-memory.db-wal')

    def test_normalized_root_alias_mount_blocks_before_create(self):
        self.assert_api_shadow_refused('/finance-data/../')

    def test_unknown_relative_mount_namespace_blocks_before_create(self):
        self.assert_api_shadow_refused('finance-data/eodhd-market-memory.db')

    def test_sibling_namespace_does_not_shadow_finance_files(self):
        self.fake.api['Mounts'].append({'Type': 'volume', 'Name': 'unrelated', 'Source': '/unrelated',
                                        'Destination': '/finance-data-other', 'RW': True})
        self.assertEqual('PASS', self.run_transport()['status'])

    def test_after_export_shadow_mount_drift_prevents_publication(self):
        self.fake.modify_later_api = lambda value: value['Mounts'].append(
            {'Type': 'bind', 'Source': '/different-data', 'Destination': transport.DATABASE + '-wal', 'RW': True})
        with self.assertRaisesRegex(transport.Blocked, 'ApiFinanceFilesShadowed'):
            self.run_transport()
        self.assertEqual(1, sum(args[0] == 'start' for args, _ in self.fake.calls))
        self.assertFalse((self.folder / 'native-package.json').exists())
        self.assertFalse((self.folder / 'receipt.json').exists())

    def test_isolation_drift_blocks_before_start_retaining_identity(self):
        self.fake.modify_helper = lambda value: value['HostConfig'].update(ReadonlyRootfs=False)
        with self.assertRaisesRegex(transport.Blocked, 'HelperIsolationChanged'):
            self.run_transport()
        self.assertNotIn('start', [args[0] for args, _ in self.fake.calls])
        self.assertTrue((self.folder / 'intent.json').exists())
        self.assertTrue((self.folder / 'helper-identity.json').exists())
        self.assertFalse((self.folder / 'receipt.json').exists())

    def test_any_extra_mount_or_writable_finance_mount_blocks(self):
        self.fake.modify_helper = lambda value: value['Mounts'].append({'Destination': '/var/run/docker.sock'})
        with self.assertRaisesRegex(transport.Blocked, 'HelperMountsChanged'):
            self.run_transport()
        self.assertNotIn('start', [args[0] for args, _ in self.fake.calls])

    def test_writable_finance_mount_blocks_before_start(self):
        self.fake.modify_helper = lambda value: value['Mounts'][0].update(RW=True)
        with self.assertRaisesRegex(transport.Blocked, 'HelperMountsChanged'):
            self.run_transport()
        self.assertNotIn('start', [args[0] for args, _ in self.fake.calls])

    def test_network_or_extra_capability_blocks_before_start(self):
        self.fake.modify_helper = lambda value: value['HostConfig'].update(NetworkMode='host', CapAdd=['SYS_ADMIN'])
        with self.assertRaisesRegex(transport.Blocked, 'HelperIsolationChanged'):
            self.run_transport()
        self.assertNotIn('start', [args[0] for args, _ in self.fake.calls])

    def test_nonzero_helper_exit_prevents_publication(self):
        def fail_exit(value):
            if self.fake.completed:
                value['State']['ExitCode'] = 1
        self.fake.modify_helper = fail_exit
        with self.assertRaisesRegex(transport.Blocked, 'HelperExportFailed'):
            self.run_transport()
        self.assertFalse((self.folder / 'native-package.json').exists())
        self.assertFalse((self.folder / 'receipt.json').exists())

    def test_timeout_retains_intent_without_retry_or_container_removal(self):
        self.fake.uncertain = True
        with self.assertRaises(transport.Uncertain):
            self.run_transport()
        self.assertEqual(1, sum(args[0] == 'start' for args, _ in self.fake.calls))
        self.assertFalse((self.folder / 'receipt.json').exists())
        self.assertNotIn('rm', [args[0] for args, _ in self.fake.calls])
        self.assertNotIn('restart', [args[0] for args, _ in self.fake.calls])

    def test_runtime_changes_during_read_prevent_publication(self):
        self.fake.change_after = True
        with self.assertRaisesRegex(transport.Blocked, 'ApiOrVolumeChangedDuringRead'):
            self.run_transport()
        self.assertFalse((self.folder / 'native-package.json').exists())
        self.assertFalse((self.folder / 'receipt.json').exists())

    def test_corrupt_or_partial_package_has_no_success_receipt(self):
        value = json.loads(self.body)
        value['tables'][2]['sha256'] = '0' * 64
        self.fake.body = json.dumps(value).encode()
        with self.assertRaisesRegex(transport.Blocked, 'NativePackageHashChanged'):
            self.run_transport()
        self.assertFalse((self.folder / 'native-package.json').exists())
        self.assertFalse((self.folder / 'receipt.json').exists())

    def test_exporter_hash_drift_prevents_all_docker_calls(self):
        with mock.patch.object(transport, 'EXPORT_SHA', '0' * 64):
            with self.assertRaisesRegex(transport.Blocked, 'ExporterCodeChanged'):
                self.run_transport()
        self.assertEqual([], self.fake.calls)

    def test_bad_image_pin_prevents_creation(self):
        self.fake.image['RepoDigests'] = ['python:latest']
        with self.assertRaisesRegex(transport.Blocked, 'HelperImageInvalid'):
            self.run_transport()
        self.assertNotIn('create', [args[0] for args, _ in self.fake.calls])

    def test_cli_environment_cannot_select_another_daemon(self):
        result = subprocess.CompletedProcess([], 0, stdout=b'[]', stderr=b'')
        with mock.patch.dict(os.environ, {'DOCKER_HOST': 'tcp://untrusted', 'DOCKER_CONTEXT': 'other',
                                        'DOCKER_CONFIG': '/other', 'COMPOSE_FILE': '/other'}):
            with mock.patch.object(transport.subprocess, 'run', return_value=result) as process:
                transport.docker('inspect', 'example')
        args, kwargs = process.call_args
        self.assertEqual(['docker', '--host', 'unix:///var/run/docker.sock', 'inspect', 'example'], args[0])
        self.assertFalse(any(key.startswith(('DOCKER_', 'COMPOSE_')) for key in kwargs['env']))

    def test_subprocess_mutation_timeout_is_uncertain(self):
        with mock.patch.object(transport.subprocess, 'run', side_effect=subprocess.TimeoutExpired('docker', 30)):
            with self.assertRaises(transport.Uncertain):
                transport.docker('start', 'example', mutation=True)

    def test_raw_stderr_or_exception_details_are_not_exposed(self):
        with mock.patch.object(sys, 'argv',
                               ['transport', '--evidence-directory', str(self.folder)]):
            with mock.patch.object(transport, 'run', side_effect=RuntimeError('secret-token')):
                with self.assertRaises(SystemExit) as failure:
                    transport.main()
        self.assertNotIn('secret-token', str(failure.exception))


if __name__ == '__main__':
    unittest.main()
