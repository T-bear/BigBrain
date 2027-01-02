"""Git-only pilot preparation and synthetic PR146 receipt proof; no host access."""
import copy
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from test_finance_wiki_release import d, local_git
import test_finance_wiki_release as wiki

CANDIDATE = '669696cbc756071f285a9664c3c8411c650e2033'
CURRENT_CANDIDATE = '06f83f1017d5a5edc321b7229411e2fc17db9b46'


class SourceTests(unittest.TestCase):
    def test_exact_rollback_and_candidate_archives_for_reader_drill(self):
        def archive(revision, *paths):
            with tarfile.open(fileobj=io.BytesIO(local_git(['git', 'archive', revision, *paths]))) as bundle:
                return {entry.name: bundle.extractfile(entry).read()
                        for entry in bundle if entry.isfile()}

        def apply(source, changes):
            for path, before, after in changes:
                self.assertEqual(source.get(path), before, path)
                source[path] = after

        with patch.object(d, 'command', side_effect=local_git), \
             patch.object(d, 'docker', side_effect=AssertionError('No Docker')), \
             patch.object(d, 'private_release_file', side_effect=AssertionError('No receipts')):
            # Reconstruct the common STANDARD archive, including its composed hunks.
            common = archive(d.PR129_BASE)
            self.assertEqual(d.blob_id(common[d.PR129_PATH]), d.PR129_BEFORE)
            common[d.PR129_PATH] = d.git_file(d.PR129_SOURCE, d.PR129_PATH)
            common.update(archive(d.OVERVIEW_WEB_BASE, 'src/BigBrain.Web/'))
            apply(common, d.overview_changes())
            apply(common, d.operational_changes())
            for candidate, predecessor in ((CANDIDATE, d.CORPORATE_ACTION_BASE),
                                           (CURRENT_CANDIDATE, d.CORPORATE_ACTION_CURRENT_BASE)):
                with self.subTest(candidate=candidate):
                    plan = d.corporate_action_source_plan(candidate)
                    self.assertEqual(plan['priorRevision'], predecessor)
                    prior = list(d.latency_release_changes(predecessor, plan['priorSourcePlan']))
                    changes = list(d.latency_release_changes(candidate, plan))
                    self.assertEqual(changes[:-len(plan['changes'])], prior)
                    rollback, migrated = common.copy(), common.copy()
                    apply(rollback, prior)
                    apply(migrated, changes)
                    self.assertEqual({p for p in rollback.keys() | migrated.keys()
                                      if rollback.get(p) != migrated.get(p)}, set(d.CORPORATE_ACTION_BLOBS))
                    for path, spec in plan['changes'].items():
                        before = rollback.get(path)
                        self.assertEqual(d.blob_id(before) if before is not None else None, spec['beforeBlob'])
                        self.assertEqual(d.blob_id(migrated[path]), spec['afterBlob'])
                    if predecessor == d.CORPORATE_ACTION_CURRENT_BASE:
                        for path in (*d.AAPL_SPLIT_BLOBS, *d.WIKI_GOOG_SUCCESSOR_BLOBS):
                            self.assertEqual(migrated[path], rollback[path])
                        self.assertIn(b'finance.research.httpExecutionDisabled', migrated[d.ETF_REGIME_PATH])

    def test_actual_b792_predecessor_preserves_authority_and_google_hold(self):
        candidate = local_git(['git', 'rev-parse', 'HEAD']).decode().strip()
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.corporate_action_source_plan(candidate)
            self.assertEqual(plan['priorRevision'], d.CORPORATE_ACTION_AUTHORITY_BASE)
            self.assertEqual(plan['priorSourcePlan'], d.authority_recovery_source_plan(d.CORPORATE_ACTION_AUTHORITY_BASE))
            changes = list(d.latency_release_changes(candidate, plan))
            prior = list(d.latency_release_changes(d.CORPORATE_ACTION_AUTHORITY_BASE, plan['priorSourcePlan']))
            self.assertEqual(changes[:-4], prior)
            self.assertEqual({p for p, _, _ in changes[-4:]}, set(d.CORPORATE_ACTION_BLOBS))
            final = {p: new for p, _, new in changes}
            self.assertEqual(final[d.AUTHORITY_RECOVERY_PATH], d.git_file(d.CORPORATE_ACTION_AUTHORITY_BASE, d.AUTHORITY_RECOVERY_PATH))
            for path in d.REGIME_SOURCE_HOLD_BLOBS:
                self.assertEqual(final[path], d.git_file(d.CORPORATE_ACTION_AUTHORITY_BASE, path))
            self.assertFalse(plan['executeSupported'])
            with self.assertRaises(d.Blocked):
                d.latency_source_contract(candidate)

    def test_source_composition_rejects_modified_plan_or_mismatched_revision(self):
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.corporate_action_source_plan(CURRENT_CANDIDATE)
            for key, value in (('priorRevision', d.CORPORATE_ACTION_BASE),
                               ('priorSourcePlan', {}), ('changes', {}),
                               ('executeSupported', True), ('runtimeSettings', {'unexpected': 'true'})):
                with self.subTest(key=key), self.assertRaisesRegex(d.Blocked, 'CorporateActionPlanChanged'):
                    list(d.latency_release_changes(CURRENT_CANDIDATE, {**plan, key: value}))
            with self.assertRaisesRegex(d.Blocked, 'CorporateActionPlanChanged'):
                list(d.latency_release_changes(CANDIDATE, plan))

    def test_current_december_main_composition(self):
        candidate = '3f0794a7126470248cc666f7998826ac3b7b20f0'
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.corporate_action_source_plan(candidate)
            self.assertEqual(plan['priorRevision'], d.CORPORATE_ACTION_DECEMBER_BASE)
            self.assertEqual(plan['priorSourcePlan'], d.latency_source_contract(d.CORPORATE_ACTION_DECEMBER_BASE))
            self.assertEqual(plan['changes'], d.CORPORATE_ACTION_BLOBS)
        self.assertFalse(plan['executeSupported'])
        self.assertEqual(plan['financeSnapshotRestoreProof'], 'NOT_CHECKED')

    def test_current_main_preserves_wiki_successor_and_aapl_before_schema_change(self):
        candidate = '689a37d9205c101d2496cb6b3f71c3c87156cee1'
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.corporate_action_source_plan(candidate)
            self.assertEqual(plan['priorRevision'], d.CORPORATE_ACTION_CURRENT_BASE)
            self.assertEqual(plan['priorSourcePlan']['mode'], 'finance-aapl-split-api')
            self.assertEqual(plan['priorSourcePlan']['priorSourcePlan']['mode'], 'finance-wiki-goog-successor-api')
            self.assertEqual(plan['schemaTransition'], {'before': 99, 'after': 100})
            self.assertFalse(plan['executeSupported'])

    def test_routes_current_december_receipt_through_shared_provenance(self):
        originals = {}
        with patch.object(d, 'lineage_provenance', return_value={'verified': True}) as verify:
            self.assertEqual(d.latency_prior_provenance(originals, d.CORPORATE_ACTION_DECEMBER_BASE),
                             {'verified': True})
            verify.assert_called_once_with(originals, d.CORPORATE_ACTION_DECEMBER_BASE)

    def test_current_equity_main_composition(self):
        candidate = "8443da4ce166feb74303079201d8c8dbe82a9003"
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.corporate_action_source_plan(candidate)
            self.assertEqual(plan['priorRevision'], d.CORPORATE_ACTION_EQUITY_BASE)
            self.assertEqual(plan['priorSourcePlan'], d.latency_source_contract(d.CORPORATE_ACTION_EQUITY_BASE))
            self.assertEqual(plan['changes'], d.CORPORATE_ACTION_BLOBS)
        self.assertFalse(plan['executeSupported'])

    def test_current_alpaca_main_composition(self):
        candidate = '76fd7b115c0d780207fd9a18a39f6ac727c433e8'
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.corporate_action_source_plan(candidate)
            self.assertEqual(plan['priorRevision'], d.CORPORATE_ACTION_ALPACA_BASE)
            self.assertEqual(plan['priorSourcePlan'], d.latency_source_contract(d.CORPORATE_ACTION_ALPACA_BASE))
            self.assertEqual(plan['changes'], d.CORPORATE_ACTION_BLOBS)
        self.assertFalse(plan['executeSupported'])

    def test_exact_candidate_and_prior_composition(self):
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.corporate_action_source_plan(CANDIDATE)
            self.assertEqual(plan['priorSourcePlan'], d.latency_source_contract(d.CORPORATE_ACTION_BASE))
            for path, spec in plan['changes'].items():
                self.assertEqual(d.blob_id(d.git_file(CANDIDATE, path)), spec['afterBlob'])
                if spec['beforeBlob']:
                    self.assertEqual(d.blob_id(d.git_file(d.CORPORATE_ACTION_BASE, path)), spec['beforeBlob'])
        self.assertEqual(len(plan['changes']), 4)
        self.assertFalse(plan['executeSupported'])
        self.assertEqual(plan['schemaTransition'], {'before': 99, 'after': 100})
        self.assertEqual(plan['runtimeProof'], 'NOT_CHECKED')
        self.assertEqual(plan['financeSnapshotRestoreProof'], 'NOT_CHECKED')
        self.assertEqual(plan['runtimeSettings'], {})

    def test_cli_has_only_local_git_reads(self):
        with patch('sys.argv', ['deploy-standard.py', '--revision', CANDIDATE,
                               '--finance-corporate-actions-plan', '--source-plan']), \
             patch.object(d, 'command', side_effect=local_git), \
             patch.object(d, 'Deployment', side_effect=AssertionError('No deployment')), \
             patch.object(d, 'docker', side_effect=AssertionError('No Docker')), \
             patch.object(d, 'private_release_file', side_effect=AssertionError('No receipts')), \
             patch('sys.stdout', new_callable=io.StringIO) as out:
            d.main()
        self.assertEqual(json.loads(out.getvalue())['revision'], CANDIDATE)

    def test_execution_and_all_other_modes_rejected_before_io(self):
        conflicts = [[], ['--execute'], ['--source-plan', '--execute']]
        conflicts += [['--source-plan', flag] for flag in (
            '--enable-eodhd', '--enable-deterministic-scheduler', '--media-release', '--media-followup',
            '--finance-ingress-release', '--finance-pr129-release', '--finance-overview-release',
            '--finance-operational-release', '--finance-latency-release', '--accept-historical-gap')]
        conflicts += [['--source-plan', flag, 'unused'] for flag in
                      ('--compose', '--reconciliation', '--reconcile-run')]
        for extra in conflicts:
            with self.subTest(extra=extra), \
                 patch('sys.argv', ['deploy-standard.py', '--revision', CANDIDATE,
                                    '--finance-corporate-actions-plan', *extra]), \
                 patch.object(d, 'command', side_effect=AssertionError('No IO')), \
                 patch.object(d, 'Deployment', side_effect=AssertionError('No deployment')), \
                 self.assertRaisesRegex(d.Blocked, 'CorporateActionGitOnly'):
                d.main()

    def test_extra_build_inputs_and_changed_pinned_blobs_rejected(self):
        for extra in ('src/BigBrain.Api/Program.cs', 'src/BigBrain.Web/package.json',
                      'Directory.Build.props', 'compose.yaml', 'infrastructure/extra', 'compose.test.yaml'):
            def changed(args, **kw):
                result = local_git(args, **kw)
                if args[:2] == ['git', 'diff'] and CANDIDATE in args:
                    result += ('\n' + extra).encode()
                return result
            with self.subTest(extra=extra), patch.object(d, 'command', side_effect=changed), \
                 self.assertRaisesRegex(d.Blocked, 'CorporateActionSourceChanged'):
                d.corporate_action_source_plan(CANDIDATE)
        for path in d.CORPORATE_ACTION_BLOBS:
            def changed(args, **kw):
                if args == ['git', 'ls-tree', CANDIDATE, '--', path]:
                    return b'100755 blob unreviewed\t' + path.encode()
                return local_git(args, **kw)
            with self.subTest(path=path), patch.object(d, 'command', side_effect=changed), \
                 self.assertRaisesRegex(d.Blocked, 'CorporateActionBlobChanged'):
                d.corporate_action_source_plan(CANDIDATE)

    def test_wrong_baseline_and_revision_rejected(self):
        for revision in ('HEAD', 'f'*40, d.SCHEMA_COMPAT_BASE, d.CORPORATE_ACTION_BASE):
            with self.subTest(revision=revision), patch.object(d, 'command', side_effect=local_git), \
                 self.assertRaises(d.Blocked):
                d.corporate_action_source_plan(revision)
        blobs = copy.deepcopy(d.CORPORATE_ACTION_BLOBS)
        path = 'src/BigBrain.Api/Finance/EodhdFinanceMarketData.cs'
        blobs[path]['beforeBlob'] = 'f'*40
        with patch.object(d, 'command', side_effect=local_git), patch.object(d, 'CORPORATE_ACTION_BLOBS', blobs), \
             self.assertRaisesRegex(d.Blocked, 'CorporateActionBaselineChanged'):
            d.corporate_action_source_plan(CANDIDATE)

    def test_existing_latency_mode_does_not_admit_pilot(self):
        for candidate, error in ((CANDIDATE, 'SchemaCompatibilitySourceChanged'),
                                 (CURRENT_CANDIDATE, 'AaplSplitSourceChanged')):
            with self.subTest(candidate=candidate), patch.object(d, 'command', side_effect=local_git), \
                 self.assertRaisesRegex(d.Blocked, error):
                d.latency_source_contract(candidate)

    def test_prior_source_modes_match_pr146(self):
        prior = {'__name__': 'pr146_standard', '__file__': str(d.ROOT / 'scripts/deploy-standard.py')}
        exec(compile(local_git(['git', 'show', d.CORPORATE_ACTION_BASE + ':scripts/deploy-standard.py']),
                     prior['__file__'], 'exec'), prior)
        prior['command'] = local_git
        with patch.object(d, 'command', side_effect=local_git):
            for revision in (d.LINEAGE_BASE, d.WIKI_BASE, d.SCHEMA_COMPAT_BASE, d.CORPORATE_ACTION_BASE):
                with self.subTest(revision=revision):
                    self.assertEqual(d.latency_source_contract(revision), prior['latency_source_contract'](revision))


