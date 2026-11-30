"""Bounded composition and forward reconciliation; no real runtime or data access."""
import copy
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from test_standard_deployment import d, container, REV, OLD, NEW
from test_finance_pr129_release import git
import test_finance_pr129_release as prior_tests


class SourceTests(unittest.TestCase):
    def test_exact_composition_preserves_every_other_source_and_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp); source = folder / 'source'; source.mkdir()
            archive = folder / 'base.tar'; archive.write_bytes(git('archive', d.PR129_BASE))
            with tarfile.open(archive) as bundle:
                bundle.extractall(source, filter='data')
            before = {str(p.relative_to(source)): p.read_bytes() for p in source.rglob('*') if p.is_file()}
            dep = d.Deployment(d.OVERVIEW_SOURCE, {}, None, folder, finance_overview_release=True)
            dep.folder = folder; dep.provenance = dict(buildReceiptSha256='a'*64, webReceiptSha256='b'*64)
            with patch.object(d, 'command', side_effect=lambda a, **kw: git(*a[1:])):
                dep.overview_source_overlay(source)
                plan = d.overview_source_contract(d.OVERVIEW_SOURCE)
            expected = dict(before)
            for path in git('ls-tree', '-r', '--name-only', d.OVERVIEW_WEB_BASE, '--', 'src/BigBrain.Web/').decode().splitlines():
                expected[path] = git('show', d.OVERVIEW_WEB_BASE + ':' + path)
            expected[d.PR129_PATH] = git('show', d.PR129_SOURCE + ':' + d.PR129_PATH)
            baseline = dict(expected)
            with patch.object(d, 'command', side_effect=lambda a, **kw: git(*a[1:])):
                for path, old, new in d.overview_changes():
                    self.assertEqual(baseline.get(path), old)
                    expected[path] = new
            actual = {str(p.relative_to(source)): p.read_bytes() for p in source.rglob('*') if p.is_file()}
            self.assertEqual(actual, expected)
            self.assertEqual(len(plan['changes']), 15)
            for path, row in plan['dependenciesUnchanged'].items():
                self.assertEqual(d.blob_id(actual[path]), row['blob'])
                self.assertEqual(actual[path], baseline[path])
            endpoint = actual['src/BigBrain.Api/Finance/FinanceEndpoints.cs']
            self.assertIn(b'/research/learning', endpoint)
            self.assertNotIn(b'HTTP research execution disabled', endpoint)  # unrelated H2 not overlaid
            self.assertNotIn('src/BigBrain.Api/Finance/FinanceShadowOutcomes.cs', actual)
            self.assertEqual(dep.overview_digest, 'sha256:' + d.backup.digest(folder / 'overview-composition.json'))

    def test_source_drift_and_conflicting_modes_fail_closed(self):
        for mode in ('media_release', 'media_followup', 'finance_ingress_release', 'finance_pr129_release'):
            with self.assertRaisesRegex(d.Blocked, 'ReleaseModesConflict'):
                d.Deployment(REV, {}, None, Path('/unused'), finance_overview_release=True, **{mode: True})
        with patch.object(d, 'command', side_effect=[b'', b'src/BigBrain.Api/Program.cs']):
            with self.assertRaisesRegex(d.Blocked, 'OverviewSourceChanged'):
                d.overview_source_contract(REV)


