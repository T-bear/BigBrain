"""BB165 paired release: synthetic receipts/configuration, public Git reads only."""
import copy
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import test_standard_deployment as standard
import test_finance_latency_release as latency
from test_finance_pr129_release import git

d, REV, OLD, NEW = standard.d, standard.REV, standard.OLD, standard.NEW
API_NEW = 'sha256:' + '5' * 64
WEB_NEW = 'sha256:' + '6' * 64


class Candidate:
    """A synthetic revision backed by the accepted parent and pinned Git blobs."""
    def __init__(self):
        self.delta = set(d.DAILY_EVIDENCE_BLOBS)
        self.paths = set(git('diff', '--name-only', d.LATENCY_RUNTIME, d.DAILY_EVIDENCE_BASE,
                             '--', *d.MEDIA_INPUTS, 'infrastructure/', 'compose.test.yaml').decode().splitlines()) | self.delta
        self.bad_before = None
        self.bad_after = None
        self.web_baseline_changed = False

    def __call__(self, args, **kwargs):
        if args[:3] == ['git', 'merge-base', '--is-ancestor'] and args[-1] == REV:
            return b''
        if args == ['git', 'merge-base', d.DAILY_EVIDENCE_BASE, REV]:
            return d.DAILY_EVIDENCE_BASE.encode()
        if args[:3] == ['git', 'diff', '--name-only'] and args[3:5] == [d.LATENCY_RUNTIME, REV]:
            return '\n'.join(sorted(self.paths)).encode()
        if args[:3] == ['git', 'diff', '--name-only'] and args[3:5] == [d.DAILY_EVIDENCE_BASE, REV]:
            return '\n'.join(sorted(self.delta)).encode()
        if self.web_baseline_changed and args[:5] == ['git', 'diff', '--name-only', d.OPERATIONAL_RUNTIME, d.DAILY_EVIDENCE_BASE]:
            return b'src/BigBrain.Web/src/types.ts'
        if args[:2] == ['git', 'show']:
            revision, path = args[2].split(':', 1)
            if revision == REV:
                if path == self.bad_after:
                    return b'changed candidate'
                if path in d.DAILY_EVIDENCE_BLOBS:
                    return git('cat-file', 'blob', d.DAILY_EVIDENCE_BLOBS[path]['afterBlob'])
                return git('show', d.DAILY_EVIDENCE_BASE + ':' + path)
            if revision == d.DAILY_EVIDENCE_BASE and path == self.bad_before:
                return b'changed accepted parent'
        return git(*args[1:])


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.candidate = Candidate()
        self.addCleanup(patch.stopall)
        patch.object(d, 'command', side_effect=self.candidate).start()
        patch.object(d, 'docker', side_effect=AssertionError('No real Docker')).start()

    def test_exact_paired_overlay_preserves_cumulative_source(self):
        plan = d.latency_source_contract(REV)
        self.assertEqual((plan['mode'], plan['priorRevision'], plan['roles'], plan['runtimeSettings']),
                         (d.DAILY_EVIDENCE_MODE, d.DAILY_EVIDENCE_BASE, list(d.ROLES), {}))
        self.assertEqual(plan['priorSourcePlan']['mode'], 'finance-authority-recovery-api')
        self.assertEqual(plan['priorSourcePlan']['priorSourcePlan']['mode'], 'finance-summer-govinfo-api')
        flattened = {path: after for path, before, after in d.latency_release_changes(REV, plan)}
        self.assertEqual(len(plan['changes']), 8)
        for path, spec in d.DAILY_EVIDENCE_BLOBS.items():
            self.assertEqual(d.blob_id(flattened[path]), spec['runtimeAfterBlob'] if path == 'src/BigBrain.Api/Finance/FinanceOverview.cs' else spec['afterBlob'])
        for path in (*d.SUMMER_GOVINFO_BLOBS, d.AUTHORITY_RECOVERY_PATH,
                     'src/BigBrain.Api/Finance/FinanceResearchDatasets.cs'):
            self.assertEqual(flattened[path], git('show', d.DAILY_EVIDENCE_BASE + ':' + path))

    def test_extra_or_missing_runtime_input_is_rejected(self):
        for extra in ('src/BigBrain.Api/Program.cs', 'src/BigBrain.Web/unrelated.ts',
                      'Directory.Build.props', 'infrastructure/compose.yaml', 'compose.test.yaml'):
            with self.subTest(extra=extra):
                self.candidate.delta = set(d.DAILY_EVIDENCE_BLOBS) | {extra}
                with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceSourceChanged'):
                    d.latency_source_contract(REV)
        self.candidate.delta = set(d.DAILY_EVIDENCE_BLOBS) - {'src/BigBrain.Web/src/types.ts'}
        with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceSourceChanged'):
            d.latency_source_contract(REV)

    def test_wrong_api_web_parent_or_operational_web_baseline_is_rejected(self):
        for path in ('src/BigBrain.Api/Finance/FinanceOverview.cs', 'src/BigBrain.Web/src/types.ts'):
            with self.subTest(path=path):
                self.candidate.bad_after = path
                with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceBlobChanged'):
                    d.latency_source_contract(REV)
                self.candidate.bad_after = None
                self.candidate.bad_before = path
                with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceBaselineChanged'):
                    d.latency_source_contract(REV)
                self.candidate.bad_before = None
        self.candidate.web_baseline_changed = True
        with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceWebBaselineChanged'):
            d.latency_source_contract(REV)

    def test_provider_opt_in_is_rejected(self):
        plan = d.latency_source_contract(REV)
        d.require_preserved_eodhd_setting(plan, False)
        with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceSettingsChanged'):
            d.require_preserved_eodhd_setting(plan, True)


