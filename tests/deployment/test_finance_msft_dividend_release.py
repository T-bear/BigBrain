"""Exact bounded cash-dividend and source-use hold overlay over PR150."""
import unittest
from unittest.mock import patch
from test_finance_wiki_release import d, local_git

CANDIDATE = 'e7f4b68eed0f9474393c6aa761b2365c862c253f'


class MsftDividendSourcePlanTests(unittest.TestCase):
    def test_pinned_overlay_preserves_prior_source_and_settings(self):
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.latency_source_contract(CANDIDATE)
            prior = d.latency_source_contract(d.MSFT_DIVIDEND_BASE)
            before = list(d.latency_release_changes(d.MSFT_DIVIDEND_BASE, prior))
            after = list(d.latency_release_changes(CANDIDATE, plan))
        self.assertEqual(after[:-len(d.MSFT_DIVIDEND_BLOBS)], before)
        self.assertEqual({path for path, _, _ in after[-len(d.MSFT_DIVIDEND_BLOBS):]}, set(d.MSFT_DIVIDEND_BLOBS))
        self.assertEqual(plan['priorSourcePlan'], prior)
        self.assertEqual(plan['roles'], ['api'])
        self.assertEqual(plan['runtimeSettings'], {})
        with self.assertRaisesRegex(d.Blocked, 'MsftDividendSettingsChanged'):
            d.require_preserved_eodhd_setting(plan, True)

    def test_extra_input_rejected(self):
        def changed(args, **kwargs):
            result = local_git(args, **kwargs)
            if args[:2] == ['git', 'diff'] and args[3:5] == [d.MSFT_DIVIDEND_BASE, CANDIDATE]:
                return result + b'src/BigBrain.Web/package.json\n'
            return result
        with patch.object(d, 'command', side_effect=changed):
            with self.assertRaisesRegex(d.Blocked, 'MsftDividendSourceChanged'):
                d.latency_source_contract(CANDIDATE)
