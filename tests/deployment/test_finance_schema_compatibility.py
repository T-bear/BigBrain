"""Pinned API source compatibility and release selection."""
import copy
import unittest
from unittest.mock import patch
from test_finance_wiki_release import d, local_git

CANDIDATE = 'a' * 40
# Keep historical candidate inputs fixed when negative tests replace the verifier pins.
CANDIDATE_BLOBS = d.SCHEMA_COMPAT_BLOBS


def candidate_git(args, **kwargs):
    if args[:2] == ['git', 'merge-base'] and args[-1] == CANDIDATE:
        return b''
    if args[:2] == ['git', 'diff'] and CANDIDATE in args:
        return ('\n'.join(d.SCHEMA_COMPAT_BLOBS) + '\n').encode()
    if args[:2] == ['git', 'show'] and args[2].startswith(CANDIDATE + ':'):
        path = args[2].split(':', 1)[1]
        return local_git(['git', 'show', CANDIDATE_BLOBS[path]['afterBlob']], **kwargs)
    return local_git(args, **kwargs)


class SourcePlanTests(unittest.TestCase):
    def test_exact_worktree_blobs_match_deployed_composition(self):
        with patch.object(d, 'command', side_effect=candidate_git):
            plan = d.schema_compatibility_source_plan(CANDIDATE)
        self.assertEqual(plan['priorRevision'], d.SCHEMA_COMPAT_BASE)
        self.assertEqual(plan['roles'], ['api'])
        self.assertEqual(plan['settings'], 'unchanged')
        self.assertEqual(len(plan['changes']), 7)

    def test_standard_runner_composes_exact_api_delta_and_preserves_settings(self):
        with patch.object(d, 'command', side_effect=candidate_git):
            plan = d.latency_source_contract(CANDIDATE)
            changes = list(d.latency_release_changes(CANDIDATE, plan))
            wiki = list(d.latency_changes(d.SCHEMA_COMPAT_BASE, True, True))
        self.assertEqual(changes[:-7], wiki)
        self.assertEqual({path for path, _, _ in changes[-7:]}, set(d.SCHEMA_COMPAT_BLOBS))
        for path, before, after in changes[-7:]:
            self.assertEqual(d.blob_id(before) if before is not None else None,
                             plan['changes'][path]['beforeBlob'])
            self.assertEqual(d.blob_id(after), plan['changes'][path]['afterBlob'])
        d.require_preserved_eodhd_setting(plan, False)
        with self.assertRaisesRegex(d.Blocked, 'SchemaCompatibilitySettingsChanged'):
            d.require_preserved_eodhd_setting(plan, True)

    def test_changed_candidate_or_baseline_blob_rejected(self):
        for field in ('beforeBlob', 'afterBlob'):
            blobs = copy.deepcopy(d.SCHEMA_COMPAT_BLOBS)
            blobs[next(iter(blobs))][field] = 'f' * 40
            with patch.object(d, 'command', side_effect=candidate_git), patch.object(d, 'SCHEMA_COMPAT_BLOBS', blobs):
                with self.assertRaises(d.Blocked):
                    d.schema_compatibility_source_plan(CANDIDATE)

    def test_unrelated_build_input_rejected(self):
        def changed(args, **kwargs):
            result = candidate_git(args, **kwargs)
            return result + b'src/BigBrain.Web/package.json\n' if args[:2] == ['git', 'diff'] else result
        with patch.object(d, 'command', side_effect=changed), self.assertRaises(d.Blocked):
            d.schema_compatibility_source_plan(CANDIDATE)
