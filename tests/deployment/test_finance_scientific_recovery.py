"""Explicit stopped #181 recovery; synthetic files/SQLite and simulated Docker only."""
import copy
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import test_standard_deployment as standard
from test_finance_scientific_maintenance import receipt

d, OLD, NEW = standard.d, standard.OLD, standard.NEW
APP, OPS = '9' * 40, standard.REV
REAL_GIT_GUARD = d.git_guard


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.fx = standard.StandardTests(); self.fx.setUp(); self.addCleanup(self.fx.tearDown)
        self.dep = self.fx.dep
        self.dep.finance_latency_release = self.dep.finance_operational_release = True
        self.dep.finance_scientific_maintenance = True
        self.dep.release_roles = ('api',)
        self.dep.state = self.fx.root / '.local/state/bigbrain-standard'
        self.dep.state.mkdir(mode=0o700, parents=True)
        self.folder = self.dep.state / ('run-' + '0' * 32); self.folder.mkdir(mode=0o700)
        self.dep.folder = self.folder
        self.fx.runtime['api']['Config']['User'] = '1654:1654'
        self.fx.runtime['api']['State'].update(Running=False, Pid=0, FinishedAt='stopped', Restarting=False)
        volume = {'Type': 'volume', 'Name': d.PROJECT + '_finance-market-data',
                  'Source': '/synthetic/finance', 'Destination': '/finance-data', 'RW': True}
        self.fx.runtime['api']['Mounts'].append(volume)
        self.dep.originals = copy.deepcopy(self.fx.runtime)
        self.snapshot = {'unrelated': (OLD, 'unchanged', True, 'original')}
        self.dep.others.return_value = self.snapshot
        self.dep.other_snapshot = self.snapshot
        self.barrier = {'device': 1, 'inode': 2, 'mtimeNs': 3}
        c = self.fx.runtime['api']
        self.request = {'version': 1, 'run': self.folder.name, 'nonce': '1' * 32,
                        'revision': APP, 'schemaVersion': 99, 'files': list(d.SCIENTIFIC_FILES),
                        'subjectDevice': '8:2', 'volume': volume, 'startBarrier': self.barrier,
                        'api': {'id': c['Id'], 'image': c['Image'], 'fingerprint': d.fingerprint(c),
                                'startedAt': c['State']['StartedAt'], 'finishedAt': 'stopped'}}
        self.write('scientific-maintenance-request.json', self.request)
        self.request_hash = 'sha256:' + d.backup.digest(self.folder / 'scientific-maintenance-request.json')
        self.write_journal()
        self.write('runtime-baseline.json', d.runtime_baseline(self.dep.originals, self.snapshot))
        self.write('baseline.json', self.fx.config)
        (self.folder / 'source.tar').write_bytes(b'synthetic archive'); (self.folder / 'source.tar').chmod(0o600)
        (self.folder / 'api.Dockerfile').write_bytes(b'synthetic Dockerfile'); (self.folder / 'api.Dockerfile').chmod(0o600)
        self.provenance = {'archiveSha256': d.backup.digest(self.folder / 'source.tar'), 'bases': {},
                           'priorComposition': 'sha256:' + 'd' * 64, 'buildReceiptSha256': 'e' * 64,
                           'overviewReceiptSha256': 'f' * 64, 'priorRun': self.folder.name, 'forwardSha256': None}
        self.dep.provenance = self.provenance
        self.write('provenance.json', self.provenance)
        self.plan = {'mode': 'finance-regime-source-hold-api', 'priorRevision': OPS,
                     'roles': ['api'], 'changes': [], 'runtimeSettings': {}}
        manifest = {**self.plan, 'acceptedMain': APP,
                    'priorComposition': self.provenance['priorComposition'],
                    'priorBuildReceiptSha256': self.provenance['buildReceiptSha256'],
                    'priorOperationalReceiptSha256': self.provenance['overviewReceiptSha256']}
        self.write('latency-composition.json', manifest)
        self.digest = 'sha256:' + d.backup.digest(self.folder / 'latency-composition.json')
        images = {'api': NEW, 'web': OLD}
        self.build = {'revision': APP, 'images': images, 'sourceRevision': d.PR129_BASE,
                      'tree': 'synthetic-tree', 'archiveSha256': self.provenance['archiveSha256'],
                      'bases': {}, 'sdk': {'version': d.SDK_VERSION}, 'overviewSourceComposition': self.digest,
                      'runtime': {'dockerfileSha256': d.backup.digest(self.folder / 'api.Dockerfile')}}
        self.write('build.json', self.build)
        identity = {'containerId': c['Id'], 'image': OLD, 'revision': OPS}
        (self.folder / 'helper/output').mkdir(parents=True, mode=0o700)
        backup_folder = d.backup.run_backup(self.fx.roots, self.folder / 'helper/output/backups', identity, lambda: None)
        self.backup_manifest_hash = d.backup.verify_set(backup_folder)
        self.write(str(backup_folder.parent.parent.relative_to(self.folder) / 'result.json'),
                   {'backupId': backup_folder.name, 'manifestSha256': self.backup_manifest_hash,
                    'data': self.fx.offline_snapshot()})
        self.write('receipt.json', {'revision': APP, 'images': images,
                   'previous': {r: OLD for r in d.ROLES}, 'eodhdEnabledOptIn': False,
                   'backupPath': str(backup_folder.relative_to(self.folder)), 'backupId': backup_folder.name,
                   'backupManifestSha256': self.backup_manifest_hash})
        self.write('restartability.json', {'backupManifestSha256': self.backup_manifest_hash,
                   'isolation': 'network-none; no production mounts or ports; disposable backup copies',
                   'results': [{'role': 'api', 'purpose': p, 'image': i, 'starts': 2, 'status': 'PASS'}
                               for p, i in (('rollback', OLD), ('candidate', NEW))]})
        rollback = d.release_config(self.fx.config, {r: OLD for r in d.ROLES})
        release = d.release_config(self.fx.config, images)
        release['services']['api']['labels'] = {'org.opencontainers.image.revision': APP, d.MEDIA_COMPOSITE_LABEL: self.digest}
        self.write('rollback.json', rollback); self.write('release.json', release)
        self.root_body = json.dumps(receipt(self.request_hash)).encode()
        def info(image):
            return {'Id': image, 'Os': 'linux', 'Architecture': 'amd64', 'Config': {
                'Env': [], 'User': '1654:1654', 'Cmd': [], 'Entrypoint': [], 'WorkingDir': '/app',
                'Labels': {'org.opencontainers.image.revision': APP if image == NEW else OPS,
                           d.MEDIA_COMPOSITE_LABEL: self.digest}}}
        def compose(path, *args, **kwargs):
            value = self.fx.compose(path, *args, **kwargs)
            if args[0] == 'up':
                role = args[-1]
                labels = json.loads(path.read_text())['services'][role].get('labels', {})
                self.fx.runtime[role]['Config']['Labels'].update(labels)
                self.fx.runtime[role]['State']['Pid'] = 1234
            return value
        patches = [patch.object(d, 'SCIENTIFIC_RECOVERY_SOURCE', APP), patch.object(d, 'REGIME_SOURCE_HOLD_BASE', OPS),
                   patch.object(Path, 'home', return_value=self.fx.root),
                   patch.object(d.sys.stdin, 'isatty', return_value=True),
                   patch.object(d, 'scientific_block_identity', return_value=self.barrier),
                   patch.object(d, 'scientific_subject_device', return_value='8:2'),
                   patch.object(d, 'latency_source_contract', return_value=self.plan),
                   patch.object(d, 'git_guard', return_value=self.provenance),
                   patch.object(d, 'latency_prior_provenance', return_value=self.provenance),
                   patch.object(d, 'command', return_value=b'synthetic-tree\n'),
                   patch.object(d, 'image_info', side_effect=info),
                   patch.object(d, 'root_scientific_receipt', side_effect=lambda path: self.root_body),
                   patch.object(self.dep, 'configuration', return_value=self.fx.config),
                   patch.object(self.dep, 'compose', side_effect=compose),
                   patch.object(self.dep, 'restore_scientific_probes'),
                   patch.object(self.dep, 'prove_stopped_timesync')]
        for p in patches:
            p.start(); self.addCleanup(p.stop)

    def write(self, name, value):
        path = self.folder / name; path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value)); path.chmod(0o600)

    def write_journal(self, phase='MANUAL_REVIEW_REQUIRED'):
        rows = [{'phase': 'AWAITING_SCIENTIFIC_MAINTENANCE', 'requestSha256': self.request_hash},
                {'phase': phase, 'failure': {'operation': 'maintenance.api', 'kind': 'OSError', 'reason': 'OSError'}}]
        p = self.folder / 'journal.jsonl'; p.write_text(''.join(json.dumps(x) + '\n' for x in rows)); p.chmod(0o600)

    def assert_no_switch(self):
        self.assertFalse(any(kind == 'compose' and args[0] == 'up' for kind, args in self.fx.calls))
        self.assertFalse(self.fx.runtime['api']['State']['Running'])
        self.assertEqual(self.fx.runtime['api']['Image'], OLD)

    def test_complete_recovery_reuses_build_backup_probes_and_preserves_failed_prefix(self):
        before = (self.folder / 'journal.jsonl').read_bytes()
        request = (self.folder / 'scientific-maintenance-request.json').read_bytes()
        self.dep.resume_scientific_run(self.folder.name)
        self.assertTrue((self.folder / 'journal.jsonl').read_bytes().startswith(before))
        self.assertEqual((self.folder / 'scientific-maintenance-request.json').read_bytes(), request)
        self.assertEqual(self.fx.phases()[-1], 'PASS')
        self.assertEqual(self.fx.runtime['api']['Image'], NEW)
        self.dep.build_images.assert_not_called(); self.dep.backup_data.assert_not_called()
        self.dep.prove_restartability.assert_not_called()
        self.assertEqual(len([1 for kind, args in self.fx.calls if kind == 'compose' and args[0] == 'up']), 1)

    def test_absent_terminal_rejects_before_any_side_effect(self):
        with patch.object(d.sys.stdin, 'isatty', return_value=False):
            with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()
        self.assertFalse((self.folder / 'scientific-maintenance-resume.json').exists())

    def test_changed_request_rejected_without_switch(self):
        self.request['nonce'] = '2' * 32; self.write('scientific-maintenance-request.json', self.request)
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()

    def test_receipt_missing_or_incomplete_cannot_create_resume_intent(self):
        for result in ('missing', 'incomplete'):
            with self.subTest(result=result):
                value = receipt(self.request_hash); value['checks']['noFileHoldersOrLocks'] = False
                side_effect = FileNotFoundError() if result == 'missing' else lambda path: json.dumps(value).encode()
                with patch.object(d, 'root_scientific_receipt', side_effect=side_effect):
                    with self.assertRaises((d.Blocked, OSError)): self.dep.resume_scientific_run(self.folder.name)
                self.assert_no_switch()
                self.assertFalse((self.folder / 'scientific-maintenance-resume.json').exists())

    def test_wrong_journal_phase_and_other_pending_run_rejected(self):
        self.write_journal('PASS')
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()
        self.write_journal()
        other = self.dep.state / ('run-' + '3' * 32); other.mkdir(mode=0o700)
        p = other / 'journal.jsonl'; p.write_text('{"phase":"MANUAL_REVIEW_REQUIRED"}\n'); p.chmod(0o600)
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()

    def test_running_or_changed_stopped_api_rejected(self):
        self.fx.runtime['api']['State']['Running'] = True
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.fx.runtime['api']['State']['Running'] = False
        self.fx.runtime['api']['State']['FinishedAt'] = 'different'
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()

    def test_changed_backup_or_probe_evidence_rejected(self):
        value = json.loads((self.folder / 'restartability.json').read_text()); value['results'][0]['starts'] = 1
        self.write('restartability.json', value)
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()

    def test_failed_candidate_never_restarts_old_api_and_cannot_retry(self):
        self.fx.fail = ('health', 'api')
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertFalse(self.fx.runtime['api']['State']['Running'])
        calls = list(self.fx.calls)
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assertEqual(calls, self.fx.calls)
        self.assertFalse(any(kind == 'compose' and 'rollback.json' in str(args) for kind, args in calls))


    def test_configuration_provenance_and_other_service_drift_rejected(self):
        baseline = (self.folder / 'baseline.json').read_text()
        self.write('baseline.json', {'wrong': 'configuration'})
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()
        (self.folder / 'baseline.json').write_text(baseline)
        self.write('provenance.json', {**self.provenance, 'archiveSha256': 'changed'})
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()

    def test_symlink_hardlink_or_duplicate_evidence_rejected(self):
        original = (self.folder / 'build.json').read_text()
        (self.folder / 'build.json').write_text(original[:-1] + ',"revision":"changed"}')
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()
        (self.folder / 'build.json').write_text(original)
        import os
        os.link(self.folder / 'build.json', self.folder / 'hardlink')
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()
        (self.folder / 'hardlink').unlink()
        (self.folder / 'build.json').rename(self.folder / 'original-build')
        (self.folder / 'build.json').symlink_to(self.folder / 'original-build')
        with self.assertRaises((d.Blocked, d.backup.Blocked)): self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()

    def test_late_evidence_change_cannot_switch_and_keeps_failed_prefix(self):
        def changed():
            value = json.loads((self.folder / 'build.json').read_text())
            value['sdk']['version'] = 'changed'
            self.write('build.json', value)
        self.dep.prove_stopped_timesync.side_effect = changed
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')


    def forward_fixture(self):
        def write(path, value):
            path.write_text(json.dumps(value)); path.chmod(0o600)
        old = self.dep.state / ('run-' + 'a' * 32); old.mkdir(mode=0o700)
        for name in ('journal.jsonl', 'build.json', 'receipt.json', 'provenance.json',
                     'pr129-composition.json', 'source.tar', 'api.Dockerfile', 'baseline.json',
                     'release.json', 'rollback.json'):
            write(old / name, {'phase': 'MANUAL_REVIEW_REQUIRED'} if name == 'journal.jsonl' else {})
        operational = self.dep.state / ('run-' + 'b' * 32); operational.mkdir(mode=0o700)
        baseline, prior = {'originals': {}, 'others': {}}, {'priorRun': old.name}
        write(operational / 'journal.jsonl', {'phase': 'PASS'})
        write(operational / 'runtime-baseline.json', baseline)
        write(operational / 'provenance.json', prior)
        forward = self.dep.state / ('forward-' + 'c' * 32 + '.json')
        value = {'version': 1, 'decision': 'FORWARD_ONLY', 'priorRun': old.name,
                 'historical': {'status': 'NOT_VERIFIABLE', 'runtimeBaseline': 'UNKNOWN',
                     'otherServices': 'UNKNOWN', 'primaryException': 'UNKNOWN', 'recoveryException': 'UNKNOWN'},
                 'observedAtUtc': '2026-11-29T12:00:00+00:00',
                 'evidence': d.reconciliation_evidence(old), 'currentRuntime': baseline,
                 'currentProvenance': prior}
        self.provenance.update(priorRun=operational.name, operationalPriorRun=operational.name)
        def publish(value):
            write(forward, value)
            digest = d.backup.digest(forward)
            self.provenance['forwardSha256'] = digest
            self.write('provenance.json', self.provenance)
            write(operational / 'forward-reference.json', {'file': forward.name, 'sha256': digest,
                  'historicalStatus': 'NOT_VERIFIABLE'})
        publish(value)
        return old, operational, forward, value, publish

    def assert_recovery_rejected_before_intent(self):
        journal = (self.folder / 'journal.jsonl').read_bytes()
        with self.assertRaises((d.Blocked, d.backup.Blocked, OSError)):
            self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()
        self.assertFalse((self.folder / 'scientific-maintenance-resume.json').exists())
        self.dep.prove_stopped_timesync.assert_not_called()
        self.assertEqual((self.folder / 'journal.jsonl').read_bytes(), journal)

    def test_existing_forward_decision_allows_recovery_preserving_historical_unknown(self):
        old, operational, forward, value, publish = self.forward_fixture()
        paths = list(old.iterdir()) + list(operational.iterdir()) + [forward]
        retained = {p: p.read_bytes() for p in paths}
        self.dep.resume_scientific_run(self.folder.name)
        self.assertEqual(self.fx.phases()[-1], 'PASS')
        self.assertEqual({p: p.read_bytes() for p in paths}, retained)
        self.assertEqual(json.loads(forward.read_text())['historical']['status'], 'NOT_VERIFIABLE')
        self.assertEqual(len([1 for kind, args in self.fx.calls if kind == 'compose' and args[0] == 'up']), 1)

    def test_forward_reference_missing_changed_or_unsafe_blocks_before_intent(self):
        old, op, forward, value, publish = self.forward_fixture()
        ref = op / 'forward-reference.json'
        mutations = ('missing', 'hash', 'path', 'status', 'permission', 'forward_missing', 'forward_changed')
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                publish(value)
                if mutation == 'missing': ref.unlink()
                elif mutation == 'permission': ref.chmod(0o644)
                elif mutation == 'forward_missing': forward.unlink()
                elif mutation == 'forward_changed': forward.write_text('{}')
                else:
                    r = json.loads(ref.read_text())
                    if mutation == 'hash': r['sha256'] = '0' * 64
                    if mutation == 'path': r['file'] = '../forward-' + 'c' * 32 + '.json'
                    if mutation == 'status': r['historicalStatus'] = 'PASS'
                    ref.write_text(json.dumps(r))
                self.assert_recovery_rejected_before_intent()

    def test_rebound_forward_with_invalid_decision_evidence_or_baseline_blocks(self):
        old, op, forward, value, publish = self.forward_fixture()
        for mutation in ('decision', 'historical', 'evidence', 'runtime', 'provenance', 'active_run'):
            with self.subTest(mutation=mutation):
                changed = copy.deepcopy(value)
                if mutation == 'decision': changed['decision'] = 'RETRY'
                if mutation == 'historical': changed['historical']['runtimeBaseline'] = 'PASS'
                if mutation == 'evidence': changed['evidence']['receipt.json'] = '0' * 64
                if mutation == 'runtime': changed['currentRuntime'] = {'changed': True}
                if mutation == 'provenance': changed['currentProvenance'] = {'changed': True}
                if mutation == 'active_run': changed['priorRun'] = self.folder.name
                publish(changed)
                self.assert_recovery_rejected_before_intent()

    def test_changed_historical_file_and_missing_forward_binding_block(self):
        old, op, forward, value, publish = self.forward_fixture()
        original = (old / 'receipt.json').read_bytes()
        (old / 'receipt.json').write_text('{"changed":true}')
        self.assert_recovery_rejected_before_intent()
        (old / 'receipt.json').write_bytes(original)
        self.provenance['forwardSha256'] = None
        self.write('provenance.json', self.provenance)
        self.assert_recovery_rejected_before_intent()

    def test_forward_does_not_allow_unrelated_manual_or_building_runs(self):
        old, op, forward, value, publish = self.forward_fixture()
        other = self.dep.state / ('run-' + 'd' * 32); other.mkdir(mode=0o700)
        for phase in ('MANUAL_REVIEW_REQUIRED', 'BUILDING'):
            with self.subTest(phase=phase):
                p = other / 'journal.jsonl'; p.write_text(json.dumps({'phase': phase})); p.chmod(0o600)
                self.assert_recovery_rejected_before_intent()

    def test_forward_does_not_replace_current_request_phase_or_stopped_identity(self):
        old, op, forward, value, publish = self.forward_fixture()
        self.write_journal('PASS'); self.assert_recovery_rejected_before_intent(); self.write_journal()
        request = copy.deepcopy(self.request); request['nonce'] = 'e' * 32
        self.write('scientific-maintenance-request.json', request); self.assert_recovery_rejected_before_intent()
        self.write('scientific-maintenance-request.json', self.request)
        self.fx.runtime['api']['State']['FinishedAt'] = 'changed'
        self.assert_recovery_rejected_before_intent()

    def test_late_forward_change_blocks_without_old_api_restart(self):
        old, op, forward, value, publish = self.forward_fixture()
        self.dep.prove_stopped_timesync.side_effect = lambda: forward.write_text('{}')
        with self.assertRaises(d.Blocked): self.dep.resume_scientific_run(self.folder.name)
        self.assert_no_switch()
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertTrue((self.folder / 'scientific-maintenance-resume.json').exists())




