# BigBrain Finance – master roadmap

<a id="finance-product-overview"></a>

## Current Finance product overview — 2026-11-29

Finance is the owner's private, local-first tool for stock research, learning, portfolio simulation
and eventually separately authorized trading. Preserve capital, evaluate net results after costs,
allow zero trades and retain failed hypotheses. Snowball and long-term saving remain in the product,
alongside active/high-risk research; neither a guaranteed return nor a daily trading target is required.
The owner approved the ten product phases below and this consolidation, **not a rewrite**.
Existing engines, storage, UI, BB priorities and M0–M15 requirements are reused.

**Current product phase: 1 — requirements consolidation, with unresolved product definitions below.**
This is the earliest incomplete phase of the whole-product waterfall, not a restart of implementation.
The next engineering dependency is **phase 3 — data foundation** (BB-045/073/082); bounded components
already exist in phases 2–5 and 7–10. Their presence does not complete those entire product phases.
The next tangible user-facing release is the bounded **research overview** described below, using
the existing Finance screen and evidence chain. The full portfolio/Snowball/PAPER product follows;
it is not delivered by a backend data correction or a successful model invocation.

### Authority, baseline and status vocabulary

- Original 2026-11-29 documentation baseline: main/HEAD **197f00c4cffb34649e85d30ed39bc9b34ee25a8b**, tree
  **f163750a8c7b2671d91a1d1b9dfbca35cc8a3f5e**, initially clean worktree. GitHub main was
  independently read through the GitHub connector on 2026-11-29; local SSH verification failed
  before connecting. That consolidation changed documentation only; no production/data/key/model access.
