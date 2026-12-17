"""Pinned PR144 release: local Git reads and synthetic receipts/runtime only."""
import copy
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from test_standard_deployment import d, OLD, NEW, REV, GIT_GUARD
from test_finance_pr129_release import git
import test_finance_latency_release as latency
import test_finance_operational_release as operational


def local_git(args, **kwargs):
    if args[0] != 'git' or args[1] not in ('show', 'diff', 'merge-base', 'archive', 'rev-parse', 'ls-tree'):
        raise AssertionError('Only local read-only Git is permitted')
    try:
        return git(*args[1:])
    except subprocess.CalledProcessError:
        raise d.Blocked('CommandFailed') from None


class SourceTests(unittest.TestCase):
    def test_existing_receipt_contracts_match_the_pr143_runner(self):
        prior = {'__name__': 'pr143_standard', '__file__': str(d.ROOT / 'scripts/deploy-standard.py')}
        exec(compile(git('show', d.WIKI_BASE + ':scripts/deploy-standard.py'), prior['__file__'], 'exec'), prior)
        prior['command'] = local_git
        with patch.object(d, 'command', side_effect=local_git):
            for revision in (d.LINEAGE_BASE, d.WIKI_BASE):
                with self.subTest(revision=revision):
                    self.assertEqual(d.latency_source_contract(revision), prior['latency_source_contract'](revision))

    def test_composed_pr143_to_candidate_changes_exactly_four_pinned_files(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(d, 'command', side_effect=local_git):
            trees = []
            for revision in (d.WIKI_BASE, d.WIKI_SOURCE):
                folder = Path(tmp) / revision; folder.mkdir()
                source = folder / 'source'; source.mkdir()
                with tarfile.open(fileobj=io.BytesIO(git('archive', d.PR129_BASE))) as bundle:
                    bundle.extractall(source, filter='data')
                dep = d.Deployment(revision, {}, None, Path(tmp), finance_latency_release=True)
                dep.folder = folder
                dep.provenance = dict(buildReceiptSha256='a'*64, overviewReceiptSha256='b'*64, priorComposition=OLD)
                dep.overview_source_overlay(source)
                trees.append({str(p.relative_to(source)): p.read_bytes() for p in source.rglob('*') if p.is_file()})
            before, after = trees
            self.assertEqual({p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}, set(d.WIKI_PATHS))
            plan = d.latency_source_contract(d.WIKI_SOURCE)
            self.assertEqual(plan['priorRevision'], d.WIKI_BASE)
            self.assertEqual(plan['mode'], 'finance-wiki-preview-api')
            for path, spec in plan['changes'].items():
                self.assertEqual(d.blob_id(after[path]), spec['afterBlob'])
            for path in d.WIKI_PATHS:
                self.assertEqual(after[path], git('show', d.WIKI_SOURCE + ':' + path))
            self.assertEqual(after[d.LINEAGE_PATH], git('show', d.WIKI_BASE + ':' + d.LINEAGE_PATH))
            self.assertEqual(dep.release_roles, ('api',))
            self.assertFalse(dep.enable_eodhd or dep.enable_deterministic_scheduler)
            manifest = json.loads((folder / 'latency-composition.json').read_text())
            self.assertEqual(manifest, {**plan, 'acceptedMain': d.WIKI_SOURCE,
                'priorComposition': OLD, 'priorBuildReceiptSha256': 'a'*64,
                'priorOperationalReceiptSha256': 'b'*64})

    def test_future_source_build_config_or_same_path_edits_block(self):
        # A virtual descendant avoids writing Git objects/commits while exercising real guards.
        for path in (*d.WIKI_PATHS, d.LINEAGE_PATH, 'src/BigBrain.Api/Program.cs',
                     'src/BigBrain.Web/src/api.ts', 'src/BigBrain.Api/Finance/Unapproved.cs',
                     'src/BigBrain.Api/Dockerfile', 'compose.yaml', 'Directory.Build.props',
                     'infrastructure/unapproved', 'compose.test.yaml'):
            def command(args, **kwargs):
                if args[:3] == ['git', 'merge-base', '--is-ancestor'] and args[-1] == REV:
                    return b''
                if args[:3] == ['git', 'diff', '--name-only'] and args[4] == REV:
                    baseline = args[3]
                    if baseline == d.WIKI_SOURCE:
                        return path.encode()
                    actual = local_git([*args[:4], d.WIKI_SOURCE, *args[5:]])
                    return actual + b'\n' + path.encode()
                return local_git(args, **kwargs)
            with self.subTest(path=path), patch.object(d, 'command', side_effect=command):
                with self.assertRaises(d.Blocked):
                    d.latency_source_contract(REV)

    def test_only_tooling_descendant_with_identical_source_can_plan(self):
        def command(args, **kwargs):
            if args[:3] == ['git', 'merge-base', '--is-ancestor'] and args[-1] == REV:
                return b''
            return local_git([a.replace(REV, d.WIKI_SOURCE) for a in args], **kwargs)
        with patch.object(d, 'command', side_effect=command):
            self.assertEqual(d.latency_source_contract(REV), d.latency_source_contract(d.WIKI_SOURCE))

    def test_older_candidate_without_authority_fix_blocks(self):
        with patch.object(d, 'command', side_effect=local_git), self.assertRaises(d.Blocked):
            d.latency_source_contract(git('rev-parse', 'ec9005f').decode().strip())

    def test_overlay_rejects_unexpected_existing_file_and_symlink(self):
        new_path = next(p for p, existed in d.WIKI_PATHS.items() if not existed)
        for symlink in (False, True):
            with self.subTest(symlink=symlink), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp); source = folder / 'source'; source.mkdir()
                with tarfile.open(fileobj=io.BytesIO(git('archive', d.PR129_BASE))) as bundle:
                    bundle.extractall(source, filter='data')
                target = source / new_path
                if symlink:
                    target.symlink_to(folder / 'missing')
                else:
                    target.write_text('unexpected existing bytes')
                dep = d.Deployment(d.WIKI_SOURCE, {}, None, folder, finance_latency_release=True)
                dep.folder = folder
                with patch.object(d, 'command', side_effect=local_git), self.assertRaisesRegex(d.Blocked, 'LatencyBlobPrecondition'):
                    dep.overview_source_overlay(source)

    def test_settings_opt_in_rejected_before_runtime_access(self):
        dep = d.Deployment(d.WIKI_SOURCE, {}, None, Path('/unused'), finance_latency_release=True, enable_eodhd=True)
        with patch.object(d, 'command', side_effect=local_git), patch.object(dep, 'current') as current:
            with self.assertRaisesRegex(d.Blocked, 'WikiSettingsChanged'):
                dep.preflight()
            current.assert_not_called()
        with patch('sys.argv', ['deploy-standard.py', '--revision', d.WIKI_SOURCE,
                               '--finance-latency-release', '--enable-eodhd', '--source-plan']), \
             patch.object(d, 'command', side_effect=local_git), self.assertRaisesRegex(d.Blocked, 'WikiSettingsChanged'):
            d.main()


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.fixture = latency.ProvenanceTests(); self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.hops = []
        for revision, suffix, enabled in ((d.LINEAGE_BASE, '1', True), (d.WIKI_BASE, '2', False)):
            self.add_hop(revision, suffix, enabled)

    def add_hop(self, revision, suffix, enabled):
        f = self.fixture
        previous = {d.LINEAGE_BASE: d.LATENCY_RUNTIME, d.WIKI_BASE: d.LINEAGE_BASE,
                    d.SCHEMA_COMPAT_BASE: d.WIKI_BASE,
                    d.CORPORATE_ACTION_BASE: d.SCHEMA_COMPAT_BASE}[revision]
        proof = d.latency_prior_provenance(f.originals, previous)
        previous_folder = f.folder
        folder = f.state / ('run-' + suffix*32); folder.mkdir(mode=0o700)
        f.write(folder / 'provenance.json', proof)
        manifest = {**d.latency_source_contract(revision), 'acceptedMain': revision,
            'priorComposition': proof['priorComposition'], 'priorBuildReceiptSha256': proof['buildReceiptSha256'],
            'priorOperationalReceiptSha256': proof['overviewReceiptSha256']}
        f.write(folder / 'latency-composition.json', manifest)
        digest = 'sha256:' + d.backup.digest(folder / 'latency-composition.json')
        f.write(folder / 'runtime-baseline.json', d.runtime_baseline(f.originals, {}))
        previous = {r: c['Image'] for r, c in f.originals.items()}
        api = f.originals['api']; api['Image'] = 'sha256:' + suffix*64
        api['Config']['Labels'].update({'org.opencontainers.image.revision': revision,
            d.MEDIA_COMPOSITE_LABEL: digest, 'com.docker.compose.project.config_files': str(folder / 'release.json')})
        f.images[api['Image']] = dict(Os='linux', Architecture='amd64', Config=dict(Labels=copy.deepcopy(api['Config']['Labels'])))
        for name in ('source.tar', 'api.Dockerfile'):
            path = folder / name; path.write_bytes((previous_folder / name).read_bytes()); path.chmod(0o600)
        build = json.loads((previous_folder / 'build.json').read_text())
        build.update(revision=revision, overviewSourceComposition=digest, images={r: c['Image'] for r, c in f.originals.items()})
        build['runtime'].update(image=api['Image'], revision=revision)
        f.write(folder / 'build.json', build)
        f.write(folder / 'receipt.json', dict(revision=revision, images=build['images'], previous=previous, eodhdEnabledOptIn=enabled))
        f.write(folder / 'journal.jsonl', dict(phase='PASS'))
        f.write(folder / 'release.json', {})
        f.folder = folder; self.hops.append(folder)

    def test_compatibility_requires_completed_wiki_receipt_with_preserved_settings(self):
        f = self.fixture
        self.add_hop(d.SCHEMA_COMPAT_BASE, '3', False)
        proof = d.latency_prior_provenance(f.originals, d.SCHEMA_COMPAT_BASE)
        self.assertEqual(proof['priorRun'], f.folder.name)
        path = f.folder / 'receipt.json'
        receipt = json.loads(path.read_text())
        receipt['eodhdEnabledOptIn'] = True
        f.write(path, receipt)
        with self.assertRaisesRegex(d.Blocked, 'LatencyBuildChanged'):
            d.latency_prior_provenance(f.originals, d.SCHEMA_COMPAT_BASE)

    def test_exact_pr143_chain_and_pending_run_check(self):
        f = self.fixture
        proof = d.latency_prior_provenance(f.originals, d.WIKI_BASE)
        self.assertEqual(proof['priorRun'], f.folder.name)
        self.assertEqual(proof['bases'], json.loads((f.folder / 'build.json').read_text())['bases'])
        dep = d.Deployment(d.WIKI_SOURCE, {}, None, f.state, finance_latency_release=True)
        dep.originals = f.originals; dep.provenance = proof
        dep.pending_runs()
        pending = f.state / ('run-' + 'f'*32); pending.mkdir(mode=0o700)
        f.write(pending / 'journal.jsonl', dict(phase='BUILDING'))
        with self.assertRaisesRegex(d.Blocked, 'PreviousRunNeedsReview'):
            dep.pending_runs()

    def test_each_receipt_hop_missing_tampered_or_incomplete_blocks(self):
        for folder in self.hops:
            for name in ('build.json', 'receipt.json', 'provenance.json', 'latency-composition.json',
                         'source.tar', 'api.Dockerfile', 'journal.jsonl', 'runtime-baseline.json'):
                path = folder / name; before = path.read_bytes()
                with self.subTest(hop=folder.name, name=name):
                    path.write_text('{}')
                    with self.assertRaises((d.Blocked, KeyError)):
                        d.latency_prior_provenance(self.fixture.originals, d.WIKI_BASE)
                    path.unlink()
                    with self.assertRaises((d.Blocked, OSError)):
                        d.latency_prior_provenance(self.fixture.originals, d.WIKI_BASE)
                    path.write_bytes(before); path.chmod(0o600)

    def test_label_only_wrong_runtime_web_and_unknown_prior_block(self):
        for role in d.ROLES:
            for key, value in (('org.opencontainers.image.revision', REV), (d.MEDIA_COMPOSITE_LABEL, OLD),
                               ('com.docker.compose.project.config_files', '/untrusted/release.json')):
                changed = copy.deepcopy(self.fixture.originals)
                changed[role]['Config']['Labels'][key] = value
                with self.subTest(role=role, key=key), self.assertRaises(d.Blocked):
                    d.latency_prior_provenance(changed, d.WIKI_BASE)
        with self.assertRaisesRegex(d.Blocked, 'LatencyPriorRevisionChanged'):
            d.latency_prior_provenance(self.fixture.originals, REV)
        with self.assertRaises(d.Blocked):
            d.latency_prior_provenance(self.fixture.originals, d.LINEAGE_BASE)

    def test_exact_main_ci_and_receipts_remain_required(self):
        f = self.fixture
        underlying = d.command
        def command(args, **kwargs):
            if args[:2] == ['git', 'ls-remote']: return (d.WIKI_SOURCE + '\trefs/heads/main').encode()
            if args == ['git', 'rev-parse', 'HEAD']: return d.WIKI_SOURCE.encode()
            if args[:2] == ['git', 'status']: return b''
            return underlying(args, **kwargs)
        with patch.object(d, 'command', side_effect=command), patch.object(d, 'ci_green') as ci:
            self.assertEqual(GIT_GUARD(d.WIKI_SOURCE, f.originals, finance_latency_release=True)['priorRun'], f.folder.name)
            ci.assert_called_once_with(d.WIKI_SOURCE)
            ci.side_effect = d.Blocked('CiNotGreen')
            with self.assertRaisesRegex(d.Blocked, 'CiNotGreen'):
                GIT_GUARD(d.WIKI_SOURCE, f.originals, finance_latency_release=True)
        with patch.object(d, 'command', return_value=(REV + '\trefs/heads/main').encode()), self.assertRaisesRegex(d.Blocked, 'NotCurrentRemoteMain'):
            GIT_GUARD(d.WIKI_SOURCE, f.originals, finance_latency_release=True)


