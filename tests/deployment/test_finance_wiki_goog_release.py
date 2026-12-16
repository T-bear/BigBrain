"""Pinned GOOG research release over the verified FX runtime."""
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from test_finance_wiki_release import OLD, d, local_git

CANDIDATE = '900d5fdf51a21214229b97e7e82ba71e3c4b1d40'


class FinanceWikiGoogReleaseTests(unittest.TestCase):
    def test_exact_overlay_preserves_prior_runtime_and_settings(self):
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.latency_source_contract(CANDIDATE)
            overlay = list(d.latency_release_changes(CANDIDATE, plan))
            prior = list(d.latency_release_changes(d.WIKI_GOOG_BASE, plan['priorSourcePlan']))
        self.assertEqual(overlay[:-5], prior)
        self.assertEqual({path for path, _, _ in overlay[-5:]}, set(d.WIKI_GOOG_BLOBS))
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
            if args[:5] == ['git', 'diff', '--name-only', d.WIKI_GOOG_BASE, CANDIDATE]:
                return result + b'src/BigBrain.Web/package.json\n'
            return result
        with patch.object(d, 'command', side_effect=changed):
            with self.assertRaisesRegex(d.Blocked, 'WikiGoogSourceChanged'):
                d.latency_source_contract(CANDIDATE)