class CompatibilityReceiptTests(unittest.TestCase):
    def setUp(self):
        self.chain = wiki.ProvenanceTests(); self.chain.setUp()
        self.addCleanup(self.chain.doCleanups)
        self.chain.add_hop(d.SCHEMA_COMPAT_BASE, '3', False)
        self.chain.add_hop(d.CORPORATE_ACTION_BASE, '4', False)
        self.f = self.chain.fixture

    def test_exact_completed_pr146_chain_proves_both_images_and_bases(self):
        proof = d.latency_prior_provenance(self.f.originals, d.CORPORATE_ACTION_BASE)
        self.assertEqual(proof['priorRun'], self.f.folder.name)
        self.assertEqual(proof['buildReceiptSha256'], d.backup.digest(self.f.folder / 'build.json'))
        self.assertEqual(proof['priorComposition'], self.f.originals['api']['Config']['Labels'][d.MEDIA_COMPOSITE_LABEL])

    def test_missing_tampered_and_incomplete_compatibility_receipts_block(self):
        for name in ('build.json', 'receipt.json', 'provenance.json', 'latency-composition.json',
                     'source.tar', 'api.Dockerfile', 'journal.jsonl', 'runtime-baseline.json'):
            path = self.f.folder / name; original = path.read_bytes()
            for missing in (False, True):
                with self.subTest(name=name, missing=missing):
                    if missing:
                        path.unlink()
                    else:
                        path.write_text('{}')
                    with self.assertRaises((d.Blocked, KeyError, OSError)):
                        d.latency_prior_provenance(self.f.originals, d.CORPORATE_ACTION_BASE)
                    path.write_bytes(original); path.chmod(0o600)

    def test_runtime_or_settings_drift_cannot_be_label_only_proof(self):
        for role in d.ROLES:
            changed = copy.deepcopy(self.f.originals)
            changed[role]['Image'] = 'sha256:' + 'f'*64
            with self.subTest(role=role), self.assertRaises((d.Blocked, KeyError)):
                d.latency_prior_provenance(changed, d.CORPORATE_ACTION_BASE)
        path = self.f.folder / 'receipt.json'
        receipt = json.loads(path.read_text()); receipt['eodhdEnabledOptIn'] = True
        self.f.write(path, receipt)
        with self.assertRaisesRegex(d.Blocked, 'LatencyBuildChanged'):
            d.latency_prior_provenance(self.f.originals, d.CORPORATE_ACTION_BASE)


class QualifiedRecoveryPlanTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.write('stage.db', 'isolated test bytes')
        self.digest = hashlib.sha256((self.root / 'stage.db').read_bytes()).hexdigest()
        self.write('schema99.sha256', self.digest + '\n')
        counts = {'backtest_runs': 2, 'macro_observations': 3}
        original = {'database': 'stage.db', 'counts': counts}
        for filename in ('schema99-evidence.json', 'schema99-copy-evidence.json', 'schema100-evidence.json'):
            self.write(filename, json.dumps(original))
        self.write('installed.json', json.dumps({'schema': 99, 'productionReconciled': False,
                                               'tableCounts': counts}))
        for filename in ('migrated-evidence.json', 'reopen-evidence.json'):
            self.write(filename, json.dumps({'CurrentVersion': 100}))
        self.plan = {'priorRevision': d.CORPORATE_ACTION_REGIME_HOLD_BASE,
                     'priorSourcePlan': {'mode': 'finance-regime-source-hold-api'},
                     'executeSupported': False}

    def write(self, name, value):
        path = self.root / name
        path.write_text(value)
        path.chmod(0o600)

    def test_exact_isolated_proof_never_authorizes_production(self):
        with patch.object(d, 'corporate_action_source_plan', return_value=copy.deepcopy(self.plan)), \
             patch.object(d, 'CORPORATE_ACTION_RECOVERY_SHA256', self.digest), \
             patch.object(d, 'Deployment', side_effect=AssertionError('No deployment')):
            bound = d.qualified_corporate_action_plan(CURRENT_CANDIDATE, self.root)
        self.assertEqual(bound['isolatedRecovery']['sha256'], self.digest)
        self.assertEqual(bound['isolatedRecovery']['schema'], 99)
        self.assertEqual(bound['productionPrerequisites']['finalReconciliation'], 'REQUIRED')
        self.assertEqual(bound['productionPrerequisites']['separateOwnerApproval'], 'REQUIRED')
        self.assertEqual(bound['rollback'], {'database': 'same-active-schema-100',
                                             'preserveSqliteRecoveryFiles': True})
        self.assertFalse(bound['executeSupported'])

    def test_current_predecessor_reuses_only_historical_restore_scope(self):
        self.plan['priorRevision'] = d.CORPORATE_ACTION_AUTHORITY_BASE
        self.plan['priorSourcePlan']['mode'] = 'finance-authority-recovery-api'
        with patch.object(d, 'corporate_action_source_plan', return_value=copy.deepcopy(self.plan)), \
             patch.object(d, 'CORPORATE_ACTION_RECOVERY_SHA256', self.digest):
            bound = d.qualified_corporate_action_plan(CURRENT_CANDIDATE, self.root)
        self.assertIn('historical-2026-12-26', bound['isolatedRecovery']['scope'])
        self.assertEqual(bound['productionPrerequisites']['sevenGovInfoNativeMetadataReconciliation'], 'REQUIRED')
        self.assertFalse(bound['executeSupported'])

    def test_altered_proof_or_live_sidecar_is_rejected(self):
        with patch.object(d, 'corporate_action_source_plan', return_value=copy.deepcopy(self.plan)), \
             patch.object(d, 'CORPORATE_ACTION_RECOVERY_SHA256', self.digest):
            self.write('stage.db-wal', 'not an isolated snapshot')
            with self.assertRaisesRegex(d.Blocked, 'CorporateActionRecoverySidecarPresent'):
                d.qualified_corporate_action_plan(CURRENT_CANDIDATE, self.root)
            (self.root / 'stage.db-wal').unlink()
            self.write('stage.db', 'changed test bytes')
            with self.assertRaisesRegex(d.Blocked, 'CorporateActionRecoveryDigestChanged'):
                d.qualified_corporate_action_plan(CURRENT_CANDIDATE, self.root)

    def test_execute_conflict_stops_before_reading_the_proof(self):
        argv = ['deploy-standard.py', '--revision', CURRENT_CANDIDATE,
                '--finance-corporate-actions-plan', '--source-plan',
                '--finance-qualified-recovery', str(self.root), '--execute']
        with patch('sys.argv', argv), \
             patch.object(d, 'qualified_corporate_action_plan', side_effect=AssertionError('No proof read')), \
             patch.object(d, 'Deployment', side_effect=AssertionError('No deployment')), \
             self.assertRaisesRegex(d.Blocked, 'CorporateActionGitOnly'):
            d.main()