class ProvenanceTests(unittest.TestCase):
    write = prior_tests.ProvenanceTests.write
    command = prior_tests.ProvenanceTests.command
    # Reuse the synthetic original receipt setup without inheriting its test cases.
    def setUp(self):
        prior_tests.ProvenanceTests.setUp(self)
        original = self.folders['api']
        self.old = copy.deepcopy(self.originals)
        folder = original.parent / ('run-' + 'b'*32); folder.mkdir(mode=0o700)
        self.failed = folder
        prior = dict(sourceBase=d.PR129_BASE, archiveSha256=self.build['archiveSha256'],
                     buildReceiptSha256=d.backup.digest(original / 'build.json'), bases=self.bases)
        composition = dict(mode='one-off-finance-pr129-api', acceptedMain=REV,
            sourceBase=d.PR129_BASE, fixSource=d.PR129_SOURCE, path=d.PR129_PATH,
            beforeBlob=d.PR129_BEFORE, afterBlob=d.PR129_AFTER,
            priorBuildReceiptSha256=prior['buildReceiptSha256'])
        self.write(folder / 'pr129-composition.json', composition)
        digest = 'sha256:' + d.backup.digest(folder / 'pr129-composition.json')
        mock = patch.object(d, 'OVERVIEW_PRIOR_COMPOSITION', digest); mock.start(); self.addCleanup(mock.stop)
        mock = patch.object(d, 'pr129_source_contract'); mock.start(); self.addCleanup(mock.stop)
        api = self.originals['api']; api['Image'] = d.OVERVIEW_API_IMAGE
        api['Config']['Labels'].update({d.MEDIA_COMPOSITE_LABEL: digest,
            'org.opencontainers.image.revision': REV, 'com.docker.compose.project.config_files': str(folder / 'release.json')})
        self.images[api['Image']] = dict(Id=api['Image'], Os='linux', Architecture='amd64',
            Config=dict(Labels={d.MEDIA_COMPOSITE_LABEL: digest, 'org.opencontainers.image.revision': REV}))
        build = copy.deepcopy(self.build)
        build.update(revision=REV, sourceRevision=d.PR129_BASE, pr129SourceComposition=digest,
                     images={r: c['Image'] for r, c in self.originals.items()})
        build['runtime'].update(image=api['Image'], revision=REV)
        for name in ('api.Dockerfile', 'source.tar'):
            (folder / name).write_bytes((original / name).read_bytes()); (folder / name).chmod(0o600)
        self.write(folder / 'build.json', build)
        self.write(folder / 'provenance.json', prior)
        self.write(folder / 'receipt.json', dict(revision=REV, images=build['images'], previous={r: c['Image'] for r,c in self.old.items()}))
        self.write(folder / 'journal.jsonl', dict(phase='MANUAL_REVIEW_REQUIRED'))
        for name in ('release.json', 'rollback.json', 'baseline.json'):
            self.write(folder / name, {})

    def test_current_source_proof_does_not_certify_historical_run(self):
        proof = d.overview_provenance(self.originals)
        self.assertEqual(proof['priorRun'], self.failed.name)
        self.assertEqual(json.loads((self.failed/'journal.jsonl').read_text())['phase'], 'MANUAL_REVIEW_REQUIRED')
        with self.assertRaisesRegex(d.Blocked, 'PreviousRunNeedsReview'):
            d.no_pending_run(self.failed.parent)

    def test_current_proof_rejects_mismatched_images_archives_and_receipts(self):
        for name in ('build.json', 'receipt.json', 'provenance.json', 'pr129-composition.json', 'source.tar'):
            with self.subTest(name=name):
                path = self.failed / name; original = path.read_bytes(); path.write_text('{}')
                with self.assertRaises(d.Blocked): d.overview_provenance(self.originals)
                path.write_bytes(original)
        self.originals['web']['Image'] = NEW
        with self.assertRaises(d.Blocked): d.overview_provenance(self.originals)

    def test_explicit_forward_record_preserves_unknowns_and_originals(self):
        dep = d.Deployment(REV, {}, None, self.failed.parent, finance_overview_release=True)
        dep.originals = self.originals; dep.other_snapshot = {'other': (OLD, 'a'*64, True, 'start')}
        dep.provenance = d.overview_provenance(self.originals)
        original = {p.name: p.read_bytes() for p in self.failed.iterdir()}
        with patch.object(dep, 'unchanged'):
            path = dep.reconcile_forward(self.failed.name)
        self.assertEqual(original, {p.name: p.read_bytes() for p in self.failed.iterdir()})
        value = json.loads(path.read_text())
        baseline = d.runtime_baseline(self.originals, dep.other_snapshot)
        d.no_pending_run(dep.state, path, baseline, dep.provenance)
        self.assertEqual(value['historical']['runtimeBaseline'], 'UNKNOWN')
        self.assertNotIn('PASS', path.read_text())
        for field in ('decision', 'historical', 'currentRuntime', 'currentProvenance', 'evidence', 'priorRun', 'observedAtUtc'):
            bad = copy.deepcopy(value); bad[field] = None; self.write(path, bad)
            with self.subTest(field=field), self.assertRaises(d.Blocked):
                d.no_pending_run(dep.state, path, baseline, dep.provenance)
        self.write(path, value)
        for field in ('originals', 'others'):
            bad = copy.deepcopy(baseline); bad[field] = {}
            with self.assertRaisesRegex(d.Blocked, 'ReconciliationBaselineMismatch'):
                d.no_pending_run(dep.state, path, bad, dep.provenance)
        self.write(self.failed / 'journal.jsonl', {'phase':'MANUAL_REVIEW_REQUIRED', 'changed':True})
        with self.assertRaisesRegex(d.Blocked, 'ReconciliationEvidenceChanged'):
            d.no_pending_run(dep.state, path, baseline, dep.provenance)
        (self.failed/'journal.jsonl').write_bytes(original['journal.jsonl'])
        extra = dep.state / ('run-'+'c'*32); extra.mkdir(mode=0o700)
        self.write(extra/'journal.jsonl', {'phase':'MANUAL_REVIEW_REQUIRED'})
        with self.assertRaisesRegex(d.Blocked, 'PreviousRunNeedsReview'):
            d.no_pending_run(dep.state, path, baseline, dep.provenance)