class ExecutionSourceTests(unittest.TestCase):
    def run_guard(self, changed=None, remote=OPS, head=OPS, changed_plan=False, **modes):
        def command(args, **kwargs):
            if args[:2] == ['git', 'ls-remote']: return (remote + '\trefs/heads/main\n').encode()
            if args == ['git', 'rev-parse', 'HEAD']: return (head + '\n').encode()
            if args[:2] == ['git', 'status']: return b''
            if args[:2] == ['git', 'merge-base']: return b''
            if args[:2] == ['git', 'diff']: return b'\0'.join(x.encode() for x in (changed or [])) + (b'\0' if changed else b'')
            raise AssertionError(args)
        plan = lambda rev: {'priorRevision': OPS, 'scope': 'changed' if changed_plan and rev == OPS else 'same'}
        with patch.object(d, 'command', side_effect=command), patch.object(d, 'ci_green') as ci, \
             patch.object(d, 'SCIENTIFIC_RECOVERY_SOURCE', APP), \
             patch.object(d, 'latency_source_contract', side_effect=plan), \
             patch.object(d, 'latency_prior_provenance', return_value={'proof': 'retained'}):
            value = REAL_GIT_GUARD(APP, {r: {} for r in d.ROLES}, finance_latency_release=True,
                                   scientific_execution_revision=OPS, **modes)
            self.assertEqual(value, {'proof': 'retained'})
            self.assertEqual({call.args[0] for call in ci.call_args_list}, {APP, OPS})

    def test_only_accepted_execution_source_can_drive_unchanged_application(self):
        self.run_guard(changed=['scripts/deploy-standard.py', 'tests/deployment/test_finance_scientific_recovery.py'])

    def test_runtime_policy_workflow_and_unreviewed_paths_rejected(self):
        for path in ('src/BigBrain.Api/Program.cs', 'AGENTS.md', '.github/workflows/ci.yml', 'scripts/unreviewed.py'):
            with self.subTest(path=path), self.assertRaises(d.Blocked): self.run_guard(changed=[path])

    def test_remote_or_checkout_mismatch_rejected(self):
        for kwargs in ({'remote': '8' * 40}, {'head': '8' * 40}):
            with self.subTest(kwargs=kwargs), self.assertRaises(d.Blocked): self.run_guard(**kwargs)

    def test_changed_application_plan_and_other_release_modes_rejected(self):
        with self.assertRaises(d.Blocked): self.run_guard(changed_plan=True)
        for mode in ('media_release', 'media_followup', 'finance_ingress_release', 'finance_pr129_release',
                     'finance_overview_release', 'finance_operational_release'):
            with self.subTest(mode=mode), self.assertRaises(d.Blocked): self.run_guard(**{mode: True})


