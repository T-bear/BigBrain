"""Pinned GBP/SEK release over the verified ETF runtime."""
import unittest
from unittest.mock import patch

from test_finance_wiki_release import d, local_git

CANDIDATE = 'efbf20081c7377d244f3512c9db2a3a497480dde'


class FinanceGbpFxReleaseTests(unittest.TestCase):
    def test_exact_overlay_preserves_prior_runtime_and_settings(self):
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.latency_source_contract(CANDIDATE)
            overlay = list(d.latency_release_changes(CANDIDATE, plan))
            prior = list(d.latency_release_changes(d.GBP_FX_BASE, plan['priorSourcePlan']))
        self.assertEqual(overlay[:-3], prior)
        self.assertEqual({path for path, _, _ in overlay[-3:]}, set(d.GBP_FX_BLOBS))
        self.assertEqual(plan['runtimeSettings'], {})
        composed = {}
        for path, before, after in overlay:
            if path in composed:
                self.assertEqual(composed[path], before, path)
            composed[path] = after
        self.assertIn(b'finance.research.httpExecutionDisabled', composed[d.ETF_REGIME_PATH])

    def test_rejects_unexpected_sources(self):
        def changed(args, **kwargs):
            result = local_git(args, **kwargs)
            if args[:5] == ['git', 'diff', '--name-only', d.GBP_FX_BASE, CANDIDATE]:
                return result + b'src/BigBrain.Web/package.json\n'
            return result
        with patch.object(d, 'command', side_effect=changed):
            with self.assertRaisesRegex(d.Blocked, 'GbpFxSourceChanged'):
                d.latency_source_contract(CANDIDATE)
