"""Pinned ETF historical scheduler and macro-causality release."""
import unittest
from unittest.mock import patch
from test_finance_wiki_release import d, local_git

CANDIDATE = '646e361fda5152e5033c4531b9758bcbbeb92f0e'


class EtfSchedulerReleaseTests(unittest.TestCase):
    def test_exact_overlay(self):
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.latency_source_contract(CANDIDATE)
            prior = d.latency_source_contract(d.ETF_SCHEDULER_BASE)
            before = list(d.latency_release_changes(d.ETF_SCHEDULER_BASE, prior))
            after = list(d.latency_release_changes(CANDIDATE, plan))
        self.assertEqual(after[:-len(d.ETF_SCHEDULER_BLOBS)], before)
        self.assertEqual({path for path, _, _ in after[-len(d.ETF_SCHEDULER_BLOBS):]}, set(d.ETF_SCHEDULER_BLOBS))
        composed = {}
        for path, old, new in after:
            if path in composed:
                self.assertEqual(composed[path], old, path)
            composed[path] = new
        endpoint = composed[d.ETF_REGIME_PATH]
        self.assertIn(b'finance.research.httpExecutionDisabled', endpoint)
        self.assertIn(b'macro.Analyze(market, evidenceClass ??', endpoint)
        self.assertNotIn(b'memory.RunAutonomousResearch(', endpoint)
        self.assertEqual(plan['runtimeSettings'], d.ETF_SCHEDULER_SETTINGS)
        self.assertEqual(plan['roles'], ['api'])
        with self.assertRaisesRegex(d.Blocked, 'EtfSchedulerSettingsChanged'):
            d.require_preserved_eodhd_setting(plan, True)
    def test_environment_preservation_and_conflict(self):
        original = {'Finance__Eodhd__Enabled':'true', **d.WIKI_SCHEDULER_SETTINGS}
        updated = d.etf_scheduler_environment(original)
        self.assertEqual(updated, {**original, **d.ETF_SCHEDULER_SETTINGS})
        self.assertEqual(d.etf_scheduler_environment(updated), updated)
        with self.assertRaisesRegex(d.Blocked, 'EtfSchedulerSettingsChanged'):
            d.etf_scheduler_environment({'Finance__ResearchScheduler__EtfHistorical__Enabled':'false'})
    def test_extra_source_rejected(self):
        def changed(args, **kwargs):
            result = local_git(args, **kwargs)
            if args[:2] == ['git', 'diff'] and args[3:5] == [d.ETF_SCHEDULER_BASE, CANDIDATE]:
                return result + b'src/BigBrain.Web/package.json\n'
            return result
        with patch.object(d, 'command', side_effect=changed):
            with self.assertRaisesRegex(d.Blocked, 'EtfSchedulerSourceChanged'):
                d.latency_source_contract(CANDIDATE)