class RuntimeOverlayTests(unittest.TestCase):
    path = 'src/BigBrain.Api/Finance/FinanceOverview.cs'
    marker = b'    private FinanceOverviewProspective ProspectiveOverview()'

    def setUp(self):
        self.spec = d.DAILY_EVIDENCE_BLOBS[self.path]
        self.before = git('show', d.PR129_BASE + ':' + self.path)
        self.git_before = git('show', d.DAILY_EVIDENCE_BASE + ':' + self.path)
        self.accepted = git('cat-file', 'blob', self.spec['afterBlob'])

    def test_only_evidence_prefix_changes_and_prospective_runtime_is_byte_identical(self):
        before, after = d.daily_overview_runtime_change(self.before, self.git_before, self.accepted)
        self.assertEqual(d.blob_id(before), 'a0c0bea31d99470477390a627b897ba717ade4bb')
        self.assertEqual(d.blob_id(after), '98d9926557c6cc7c64a6b7882345052f88a0ba99')
        self.assertEqual(after.split(self.marker, 1)[0], self.accepted.split(self.marker, 1)[0])
        self.assertEqual(after.split(self.marker, 1)[1], self.before.split(self.marker, 1)[1])
        self.assertEqual(self.accepted.split(self.marker, 1)[1], self.git_before.split(self.marker, 1)[1])
        self.assertNotEqual(after, self.accepted)

    def test_all_four_bindings_and_private_tail_are_enforced(self):
        for key in ('runtimeBeforeBlob', 'beforeBlob', 'afterBlob', 'runtimeAfterBlob'):
            with self.subTest(pin=key), patch.dict(self.spec, {key: '0' * 40}):
                with self.assertRaises(d.Blocked):
                    d.daily_overview_runtime_change(self.before, self.git_before, self.accepted)
        # Update the candidate hash too: this must reach and fail the independent tail guard.
        changed = self.accepted + b'\n// unapproved prospective method tail\n'
        with patch.dict(self.spec, {'afterBlob': d.blob_id(changed)}):
            with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceProspectiveChanged'):
                d.daily_overview_runtime_change(self.before, self.git_before, changed)
        duplicated = self.accepted + self.marker
        with patch.dict(self.spec, {'afterBlob': d.blob_id(duplicated)}):
            with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceProspectiveChanged'):
                d.daily_overview_runtime_change(self.before, self.git_before, duplicated)


class FirstRuntimeRead(Exception):
    pass


