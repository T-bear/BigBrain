"""Verify the bounded WIKI scheduler source and activation on the PR146 API."""
import unittest
from unittest.mock import patch

from test_finance_wiki_release import d, local_git

CANDIDATE = 'fe790a1d7b463fb18d563cf9ad2124df76e98936'


class SourcePlanTests(unittest.TestCase):
    def test_exact_application_source_extends_pr146_composition(self):
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.latency_source_contract(CANDIDATE)
            prior = d.latency_source_contract(d.WIKI_SCHEDULER_BASE)
            before = list(d.latency_release_changes(d.WIKI_SCHEDULER_BASE, prior))
            after = list(d.latency_release_changes(CANDIDATE, plan))
        self.assertEqual(after[:-4], before)
        self.assertEqual({name for name, _, _ in after[-4:]}, set(d.WIKI_SCHEDULER_BLOBS))
        self.assertEqual(plan['roles'], ['api'])
        self.assertEqual(plan['runtimeSettings'], d.WIKI_SCHEDULER_SETTINGS)
        with self.assertRaisesRegex(d.Blocked, 'WikiSchedulerSettingsChanged'):
            d.require_preserved_eodhd_setting(plan, True)

    def test_opt_in_preserves_existing_environment_and_rejects_drift(self):
        prior = {'Finance__ResearchScheduler__Enabled': 'true', 'Finance__Eodhd__Enabled': 'true'}
        self.assertEqual(d.wiki_scheduler_environment(prior), {**prior, **d.WIKI_SCHEDULER_SETTINGS})
        changed = {**prior, 'finance__researchscheduler__wikihistorical__enabled': 'false'}
        with self.assertRaisesRegex(d.Blocked, 'WikiSchedulerSettingsChanged'):
            d.wiki_scheduler_environment(changed)

    def test_extra_build_input_is_rejected(self):
        def changed(args, **kwargs):
            result = local_git(args, **kwargs)
            if args[:2] == ['git', 'diff'] and args[3:5] == [d.WIKI_SCHEDULER_BASE, CANDIDATE]:
                return result + b'src/BigBrain.Web/package.json\n'
            return result
        with patch.object(d, 'command', side_effect=changed):
            with self.assertRaisesRegex(d.Blocked, 'WikiSchedulerSourceChanged'):
                d.latency_source_contract(CANDIDATE)