class RuntimeTests(unittest.TestCase):
    def test_both_images_require_composition_and_unchanged_configuration(self):
        dep = d.Deployment(REV, {}, None, Path('/unused'), finance_overview_release=True)
        dep.originals = {r: container(r) for r in d.ROLES}
        dep.overview_digest = 'sha256:' + 'a'*64
        self.assertEqual(dep.release_roles, d.ROLES)
        for role in d.ROLES:
            c = copy.deepcopy(dep.originals[role]); c['Image'] = NEW
            with patch.object(dep, 'expected_environment', return_value=c['Config']['Env']):
                self.assertFalse(dep.runtime_matches(role,c,NEW))
                c['Config']['Labels'][d.MEDIA_COMPOSITE_LABEL] = dep.overview_digest
                self.assertTrue(dep.runtime_matches(role,c,NEW))
                c['Config']['Env'].append('DRIFT=yes')
                # expected_environment must remain baseline when actual environment changes.
            with patch.object(dep, 'expected_environment', return_value=dep.originals[role]['Config']['Env']):
                self.assertFalse(dep.runtime_matches(role,c,NEW))

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        import test_standard_deployment as standard
        self.fixture = standard.StandardTests(); self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.dep = self.fixture.dep
        self.dep.finance_overview_release = True
        self.dep.overview_digest = 'sha256:' + 'd'*64
        compose = self.fixture.compose
        def with_labels(path, *args, **kw):
            value = compose(path, *args, **kw)
            if args[0] == 'up' and path.name == 'release.json':
                self.fixture.runtime[args[-1]]['Config']['Labels'][d.MEDIA_COMPOSITE_LABEL] = self.dep.overview_digest
            return value
        self.dep.compose.side_effect = with_labels

    def test_api_and_web_release_and_both_restart_probes(self):
        self.dep.execute()
        self.assertEqual(self.dep.changed, ['api','web'])
        self.assertEqual(self.fixture.phases()[-1], 'PASS')
        with patch.object(self.dep, 'probe_image') as probe, patch.object(self.dep, 'unchanged'), \
             patch.object(d.backup, 'verify_set', return_value='fixture'):
            d.Deployment.prove_restartability(self.dep, self.fixture.root)
        self.assertEqual([(c.args[0], c.args[3]) for c in probe.call_args_list],
                         [('api','rollback'),('api','candidate'),('web','rollback'),('web','candidate')])

    def test_web_failure_rolls_both_images_back_and_preserves_post_backup_writes(self):
        self.fixture.fail = ('crash', 'web')
        def wait(role,image):
            if role == 'web' and image == NEW: raise d.Blocked('ReplacementExited')
            self.fixture.wait_healthy(role,image)
        self.dep.wait_healthy.side_effect = wait
        with self.assertRaisesRegex(d.Blocked, 'ReplacementExited'): self.dep.execute()
        self.assertEqual(self.fixture.phases()[-1], 'ROLLED_BACK')
        self.assertEqual([a[-1] for cmd,a in self.fixture.calls if cmd=='compose' and a[0]=='up'], ['api','web','api','web'])
        self.assertEqual(self.fixture.databases[0].execute('SELECT value FROM household').fetchone()[0], 'after-backup')

    def test_missing_reconciliation_blocks_before_build_or_mutation(self):
        folder = self.dep.state / ('run-'+'c'*32); folder.mkdir()
        d.save(folder/'journal.jsonl', {'phase':'MANUAL_REVIEW_REQUIRED'})
        with self.assertRaisesRegex(d.Blocked, 'PreviousRunNeedsReview'): self.dep.execute()
        self.dep.build_images.assert_not_called()
        self.assertEqual(self.fixture.calls, [])

    def test_build_composes_both_roles_with_pinned_bases_and_private_dist_fix(self):
        import hashlib
        archive = git('archive', d.PR129_BASE)
        bases = {**d.OVERVIEW_BASES,
                 d.SDK_REPOSITORY+':'+d.SDK_VERSION: d.SDK_REPOSITORY+'@sha256:'+'1'*64,
                 d.RUNTIME_REPOSITORY+':10.0': d.RUNTIME_REPOSITORY+'@sha256:'+'2'*64}
        self.dep.revision = d.OVERVIEW_SOURCE
        self.dep.provenance = dict(bases=bases,archiveSha256=hashlib.sha256(archive).hexdigest(),
                                  buildReceiptSha256='a'*64,webReceiptSha256='b'*64)
        self.dep.folder = self.fixture.root/'build'; self.dep.folder.mkdir()
        calls=[]; env=['DOTNET_VERSION=10.0.14','ASPNET_VERSION=10.0.14']
        def command(args,**kw):
            if args[1]=='archive':
                self.assertEqual(args[-1],d.PR129_BASE)
                Path(args[3].removeprefix('--output=')).write_bytes(archive); return b''
            return git(*args[1:])
        def docker(*args,**kw):
            calls.append(args)
            if args[0]=='pull': self.assertIn(args[1],bases.values()); return b''
            if args[:2]==('image','inspect'):
                self.assertIn(args[2],bases.values())
                return json.dumps([dict(RepoDigests=[args[2]],Config=dict(Env=env))]).encode()
            self.assertEqual(args[0],'build')
            self.assertIn(d.MEDIA_COMPOSITE_LABEL+'='+self.dep.overview_digest,args)
            Path(args[args.index('--iidfile')+1]).write_text(NEW); return b''
        def info(image):
            labels={'org.opencontainers.image.revision':self.dep.revision}
            if image==NEW: labels[d.MEDIA_COMPOSITE_LABEL]=self.dep.overview_digest
            return dict(Os='linux',Architecture='amd64',Config=dict(Env=env,Labels=labels))
        with patch.object(d,'command',side_effect=command), patch.object(d,'docker',side_effect=docker), \
             patch.object(d,'image_info',side_effect=info), patch.object(d,'git_guard',return_value=self.dep.provenance):
            d.Deployment.build_images(self.dep)
        self.assertEqual(len([c for c in calls if c[0]=='build']),2)
        self.assertEqual(set(c[1] for c in calls if c[0]=='pull'),set(bases.values()))
        recipe=(self.dep.folder/'web.Dockerfile').read_text()
        self.assertIn('RUN chmod -R a+rX /app/dist',recipe)
        self.assertIn('COPY --chmod=0644 src/BigBrain.Web/nginx.conf',recipe)
        for role in d.ROLES:
            self.assertEqual(self.dep.release['services'][role]['labels'][d.MEDIA_COMPOSITE_LABEL],self.dep.overview_digest)
            self.assertEqual(self.dep.rollback['services'][role]['image'],OLD)
            self.assertEqual(self.dep.release['services'][role]['environment'],self.dep.rollback['services'][role]['environment'])