class RoleSelectionTests(unittest.TestCase):
    def preflight_until_runtime(self, plan, **kwargs):
        dep = d.Deployment(REV, {}, None, Path('/unused'), finance_latency_release=True, **kwargs)
        with patch.object(d, 'latency_source_contract', return_value=plan), \
             patch.object(dep, 'current', side_effect=FirstRuntimeRead), \
             patch.object(d, 'docker', side_effect=AssertionError('No Docker mutation')):
            with self.assertRaises(FirstRuntimeRead):
                dep.preflight()
        return dep

    def test_only_exact_daily_plan_selects_both_before_first_runtime_read(self):
        paired = dict(mode=d.DAILY_EVIDENCE_MODE, roles=list(d.ROLES), runtimeSettings={}, priorRevision=d.DAILY_EVIDENCE_BASE)
        dep = self.preflight_until_runtime(paired)
        self.assertEqual(dep.release_roles, d.ROLES)
        self.assertTrue(dep.paired_finance_release)
        old = dict(mode='finance-authority-recovery-api', roles=['api'], runtimeSettings={}, priorRevision=d.AUTHORITY_RECOVERY_BASE)
        dep = self.preflight_until_runtime(old)
        self.assertEqual(dep.release_roles, ('api',))
        self.assertFalse(dep.paired_finance_release)

    def test_invalid_pair_settings_or_maintenance_reject_before_runtime(self):
        base = dict(mode=d.DAILY_EVIDENCE_MODE, roles=list(d.ROLES), runtimeSettings={}, priorRevision=d.DAILY_EVIDENCE_BASE)
        for change, kwargs, reason in (({'roles': ['api']}, {}, 'DailyEvidenceRolesChanged'),
                                       ({'runtimeSettings': {'new': True}}, {}, 'DailyEvidenceRolesChanged'),
                                       ({}, {'finance_scientific_maintenance': True}, 'ScientificMaintenanceScopeInvalid')):
            dep = d.Deployment(REV, {}, None, Path('/unused'), finance_latency_release=True, **kwargs)
            with self.subTest(change=change, kwargs=kwargs), \
                 patch.object(d, 'latency_source_contract', return_value={**base, **change}), \
                 patch.object(dep, 'current') as current, patch.object(d, 'docker') as docker:
                with self.assertRaisesRegex(d.Blocked, reason):
                    dep.preflight()
                current.assert_not_called(); docker.assert_not_called()


class WebBaseTests(unittest.TestCase):
    def setUp(self):
        self.fx = latency.ProvenanceTests()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.prior = d.latency_provenance(self.fx.originals)
        self.web = self.fx.originals['web']['Image']

    def test_retained_operational_receipt_provides_exact_node_and_nginx(self):
        self.assertEqual(d.paired_web_bases(self.fx.state, self.prior, self.web), d.OVERVIEW_BASES)
        self.assertEqual(len(d.paired_web_bases(self.fx.state, self.prior, self.web)), 2)

    def test_wrong_image_missing_receipt_or_unverified_receipt_is_rejected(self):
        with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceWebReceiptChanged'):
            d.paired_web_bases(self.fx.state, self.prior, NEW)
        with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceWebReceiptMissing'):
            d.paired_web_bases(self.fx.state, {**self.prior, 'operationalPriorRun': '../escape'}, self.web)
        self.fx.write(self.fx.overview / 'journal.jsonl', {'phase': 'MANUAL_REVIEW_REQUIRED'})
        with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceWebReceiptChanged'):
            d.paired_web_bases(self.fx.state, self.prior, self.web)

    def test_wrong_node_or_nginx_digest_is_rejected(self):
        path = self.fx.overview / 'build.json'
        original = json.loads(path.read_text())
        for ref in d.OVERVIEW_BASES:
            altered = copy.deepcopy(original); altered['bases'][ref] = 'wrong@sha256:' + '0' * 64
            self.fx.write(path, altered)
            with self.subTest(ref=ref), self.assertRaisesRegex(d.Blocked, 'DailyEvidenceWebBasesChanged'):
                d.paired_web_bases(self.fx.state, self.prior, self.web)
        self.fx.write(path, original)


