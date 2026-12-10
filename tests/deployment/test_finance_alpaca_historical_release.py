"""Pinned maintenance-only Alpaca research intake over the deployed WIKI API."""
import unittest
from unittest.mock import patch
from test_finance_wiki_release import d, local_git

CANDIDATE = '3894d88b32bda3f13b6bf704c85def383979499d'


class SourcePlanTests(unittest.TestCase):
    def test_exact_api_delta_and_unchanged_runtime_settings(self):
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.latency_source_contract(CANDIDATE)
            original = d.latency_source_contract(d.ALPACA_HISTORICAL_BASE)
            before = list(d.latency_release_changes(d.ALPACA_HISTORICAL_BASE, original))
            after = list(d.latency_release_changes(CANDIDATE, plan))
        self.assertEqual(after[:-6], before)
        self.assertEqual({path for path, _, _ in after[-6:]}, set(d.ALPACA_HISTORICAL_BLOBS))
        self.assertEqual(plan['roles'], ['api'])
        self.assertEqual(plan['runtimeSettings'], {})
        with self.assertRaisesRegex(d.Blocked, 'AlpacaHistoricalSettingsChanged'):
            d.require_preserved_eodhd_setting(plan, True)

    def test_extra_inputs_and_candidate_drift_rejected(self):
        def changed(args, **kwargs):
            result = local_git(args, **kwargs)
            if args[:2] == ['git', 'diff'] and args[3:5] == [d.ALPACA_HISTORICAL_BASE, CANDIDATE]:
                return result + b'src/BigBrain.Web/package.json\n'
            return result
        with patch.object(d, 'command', side_effect=changed):
            with self.assertRaisesRegex(d.Blocked, 'AlpacaHistoricalSourceChanged'):
                d.latency_source_contract(CANDIDATE)