class ReleaseTests(unittest.TestCase):
    def test_api_only_failure_preserves_config_web_and_later_writes(self):
        fixture = operational.ReleaseTests(); fixture.setUp(); self.addCleanup(fixture.doCleanups)
        dep = fixture.dep; dep.finance_latency_release = True
        dep.originals['api']['Config']['Labels']['org.opencontainers.image.revision'] = d.WIKI_BASE
        dep.provenance.update(operationalPriorRun='run-' + 'b'*32)
        env = {**d.DETERMINISTIC_SCHEDULER, 'Finance__Eodhd__Enabled': 'true',
               'Finance__Eodhd__ApiToken': 'synthetic-only', 'Telemetry__Enabled': 'true',
               'Finance__ResearchScheduler__ScheduledUtcHour': '3'}
        dep.config['services']['api']['environment'] = copy.deepcopy(env)
        dep.originals['api']['Config']['Env'] = [k+'='+v for k, v in env.items()]
        fixture.fixture.runtime['api'] = copy.deepcopy(dep.originals['api'])
        dep.rollback = d.release_config(dep.config, {r: OLD for r in d.ROLES})
        before = copy.deepcopy(dep.rollback)
        def info(image):
            return dict(Os='linux', Architecture='amd64', Config=dict(Env=[], Labels={
                'org.opencontainers.image.revision': REV, d.MEDIA_COMPOSITE_LABEL: dep.overview_digest}))
        with patch.object(d, 'image_info', side_effect=info): dep.bind_images()
        self.assertEqual(dep.release['services']['api']['environment'], env)
        self.assertEqual(dep.release['services']['web'], before['services']['web'])
        self.assertEqual(dep.rollback, before)
        def wait(role, image):
            if role == 'api' and image == NEW:
                fixture.fixture.databases[0].execute("UPDATE household SET value='after-backup'")
                fixture.fixture.databases[0].commit()
                raise d.Blocked('HealthDeadline')
            fixture.fixture.wait_healthy(role, image)
        dep.wait_healthy.side_effect = wait
        with patch.object(d, 'lineage_provenance', return_value=dep.provenance) as proof, \
             self.assertRaisesRegex(d.Blocked, 'HealthDeadline'):
            dep.execute()
        proof.assert_called_with(dep.originals, d.WIKI_BASE)
        self.assertEqual(fixture.fixture.phases()[-1], 'ROLLED_BACK')
        self.assertEqual(dep.changed, ['api'])
        self.assertEqual(dep.rollback, before)
        self.assertEqual(fixture.fixture.databases[0].execute('SELECT value FROM household').fetchone()[0], 'after-backup')
        self.assertEqual([a[-1] for cmd, a in fixture.fixture.calls if cmd == 'compose' and a[0] == 'up'], ['api', 'api'])
        self.assertIs(json.loads((dep.folder / 'receipt.json').read_text())['eodhdEnabledOptIn'], False)


if __name__ == '__main__':
    unittest.main()