class ImageBindingTests(unittest.TestCase):
    def setUp(self):
        self.fx = standard.StandardTests(); self.fx.setUp()
        self.addCleanup(self.fx.tearDown)
        self.dep = self.fx.dep
        self.dep.finance_operational_release = self.dep.finance_latency_release = True
        self.dep.paired_finance_release = True
        self.dep.release_roles = d.ROLES
        self.dep.overview_digest = 'sha256:' + 'd' * 64
        self.dep.images = {'api': API_NEW, 'web': WEB_NEW}
        self.infos = {OLD: {'Os': 'linux', 'Architecture': 'amd64', 'Config': {'Env': []}}}
        for role, image in self.dep.images.items():
            self.infos[image] = {'Os': 'linux', 'Architecture': 'amd64', 'Config': {'Env': [], 'Labels': {
                'org.opencontainers.image.revision': REV, d.MEDIA_COMPOSITE_LABEL: self.dep.overview_digest}}}
        self.image = patch.object(d, 'image_info', side_effect=lambda image: copy.deepcopy(self.infos[image])); self.image.start()
        self.addCleanup(self.image.stop)

    def test_both_images_and_compose_labels_are_bound(self):
        self.dep.bind_images()
        for role, image in self.dep.images.items():
            service = self.dep.release['services'][role]
            self.assertEqual(service['image'], image)
            self.assertEqual(service['labels']['org.opencontainers.image.revision'], REV)
            self.assertEqual(service['labels'][d.MEDIA_COMPOSITE_LABEL], self.dep.overview_digest)
        self.assertEqual(self.dep.release['services']['api']['environment'], self.fx.config['services']['api']['environment'])

    def test_api_and_web_content_runtime_or_identity_drift_is_rejected(self):
        for image in (API_NEW, WEB_NEW):
            original = copy.deepcopy(self.infos[image])
            for field, value, reason in (('Env', ['ADDED=true'], 'OverviewImageCompositionMismatch'),
                                         ('User', 'root', 'ImageRuntimeContractChanged')):
                self.infos[image]['Config'][field] = value
                with self.subTest(image=image, field=field), self.assertRaisesRegex(d.Blocked, reason):
                    self.dep.bind_images()
                self.infos[image] = copy.deepcopy(original)
            self.infos[image]['Config']['Labels'][d.MEDIA_COMPOSITE_LABEL] = 'sha256:' + '0' * 64
            with self.assertRaisesRegex(d.Blocked, 'OverviewImageCompositionMismatch'):
                self.dep.bind_images()
            self.infos[image] = copy.deepcopy(original)
            self.infos[image]['Config']['Labels']['org.opencontainers.image.revision'] = '0' * 40
            with self.assertRaisesRegex(d.Blocked, 'ImageRevisionMismatch'):
                self.dep.bind_images()
            self.infos[image] = original

    def test_older_api_only_lane_still_forbids_web_replacement(self):
        self.dep.paired_finance_release = False; self.dep.release_roles = ('api',)
        with self.assertRaisesRegex(d.Blocked, 'PR129WebImageChanged'):
            self.dep.bind_images()
        self.dep.images['web'] = OLD
        self.dep.bind_images()
        self.assertEqual(self.dep.release['services']['web']['image'], OLD)
        self.assertNotIn('labels', self.dep.release['services']['web'])


