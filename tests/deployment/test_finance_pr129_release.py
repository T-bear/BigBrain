"""PR129-only source composition and API release; synthetic receipts/data/Docker."""
import copy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import test_standard_deployment as standard_tests
from test_standard_deployment import d, container, OLD, NEW, REV


def git(*args):
    return subprocess.run(['git', *args], cwd=d.ROOT, check=True, capture_output=True).stdout


class SourceTests(unittest.TestCase):
    def test_accepted_fix_has_exact_deployed_blob_precondition(self):
        with patch.object(d, 'command', side_effect=lambda args, **kw: git(*args[1:])):
            d.pr129_source_contract(d.PR129_SOURCE)

    def test_future_application_or_security_delta_cannot_enter_mode(self):
        def command(args, **kw):
            if args[1] == 'diff' and args[-1] == REV:
                return b'src/BigBrain.Api/Finance/FinanceDataProtection.cs\0'
            return b''
        with patch.object(d, 'command', side_effect=command):
            with self.assertRaisesRegex(d.Blocked, 'PR129UnreviewedSource'):
                d.pr129_source_contract(REV)

    def test_overlay_changes_only_the_verified_file_and_records_composition(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / 'source'
            target = source / d.PR129_PATH
            target.parent.mkdir(parents=True)
            target.write_bytes(git('show', d.PR129_BASE + ':' + d.PR129_PATH))
            other = source / 'preserved'
            other.write_bytes(b'deployed source, not main')
            dep = d.Deployment(REV, {}, None, folder, finance_pr129_release=True)
            dep.folder = folder
            dep.provenance = {'buildReceiptSha256': 'a' * 64}
            with patch.object(d, 'command', side_effect=lambda args: git(*args[1:])):
                dep.pr129_source_overlay(source)
            self.assertEqual(target.read_bytes(), git('show', d.PR129_SOURCE + ':' + d.PR129_PATH))
            self.assertEqual(other.read_bytes(), b'deployed source, not main')
            self.assertEqual(dep.pr129_digest, 'sha256:' + d.backup.digest(folder / 'pr129-composition.json'))
            manifest = json.loads((folder / 'pr129-composition.json').read_text())
            self.assertEqual((manifest['beforeBlob'], manifest['afterBlob']), (d.PR129_BEFORE, d.PR129_AFTER))
            with self.assertRaisesRegex(d.Blocked, 'PR129BlobPrecondition'):
                dep.pr129_source_overlay(source)

    def test_modes_are_mutually_exclusive(self):
        for mode in ('media_release', 'media_followup', 'finance_ingress_release'):
            with self.subTest(mode=mode), self.assertRaisesRegex(d.Blocked, 'ReleaseModesConflict'):
                d.Deployment(REV, {}, None, Path('/unused'), finance_pr129_release=True, **{mode: True})


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.originals = {r: container(r) for r in d.ROLES}
        self.images = {}
        self.folders = {}
        for role, (image, revision, config_hash) in d.PR129_RUNTIME.items():
            state = 'bigbrain-standard' if role == 'api' else 'bigbrain-web-composite'
            root = self.home / '.local/state' / state
            root.mkdir(parents=True, mode=0o700)
            folder = root / ('run-' + 'a' * 32)
            folder.mkdir(mode=0o700)
            self.folders[role] = folder
            self.write(folder / 'release.json', {})
            self.write(folder / 'journal.jsonl', {'phase': 'PASS'})
            old = self.originals[role]
            old['Image'] = image
            old['Config']['Labels'].update({
                'org.opencontainers.image.revision': revision,
                'com.docker.compose.config-hash': config_hash,
                'com.docker.compose.project.config_files': str(folder / 'release.json')})
            self.images[image] = {'Id': image, 'Os': 'linux', 'Architecture': 'amd64',
                                  'Config': {'Labels': {'org.opencontainers.image.revision': revision}}}
        self.originals['api']['Config']['Labels'][d.MEDIA_COMPOSITE_LABEL] = d.PR103_LEGACY_COMPOSITE
        folder = self.folders['api']
        self.write(folder / 'receipt.json', {'revision': d.PR129_BASE, 'images': {'api': self.originals['api']['Image']}})
        for name, contents in (('source.tar', b'synthetic archive'), ('api.Dockerfile', b'pinned recipe')):
            (folder / name).write_bytes(contents)
            (folder / name).chmod(0o600)
        self.bases = {d.SDK_REPOSITORY + ':' + d.SDK_VERSION: d.SDK_REPOSITORY + '@sha256:' + '1' * 64,
                      d.RUNTIME_REPOSITORY + ':10.0': d.RUNTIME_REPOSITORY + '@sha256:' + '2' * 64}
        self.build = {'revision': d.PR129_BASE, 'tree': 'b' * 40,
                      'images': {'api': self.originals['api']['Image']}, 'mediaSourceComposition': None,
                      'archiveSha256': d.backup.digest(folder / 'source.tar'), 'bases': self.bases,
                      'sdk': {'version': d.SDK_VERSION, 'image': self.bases[d.SDK_REPOSITORY + ':' + d.SDK_VERSION]},
                      'runtime': {'image': self.originals['api']['Image'], 'revision': d.PR129_BASE,
                                  'base': self.bases[d.RUNTIME_REPOSITORY + ':10.0'],
                                  'dockerfileSha256': d.backup.digest(folder / 'api.Dockerfile')}}
        self.write(folder / 'build.json', self.build)
        self.write(self.folders['web'] / 'candidate.json', {
            'source': d.PR129_RUNTIME['web'][1], 'candidateImage': self.originals['web']['Image']})
        for mock in (patch.object(Path, 'home', return_value=self.home),
                     patch.object(d, 'image_info', side_effect=lambda image: self.images[image]),
                     patch.object(d, 'command', side_effect=self.command)):
            mock.start()
            self.addCleanup(mock.stop)

    def write(self, path, value):
        path.write_text(json.dumps(value))
        path.chmod(0o600)

    def command(self, args, **kw):
        if args[1] == 'rev-parse':
            return ('b' * 40).encode()
        if args[1] == 'archive':
            return b'synthetic archive'
        raise AssertionError('No external command')

    def test_receipt_proven_nonoverlay_build_accepts_inherited_container_composite(self):
        proof = d.pr129_provenance(self.originals)
        self.assertEqual(proof['sourceBase'], d.PR129_BASE)
        self.assertEqual(proof['bases'], self.bases)

    def test_container_label_is_insufficient_without_completed_private_receipt(self):
        path = self.folders['api'] / 'journal.jsonl'
        self.write(path, {'phase': 'SWITCHING_API'})
        with self.assertRaisesRegex(d.Blocked, 'PR129PriorCompositeUnproven'):
            d.pr129_provenance(self.originals)

    def test_source_receipt_rejects_other_tree_archive_image_revision_or_overlay(self):
        for key, value in (('tree', 'c' * 40), ('archiveSha256', '0' * 64),
                           ('images', {'api': OLD}), ('revision', REV),
                           ('mediaSourceComposition', d.PR103_LEGACY_COMPOSITE)):
            with self.subTest(key=key):
                self.write(self.folders['api'] / 'build.json', {**self.build, key: value})
                with self.assertRaisesRegex(d.Blocked, 'PR129PriorSourceUnproven'):
                    d.pr129_provenance(self.originals)

    def test_missing_insecure_or_changed_build_evidence_blocks(self):
        path = self.folders['api'] / 'source.tar'
        path.chmod(0o644)
        with self.assertRaisesRegex(d.Blocked, 'PR129PrivateEvidenceInvalid'):
            d.pr129_provenance(self.originals)
        path.chmod(0o600)
        path.write_bytes(b'changed archive')
        with self.assertRaisesRegex(d.Blocked, 'PR129PriorSourceUnproven'):
            d.pr129_provenance(self.originals)
        path.unlink()
        with self.assertRaises(OSError):
            d.pr129_provenance(self.originals)

    def test_runtime_image_config_platform_and_composition_are_pinned(self):
        original = copy.deepcopy(self.originals)
        for role in d.ROLES:
            for key, value in (('org.opencontainers.image.revision', REV),
                               ('com.docker.compose.config-hash', 'other'),
                               (d.MEDIA_COMPOSITE_LABEL, OLD)):
                with self.subTest(role=role, key=key):
                    changed = copy.deepcopy(original)
                    changed[role]['Config']['Labels'][key] = value
                    with self.assertRaises(d.Blocked):
                        d.pr129_provenance(changed)
            image = self.images[original[role]['Image']]
            image['Architecture'] = 'arm64'
            with self.assertRaisesRegex(d.Blocked, 'PR129RuntimeBaselineChanged'):
                d.pr129_provenance(original)
            image['Architecture'] = 'amd64'

    def test_unpinned_bases_or_changed_recipe_are_rejected(self):
        changed = copy.deepcopy(self.build)
        changed['bases'][d.RUNTIME_REPOSITORY + ':10.0'] = d.RUNTIME_REPOSITORY + ':latest'
        self.write(self.folders['api'] / 'build.json', changed)
        with self.assertRaisesRegex(d.Blocked, 'PR129PriorBaseUnproven'):
            d.pr129_provenance(self.originals)
        self.write(self.folders['api'] / 'build.json', self.build)
        (self.folders['api'] / 'api.Dockerfile').write_bytes(b'changed')
        with self.assertRaisesRegex(d.Blocked, 'PR129PriorBuildUnproven'):
            d.pr129_provenance(self.originals)

    def test_web_receipt_must_match_running_image_and_complete_successfully(self):
        folder = self.folders['web']
        self.write(folder / 'candidate.json', {'source': d.PR129_RUNTIME['web'][1], 'candidateImage': OLD})
        with self.assertRaisesRegex(d.Blocked, 'PR129WebReceiptMismatch'):
            d.pr129_provenance(self.originals)
        self.write(folder / 'candidate.json', {'source': d.PR129_RUNTIME['web'][1],
                                               'candidateImage': self.originals['web']['Image']})
        self.write(folder / 'journal.jsonl', {'phase': 'ROLLED_BACK'})
        with self.assertRaisesRegex(d.Blocked, 'PR129WebReceiptMismatch'):
            d.pr129_provenance(self.originals)


class ApiOnlyTests(unittest.TestCase):
    def setUp(self):
        # Reuse the existing synthetic SQLite/WAL and Docker fault harness.
        self.fixture = standard_tests.StandardTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.dep = self.fixture.dep
        self.dep.finance_pr129_release = True
        self.dep.release_roles = ('api',)
        self.dep.pr129_digest = 'sha256:' + 'd' * 64
        self.dep.images['web'] = OLD
        self.dep.release = d.release_config(self.fixture.config, self.dep.images)
        self.dep.release['services']['api'].setdefault('labels', {})[d.MEDIA_COMPOSITE_LABEL] = self.dep.pr129_digest
        def compose(path, *args, **kwargs):
            try:
                return self.fixture.compose(path, *args, **kwargs)
            finally:
                if args[0] == 'up' and args[-1] == 'api':
                    labels = copy.deepcopy(self.dep.originals['api']['Config']['Labels'])
                    if path.name == 'release.json':
                        labels[d.MEDIA_COMPOSITE_LABEL] = self.dep.pr129_digest
                    self.fixture.runtime['api']['Config']['Labels'] = labels
        self.dep.compose.side_effect = compose

    def test_only_api_switches_and_web_is_byte_for_byte_unchanged(self):
        before = copy.deepcopy(self.fixture.runtime['web'])
        self.dep.execute()
        self.assertEqual(self.dep.changed, ['api'])
        self.assertEqual(self.fixture.runtime['web'], before)
        self.assertEqual(self.fixture.phases()[-1], 'PASS')
        with self.assertRaisesRegex(d.Blocked, 'ReleaseRoleForbidden'):
            self.dep.switch('web')

    def test_failed_api_rolls_back_without_web_switch_or_lost_writes(self):
        self.fixture.fail = ('crash', 'api')
        def wait(role, image):
            if role == 'api' and image == NEW:
                raise d.Blocked('ReplacementExited')
            self.fixture.wait_healthy(role, image)
        self.dep.wait_healthy.side_effect = wait
        self.dep.execute = d.Deployment.execute.__get__(self.dep)
        before = copy.deepcopy(self.fixture.runtime['web'])
        with self.assertRaisesRegex(d.Blocked, 'ReplacementExited'):
            self.dep.execute()
        self.assertEqual(self.fixture.phases()[-1], 'ROLLED_BACK')
        self.assertEqual(self.fixture.runtime['web'], before)
        self.assertEqual(self.fixture.databases[0].execute('SELECT value FROM household').fetchone()[0], 'after-backup')
        self.assertEqual([a[-1] for cmd, a in self.fixture.calls if cmd == 'compose' and a[0] == 'up'], ['api', 'api'])

    def test_web_is_in_other_service_snapshot(self):
        with patch.object(d, 'docker', return_value=b'api\nweb\n'):
            result = d.Deployment.others(self.dep)
        self.assertEqual(set(result), {'web'})

    def test_web_drift_stops_before_switch(self):
        self.dep.others.return_value = {'web': 'changed'}
        with self.assertRaisesRegex(d.Blocked, 'OtherServiceChanged'):
            self.dep.execute()
        self.assertEqual(self.dep.changed, [])

    def test_api_probe_failure_leaves_both_originals_running(self):
        self.dep.prove_restartability.side_effect = d.Blocked('ProbeExited')
        before = copy.deepcopy(self.fixture.runtime)
        with self.assertRaisesRegex(d.Blocked, 'ProbeExited'):
            self.dep.execute()
        self.assertEqual(self.fixture.runtime, before)
        self.assertEqual(self.dep.changed, [])
        self.assertEqual(self.fixture.phases()[-1], 'PRE_SWITCH_FAILED')

    def test_uncertain_api_switch_retains_manual_review_stop_without_automatic_rollback(self):
        self.fixture.fail = ('timeout', 'api')
        before = copy.deepcopy(self.fixture.runtime['web'])
        with self.assertRaises(d.Uncertain):
            self.dep.execute()
        self.assertEqual(self.fixture.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertEqual(self.fixture.runtime['web'], before)
        self.assertEqual([a[-1] for cmd, a in self.fixture.calls if cmd == 'compose' and a[0] == 'up'], ['api'])

    def test_restartability_checks_both_api_images_only(self):
        self.dep.folder = self.fixture.root / 'proof'
        self.dep.folder.mkdir()
        with patch.object(self.dep, 'probe_image') as probe, patch.object(self.dep, 'unchanged'), \
             patch.object(d.backup, 'verify_set', return_value='synthetic'):
            d.Deployment.prove_restartability(self.dep, self.fixture.root)
        self.assertEqual([(c.args[0], c.args[1], c.args[3]) for c in probe.call_args_list],
                         [('api', OLD, 'rollback'), ('api', NEW, 'candidate')])

    def test_candidate_composite_does_not_relax_runtime_or_rollback(self):
        original = self.dep.originals['api']
        candidate = copy.deepcopy(original)
        candidate['Image'] = NEW
        candidate['Config']['Labels'][d.MEDIA_COMPOSITE_LABEL] = self.dep.pr129_digest
        self.assertTrue(self.dep.runtime_matches('api', candidate, NEW))
        self.assertTrue(self.dep.runtime_matches('api', original, OLD))
        for field in ('environment', 'network', 'privilege', 'mount', 'composite'):
            changed = copy.deepcopy(candidate)
            if field == 'environment': changed['Config']['Env'].append('UNEXPECTED=true')
            if field == 'network': changed['NetworkSettings']['Networks']['new'] = {}
            if field == 'privilege': changed['HostConfig']['Privileged'] = True
            if field == 'mount': changed['Mounts'] = []
            if field == 'composite': changed['Config']['Labels'][d.MEDIA_COMPOSITE_LABEL] = OLD
            with self.subTest(field=field):
                self.assertFalse(self.dep.runtime_matches('api', changed, NEW))

    def test_build_uses_deployed_archive_one_blob_and_prior_bases_without_building_web(self):
        files = {name: git('show', d.PR129_BASE + ':' + name) for name in (
            'global.json', 'src/BigBrain.Api/Dockerfile', d.PR129_PATH,
            'src/BigBrain.Api/Finance/FinanceDataProtection.cs')}
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w') as bundle:
            for name, body in files.items():
                entry = tarfile.TarInfo(name)
                entry.size = len(body)
                bundle.addfile(entry, io.BytesIO(body))
        archive = buffer.getvalue()
        bases = {d.SDK_REPOSITORY + ':' + d.SDK_VERSION: d.SDK_REPOSITORY + '@sha256:' + '1' * 64,
                 d.RUNTIME_REPOSITORY + ':10.0': d.RUNTIME_REPOSITORY + '@sha256:' + '2' * 64}
        self.dep.provenance = {'bases': bases, 'archiveSha256': hashlib.sha256(archive).hexdigest(),
                               'buildReceiptSha256': 'b' * 64}
        self.dep.folder = self.fixture.root / 'build'
        self.dep.folder.mkdir()
        calls = []
        env = ['DOTNET_VERSION=10.0.14', 'ASPNET_VERSION=10.0.14']
        def command(args, **kwargs):
            if args[1] == 'archive':
                self.assertEqual(args[-1], d.PR129_BASE)
                Path(args[3].removeprefix('--output=')).write_bytes(archive)
                return b''
            if args[1] in ('rev-parse', 'show'):
                return git(*args[1:])
            raise AssertionError(args)
        def docker(*args, **kwargs):
            calls.append(args)
            if args[0] == 'pull':
                self.assertIn(args[1], bases.values())
                return b''
            if args[:2] == ('image', 'inspect'):
                self.assertIn(args[2], bases.values())
                return json.dumps([{'RepoDigests': [args[2]], 'Config': {'Env': env}}]).encode()
            self.assertEqual(args[0], 'build')
            self.assertEqual(Path(args[args.index('--file') + 1]).name, 'api.Dockerfile')
            self.assertIn(d.MEDIA_COMPOSITE_LABEL + '=' + self.dep.pr129_digest, args)
            Path(args[args.index('--iidfile') + 1]).write_text(NEW)
            return b''
        def image_info(image):
            labels = {'org.opencontainers.image.revision': REV}
            if image == NEW:
                labels[d.MEDIA_COMPOSITE_LABEL] = self.dep.pr129_digest
            return {'Os': 'linux', 'Architecture': 'amd64', 'Config': {'Env': env, 'Labels': labels}}
        with patch.object(d, 'command', side_effect=command), patch.object(d, 'docker', side_effect=docker), \
             patch.object(d, 'image_info', side_effect=image_info), \
             patch.object(d, 'git_guard', return_value=self.dep.provenance):
            d.Deployment.build_images(self.dep)
        self.assertEqual(sum(call[0] == 'build' for call in calls), 1)
        for name, body in files.items():
            expected = git('show', d.PR129_SOURCE + ':' + name) if name == d.PR129_PATH else body
            self.assertEqual((self.dep.folder / 'source' / name).read_bytes(), expected)
        self.assertEqual(self.dep.release['services']['web'], self.dep.rollback['services']['web'])
        self.assertEqual(self.dep.images, {'api': NEW, 'web': OLD})
        build = json.loads((self.dep.folder / 'build.json').read_text())
        self.assertEqual(build['sourceRevision'], d.PR129_BASE)
        self.assertEqual(build['pr129SourceComposition'], self.dep.pr129_digest)
        self.assertEqual(build['bases'], bases)

    def test_bind_rejects_web_replacement_or_api_runtime_upgrade(self):
        self.dep.images['web'] = NEW
        with self.assertRaisesRegex(d.Blocked, 'PR129WebImageChanged'):
            self.dep.bind_images()
        self.dep.images['web'] = OLD
        before = {'Env': ['DOTNET_VERSION=10.0.13', 'ASPNET_VERSION=10.0.13'],
                  'Labels': {'org.opencontainers.image.revision': REV}}
        after = {'Env': ['DOTNET_VERSION=10.0.14', 'ASPNET_VERSION=10.0.14'],
                 'Labels': {'org.opencontainers.image.revision': REV,
                            d.MEDIA_COMPOSITE_LABEL: self.dep.pr129_digest}}
        with patch.object(d, 'image_info', side_effect=[{'Config': before},
             {'Config': after, 'Os': 'linux', 'Architecture': 'amd64'}]):
            with self.assertRaisesRegex(d.Blocked, 'PR129ImageCompositionMismatch'):
                self.dep.bind_images()


if __name__ == '__main__':
    unittest.main()