class TimesyncProofTests(unittest.TestCase):
    def run_proof(self, mutation=None, stdout=b'8:2:41ed\n'):
        import stat
        from types import SimpleNamespace
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            dep = d.Deployment(APP, {'api': NEW, 'web': OLD}, None, Path(tmp))
            dep.folder = Path(tmp)
            dep.originals = {'api': {'Id': 'stopped-api', 'Config': {'User': '1654:1654'}}}
            dep.config = {'services': {'api': {}}}
            identity = SimpleNamespace(st_dev=8, st_ino=2)
            class HostPath:
                def stat(self): return identity
                def __str__(self): return '/synthetic/time'
            hostpath = HostPath()
            c = {'Id': 'b' * 64, 'Image': NEW, 'Config': {'User': '1654:1654', 'Entrypoint': ['stat'],
                 'Cmd': ['-c', '%d:%i:%f', '/host-timesync']}, 'State': {'Running': False, 'ExitCode': 0},
                 'HostConfig': {'NetworkMode': 'none', 'ReadonlyRootfs': True, 'CapDrop': ['ALL'],
                    'SecurityOpt': ['no-new-privileges'], 'Memory': 32 * 1024 * 1024,
                    'MemorySwap': 32 * 1024 * 1024, 'NanoCpus': 100000000, 'PidsLimit': 8,
                    'RestartPolicy': {'Name': 'no'}},
                 'Mounts': [{'Type': 'bind', 'Source': str(hostpath), 'Destination': '/host-timesync',
                             'RW': False, 'Propagation': 'rprivate'}]}
            if mutation: mutation(c)
            calls = []
            self.last_calls = calls
            def docker(*args, **kwargs):
                calls.append(args)
                if args[0] == 'diff': return b'A /host-timesync\n'
                if args[0] == 'create': return (c['Id'] + '\n').encode()
                if args[0] == 'start': return stdout
                raise AssertionError(args)
            with patch.object(d, 'docker', side_effect=docker), patch.object(d, 'inspect', return_value=c), \
                 patch.object(d, 'timesync_host_identity', return_value=(hostpath, identity)):
                dep.prove_stopped_timesync()
            self.assertEqual(dep.timesync, (8, 2))
            self.assertFalse(any('dotnet' in args or 'up' in args for args in calls))
            return calls

    def test_non_api_uid_proof_uses_only_readonly_clock_bind_and_no_network(self):
        calls = self.run_proof()
        self.assertEqual([args[0] for args in calls], ['diff', 'create', 'start'])
        create = calls[1]
        self.assertEqual(create[create.index('--entrypoint') + 1], 'stat')
        self.assertIn('--read-only', create)
        self.assertIn('type=bind,source=/synthetic/time,target=/host-timesync,readonly,bind-propagation=rprivate', create)
        self.assertFalse(any('/finance-data' in value for value in create))

    def test_privilege_network_wrong_mount_user_or_entrypoint_rejected(self):
        changes = [lambda c: c['HostConfig'].update(Privileged=True),
                   lambda c: c['HostConfig'].update(NetworkMode='host'),
                   lambda c: c['HostConfig'].update(CapAdd=['SYS_ADMIN']),
                   lambda c: c['Mounts'][0].update(RW=True),
                   lambda c: c['Mounts'][0].update(Source='/unreviewed'),
                   lambda c: c['Config'].update(User='0'),
                   lambda c: c['Config'].update(Entrypoint=['dotnet'])]
        for i, change in enumerate(changes):
            with self.subTest(case=i):
                with self.assertRaises(d.Blocked): self.run_proof(change)
                self.assertFalse(any(args[0] == 'start' for args in self.last_calls))

    def test_wrong_device_or_failed_probe_cannot_pass(self):
        with self.assertRaises(d.Blocked): self.run_proof(stdout=b'9:2:41ed\n')
        with self.assertRaises(d.Blocked): self.run_proof(lambda c: c['State'].update(ExitCode=1))