- [AGENTS.md](../../../AGENTS.md) and the [2026-11-28 Finance policy](../../policy/risk-policy.md#finance--privat-kiss-inriktning-2026-11-27)
  permit development/testing of the whole module without numerical risk classification, isolation
  acceptance, special DoD approval or mandatory independent review. Tests must lack real orders,
  capital, broker keys and administrative privileges; use relevant tests and ordinary CI. The
  [2026-11-08 thaw](../../operations/finance-freeze-20261016.md#aktuellt-ägarbeslut--administrativ-upptining-2026-11-08)
  already removed the administrative freeze. Older contrary development-process wording in
  [BACKLOG](../../BACKLOG.md), [module docs](../../modules/finance.md),
  [testing guidance](testing-and-validation.md) and the dated ledger below is superseded in that scope.
  It does not create new development gates. Actual capital/key/privilege access, source rights,
  scientific correctness and separately authorized deployment retain their applicable boundaries.
- Internal local-clock/journal research is not independent time attestation. Historical backfill
  stays historical; NOT_VERIFIED/RealProspectiveAdmission=false cannot be upgraded by planning.
  G3a BLOCKED/G3b NOT RUN and host-isolation gaps are dated operational evidence, not a blanket
  prerequisite for private development. Old grants are not renewed. The EODHD retention amendment
  in [ADR 0028](../../adr/0028-finance-provider-tagged-backup-restore-and-cleanup.md#addendum--eodhd-free-personal-retention-2026-11-08-issue-61)
  supersedes old automatic subscription-end deletion wording only for that product; Restricted
  classification and the separate BB-132K disposition remain.
- **Planned** means retained product intent; **implemented** means code exists at this baseline;
  **tested** requires a dated result, not merely a test file; **deployed** requires dated runtime
  evidence for the particular slice; **unknown/pending** means evidence is absent or not reverified.
  Source/test links below identify existing implementation and regression coverage, not fresh test
  runs. Historical PASS is attributed explicitly. Current production was not inspected here.
- **Reconciled 2026-11-30:** the former parallel BB082/045 delta is merged by PR133 at
  **7c063f727f4f73cfc4585fa7c2b8d2024b3b4b4c** (candidate **2b04f23**), after PR132's product
  consolidation. Local Git confirms the six-file integration diff: per-code acquisition-quality
  summaries, synthetic tests and the bounded Alpaca source assessment. The earlier PENDING wording
  described the pre-merge inspection, not today's integration state. The [dated test record](../../BACKLOG.md#bb-045--bb-073--öppna-fullständiga-data--och-forward-evidenskrav)
  reports 18/18 synthetic tests PASS; its “not pushed/merged” statement is retained as pre-publication
  history. This does **not** close full BB-045/082, qualify a provider or prove deployment/CI.
  This continuation starts from clean HEAD/local origin/main at that merge; fresh remote verification
  failed before connecting (SSH configuration permissions). No remote freshness is asserted. The [2026-11-29 deployment record](../../operations/deployment/README.md#pr130-failure-trace-and-read-only-reconciliation--2026-11-29)
  records MANUAL_REVIEW_REQUIRED and missing historical evidence: a reported healthy candidate
  is not deployment PASS. This overview does not close that operational gap.

### Retained product requirements and existing components

The inventory consolidates [ROADMAP](../../../ROADMAP.md), the
[owner's 2026-09-29 direction](../../history/roadmap-before-doc-2b-20261024.md#finance-product-direction--owner-instruction-2026-09-29),
[BB-042–070](../../BACKLOG.md#bb-042--epic-bigbrain-finance--policy-governed-autonomous-trading),
[data/forward requirements](../../BACKLOG.md#bb-045--bb-073--öppna-fullständiga-data--och-forward-evidenskrav),
module contracts and ADRs. Planned requirements are retained without pretending their designs or
implementation are accepted: ADRs 0017–0020 still say **Proposed**; ADRs 0021–0025, 0027–0036 and
0038–0040 are accepted in their stated scopes. The inventory labels below are local row references,
not new backlog IDs or priorities.

| Requirement / original scope | Implementation and verification evidence | Remaining product gap / phases |
| --- | --- | --- |
| **R1. Private, zero-cost, local-first research; reproducibility, capital preservation, net expectancy and zero trades.** BB-042/043/044; [module responsibilities](../../modules/finance.md#responsibilities). | [FinancePrimitives.cs](../../../src/BigBrain.Modules/Finance/FinancePrimitives.cs), [ReferenceDecisionPipeline.cs](../../../src/BigBrain.Modules/Finance/ReferenceDecisionPipeline.cs), [FinanceFoundationTests.cs](../../../tests/BigBrain.Api.Tests/FinanceFoundationTests.cs) provide decimal/currency/time, proposal/policy and no-trade foundations. M0/M1 were delivered, not the whole epic. | Whole-product completion and later authority modes remain open. Free → local/open-source → existing infrastructure → paid only on verified need; no new expenditure. **1–10**. |
| **R2. Provider-neutral, durable historical and current market memory.** BB-045/046/071–078/082; [data contract](market-data-memory-and-provenance.md). | [HistoricalDataAcquisition.cs](../../../src/BigBrain.Modules/Finance/HistoricalDataAcquisition.cs), [CanonicalMarketData.cs](../../../src/BigBrain.Modules/Finance/CanonicalMarketData.cs), [DatasetRevisionAssembly.cs](../../../src/BigBrain.Modules/Finance/DatasetRevisionAssembly.cs), [EodhdFinanceMarketData.cs](../../../src/BigBrain.Api/Finance/EodhdFinanceMarketData.cs); [acquisition](../../../tests/BigBrain.Api.Tests/FinanceHistoricalDataAcquisitionTests.cs), [replay](../../../tests/BigBrain.Api.Tests/FinanceHistoricalReplayTests.cs) and [persistence tests](../../../tests/BigBrain.Api.Tests/FinanceHistoricalDataPersistenceTests.cs). Bounded real EOD deployment/restart evidence: [BB-078, 2026-08-11](../../reports/features/finance/finance-bb-078-first-real-market-data-activation-20260811.md). | Full BB-045/073/082 DoD open: sufficient longer/diverse history, purpose-specific rights, measured production storage/backup and richer quality evidence. Preserve exact source/product/revision, timezone/DST/session/gap/duplicate, ticker history/MIC, delisted identity, raw/adjusted basis, splits/dividends, immutable corrections and four clocks. No silent source stitching. **2, 3, 8, 10**. |
| **R3. Safe external archives and owner-supplied research data.** BB-084/086/120–122/125–127; [intake contract](dataset-intake-quarantine.md). | [FinanceDatasetIntake.cs](../../../src/BigBrain.Api/Finance/FinanceDatasetIntake.cs), [FinanceOwnerDatasetDrop.cs](../../../src/BigBrain.Api/Finance/FinanceOwnerDatasetDrop.cs), [ResearchDatasetEligibility.cs](../../../src/BigBrain.Modules/Finance/ResearchDatasetEligibility.cs); [dataset tests](../../../tests/BigBrain.Api.Tests/FinanceDatasetIntakeTests.cs), [purpose/owner-data tests](../../../tests/BigBrain.Api.Tests/FinanceResearchDatasetTests.cs). [BB-127 report, 2026-09-01](../../reports/features/finance/finance-bb-127-owner-research-dataset-xlsx-20260901.md) records the bounded delivery. | CSV/ZIP/XLSX inspection, hashes, provenance and quarantine are reusable. Canonical eligibility differs from research eligibility; owner approval is not external rights verification. No formula/macro execution, arbitrary URLs or ticker-only promotion; historical identity/corporate-action/ETF gaps remain. **3, 8, 10**. |
| **R4. Technical indicators and causal features.** BB-079 / [ADR 0023](../../adr/0023-finance-immutable-feature-revisions-and-causal-lineage.md). | [DailyFeatureEngine.cs](../../../src/BigBrain.Modules/Finance/DailyFeatureEngine.cs), [FinanceFeatureStore.cs](../../../src/BigBrain.Api/Finance/FinanceFeatureStore.cs), [feature tests](../../../tests/BigBrain.Api.Tests/FinanceDailyFeatureEngineTests.cs). Implemented returns/log returns, SMA/EMA, momentum, volatility, RSI, ATR and volume averages/ratios; [BB-079, 2026-08-11](../../reports/features/finance/finance-bb-079-first-real-feature-engine-20260811.md) records tests/runtime. | Exact revision, warmup, gaps and knowledge cutoff must remain visible. Indicators are measurements, not strategies or advice. Further feature/price-basis scope requires actual data semantics. **3, 4, 8**. |
| **R5. Versioned deterministic strategies, regimes and multi-strategy decisions.** BB-050/051/052; [strategy contract](strategy-backtesting-paper.md#strategy-contract). | [StrategyContracts.cs](../../../src/BigBrain.Modules/Finance/StrategyContracts.cs), [DeterministicBacktesting.cs](../../../src/BigBrain.Modules/Finance/DeterministicBacktesting.cs) implement buy-and-hold, SMA crossover and momentum; [backtest tests](../../../tests/BigBrain.Api.Tests/FinanceDeterministicBacktestTests.cs). [MacroResearch.cs](../../../src/BigBrain.Modules/Finance/MacroResearch.cs) supplies explanatory regime context. | Breakout, mean reversion, broader trend/volume confirmation and liquidity/spread filters remain planned; regime-controlled weighting/enablement and full explainable Candidate Trade aggregation are not delivered by UI signal agreement. Every version independently reproducible/disableable; consensus cannot authorize execution. **4, 6, 7, 8**. |
| **R6. Deterministic backtesting, realistic costs and complete metrics.** BB-047/048/080/123; [ADR 0024](../../adr/0024-finance-deterministic-research-backtest-evidence.md). | Same [backtester](../../../src/BigBrain.Modules/Finance/DeterministicBacktesting.cs), [FinanceBacktestPersistence.cs](../../../src/BigBrain.Api/Finance/FinanceBacktestPersistence.cs); [backtest](../../../tests/BigBrain.Api.Tests/FinanceDeterministicBacktestTests.cs) and [persistence tests](../../../tests/BigBrain.Api.Tests/FinanceBacktestPersistenceTests.cs). [BB-123, 2026-08-31](../../reports/features/finance/finance-bb-123-transaction-cost-slippage-fill-realism-20260831.md) records implemented/tested/deployed daily research. | Next exact session, whole shares, cash, explicit commissions/assumed spread/slippage, rejection reasons, gross/net, drawdown, volatility, turnover and benchmark exist. Partial fills/volume capacity, intraday execution, FX/tax-like fees and complete expectancy/profit-factor/exposure attribution remain beyond the bounded USD daily model. No fabricated liquidity or total-return claim. **4, 6, 8**. |
| **R7. Honest statistical evaluation and Strategy Lab.** BB-049/056/081/124/129; [methodology](strategy-backtesting-paper.md#bb-124-trainvalidationholdout-amendment). | [RobustnessEvaluation.cs](../../../src/BigBrain.Modules/Finance/RobustnessEvaluation.cs), [FinanceRobustnessStore.cs](../../../src/BigBrain.Api/Finance/FinanceRobustnessStore.cs), [FinanceResearchCampaigns.cs](../../../src/BigBrain.Api/Finance/FinanceResearchCampaigns.cs); [robustness](../../../tests/BigBrain.Api.Tests/FinanceRobustnessEvaluationTests.cs) and [campaign tests](../../../tests/BigBrain.Api.Tests/FinanceResearchCampaignTests.cs). [BB-124, 2026-09-01](../../reports/features/finance/finance-bb-124-anti-overfitting-oos-governance-20260901.md) records tests/deployment; [BB-129A](../../modules/finance.md#bb-129a-bounded-multi-dataset-campaigns--2026-09-03) records 24 inconclusive/not-evaluable attempts. | Reuse train/validation/single-use holdout, embargo, walk-forward, sensitivity, all-trial/negative history and controls. DSR/PBO remain NOT_EVALUABLE; Monte Carlo/sequence-risk where useful is planned. Longer unbiased data and full lifecycle EXPERIMENTAL → BACKTESTED → PAPER → APPROVED → ACTIVE → SUSPENDED/RETIRED remain; recent wins never promote. **4, 5, 7, 8, 10**. |
| **R8. Prospective observation and outcome learning, distinct from historical replay.** BB-073/087/088/132D–H; [ADR 0029](../../adr/0029-finance-prospective-knowledge-time-evidence.md). | [FinanceShadowResearch.cs](../../../src/BigBrain.Api/Finance/FinanceShadowResearch.cs), [FinanceShadowOutcomes.cs](../../../src/BigBrain.Api/Finance/FinanceShadowOutcomes.cs), [FinanceMarketObservations.cs](../../../src/BigBrain.Api/Finance/FinanceMarketObservations.cs), [FinanceProspectiveDailyShadow.cs](../../../src/BigBrain.Api/Finance/FinanceProspectiveDailyShadow.cs); [causality](../../../tests/BigBrain.Api.Tests/FinanceShadowOutcomeCausalityTests.cs) and [observation tests](../../../tests/BigBrain.Api.Tests/FinanceMarketObservationTests.cs). [Release 1 evidence](../../reports/features/finance/finance-bb-087-prospective-shadow-foundation-20260815.md#release-1-checkpoint--2026-11-11) distinguishes code corrections from runtime/audit gaps. | Immutable prediction at T, later outcome, exact versions and no backfill/relabeling. Multi-real-session/multistrategy calibration, tail risk, hypothetical drawdown and regime/instrument/horizon cohorts remain incomplete. Actual 858-outcome audit is NOT READ in the cited record; synthetic correctness is not that audit. SHADOW is RESEARCH, not PAPER positions. **3, 4, 5, 7, 8**. |
| **R9. Macro, FX and contextual research.** BB-090/091; [ADR 0031](../../adr/0031-finance-macro-knowledge-time-and-us-session-calendar.md), [ADR 0032](../../adr/0032-finance-provider-neutral-european-macro-fx.md). | [FinanceMacroMemory.cs](../../../src/BigBrain.Api/Finance/FinanceMacroMemory.cs), [MacroResearch.cs](../../../src/BigBrain.Modules/Finance/MacroResearch.cs), [US calendar](../../../src/BigBrain.Modules/Finance/UsMarketCalendar.cs); [macro/session](../../../tests/BigBrain.Api.Tests/FinanceMacroAndSessionTests.cs), [European macro tests](../../../tests/BigBrain.Api.Tests/FinanceEuropeanMacroTests.cs). [BB-090 runtime](../../reports/features/finance/finance-bb-090-implementation-runtime-20260816.md), [BB-091, 2026-08-17](../../reports/features/finance/finance-bb-091-european-macro-fx-20260817.md). | FRED/ALFRED vintages versus revised history, Riksbank/ECB FX and units remain separate; macro failure degrades context only. Broader macro/commodity/fundamental/point-in-time packs are future intent; no implicit strategy mutation or use of indicative FX as executable prices. **3, 4, 8**. |
| **R10. Local AI researcher with bounded persistent learning/history.** BB-131/132A–C and historical/recurring paths; [ADR 0038](../../adr/0038-finance-research-learning-authority-contract.md), [0039](../../adr/0039-local-first-research-reasoner-boundary.md), [0040](../../adr/0040-local-reasoner-owned-worker-lifecycle.md). | [IResearchReasoner.cs](../../../src/BigBrain.Brain/IResearchReasoner.cs), [LocalReasonerRuntime.cs](../../../src/BigBrain.Brain/LocalReasonerRuntime.cs), [FinanceLearningLedger.cs](../../../src/BigBrain.Api/Finance/FinanceLearningLedger.cs), [FinanceFiniteResearchSession.cs](../../../src/BigBrain.Api/Finance/FinanceFiniteResearchSession.cs), [FinanceRecurringResearch.cs](../../../src/BigBrain.Api/Finance/FinanceRecurringResearch.cs), [FinanceHistoricalResearch.cs](../../../src/BigBrain.Api/Finance/FinanceHistoricalResearch.cs); [finite-session](../../../tests/BigBrain.Api.Tests/FiniteResearchSessionTests.cs), [recurring](../../../tests/BigBrain.Api.Tests/FinanceRecurringResearchTests.cs), [historical tests](../../../tests/BigBrain.Api.Tests/FinanceHistoricalResearchTests.cs). [BB-132C, 2026-10-02](../../reports/features/finance/bb-132c-local-sequence-compatibility-20261001.md) records two real invocations, one evaluation and budget stop. | Finite proof and implemented hosting do not establish useful unattended real-data research. Finance owns admission/science/ledger/risk; Brain orchestrates. Hypotheses only, no generated code/plugins/policy, model-weight training or automatic cloud fallback. General adaptive/multi-protocol history and actual eligible cohorts/resources remain open; see [current learning contract](research-learning-contract.md). **2, 5, 8, 9, 10**. |
| **R11. Bounded autonomous research and unattended operation.** BB-092–095/119; [ADRs 0033](../../adr/0033-finance-bounded-autonomous-research-integrity.md), [0034](../../adr/0034-finance-bounded-research-scheduler.md), [0035](../../adr/0035-finance-research-resource-governor.md), [0036](../../adr/0036-finance-autonomous-research-operations-recovery.md). | [FinanceAutonomousResearch.cs](../../../src/BigBrain.Api/Finance/FinanceAutonomousResearch.cs), [FinanceResearchScheduler.cs](../../../src/BigBrain.Api/Finance/FinanceResearchScheduler.cs), [governor](../../../src/BigBrain.Api/Finance/FinanceResearchResourceGovernor.cs), [operations](../../../src/BigBrain.Api/Finance/FinanceResearchOperations.cs); [scheduler](../../../tests/BigBrain.Api.Tests/FinanceResearchSchedulerTests.cs), [operations tests](../../../tests/BigBrain.Api.Tests/FinanceResearchOperationsTests.cs). [BB-095, 2026-08-22](../../reports/features/finance/finance-bb-095-autonomous-research-operations-20260822.md) records bounded delivery. | Fixed experiments/scheduling are not a general AI learning loop. Reuse single-flight, opportunity identity, budget, pause, readiness, resource deferral and restart recovery; no catch-up storm/refund. Continuous useful operation, alerts and current production eligibility still require evidence. **5, 7–10**. |
| **R12. Hard Risk, exits and emergency control.** BB-053/055/089; [risk contract](risk-and-trading-modes.md), [ADR 0030](../../adr/0030-finance-hard-risk-authority-and-immutable-policy-evidence.md). | [FinanceRiskEngine.cs](../../../src/BigBrain.Api/Finance/FinanceRiskEngine.cs), [risk tests](../../../tests/BigBrain.Api.Tests/FinanceRiskEngineTests.cs); [BB-089, 2026-08-16](../../reports/features/finance/finance-bb-089-hard-risk-engine-foundation-20260816.md) records the tested/deployed RESEARCH foundation, including durable halt/recovery. | Full capital/per-trade/aggregate/instrument/sector exposure, position count, daily loss/drawdown/streak, liquidity/spread/reward-risk, hours/freshness/volatility/broker-health limits remain execution-grade work. Validate stops/targets/trailing/invalidation/time/forced exits, STOP ALL TRADING and safe HALTED/resume behavior before real execution. **2, 6, 8–10**. |
| **R13. Portfolio management, sizing and bidirectional compounding.** BB-054; [compounding contract](risk-and-trading-modes.md#compounding). | [PaperModels.cs](../../../src/BigBrain.Modules/Finance/PaperModels.cs) contains records; the backtester has temporary cash/positions/equity. Neither is a persistent portfolio manager. | Reconcile cash/positions/exposure/current equity; size grows only within fixed percentage risk and shrinks after losses, using net realized P&L. Full portfolio state/valuation/attribution is planned. **2, 6–10**. |
| **R14. Snowball and individually configurable long-term, conservative and offensive short-term portfolios.** [Owner-approved specification, 2026-11-30](#snowball-owner-requirements); [prior portfolio direction](../../history/roadmap-before-doc-2b-20261024.md#finance-product-direction--owner-instruction-2026-09-29) and [BB-106 safeguard](../../modules/finance.md#future-accountstrategy-isolation-safeguard-bb-106). | No Snowball-named implementation or tests found at the inspected baseline; prior compounding, mandate isolation and backtest primitives are reusable. | Implement all approved SB1–SB12 and PM1–PM3 below; independent portfolio goals, risk, performance and strategies, with shared compatible market data. Targets are objectives, not promised returns. **1–8, 9–10.** |
| **R15. Restart-safe PAPER simulation and representative soak evidence.** BB-057/058; [paper methodology](strategy-backtesting-paper.md#paper-trading-and-strategy-lab). | Domain records and offline simulated fills exist; no persistent PAPER executor is established. | Live/near-live inputs with simulated cash/positions/orders/fills/P&L, realistic delays/partial/rejected fills, costs, restart and daily strategy summaries. PAPER must be structurally unable to reach live orders. Simulation development is covered by the 2026-11-28 policy; actual external access is separate. **6, 8, 9, 10**. |
| **R16. Readable, accessible Finance UI and Strategy Lab.** BB-059/074/088/128B/C/130B; [product behavior](../../modules/finance.md#product-behavior). | [FinanceObservation.tsx](../../../src/BigBrain.Web/src/finance/FinanceObservation.tsx), [useFinanceObservation.ts](../../../src/BigBrain.Web/src/finance/useFinanceObservation.ts), [snapshot cache](../../../src/BigBrain.Web/src/finance/financeSnapshotCache.ts), [UI tests](../../../src/BigBrain.Web/src/finance/FinanceObservation.test.tsx). [BB-128B/C](../../modules/finance.md#bb-128c-asyncdegraded-design-system-conformance--2026-09-03) records bounded deployment and owner iPhone/PWA evidence. | Preserve SUMMARY → EXPLANATION → RAW EVIDENCE, real freshness, gaps, empty/error/stale/retry states, lazy detail and source limitations. Portfolio/P&L/orders/previews/emergency UI remains planned; PAPER/LIVE unmistakable. BB-130B latency/payload and its own mobile acceptance remain open; old UI acceptance is not acceptance of new screens. **7, 8, 9**. |
| **R17. Broker selection, execution and progressive autonomy.** BB-060–068 / M9–M14; [execution contract](broker-execution-reconciliation.md), [mode ladder](risk-and-trading-modes.md#modes-and-transitions). | Target architecture only; no broker/executor or production portfolio follows from research. Data-source Alpaca is not a brokerage integration. Proposed [ADR 0017](../../adr/0017-finance-policy-governed-trading-boundary.md), [0018](../../adr/0018-finance-risk-modes-and-progressive-autonomy.md), [0019](../../adr/0019-finance-broker-truth-and-execution-reconciliation.md), [0020](../../adr/0020-finance-evidence-and-strategy-governance.md) are not silently accepted here. | Sweden/EU legal/tax/reporting and provider/broker terms; comparison of APIs/sandbox/instruments/fees/fractions/limits/security; isolated credentials; immutable previews, once-only submission, uncertainty/reconciliation against broker truth. MANUAL_APPROVAL → LIMITED_AUTO → long-duration validation → AUTO needs actual evidence and owner authority. Brain uses the same controller, never direct broker access. **2, 6–10**. |
| **R18. Decision journal, data protection, recovery and continuing governance.** BB-069/070/083/085; [journal](decision-journal-observability.md), [ADR 0028](../../adr/0028-finance-provider-tagged-backup-restore-and-cleanup.md). | Existing immutable research stores plus [FinanceDataProtection.cs](../../../src/BigBrain.Api/Finance/FinanceDataProtection.cs), [data-protection tests](../../../tests/BigBrain.Api.Tests/FinanceDataProtectionTests.cs); [BB-085, 2026-08-15](../../reports/features/finance/finance-bb-085-provider-tagged-backup-restore-cleanup-20260815.md) records restore/corruption drills. | Full market→signal→risk→decision→execution→outcome graph including NO TRADE/REJECTED; source-tagged retention/deletion/backup, verified restore, clock/restart integrity, current operational metrics/alerts. Drift, champion/challenger, suspend/retire/version replacement and rights review remain ongoing product work; no automatic live self-modification. **3–10**. |
| **R19. Educational/context sources, not new scientific authority.** [Investopedia owner intent](../../modules/finance.md#future-investopedia-educationalhypothesis-role--planned-only), [remaining source backlog](../../BACKLOG.md#kvarstående-forsknings--och-exekveringsplan). | Planned only; no scraper or Knowledge Layer delivered. | Terminology, explanations and hypothesis ideas enter the existing deterministic evaluation; primary technical sources for precise definitions. Rights/provenance first; no external-source claim substitutes for native evidence. **3, 4, 5, 7**. |

<a id="snowball-owner-requirements"></a>

### Owner-approved Snowball and portfolio mandates — 2026-11-30

Status: **APPROVED REQUIREMENTS / implementation pending.** The owner approved all twelve
Snowball requirements and rejected none. The following is the functional specification, not an
implementation claim. The additional offensive portfolio option is equally part of the product.

| ID | Approved functional requirement | Observable completion evidence |
| --- | --- | --- |
| SB1 | Initial capital and regular monthly savings | Each portfolio accepts its own starting capital and monthly contribution; the ledger and scenarios reproduce both. |
| SB2 | Reinvestment of dividends | Dividend cash and its reinvestment are represented without double counting. |
| SB3 | Reinvestment of realized profits | Realized net profits can be reinvested; unrealized gains are not treated as available cash. |
| SB4 | Compound-growth calculations and future scenarios | Reproducible scenarios show assumptions, cash contributions, reinvestment, costs and uncertainty; not guaranteed returns. |
| SB5 | Individual investment horizon and capital target | Each portfolio has independently configurable horizon and target, with progress against that target. |
| SB6 | Analysis of dividend stocks and ETFs | Supported instruments can be analyzed with applicable dividend, price and source evidence. |
| SB7 | Analysis of growth stocks | Growth-oriented equity strategies can be evaluated with appropriate evidence. |
| SB8 | Rebalancing suggestions | Finance can propose portfolio-specific rebalancing and explain expected costs and rationale. |
| SB9 | Tracking actual capital and returns | Actual capital, contributions and returns are distinguished from forecasts and simulated balances. |
| SB10 | Simulation before investing real money | Candidate investments and strategies can be evaluated in simulation before real investment. |
| SB11 | Separate Snowball portfolios for different saving goals | Multiple portfolios preserve independent settings, holdings, accounting and performance. |
| SB12 | Finance learns and evaluates investment strategies over time | Strategy outcomes and positive/negative evidence are retained and used for subsequent evaluation through existing learning components. |
| PM1 | Optional offensive short-term mandate targeting large gains over a short time | The owner can select a short-term, high-return objective separately from long-term Snowball saving; Finance can research and simulate strategies appropriate to that objective. |
| PM2 | Multiple portfolios with different risks and return objectives | Each portfolio has independent horizon, risk parameters, return objective, capital and performance; different mandates can operate concurrently without mixing accounting or results. |
| PM3 | Finance adapts its work to the chosen portfolio mandate | Research, strategy selection, evaluation and proposals respect that portfolio's configured objective and risk constraints; compare outcomes after costs and report losses and uncertainty. |

Long-term Snowball and offensive short-term investing are complementary options, not mutually
exclusive global Finance settings. Conservative, speculative and child-savings mandates remain
supported product concepts. Exact risk values, target returns, currency and horizon are configurable
or subsequent product details; no numerical defaults are approved by this decision. The high-return
objective is not a guarantee and does not itself authorize real orders or access to capital or broker
keys. Shared market/feature evidence and existing analysis/learning components should be reused;
portfolio accounting, objectives and risk state remain independent. Do not infer additional product
requirements from the illustrative verification criteria. Map SB1–SB12 and PM1–PM3 to phases 2–8,
then include them in applicable release and maintenance evidence (9–10). Preserve this approved
scope through later design, implementation and verification.

### Data-source scope: dated repository evidence, not new provider qualification

| Source / intended role | Existing state and unresolved dependency |
| --- | --- |
| EODHD Free, current daily US equities/ETFs | Bounded adapter/memory historically deployed; eight-symbol history is not broad/multi-regime coverage. Cadence was off on 2026-11-11 per [STATUS](../../STATUS.md#finance-release-1--2026-11-11); current operation unknown here. Retained-data policy changed on 2026-11-08 under ADR 0028, not new API access. |
| Nasdaq WIKI archive | Exact independent 2014–2016 snapshot, five safely mapped equities/3,722 rows; [BB-121/122](../../modules/finance.md#bb-121-wiki-recovery-boundary--2026-08-31). No SPY/QQQ/IWM, no full 2018/decades claim. Raw research does not establish adjusted/total-return correctness or general historical security identity. |
| Alpaca Basic/IEX and historical SIP | [Six support answers](../../reports/features/finance/finance-alpaca-owner-support-evidence-20260906.md) already exist; do not request them again. Later [daily IEX implementation](market-data-memory-and-provenance.md#bb-132e-daily-prospective-evidence--review-implementation-2026-10-03) and observation runtime are present; [October freeze record](../../operations/finance-freeze-20261016.md#a-aktuellt-läge) reports AAPL observation active then. Current mappings/rights/lifecycle/collection are not reverified. IEX, SIP, daily bars and minute snapshots are distinct; none is broker authority. |
| Twelve Data | Personal is a dated entitlement-cleared **paid fallback**, inactive under 0 SEK; Basic does not inherit that grant. [Provider selection](market-data-provider-selection.md) and [minute-receipt contract](../../modules/finance.md#bb-132d-market-observation-contract--review-2026-10-02): transport code/fixtures do not prove free retention or activation. |
| Owner CSV/ZIP/XLSX, GOOGLEFINANCE/manual exports | Implemented bounded quarantine/research-purpose classification, not a Google provider. [GOOG](../../modules/finance.md#googlefinance-goog-owner-intake--2026-09-01) remains identity/rights/basis/actions constrained; current metadata and close-only context cannot masquerade as historical OHLCV. BB-129A keeps datasets separate. |
| FRED/ALFRED, Riksbank, ECB | Implemented bounded macro/FX packs and dated runtime evidence in R9. ALFRED vintage knowledge and revised-history exploratory data remain distinct; no causal fallback to revised history. |
| Stooq, SimFin, Yahoo/yfinance, Tiingo, Alpha Vantage, Nasdaq premium/Nordic products, Massive, FMP, Finnhub, mirrors/Zenodo/Kaggle/HF | Retain exact product-specific outcomes in [provider selection](market-data-provider-selection.md), [BB-125](../../reports/features/finance/finance-bb-125-zero-cost-market-data-qualification-20260901.md) and [ETF search](../../reports/features/finance/finance-bb-086-etf-dataset-research-20260815.md). These are researched candidates, not all required integrations or current blanket grants. Access challenges, underlying rights, paid depth, retention and provenance remain constraints; no bypass or automatic stitching. PR133 merged the bounded BB082 assessment; acquisition qualification remains open. |
| SEC EDGAR, Eurostat; Avanza/MCP; Investopedia; broader fundamentals/commodities | [BB-120](../../modules/finance.md#bb-120-historical-evidence-qualification--2026-08-31) distinguishes filings/reference/macro from OHLCV. [Backlog](../../BACKLOG.md#kvarstående-forsknings--och-exekveringsplan) retains Avanza RIGHTS_UNKNOWN/MANUAL_REVIEW and future packs; educational context is R19. No new integration is selected. |

### Approved ten-phase waterfall and measurable completion criteria

Each phase reuses existing work. Completion means its listed evidence exists for the declared
product/release scope; an explicitly bounded release does not close deferred whole-product rows.
These criteria map existing requirements, not additional approval rounds. Dependencies follow
1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10; earlier implemented slices are credited without rewrite.
The historical M numbers describe domain capabilities, not an alternative phase numbering.

| Phase | Requirement/component mapping and dependency | Observable completion evidence and current gap |
| --- | --- | --- |
| **1. Requirements** | R1–R19; BB-042 and original owner direction. | Every retained requirement has source, status, phase and release disposition; Approved Snowball/portfolio functionality (SB1–SB12, PM1–PM3) is retained and the first release's universe/horizon/output are explicit, with unresolved decisions named. **Current consolidation; definitions below open.** No percentage or profitability target substitutes for this. |
| **2. Architecture** | R1–R19; existing M0/M1, [ARCHITECTURE.md](../../../ARCHITECTURE.md), [Finance architecture](architecture.md), accepted ADRs; depends on 1. | Trace data → features → analysis → learning → portfolio → UI → execution through existing module-owned stores/interfaces. Document historical/SHADOW/PAPER/live and mandate separation; no path from model/UI to keys, policy override or arbitrary code. Research architecture exists; portfolio/Snowball/execution design and disposition of Proposed ADRs 0017–0020 remain. |
| **3. Data foundation** | R2–R4/R8/R9/R18/R19; M2, BB-045/071/073/082/084/085/090/091/120–127/132D–H; depends on 2. | For each selected source/universe/horizon: purpose rights and coverage manifest; deterministic ingest/reopen/replay; identity/actions/basis/session/gap/duplicate/correction tests; causal clocks and exact lineage; measured storage plus applicable backup/restore/retention proof. Missing inputs are visible and rejected for unsupported uses. **Partial; PR133 is integrated, while longer history, identity/quality and acquisition qualification remain.** |
| **4. Analysis engine** | R4–R9/R12; M3/M4, research portion of M5/M6; depends on adequate 3 inputs. | Golden tests reproduce each declared strategy/feature/version, net costs/benchmark/metrics and no-lookahead. Train/validation/holdout, trial history, negative controls and insufficiency override survive replay. Explain every result/no-trade and declared fill limitation. **Bounded daily engine delivered; broader strategies/regimes/metrics and execution realism remain.** |
| **5. Learning engine** | R7/R8/R10/R11/R19; BB-092–095/131/132; depends on 4 and eligible 3 evidence. | A bounded local proposal → admission → native evaluation → persisted positive/negative history → reopen → subsequent permitted proposal can be reproduced; no holdout leakage, budget reset, auto-promotion or cloud fallback. Real prospective results require actual future observations; usefulness and unsupported outcomes are explicit. **Finite proof exists; general useful real-data learning and prospective breadth remain.** No model-weight training is implied. |
| **6. Portfolio management — including Snowball and simulation** | R5–R8/R12–R15/R17/R18; M5–M7 and future M9–M14 execution capabilities; depends on 3–5. | Cash/positions/equity/exposure reconcile; separate mandates cannot share mutable risk/results; loss and compounding sizing fixtures pass. All SB1–SB12 and PM1–PM3 functional requirements have observable tests; Snowball scenarios and net-cost comparisons reproduce, and offensive portfolio objectives and risk settings remain independent. Persistent PAPER handles restart/delay/partial/rejected fills and attribution, with no live route. Fake/sandbox contracts later prove preview/idempotency/risk/exits/reconciliation before any corresponding real authority. **Mostly planned; backtest cash/records do not complete it.** |
| **7. UI** | R5–R18; M8, BB-074/088/128/130B; depends on declared 3–6 read models. | Owner can inspect freshness/source, hypothesis/why, outcome/cost/risk/limitations, portfolio/simulation and journal at appropriate depth. Component/e2e/accessibility/responsive/stale/error tests pass; distinct modes and required iPhone/PWA evidence exist for delivered screens. **Research view delivered in bounded form; full product UI and later manual acceptance pending.** |
| **8. System test** | R1–R19; [testing strategy](testing-and-validation.md), M6/M7/M10–M13 validation; depends on release-complete 1–7. | End-to-end selected-source → immutable result → UI cases pass, including leakage, bad rights/input, clock, outage, duplicates, restart/corruption/restore, resource/cancellation and access denial. Ordinary CI is tied to the candidate. Portfolio/execution releases also prove mode isolation, reconciliation, emergency behavior and representative soak; live security requirements remain. **Many component tests exist; whole-product evidence is not established.** |
| **9. Deployment** | Released subset of R1–R19; existing [deployment contract](../../operations/deployment/README.md); depends on 8 and applicable existing deployment authority. | Exact accepted source/tree/images/config, successful release/runtime checks, intact data and verified recovery/rollback evidence, followed by required user acceptance for that release. Actual orders/mode promotions remain separate explicit owner decisions; phase 9 is not synonymous with LIVE. **Historical research deployments exist; latest PR130 attempt is not PASS.** |
| **10. Maintenance** | R7/R8/R10–R12/R16–R18; M12/M15, BB-069/070/083/085/095; depends on 9. | For each released version: visible freshness/health/incidents, current rights/retention, periodic restore and drift/cost/drawdown review, preserved rejected evidence, reversible suspension/version changes and backlog ownership. Completion is a verified operating baseline for the release; ongoing checks continue. **Components exist; current end-to-end unattended health and full product maintenance are unknown/planned.** |

### Next tangible release and unresolved product decisions

**Next release target: a trustworthy daily research overview for the owner's declared instrument
set, in the existing Finance view.** It should answer “what data do I have, what did Finance
hypothesize, what happened, and how reliable is that result?” This is a bounded delivery of
existing BB-045/073/082 and research/UI intent, not a new epic, source selection or claim of
profitability. Preserve the owner sequence: local researcher → persistent history → prospective
validation → long-term/active portfolios (including Snowball) → unattended overview/operation.
Backend correctness and data work support that sequence; they do not replace its user outcome.

Release completion is observable when:

1. The selected instruments, dates/horizons and exact permitted source revisions are declared;
   coverage, gaps, freshness and unsupported uses are visible. PR133 receives only its verified
   bounded integration credit; the release cannot claim a longer history that is still missing.
2. The user can follow one bounded local hypothesis through existing deterministic evaluation to
   retained history and a readable result/no-useful-result. Test fixtures are visibly separate from
   real research; missing real-data eligibility is a displayed limitation, not a successful analysis.
3. Historical net-cost/benchmark evidence and prospective pending/evaluated/invalidated outcomes
   remain separate. Cutoff/lineage regression tests pass; existing outcome-audit limitations are
   visible and unaudited legacy records cannot support a new verified-prospective claim.
4. Existing summary/detail/cache/retry behavior exposes source, strategy/version, costs, risk,
   sample sufficiency and failures without requiring the owner to read operational logs.
5. An end-to-end release test reproduces exact result identities after reopen, rejects future-data
   leakage and unsafe access, and passes the relevant normal CI and UI/manual checks for its scope.
6. The authorized release is actually verified in its target environment. Resolve the existing
   deployment evidence gap for any production release; documentation, a commit or a healthy image
   alone is not a delivered product. No production action is performed by this planning task.

Unresolved decisions are product details, not requests to reapprove the waterfall:

- **Release scope:** confirm the precise universe, source coverage, horizon, benchmark and useful
  research outputs within existing 0-SEK priorities. Existing eight-symbol daily memory and the
  narrow historical AAPL/Qwen path are evidence baselines, not a new owner-selected release scope.
  No data candidate is selected by this overview. Insufficient history may yield an honest result
  but cannot satisfy a promised long-horizon or prospective capability.
- **Portfolio implementation details:** Snowball functionality and the optional offensive short-term
  mandate are now owner-approved (SB1–SB12, PM1–PM3 above). Remaining design details include
  accounting currency, configurable risk/return values, sizing/exit assumptions and metrics.
  Intraday strategies require appropriate data/fill realism; daily bars cannot prove it.
- **Learning scope and evidence labels:** useful finite local iteration versus a broader recurring
  loop, eligible cohorts and permitted history must match the existing learning contract. Internal
  research can ship with honest limitations; independent prospective verification is a different
  claim. General adaptive science and strategy promotion are not supplied by more model calls.
- **Later execution:** broker/account/instrument choice, actual capital/loss limits and legal/tax/
  operating details remain future owner decisions under BB-060–068. They do not block developing
  research, Snowball or simulation without those capabilities.

Validation of this documentation is local link/fragment checking, the repository documentation
validator and git diff/scope inspection. Application tests, provider qualification, runtime checks,
the legacy outcome audit and the then-parallel worktree were **not rerun or certified by the original
2026-11-29 consolidation**. The continuation below separately records its local verification.
No backlog item is closed, no owner UX approval is recorded, and no application deployment is performed by this planning change.

<a id="daily-overview-bounded-release-20261130"></a>

### Daily research overview — bounded continuation, 2026-11-30

**Integrated by [PR134](https://github.com/T-bear/BigBrain/pull/134) at `edcfc23a2f4b9f3316a85b201a2ae6ea4e85ff73`.**
GitHub PR metadata confirms merge on 2026-11-30. The local-only wording in the original
verification record below describes the pre-publication checkpoint; it is not current integration
status. Deployment and owner UX acceptance are not established by that merge. Original baseline
`7c063f727f4f73cfc4585fa7c2b8d2024b3b4b4c`, tree
`eb42f06ecb05dcdb8927301ec38523545b92e4f6`, clean starting branch
`checkpoint/finance-research-overview-20261130`. The owner authorized phases 1–2 for this
bounded release and the first concrete UI gap. Whole-product phases and SB1–SB12/PM1–PM3 remain
unchanged. Phase 1's bounded scope and phase 2's reuse design are recorded below; this does not
complete phases 3–10 or the full research-overview release criteria.

**Phase 1 — reversible engineering defaults, not newly approved product choices.** Use the
existing `EodhdCatalog.Watchlist` and safe-default watchlist: **SPY, QQQ, IWM, AAPL, MSFT, JPM,
XOM, JNJ**, with their existing canonical IDs/MICs. The UI renders the returned watchlist rather
than adding or hardcoding symbols. Display daily stored observations from the existing EODHD
read path; no universe expansion, provider qualification or actual data read occurred. Coverage
is whatever dates the response reports, including absent dates; no minimum history is invented.
The existing chart is capped at 260 returned points, not a promised one-year complete dataset.
This slice's output is source/product, aggregate stored-date range, last acquisition time,
reported gaps and each configured instrument's presence, observation time, data class and
reported freshness/session/quality. It creates no new hypothesis, forecast horizon, benchmark,
return target or metric. Existing result-specific strategy/horizon/cost/benchmark values retain
their own identities. Missing coverage or evaluation may legitimately yield no useful result.
R1–R4/R16/R18 inform this slice; other R rows remain in the matrix above. Snowball, PM mandates,
PAPER and execution are deferred from this slice without changing any approved requirement.

**Phase 2 — existing path inventory and design.** All paths below are source inspection,
not runtime evidence. API paths are relative to `/api/v1/modules/finance`.

| Existing surface | Contract and reuse / exact limitation |
| --- | --- |
| Daily universe and stored observations | [EodhdCatalog and EodhdMarketMemory.Snapshot](../../../src/BigBrain.Api/Finance/EodhdFinanceMarketData.cs), [typed observation contract](../../../src/BigBrain.Modules/Finance/MarketObservationReadModel.cs), `GET /observation`. Returns all eight configured instruments, including null prices. Stored-date min/max covers the whole memory, not every instrument; histories are capped at 260 and may combine latest observations from multiple revisions. `activeRevisionId` is not a complete manifest. The EOD reader currently emits Delayed for every nonempty instrument, zero gap/correction counts and no chart gap markers; these cannot certify market freshness or completeness. |
| Provider-neutral quality foundation | [AcquisitionJournalEntry.SummarizeQuality](../../../src/BigBrain.Modules/Finance/HistoricalDataAcquisition.cs), merged PR133: per-code finding/distinct-identity counts for that acquisition only. No existing typed link from that journal summary to the daily EOD snapshot was found. Empty summaries and unchanged zero counters do not prove absence of gaps. |
| Features and historical results | [FinanceEndpoints](../../../src/BigBrain.Api/Finance/FinanceEndpoints.cs): `GET /features`, `/backtests`, `/backtests/{runId}`, `/robustness` and detail. Feature and backtest stores retain revision/version/cost/benchmark evidence; the UI reads these lazily under “Detaljer & forskning”. No combined hypothesis-to-result journey is added here. |
| Other dataset evidence | `GET /datasets`, `/research/datasets`, `/research/campaigns` and campaign detail expose separate intake/eligibility/campaign evidence. [FinanceResearchDatasets](../../../src/BigBrain.Api/Finance/FinanceResearchDatasets.cs) owns its read model. WIKI's five-equity 2014–2016 snapshot, owner datasets and macro/FX context remain distinct; they do not fill the eight-symbol daily universe by stitching. |
| Research and outcomes | `GET /overview`, `/shadow/predictions`, `/shadow/scorecard`, `/research/autonomous` and run/experiment detail expose existing signals, pending/evaluated/invalidated outcomes and retained experiment results. [FinanceOverview](../../../src/BigBrain.Api/Finance/FinanceOverview.cs) aggregates outcomes, not independent audit eligibility. Existing finite/historical local-model histories are not a new unified overview contract; no model is invoked. Legacy outcome-audit limitations above remain. |
| UI / cache / failure recovery | [FinanceObservation](../../../src/BigBrain.Web/src/finance/FinanceObservation.tsx), [observation hook](../../../src/BigBrain.Web/src/finance/useFinanceObservation.ts), [bounded cache](../../../src/BigBrain.Web/src/finance/financeSnapshotCache.ts) and [TypeScript contracts](../../../src/BigBrain.Web/src/types.ts). Initial observation, cached stale status and retry already exist. Secondary summaries are separate reads; detailed datasets/features/backtests remain lazy. The new panel consumes the same snapshot and stale flag, adding no request, cache format, authority or storage. |

Boundary: Finance-owned stored evidence → existing typed reader → versioned GET → Web/cache.
Historical replay and prospective SHADOW remain separate RESEARCH evidence; neither represents
PAPER cash/positions or LIVE capital. Portfolio-specific risk, accounting and performance remain
future independent mandate state; compatible data may be shared. No model/UI route to keys,
orders or policy mutation is introduced. No service, dependency, migration or new API is needed
for this first visible gap. The shared semantic panel/list styles retain mobile wrapping and
text status; visual/iPhone/PWA acceptance has not been performed.

**Gap map against the six release criteria above:**

| Criterion | Before / delivered locally / still required |
| --- | --- |
| 1 — universe, source, coverage, gaps, freshness | The engineering universe and daily horizon are now explicit. Source/range/missing instruments were hidden in technical details; now visible on the main screen with honest gap/freshness limitations. Exact per-instrument revision manifests, expected-session coverage and time-aware freshness remain open ([BB-165](../../BACKLOG.md#bb-165--daily-research-overview-evidence-specificity)). PR133 receives bounded integration credit only; no longer-history claim. |
| 2 — one hypothesis through evaluation and history | Existing run/experiment detail and retained learning evidence are reusable. This patch does not connect a selected hypothesis to immutable evaluation/history in one readable journey; no new useful-real-research claim. Synthetic data is explicitly labeled, and missing observations stay visible. |
| 3 — separate historical/prospective outcomes | Existing separate surfaces remain. Full eligible-cohort/audit-status linkage and readable pending/evaluated/invalidated result lineage still require work. Existing aggregate maturity/accuracy is not newly certified; legacy audit is not read and NOT_VERIFIED/RealProspectiveAdmission=false are unchanged. |
| 4 — readable summaries/details/failures | New source/coverage panel reuses observation cache/retry; available instruments cannot hide missing ones. Result-specific source/strategy/version/cost/risk/sample-sufficiency and failure explanations still need the selected hypothesis journey. No secondary-summary refresh redesign is included. |
| 5 — release tests and acceptance | Focused synthetic UI/cache and acquisition/EOD persistence tests pass below. These are component/regression evidence, not the full selected-source → result → reopen → UI test. Normal CI, integrated release test and manual mobile/PWA acceptance remain pending. |
| 6 — target-environment release | NOT RUN. Existing PR130 MANUAL_REVIEW_REQUIRED / missing deployment evidence remains. No deployment PASS, runtime inspection or acceptance is claimed. |

**Verification, 2026-11-30 (local working-tree delta):**

- PASS: frontend `vitest run src/finance/FinanceObservation.test.tsx src/finance/financeSnapshotCache.test.ts --maxWorkers=1`, **51/51**, two files. Five new cases cover empty/partial/empty-universe states and preserve explicit stale warnings without certifying CURRENT EOD; existing cached-failure/retry cases assert the panel remains visible and returns to loaded state.
- PASS: `npm run build` (TypeScript + Vite). Dependencies restored offline from the existing npm cache with install scripts disabled; no new package or lockfile change.
- PASS: API test-project Release build, **0 warnings / 0 errors**, offline NuGet cache only. Existing `FinanceHistoricalDataAcquisitionTests` + `FinanceEodhdIntegrationTests`, **30/30, 0 skipped**, run with `dotnet BigBrain.Api.Tests.dll -noLogo -failSkips -class BigBrain.Api.Tests.FinanceHistoricalDataAcquisitionTests -class BigBrain.Api.Tests.FinanceEodhdIntegrationTests`. This covers PR133's per-code summary and synthetic EOD reopen/replay/source semantics; backend source is unchanged.
- Tests/build of Web ran in an unprivileged `bwrap` sandbox; backend tests received only compiled assemblies/runtime metadata. Empty environment, dropped capabilities, isolated temporary files, no host home/production data/keys or admin interfaces; seccomp denied socket/connect and a negative socket probe passed. Network-namespace setup was unavailable, so the runner used `--share-net` with socket denial. An initial verification-runner attempt failed before tests because its seccomp file descriptor was not rewound; corrected runner completed the results above. No unsafe fallback, external request, order, capital access or model invocation.
- PASS: changed TSX files pass Prettier; repository documentation checks pass (298 Markdown files, 60 unique BB IDs). Initial direct validator PASS; final direct invocation was blocked by `spawnSync git EPERM`, so the same checks were run from a temporary copy replacing only Git-list acquisition with separately captured output of the identical command; all added relative links/fragments and `git diff --check` pass. All 15 SB1–SB12/PM1–PM3 rows are byte-identical to baseline. A broader fragment check found the pre-existing `finance-freeze-20261016.md#a-aktuellt-läge` link unresolved; it is unchanged and not reported as passing. CI/remote freshness, visual/mobile acceptance and deployment are **NOT RUN / unverified**, not PASS. No H2/H5 or issue57 work.

**Remaining data dependency:** criterion 1 still needs per-instrument source revisions, explicit
known/unknown gap coverage and truthful freshness (BB-165 / BB-045). The continuation below
uses native result identities for criteria 2–4 without claiming that daily coverage resolves them.
Full BB-045/082 and the whole-product waterfall remain open; no automatic work loop or real-data
access follows.

<a id="analysis-results-bounded-release-20261130"></a>

### Visible analysis and retained strategy evaluation — 2026-11-30

**Integrated by PR135 at `2c6a9a6c2730cda7556478e766759fc680ad1e82`.**
The following local verification record describes the pre-publication checkpoint. Current
[merge/system-test evidence](#research-overview-system-verification-20261130) does not establish deployment.
Clean starting HEAD and local origin/main: `edcfc23a2f4b9f3316a85b201a2ae6ea4e85ff73`, tree
`112b1c56999a92546fd84f6fca068bb70620d745`; branch
`checkpoint/finance-research-results-20261130`. GitHub read-only inspection confirmed PR134's
merge SHA and main at that commit. No new remote candidate exists. PR134's coverage panel is
reused unchanged. All SB1–SB12 and PM1–PM3 rows remain verbatim; no whole-product phase closes.

**Inventory and chosen reuse (source inspection, not a production read):**

| Native contract | Bounded UI use and boundary |
| --- | --- |
| `GET /backtests` and `/backtests/{runId}` | Existing typed catalog and detail contain run/checksum, strategy/version, dates, cost model, net/benchmark/excess return, drawdown, trades, limitations and source revisions. The new view selects an exact run and checks detail ID + checksum before displaying its catalog metrics. No strategy-name association with hypothesis or robustness results. This catalog does not assess sample sufficiency or name the benchmark. |
| `GET /research/autonomous` and `/research/autonomous/experiments?hypothesis=…&offset=…&limit=25` | Existing hypothesis ID selects its own retained attempts, including rejected/inconclusive records; bounded paging exposes older history. TypeScript adds the already-present hypothesis version and typed experiment projection. Hypothesis IDs in the returned page must match the selection. Family/strategy similarity never supplies membership. |
| `GET /robustness` and `/robustness/{evaluationId}` | An experiment's explicit `robustnessEvaluationId` selects the catalog identity, then lazy native detail. ID/checksum, market/feature revisions and strategy/version must agree. Display historical test-part net result, named benchmark, drawdown, actual train/test session counts, native minimum thresholds, verdict/reasons and limitations. Selection-governance/holdout and cost sensitivity remain in disclosure; the primary test split is not relabeled final holdout. |
| `GET /research/autonomous/runs/{runId}` | Only stored `runId`/`runIds` links are offered. On selection, detail must match the run ID and contain the exact experiment. Show retained failed/interrupted/recovered status and reason. Missing legacy run/attempt metadata stays missing. This is existing deterministic research history, not a new local-model learning loop or evidence that weights/strategy authority changed. |
| `GET /shadow/scorecard` | Existing typed predictions provide exact source/strategy/version/cutoff and pending/evaluated/invalidated/insufficient/missed-window states. Show the bounded 50-row window separately from historical evidence. The prediction-detail endpoint adds no outcome or audit fields, so another request would not improve this journey. No per-result net-cost return or audit eligibility is inferred from aggregate overview figures. |
| Retained local-model learning ledger and historical/finite sessions | Inspected existing ownership and route inventory; no unified typed Web read route links these stores to the selected autonomous hypothesis. No storage read, new endpoint, model invocation or artificial join is added. General learned-history integration remains open under R10 and BB-166. |

**What the owner sees:** immediately below “Källa och datatäckning”, **Analysresultat** offers
“Historiska strategier”, “Hypoteser och bevarad utvärdering” and “Prospektiv uppföljning”.
Choose a strategy run, or choose a hypothesis and retained experiment, to read that native result.
Losses, zero/missing benchmarks, insufficient samples, failures and absent results remain visible.
Technical IDs/checksums/source revisions and run recovery detail are behind disclosures. Existing
BBSelect/BBButton, Finance grids, semantic text status, mobile wrapping and 44px disclosure targets
are reused. This is local implementation, not recorded owner iPhone/PWA acceptance.

**Evidence and access boundaries:** results remain historical simulations even when based on
market data. These result contracts lack an explicit per-record fixture/real classification; the
view says it is unknown and never borrows the observation panel's classification or parses IDs
as evidence. The prospective contract lacks per-record audit status and net-cost/benchmark
outcomes; evaluated is not verified prospective, and legacy records remain unaudited here.
NOT_VERIFIED/RealProspectiveAdmission=false and the existing legacy audit gap are unchanged.
The new component makes only existing versioned GETs through the existing access-header/no-store
transport. Reads begin on selection; superseded requests abort, mismatched identities fail closed,
and retry retains a previous same-selection response with an explicit stale warning. No new
persistent cache, service, dependency, storage, migration, API implementation or authority.
Observation cache/retry is unchanged; a stale observation does not silently classify result freshness.
No production data, keys, accounts, orders, capital, admin interface, model, H2/H5 or issue57 access.

**Verification (2026-11-30, local final source):**

- PASS: `vitest run src/finance/FinanceAnalysisResults.test.tsx src/finance/FinanceObservation.test.tsx src/finance/financeSnapshotCache.test.ts --maxWorkers=1`, **73/73** across three files. **22 new cases** cover lazy selection, negative/zero net/benchmark values, empty/failed/retry/stale reads, cancellation/late completions, wrong run/checksum/hypothesis/evaluation/source/strategy identities, retained failed runs and missing legacy metadata, bounded paging, all five prospective states, unknown data class and read-only encoded API paths. Existing coverage/cache tests remain green; the main-screen integration asserts the new entry is visible before technical details.
- PASS: Web `npm run build` (TypeScript + Vite); Prettier check of all eight changed/new TS/TSX files. Four CSS layout rules reuse existing tokens and responsive Finance grids. No browser/iPhone/PWA visual check was run.
- PASS: API test-project Release build, **0 warnings / 0 errors**, existing offline NuGet cache only. Existing `FinanceAutonomousResearchTests`, `FinanceBacktestPersistenceTests`, `FinanceRobustnessEvaluationTests` and `FinanceShadowOutcomeCausalityTests`: **77/77, zero skipped**, via `dotnet tests/BigBrain.Api.Tests/bin/Release/net10.0/BigBrain.Api.Tests.dll -noLogo -failSkips` with those four `-class BigBrain.Api.Tests.…` filters. These exercise synthetic retained attempts/reopen/recovery, immutable backtest persistence, deterministic insufficiency/cost controls and causal outcome rejection; no backend source changed.
- Tests/build ran in unprivileged bubblewrap with empty environment, dropped capabilities, isolated temporary files, staged repository source and offline dependency caches only. No host home, production data/keys or admin sockets; socket/connect denied by seccomp, with a successful negative socket probe. Network namespace isolation was unavailable; `--share-net` did not permit sockets. Initial backend restore attempts were interrupted/timed out before tests; final sandbox with synthetic user/group/NSS metadata and serial build settings completed the build and tests above. Isolation was not relaxed. npm restoration was offline with install scripts disabled; no dependency/lockfile change.
- PASS: documentation validation (**298 Markdown files, 61 unique BB IDs**), unchanged 15 approved SB/PM rows and unchanged coverage-component text, and `git diff --check`. The direct documentation validator hit `spawnSync git EPERM`; the identical checks passed in a temporary validator copy substituting only separately captured output of the same `git ls-files --cached --others --exclude-standard` command. No repository validator modification. CI, browser/release end-to-end, manual mobile/PWA acceptance and deployment are **NOT RUN**.

**Release gaps:** criterion 2 now has a bounded native hypothesis → experiment → evaluation →
retained-run journey; it does not establish useful real-data/local-model learning. Criterion 4's
selected-result readability and failure handling are implemented locally. Criteria 1/3 retain
BB-165 coverage gaps and [BB-166](../../BACKLOG.md#bb-166--selected-result-evidence-contract-gaps)
per-result data-class/provider-product/audit/net-outcome gaps. Criterion 5 still lacks a complete
source → result → reopen → browser release test, current CI and manual mobile/PWA evidence;
synthetic component tests are not those claims. Criterion 6 is NOT RUN: PR130 deployment evidence
remains MANUAL_REVIEW_REQUIRED, PR134 integration does not prove deployment, and this slice has
no push/merge/deployment authority. No new approval round is introduced. Portfolio/Snowball,
source qualification, longer history and independently verified prospective breadth remain open.

<a id="learning-overview-bounded-release-20261130"></a>

### Retained learning and combined overview — 2026-11-30

**Integrated by [PR136](https://github.com/T-bear/BigBrain/pull/136) at `9e58143509b328f0dcf9db501144dfdf8cc1cd5c`.**
The following local verification record describes the pre-publication checkpoint; its uncommitted
and CI-pending statements are historical. See the [current system-test attempt](#research-overview-system-verification-20261130).
Resumed the existing dirty `checkpoint/finance-learning-overview-20261130` worktree without
resetting or replacing its code/tests. Local HEAD and `origin/main` both resolve to
`2c6a9a6c2730cda7556478e766759fc680ad1e82`, tree `7aa0c0bfb268d4e1b9d31676df18bb39ccfbeb0e`.
The owner reports parent PR135 merged with identical parent tree and six green PR checks;
those checks are parent evidence, not CI for this uncommitted delta. Remote was not reread here.
This supersedes the preceding section's pre-publication status for the parent only.
All SB1–SB12/PM1–PM3 rows are preserved verbatim. Data coverage and analysis panels remain intact.

**Implementation and reviewed boundary:**

- [Native projection](../../../src/BigBrain.Api/Finance/FinanceLearningOverview.cs) and
  `GET /api/v1/modules/finance/research/learning` read the existing learning ledger and finite,
  recurring or historical program in one read-only SQLite transaction. Existing native readers
  verify frozen inputs, history, evaluation checksums/plans and underlying runs. No schema,
  migration, writes, grants, model calls or preview of a future attempt is introduced.
- The owner projection exposes retained events, proposals, failure/unknown/duplicate states.
  Finite-session status explicitly means its latest attempt, not completion of the whole session.
  It also exposes exact evaluation ID/checksum, native verdict/limitations, fixed validation-reference excess
  return and sample counts. Plan ID/version, market revisions, feature revision, strategy/version,
  universe and date bounds identify the source; input/projection versions and input/history/response
  checksums identify each attempt. Recurring/historical plan references can be derived evidence/feature
  checksums, not canonical revision rows. These are plan-native identities, not a newly verified provider
  manifest or a join to today's coverage/autonomous hypothesis. Full plans, bars, features,
  authorization/owner decisions, reasoner identity, receipt lists and runtime audit are omitted.
- Only history stored in an attempt's actual input appears as prior evidence. A reserved input
  without response does not establish receipt by a model. A retained response does not prove
  causal use, improved strategy quality or trained weights. Fixture classification comes from
  native contracts/flags; actual model invocation remains unknown where the read contract cannot
  prove it. One-shot historical research does not imply subsequent reuse. The original ledger and
  finite session may reference the same result; the UI explicitly disclaims independent evidence.
- [Lärande och utvärdering](../../../src/BigBrain.Web/src/finance/FinanceLearning.tsx) follows
  Analysresultat, loads only on request, selects session then attempt, preserves negative/zero/missing
  evidence and offers retry with an explicit stale warning. Proposal rationale is untrusted text,
  not a conclusion or executable markup. Existing Finance bearer guard and `no-store` apply;
  POST is unsupported. Invalid retained evidence returns a sanitized 503 Problem Details response.
  Prospective audit status and NOT_VERIFIED/RealProspectiveAdmission=false are unchanged.

**Verification of this local source, 2026-11-30:**

- PASS: **86/86 frontend tests** across `FinanceLearning.test.tsx`, `FinanceObservation.test.tsx`,
  `FinanceAnalysisResults.test.tsx` and `financeSnapshotCache.test.ts`, via
  `npm test -- src/finance/FinanceLearning.test.tsx src/finance/FinanceObservation.test.tsx src/finance/FinanceAnalysisResults.test.tsx src/finance/financeSnapshotCache.test.ts --maxWorkers=1`.
  Twelve learning cases cover history, negative/zero/missing results, fixture/model uncertainty,
  cancellation, stale/retry, source identity, text escaping and GET transport. The combined
  component case exercises coverage + selected analysis + later learning attempt, failed refresh
  and remount, without crossing evidence between panels. Its initial test-only API spy typo was
  corrected before this passing run; no production behavior was changed to satisfy the test.
  After final source-reference/status wording, the 61 learning/observation tests and Web build were
  rerun; the unchanged 25 analysis/cache cases retain their passing evidence.
- PASS: **211/211 backend tests, 0 failed/skipped/not run**, using the API test assembly's
  `-noLogo -failSkips` and `-class BigBrain.Api.Tests.…` filters for `FinanceLearningOverviewTests`,
  `FinanceLearningLedgerTests`, `FiniteResearchSessionTests`, `FinanceRecurringResearchTests`,
  `FinanceHistoricalResearchTests`, `FinanceAutonomousResearchTests`, `FinanceBacktestPersistenceTests`,
  `FinanceRobustnessEvaluationTests`, `FinanceShadowOutcomeCausalityTests`.
  The new integrated API case reuses synthetic scope/database/fake reply harnesses: source plan →
  deterministic evaluation → persistence/reopen → actual prior history received by a fake delegate →
  authenticated learning/result/observation/autonomous GETs with exact IDs/checksums. Reads leave
  database bytes unchanged, create no autonomous results/coverage and invoke no reasoner; corrupt
  native evaluation fails closed. Native finite/recurring/historical tests also assert projection lineage.
- PASS: Web `npm run build`; API test-project `dotnet build … -c Release --no-restore -m:1
  -p:UseSharedCompilation=false -nodeReuse:false`, **0 warnings/errors**. Prettier checks all eight
  changed/new TS/TSX files. C# `dotnet format whitespace . --folder --verify-no-changes --include …`
  passes for all six changed/new C# files. Full project `dotnet format --verify-no-changes` was
  **environment-blocked** because its build host requires a socket; this is not a full-format PASS.
- Tests/build/format ran in unprivileged bubblewrap with cleared environment, dropped capabilities,
  staged source/offline dependency caches, private temporary files and no host home/data/keys/admin
  sockets. Socket/connect seccomp denial was confirmed with a negative probe. No real model,
  external account, production data, order, capital, broker key, admin interface, H2/H5 or issue57
  operation occurred. No dependency added.
- PASS: documentation validation, **298 Markdown files / 61 unique backlog IDs**, using the identical
  validator in a temporary copy with only Git-list acquisition replaced by separately captured
  `git ls-files --cached --others --exclude-standard` output; direct execution hit `spawnSync git EPERM`.
  All 15 SB/PM rows are byte-identical to HEAD. Observation/coverage code is unchanged except the
  learning import/insertion, and analysis code except shared display-helper exports. `git diff --check`
  passes. Candidate CI, browser/release E2E, runtime and manual owner acceptance are **NOT RUN**.

**Remaining concrete release gaps:** the API integration test and jsdom component test are separate
layers; neither is a browser/release end-to-end test against a built API/Web deployment. Criterion 5
still needs that combined browser journey, relevant candidate CI and manual mobile/PWA verification.
Criterion 6 (target release/runtime evidence) remains NOT RUN; no deployment is authorized here.
R10/criterion 2 gains native retained learning visibility, not proof of useful real-model learning,
causal improvement or an autonomous-hypothesis linkage. [BB-165](../../BACKLOG.md#bb-165--daily-research-overview-evidence-specificity)
coverage/freshness gaps and [BB-166](../../BACKLOG.md#bb-166--selected-result-evidence-contract-gaps)
provider/data-class and per-outcome audit/net-cost gaps remain. Longer history/source qualification,
independent prospective evidence, portfolio mandates and Snowball remain open. No whole-product
phase, backlog item or owner UX acceptance is closed, and no new administrative gate is introduced.

<a id="research-overview-system-verification-20261130"></a>

### Combined overview system verification — 2026-11-30

**PARTIAL: native API/component regression PASS; rendered browser/system milestone BLOCKED.**
No feature or application/test-source change. Clean starting branch
`checkpoint/finance-research-systemtest-20261130`, HEAD/local `origin/main`
`9e58143509b328f0dcf9db501144dfdf8cc1cd5c`. GitHub's read-only main and PR136 metadata independently
confirm that merge. Main and PR136 candidate `118076a23a99a9278913094c281033065e945664` have the
identical local Git tree `64740d997103563bda070c5c04d32041209bc9e0`.
[Candidate CI run 46475211641](https://github.com/T-bear/BigBrain/actions/runs/46475211641) has six successful jobs.
[Exact merge CI run 46478557009](https://github.com/T-bear/BigBrain/actions/runs/46478557009) has five successful
jobs (backend, frontend, documentation, secrets, Finance RESEARCH synthetic isolation); the optional
TEST candidate package job is **SKIPPED**, not a sixth main PASS. These checks predate this documentation delta.

**Executed locally against unchanged main application sources:**

| Layer | Actual result / boundary |
| --- | --- |
| Production Web | **PASS** `npm ci --offline --ignore-scripts --no-audit --no-fund`, then `npm run build` (TypeScript + Vite 8.1.5). All 143 staged Web files matched the worktree byte-for-byte. Produced `index-7_QhBUV7.js` and `index-WnZVIS61.css`; no dev-server build substituted. Build success does not prove rendering. |
| Frontend regressions | **86 PASS**, four files, zero failed: command below. Combined overview selection/remount, empty coverage, stale/cache/retry, cancellation, exact result identity/mismatch, hypothesis evaluation, prospective separation and learning prior-input/uncertainty tests run in **jsdom**, not a browser. |
| Backend Release build | **PASS**, zero warnings/errors, offline NuGet cache. Initial staging omitted required `worker.cpp`, causing MSB3030; adding the unchanged tracked build input resolved it. No application correction. |
| Native synthetic API/persistence | **241 PASS, 0 errors/failed/skipped/not run**, 67.154 seconds, eleven existing classes below. Includes source plan → native evaluation → SQLite reopen → frozen prior history received by a fake delegate → guarded real API route reads with exact evaluation/run/checksum identities; corrupt native evidence fails closed. HTTP uses `WebApplicationFactory`/in-process TestServer, not listening Kestrel. Coverage/autonomous/learning evidence stays independent. |
| PWA package inspection | **PASS, static only**: built HTML links the manifest; `display=standalone`, `start_url=/`; PNG dimensions 192×192, 512×512, maskable 512×512 and apple-touch 180×180. No install, offline navigation, Safari or physical iPhone test. |
| Genuine HTTP API + Web | **BLOCKED before startup**: a loopback socket probe returns `PermissionError: [Errno 1] Operation not permitted`; network-namespace setup also fails creating `NETLINK_ROUTE`. No listening API/Web server or full-stack request was executed. |
| Production Web in browser with fixtures | **BLOCKED before page creation**, including pipe transport; details below. No desktop/mobile navigation, rendered visibility, overflow, screenshots or browser stale/error/empty scenario reached execution. |

Exact successful test/build commands inside the staged, isolated workspaces:

```sh
# Web workspace
npm test -- src/finance/FinanceLearning.test.tsx src/finance/FinanceObservation.test.tsx src/finance/FinanceAnalysisResults.test.tsx src/finance/financeSnapshotCache.test.ts
npm run build
# Backend workspace; NuGet.Config contains only cleared package sources, with the offline package cache mounted read-only
dotnet restore tests/BigBrain.Api.Tests/BigBrain.Api.Tests.csproj --configfile NuGet.Config --disable-parallel -p:NuGetAudit=false -m:1 -nodeReuse:false
dotnet build tests/BigBrain.Api.Tests/BigBrain.Api.Tests.csproj -c Release --no-restore -m:1 -p:UseSharedCompilation=false -nodeReuse:false
dotnet tests/BigBrain.Api.Tests/bin/Release/net10.0/BigBrain.Api.Tests.dll -noLogo -failSkips \
  -class BigBrain.Api.Tests.FinanceLearningOverviewTests \
  -class BigBrain.Api.Tests.FinanceLearningLedgerTests \
  -class BigBrain.Api.Tests.FiniteResearchSessionTests \
  -class BigBrain.Api.Tests.FinanceRecurringResearchTests \
  -class BigBrain.Api.Tests.FinanceHistoricalResearchTests \
  -class BigBrain.Api.Tests.FinanceAutonomousResearchTests \
  -class BigBrain.Api.Tests.FinanceBacktestPersistenceTests \
  -class BigBrain.Api.Tests.FinanceRobustnessEvaluationTests \
  -class BigBrain.Api.Tests.FinanceShadowOutcomeCausalityTests \
  -class BigBrain.Api.Tests.FinanceHistoricalDataAcquisitionTests \
  -class BigBrain.Api.Tests.FinanceEodhdIntegrationTests
```

The existing temporary Finance verification launchers were reused with this worktree's staged
sources. Unprivileged bubblewrap, cleared environment, dropped capabilities, private temporary
filesystem and read-only offline caches exclude host home, production stores/keys and admin
sockets. Network namespace setup is unavailable here; the existing `--share-net` plus seccomp
denial of `socket`/`connect` remains in force. A negative probe confirmed non-root execution,
absent host home/Docker socket and denied socket creation. No network downloads, real model
invocation, real credentials/account/capital/orders, runtime change or historical data audit.
The existing causal regressions are synthetic; they do not perform the issue57 audit. H2/H5 untouched.

**Browser harness inspection and attempted execution:** the repository's
[Firefox BiDi loading probe](../../../scripts/measure-browser-loading.mjs) expects an existing
debugging WebSocket and app HTTP endpoint; it measures loading rather than this semantic journey.
Web package scripts contain Vitest/build, no Playwright suite. The manifest/icons above exist;
no service-worker registration was found in Web source. Local caches contain Playwright Chromium
build 1208/full and headless-shell binaries, plus Puppeteer 25.16.0 and Chrome 156.0.8078.47.
An offline temporary Puppeteer install first failed `ENOTCACHED`, then a direct cached-tarball
attempt failed `EROFS` on the read-only cache; neither downloaded anything or changed repo dependencies.
The already installed Puppeteer package was then mounted read-only and reused directly.

Both browser probes used Puppeteer `pipe:true`, `headless:true`, an ephemeral profile and
`--no-sandbox --disable-dev-shm-usage --disable-crash-reporter --disable-breakpad --no-zygote --single-process`
inside the outer bubblewrap/seccomp boundary. Full Chrome terminated at crashpad
`setsockopt: Operation not permitted`; cached headless-shell terminated at
`sandbox_host_linux.cc:41 ... shutdown: Operation not permitted`.
Both returned `TargetCloseError` before even the synthetic smoke heading could render.
No isolation boundary was relaxed to obtain a browser result. Installed binaries alone are not
browser feasibility evidence. No new unexecuted browser suite is presented as coverage.

**Remaining executable verification sequence:** use a browser-capable isolated synthetic runner
that permits browser IPC and private loopback while still excluding external network, host data,
keys and privileges; do not weaken this sandbox. Reuse the existing synthetic database/scope/fake
reply and component fixtures. Build production Web; prefer actual API + Web against only the
synthetic store. If using intercepted fixture responses, report that separately from native API
coverage. At desktop 1440×900 and mobile 390×844/320×568, exercise coverage/missing instruments,
historical run A/B identity, exact hypothesis/experiment/evaluation selection, all prospective
states and retained learning attempts 1/2. Verify visible negative/insufficient/no-useful-result,
prior-input versus causal-learning disclaimers, stale/error/empty/retry/reopen and escaped rationale;
check controls by real pointer/keyboard interaction, long IDs, visible viewport and horizontal
overflow at each state. These sizes/cases are the **pending plan**, not executed results. Physical
iPhone/PWA owner acceptance remains separate. No product phase or release criterion 5/6 is closed.

The [deployment dependency and conditional execution plan](../../operations/deployment/README.md#research-overview-release-dependency-20261130)
preserves the original PR130 journal and distinguishes missing historical evidence from current
health. BB-165/166 and all SB1–SB12/PM1–PM3 remain unchanged. No push, merge or deployment.
Documentation verification: direct `node scripts/verify-documentation.mjs` **PASS**, 298 Markdown
files / 61 unique backlog IDs; added cross-document anchors and `git diff --check` **PASS**.
All 15 SB/PM rows are byte-identical to main; the local diff changes only this roadmap and the
deployment document. No application defect was established or corrected in this blocked browser attempt.

<a id="research-overview-release-tooling-20261130"></a>

### Operational research correction — 2026-12-01

**BB-167 — implemented locally, synthetic verification below; NOT deployed or activated.**
Owner-authorized bounded development starts from clean local HEAD/origin/main
`6c2bce8f61f7b2ce4e3593a18422a5dc8961c947`, tree `3d131a7923c63ca6e1780ea6351d357c15122d4a`.
No external request was made, so remote freshness is not asserted. The owner reports authenticated
production backtests and observation GETs timing out after 15 seconds on both API and Web proxy;
learning and autonomous reads return empty evidence, scheduler is disabled and operations reports
`disabled`. The iPhone displays eight instruments with last EOD 2026-10-02 and ingestion Oct 3.
These are supplied diagnostics, not Codex production reads or proof of the latency root cause.

The deployed source is the bounded `873013d` composite plus acquisition fix and learning GET,
not all main. [Exact four-file correction and activation steps](../../operations/deployment/README.md#finance-operational-correction-20261201)
retain the current Web, access protection, learning endpoint and unrelated services. All SB1–SB12
and PM1–PM3 above remain verbatim; this correction closes no whole-product phase.

Source inspection confirms the native catalog reads every `result_json`, fully deserializes events,
fills and curves, then returns summaries. It does **not** rerun the deterministic engine on GET.
The [accepted reader assessment](../../reports/features/finance/bb-130c-backtest-reader-exit-assessment-20260908.md)
explicitly distinguishes deserialization from full corruption/child-lineage verification. This change
retains that full parsing and writer checks, adds SQL-row/JSON run-ID and checksum agreement, and
caches immutable summaries on one read-only SQLite connection. `PRAGMA data_version` invalidates
on other-connection commits, including same-count edits/deletes; failed reads never return an old
cache. Cold reads still parse all results. This is not a new scientific attestation or full hash replay.
The observation read retains complete coverage/counts, acquisition times, revision precedence and
260-point charts; an additive index and indexed latest-row lookup replace ranking every version.

Measured native reads on synthetic data (8 instruments, 260 session keys × 120 revisions = 249,600
rows; 96 engine-generated results, 84,226,070 bytes of result JSON), same Debug build/environment:

| Read | Before | Corrected |
| --- | ---: | ---: |
| Catalog, cold | 999.3 ms | 961.3 ms |
| Catalog, repeated | 786.1 ms / 342.9 MB allocated | 0.1 ms / 2,312 bytes allocated |
| Observation, cold | 626.5 ms | 60.9 ms |
| Observation, repeated | 598.6 ms | 49.7 ms |

These isolate measured costs, **not** production timings. The 15-second production timeout is not
reproduced at this scale. Larger cold catalogs, disk/lock pressure and concurrent workers remain
possible contributors; actual production volume/locks were not inspected. No timeout was increased.

The already registered `FinanceProspectiveCadenceWorker` remains the sole EOD polling owner.
The old startup acquisition class is unregistered. The correction recovers a missed window using
the latest completed US session after the existing 22:00 UTC publication window, including morning,
weekend and holiday recovery. It uses only the existing eight-symbol EODHD Free daily endpoint and
past-year range. An atomic durable reservation enforces one attempt per symbol/UTC day, a maximum
20 recorded calls/day including retries already recorded, and minimum 3.1-second spacing. There
are no transport retries: failures/429 back off to the next UTC day; interrupted reservations remain
spent for that day. A covered target is skipped. Empty, future, non-session or missing-target payloads
do not become successful acquisitions. Recovery, current account/entitlement, cancellation and
source validation precede publication; historical knowledge times remain actual acquisition times.
Provider limits here are the repository's dated Free scope, not a new external terms verification.

Acquisition → existing feature build → existing deterministic scheduler/BB-092 → retained backtests,
robustness evaluations and two experiments passes with one year of synthetic daily data and fake
transport/resource evidence. Duplicate checks/restart do not repeat the research effect. No reasoner
is composed. A shorter initial fixture hit the unchanged 50-session embargo partition requirement;
using the licensed full-year fixture completes, without relaxing that requirement. A year can still
be insufficient for the existing 126/40/40 partition minima plus two 50-session embargoes: retained
inconclusive/rejected evidence is useful output, not proof of edge. The finite/LLM learning-session
counter may remain zero after deterministic autonomous research; it is a separate evidence store.

Final local verification, 2026-12-01:

| Check | Result |
| --- | --- |
| Working-tree API/test build | **PASS**, zero warnings/errors; cached offline restore, single-node Debug build. |
| Working-tree focused regression suite | **84 PASS**, zero failures/errors/skips, 54.460 s: acquisition, persistence/cache corruption, overview scale/canonical history, EOD integration, scheduler, operations, shadow and deterministic engine. |
| Exact bounded overview composite build | **PASS**, zero warnings/errors; the deployed-base scalar shadow projection retained. |
| Composite focused regression suite | **43 PASS**, zero failures/errors/skips, 54.000 s: acquisition through deterministic results, persistence, overview scale and scheduler. |
| Composition/scope | **PASS**, 315 baseline build-context files compared, exactly four API source changes; Web unchanged. All 15 SB1–SB12/PM1–PM3 rows byte-identical to baseline; access/configuration/endpoints/Program/deployment runner and unrelated services unchanged. |
| Documentation/whitespace | **PASS**, 298 Markdown files, 62 unique backlog IDs; `git diff --check`. |

Final suites used direct xUnit execution in an unprivileged, network-isolated namespace with only
staged source, cached dependencies and synthetic temporary databases on a private memory filesystem.
The main/composite XML evidence is retained locally under
`TestResults/finance-operational-{main,composite}/scratch/tests.xml` (ignored test artifacts).
The composite scale rerun measured catalog cold 739.8 ms, repeated below 0.1 ms / 808 allocated
bytes, observation cold 48.4 ms and repeated 46.5 ms; these are a separate final run, not the paired
before/after measurements above. Initial socket restrictions, a full shared temporary filesystem and
300-second workspace-disk test timeouts produced no passing suite result; the isolated memory-backed
reruns above completed. No product timeout or correctness rule was relaxed to obtain these results.
No production data, secrets, provider traffic, models, orders, admin, runtime config, push, merge,
deployment, H2/H5 or issue57 work. Production cold/warm HTTP verification and iPhone acceptance
remain operational follow-up, not completed tests.

### Combined overview release tooling — 2026-11-30

**Implemented locally and synthetically verified; browser environment BLOCKED; not deployed.**
Owner authorizes the coherent API+Web release milestone on verified main `9e58143`. GitHub read-only
lookup confirms SHA `9e58143509b328f0dcf9db501144dfdf8cc1cd5c`, tree
`64740d997103563bda070c5c04d32041209bc9e0`. Existing system-test documentation above is preserved as
the earlier attempt. No additional feature slice, dependency, schema/startup/configuration change,
H2/H5 or issue57 work. SB1–SB12/PM1–PM3 remain verbatim and none is closed by this tooling.

- Existing deployment runner now composes the receipt-bound PR129 API baseline with the learning
  GET insertion/projection and the accepted PR108 Web baseline with exactly 13 overview Web files.
  The full composite has exactly 15 changes; unrelated main changes stay outside the release.
  Exact before/after blobs, unchanged dependency inputs, pinned build bases, provenance, image-only
  rollback and operator commands are in the [deployment contract](../../operations/deployment/README.md#research-overview-release-tooling-20261130).
- Explicit forward reconciliation keeps the original manual-review journal and all original
  artifacts immutable. Historical baseline, preservation of other services and exceptions remain
  UNKNOWN / NOT_VERIFIABLE. Independently checked **current** runtime/source/configuration is a
  separate timestamped record, explicitly bound and revalidated for a later release. No fake PASS,
  retrospective certification, implicit bypass or new administrative gate.
- **PASS:** 180 synthetic deployment tests; one explicit Docker test SKIP. Exact composed API
  Release build has zero warnings/errors and **189 native tests PASS**. Exact composed production
  Web builds and **86 existing component/cache tests PASS**. This verifies the bounded composition,
  not just the newer main application. Native API HTTP is in-process; jsdom is not a browser.
- [Standalone browser launcher](../../../scripts/test-finance-overview-browser.py) builds the same
  composition and serves synthetic fixtures only in a private filesystem/network namespace.
  Offline binaries/harness inspected; fixture parser and syntax checked. Actual launcher exits 2:
  **BLOCKED before browser startup** because the namespace/loopback boundary is unavailable here.
  Desktop/mobile cases, screenshots and overflow assertions remain prepared, not passed. The
  deployment contract gives a reproducible parent invocation; no weaker sandbox fallback.

Remaining sequence is concrete: execute the browser fixture journey in the suitable isolated parent
environment; run normal candidate CI; under separate operational authority gather existing read-only
metadata/artifacts and explicitly record forward reconciliation; preflight the accepted tooling
revision; perform separately authorized API+Web release with deferred backup/schema/two-start checks;
verify resulting runtime and obtain physical iPhone/PWA acceptance. Current production metadata,
receipts/data/secrets, real model invocation, keys/capital/accounts/orders were not accessed here.
No push, merge, runtime mutation or owner UX acceptance. Product criteria 5/6 remain open for the
unexecuted layers; prior BB-165/166 and scientific/portfolio/Snowball gaps remain unchanged.

## BB-082 / BB-045 owner-prioritized follow-up — 2026-11-29

BB-082 P1 remains open. A [bounded source check](market-data-provider-selection.md#bb-082-bounded-follow-up--2026-11-29)
identifies Alpaca Basic historical bars as a documented zero-cost API path and reuses the
received support evidence. Outstanding lifecycle/product terms, current SIP applicability
and unmeasured access/coverage prevent acquisition qualification; no new provider is enabled.
The authorized fallback advances BB-045 P2 with local per-code acquisition quality summaries
beyond PR129's delivered gap-journal delta. [Backlog status and verification](../../BACKLOG.md#bb-045--bb-073--öppna-fullständiga-data--och-forward-evidenskrav)
separate the dated local verification, reported source delivery and unresolved historical deployment checks.
The bounded delta subsequently merged through PR133 at `7c063f7`; its pre-publication test record
is historical evidence, not a claim that the integrated delta remains pending.
Full BB-045/082 requirements remain open.

## Preserved delivery and decision history

All dated sections below retain their original evidence and links. Their “current”, “next”,
authorization and completion language applies to their named slice/date. Use the overview above,
current policy and the linked source-specific evidence for present product planning.

## BB-132D observation substrate — 2026-10-02

Current bounded checkpoint implements provider-independent immutable receipts and deterministic
knowledge-cutoff replay in existing Finance persistence. It stops before prospective/shadow evaluation.
Twelve Data is the planned first free US source, not a domain dependency; fixture-tested transport does
not grant live retention rights. [Canonical contract](../../modules/finance.md#bb-132d-market-observation-contract--review-2026-10-02)
and [evidence](../../reports/features/finance/bb-132d-market-observation-foundation-20261002.md).
No new inference or refund of A/B/C grants. BB-132E NOT STARTED / NOT AUTHORIZED.


## BB-132C real finite research sequence — 2026-10-02

**ACCEPTED / MERGED / CI VERIFIED.** The two
owner-authorized compatibility corrections compose the runtime deadline with bounded cleanup and
describe only the existing supplied Finance history. No parser/admission/grammar, projected history,
scientific grant, model parameters or isolation change.
The single real C session completed: Qwen N → Admitted → one deterministic evaluation → native
persistence → reopen → sanctioned history → real Qwen N+1 → BudgetExceeded. Exactly2 invocations,
1 evaluator start,3 trials,36 underlying runs; zero second evaluation. Both owned workers exited0;
no timeout/OOM/retry/refund. The real allowance is consumed; NO further inference is authorized.
Model-free gates before inference: API920 PASS/8 controlled-model SKIP, Sentinel32 PASS; focused255
PASS/1 SKIP; Release build/format/docs/secrets PASS. Post-session API920/8 SKIP and Sentinel32
PASS again; exact commands and sanitized real evidence are in the checkpoint report below. Earlier dated compatibility-stop statements are historical.
Finance RESEARCH / 0 SEK / NONE. No deployment, trading, cloud, scheduler, public endpoint or BB-132D.
Owner approved exact candidate `78517da41e8d4e7642029daebde544a951da092d`; unchanged merge `2ff64718b561c9520ab1d3568649f10ec7f70596`.
Merge CI[36954159147](https://github.com/T-bear/BigBrain/actions/runs/36954159147) passed backend, frontend,
documentation and secrets, including both formatter steps. Exact identities and final-main CI
resolution are in the checkpoint report. No new inference during publication.
Next: STOP for independent post-merge review. BB-132D NOT STARTED / NOT AUTHORIZED.

## BB-132C — local-session compatibility review, 2026-10-01

**REVIEW CHECKPOINT / INCOMPLETE / NOT A MERGE CANDIDATE.** C is now authorized from fetched
main `cab482c49d2187a3f39c13528a5fb88d899f6b8f`; prior dated C-not-authorized entries are history.
[Exact baseline/tree, model-free integration evidence and remaining decision](../../reports/features/finance/bb-132c-local-sequence-compatibility-20261001.md).
Existing finite session can bind IResearchReasoner/LocalReasonerRuntime directly without a second
orchestration path. Model-free proof connects owned BRF1 child, N evaluation/native persistence,
reopen, N+1 bounded history and no second evaluation. Production implementation remains unchanged.

Compatibility stop before inference: B's fixed30s parent deadline overrides A's controlled180s
runtime; A's historical successful reply took50.458s. Native prompt still unconditionally asserts
empty history, contradicting evaluated N+1's existing projection. No performance prediction or
pre-existing science defect claimed. No deadline/prompt/history/parser fix made without review.
Next: review narrowly scoped deadline/prompt compatibility before consuming the conditional real
session. Real session NOT CREATED; real invocations0/2; A grants/journals untouched.
Verification results are maintained in the report. Finance **RESEARCH / 0 SEK / NONE**.
No inference/model/provider/cloud/GPU, trading/broker/orders/capital/deployment or BB-132D.


## BB-132B — finite model-free research session, 2026-10-01

**ACCEPTED / MERGED / CI VERIFIED.**
Baseline `2caf2eb898acaafa759c6287d02442a90bb666db`; same branch `bb-132b/persistent-research-loop`.
The owner/architect resolved the first review's intentional v1 boundary: a separate explicitly
created finite grant permits two reasoner invocations and at most one evaluation (N only),
three trials/64 underlying calls, concurrency one and no retries/refunds.
[Ownership, exact publication identity, projection policy and evidence](../../reports/features/finance/bb-132b-research-loop-boundary-20261001.md).

Finance migration95 adds an empty session table in the existing database; it does not seed a grant
or convert old v1 state. Explicit creation requires an uninitialized v1 scientific slot. Existing
enrolled/spent v1 rows cannot acquire this grant. First invocation reservations commit together;
existing admission/evaluator/result stores and scientific ledger remain authoritative.
N+1 receives only a versioned, bounded reference-validation outcome and sanitized operational
history. Protected holdout/selection/classifications/IDs are excluded. A second proposal fails
BudgetExceeded; NoUsefulProposal is normal. Failure/uncertainty never refunds or permits retry.
Focused model-free B/C/E/F/B-session suite: **227 PASS**. Full API906 PASS/7 model skips;
Sentinel32 PASS; restore/Release build/format/docs/scope/secrets PASS. No model was invoked.

This is an internal synthetic, finite API: no runtime registration/public endpoint, daemon or
real-model integration. General adaptive history/overlap, real-market eligibility and runtime
validation remain future work. No Qwen, tuning/download/cloud/GPU/provider/trading/deployment/BB-132C.
Finance **RESEARCH / 0 SEK / NONE**. Earlier A-era B-not-authorized statements are dated history;
this authorization is model-free only and does not revive consumed inference allowances.

Owner explicitly approved independently reviewed candidate `8df4541fdcd300b0d334d519c221e4189dd32084`.
Merged unchanged as `b2da9e7ee46b2722fc9f696fbdfe9097afa0caab`; candidate/merge tree identical.
[Accepted identities and merge CI36918069527](../../reports/features/finance/bb-132b-research-loop-boundary-20261001.md#accepted-publication--2026-10-01):
backend restore/format/Release build/tests, frontend install/format/tests/build, documentation and
Gitleaks jobs/actual steps SUCCESS. Final docs reconciliation is verified by its own exact-SHA CI;
its identity is resolved in the report. No implementation or model invocation during publication.
**BB-132C NOT STARTED / NOT AUTHORIZED.** Next: STOP for independent post-merge review/planning.

## BB-132A accepted state — 2026-10-01

**ACCEPTED / MERGED / CI VERIFIED** after independent review and explicit owner approval of
`960a12ddb04349fd54b5b90a550b9e1e4be9419c`. Unchanged merge
`4c0e451cc3af0de23ddbf5edd6336e9cc7589f37`; all four merge-CI jobs/steps SUCCESS.
[Exact publication identities and evidence](../../reports/features/finance/bb-132a-local-model-preflight-20260929.md#accepted-publication--2026-10-01).
The bounded synthetic Qwen3-1.7B proposal path is accepted; Finance retains strict admission and
scientific/risk authority. No inference during publication. Production auth/audit integration,
recurring research, prospective validation, real-market rights and deployment remain future gates.
Finance **RESEARCH / 0 SEK / NONE**. **BB-132B NOT STARTED / NOT AUTHORIZED**; no further model
invocation, cloud fallback, PAPER/LIVE/AUTO, broker/orders/capital or deployment is authorized.
The dated product/review sequence below is history, not an active continuation instruction.

## BB-132A product direction — 2026-09-29

The [owner Finance product roadmap](../../../ROADMAP.md) now prioritizes a local language-model researcher,
then persistent iteration, prospective validation, two future PAPER portfolio concepts and unattended
operation. Only A is authorized. The permanent research-freedom principle permits hypothesis
creativity, never model-created execution/code/policy. Zero justified trades is valid.
[BB-132A acceptance evidence](../../reports/features/finance/bb-132a-local-model-preflight-20260929.md)
records preserved4B timeouts and initial1.7B WorkerFailed. Bounded diagnosis reproduced512-token
exhaustion; one corrected1.7B run delivered a complete reply in30.2s, rejected as InvalidReply by the
existing Finance parser. No accepted proposal or engine call. Current state is a REVIEW CHECKPOINT,
not a Merge Candidate. Next bounded scope: sanitized rejection diagnostics; at most one further1.7B
acceptance is conditional on identifying/correcting an in-scope cause. No automatic retry, refund,
weakened control, cloud, deployment or trading authority. Stop after publication for independent review.
RC02 adds only sanitized existing-reason propagation. The old reply/reason is absent, so historical
causality remains unknown. No new invocation or corrected acceptance; the conditional grant is unused.
Stop for a bounded evidence decision, not a new architecture/hardening checkpoint.
RC03 (2026-10-01) obtained the authorized fresh diagnostic category: InvalidReply / UnsupportedContract,
complete reply/native exit0. No field-level claim, correction, admission/engine or second run.
Prior history unchanged, separate final acceptance unused. STOP for RC03 review; still not mergeable.
RC04 model-free characterization proves the producer grammar permits wrong versions despite correct
copy instructions; Finance's exact contract is unchanged. No model invocation or production fix.
Review the proposed grammar-only version binding before any correction/last acceptance; A remains incomplete.
Final authorized round (2026-10-01) implemented only both version literals, then consumed the LAST
acceptance: real1.7B Proposal / Finance Admitted, zero engine/trading calls. Full backend/build/format
verified; MERGE CANDIDATE for review only. No more model runs or next checkpoint. Independent acceptance
is still required. Earlier failed attempts and scientific history remain unchanged.

## BB-131F local runtime control — 2026-09-29

**ACCEPTED / MERGED / CI VERIFIED**.
Owner-authorized from `ddcf8011aefae4bd6df708421f02d6ede293fdcc`; the explicit architecture
clarification permits only the runtime's owned child lifecycle. ADR 0040 is **Accepted**.
[Implementation, exact evidence and limitations](../../reports/features/finance/bb-131f-local-reasoner-runtime-isolation-20260929.md).
The Brain library adds disabled-by-default local control, inherited framed pipes, receive limits,
exclusive reservation, cancellation/deadline and retained-pidfd termination of its own proof child.
No generic process authority, Sentinel change, API registration, Finance engine/ledger/schema change,
model/provider/SDK, external export or deployment. The deterministic executable exists only in tests.
Operational records are sanitized; durable audit integration and hard CPU/RAM/GPU/native sandboxing
remain first-model gates. Finance **RESEARCH / 0 SEK / NONE**. No paid AI dependency or cloud fallback.
A–E remain accepted, BB-130 closed. No model or next-checkpoint authority follows from publication.
Earlier authorization/status statements below retain their dated scope.


## BB-131E local reasoner contract — 2026-09-28

**ACCEPTED / MERGED / CI VERIFIED.**
Owner-authorized from `e2f9cd761d0c8ed7569939b9ada908e6de37cf3f` on
`bb-131e/local-reasoner-contract`. [Implementation and evidence](../../reports/features/finance/bb-131e-local-reasoner-contract-20260928.md).
A minimal Brain contract library references Finance's existing development input and closed reply.
Finance owns the shared B parser and unchanged scientific admission; C still reserves invocation,
trials/exposure and execution. Only test code implements the reasoner and orchestration.
No API registration/reference to Brain, model, inference, external SDK/provider/export or deployment.
Finance **RESEARCH / 0 SEK / NONE**. ADR 0038/0039 remain Accepted; BB-130 closed; A/B/C/D accepted.
E is accepted and merged as a contract foundation, not runtime-authorized. Auth/audit/transport/resource/kill-switch isolation,
model provenance/capacity and first-invocation review remain prerequisites. No paid AI dependency
or cloud fallback. No subsequent checkpoint is authorized. Older D authorization statements below
are dated history and do not override this separately authorized E scope.


## BB-131D local-first design addendum — 2026-09-28

**ACCEPTED / MERGED / CI VERIFIED.**
[Local-first reasoner and security contract](local-first-reasoner-boundary.md) separates on-host use from optional external export.
Finance owns projections/science/admission/ledger/risk; Brain is orchestration only, models untrusted.
No paid cloud prerequisite or automatic fallback. B/C's synthetic protocol and accepted ADR 0038
remain unchanged; generalized history projection and real-model/auth/resource controls remain future.
Only D design is authorized. A/B/C are accepted; their earlier next-step wording below is historical.
No implementation, inference, model/provider installation or deployment. BB-131E NOT STARTED / NOT AUTHORIZED.
Finance RESEARCH / 0 SEK / NONE.

## BB-131C persistent governance addendum — 2026-09-22

**ACCEPTED / MERGED / CI VERIFIED.** Separately owner-authorized from `cb520994f3ae4222bab1ba31d8cc683abbc28991`.
[Implementation, ownership and limitations](../../reports/features/finance/bb-131c-persistent-learning-ledger-20260922.md). Existing EodhdMarketMemory and FinanceSchemaMigrator
own additive migration 94 and one bounded synthetic ledger; no second database or scientific engine.
The fixed B protocol reserves invocation, complete plan, three trials and exposure durably before
computation. Immediate SQLite transactions protect concurrent requests; failures retain spent authority.
Existing result stores remain scientific truth; ledger binds checked IDs/checksums and native verdicts.
No production reasoner, endpoint, new provider, autonomous loop, statistical or execution claim.
Future real-model access still needs auth/scoped authorization, audit, resource/egress limits,
export/retention rights and security review. Unknown real-data cohort relationships fail closed.
ADR 0038 stays Accepted. A/B evidence below is historical; no accepted decision is rewritten.
Finance **RESEARCH / 0 SEK / NONE**; no deployment. BB-131D NOT STARTED / NOT AUTHORIZED.


## BB-131B separately authorized engineering proof — 2026-09-22

The owner authorized the synthetic contract/replay slice after accepting A and resolving recovery.
B is **ACCEPTED / MERGED / CI VERIFIED** as an engineering proof, not a production learner.
[Implementation and limits](../../reports/features/finance/bb-131b-synthetic-contract-replay-proof-20260922.md).
No future milestone is promoted: real adaptive research, production exposure/admission persistence,
model/export rights, auth and security remain separately reviewed prerequisites. BB-130 stays closed.
Finance **RESEARCH / 0 SEK / NONE**. No deployment/provider/execution capability; no BB-131C authority.
The dated A-only authorization below is historical and does not revoke the separately authorized B slice.

## BB-131A current research direction — 2026-09-21

BB-130 is COMPLETE / EXIT APPROVED on accepted main. The owner has authorized only BB-131A
architecture analysis. [Research Learning contract](research-learning-contract.md) is
**ACCEPTED / MERGED / CI VERIFIED**, architecture only, with [ADR 0038](../../adr/0038-finance-research-learning-authority-contract.md)
now Accepted without implementation authorization. Reuse existing Finance engines; AI proposes and never owns scientific/risk truth.
The proposed BB-131B synthetic fixture/replay proof is NOT STARTED; real-data adaptive iteration,
production admission/holdout accounting and AI integration require separate reviews/authorization.
Application auth, source/export rights and the existing security/promotion gates are not waived.
No milestone is promoted to PAPER/LIVE/AUTO. Finance **RESEARCH / 0 SEK / NONE**; no deployment.
Older stabilization-first/next-step paragraphs are historical direction, not an unfinished BB-130.

## Current Alpaca evidence — 2026-09-06

[Owner-supplied written support evidence](../../reports/features/finance/finance-alpaca-owner-support-evidence-20260906.md)
answers the six submitted private storage/research uses; those questions are no longer
outstanding. Historical SIP is distinct from BB-128A real-time IEX. Activation is still
blocked pending current terms/plan/feed revalidation, unaddressed termination/product
scopes, reviewed policy/technical mapping and separate owner approval. Runtime policy
is unchanged. Older inquiry/qualification/next-step wording below is dated history and
is superseded on these specific answered questions; it must not trigger a duplicate inquiry.


## Current planning authority — 2026-09-05

The owner prioritizes [BB-130A–D](../bb-130-stabilization.md) before further Finance
features. This document owns Finance's longer-term milestone gates; [ROADMAP](../../../ROADMAP.md)
owns product direction, [BACKLOG](../../BACKLOG.md) unfinished work and
[STATUS](../../STATUS.md) current dated evidence. No second roadmap is introduced.

The published chain through BB-129A is RESEARCH / 0 SEK / NONE. BB-119 resolved the
BB-118 readiness/metrics issue; BB-123/124 delivered versioned costs and holdout
governance; BB-127 delivered limited research datasets; BB-128B/C resilient loading
has explicit owner evidence. BB-129A found no robust candidate and did not evaluate
actual OOS performance where lineage was missing. Preserve that result.

Application authentication/authorization and security/pentest remain prerequisites
before future high-authority capabilities. No provider activation, PAPER, broker,
orders, capital or LIVE/AUTO follows from BB-130. Following stabilization, review
those security prerequisites and seek owner prioritization of any research expansion.

## Historical milestone and direction ledger

The dated text below, including the former “Current state and next gate” section,
records its named baseline. Its old counts, blockers and next-step recommendations
are superseded for current planning by the entry above and current STATUS. Milestone
promotion requirements remain binding; no historical decision or evidence is erased.

BB-088 implements the bounded daily cadence and Finance UI v1.0 product hierarchy. The worker
separates internal recovery checks from actual provider calls, treats weekends/no-new-session as
healthy and preserves exactly-once/anti-backfill/clock gates. The read model owns market breadth,
signal aggregation and prospective metrics; Web renders backend truth in the durable order
`SUMMARY → EXPLANATION → RAW EVIDENCE`. Future PAPER/LIVE UI may add explicitly mode-labelled
portfolio/position information only after separate authorization; none exists now.

BB-087 implements the prospective foundation recommended by BB-086: canonical current EOD → causal knowledge snapshot → unchanged strategy → immutable `RESEARCH` shadow prediction → later append-only outcome. Deterministic identity, clock integrity, current-session age and anti-backfill gates protect the scientific claim. Historical backtests and prospective scorecards stay separate.

Near-term ordering: mature automatic daily current-EOD/outcome evidence → M5 Hard Risk Engine as justified → Security/Penetration Testing Baseline → only then separately authorized PAPER eligibility assessment. Security remains mandatory before LIVE, and no LIVE authority follows automatically from shadow evidence.

BB-086 completed 2026-08-15 with a scientifically/legal fail-closed result: WIKI contains no
SPY/QQQ/IWM and none of eight candidates passed both rights lineage and supported acquisition.
Historical bootstrap remains strong for five individual equities across 2014–2016 but insufficient
for multi-regime ETF comparison. Legitimate ETF history discovery is now opportunistic; the exact
next Finance slice should activate the existing provider-neutral prospective shadow contracts for
current EOD observations, still RESEARCH and without orders.

Planned sequence: historical research → deterministic strategies → hard Risk Engine → prospective
shadow observation → comprehensive security/pentest baseline → PAPER eligibility assessment →
PAPER → further validation → explicit LIVE gates. The security baseline combines continuous
automated checks with controlled black-/grey-box testing and is mandatory before real-money LIVE;
it is a strong gate before meaningful PAPER/execution authority. No stage self-promotes.

Prospective evidence is immutable: observation/knowledge timestamp, source and revision, causal
features, strategy/version/parameters, signal/prediction, confidence when defined and `RESEARCH`
mode are fixed at prediction time. Outcome evidence appends later. Historical research,
prospective evaluation and separately versioned parameter updates are distinct; observed outcomes
cannot silently rewrite predictions or strategy parameters.

BB-085 completed 2026-08-15: provider-tagged atomic backup, isolated restore/corruption
verification and quarantine cleanup preserve rights, retention and exact lineage. EODHD is
not copied into WIKI's indefinite backup class. Next is BB-086 bounded legitimate SPY/QQQ/IWM
history discovery/intake; prospective read-only observation follows repository evidence.

BB-084 completed 2026-08-15: provider-neutral quarantine, immutable manifests, deterministic
promotion and a bounded WIKI historical revision are deployed. Zenodo correctly remains
manual review. Longer WIKI evidence changes robustness sufficiency to MIXED/MIXED/FRAGILE.
BB-085 provider-tagged backup/restore and quarantine-cleanup verification is complete, not PAPER.

BB-083 temporarily supersedes the next Finance research slice. Future LIVE requires validated
host recovery, persistent order idempotency, duplicate prevention and broker reconciliation
after every unclean restart. This baseline covers host/data only.

Status: M0/M1 and multiple bounded market-data, deterministic-research, macro, prospective and unattended-research operations slices are deployed; Finance remains RESEARCH.
Owner approval required: before every transition toward live or greater autonomy.
Live trading enabled: **NO**. Current trading mode: **RESEARCH**; deployed execution authority is **NONE** and no mode-transition operation exists.

## What and why

BigBrain Finance is the planned, policy-governed path from reproducible research to
eventual autonomous trading. The objective is capital preservation and positive net
expectancy: small controlled risks, cost-aware opportunities, limited losses and
compounding over time. There is no guaranteed-return or daily-return target; 10% per
day is explicitly not a requirement. A correct decision may be to make zero trades.

Automatic trading is the destination, not the starting state. Real money cannot be
used before M10's prerequisites and explicit product-owner approval. AUTO cannot be
enabled before all M13 gates are evidenced and explicitly approved.

## Current state and next gate

- Current phase/milestone (BB-118, 2026-08-31): deployed RESEARCH spanning real EOD market memory, deterministic features/backtests/robustness, macro context, prospective shadow/risk evidence and bounded autonomous-research operations. This is not “early M2 only”; M4/M5 execution-grade and M7+ trading gates remain incomplete.
- Hard current budget: external Finance market data = **0 SEK** until explicitly changed.
- Current appliance: EODHD enabled/healthy, 105 market revisions and 29,890 observations; scheduler enabled/not running; 0 autonomous runs/experiments. Scheduler says `universeIncomplete` 0/8 while operations says `READY`, and the governor defers for unavailable metrics. Reconcile this contradiction before relying on unattended eligibility.
- Implemented chain: M0/M1 foundations; BB-077/078 real EOD memory; BB-079 features; BB-080 backtests; BB-081 robustness; BB-084/085 dataset/data-protection; BB-087–091 shadow/cadence/research-risk/macro; BB-092–095 autonomous research, scheduler, governor and operations/recovery.
- BB-089 is a research-only risk foundation. BB-053's execution-grade Hard Risk Engine DoD, paper executor, broker/execution/reconciliation and every LIVE/AUTO mode remain incomplete.
- Next owner/system-architect decision: A) strengthen longer/diversified scientific evidence, anti-overfitting and multiple-hypothesis governance (recommended from current insufficiency/readiness evidence), or B) continue BB-053 while remaining RESEARCH-only. Neither is authorized by BB-118.
- The dated bullets below are a historical delivery ledger. Earlier “no provider/data” or blocked-ingestion statements remain valid only for their original slice and are superseded as current state by BB-078 and later runtime evidence.
- BB-071: positive human evidence clears the submitted Twelve Data use on a qualifying paid
  Personal plan; Basic/free is insufficient. This is entitlement, not activation.
- Next safe task: resolve Alpaca Basic/free IEX entitlement for the same private scope, then
  compare any adequate authorized zero-cost option with Twelve Data as the paid fallback.
- Blocker for M2 ingestion: cost-first provider selection plus explicit product-owner
  activation approval. ADR 0021 authorizes no provider or ingestion.
- Safe parallel foundation: entitlement/provenance, identity/normalization,
  session/gap/replay, immutable correction/supersession assembly and synthetic acquisition
  gate/journal orchestration are verified.
  BB-072 has researched eligible zero-cost historical sources. Provider payload ingestion,
  persistence and account work remain blocked.
- BB-074 early read-only observation UI is implemented under M2 with a fail-closed
  provider-neutral snapshot. M8 remains planned and has not started.
- No free US or Nordic source is authorized. The later milestone is FIRST AUTHORIZED MARKET
  DATA INGESTION and requires a separate product-owner prompt.
- The former BB-071 State B is superseded by direct Twelve Data human evidence for Personal.
  No plan, account, key, adapter or data exists. Basic is not an operational option. Alpaca
  entitlement research is prepared but not sent; provider selection remains open.
- BB-075 fresh zero-cost sweep: no source passed the exact automation/storage/retention/
  replay/backtest gate. No adapter or real data was activated. Alpaca Basic/free IEX remains
  the next human-confirmation action; EODHD Free Starter is second. Twelve Data is inactive
  under the zero budget.
- BB-076: ADR 0022 permits capability-scoped owner acceptance for legitimate 0-SEK personal
  read-only research. Stooq daily history reached that evidence class, but its official CSV
  surface returned a JavaScript verification control; no bypass, adapter or ingestion occurred.
- BB-077: current `EODHD Free` is cleared for bounded private EOD research while active.
  Adapter, durable local memory, replay, API/UI and one-month termination deletion workflow
  were implemented/tested at the credential boundary.
- BB-078: the configured free credential enabled exactly eight successful no-retry requests.
  Production memory now holds 2,008 real daily observations across eight immutable revisions
  for 2025-08-11–2026-08-10. Restart/idempotence, exact-revision replay and API/UI are
  runtime-verified.
- BB-079: `core-daily-v1` produced immutable revision `feature-5d0397a53d094a2f` with
  42,168 causal feature values from all eight real market revisions. Determinism,
  no-lookahead, persistence/restart, API/UI and EODHD deletion lineage are runtime-verified.
  BB-080 subsequently delivered the minimal M3 research backtest bound to exact market + feature revisions; live remains a separate entitlement/source gate.
- BB-080: buy-and-hold, SMA10/20 and momentum20 now run through deterministic next-open, whole-share and explicit zero/conservative cost models. Immutable SQLite runs/journal/fills/curves/metrics, read-only API/UI, no-lookahead tests and EODHD deletion lineage are deployed and restart-verified. Next: BB-081 robustness/out-of-sample foundation, not PAPER.
- BB-081: chronological split/embargo, fixed expanding walk-forward, bounded parameter and five-level cost sensitivity, transparent scoring and insufficiency override are now immutable, deployed and restart-verified. Current 26-session OOS evidence is insufficient. Next: longer/second entitled history or adjusted corporate-action lineage; not PAPER.
- BB-082: the 2026-08-12 zero-cost history reassessment is legitimately blocked. Stooq's
  active browser-verification control prevents supported unattended CSV acquisition;
  EODHD Free adds no depth and relevant Alpha Vantage/Nasdaq Data Link history is paid.
  No data or runtime changed. Next: supported Stooq access with clear retention, or a named
  verifiably open historical artifact; never implicit provider stitching and never PAPER.
- Blockers for real money: M1–M9, accepted paper evidence, legal/operational research,
  broker sandbox evidence, secured credentials, reconciliation, emergency controls and
  explicit owner approval.

## Mandatory promotion gates

- No PAPER before deterministic backtesting, a hard Risk Engine and versioned strategies.
- No MANUAL_APPROVAL live mode before tested broker integration, secured credentials,
  reconciliation, emergency stop and explicit owner approval.
- No LIMITED_AUTO before accepted paper evidence, verified failure handling, risk limits,
  audit trail and explicit owner approval.
- No AUTO before accepted limited-live evidence, no unresolved critical defect, proven
  reconciliation and circuit breakers, and explicit owner approval.
- Time alone never promotes a mode. Every transition is an audited policy decision.

## Milestones

Each milestone is independently gated. “Rollback” means returning to the preceding
safe mode or disabling the new capability; it never means erasing financial evidence.

### M0 – Architecture and safety specification — COMPLETE

- Objective: establish the canonical Finance architecture and safety model.
- Scope/tasks: ADRs, threat model, module/controller boundaries, modes, roadmap, backlog,
  test strategy, runbooks and sanitized planning report.
- Non-goals: code, data feeds, broker selection, credentials, deployment or orders.
- Prerequisites: repository architecture and security conventions.
- Architecture impact: proposed Finance boundary inside the modular monolith.
- Tests: documentation links, schema, formatting and Compose validation.
- Security/docs: no secrets or runtime identifiers; all planning artifacts indexed.
- Definition of Done/gate: canonical documents published and validation green.
- Rollback: revert documentation commit; runtime is unaffected.

### M1 – Finance domain skeleton — COMPLETE

- Objective: create versioned domain primitives and a read-only module surface.
- Scope/tasks: money/instrument/time semantics, portfolio and signal value objects,
  module registration, in-memory fakes and explicit dependency directions.
- Non-goals: broker SDK, market ingestion, persistence, execution or AI decisions.
- Prerequisites: M0 and review of ADR 0017.
- Architecture impact: first-party Finance code in module/API boundaries, not Brain.
- Tests: unit/property tests for precision, currency, identifiers and serialization.
- Security/docs: no credentials; update module/API and data-ownership documentation.
- Definition of Done/gate: deterministic contracts, no write capability, green tests.
- Rollback: remove module registration and domain-only types; no schema or data migration exists.

### M2 – Historical market-data foundation — IN PROGRESS

- Objective: ingest reproducible, licensed historical datasets with provenance.
- Scope/tasks: provider adapter, corporate-action/timezone handling, quality checks,
  immutable dataset/version references, retention/allowed-use policy, decision-evidence
  lineage and a measured self-hosted storage choice.
- Non-goals: live feed, strategy claims or orders.
- Prerequisites: M1 and completed licensing/provider research for selected data.
- Architecture impact: Finance-owned storage and provider adapter.
- Tests: fixture ingestion, gaps, duplicates, stale timestamps, timezone and replay.
- Additional invariants: unknown/expired entitlement denies use; derived artifacts inherit
  lineage/restrictions; corrections append; deletion covers licensed copies/backups.
- Security/docs: minimize account/provider data; document license and provenance.
- Definition of Done/gate: identical dataset version produces identical normalized data.
- Rollback: disable adapter and retain referenced datasets/evidence per policy.

BB-090 completed on 2026-08-16: Finance SQLite has one ordered transactional migration coordinator with legacy bootstrap and lock serialization; Macro artifacts use quarantine/hash/rights/schema/validation/promotion evidence; and market revisions have explicit raw/adjusted capabilities. Production backup, isolated migration drill, deployment and restart idempotence passed. The owner-configured secret was activated safely and a bounded first-party CPIAUCSL/UNRATE vintage drill produced separate point-in-time revisions without altering revised history. Finalization commit `0f2ba9c3e7d5e7b3bf088c9094bdd79b3a35db1e` passed GitHub Actions run 55. BB-091, security/pentest, PAPER and later epics are not activated by this completion.

BB-091 completed on 2026-08-17. Its bounded Riksbank/ECB Macro and FX evidence provides region-aware as-of context for a later `FINANCE AUTONOMOUS RESEARCH v1`; it does not implement scheduling, feature proliferation, strategy selection or self-promotion. The preferred next Finance slice is the smallest deterministic autonomous-research orchestration foundation over existing evidence, predictions, maturations and evaluation gates—not another broad data pack.

BB-046 research is complete. The provisional primary candidate is Twelve Data for
Nordic/global EOD, with Tiingo/Massive as US specialists. Public terms now show deletion
requirements after cancellation and leave parts of deterministic backtest/derived-data
use product-dependent. This does not start M2: BB-071 must establish an adequate written
entitlement first.

Provider-neutral BB-045 progress through 2026-08-11 includes fail-closed entitlement and
provenance, stable canonical instrument identity, effective-dated provider symbols, daily
decimal OHLCV, cash dividends, exact stock splits, basic quality findings and deterministic
synthetic normalization/duplicate handling. Explicit timezone-safe fixture sessions,
closure/unknown/missing/provider-gap semantics and single-revision no-lookahead replay are
also verified. Immutable parent/member assembly now preserves original→replacement correction
availability and old-revision reproduction. A fixture-only acquisition boundary now binds
request/batch/pagination/provenance, requires all storage/backtest/derived entitlements,
journals stable outcomes and reuses normalization/revision/replay. Measured storage,
authorized real adapters and external acceptance remain incomplete.

### BB-072 – FREE HISTORICAL DATA INGESTION preparation/research — COMPLETE

Ten zero-cost/free-adjacent candidates were researched using current first-party terms and
technical evidence. The comparison covers
license/ToS, local retention, personal backtesting, reproducibility, rate limits, history,
survivorship/delisted coverage, corporate actions, raw/adjusted state, symbol history and
quality. No source passed the complete durable-retention/non-display-backtesting gate, so
the decision is `DO NOT INGEST YET`. EODHD Free Starter and Twelve Data Basic remain
conditional evidence leads only. This milestone created no account, key, adapter, download
or persistence. BB-071-class exact entitlement and explicit owner review remain mandatory.

### Next safe M2 gate after Twelve Data entitlement confirmation

The synthetic acquisition, persistence-manifest/benchmark and live-observation/shadow-
learning foundations are complete. The live slice adds four-clock knowledge semantics,
honest freshness, deterministic gap/outage/correction delivery and immutable prospective
prediction/outcome evidence without an order path. Twelve Data Personal is an entitlement-
cleared paid fallback; Basic is insufficient and no provider is selected.

JSONL and SQLite were measured at up to 1,260,000 fixture rows; immutable files plus a
transactional SQLite catalog/index is the provisional direction, with medium confidence.
The immediate next milestone is **RESOLVE ALPACA BASIC/FREE IEX ENTITLEMENT**. If exact
rights are positively verified, compare it with the Twelve Data entitlement-cleared paid
fallback and pause for **PRODUCT OWNER APPROVAL – FIRST MARKET DATA PROVIDER**. If free
entitlement evidence remains absent, a separate
synthetic local-memory backup/restore validation remains safe, but is not started here.
Only after an
exact provider entitlement is accepted may an explicitly owner-approved **FIRST AUTHORIZED
MARKET DATA INGESTION** milestone begin.

### M3 – Backtest engine — IMPLEMENTED FIRST BOUNDED SLICE

- Objective: deterministic, cost-aware portfolio and order simulation.
- Scope/tasks delivered by BB-080: event clock, next-open full simulated fills, commission/slippage, benchmark, portfolio, metrics and reproducible reports. Partial/rejected fills, FX and tax-fee assumptions remain future robustness work.
- Non-goals: claiming future profitability or using live execution.
- Prerequisites: M2 and the BB-079 immutable feature-revision foundation (complete).
- Architecture impact: simulation ports isolated from future broker ports.
- Tests: golden replays, no look-ahead, deterministic seeds, cost and fill edge cases.
- Security/docs: dataset/report lineage; no private brokerage data.
- Definition of Done/gate: reproducible gross and net results with documented assumptions.
- Rollback: invalidate affected report versions; never rewrite prior evidence.

### M4 – Initial deterministic strategies — PLANNED

- Objective: independently test momentum, trend, breakout, mean-reversion and
  volume/liquidity candidates without assuming profitability.
- Scope/tasks: common StrategySignal, versioned parameters, invalidation/evidence,
  regime annotation and multi-strategy candidate aggregation.
- Non-goals: AI discretion, automatic promotion or authorization to trade.
- Prerequisites: M3.
- Architecture impact: pure strategy interfaces; agreement remains evidence only.
- Tests: unit, property, replay, parameter boundary and negative-signal cases.
- Security/docs: explanations contain safe evidence, not secrets or raw credentials.
- Definition of Done/gate: every strategy independently reproducible and disableable.
- Rollback: suspend/retire a version while preserving its reports.

### M5 – Hard Risk Engine — FOUNDATION IMPLEMENTED (BB-089, 2026-08-16)

- Objective: enforce non-bypassable exposure, loss, liquidity and health policy.
- Scope/tasks: per-trade/portfolio/instrument/sector limits, position count, daily loss,
  rolling drawdown, consecutive loss, spread/reward-risk, hours, stale data, volatility,
  broker health, sizing, exits, suspension and circuit breakers.
- Non-goals: strategy ranking or AI overrides.
- Prerequisites: M1 contracts and M3 simulation harness.
- Architecture impact: mandatory server-side gate below all proposers.
- Tests: policy matrix, adversarial bypass, invariants and `TRADING_DISABLED` transitions.
- Security/docs: configuration authorization, immutable evaluation and change audit.
- Definition of Done/gate: no execution path exists around risk/policy validation.
- Rollback: HALTED; revert policy version only through audited owner action.
- Current evidence: `research-eod-v1` enforces server-side RESEARCH proposal evaluation, immutable
  lineage, EOD freshness, health, price/move, rolling-volatility, volume-liquidity, sizing and
  simulated daily-loss/drawdown/loss-streak breakers. Durable halt/recovery audit survives restart.
  Sector, spread and aggregate portfolio rules remain explicitly not evaluable; no execution exists.

### M6 – Strategy Lab and evaluation — PLANNED

- Objective: compare evidence and govern strategy lifecycle.
- Scope/tasks: metrics, attribution, in/validation/out-of-sample splits, walk-forward,
  sensitivity, regime/cost stress and Monte Carlo sequence-risk analysis where useful.
- Non-goals: promotion from recent wins or optimization to one historical sample.
- Prerequisites: M3–M5.
- Architecture impact: read/report surface over versioned evidence.
- Tests: leakage/split guards, metric correctness and reproducible comparisons.
- Security/docs: provenance and limitations; historical results carry warnings.
- Definition of Done/gate: lifecycle states EXPERIMENTAL, BACKTESTED, PAPER, APPROVED,
  ACTIVE, SUSPENDED and RETIRED require explicit evidence and approval.
- Rollback: suspend strategy and preserve journal/report history.

### M7 – Paper trading engine — PLANNED

- Objective: exercise strategies in live or near-live conditions with simulated capital.
- Scope/tasks: restart-safe cash, positions, orders, fills, fees, delays, partial/rejected
  orders, daily summaries and strategy attribution.
- Non-goals: any route to a live-order adapter.
- Prerequisites: M2–M6 and PAPER gate satisfied.
- Architecture impact: paper execution adapter structurally separated from live adapter.
- Tests: integration, restart, clock, outage, duplicate, reconciliation and soak tests.
- Security/docs: unmistakable PAPER identity and evidence-retention policy.
- Definition of Done/gate: meaningful owner-accepted evidence, not a count of winning days.
- Rollback: stop simulation, snapshot state and restart from a verified checkpoint.

### M8 – Finance dashboard and UI — PLANNED

- Objective: show portfolio, P&L, mode, risk, positions, orders, signals and decisions.
- Boundary: BB-074's early read-only market observation view does not satisfy or start M8.
- Scope/tasks: overview, Strategy Lab, journal, warnings, broker health and emergency UI;
  WHY, WHY NOW, risk, costs, size, stop, target and portfolio impact in previews.
- Non-goals: client-side policy, secrets or hidden PAPER/LIVE distinction.
- Prerequisites: stable read models from M5–M7.
- Architecture impact: first-party Web module using versioned Finance API.
- Tests: component/e2e, accessibility, responsive, stale/error and PAPER/LIVE confusion.
- Security/docs: least disclosure; destructive actions require explicit confirmation.
- Definition of Done/gate: keyboard/screen-reader usable and modes visually unmistakable.
- Rollback: hide Finance navigation; backend remains safe and unchanged.

### M9 – Broker abstraction and evaluation — PLANNED

- Objective: select no broker until evidence supports a secure, compliant adapter.
- Scope/tasks: Sweden availability, API/sandbox, instruments, fees/spreads/data, order
  types, fractions, limits, authentication, reliability, account/legal restrictions and
  automated-trading terms; define adapter and paper/live credential separation.
- Non-goals: convenience-based choice, credentials or live account connection.
- Prerequisites: legal/operational research and M1/M3 contracts.
- Architecture impact: typed broker port behind Trading Controller.
- Tests: contract tests against fake then sandbox, rate-limit and failure injection.
- Security/docs: secret injection, least privilege, rotation/revocation threat review.
- Definition of Done/gate: documented owner-approved selection and sandbox evidence.
- Rollback: disable/remove adapter configuration; no strategy depends on vendor types.

### M10 – Manual approval trading — PLANNED

- Objective: permit exact owner-approved previews to reach the live adapter.
- Scope/tasks: observe, analyze, risk-check, preview, bind approval to immutable order,
  execute once, independently verify and reconcile.
- Non-goals: unattended entry or silent mode promotion.
- Prerequisites: M5, M8, M9, credentials/reconciliation/emergency stop and owner approval.
- Architecture impact: narrow Trading Controller capabilities and approval store.
- Tests: stale preview, changed price/size, duplicate, timeout, uncertain execution,
  partial fill, rejection, restart and authorization.
- Security/docs: strong approval/audit; credentials remain outside UI/AI.
- Definition of Done/gate: sandbox plus deliberately authorized live acceptance evidence.
- Rollback: HALTED, revoke live capability and reconcile broker truth.

### M11 – Limited live automation — PLANNED

- Objective: test unattended policy execution with deliberately tiny real exposure.
- Scope/tasks: narrow instruments, tiny sizes, low daily-loss ceiling, mandatory exits,
  anomaly suspension, notifications and daily reconciliation.
- Non-goals: normal AUTO limits or broad market universe.
- Prerequisites: accepted paper evidence, M10 evidence and explicit owner promotion.
- Architecture impact: policy-gated LIMITED_AUTO transition only.
- Tests: production-like failure drills and controlled rollback/reconciliation exercises.
- Security/docs: change control, on-call/notification and capital-loss acknowledgement.
- Definition of Done/gate: bounded long-duration evidence and no unresolved critical defect.
- Rollback: immediate HALTED/MANUAL_APPROVAL, cancel eligible pending orders and reconcile.

### M12 – Long-duration validation — PLANNED

- Objective: assess reliability and net expectancy across time and regimes.
- Scope/tasks: soak evidence, regime/cost drift, operational incidents, reconciliation,
  strategy attribution and drawdown review.
- Non-goals: promotion because a calendar interval elapsed.
- Prerequisites: M11.
- Architecture impact: evidence only; no broader authority.
- Tests: long-running, failover, data drift and recovery exercises.
- Security/docs: sanitized periodic reports and explicit residual risks.
- Definition of Done/gate: owner accepts representative evidence against predefined limits.
- Rollback: remain or return to LIMITED_AUTO/MANUAL_APPROVAL/HALTED.

### M13 – Policy-governed AUTO — PLANNED

- Objective: allow autonomous entry, management and exit strictly within policy.
- Scope/tasks: policy-authorized sizing/orders/exits, forced stops and ongoing verification.
- Non-goals: unrestricted authority, AI risk overrides or self-promotion.
- Prerequisites: M12 accepted, no critical defects, proven reconciliation/circuit breakers,
  legal gates current and explicit owner approval.
- Architecture impact: AUTO state enables existing capabilities; it creates no bypass.
- Tests: invariant, adversarial, chaos, reconciliation and emergency-stop certification.
- Security/docs: promotion record, current policy, loss limits and rollback runbook.
- Definition of Done/gate: independently reviewed evidence and explicit owner activation.
- Rollback: STOP ALL TRADING to HALTED, preserve safe exits per policy and reconcile.

### M14 – BigBrain Autonomic integration — PLANNED

- Objective: expose Finance through OBSERVE–DIAGNOSE–DECIDE–POLICY–ACT–VERIFY.
- Scope/tasks: capability discovery, structured proposals and safe decision explanations.
- Non-goals: direct AI-to-broker communication, credential access or policy mutation.
- Prerequisites: stable Finance capabilities and accepted ADRs through M13.
- Architecture impact: Brain calls the same Trading Controller as other clients.
- Tests: prompt/tool abuse, authorization, policy denial and evidence-chain integrity.
- Security/docs: AI output untrusted; no secret/account data in prompts.
- Definition of Done/gate: AI cannot bypass controller, risk, approval or reconciliation.
- Rollback: disable Finance capabilities in Brain without disabling core Finance safety.

### M15 – Continuous strategy governance — PLANNED

- Objective: monitor drift, retire weak strategies and safely evaluate replacements.
- Scope/tasks: review cadence, performance/risk alerts, champion/challenger evidence,
  suspension, retirement, model/data lineage and recurring legal/provider review.
- Non-goals: automatic promotion from recent performance or percentage-risk escalation.
- Prerequisites: M6 and any active trading mode.
- Architecture impact: governance over immutable versions and audit evidence.
- Tests: drift alerts, lifecycle transitions and revoked-strategy execution denial.
- Security/docs: separation of proposal, approval and activation duties.
- Definition of Done/gate: every active version has current evidence, owner and rollback.
- Rollback: suspend version, return to last approved strategy or zero trades.

## Source-of-truth map

- [Finance module](../../modules/finance.md)
- [Architecture and capabilities](architecture.md)
- [Risk, exits, compounding and modes](risk-and-trading-modes.md)
- [Strategy, backtesting and paper methodology](strategy-backtesting-paper.md)
- [Broker, execution and reconciliation](broker-execution-reconciliation.md)
- [Decision journal and observability](decision-journal-observability.md)
- [Testing strategy](testing-and-validation.md)
- [Market-data provider selection](market-data-provider-selection.md)
- [Threat model](../../security/finance-threat-model.md)
- [Backlog](../../BACKLOG.md#bigbrain-finance--policy-governed-autonomous-trading)