class GuardTests(unittest.TestCase):
    def test_source_plan_has_no_runtime_or_mutation_dependency(self):
        import io
        import sys
        with patch.object(sys,'argv',['deploy-standard.py','--revision',d.OVERVIEW_SOURCE,
                                      '--finance-overview-release','--source-plan']), \
             patch.object(d,'docker',side_effect=AssertionError('No Docker')), \
             patch.object(d.Deployment,'preflight',side_effect=AssertionError('No runtime')), \
             patch.object(d,'command',side_effect=lambda a,**kw: git(*a[1:])), \
             patch('sys.stdout',new_callable=io.StringIO) as out:
            d.main()
        plan=json.loads(out.getvalue()); self.assertEqual(len(plan['changes']),15)

    def test_missing_invalid_or_insecure_forward_record_never_clears_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            state=Path(tmp); path=state/('forward-'+'f'*32+'.json')
            for body in (None, '', 'not json', '[]', '{}'):
                if body is not None: path.write_text(body); path.chmod(0o600)
                with self.subTest(body=body), self.assertRaises(d.Blocked):
                    d.no_pending_run(state,path,{}, {})
            path.chmod(0o644)
            with self.assertRaises(d.Blocked): d.no_pending_run(state,path,{}, {})
            path.unlink(); path.symlink_to(state/'absent')
            with self.assertRaises(d.Blocked): d.no_pending_run(state,path,{}, {})