class RetainedProbeTests(unittest.TestCase):
    def setUp(self):
        self.fx = RecoveryTests(); self.fx.setUp(); self.addCleanup(self.fx.doCleanups)
        self.dep, self.folder = self.fx.dep, self.fx.folder
        self.dep.sources = {'Mounts': []}
        self.dep.images = {'api': NEW, 'web': OLD}
        self.catalog = {}
        for purpose, image, cid in (('rollback', OLD, 'a' * 64), ('candidate', NEW, 'b' * 64)):
            name = 'synthetic-probe-' + purpose
            self.fx.write('probe-api-' + purpose + '/intent.json', {'name': name, 'image': image})
            self.fx.write('probe-api-' + purpose + '/identity.json', {'containerId': cid, 'image': image})
            self.catalog[cid] = {'Id': cid, 'Image': image, 'Name': '/' + name,
                'Config': {'User': '1654:1654', 'Labels': {'bigbrain.standard.probe': self.folder.name}},
                'State': {'Running': False, 'ExitCode': 0}, 'HostConfig': {
                    'NetworkMode': 'none', 'ReadonlyRootfs': True, 'CapDrop': ['ALL'],
                    'SecurityOpt': ['no-new-privileges']}, 'Mounts': []}

    def restore(self):
        def read(name): return json.loads(d.private_release_file(self.folder / name).read_text())
        with patch.object(d, 'inspect', side_effect=lambda cid: copy.deepcopy(self.catalog[cid])):
            d.Deployment.restore_scientific_probes(self.dep, read)

    def test_only_owned_stopped_isolated_probes_are_excluded_from_other_service_guard(self):
        self.restore()
        self.assertEqual(self.dep.probes, set(self.catalog))

    def test_running_wrong_image_or_privileged_probe_rejected(self):
        for field in ('running', 'image', 'privileged', 'network', 'owner', 'production-bind'):
            with self.subTest(field=field):
                before = copy.deepcopy(self.catalog)
                candidate = self.catalog['b' * 64]
                if field == 'running': candidate['State']['Running'] = True
                if field == 'image': candidate['Image'] = 'sha256:' + 'd' * 64
                if field == 'privileged': candidate['HostConfig']['Privileged'] = True
                if field == 'network': candidate['HostConfig']['NetworkMode'] = 'host'
                if field == 'owner': candidate['Config']['Labels']['bigbrain.standard.probe'] = 'different-run'
                if field == 'production-bind': candidate['Mounts'] = [{'Type': 'bind', 'Source': '/synthetic/production'}]
                with self.assertRaises(d.Blocked): self.restore()
                self.assertNotIn('b' * 64, self.dep.probes)
                self.catalog = before
                self.dep.probes.clear()

    def test_helper_must_match_prior_sources_image_and_exact_mounts(self):
        cid = 'c' * 64
        name = 'bigbrain-standard-backup-' + '4' * 32
        self.fx.write(name + '/intent.json', {'name': name, 'image': d.BACKUP_IMAGE, 'sources': self.dep.sources})
        self.fx.write(name + '/identity.json', {'containerId': cid, 'imageId': NEW})
        self.catalog[cid] = {'Id': cid, 'Image': NEW, 'Name': '/' + name,
            'Config': {'User': '1654:1654'}, 'State': {'Running': False, 'ExitCode': 0},
            'HostConfig': {'NetworkMode': 'none', 'CapDrop': ['ALL'], 'SecurityOpt': ['no-new-privileges']},
            'Mounts': []}
        with patch.object(d, 'image_info', return_value={'RepoDigests': [d.BACKUP_IMAGE]}):
            self.restore()
            self.assertIn(cid, self.dep.probes)
            self.catalog[cid]['Mounts'] = [{'Type': 'volume', 'Name': 'wrong', 'Source': '/wrong',
                                         'Destination': '/wrong', 'RW': True}]
            with self.assertRaises(d.Blocked): self.restore()