class BuilderTests(unittest.TestCase):
    def test_paired_builder_uses_four_retained_pins_and_readable_web_fix(self):
        fx = standard.StandardTests(); fx.setUp(); self.addCleanup(fx.tearDown)
        dep = fx.dep
        dep.finance_operational_release = dep.finance_latency_release = dep.paired_finance_release = True
        dep.release_roles = d.ROLES; dep.overview_digest = 'sha256:' + 'd' * 64
        dep.folder = fx.state / ('run-' + 'f' * 32); dep.folder.mkdir(mode=0o700)
        runtime_env = ['DOTNET_VERSION=10.0.14', 'ASPNET_VERSION=10.0.14']
        web_old = 'sha256:' + '4' * 64
        dep.originals['api']['Config']['Env'] = runtime_env
        dep.originals['web']['Image'] = web_old
        bases = {d.SDK_REPOSITORY + ':' + d.SDK_VERSION: d.SDK_REPOSITORY + '@sha256:' + '1' * 64,
                 d.RUNTIME_REPOSITORY + ':10.0': d.RUNTIME_REPOSITORY + '@sha256:' + '2' * 64}
        dep.provenance = dict(bases=bases, buildReceiptSha256='a'*64, overviewReceiptSha256='b'*64,
                              priorComposition=OLD)
        archive = git('archive', d.PR129_BASE)
        dep.provenance['archiveSha256'] = hashlib.sha256(archive).hexdigest()
        d.git_guard.return_value = dep.provenance
        candidate = Candidate(); commands = []; calls = []
        def command(args, **kwargs):
            commands.append(args)
            if args[:2] == ['git', 'archive']:
                output = next(x.split('=', 1)[1] for x in args if x.startswith('--output='))
                Path(output).write_bytes(archive); return b''
            return candidate(args, **kwargs)
        def docker(*args, **kwargs):
            calls.append(args)
            if args[0] == 'pull': return b''
            if args[:2] == ('image', 'inspect'):
                return json.dumps([dict(RepoDigests=[args[2]], Config=dict(Env=runtime_env))]).encode()
            if args[0] == 'build':
                iid = Path(args[args.index('--iidfile') + 1])
                iid.write_text(API_NEW if iid.stem == 'api' else WEB_NEW); return b''
            raise AssertionError(args)
        def image_info(image):
            role = 'web' if image in (WEB_NEW, web_old) else 'api'
            labels = {'org.opencontainers.image.revision': REV, d.MEDIA_COMPOSITE_LABEL: dep.overview_digest}
            return dict(Os='linux', Architecture='amd64', Config=dict(Env=[] if role == 'web' else runtime_env,
                                                                     Labels=labels))
        with patch.object(d, 'command', side_effect=command), patch.object(d, 'docker', side_effect=docker), \
             patch.object(d, 'image_info', side_effect=image_info), patch.object(dep, 'unchanged'), \
             patch.object(d, 'paired_web_bases', return_value=copy.deepcopy(d.OVERVIEW_BASES)) as web_bases:
            d.Deployment.build_images(dep)
        web_bases.assert_called_once_with(fx.state, dep.provenance, web_old)
        expected = {**bases, **d.OVERVIEW_BASES}
        self.assertEqual({a[1] for a in calls if a[0] == 'pull'}, set(expected.values()))
        builds = [a for a in calls if a[0] == 'build']
        self.assertEqual(len(builds), 2)
        for role, image in (('api', API_NEW), ('web', WEB_NEW)):
            recipe = (dep.folder / (role + '.Dockerfile')).read_text()
            self.assertNotIn('FROM node:20-alpine', recipe)
            self.assertNotIn('FROM mcr.microsoft.com/dotnet/aspnet:10.0', recipe)
            self.assertEqual(dep.images[role], image)
            args = next(a for a in builds if str(dep.folder / (role + '.iid')) in a)
            self.assertIn(d.MEDIA_COMPOSITE_LABEL + '=' + dep.overview_digest, args)
            self.assertIn('org.opencontainers.image.revision=' + REV, args)
        web = (dep.folder / 'web.Dockerfile').read_text()
        self.assertIn('RUN npm run build\nRUN chmod -R a+rX /app/dist', web)
        self.assertIn('COPY --chmod=0644 src/BigBrain.Web/nginx.conf /etc/nginx/conf.d/default.conf', web)
        receipt = json.loads((dep.folder / 'build.json').read_text())
        self.assertEqual(receipt['bases'], expected)
        self.assertEqual(receipt['images'], {'api': API_NEW, 'web': WEB_NEW})
        self.assertEqual(receipt['runtime']['image'], API_NEW)
        source = dep.folder / 'source'
        for path, spec in d.DAILY_EVIDENCE_BLOBS.items():
            self.assertEqual(d.blob_id((source / path).read_bytes()), spec['runtimeAfterBlob'] if path == 'src/BigBrain.Api/Finance/FinanceOverview.cs' else spec['afterBlob'])
        for path in (*d.SUMMER_GOVINFO_BLOBS, d.AUTHORITY_RECOVERY_PATH,
                     'src/BigBrain.Api/Finance/FinanceResearchDatasets.cs'):
            self.assertEqual((source / path).read_bytes(), git('show', d.DAILY_EVIDENCE_BASE + ':' + path))


