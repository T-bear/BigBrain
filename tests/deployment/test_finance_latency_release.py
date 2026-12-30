"""Bounded follow-up: synthetic receipts/configuration only, no production or Docker."""
import copy
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from test_standard_deployment import d, OLD, NEW, REV
from test_finance_pr129_release import git
import test_finance_operational_release as operational

def candidate_command(args, **kwargs):
    if args[:2] == ['git', 'show'] and args[2].startswith(REV + ':'):
        return git('show', d.WIKI_BASE + ':' + args[2].split(':', 1)[1])
    if args[:3] == ['git', 'diff', '--name-only'] and args[3:5] == [d.LATENCY_RUNTIME, REV]:
        return '\n'.join(sorted(d.LATENCY_PATHS)).encode()
    if args[:3] == ['git', 'merge-base', '--is-ancestor'] and args[-1] == REV:
        return b''
    return git(*args[1:])


class SourceTests(unittest.TestCase):
    def test_exact_overlay_and_no_web_or_scheduler_delta(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(d, 'command', side_effect=candidate_command):
            root = Path(tmp); trees = []
            for mode, revision in (('finance_operational_release', d.LATENCY_RUNTIME), ('finance_latency_release', REV)):
                folder = root / mode; folder.mkdir(); source = folder / 'source'; source.mkdir()
                with tarfile.open(fileobj=io.BytesIO(git('archive', d.PR129_BASE))) as bundle:
                    bundle.extractall(source, filter='data')
                dep = d.Deployment(revision, {}, None, root, **{mode: True}); dep.folder = folder
                dep.provenance = dict(buildReceiptSha256='a'*64, overviewReceiptSha256='b'*64, priorComposition=OLD)
                dep.overview_source_overlay(source)
                trees.append({str(p.relative_to(source)): p.read_bytes() for p in source.rglob('*') if p.is_file()})
            before, after = trees
            self.assertEqual({p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}, d.LATENCY_PATHS)
            plan = d.latency_source_contract(REV)
            for path, spec in plan['changes'].items(): self.assertEqual(d.blob_id(after[path]), spec['afterBlob'])
            self.assertEqual(after['src/BigBrain.Api/Program.cs'].count(b'AddHostedService<FinanceReadProjectionWorker>'), 1)
            self.assertEqual(dep.release_roles, ('api',))

    def test_lineage_followup_accepts_only_the_scheduler_delta(self):
        def command(args, **kwargs):
            if args[:3] == ['git', 'diff', '--name-only']:
                if args[3:5] == [d.LATENCY_RUNTIME, REV]:
                    return '\n'.join(sorted(d.LATENCY_PATHS | {d.LINEAGE_PATH})).encode()
                if args[3:5] == [d.LINEAGE_BASE, REV]:
                    return delta
            return candidate_command(args, **kwargs)

        with patch.object(d, 'command', side_effect=command):
            delta = d.LINEAGE_PATH.encode()
            plan = d.latency_source_contract(REV)
            self.assertEqual(plan['priorRevision'], d.LINEAGE_BASE)
            self.assertEqual(set(plan['changes']), d.LATENCY_PATHS | {d.LINEAGE_PATH})
            delta += b'\nsrc/BigBrain.Api/Program.cs'
            with self.assertRaisesRegex(d.Blocked, 'LineageSourceChanged'):
                d.latency_source_contract(REV)

    def test_source_and_mode_drift_blocks(self):
        for mode in ('finance_operational_release', 'finance_overview_release', 'finance_pr129_release',
                     'finance_ingress_release', 'media_release', 'enable_deterministic_scheduler'):
            with self.subTest(mode=mode), self.assertRaises(d.Blocked):
                d.Deployment(REV, {}, None, Path('/unused'), finance_latency_release=True, **{mode: True})
        with self.assertRaises(d.Blocked): d.Deployment(REV, {}, None, Path('/unused'), enable_eodhd=True)
        with patch.object(d, 'command', side_effect=[b'', b'src/BigBrain.Web/unrelated.ts']):
            with self.assertRaisesRegex(d.Blocked, 'LatencySourceChanged'): d.latency_source_contract(REV)


class AuthorityRecoverySourceTests(unittest.TestCase):
    # Synthetic candidate; real accepted GovInfo parent and pinned public Git blobs.
    def setUp(self):
        self.delta = d.AUTHORITY_RECOVERY_PATH.encode()
        self.after = git('cat-file', 'blob', d.AUTHORITY_RECOVERY_BLOBS[d.AUTHORITY_RECOVERY_PATH]['afterBlob'])
        self.bad_before = False
        self.paths = set(git('diff', '--name-only', d.LATENCY_RUNTIME, d.AUTHORITY_RECOVERY_BASE,
                             '--', *d.MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml').decode().splitlines())
        self.paths.add(d.AUTHORITY_RECOVERY_PATH)

    def command(self, args, **kwargs):
        if args[:2] == ['git', 'ls-remote']: return (REV + '\trefs/heads/main\n').encode()
        if args == ['git', 'rev-parse', 'HEAD']: return REV.encode()
        if args[:2] == ['git', 'status']: return b''
        if args[:3] == ['git', 'merge-base', '--is-ancestor'] and args[-1] == REV: return b''
        if args == ['git', 'merge-base', d.AUTHORITY_RECOVERY_BASE, REV]: return d.AUTHORITY_RECOVERY_BASE.encode()
        if args[:3] == ['git', 'diff', '--name-only'] and args[3:5] == [d.LATENCY_RUNTIME, REV]:
            return '\n'.join(sorted(self.paths)).encode()
        if args[:3] == ['git', 'diff', '--name-only'] and args[3:5] == [d.AUTHORITY_RECOVERY_BASE, REV]:
            return self.delta
        if args[:2] == ['git', 'show'] and args[2] == REV + ':' + d.AUTHORITY_RECOVERY_PATH:
            return self.after
        if self.bad_before and args[:2] == ['git', 'show'] and args[2] == d.AUTHORITY_RECOVERY_BASE + ':' + d.AUTHORITY_RECOVERY_PATH:
            return b'changed baseline'
        return git(*args[1:])

    def test_exact_authority_plan_preserves_deployed_govinfo_and_google_hold(self):
        with patch.object(d, 'command', side_effect=self.command):
            plan = d.latency_source_contract(REV)
            self.assertEqual(plan['mode'], 'finance-authority-recovery-api')
            self.assertEqual(plan['priorRevision'], d.AUTHORITY_RECOVERY_BASE)
            self.assertEqual(plan['roles'], ['api']); self.assertEqual(plan['runtimeSettings'], {})
            self.assertEqual(plan['priorSourcePlan']['mode'], 'finance-summer-govinfo-api')
            flattened = {path: after for path, before, after in d.latency_release_changes(REV, plan)}
            for path in (*d.SUMMER_GOVINFO_BLOBS, 'src/BigBrain.Api/Finance/FinanceResearchDatasets.cs'):
                self.assertEqual(d.blob_id(flattened[path]), d.blob_id(git('show', d.AUTHORITY_RECOVERY_BASE + ':' + path)))
            self.assertEqual(d.blob_id(flattened[d.AUTHORITY_RECOVERY_PATH]), d.blob_id(self.after))

    def test_extra_application_source_is_rejected(self):
        self.delta += b'\nsrc/BigBrain.Api/Program.cs'
        with patch.object(d, 'command', side_effect=self.command):
            with self.assertRaisesRegex(d.Blocked, 'AuthorityRecoverySourceChanged'):
                d.latency_source_contract(REV)

    def test_wrong_candidate_and_baseline_blobs_are_rejected(self):
        with patch.object(d, 'command', side_effect=self.command):
            original = self.after; self.after = b'changed candidate'
            with self.assertRaisesRegex(d.Blocked, 'AuthorityRecoveryBlobChanged'):
                d.latency_source_contract(REV)
            self.after = original; self.bad_before = True
            with self.assertRaisesRegex(d.Blocked, 'AuthorityRecoveryBaselineChanged'):
                d.latency_source_contract(REV)

    def test_new_provider_setting_is_rejected(self):
        with patch.object(d, 'command', side_effect=self.command):
            plan = d.latency_source_contract(REV)
            with self.assertRaisesRegex(d.Blocked, 'AuthorityRecoverySettingsChanged'):
                d.require_preserved_eodhd_setting(plan, True)

    def test_old_application_predecessors_fail_before_runtime_or_private_io(self):
        with patch.object(d, 'command', side_effect=self.command), patch.object(d, 'ci_green'), \
             patch.object(d, 'image_info') as image, patch.object(d, 'private_release_file') as private:
            for predecessor in (d.SUMMER_GOVINFO_BASE, d.REGIME_SOURCE_HOLD_BASE):
                originals = {'api': {'Config': {'Labels': {'org.opencontainers.image.revision': predecessor}}}, 'web': {}}
                with self.subTest(predecessor=predecessor), self.assertRaisesRegex(d.Blocked, 'LatencyRuntimeChanged'):
                    d.git_guard(REV, originals, finance_latency_release=True)
            image.assert_not_called(); private.assert_not_called()


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.env = {**d.DETERMINISTIC_SCHEDULER, 'finance__eodhd__enabled': 'false',
                    'Finance__Eodhd__ApiToken': 'synthetic-$-token', 'Finance__Eodhd__AccountActive': 'true',
                    'Finance__Eodhd__EntitlementEndsAtUtc': '2099-01-01T00:00:00Z',
                    'Finance__Eodhd__BaseUrl': 'https://synthetic.invalid', 'Security__FinanceAccessToken': 'synthetic-password'}

    def test_only_enabled_changes(self):
        after = d.eodhd_environment(self.env)
        self.assertEqual(after, {**{k:v for k,v in self.env.items() if k != 'finance__eodhd__enabled'}, 'Finance__Eodhd__Enabled': 'true'})
        self.assertEqual(self.env['finance__eodhd__enabled'], 'false')

    def test_aliases_missing_token_inactive_expired_and_scheduler_drift_block(self):
        for key, value in (('Finance:Eodhd:Enabled', 'false'), ('Finance__Eodhd__ApiToken',''),
                           ('Finance__Eodhd__AccountActive','false'), ('Finance__Eodhd__EntitlementEndsAtUtc','2020-01-01T00:00:00Z'),
                           ('Finance__Eodhd__EntitlementEndsAtUtc','bad'), ('Finance__ResearchScheduler__RecurringProgramMode','true')):
            with self.subTest(key=key,value=value), self.assertRaises(d.Blocked): d.eodhd_environment({**self.env,key:value})


class ProvenanceTests(operational.ProvenanceTests):
    # Extend the real completed overview fixture with a completed API-only PR139 receipt.
    def setUp(self):
        super().setUp()
        self.overview = self.folder
        self.proof = d.operational_provenance(self.originals)
        self.folder = self.state / ('run-'+'c'*32); self.folder.mkdir(mode=0o700)
        self.write(self.folder/'provenance.json', self.proof)
        manifest = {**d.operational_source_contract(d.LATENCY_RUNTIME), 'acceptedMain': d.LATENCY_RUNTIME,
                    'priorComposition': self.proof['priorComposition'],
                    'priorBuildReceiptSha256': self.proof['buildReceiptSha256'],
                    'priorOverviewReceiptSha256': self.proof['overviewReceiptSha256']}
        self.write(self.folder/'operational-composition.json', manifest)
        digest = 'sha256:'+d.backup.digest(self.folder/'operational-composition.json')
        self.write(self.folder/'runtime-baseline.json', d.runtime_baseline(self.originals, {}))
        previous = {r:c['Image'] for r,c in self.originals.items()}
        api = self.originals['api']; api['Image'] = 'sha256:'+'9'*64
        api['Config']['Labels'].update({'org.opencontainers.image.revision': d.LATENCY_RUNTIME,
                                       d.MEDIA_COMPOSITE_LABEL: digest,
                                       'com.docker.compose.project.config_files': str(self.folder/'release.json')})
        self.images[api['Image']] = dict(Os='linux',Architecture='amd64',Config=dict(Labels=copy.deepcopy(api['Config']['Labels'])))
        for name in ('source.tar','api.Dockerfile'):
            p=self.folder/name; p.write_bytes((self.overview/name).read_bytes()); p.chmod(0o600)
        build=copy.deepcopy(self.build); build.update(revision=d.LATENCY_RUNTIME, overviewSourceComposition=digest,
            images={r:c['Image'] for r,c in self.originals.items()},
            bases={k:v for k,v in self.bases.items() if k.startswith('mcr.microsoft.com/dotnet/')})
        build['runtime'].update(image=api['Image'],revision=d.LATENCY_RUNTIME)
        self.write(self.folder/'build.json',build)
        self.write(self.folder/'receipt.json',dict(revision=d.LATENCY_RUNTIME,images=build['images'],previous=previous,deterministicSchedulerEnabled=True))
        self.write(self.folder/'journal.jsonl',dict(phase='PASS'))
        self.write(self.folder/'release.json',{})

    # Do not rerun inherited overview-only tests with a changed fixture.
    test_completed_overview_binds_exact_both_images_and_bases = None
    test_changed_receipt_archive_recipe_or_journal_blocks = None
    test_runtime_drift_and_label_only_proof_block = None
    test_inherited_forward_decision_is_content_bound_and_keeps_unknown = None

    def test_completed_api_subset_and_prior_chain_match(self):
        proof=d.latency_provenance(self.originals)
        self.assertEqual(proof['priorRun'],self.folder.name)
        self.assertEqual(len(proof['bases']),2)
        self.assertEqual(proof['operationalPriorRun'],self.overview.name)

    def test_standard_web_source_must_be_the_recorded_prior_release(self):
        changed = copy.deepcopy(self.originals)
        changed['web']['Config']['Labels']['com.docker.compose.project.config_files'] = str(self.folder / 'release.json')
        with self.assertRaisesRegex(d.Blocked, 'LatencyWebChanged'):
            d.latency_provenance(changed)

    def test_operator_diagnostic_exact_api_base_subset_regression(self):
        import test_finance_runtime_diagnostics as diagnostics
        diagnostic = diagnostics.d
        original_run = diagnostic.subprocess.run
        def run(args, **kwargs):
            if args[0] == 'git' and args[1] not in ('archive', 'rev-parse'):
                return original_run(args, **kwargs)
            if args[0] == 'git':
                value = b'synthetic archive' if args[1] == 'archive' else b'b'*40
            elif 'ps' in args:
                role = args[-1].split('=')[-1]; value = self.originals[role]['Id'].encode()
            elif 'image' in args:
                value = json.dumps([self.images[args[-1]]]).encode()
            else:
                value = json.dumps([next(c for c in self.originals.values() if c['Id'] == args[-1])]).encode()
            return SimpleNamespace(stdout=value)
        with patch.object(diagnostic.importlib.util, 'spec_from_file_location', return_value=SimpleNamespace(loader=SimpleNamespace(exec_module=lambda module: None))), \
             patch.object(diagnostic.importlib.util, 'module_from_spec', return_value=d), \
             patch.object(diagnostic.subprocess, 'run', side_effect=run), patch('sys.stdout', new_callable=io.StringIO) as out:
            diagnostic.provenance()
        self.assertEqual(json.loads(out.getvalue())['provenance'], 'MATCHED_CURRENT_PR139_ARTIFACTS')
        # Prior receipt contains Web bases; current API build intentionally contains only two.
        self.assertNotEqual(json.loads((self.folder/'build.json').read_text())['bases'], self.proof['bases'])

    def test_receipt_base_archive_journal_and_web_drift_block(self):
        for name in ('build.json','receipt.json','provenance.json','operational-composition.json','source.tar','api.Dockerfile','journal.jsonl'):
            path=self.folder/name; before=path.read_bytes(); path.write_text('{}')
            with self.subTest(name=name), self.assertRaises((d.Blocked, KeyError)): d.latency_provenance(self.originals)
            path.write_bytes(before)
        for role in d.ROLES:
            changed=copy.deepcopy(self.originals); changed[role]['Config']['Labels'][d.MEDIA_COMPOSITE_LABEL]=OLD
            with self.assertRaises(d.Blocked): d.latency_provenance(changed)
        build=json.loads((self.folder/'build.json').read_text()); build['bases']=self.bases
        self.write(self.folder/'build.json',build)
        with self.assertRaisesRegex(d.Blocked,'LatencyBasesChanged'): d.latency_provenance(self.originals)


class ReleaseTests(unittest.TestCase):
    def test_api_only_failure_restores_old_environment_and_preserves_later_writes(self):
        fixture=operational.ReleaseTests(); fixture.setUp(); self.addCleanup(fixture.doCleanups)
        dep=fixture.dep; dep.finance_latency_release=True; dep.enable_eodhd=True
        dep.originals['api']['Config']['Labels']['org.opencontainers.image.revision'] = d.LATENCY_RUNTIME
        fixture.fixture.runtime['api']['Config']['Labels']['org.opencontainers.image.revision'] = d.LATENCY_RUNTIME
        dep.provenance.update(operationalPriorRun='run-'+'b'*32)
        env={**d.DETERMINISTIC_SCHEDULER,'Finance__Eodhd__Enabled':'false',
             'Finance__Eodhd__ApiToken':'synthetic-$-token','Finance__Eodhd__AccountActive':'true',
             'Security__FinanceAccessToken':'synthetic-password'}
        dep.originals['api']['Config']['Env']=[k+'='+v for k,v in env.items()]
        dep.config['services']['api']['environment']=copy.deepcopy(env)
        dep.rollback=d.release_config(dep.config,{r:OLD for r in d.ROLES})
        before=copy.deepcopy(dep.rollback)
        fixture.fixture.runtime['api']['Config']['Env']=list(dep.originals['api']['Config']['Env'])
        def info(image): return dict(Os='linux',Architecture='amd64',Config=dict(Env=[],Labels={
            'org.opencontainers.image.revision':REV,d.MEDIA_COMPOSITE_LABEL:dep.overview_digest}))
        with patch.object(d,'image_info',side_effect=info): dep.bind_images()
        self.assertEqual(dep.release['services']['api']['environment'],d.eodhd_environment(env))
        self.assertEqual(dep.rollback,before)
        self.assertEqual(dep.expected_environment('api',OLD),dep.originals['api']['Config']['Env'])
        self.assertEqual(dict(x.split('=',1) for x in dep.expected_environment('api',NEW)),d.eodhd_environment(env))
        def wait(role,image):
            if role=='api' and image==NEW:
                fixture.fixture.databases[0].execute("UPDATE household SET value='after-backup'")
                fixture.fixture.databases[0].commit(); raise d.Blocked('HealthDeadline')
            fixture.fixture.wait_healthy(role,image)
        dep.wait_healthy.side_effect=wait
        previous_compose = dep.compose.side_effect
        def compose(path, *args, **kwargs):
            value = previous_compose(path, *args, **kwargs)
            if args[0] == 'up' and args[-1] == 'api':
                env = json.loads(path.read_text())['services']['api']['environment']
                fixture.fixture.runtime['api']['Config']['Env'] = [k+'='+v for k,v in env.items()]
            return value
        dep.compose.side_effect=compose
        with patch.object(d,'latency_provenance',return_value=dep.provenance), self.assertRaisesRegex(d.Blocked,'HealthDeadline'): dep.execute()
        self.assertEqual(fixture.fixture.phases()[-1],'ROLLED_BACK')
        self.assertEqual(dep.changed,['api'])
        self.assertEqual(fixture.fixture.databases[0].execute('SELECT value FROM household').fetchone()[0],'after-backup')
        self.assertEqual(dep.rollback,before)
        self.assertFalse(json.loads((dep.folder/'receipt.json').read_text()).get('deterministicSchedulerEnabled',False))
        self.assertTrue(json.loads((dep.folder/'receipt.json').read_text())['eodhdEnabledOptIn'])


if __name__ == '__main__': unittest.main()
