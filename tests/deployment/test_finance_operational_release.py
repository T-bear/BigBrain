"""PR139 follow-up: synthetic receipts, SQLite and Docker; never production access."""
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from test_standard_deployment import d, container, OLD, NEW, REV
from test_finance_pr129_release import git
import test_finance_pr129_release as prior
import test_standard_deployment as standard


class SourceTests(unittest.TestCase):
    def test_exact_four_file_delta_from_completed_overview(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(d, 'command', side_effect=lambda a, **kw: git(*a[1:])):
            root = Path(tmp)
            trees = []
            for mode, revision in (('finance_overview_release', d.OPERATIONAL_RUNTIME),
                                   ('finance_operational_release', d.OPERATIONAL_SOURCE)):
                folder = root / mode; folder.mkdir()
                source = folder / 'source'; source.mkdir()
                with tarfile.open(fileobj=io.BytesIO(git('archive', d.PR129_BASE))) as bundle:
                    bundle.extractall(source, filter='data')
                dep = d.Deployment(revision, {}, None, root, **{mode: True}); dep.folder = folder
                dep.provenance = dict(buildReceiptSha256='a'*64, webReceiptSha256='b'*64,
                                     overviewReceiptSha256='c'*64, priorComposition=OLD)
                dep.overview_source_overlay(source)
                trees.append({str(p.relative_to(source)): p.read_bytes() for p in source.rglob('*') if p.is_file()})
            before, after = trees
            paths = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
            self.assertEqual(paths, {'src/BigBrain.Api/Finance/' + p for p in d.OPERATIONAL_BLOBS})
            plan = d.operational_source_contract(d.OPERATIONAL_SOURCE)
            for p in paths:
                self.assertEqual(d.blob_id(after[p]), plan['changes'][p]['afterBlob'])
                self.assertEqual(d.blob_id(git('show', d.OPERATIONAL_SOURCE + ':' + p)), plan['changes'][p]['acceptedBlob'])
            cadence = after['src/BigBrain.Api/Finance/FinanceProspectiveCadence.cs']
            self.assertNotIn(b'shadow.Invalidated', cadence)
            self.assertIn(b'var invalidated = Scalar(connection,', cadence)
            self.assertEqual(dep.overview_digest, 'sha256:' + d.backup.digest(folder / 'operational-composition.json'))

    def test_source_plan_never_reads_runtime(self):
        with patch.object(sys, 'argv', ['deploy-standard.py', '--revision', d.OPERATIONAL_SOURCE,
                                      '--finance-operational-release', '--source-plan']), \
             patch.object(d, 'command', side_effect=lambda a, **kw: git(*a[1:])), \
             patch.object(d, 'docker', side_effect=AssertionError('No Docker')), \
             patch.object(d.Deployment, 'preflight', side_effect=AssertionError('No runtime')), \
             patch('sys.stdout', new_callable=io.StringIO) as out:
            d.main()
        self.assertEqual(len(json.loads(out.getvalue())['changes']), 4)

    def test_source_drift_and_conflicting_modes_block(self):
        with self.assertRaisesRegex(d.Blocked, 'ReleaseModesConflict'):
            d.Deployment(REV, {}, None, Path('/unused'), enable_deterministic_scheduler=True)
        for mode in ('finance_overview_release', 'finance_pr129_release', 'finance_ingress_release', 'media_release', 'media_followup'):
            with self.subTest(mode=mode), self.assertRaisesRegex(d.Blocked, 'ReleaseModesConflict'):
                d.Deployment(REV, {}, None, Path('/unused'), finance_operational_release=True, **{mode: True})
        with patch.object(d, 'command', side_effect=[b'', b'src/BigBrain.Api/Program.cs']):
            with self.assertRaisesRegex(d.Blocked, 'OperationalSourceChanged'):
                d.operational_source_contract(REV)
        with patch.object(d, 'git_file', return_value=b'unreviewed'):
            with self.assertRaisesRegex(d.Blocked, 'OperationalBlobChanged'):
                list(d.operational_changes())


class ProvenanceTests(unittest.TestCase):
    write = prior.ProvenanceTests.write

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.state = self.home / '.local/state/bigbrain-standard'; self.state.mkdir(parents=True, mode=0o700)
        self.folder = self.state / ('run-' + 'e'*32); self.folder.mkdir(mode=0o700)
        self.originals = {r: container(r) for r in d.ROLES}
        self.bases = {**d.OVERVIEW_BASES,
                      d.SDK_REPOSITORY + ':' + d.SDK_VERSION: d.SDK_REPOSITORY + '@sha256:' + '1'*64,
                      d.RUNTIME_REPOSITORY + ':10.0': d.RUNTIME_REPOSITORY + '@sha256:' + '2'*64}
        self.prior = dict(bases=self.bases, buildReceiptSha256='a'*64, webReceiptSha256='b'*64)
        self.write(self.folder / 'provenance.json', self.prior)
        with patch.object(d, 'command', side_effect=lambda a, **kw: git(*a[1:])):
            manifest = {**d.overview_source_contract(d.OPERATIONAL_RUNTIME), 'acceptedMain': d.OPERATIONAL_RUNTIME,
                        'priorBuildReceiptSha256': 'a'*64, 'priorWebReceiptSha256': 'b'*64}
        self.write(self.folder / 'overview-composition.json', manifest)
        self.digest = 'sha256:' + d.backup.digest(self.folder / 'overview-composition.json')
        self.images = {}
        for role, image in (('api', NEW), ('web', 'sha256:'+'d'*64)):
            c = self.originals[role]; c['Image'] = image
            c['Config']['Labels'].update({'org.opencontainers.image.revision': d.OPERATIONAL_RUNTIME,
                d.MEDIA_COMPOSITE_LABEL: self.digest,
                'com.docker.compose.project.config_files': str(self.folder / 'release.json')})
            self.images[image] = dict(Os='linux', Architecture='amd64', Config=dict(Labels=copy.deepcopy(c['Config']['Labels'])))
        for name, body in (('source.tar', b'synthetic archive'), ('api.Dockerfile', b'pinned recipe')):
            p = self.folder / name; p.write_bytes(body); p.chmod(0o600)
        self.build = dict(revision=d.OPERATIONAL_RUNTIME, sourceRevision=d.PR129_BASE, tree='b'*40,
            archiveSha256=d.backup.digest(self.folder/'source.tar'), overviewSourceComposition=self.digest,
            images={r:c['Image'] for r,c in self.originals.items()}, bases=self.bases,
            runtime=dict(image=NEW, revision=d.OPERATIONAL_RUNTIME, base=self.bases[d.RUNTIME_REPOSITORY+':10.0'],
                         dockerfileSha256=d.backup.digest(self.folder/'api.Dockerfile')),
            sdk=dict(version=d.SDK_VERSION, image=self.bases[d.SDK_REPOSITORY+':'+d.SDK_VERSION]))
        self.write(self.folder / 'build.json', self.build)
        self.write(self.folder / 'receipt.json', dict(revision=d.OPERATIONAL_RUNTIME, images=self.build['images'],
            previous=dict(api=d.OVERVIEW_API_IMAGE, web=d.PR129_RUNTIME['web'][0])))
        self.write(self.folder / 'journal.jsonl', dict(phase='PASS'))
        self.write(self.folder / 'release.json', {})
        def command(a, **kw):
            if a[1] == 'archive': return b'synthetic archive'
            if a[1] == 'rev-parse': return b'b'*40
            return git(*a[1:])
        for mock in (patch.object(Path, 'home', return_value=self.home),
                     patch.object(d, 'image_info', side_effect=lambda image: self.images[image]),
                     patch.object(d, 'command', side_effect=command)):
            mock.start(); self.addCleanup(mock.stop)

    def test_completed_overview_binds_exact_both_images_and_bases(self):
        proof = d.operational_provenance(self.originals)
        self.assertEqual(proof['priorComposition'], self.digest)
        self.assertEqual(proof['bases'], self.bases)
        self.assertEqual(proof['overviewReceiptSha256'], d.backup.digest(self.folder/'receipt.json'))
        # Provenance remains verifiable while the follow-up itself is in progress.
        pending = self.state / ('run-'+'f'*32); pending.mkdir(mode=0o700)
        self.write(pending/'journal.jsonl', dict(phase='BUILDING'))
        self.assertEqual(d.operational_provenance(self.originals), proof)
        dep = d.Deployment(REV, {}, None, self.state, finance_operational_release=True)
        dep.originals = self.originals; dep.provenance = proof
        with self.assertRaisesRegex(d.Blocked, 'PreviousRunNeedsReview'): dep.pending_runs()

    def test_changed_receipt_archive_recipe_or_journal_blocks(self):
        for name in ('build.json', 'receipt.json', 'provenance.json', 'overview-composition.json', 'source.tar', 'api.Dockerfile', 'journal.jsonl'):
            p = self.folder/name; body = p.read_bytes(); p.write_text('{}')
            with self.subTest(name=name), self.assertRaises(d.Blocked):
                d.operational_provenance(self.originals)
            p.write_bytes(body)
        p = self.folder/'build.json'; p.chmod(0o644)
        with self.assertRaises(d.Blocked): d.operational_provenance(self.originals)

    def test_runtime_drift_and_label_only_proof_block(self):
        for role in d.ROLES:
            for key, value in (('org.opencontainers.image.revision', REV),
                               (d.MEDIA_COMPOSITE_LABEL, OLD),
                               ('com.docker.compose.project.config_files', '/untrusted/release.json')):
                originals = copy.deepcopy(self.originals); originals[role]['Config']['Labels'][key] = value
                with self.subTest(role=role,key=key), self.assertRaises(d.Blocked):
                    d.operational_provenance(originals)
        p = self.folder/'overview-composition.json'; p.unlink()
        with self.assertRaises(OSError): d.operational_provenance(self.originals)

    def test_inherited_forward_decision_is_content_bound_and_keeps_unknown(self):
        failed = self.state/('run-'+'a'*32); failed.mkdir(mode=0o700)
        for name in ('journal.jsonl', 'build.json', 'receipt.json', 'provenance.json',
                     'pr129-composition.json', 'source.tar', 'api.Dockerfile', 'baseline.json', 'release.json', 'rollback.json'):
            self.write(failed/name, dict(phase='MANUAL_REVIEW_REQUIRED') if name=='journal.jsonl' else {})
        self.prior['priorRun'] = failed.name
        self.write(self.folder/'provenance.json', self.prior)
        baseline = {'originals':{},'others':{}}
        self.write(self.folder/'runtime-baseline.json', baseline)
        forward = self.state/('forward-'+'b'*32+'.json')
        self.write(forward, dict(version=1, decision='FORWARD_ONLY', priorRun=failed.name,
            historical=dict(status='NOT_VERIFIABLE', runtimeBaseline='UNKNOWN', otherServices='UNKNOWN',
                            primaryException='UNKNOWN', recoveryException='UNKNOWN'),
            observedAtUtc='2026-11-30T12:00:00Z', evidence=d.reconciliation_evidence(failed),
            currentRuntime=baseline, currentProvenance=self.prior))
        self.write(self.folder/'forward-reference.json', dict(file=forward.name, sha256=d.backup.digest(forward), historicalStatus='NOT_VERIFIABLE'))
        original = (failed/'journal.jsonl').read_bytes()
        dep=d.Deployment(REV, {}, None, self.state, finance_operational_release=True)
        dep.originals=self.originals; dep.provenance=d.operational_provenance(self.originals)
        dep.pending_runs()
        self.assertEqual((failed/'journal.jsonl').read_bytes(),original)
        forward.write_text('{}')
        with self.assertRaisesRegex(d.Blocked,'ReconciliationEvidenceChanged'): dep.pending_runs()


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.fixture = standard.StandardTests(); self.fixture.setUp(); self.addCleanup(self.fixture.tearDown)
        self.dep = self.fixture.dep; self.dep.finance_operational_release=True; self.dep.release_roles=('api',)
        self.dep.overview_digest='sha256:'+'d'*64; self.dep.images['web']=OLD
        self.dep.release=d.release_config(self.fixture.config,self.dep.images)
        self.dep.provenance=dict(priorRun='run-'+'e'*32,forwardSha256=None)
        for mock in (patch.object(d,'operational_provenance',return_value=self.dep.provenance),
                     patch.object(d,'git_guard',return_value=self.dep.provenance)):
            mock.start(); self.addCleanup(mock.stop)
        def compose(path,*args,**kw):
            try: return self.fixture.compose(path,*args,**kw)
            finally:
                if args[0]=='up' and args[-1]=='api':
                    labels=copy.deepcopy(self.dep.originals['api']['Config']['Labels'])
                    if path.name=='release.json': labels[d.MEDIA_COMPOSITE_LABEL]=self.dep.overview_digest
                    self.fixture.runtime['api']['Config']['Labels']=labels
                    if self.dep.enable_deterministic_scheduler:
                        env = json.loads(path.read_text())['services']['api']['environment']
                        self.fixture.runtime['api']['Config']['Env'] = [k+'='+v for k,v in env.items()]
        self.dep.compose.side_effect=compose

    def test_api_only_switch_and_restart_probes_preserve_web_password_and_data(self):
        web=copy.deepcopy(self.fixture.runtime['web'])
        self.dep.execute()
        self.assertEqual(self.dep.changed,['api']); self.assertEqual(self.fixture.phases()[-1],'PASS')
        self.assertEqual(self.fixture.runtime['web'],web)
        self.assertEqual(self.dep.release['services']['api']['environment'],self.dep.rollback['services']['api']['environment'])
        with patch.object(self.dep,'probe_image') as probe, patch.object(self.dep,'unchanged'), \
             patch.object(d.backup,'verify_set',return_value='fixture'):
            d.Deployment.prove_restartability(self.dep,self.fixture.root)
        self.assertEqual([(c.args[0],c.args[3]) for c in probe.call_args_list],[('api','rollback'),('api','candidate')])
        with self.assertRaisesRegex(d.Blocked,'ReleaseRoleForbidden'): self.dep.switch('web')

    def test_startup_timeout_rolls_only_api_back_and_retains_later_writes(self):
        def wait(role,image):
            if role=='api' and image==NEW:
                self.fixture.databases[0].execute("UPDATE household SET value='after-backup'")
                self.fixture.databases[0].commit()
                raise d.Blocked('HealthDeadline')
            self.fixture.wait_healthy(role,image)
        self.dep.wait_healthy.side_effect=wait
        with self.assertRaisesRegex(d.Blocked,'HealthDeadline'): self.dep.execute()
        self.assertEqual(self.fixture.phases()[-1],'ROLLED_BACK')
        self.assertEqual([a[-1] for cmd,a in self.fixture.calls if cmd=='compose' and a[0]=='up'],['api','api'])
        self.assertEqual(self.fixture.databases[0].execute('SELECT value FROM household').fetchone()[0],'after-backup')

    def test_explicit_activation_changes_only_three_settings_and_rollback_preserves_password(self):
        self.dep.enable_deterministic_scheduler = True
        env = {'Security__FinanceAccessToken': 'synthetic-$-password',
               'Finance__Eodhd__ApiToken': 'synthetic-provider-only',
               'Finance__Eodhd__Enabled': 'true', 'Finance__Eodhd__AccountActive': 'true',
               'Finance__ResearchScheduler__ScheduledUtcHour': '3',
               'finance__researchscheduler__enabled': 'false',
               'Finance__ResearchScheduler__RecurringProgramMode': 'true',
               'Finance__ResearchOperations__MaintenancePaused': 'true'}
        self.dep.originals['api']['Config']['Env'] = [k+'='+v for k,v in env.items()]
        self.dep.config['services']['api']['environment'] = copy.deepcopy(env)
        self.dep.rollback = d.release_config(self.dep.config, {r: OLD for r in d.ROLES})
        before = copy.deepcopy(self.dep.rollback)
        def image_info(image):
            return dict(Os='linux', Architecture='amd64', Config=dict(Env=[], Labels={
                'org.opencontainers.image.revision': REV, d.MEDIA_COMPOSITE_LABEL: self.dep.overview_digest}))
        with patch.object(d, 'image_info', side_effect=image_info): self.dep.bind_images()
        expected = {k:v for k,v in env.items() if k not in (
            'finance__researchscheduler__enabled', 'Finance__ResearchScheduler__RecurringProgramMode',
            'Finance__ResearchOperations__MaintenancePaused')}
        expected.update(d.DETERMINISTIC_SCHEDULER)
        self.assertEqual(self.dep.release['services']['api']['environment'], expected)
        self.assertEqual(self.dep.rollback, before)
        self.assertEqual(self.dep.release['services']['web'], before['services']['web'])
        self.assertEqual(dict(x.split('=',1) for x in self.dep.expected_environment('api',NEW)), expected)
        self.assertEqual(dict(x.split('=',1) for x in self.dep.expected_environment('api',OLD)), env)
        self.fixture.runtime['api']['Config']['Env'] = list(self.dep.originals['api']['Config']['Env'])
        self.fixture.fail = ('health', 'api')
        with self.assertRaisesRegex(d.Blocked, 'HealthDeadline'): self.dep.execute()
        self.assertEqual(self.fixture.phases()[-1], 'ROLLED_BACK')
        self.assertEqual(dict(x.split('=',1) for x in self.fixture.runtime['api']['Config']['Env']), env)
        self.assertTrue(json.loads((self.dep.folder/'receipt.json').read_text())['deterministicSchedulerEnabled'])

    def test_probe_failure_or_other_service_drift_stops_before_api_change(self):
        self.dep.prove_restartability.side_effect = d.Blocked('ProbeHealthDeadline')
        with self.assertRaisesRegex(d.Blocked, 'ProbeHealthDeadline'): self.dep.execute()
        self.assertEqual(self.dep.changed, [])
        self.assertEqual(self.fixture.phases()[-1], 'PRE_SWITCH_FAILED')
        self.dep.prove_restartability.side_effect = None
        self.dep.others.return_value = {'web': 'drift'}
        with self.assertRaisesRegex(d.Blocked, 'OtherServiceChanged'): self.dep.execute()
        self.assertEqual(self.dep.changed, [])

    def test_unknown_mutation_retains_manual_review_and_missing_history_blocks(self):
        def switch(role): raise d.Uncertain('CommandInterrupted')
        with patch.object(self.dep,'switch',side_effect=switch), self.assertRaises(d.Uncertain): self.dep.execute()
        self.assertEqual(self.fixture.phases()[-1],'MANUAL_REVIEW_REQUIRED')
        self.dep.build_images.reset_mock()
        with self.assertRaisesRegex(d.Blocked,'PreviousRunNeedsReview'): self.dep.execute()
        self.dep.build_images.assert_not_called()

    def test_build_only_api_from_overview_plus_four_blobs_with_pinned_bases(self):
        archive=git('archive',d.PR129_BASE)
        bases={d.SDK_REPOSITORY+':'+d.SDK_VERSION:d.SDK_REPOSITORY+'@sha256:'+'1'*64,
               d.RUNTIME_REPOSITORY+':10.0':d.RUNTIME_REPOSITORY+'@sha256:'+'2'*64}
        self.dep.revision=d.OPERATIONAL_SOURCE
        self.dep.provenance.update(bases=bases,archiveSha256=hashlib.sha256(archive).hexdigest(),
            buildReceiptSha256='a'*64,overviewReceiptSha256='b'*64,priorComposition=OLD)
        self.dep.folder=self.fixture.root/'build'; self.dep.folder.mkdir()
        calls=[]; env=['DOTNET_VERSION=10.0.14','ASPNET_VERSION=10.0.14']
        def command(a,**kw):
            if a[1]=='archive':
                self.assertEqual(a[-1],d.PR129_BASE)
                Path(a[3].removeprefix('--output=')).write_bytes(archive); return b''
            return git(*a[1:])
        def docker(*a,**kw):
            calls.append(a)
            if a[0]=='pull': self.assertIn(a[1],bases.values()); return b''
            if a[:2]==('image','inspect'):
                return json.dumps([dict(RepoDigests=[a[2]],Config=dict(Env=env))]).encode()
            self.assertEqual(a[0],'build'); self.assertIn(d.MEDIA_COMPOSITE_LABEL+'='+self.dep.overview_digest,a)
            Path(a[a.index('--iidfile')+1]).write_text(NEW); return b''
        def info(image):
            labels={'org.opencontainers.image.revision':self.dep.revision}
            if image==NEW: labels[d.MEDIA_COMPOSITE_LABEL]=self.dep.overview_digest
            return dict(Os='linux',Architecture='amd64',Config=dict(Env=env,Labels=labels))
        with patch.object(d,'command',side_effect=command), patch.object(d,'docker',side_effect=docker), \
             patch.object(d,'image_info',side_effect=info), patch.object(d,'git_guard',return_value=self.dep.provenance):
            d.Deployment.build_images(self.dep)
        self.assertEqual(len([c for c in calls if c[0]=='build']),1)
        self.assertFalse((self.dep.folder/'web.Dockerfile').exists())
        self.assertEqual(self.dep.images['web'],OLD)
        self.assertEqual(self.dep.release['services']['web'],self.dep.rollback['services']['web'])
        for role in d.ROLES:
            self.assertEqual(self.dep.release['services'][role]['environment'],self.dep.rollback['services'][role]['environment'])
        candidate=copy.deepcopy(self.dep.originals['api']); candidate['Image']=NEW
        candidate['Config']['Labels'][d.MEDIA_COMPOSITE_LABEL]=self.dep.overview_digest
        self.assertTrue(self.dep.runtime_matches('api',candidate,NEW))
        candidate['Config']['Env'].append('Finance__ResearchScheduler__Enabled=true')
        self.assertFalse(self.dep.runtime_matches('api',candidate,NEW))