class PairedLineageTests(unittest.TestCase):
    def setUp(self):
        self.fx = latency.ProvenanceTests(); self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.prior = d.latency_provenance(self.fx.originals)
        # The already tested historical receipt chain is the boundary of this hop.
        self.old = copy.deepcopy(self.fx.originals)
        old_api = self.old['api']
        old_api['Config']['Labels']['org.opencontainers.image.revision'] = d.DAILY_EVIDENCE_BASE
        self.fx.images[old_api['Image']]['Config']['Labels'] = copy.deepcopy(old_api['Config']['Labels'])
        self.folder = self.fx.state / ('run-' + 'f' * 32); self.folder.mkdir(mode=0o700)
        self.write = self.fx.write
        self.candidate = Candidate()
        self.command_patch = patch.object(d, 'command', side_effect=self.candidate)
        self.command_patch.start(); self.addCleanup(self.command_patch.stop)
        self.plan = d.latency_source_contract(REV)
        self.write(self.folder / 'provenance.json', self.prior)
        manifest = {**self.plan, 'acceptedMain': REV, 'priorComposition': self.prior['priorComposition'],
                    'priorBuildReceiptSha256': self.prior['buildReceiptSha256'],
                    'priorOperationalReceiptSha256': self.prior['overviewReceiptSha256']}
        self.write(self.folder / 'latency-composition.json', manifest)
        self.digest = 'sha256:' + d.backup.digest(self.folder / 'latency-composition.json')
        self.write(self.folder / 'runtime-baseline.json', d.runtime_baseline(self.old, {}))
        self.originals = copy.deepcopy(self.old)
        for role, image in (('api', API_NEW), ('web', WEB_NEW)):
            current = self.originals[role]
            current['Image'] = image; current['Id'] = 'paired-' + role
            current['State']['StartedAt'] = 'paired-start'
            current['Config']['Labels'].update({'org.opencontainers.image.revision': REV,
                 d.MEDIA_COMPOSITE_LABEL: self.digest,
                 'com.docker.compose.project.config_files': str(self.folder / 'release.json')})
            previous_info = self.fx.images[self.old[role]['Image']]
            self.fx.images[image] = copy.deepcopy(previous_info)
            self.fx.images[image]['Config']['Labels'] = copy.deepcopy(current['Config']['Labels'])
        for name in ('source.tar', 'api.Dockerfile'):
            path = self.folder / name; path.write_bytes((self.fx.folder / name).read_bytes()); path.chmod(0o600)
        build = json.loads((self.fx.folder / 'build.json').read_text())
        build.update(revision=REV, tree=git('rev-parse', d.PR129_BASE + '^{tree}').decode().strip(),
                     overviewSourceComposition=self.digest, images={r:c['Image'] for r,c in self.originals.items()},
                     bases={**self.prior['bases'], **d.OVERVIEW_BASES})
        build['runtime'].update(image=API_NEW, revision=REV)
        self.write(self.folder / 'build.json', build)
        self.write(self.folder / 'receipt.json', dict(revision=REV, images=build['images'],
                   previous={r:c['Image'] for r,c in self.old.items()}, eodhdEnabledOptIn=False))
        self.write(self.folder / 'journal.jsonl', dict(phase='PASS'))
        self.write(self.folder / 'release.json', {})
        self.original_dispatch = d.latency_prior_provenance
        def predecessor(originals, revision):
            self.assertEqual(revision, d.DAILY_EVIDENCE_BASE)
            self.assertEqual(originals['api']['Image'], self.old['api']['Image'])
            self.assertEqual(originals['api']['Config']['Labels']['org.opencontainers.image.revision'], d.DAILY_EVIDENCE_BASE)
            self.assertEqual(d.runtime_baseline(originals, {})['originals']['web'],
                             d.runtime_baseline(self.old, {})['originals']['web'])
            return self.prior
        self.parent_patch = patch.object(d, 'latency_prior_provenance', side_effect=predecessor)
        self.parent_patch.start(); self.addCleanup(self.parent_patch.stop)

    def verify(self):
        # Invoke the actual future-predecessor dispatcher, then actual paired-hop validation.
        return self.original_dispatch(self.originals, REV)

    def test_completed_pair_is_valid_future_api_only_predecessor(self):
        proof = self.verify()
        self.assertEqual(proof['priorRun'], self.folder.name)
        self.assertEqual(proof['priorComposition'], self.digest)
        self.assertEqual(proof['operationalPriorRun'], self.prior['operationalPriorRun'])
        self.assertEqual(proof['buildReceiptSha256'], d.backup.digest(self.folder / 'build.json'))

    def test_current_web_runtime_source_or_identity_drift_is_rejected(self):
        original = copy.deepcopy(self.fx.images[WEB_NEW])
        for field, value in (('Env', ['DRIFT=true']), ('User', 'root')):
            self.fx.images[WEB_NEW]['Config'][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(d.Blocked, 'DailyEvidenceWebRuntimeChanged'):
                self.verify()
            self.fx.images[WEB_NEW] = copy.deepcopy(original)
        self.originals['web']['HostConfig']['Binds'] = ['unreviewed-volume:/data']
        with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceWebBaselineChanged'):
            self.verify()
        self.originals['web']['HostConfig']['Binds'] = []
        labels = self.originals['web']['Config']['Labels']
        source = labels['com.docker.compose.project.config_files']
        labels['com.docker.compose.project.config_files'] = str(self.fx.folder / 'release.json')
        with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceWebRuntimeChanged'):
            self.verify()
        labels['com.docker.compose.project.config_files'] = source
        labels['org.opencontainers.image.revision'] = '0' * 40
        with self.assertRaisesRegex(d.Blocked, 'LatencyRuntimeChanged'):
            self.verify()

    def test_old_web_baseline_or_retained_build_tampering_is_rejected(self):
        path = self.folder / 'runtime-baseline.json'; baseline = json.loads(path.read_text())
        changed = copy.deepcopy(baseline); changed['originals']['web']['image'] = NEW
        self.write(path, changed)
        with self.assertRaisesRegex(d.Blocked, 'DailyEvidenceWebBaselineChanged'):
            self.verify()
        self.write(path, baseline)
        build_path = self.folder / 'build.json'; build = json.loads(build_path.read_text())
        changed = copy.deepcopy(build); changed['bases']['node:20-alpine'] = 'node@sha256:' + '0' * 64
        self.write(build_path, changed)
        with self.assertRaisesRegex(d.Blocked, 'LatencyBuildChanged'):
            self.verify()


class PairedRollbackTests(unittest.TestCase):
    def setUp(self):
        self.fx = standard.StandardTests(); self.fx.setUp(); self.addCleanup(self.fx.tearDown)
        self.dep = self.fx.dep
        self.dep.finance_operational_release = self.dep.finance_latency_release = self.dep.paired_finance_release = True
        self.dep.release_roles = d.ROLES
        self.dep.pending_runs = lambda: d.no_pending_run(self.fx.state)
        self.dep.overview_digest = 'sha256:' + 'd' * 64
        def compose(path, *args, **kwargs):
            try:
                return self.fx.compose(path, *args, **kwargs)
            finally:
                if args and args[0] == 'up':
                    current = self.fx.runtime[args[-1]]
                    labels = current['Config']['Labels']
                    if current['Image'] == NEW:
                        labels[d.MEDIA_COMPOSITE_LABEL] = self.dep.overview_digest
                    else:
                        labels.pop(d.MEDIA_COMPOSITE_LABEL, None)
        self.dep.compose.side_effect = compose

    def ups(self):
        return [args[-1] for kind, args in self.fx.calls if kind == 'compose' and args[0] == 'up']

    def test_failed_web_rolls_back_both_images_and_preserves_post_backup_write(self):
        self.fx.fail = ('crash', 'web')
        self.dep.wait_healthy.side_effect = lambda role, image: d.Deployment.wait_healthy(self.dep, role, image)
        with self.assertRaisesRegex(d.Blocked, 'ReplacementExited'):
            self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], 'ROLLED_BACK')
        self.assertEqual(self.ups(), ['api', 'web', 'api', 'web'])
        self.assertTrue(all(c['Image'] == OLD for c in self.fx.runtime.values()))
        self.assertEqual(self.fx.databases[0].execute('SELECT value FROM household').fetchone()[0], 'after-backup')
        self.assertFalse(any(args[0] == 'restore' for kind, args in self.fx.calls))

    def test_uncertain_web_start_blocks_automatic_retry_or_restore(self):
        self.fx.fail = ('timeout', 'web')
        with self.assertRaisesRegex(d.Uncertain, 'CommandInterrupted'):
            self.dep.execute()
        self.assertEqual(self.fx.phases()[-1], 'MANUAL_REVIEW_REQUIRED')
        self.assertEqual(self.ups(), ['api', 'web'])
        calls = copy.deepcopy(self.fx.calls)
        with self.assertRaisesRegex(d.Blocked, 'PreviousRunNeedsReview'):
            self.dep.execute()
        self.assertEqual(self.fx.calls, calls)
        self.assertEqual(self.fx.databases[0].execute('SELECT value FROM household').fetchone()[0], 'before')


if __name__ == '__main__':
    unittest.main()