class EntryPointRegressionTests(unittest.TestCase):
    def test_imported_backup_helper_needs_no_cli_args_and_retains_real_backup(self):
        fx = standard.StandardTests(); fx.setUp(); self.addCleanup(fx.tearDown)
        for create_backup in (False, True):
            with self.subTest(backup=create_backup):
                home = fx.root / ('entry-helper-' + str(create_backup))
                request = {'sources': {}, 'baseline': fx.offline_snapshot(),
                           'backup': create_backup, 'identity': {'synthetic': True}}
                with patch.object(d.os, 'getuid', return_value=1654), \
                     patch.object(d.os, 'getgid', return_value=1654), \
                     patch.object(d.os, 'getgroups', return_value=[1654]), \
                     patch.object(d.os, 'umask'), \
                     patch.object(d.sqlite3, 'sqlite_version', '3.53.4'), \
                     patch.object(d, 'HELPER_HOME', home), \
                     patch.object(d.backup, 'sources', return_value=fx.roots), \
                     patch.object(d, 'data_snapshot', side_effect=lambda roots: fx.offline_snapshot()):
                    self.assertNotIn('args', d.__dict__)
                    d.backup_helper(request)
                result = json.loads((home / 'result.json').read_text())
                d.same_data(request['baseline'], result['data'])
                journal = [json.loads(row) for row in (home / 'journal.jsonl').read_text().splitlines()]
                self.assertEqual(journal[-1]['phase'], 'PASS')
                if create_backup:
                    folder = home / 'backups' / result['backupId']
                    self.assertEqual(d.backup.verify_set(folder), result['manifestSha256'])
                else:
                    self.assertEqual(set(result), {'data'})

    def test_invalid_resume_cli_scope_rejects_before_state_or_docker_access(self):
        base = ['deploy-standard.py', '--revision', OPS,
                '--resume-scientific-maintenance-run', 'run-' + '0' * 32]
        approved = ['--execute', '--finance-latency-release', '--finance-scientific-maintenance']
        invalid = [[], approved[:-1], approved + ['--compose', '/synthetic/compose.json'],
                   approved + ['--source-plan'], approved + ['--reconcile-run', 'other'],
                   approved + ['--reconciliation', '/synthetic/record.json'],
                   approved + ['--accept-historical-gap']]
        for arguments in invalid:
            with self.subTest(arguments=arguments), patch.object(d.sys, 'argv', base + arguments), \
                 patch.object(Path, 'home', side_effect=AssertionError('No state access')), \
                 patch.object(d, 'docker', side_effect=AssertionError('No Docker access')), \
                 patch.object(d, 'Deployment', side_effect=AssertionError('No deployment object')):
                with self.assertRaisesRegex(d.Blocked, 'ScientificRecoveryScopeInvalid'):
                    d.main()

    def test_valid_resume_cli_uses_existing_mutex_and_explicit_recovery_only(self):
        run = 'run-' + '0' * 32
        with standard.tempfile.TemporaryDirectory() as name:
            home = Path(name)
            argv = ['deploy-standard.py', '--revision', OPS, '--execute', '--finance-latency-release',
                    '--finance-scientific-maintenance', '--resume-scientific-maintenance-run', run]
            with patch.object(d.sys, 'argv', argv), patch.object(Path, 'home', return_value=home), \
                 patch.object(d.os, 'umask'), patch.object(d, 'Deployment') as constructor, \
                 patch.object(d, 'docker', side_effect=AssertionError('No Docker access')), \
                 patch('sys.stdout', new_callable=standard.io.StringIO):
                dep = constructor.return_value
                d.main()
                dep.resume_scientific_run.assert_called_once_with(run)
                dep.preflight.assert_not_called(); dep.execute.assert_not_called()
            self.assertTrue((home / '.local/state/bigbrain-web-deploy/lock').is_file())


if __name__ == '__main__':
    unittest.main()