class FinanceDividendSettlementReleaseTests(unittest.TestCase):
    candidate = 'd9343d4b145d9c0cbfe414b344918c43647a42fe'

    def test_exact_overlay_retains_goog_and_finance_settings(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(d, 'command', side_effect=local_git):
            archives = []
            for revision in (d.DIVIDEND_SETTLEMENT_BASE, self.candidate):
                folder = Path(tmp) / revision
                source = folder / 'source'
                source.mkdir(parents=True)
                with tarfile.open(fileobj=io.BytesIO(local_git(['git', 'archive', d.PR129_BASE]))) as archive:
                    archive.extractall(source, filter='data')
                deployment = d.Deployment(revision, {}, None, Path(tmp), finance_latency_release=True)
                deployment.folder = folder
                deployment.provenance = dict(buildReceiptSha256='a'*64, overviewReceiptSha256='b'*64,
                                             priorComposition=OLD)
                deployment.overview_source_overlay(source)
                archives.append({str(path.relative_to(source)): path.read_bytes()
                                 for path in source.rglob('*') if path.is_file()})
            before, after = archives
            self.assertEqual({path for path in before.keys() | after.keys() if before.get(path) != after.get(path)},
                             set(d.DIVIDEND_SETTLEMENT_BLOBS))
            self.assertIn(b'finance.research.httpExecutionDisabled', after[d.ETF_REGIME_PATH])
            plan = d.latency_source_contract(self.candidate)
            self.assertEqual(plan['runtimeSettings'], {})
            with self.assertRaisesRegex(d.Blocked, 'DividendSettlementSettingsChanged'):
                d.require_preserved_eodhd_setting(plan, True)

    def test_rejects_unexpected_build_inputs(self):
        def changed(args, **kwargs):
            result = local_git(args, **kwargs)
            if args[:5] == ['git', 'diff', '--name-only', d.DIVIDEND_SETTLEMENT_BASE, self.candidate] and len(args) > 7:
                return result + b'src/BigBrain.Web/package.json\n'
            return result
        with patch.object(d, 'command', side_effect=changed):
            with self.assertRaisesRegex(d.Blocked, 'DividendSettlementSourceChanged'):
                d.latency_source_contract(self.candidate)


class FinanceWikiGoogSuccessorReleaseTests(unittest.TestCase):
    candidate = 'e59c4eafbeff5524971dbafa0369631f048e8714'

    def test_exact_overlay_retains_prior_sources_and_settings(self):
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.latency_source_contract(self.candidate)
            overlay = list(d.latency_release_changes(self.candidate, plan))
            prior = list(d.latency_release_changes(d.WIKI_GOOG_SUCCESSOR_BASE, plan['priorSourcePlan']))
            self.assertEqual(overlay[:-4], prior)
            self.assertEqual({path for path, _, _ in overlay[-4:]}, set(d.WIKI_GOOG_SUCCESSOR_BLOBS))
            self.assertEqual(plan['runtimeSettings'], {})
            composed = {}
            for path, before, after in overlay:
                if path in composed:
                    self.assertEqual(composed[path], before, path)
                composed[path] = after
            self.assertIn(b'finance.research.httpExecutionDisabled', composed[d.ETF_REGIME_PATH])
            with self.assertRaisesRegex(d.Blocked, 'WikiGoogSuccessorSettingsChanged'):
                d.require_preserved_eodhd_setting(plan, True)

    def test_rejects_unexpected_build_inputs(self):
        def changed(args, **kwargs):
            result = local_git(args, **kwargs)
            if args[:5] == ['git', 'diff', '--name-only', d.WIKI_GOOG_SUCCESSOR_BASE, self.candidate] and len(args) > 7:
                return result + b'src/BigBrain.Web/package.json\n'
            return result
        with patch.object(d, 'command', side_effect=changed):
            with self.assertRaisesRegex(d.Blocked, 'WikiGoogSuccessorSourceChanged'):
                d.latency_source_contract(self.candidate)


class FinanceAaplSplitReleaseTests(unittest.TestCase):
    candidate = '7e0ef3ecaad879c0faf149e6ad8493d594f187d3'

    def test_exact_overlay_preserves_successor_and_settings(self):
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.latency_source_contract(self.candidate)
            overlay = list(d.latency_release_changes(self.candidate, plan))
            prior = list(d.latency_release_changes(d.AAPL_SPLIT_BASE, plan['priorSourcePlan']))
            self.assertEqual(overlay[:-6], prior)
            self.assertEqual({path for path, _, _ in overlay[-6:]}, set(d.AAPL_SPLIT_BLOBS))
            self.assertEqual(plan['runtimeSettings'], {})
            composed = {}
            for path, before, after in overlay:
                if path in composed:
                    self.assertEqual(composed[path], before, path)
                composed[path] = after
            self.assertIn(b'finance.research.httpExecutionDisabled', composed[d.ETF_REGIME_PATH])
            with self.assertRaisesRegex(d.Blocked, 'AaplSplitSettingsChanged'):
                d.require_preserved_eodhd_setting(plan, True)

    def test_rejects_unexpected_build_inputs(self):
        def changed(args, **kwargs):
            result = local_git(args, **kwargs)
            if args[:5] == ['git', 'diff', '--name-only', d.AAPL_SPLIT_BASE, self.candidate]:
                return result + b'src/BigBrain.Web/package.json\n'
            return result
        with patch.object(d, 'command', side_effect=changed):
            with self.assertRaisesRegex(d.Blocked, 'AaplSplitSourceChanged'):
                d.latency_source_contract(self.candidate)


class FinanceJnjDividendReleaseTests(unittest.TestCase):
    candidate = '48cc90add6ecaf752bae0e0a735890cdd2f6d496'

    def test_exact_overlay_preserves_aapl_and_settings(self):
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.latency_source_contract(self.candidate)
            overlay = list(d.latency_release_changes(self.candidate, plan))
            prior = list(d.latency_release_changes(d.JNJ_DIVIDEND_BASE, plan['priorSourcePlan']))
            self.assertEqual(overlay[:-4], prior)
            self.assertEqual({path for path, _, _ in overlay[-4:]}, set(d.JNJ_DIVIDEND_BLOBS))
            self.assertEqual(plan['runtimeSettings'], {})
            composed = {}
            for path, before, after in overlay:
                if path in composed:
                    self.assertEqual(composed[path], before, path)
                composed[path] = after
            self.assertIn(b'finance.research.httpExecutionDisabled', composed[d.ETF_REGIME_PATH])
            with self.assertRaisesRegex(d.Blocked, 'JnjDividendSettingsChanged'):
                d.require_preserved_eodhd_setting(plan, True)

    def test_rejects_unexpected_build_inputs(self):
        def changed(args, **kwargs):
            result = local_git(args, **kwargs)
            if args[:5] == ['git', 'diff', '--name-only', d.JNJ_DIVIDEND_BASE, self.candidate]:
                return result + b'src/BigBrain.Web/package.json\n'
            return result
        with patch.object(d, 'command', side_effect=changed):
            with self.assertRaisesRegex(d.Blocked, 'JnjDividendSourceChanged'):
                d.latency_source_contract(self.candidate)


class FinanceJpmXomDividendReleaseTests(unittest.TestCase):
    candidate = '7c289588d45cdc68b6d58268e01bb3370a118bd1'

    def test_exact_overlay_preserves_jnj_and_settings(self):
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.latency_source_contract(self.candidate)
            overlay = list(d.latency_release_changes(self.candidate, plan))
            prior = list(d.latency_release_changes(d.JPM_XOM_DIVIDEND_BASE, plan['priorSourcePlan']))
            self.assertEqual(overlay[:-5], prior)
            self.assertEqual({path for path, _, _ in overlay[-5:]}, set(d.JPM_XOM_DIVIDEND_BLOBS))
            self.assertEqual(plan['runtimeSettings'], {})
            composed = {}
            for path, before, after in overlay:
                if path in composed:
                    self.assertEqual(composed[path], before, path)
                composed[path] = after
            self.assertIn(b'finance.research.httpExecutionDisabled', composed[d.ETF_REGIME_PATH])
            self.assertIn(b'finance-jnj-dividend-replay', composed[d.JNJ_DIVIDEND_PATH])
            with self.assertRaisesRegex(d.Blocked, 'JpmXomDividendSettingsChanged'):
                d.require_preserved_eodhd_setting(plan, True)

    def test_rejects_unexpected_build_inputs(self):
        def changed(args, **kwargs):
            result = local_git(args, **kwargs)
            if args[:5] == ['git', 'diff', '--name-only', d.JPM_XOM_DIVIDEND_BASE, self.candidate]:
                return result + b'src/BigBrain.Web/package.json\n'
            return result
        with patch.object(d, 'command', side_effect=changed):
            with self.assertRaisesRegex(d.Blocked, 'JpmXomDividendSourceChanged'):
                d.latency_source_contract(self.candidate)


class FinanceAlpacaIndexProxyReleaseTests(unittest.TestCase):
    candidate = '1f7bdef87f82dd08e6801146f80b50ddc83595af'

    def test_exact_overlay_preserves_issuer_replays_and_settings(self):
        with patch.object(d, 'command', side_effect=local_git):
            plan = d.latency_source_contract(self.candidate)
            overlay = list(d.latency_release_changes(self.candidate, plan))
            prior = list(d.latency_release_changes(d.ALPACA_INDEX_PROXY_BASE, plan['priorSourcePlan']))
            self.assertEqual(overlay[:-5], prior)
            self.assertEqual({path for path, _, _ in overlay[-5:]}, set(d.ALPACA_INDEX_PROXY_BLOBS))
            self.assertEqual(plan['runtimeSettings'], {})
            composed = {}
            for path, before, after in overlay:
                if path in composed:
                    self.assertEqual(composed[path], before, path)
                composed[path] = after
            self.assertIn(b'finance.research.httpExecutionDisabled', composed[d.ETF_REGIME_PATH])
            self.assertIn(b'finance-jnj-dividend-replay', composed[d.JNJ_DIVIDEND_PATH])
            with self.assertRaisesRegex(d.Blocked, 'AlpacaIndexProxySettingsChanged'):
                d.require_preserved_eodhd_setting(plan, True)

    def test_rejects_unexpected_build_inputs(self):
        def changed(args, **kwargs):
            result = local_git(args, **kwargs)
            if args[:5] == ['git', 'diff', '--name-only', d.ALPACA_INDEX_PROXY_BASE, self.candidate]:
                return result + b'src/BigBrain.Web/package.json\n'
            return result
        with patch.object(d, 'command', side_effect=changed):
            with self.assertRaisesRegex(d.Blocked, 'AlpacaIndexProxySourceChanged'):
                d.latency_source_contract(self.candidate)
