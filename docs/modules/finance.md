# Finance module

## AAPL split plus two cash dividends — local checkpoint, 2026-12-16

The additive `aapl-2020-split-two-cash-dividends-research-v1` lineage admits only
`US:XNAS:AAPL`, retained raw revision
`alpaca-sip-history-2707f26a827df5b77e333f5c0634fe56838eb5ded59b32651f805468954d31aa`,
and the complete chronological 74-session window **2020-08-03–2020-11-13**.
It reuses the native deterministic engine, buy-and-hold, USD 100,000 hypothetical capital,
conservative simulated costs and next-session-open fills. External cost remains zero;
there is no trading authority. Existing source rights, owner approval and exploratory-only
catalog capabilities are required and unchanged.

The verified [July 30 SEC release](https://www.sec.gov/Archives/edgar/data/320193/000032019320000060/a8-kexhibit991q3202062.htm)
qualifies USD **0.82 per pre-split share**, record August 10, payment August 13.
The [October 29 SEC release](https://www.sec.gov/Archives/edgar/data/320193/000032019320000094/a8-kex991q420209262020.htm)
qualifies USD **0.205 per post-split share**, record November 9, payment November 12.
[Apple dividend history](https://investor.apple.com/dividend-history/) corroborates the
as-declared, non-split-adjusted amounts and no additional intervening cash distributions.
The prior T+2 small-cash language preserved in the
[FINRA amendment](https://www.finra.org/sites/default/files/2023-11/SR-FINRA-2023-017.pdf)
sets ex-sessions August 7 and November 6. The separately qualified split ex-date method
is not used for cash. The existing split's exact 10-Q attribution, SEC reuse evidence,
normalized checksum and evidence time `2026-12-13T12:15:00Z` are preserved.

`EvidenceRetrievedOn=2026-12-16` records verification of the issuer source facts for
this checkpoint, with `EvidenceBasis=VerifiedIssuerFactsNoRetainedHtml`.
It does not claim a new HTTP retrieval or a retained artifact hash. The normalized event
digest binds exact facts, source URLs, rights attribution, currency and date/amount methods;
the native configuration also binds evidence dates and the full price snapshot.
Historical announcement knowledge stays separate from retrospective evidence capture.
The sealed strategy sees only market/portfolio context; October's facts produce no event
before their announcement.

One purchase at August 4 open precedes the first entitlement. The existing engine accrues
carried shares at each ex-session open, transfers each receivable to cash once on its payable
session and multiplies net/gross holdings by four once on August 31. Four post-split shares
at USD 0.205 equal USD 0.82 per pre-split share. No adjusted close or reinvestment is used.
All other intervals, event combinations, overlapping actions, strategies, feature inputs,
benchmarks and standalone-lineage mixtures fail closed. Missing, duplicate, reordered,
out-of-window, wrong-revision and invalid-price bars are rejected before engine filtering.

`finance-aapl-corporate-actions-preview` opens retained prices read-only.
`finance-aapl-corporate-actions-replay` persists the same historical result in the
initialized native store using its existing scientific lease and immutable checksums.
Both commands validate all 2,170 rows against their pinned receipt and check OHLCV
invariants before selecting the replay window. Existing standalone split and
cash-dividend identities retain their JSON and checksums.

An isolated copy of the actual retained Alpaca source verified 74 sessions, 228
pre-split shares, 912 post-split shares, and two entitlement/payment pairs. The
verification preserves the older standalone split result. The bounded simulation
has no prospective or adaptive admission, and its accounting covers only the
three qualified events.

## JPM issuer cash-dividend replay — local implementation, 2026-12-16

`finance-jpm-dividend-preview <SOURCE_PATH> --evidence-utc <UTC_ROUND_TRIP_TIMESTAMP>`
and `finance-jpm-dividend-replay <SOURCE_PATH> --evidence-utc <UTC_ROUND_TRIP_TIMESTAMP>`
reuse the JNJ path through named internal issuer specifications. The replay writer requires
exactly `2026-12-16T07:47:50.5276070+00:00`. This is retrospective capture time, not historical
availability. The commands hash the supplied local [official board release](https://www.jpmorganchase.com/ir/news/2025/jpmc-declares-common-stock-dividend-5-19)
against `ed45b541beba02b2bd51ef04afa697f5797d70af6aa2ce680433235560dd768e` before opening storage;
[official IR dividend history](https://jpmorganchaseco.gcs-web.com/ir/shareholder-information/dividend-history?mobile=1)
corroborates the explicit ex-date. Work verified the issuer release and exact local capture.

Only JPM common shares, USD 1.40, announced 2025-05-19, ex and record 2025-07-03,
payable 2025-07-31 are accepted. Prices must be the raw, exploratory-only `US:XNYS:JPM`
revision `alpaca-sip-history-c4fe78856371f83ef34b1c12266f756174086daf5f0f76c8da9716d34d8dbf18`,
with the existing receipt verification for all 2,170 observations, 2016-12-20–2025-08-08.
Evaluation is limited to 2025-06-30–2025-08-01: 24 US sessions, including July 3 and excluding
July 4. Native buy-and-hold buys July 1, accrues carried shares July 3 and pays cash July 31,
using the existing calendar and settlement v2, without reinvestment. The existing immutable
writer, initialized-table checks and scientific lease are reused; schema and catalog eligibility
are unchanged. JNJ command names, source evidence, result identity and errors remain unchanged.

On 2026-12-16, 155 focused Release tests passed (JPM, unchanged JNJ, MSFT and shared cash-dividend
settlement/backtest suites), using generated fixtures only. The in-process xUnit runner was used
because sandbox socket restrictions blocked VSTest. A generated JNJ result matched the original
implementation at `5a21a7e8` byte for byte; its run ID/checksum are retained as a regression test.
The actual qualified JPM projection was isolated from the production store. Two native writes
produced one persisted historical replay `backtest-57ff4b8e361829de`, checksum
`sha256:c86aa20b0ef3e9cbfd321144ff2d6a163f39a7e5d86402faa366271caab2190f`.
SQLite quick_check passed, with one dividend entitlement and one payment.
The evidence is limited to this one settlement and historical window. Production release
remains pending. Full-range return, total-return completeness, prospective/adaptive learning
and trading authority remain outside this qualification.

## XOM issuer cash-dividend replay — isolated verification, 2026-12-16

The [issuer's 8-K Exhibit 99.1](https://investor.exxonmobil.com/sec-filings/all-sec-filings/content/0000034088-25-000022/livef8k1q25991.htm)
qualifies the regular USD 0.99 common-share dividend announced May 2, 2025,
with record May 15 and payment June 10. The
[NYSE Rule 235 T+1 effective amendment](https://www.nyse.com/publicdocs/nyse/markets/nyse/rule-filings/sec-approvals/2024/%28SR-NYSE-2024-19%29_34-99871.pdf)
sets the same-day ex-date for normal distributions. The
[specific published XOM history](https://chartexchange.com/symbol/nyse-xom/historical/dividends/)
also identifies May 15. Only this event was admitted. No external action series
was copied.

The shared preview and replay commands accept only the fixed 2025-05-12–2025-06-11
window, the exact issuer artifact hash
`dae84587a9c5e7486e0346d4f961e0d354a418a528ede04bb7566c682a40769a`, and the
qualified 2,170-row raw XOM Alpaca revision. The writer requires the exact
retrospective evidence time `2026-12-16T07:57:02.6207160+00:00`.
Two isolated native writes on the actual source projection produced one result
`backtest-2dde946f04b2922b` with 22 sessions, one accrued entitlement and one
cash payment. The deterministic checksum
`sha256:4dddda99f48623fef1bfdefef626d59cced86357d201ae77fd660e406d3cf259`
matched. SQLite quick_check passed. The focused Release run passed 142 tests,
and the shared release-composition suite passed 12 tests. Production release
remains pending.

## JNJ issuer cash-dividend preview — isolated candidate, 2026-12-16

`finance-jnj-dividend-preview <SOURCE_PATH> --evidence-utc <UTC_ROUND_TRIP_TIMESTAMP>`
is an early read-only command using the existing Finance database/quarantine configuration.
It hashes the caller's local [JNJ press release](https://www.jnj.com/media-center/press-releases/johnson-johnson-announces-63rd-consecutive-year-of-dividend-increase-raises-quarterly-dividend-by-4-8)
against `2afb6c7d5cfc84c0e6d539fc154355daec32d31dc47fa6df96d5988fcfea7c5c` without retaining
the source bytes. The official issuer newsroom response was hashed on BigBrain, and
[SEC Exhibit 99.3](https://www.sec.gov/Archives/edgar/data/200406/000020040625000110/a2025q1exhibit993.htm)
independently corroborates the event. Evidence time must be explicit UTC,
after the historical window and no later than the current clock. Reuse it for identical run identity.

The only event is regular USD 1.30, declared 2025-04-15, ex and record 2025-05-27,
payable 2025-06-10. The command checks the exact exploratory/raw/rights-qualified
`US:XNYS:JNJ` revision `alpaca-sip-history-0ba07c70150efe2350e9bcc9cab8f10211608bc0e13c3ef498fddd74c24049e2`
and all 2,170 retained OHLCV rows against their pinned receipt before selecting
2025-05-22–2025-06-11. All 14 US sessions are required, excluding the May 26 holiday.
The existing native engine uses buy-and-hold, USD 100,000 hypothetical capital, conservative
costs and cash-dividend settlement v2. It buys at May 23 open, accrues carried shares at
May 27 open and books cash at June 10 open. Provenance includes the typed price snapshot
hash, issuer hash, exact event, corroboration reference and retrospective evidence time.

This is candidate historical evaluation. The archive is verified without retaining
issuer bytes or changing price catalog capabilities. A network-disabled container
with read-only Finance and issuer mounts verified the actual 2,170-row receipt,
14 sessions, one entitlement and one payment. At evidence time
`2026-12-15T21:52:21.5824780+00:00` the run was
`backtest-094b671b779ea7d6` with
`sha256:6d7817521ebcd67690f783017d7261c87a32f0352047c657069774d1bfe6bebb`.

`finance-jnj-dividend-replay <SOURCE_PATH> --evidence-utc <UTC_ROUND_TRIP_TIMESTAMP>`
accepts only that recorded evidence timestamp. It uses the existing initialized-table
check, scientific lease and native immutable writer. In a separate isolated projected
store, two processes produced the preview checksum, one native run, 14 equity
points, one projection and no leftover lease. The native events confirmed one
entitlement and one payment. SQLite quick_check passed. Production retains its
previous scope while this candidate is under review.


## AAPL 4:1 split historical replay — 2026-12-14

Local implementation on exact `aaca9df06350605a337efbd0e195a501ec668bc7`, branch
`checkpoint/finance-aapl-split-research-20261213`. No commit, push or deployment.
HEAD and local `origin/main` matched at start; no remote fetch or current remote verification.

### Qualified event and scope

Apple's [2020 Q3 SEC 10-Q, Note 7](https://www.sec.gov/Archives/edgar/data/320193/000032019320000062/aapl-20200627.htm)
confirms announcement 2020-07-30, record date 2020-08-24, first adjusted trading session
2020-08-31 and four new shares per old share. The [SEC reuse FAQ](https://www.sec.gov/about/webmaster-frequently-asked-questions)
permits reuse of public EDGAR filings. Both public pages were checked in this task.
The normalized event checksum binds these facts and their allowlisted source/rights URLs;
it is **not** a checksum of retained SEC HTML. Evidence observation time is separate from
retrospective announcement knowledge. No external artifact was imported or altered.

The owner's supplied qualification establishes that retained Raw AAPL bars include Friday
2020-08-28 and Monday 2020-08-31, and the 4x share conversion meaningfully corrects the observed
price discontinuity. This task did not reread those bars or independently reproduce that finding.
Only this issuer event is admitted. Remaining company events, dividends, spinoffs and Alpaca
provider action retention remain unverified/out of scope; no completeness or total-return claim.

### Implemented seam

`FinanceAaplSplitReplay.Evaluate` accepts an already supplied bounded snapshot and catalog item.
It pins `US:XNAS:AAPL`, the existing equity product, raw basis, rights/owner evidence,
exploratory-only capability set and immutable revision
`alpaca-sip-history-2707f26a827df5b77e333f5c0634fe56838eb5ded59b32651f805468954d31aa`.
It calls the existing deterministic engine with buy-and-hold, USD 100,000 hypothetical capital,
conservative costs, no features, and 2020-08-27 through 2020-09-01.
The pure evaluator has no storage access. The early maintenance preview supplies its inputs;
HTTP, scheduling and catalog capabilities are unchanged.

The explicit `aapl-20200831-forward-split-research-v1` configuration lineage is omitted when null.
At the first adjusted open, before fills, carried net and gross quantities multiply by four;
per-share average cost and prior mark divide by four without explicit rounding. Cash does not
change. A native `STOCK_SPLIT` event records before/after quantity, cost and mark, gross quantity,
normalized event checksum and timing. A pending first purchase at that open receives no extra
shares. Actual raw opens remain fill references, with ordinary conservative execution friction.
Native result/checksum and persistence remain the existing Finance implementation.

The engine contract accepts only this exact event, actual sealed buy-and-hold strategy,
conservative costs and a complete bounded session set within 2020-08-24–2020-09-04 crossing
the split. Capital is capped at USD 1,000,000 and prices at USD 0.01–1,000,000, bounding whole-share
sizing below integer overflow even after conversion; multiplication is checked. Initial-capital/open
is additionally capped at 100,000 shares for every bar, bounding the existing fee-affordability loop. Duplicate/missing
sessions, mismatched snapshots, nonpositive/out-of-bound prices, missing volume and invalid
knowledge times fail closed. Cash dividends, features (including unused rows), alternate lineage,
calendars, strategies and supplied benchmarks are rejected. No prospective/adaptive/trading admission.

### Verification

The focused Release suite passed 74 tests covering split accounting, cash dividends and
existing native backtest behavior. On 2026-12-14 a network-disabled, read-only candidate
container used the actual retained AAPL dataset and receipt. The preview verified all
2,170 stored OHLCV rows against the pinned artifact before selecting four raw sessions
from 2020-08-27 through 2020-09-01. It produced one native split event with:

- Run: `backtest-236bde2bb36223c2`
- Checksum: `sha256:aec7bf67ca37762038dd450db0b6dab29c7bd969847a1661cd96758f9d5b7618`
- Evidence: `HistoricalSimulation`, raw prices, issuer-evidence observation timestamp
  `2026-12-13T12:15:00.0000000+00:00`

`finance-aapl-split-preview` opens existing Finance data read-only and runs before
web host startup. It writes no dataset, backtest result or ledger entry and performs
no migration. The evidence timestamp rounds the recorded boundary proof at
12:14:51 UTC up to the next minute. `finance-aapl-split-replay` uses that same
pinned identity, preflights existing native result tables, enters the existing
scientific lease and persists through the idempotent native writer. Generated
fixtures tested persistence and readback after reopening. A separate network-disabled
isolated run projected only the 2,170 qualified AAPL observations and their pinned
Alpaca receipt. Two native runs across process restarts produced byte-identical
output matching the read-only preview. SQLite readback confirmed one result, four
equity points, one split event, one catalog projection, no leftover scientific
lease and a passing quick check. Production release and Learning Ledger readback
remain outstanding.

## Cash-dividend session settlement v2 — local implementation, 2026-12-12

The optional native replay lineage `single-instrument-cash-dividends-v2` retains the issuer's
calendar payable date and books cash at the first scheduled session on or after that date,
before open fills. Only closures known to the pinned existing calendar can be crossed.
Missing expected bars and settlement outside the replay interval fail closed. Entitlement
still uses shares carried into ex-date open; receivables cannot fund purchases and remain in
equity until booked. Native events preserve payable date, actual booking session/time and
ordering. There is no intraday execution model, automatic reinvestment or split accounting.

V1 behavior and serialized evidence remain unchanged. The source-qualified MSFT pilot
explicitly accepts only v1; v2 introduces no issuer importer or generic source entitlement.
[Engine contract, synthetic regression and Work's source findings](../architecture/finance/dataset-intake-quarantine.md#cash-dividend-session-settlement-v2--local-implementation-2026-12-12)
separate implementation evidence from actual source/release verification. BB-045/073/082
and Data Foundation remain open; the master roadmap is unchanged.

## Bounded WIKI GOOG replacement — 2026-12-12

The maintenance command `finance-wiki-goog-research <inspection-time-utc>` validates the
pinned retained WIKI artifact before opening existing Finance storage. Reuse the same UTC
round-trip timestamp for repeat execution. Only Google Inc. Class C prices from the exchange
listing on 2014-04-03 through 2015-10-01 are eligible for the new, separate research revision.
No pre-listing or post-successor rows are stored. No canonical promotion, source stitching,
cash or split adjustment, eligibility for holdout, prospective learning, or trading authority
follows. The representative native buy-and-hold replay uses raw prices and conservative costs.
The [issuer's 2015 adjustment payment](https://abc.xyz/assets/investor/static/pdf/2015Q1_google_earnings_release.pdf)
and [successor conversion](https://www.sec.gov/Archives/edgar/data/1652044/000119312515336577/d82837d8k12b.htm)
make the source limitations material. A zero action count in this slice does not establish
a complete corporate-action history. The original WIKI and Google research identities are retained.

## Bounded WIKI Alphabet Class C successor — local implementation, 2026-12-13

`finance-wiki-goog-successor-research <inspection-time-utc>` reuses the retained WIKI
hash validation, reader, normalizer and research-only persistence/backtest lane. Its purpose
is additional price-only replacement coverage: Alphabet Inc. Class C, CUSIP 02079K107,
2015-10-05–2016-12-19, in a separate immutable revision. The
[issuer 8-K](https://www.sec.gov/Archives/edgar/data/1652044/000119312515336577/d82837d8k12b.htm)
records the October 2 one-for-one conversion; the
[SEC-filed pricing supplement](https://www.sec.gov/Archives/edgar/data/1666268/000183988221007859/ms1568_424b2-04898.htm)
identifies October 5 as the first Alphabet trading session. October 2 and Class A are excluded;
there is no stitching to Google Inc. or the held Google Finance source. The original command,
378-row artifact serialization, revision and backtest remain unchanged.

The original 307 deferred rows are not all successor observations. The new retained-source
path fails closed unless they comprise 306 selected sessions plus October 2, with the exact
start/end, unique dates, valid OHLCV and pinned source hash. These are candidate expectations,
not a claim that actual-source proof has run. Generated fixtures cover boundaries and wrong
sources. Public-domain WIKI rights/provenance remain attached; raw prices and zero source
actions do not qualify corporate-action completeness, total return, actual fills or adaptive
admission. No provider download or scheduling is added.
[Regression and Work proof plan](../architecture/finance/dataset-intake-quarantine.md#bounded-alphabet-successor--local-implementation-2026-12-13).

## Scheduled historical ETF research — local implementation, 2026-12-11

Published checkpoint `checkpoint/finance-alpaca-scheduled-research-20261211` incorporates
accepted PR152 main `fe3518fcd28abd32dc2fbab303a519db79ab8d0d` and the macro correction.
Implementation and synthetic verification only; production deployment and actual replay remain pending.

`Finance:ResearchScheduler:EtfHistorical` adds one disabled-by-default job to the existing
worker/orchestrator. Enabling requires an explicit zero-offset `AsOfUtc` and
`RevisionSetChecksum=sha256:63d5408ef48722e42ca89f0fa3b4c2b1952ebce3d2facada46b638db1b8241ff`.
No activation values are shipped. Version `alpaca-etf-model-free-scheduler-v1` pins the ordered
SPY/QQQ/IWM revision set listed in the [existing intake evidence](../architecture/finance/dataset-intake-quarantine.md#alpaca-private-etf-history--production-verification-2026-12-10).
Each revision must contain exactly 2,414 daily raw sessions, 2016-01-04–2025-08-08.
The receipt artifact hash, request/product/mapping/private-rights evidence, retrieval cutoff,
page hashes and pagination, exact dates and every stored OHLCV/source-row binding are verified
before any result is persisted. Reads are limited to the pinned research revisions and their
retained receipt artifacts. No acquisition, generic provider permission or canonical promotion
is added. All fixtures generate synthetic receipts through an in-memory transport.

The existing `DeterministicDailyFeatureEngine` builds features independently per ETF.
Versioned feature set/fingerprint/engine/checksum and exact source/as-of lineage are embedded
in native results; current EODHD `feature_revisions` are not advanced. Each ETF gets the existing
buy-and-hold and momentum(20) strategy, conservative costs, 100,000 units of simulated starting
capital and next-session-open fills. The paired buy-and-hold return is the momentum benchmark.
Six native `FinanceBacktestPersistence` results retain IDs/checksums, events, fills and equity.
There is no schema change, new store, package, model, trade capability or adaptive learning entry.

`alpaca-etf-model-free-backtest-v1` uses the scoped calendar
`us-equities-ny-v1-etf-20250109-closure-v1`: only the documented 2025-01-09 market closure is
removed. No rows are invented or gaps filled. The nullable calendar field is omitted from legacy
configuration JSON, retaining the original calendar and identity inputs for prior WIKI,
one-off SPY and EODHD results.

The job reuses recovery readiness, maintenance pause, fresh resource decisions, the existing
conditional gate update and atomic scheduler claim. Before claim, deferral is retryable at the
normal check interval. After claim, cancellation/crash/partial evidence never refunds the budget:
Started with fewer than six results remains Started; six valid results reconcile to Completed.
Generic startup recovery explicitly excludes this ETF job. Failed and Completed are terminal;
changing as-of or revision-set configuration cannot renew the job. Daily superseding/latest
queries exclude it, preserving the existing current-opportunity semantics.

`LearningOverview.EtfHistoricalEvidence` is separate from the existing WIKI `HistoricalEvidence`
and adaptive ledger/sessions. It validates native identity/checksum, pinned scope and result
completeness, retains both positive and negative replay outcomes, and exposes partial/failed
opportunities. Production source exposure is `Unknown`; fixtures are labelled `synthetic`.
These are price-only retrospective simulations: raw/no corporate actions, no cash-action
inference or total return, no holdout, robustness, adaptive or prospective claim, and no
performance claim beyond deterministic replay. Private-use/retention limitations remain attached.

Combined candidate verification and actual replay remain pending. PR152 production evidence is recorded in the existing intake document.


## Produktprincip – privat Finance KISS (ägarinriktning 2026-11-27)

Finance ska stödja en användares egna aktieanalyser och eventuellt framtida separat godkända affärer. Håll forskning enkel: källrättsligt tillåtna data, deterministiskt versionsbundna förutsägelser, lokala tidsstämplar, append-orienterad journal, spårbar utvärdering och realistiska risk-/kostnadsmått. Intern tidsstämpel är **inte** oberoende tidsbevis; försök inte uppgradera historiska resultat eller syntetiska tester till styrkt prospektiv evidens. Inför inte enterprise-infrastruktur utan konkret skyddsbehov. Samtidigt får isolering, rättigheter, korrekthet, återställbarhet, finansiella nycklar, kapitalgränser och de accepterade evidenskontrakten aldrig kringgås. Risknivå 2 för RESEARCH är [villkorad](../policy/risk-policy.md#finance--privat-kiss-inriktning-2026-11-27), inte härmed godkänd. Ingen ny dataläsning, handelsrätt eller deployment.

## MSFT cash-dividend research pilot — local implementation, 2026-12-11

The explicit initialized-store `finance-msft-dividend-replay` path combines only the pinned
Microsoft issuer workbook and existing MSFT raw revision. Native deterministic accounting
adds ex-date receivables and payable-date cash, with exact events/provenance retained in native
backtest persistence. Raw-equity eligibility and legacy identities remain unchanged.
[Scope, source evidence, maintenance contract and limitations](../architecture/finance/dataset-intake-quarantine.md#msft-issuer-cash-dividend-pilot--local-implementation-2026-12-11).
Local synthetic validation is distinct from Work's pending actual-artifact/release verification.
PR145/schema100 and mixed-source backup qualification remain separate.

## Alpaca historical ETF intake — local implementation, 2026-12-04

`AlpacaHistoricalResearchIntake.AcquireOnceAsync` is an internal, default-disabled one-off
entry using the existing Finance Alpaca credential options, plain REST and exact-product
entitlement policy. No worker, endpoint or command automatically activates it. Scope is
SPY/QQQ/IWM daily SIP raw bars, 2016-01-04 through 2025-08-08, exact `asof=2026-12-03`.
The source product is `Basic-SIP-Historical-ETF-Raw-1Day-asof-2026-12-03-v1`.
Effective-dated ETF mappings, New York midnight/session dates, OHLCV, pagination, bounded
response size and monotonic retrieval clocks are checked before returning a sealed receipt.
Original response pages, exact URLs, mappings and retrieval times remain in the hashed artifact;
transport fixtures are explicitly labelled. Availability is historical retrieval time.

The native `HistoricalDataIngestionPipeline` normalizes provider-specific bars into a
quarantined revision. `FinanceDatasetIntakeStore.StoreAlpacaHistoricalResearch` retains the
artifact and writes the existing bounded research dataset tables, idempotently per receipt.
Corporate actions are outside scope, so canonical promotion and long-horizon/total-return
eligibility remain blocked. Missing sessions are counted, never filled; the existing US calendar
has explicitly limited exceptional-closure coverage. Research remains raw-price, selected-ETF,
historical analysis without prospective or execution claims or implicit source stitching.
Copies remain restricted/provider-tagged; no backup activation follows. Rights provenance is
the owner's 2026-12-04 Data Foundation instruction and supplied Work inspection of private
support responses; canonical provider evidence is maintained separately. Nasdaq conditions apply.
No live requests, production changes, research executions or deployment were performed here.

Resumed 2026-12-10: the explicit `finance-alpaca-historical-import <SPY|QQQ|IWM> --acquire`
maintenance command is implemented locally, gated by `Finance:AlpacaHistoricalResearch:Enabled`
(default false). It uses the previously owner-verified issuer/source/rights evidence and fixed
scope above. Command dispatch returns before application services or workers are registered.
An existing compatible Finance database and intake tables are checked read-only before any
claim or request. The maintenance store skips schema initialization and startup reconciliation;
the default store constructor retains its existing recovery behavior. Unrelated acquisition,
dataset cleanup and scheduler metadata must remain untouched.

A permanent exclusive CreateNew claim per symbol is flushed before transport. Repeat calls,
concurrent calls and even an empty claim left by interruption prohibit reacquisition; claims
are never automatically removed or renewed. Receipt replay remains idempotent. Success output
contains only observation count, missing-session count and artifact checksum; failures return
a fixed sanitized uncertainty message. An interrupted or failed import requires inspection,
not an automatic retry. This is process-interruption protection, not a power-loss durability claim.
No runtime import, external call, deployment or STANDARD implementation is part of this task.

Local verification 2026-12-10: test-project build passed with zero warnings/errors using
`dotnet build tests/BigBrain.Api.Tests/BigBrain.Api.Tests.csproj --no-restore -m:1 -p:UseSharedCompilation=false -nodeReuse:false`.
The xUnit in-process runner passed all 80 tests (zero failed/skipped) selected by
`FinanceAlpacaHistoricalResearch*`, `FinanceResearchDatasetTests` and `FinanceDatasetIntakeTests`.
These use deterministic transports and temporary fixture databases. Coverage includes all three
symbols, sanitized output, repeat/empty-interrupted claims, request failure/cancellation,
read-only rejection of missing/unsupported schemas, unchanged unrelated in-flight records and
preserved default constructor recovery. Static dispatch/order checks and `git diff --check`
passed. The initial `dotnet test` invocation was blocked by sandbox IPC permissions; the
successful build and in-process run above avoid that IPC dependency. CI and runtime are not claimed.

## Fixed index-proxy intake — isolated verification, 2026-12-16

The existing explicit
`finance-alpaca-historical-import DIA --acquire` / `finance-alpaca-historical-import ONEQ --acquire`
maintenance CLI now resolves two fixed ETF identities outside the unchanged eight-instrument
EODHD watchlist. The existing enable gate, initialized SQLite catalog, permanent per-symbol
execution claim, receipt, ingestion pipeline and storage are reused. No new SDK, schema,
worker, API or generic universe. These command forms document capability, not a live run order.

`AlpacaHistoricalResearchScope.IndexProxy` pins inclusive 2016-01-04–2026-12-14, exclusive
request end 2026-12-15 UTC, SIP/raw/1Day and `asof=2026-12-03`. Old ETF/equity product,
policy, request-window behavior and scheduler remain unchanged. US session validation now
uses the existing scoped ETF calendar with the 2025-01-09 exceptional closure. The original
calendar for other datasets and backtests is preserved.
Missing sessions are counted, never filled. Existing stored revisions are not rewritten.

[Provider/identity/probe evidence](../architecture/finance/market-data-provider-selection.md#fixed-diaoneq-fund-proxies--owner-evidence-2026-12-16)
records the actual scoped checks under the approved Data Foundation mandate. A separate product/version and mandate evidence `DATA-FOUNDATION-2026-12-03-ALPACA-INDEX-PROXIES`
remain in sealed lineage. Raw prices and volumes, including ONEQ's April 8, 2021 split,
are retained without repair. Both funds distribute income; these are fund proxies, not index levels.

Only `ExploratoryStatistics` for raw price/volume/reference diagnostics is permitted.
Catalog reload re-applies purpose restrictions independently of persisted capability flags;
bounded backtest and campaign entry points recheck current capability, and candidate eligibility
also rejects return use. Existing pinned issuer/ETF replays cannot select these products.
No within-range return, regime, learning, adjusted-price or exact-index-return eligibility.
Canonical promotion remains false and no adaptive ledger admission is granted.

Verification on 2026-12-16: PASS, focused API test-project Release build (`--no-restore`,
zero warnings/errors) after offline restore from cached packages with an empty local source.
PASS: `FinanceAlpacaHistoricalResearch*`, 69 tests, zero failures/skips; separately PASS:
`FinanceResearchDatasetTests.EligibilitySeparatesOwnerApprovalExternalRightsAndSemanticPurpose`,
1 test. The xUnit class and method filters were run separately (combining them selects zero tests).
Fixtures verify exact window/end inclusion, 2,753 calendar sessions, raw split preservation,
stale-capability reload denial, backtest/campaign/learning denial, explicit proxy CLI claims,
legacy ETF receipt hashes/backtest checksum and old scope/rights rejection. `git diff --check`: PASS.
The actual native intake ran against an isolated catalog with the existing market-data
configuration. DIA and ONEQ each stored 2,753 raw observations from January 4, 2016 through
December 14, 2026, with zero missing sessions and separate immutable revisions. The native
backtest command rejected both revisions. Canonical and backtest tables remained empty, and
SQLite quick_check passed. The two measured retrieval artifacts are
`31c0198af4470730bf6ef6d099069138b78ecb5f138a6cc1ea82c972d529b823` (DIA) and
`3899d9271fa169026282f76de4d9db2814a93fe2b5a32185aa3dde7f9593bf6d` (ONEQ).
Production acquisition and deployment remain pending.

## Fixed five-equity extension — local implementation, 2026-12-10

Deployed and verified on 2026-12-11 through PR #150. [Actual runtime evidence](../architecture/finance/dataset-intake-quarantine.md#alpaca-equity-history--production-verification-2026-12-11).

The existing one-off command additionally accepts exactly AAPL/MSFT/JPM/JNJ/XOM. It uses
`AlpacaHistoricalResearchScope.Equity`: daily SIP raw bars, `asof=2026-12-03`, inclusive
2016-12-20–2025-08-08 (exclusive request end 2025-08-11 UTC), lineage product
`Basic-SIP-Historical-Equity-Raw-1Day-asof-2026-12-03-v1`, adapter version
`alpaca-historical-equity-v1`, owner evidence `OWNER-DATA-FOUNDATION-2026-12-10`.
The canonical IDs match WIKI promotion and the EODHD watchlist; AAPL/MSFT pin XNAS and
JPM/JNJ/XOM pin XNYS. Fiscal-2025 issuer references and the owner's actual probe evidence
are recorded in the [canonical provider document](../architecture/finance/market-data-provider-selection.md#fixed-five-equity-historical-extension--owner-evidence-2026-12-10).
No source revisions are merged. Instrument type, interval, exact request, product, mapping,
retrieval time and response bytes remain in the sealed revision lineage. Source entitlement
records private zero-cost use; scientific eligibility is a separate, narrower decision.

Complete corporate-action history, including splits and spin-offs, is unavailable. The equity
intake therefore retains raw as-traded OHLCV and restricts the existing per-purpose decisions:
`ExploratoryStatistics` is `EligibleWithLimitations`, exclusively for bounded raw price/volume
quality exploration. All other purposes are `Ineligible`, including technical signals,
bounded backtests, training/validation, walk-forward, robustness, regime/comparative research,
long-horizon performance and feature/model experiments. The legacy candidate eligibility
check applies the same restriction. Existing backtest and campaign consumers honor these
stored decisions; existing adaptive admission rejects incomplete action history. Canonical
promotion stays false. There is no prospective, adjusted-price or total-return claim.
The generic eligibility policy and ETF decisions remain unchanged.

The shared maintenance store still requires an initialized compatible database and skips
migrations/recovery. Each symbol retains its permanent `.alpaca-history-v1-<symbol>.claim`,
including after failure/interruption. ETF claim bytes, product/version, mapping evidence and
sealed deterministic revision semantics are preserved. Output remains only observation count,
missing-session count and artifact SHA-256, or the same sanitized failure message.
No runtime dependency, schema migration or deploy-standard composition is added. Work owns
review and delivery; this task performs no network, secret access, production operation,
commit, push or deployment.

Local verification on 2026-12-10, uncommitted changes from accepted PR148 baseline
`4b5fd5ba5cd0b8f23c5deaa29f5c869acd89cd2d` (local `origin/main`, no network refresh):

- **PASS:** offline restore using only the local NuGet cache, with NuGet audit disabled.
- **PASS:** Release build, 0 warnings / 0 errors, using
  `dotnet build tests/BigBrain.Api.Tests/BigBrain.Api.Tests.csproj --configuration Release --no-restore -m:1 -p:UseSharedCompilation=false -nodeReuse:false`.
- **PASS:** 107 tests, 0 errors / failed / skipped / not run (4.332 seconds), using
  `dotnet tests/BigBrain.Api.Tests/bin/Release/net10.0/BigBrain.Api.Tests.dll -noLogo -failSkips -class 'BigBrain.Api.Tests.FinanceAlpacaHistoricalResearch*' -class BigBrain.Api.Tests.FinanceResearchDatasetTests -class BigBrain.Api.Tests.FinanceDatasetIntakeTests -parallel none`.
  This includes the prior 80 cases plus 27 new cases: all five equities, exact interval/identity,
  raw OHLCV persistence across synthetic action-like jumps, each purpose decision, backtest/
  campaign/adaptive rejection, separate revisions, per-symbol durable claims and three ETF
  artifact hashes captured against the unchanged accepted implementation before refactoring.
- **PASS:** `dotnet format whitespace . --folder --include <seven changed C# files> --verify-no-changes`
  (the five affected API files and two Alpaca historical test files), exit 0.
- **BLOCKED:** full `dotnet format tests/BigBrain.Api.Tests/BigBrain.Api.Tests.csproj --no-restore --include <same seven files>`
  exited 1 before formatting: sandbox denied the MSBuild build-host IPC socket (host exit 137).
  Full formatter verification remains for Work/CI; whitespace success is not a full formatter pass.
- **PASS:** `git diff --check`. The standard documentation validator command was blocked by
  sandbox `spawnSync git EPERM`. **PASS:** the same validator checks with that subprocess
  replaced by a separately captured `git ls-files --cached --others --exclude-standard` list:
  298 Markdown files and 62 unique backlog IDs. The repository validator is unchanged.
  **NOT RUN:** CI and production acquisition.

No existing generic eligibility tests or ETF fixtures were removed. The former command rejection
case now uses unsupported TSLA because AAPL is explicitly authorized by this extension.

## Owner learning overview — local implementation, 2026-11-30

`GET /api/v1/modules/finance/research/learning` is an owner-facing, read-only projection of existing
native learning/finite/recurring/historical records under the existing Finance guard and no-store
transport. It exposes exact retained source/input/result identities and actual prior-input history;
it grants no reasoner access or execution capability and proves no causal learning or future return.
[Contract boundaries, synthetic verification and release gaps](../architecture/finance/master-roadmap.md#learning-overview-bounded-release-20261130).

## BB-132E prospective daily shadow — review implementation, 2026-10-03

Explicit internal daily acquisition → trusted immutable receipt → frozen persisted research identity
→ future-knowledge close-outcome measurement → immutable cutoff result/reopen. Alpaca historical
IEX1Day is the first narrow adapter; current-day bars are ineligible. Minute evidence is not
aggregated. Owner-accepted retention uncertainty is explicit and later known obligations stop use.
[Authoritative contract, limitations and policy](../architecture/finance/market-data-memory-and-provenance.md#bb-132e-daily-prospective-evidence--review-implementation-2026-10-03).
No live acquisition, model, trading, grant renewal, scheduler or deployment.
[ACCEPTED / MERGED / CI VERIFIED](../reports/features/finance/bb-132e-prospective-shadow-compatibility-20261002.md#accepted-publication--2026-10-03).

## BB-132D market observation contract — review, 2026-10-02

Finance owns a versioned one-minute **raw OHLCV snapshot** receipt. It reuses canonical instrument,
effective-dated provider mapping, MIC/currency, decimal values, timeframe and policy references.
`IMarketObservationSource` supplies untrusted values; provider DTOs/credentials do not cross it.
Snapshots have no final-bar/last-trade guarantee and confer no scientific strategy eligibility.

- Event time is interval opening. Optional provider publication time is explicitly unknown when
  unestablished; known publication must lie between event and local acquisition.
- Finance's trusted TimeProvider samples acquisition after the response and ingestion inside the
  persistence transaction. Knowledge equals ingestion. All times are UTC; no timestamp inference.
- Migration96 is additive under existing `EodhdMarketMemory`/FinanceSchemaMigrator ownership.
  No historical backfill, ID rewrite, alternate ledger or result-store change. Existing learning
  readers allow the new schema version without changing grants/history/admission/evaluation.
- Cutoff queries and writes serialize through SQLite immediate transactions. A query seals T only
  when T <= trusted now. New receipts must be strictly later than persisted prior-ingestion/sealed
  cutoff watermark. Clock regression and same-tick new writes fail closed. Later acquisition cannot
  alter earlier replay. Query is an intentional watermark write, not a read-only database operation.
- Exact duplicate returns the original immutable receipt. Changed values or payload checksum require
  explicit current predecessor identity to append a revision; originals survive. Query returns all
  eligible revisions, not an automatically selected preferred truth. Projection/chain cap1000;
  overflow fails closed. Canonical hashes bind source/content/metadata/rights references/time/lineage.
- HistoricalImport/unknown origins are denied. Fixture receipts are labelled distinctly; an old event
  acquired now is only known now. Existing historical backtests are not prospective observations.

Twelve Data is a disabled internal adapter for fixed HTTPS `/quote`,1min,UTC,regular-session US
MIC/USD; no arbitrary URL, redirect/proxy/retry, listener or scheduler. Timeout15s (bounded1–30),
body64KiB, JSON depth8, strict identity/time/value checks. Source body is hashed, never persisted/logged.
Secrets use the existing external configuration mechanism (`Finance:TwelveDataObservation`); no key,
config activation or runtime registration exists in D. A complete adapter test is not a live grant.
Existing per-use entitlement gates also require zero-cost long-term/no-deletion rights for this store.
Twelve Data's general terms do not establish that retention grant: live ingestion remains disabled
pending reviewed rights, lifecycle/deletion and backup handling. No entitlement or export expansion.

[Characterization, official source review, tests and limitations](../reports/features/finance/bb-132d-market-observation-foundation-20261002.md).
D does not connect receipts to Qwen or a scientific/shadow evaluator. A/B/C budgets remain spent;
no model calls or trading authority. Finance RESEARCH / 0 SEK / NONE. BB-132E not authorized.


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
[Exact baseline/tree, model-free integration evidence and remaining decision](../reports/features/finance/bb-132c-local-sequence-compatibility-20261001.md).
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
[Ownership, exact publication identity, projection policy and evidence](../reports/features/finance/bb-132b-research-loop-boundary-20261001.md).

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
[Accepted identities and merge CI36918069527](../reports/features/finance/bb-132b-research-loop-boundary-20261001.md#accepted-publication--2026-10-01):
backend restore/format/Release build/tests, frontend install/format/tests/build, documentation and
Gitleaks jobs/actual steps SUCCESS. Final docs reconciliation is verified by its own exact-SHA CI;
its identity is resolved in the report. No implementation or model invocation during publication.
**BB-132C NOT STARTED / NOT AUTHORIZED.** Next: STOP for independent post-merge review/planning.

## BB-132A accepted state — 2026-10-01

**ACCEPTED / MERGED / CI VERIFIED** after independent review and explicit owner approval of
`960a12ddb04349fd54b5b90a550b9e1e4be9419c`. Unchanged merge
`4c0e451cc3af0de23ddbf5edd6336e9cc7589f37`; all four merge-CI jobs/steps SUCCESS.
[Exact publication identities and evidence](../reports/features/finance/bb-132a-local-model-preflight-20260929.md#accepted-publication--2026-10-01).
The bounded synthetic Qwen3-1.7B proposal path is accepted; Finance retains strict admission and
scientific/risk authority. No inference during publication. Production auth/audit integration,
recurring research, prospective validation, real-market rights and deployment remain future gates.
Finance **RESEARCH / 0 SEK / NONE**. **BB-132B NOT STARTED / NOT AUTHORIZED**; no further model
invocation, cloud fallback, PAPER/LIVE/AUTO, broker/orders/capital or deployment is authorized.
The dated product/review sequence below is history, not an active continuation instruction.

## Finance product direction — owner instruction, 2026-09-29

Permanent principle: **“Finance may be creative with hypotheses, but conservative with its own construction.”**
The model may invent hypotheses only within Finance-owned validated capabilities; it cannot generate
executable code, plugins, execution mechanisms, risk/science policy or authority.

Owner direction, implementation authorization currently limited to BB-132A:

1. Local language-model researcher: 4B timeouts and initial1.7B WorkerFailed are preserved.
   Diagnostic reproduction identified512-token exhaustion; one bounded configuration correction
   produced a complete reply in30.2s, rejected by Finance as InvalidReply. A remains incomplete.
   All history retained in a REVIEW CHECKPOINT, not a Merge Candidate. Next bounded work is
   sanitized InvalidReply diagnosis; at most one further1.7B attempt is conditionally authorized
   after an in-scope cause/correction. Publication stops for review; cloud never required.
   RC02 implements sanitized rejection propagation, but the historical reply/reason was not retained.
   No new inference or correction; the conditional allowance is unused pending a bounded evidence decision.
   RC03 (2026-10-01) separately authorized one diagnostic invocation: complete reply rejected
   InvalidReply / UnsupportedContract. No field inferred, correction or further run. Prior evidence
   unchanged; final acceptance remains unused. STOP for independent RC03 review before more work.
   RC04 model-free analysis proves GBNF permits wrong contract versions; Finance's exact version is
   available and the prompt correctly requests it. No correction/inference; proposed producer-only
   version binding awaits independent review. Historical raw value unknown; final acceptance unused.
   Final owner-authorized round (2026-10-01): only both grammar version literals fixed; LAST1.7B
   invocation produced Proposal / Finance Admitted. Full backend/build/format verified; MERGE CANDIDATE
   for independent review only. No additional inference allowance, engine/trading call or deployment.
2. Persistent research loop/history, building on existing ledger governance; no recurring loop yet.
3. Prospective validation.
4. Future PAPER concepts: Long-term portfolio and Active/high-risk portfolio.
5. Unattended Finance dashboard/operation.

Active/high-risk research may examine intraday-to-several-day opportunities, continuous visibility,
an initial meaningful review around one month and prospective evaluation up to roughly one year.
Compounding is an eventual research objective, not a promised return or forced trade frequency.
Seek small repeatable statistical edges net of realistic spread, fees, slippage and losses.
**Zero trades is valid.** No PAPER portfolios, simulated orders, compounding, P&L dashboard, LIVE/AUTO,
broker/order/capital, provider access or deployment is authorized by A.
Finance remains **RESEARCH / 0 SEK / NONE**. B–F historical results are not profitability evidence.

[BB-132A preflight](../reports/features/finance/bb-132a-local-model-preflight-20260929.md).

## BB-131F local runtime control — 2026-09-29

**ACCEPTED / MERGED / CI VERIFIED**.
Owner-authorized from `ddcf8011aefae4bd6df708421f02d6ede293fdcc`; the explicit architecture
clarification permits only the runtime's owned child lifecycle. ADR 0040 is **Accepted**.
[Implementation, exact evidence and limitations](../reports/features/finance/bb-131f-local-reasoner-runtime-isolation-20260929.md).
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
`bb-131e/local-reasoner-contract`. [Implementation and evidence](../reports/features/finance/bb-131e-local-reasoner-contract-20260928.md).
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
[Local-first reasoner and security contract](../architecture/finance/local-first-reasoner-boundary.md) separates on-host use from optional external export.
Finance owns projections/science/admission/ledger/risk; Brain is orchestration only, models untrusted.
No paid cloud prerequisite or automatic fallback. B/C's synthetic protocol and accepted ADR 0038
remain unchanged; generalized history projection and real-model/auth/resource controls remain future.
Only D design is authorized. A/B/C are accepted; their earlier next-step wording below is historical.
No implementation, inference, model/provider installation or deployment. BB-131E NOT STARTED / NOT AUTHORIZED.
Finance RESEARCH / 0 SEK / NONE.

## BB-131C persistent governance addendum — 2026-09-22

**ACCEPTED / MERGED / CI VERIFIED.** Separately owner-authorized from `cb520994f3ae4222bab1ba31d8cc683abbc28991`.
[Implementation, ownership and limitations](../reports/features/finance/bb-131c-persistent-learning-ledger-20260922.md). Existing EodhdMarketMemory and FinanceSchemaMigrator
own additive migration 94 and one bounded synthetic ledger; no second database or scientific engine.
The fixed B protocol reserves invocation, complete plan, three trials and exposure durably before
computation. Immediate SQLite transactions protect concurrent requests; failures retain spent authority.
Existing result stores remain scientific truth; ledger binds checked IDs/checksums and native verdicts.
No production reasoner, endpoint, new provider, autonomous loop, statistical or execution claim.
Future real-model access still needs auth/scoped authorization, audit, resource/egress limits,
export/retention rights and security review. Unknown real-data cohort relationships fail closed.
ADR 0038 stays Accepted. A/B evidence below is historical; no accepted decision is rewritten.
Finance **RESEARCH / 0 SEK / NONE**; no deployment. BB-131D NOT STARTED / NOT AUTHORIZED.


## BB-131B synthetic contract boundary — 2026-09-22

**ACCEPTED / MERGED / CI VERIFIED**.
[BB-131B report](../reports/features/finance/bb-131b-synthetic-contract-replay-proof-20260922.md) records the additive typed Finance
contracts/pure admission and test-only reasoner, ledger and replay proof. Existing strategies,
costs, OOS/holdout, risk, classifications, persistence/schema and historical evidence are unchanged.
No runtime API/DI/worker/Brain/provider integration. Only the initial synthetic momentum20 protocol
is offered; three internal trials are counted. Production adaptive accounting/auth/rights/journal
remain prerequisites. Finance **RESEARCH / 0 SEK / NONE**; no deployment. BB-131C is unauthorized.

## BB-131A proposed Research Learning boundary — 2026-09-21

BB-130 remains closed on main. The [BB-131A contract](../architecture/finance/research-learning-contract.md)
and [source-backed report](../reports/features/finance/bb-131a-research-learning-architecture-20260921.md)
are **ACCEPTED / MERGED / CI VERIFIED** as architecture; no module implementation changes.
Existing ResearchHypothesis, dataset/feature/backtest/robustness/campaign/risk identities remain
Finance-owned. Future reasoning receives a bounded authorized evidence projection and cannot see
active protected holdout, override classifications/policies or obtain execution authority.
BB-092 and BB-129 are fixed bounded mechanisms, not generic AI experiment APIs. The proposed
fixture-first B uses synthetic data and existing engines, with no provider or runtime endpoint.
Production adaptive accounting/auth/export/retention gaps remain prerequisites, not capabilities.
BB-127 limitations, BB-128B/C cache/loading and BB-123/124/129 scientific evidence remain unchanged.
Finance **RESEARCH / 0 SEK / NONE**; no deployment, new data or scientific result.

## BB-130C exit approved — 2026-09-09

Owner and architect explicitly approved **BB-130C COMPLETE — ARCHITECT/OWNER EXIT APPROVED**
after review of `00a1fb1ab58a7db8ed1d05ff159f8cebd13b5359` and successful
[CI 34338386364](https://github.com/T-bear/BigBrain/actions/runs/34338386364).
BB-130A COMPLETE; BB-130B COMPLETE; BB-130C COMPLETE / EXIT APPROVED;
BB-130D NOT STARTED and requires separate authorization.
E1 and E2 remain ACCEPTED / MERGED / CI VERIFIED. No currently-known C blocking checkpoint remains.
Broader persistence/naming, composition/DI, sole schema/DDL authority, initialization/recovery,
structural hardening, reader extraction and other accepted post-BB-130 debt remain DEFERRED,
not implemented. C exit does not claim all original aspirational refactors were delivered.
No deployment, physical-device/runtime approval or new Finance authority is implied.
Finance RESEARCH / 0 SEK / NONE. Next: independent verification of this reconciliation in ChatGPT;
do not start D, Research Learning or Live Market Shadow.

## BB-130C E2 campaign SQLite replay/reload — accepted, merged and CI verified, 2026-09-09

[Responsibility map and isolated evidence](../reports/features/finance/bb-130c-campaign-sqlite-replay-characterization-20260909.md).
Baseline `04a7a9c1f5d4d9afb02f313a272b6c4369709f5a`; branch
`bb-130c/campaign-sqlite-replay-characterization`. **OUTCOME A / ACCEPTED / MERGED TO MAIN / CI VERIFIED**.
Approved candidate `c59f0200cf73bb936fb6f83ceaf603c0e1cf9d40` merged as
`f8f5df5f0c91688c58b2466cb276dda0dfa8c346`; [merge CI 34337618297](https://github.com/T-bear/BigBrain/actions/runs/34337618297)
passed backend, frontend, documentation and secrets on 2026-09-09.

One new persistence/reconstruction/replay test; existing BB-127 fixture reused. Production unchanged.
One campaign / six unique attempts / two dataset revisions and 124 research observations remain
identical after fresh store/reader reload and replay. Six NOT EVALUABLE outcomes, null BacktestRunId;
no scientific fallback. Campaign 10/10, related Finance 129/129, full API 664/664, Sentinel 32/32;
Release build zero warnings/errors. Publication gates and commands in report.
E1 and E2 are accepted. No currently-known C blocking checkpoint remains.
**BB-130C COMPLETE — ARCHITECT/OWNER EXIT APPROVED**.
C exit was approved by architect/owner on 2026-09-09. BB-130D remains NOT STARTED; accepted post-BB-130 debt
remains deferred, not implemented. Next action: independent publication verification; D requires separate authorization.
No production data, schema change, provider work or deployment. Finance RESEARCH / 0 SEK / NONE.

## BB-130C E1 robustness identity correction — accepted, merged and CI verified, 2026-09-09

[Correction contract and verification](../reports/features/finance/bb-130c-robustness-selected-result-identity-fix-20260909.md).
Baseline `87d53241439b6fcbd97a07cd5a3986b59653eab9`; branch
`bb-130c/robustness-selected-result-identity-fix`. **ACCEPTED / MERGED TO MAIN / CI VERIFIED**.
Approved candidate `b34178aa40024cb8e7e953c72706bd88b3dda688` merged as `1204322a8764df33c0182db5b1e98d3cd6912d81`.
[Main CI run 34312516174](https://github.com/T-bear/BigBrain/actions/runs/34312516174)
passed backend, frontend, documentation and secrets on 2026-09-09.
Selected catalog evaluationId/checksum now gates visible detail; effect-lifetime guards exclude
obsolete success/failure. Pending/error shows no stale detail; existing reselection behavior remains.
E1 tests **8/8**, FinanceObservation **43/43**, full Web **199/199**; production Web build passed.
Documentation/diff/secrets publication evidence is recorded in the report.
Blocker `508cec3baceba4452df3431e7e0eab87dce50a3f` remains **NOT MERGEABLE** and is not ancestry.
E1 identity defect resolved and accepted; E2 is now accepted above. C is complete / exit approved on 2026-09-09. D NOT STARTED. Accepted debt deferrals unchanged.
No deployment, runtime or device UX approval is implied.
Only Web presentation/request ownership changed. No backend/schema/scientific change, production
access or deployment. Finance **RESEARCH / 0 SEK / NONE**.


## BB-130C backtest readers and exit assessment — accepted, merged and CI verified, 2026-09-08

[Reader map, evidence and exit plan](../reports/features/finance/bb-130c-backtest-reader-exit-assessment-20260908.md).
Baseline `6bfcd011a655a7d9f225bc9c023063738d10db3b`; branch `bb-130c/backtest-reader-exit-assessment`.
**DO NOT EXTRACT**: one shared JSON read implementation; catalog projection and initialization
ownership make another helper unjustified now. Two new isolated ordering/malformed-JSON tests;
existing exact reload/identity/writer evidence reused. Focused **84/84**, full API **663/663**, Sentinel **32/32**, zero failures/skips; Release **0 warnings/errors**.
**ACCEPTED / MERGED TO MAIN / CI VERIFIED**.
Approved candidate `e868b601d511e17554452c24ac7ed9d591bf051f` merged as
`796459be0f6a71fd3855a0cf2bc76f1bb2df68d5`; [main CI run 34275678369](https://github.com/T-bear/BigBrain/actions/runs/34275678369)
passed backend, frontend, documentation and secrets on 2026-09-08.
No production/schema change, deployment or runtime verification.
At the reader checkpoint the accepted C exit plan identified E1 robustness identity and E2
campaign SQLite replay/reload. E1 and E2 are now accepted above; no currently-known C blocking
checkpoint remains. C is complete / exit approved; no E2 blocker was reproduced.
The report's non-blocking debt, including further extraction, sole schema authority and composition,
is explicitly accepted for deferral beyond BB-130, not completed. That acceptance did not authorize E1/E2; the separately approved E1 and E2 merges are recorded above;
BB-130D remains NOT STARTED.
Finance RESEARCH / 0 SEK / NONE. No production data, providers or scientific behavior changed.


## BB-130C shared immutable backtest writer — accepted, merged and CI verified, 2026-09-08

[Boundary and deterministic evidence](../reports/features/finance/bb-130c-backtest-persistence-writer-20260908.md).
From `4ec675864d76f6da11d747026d917491f085f9e7` on `bb-130c/backtest-persistence-writer`.
FinanceBacktestPersistence now owns only the immutable four-table write across reference,
robustness and research-dataset callers. Schema, connections, readers and calculations stay put.
Pre-move characterization 4/4; post-move focused 82/82. full API **661/661**, Sentinel **32/32**, zero failures/skips; Release **0 warnings / 0 errors**.
**ACCEPTED / MERGED TO MAIN / CI VERIFIED**.
Approved candidate `6463a407221a0e6c47c5b429766f3398a1231994` merged as
`e28b9850b0ee40f12a68d508f65c9e4c65d57085`; [main CI run 34247876050](https://github.com/T-bear/BigBrain/actions/runs/34247876050)
passed backend, frontend, documentation and secrets on 2026-09-08.
No deployment or production runtime verification.
Finance RESEARCH / 0 SEK / NONE; no schema change, production access or deployment.
Other persistence, intake, composition/schema and BB-130D work remains separately scoped.


## BB-130C persistence ownership — characterization accepted, merged and CI verified

[Concrete SQL/caller/init/test map](../reports/features/finance/bb-130c-finance-persistence-characterization-20260908.md).
One Finance SQLite path remains configured by EodhdFinanceOptions. EodhdMarketMemory hosts both
provider acquisition and neutral feature/backtest/robustness/risk/research responsibilities; intake
and macro stores open the same path. Central migration version 93 does not own all structural DDL.
The three-family shared writer extraction is accepted, merged and CI verified above. No schema/scientific/lineage/runtime change. RESEARCH / 0 SEK / NONE.
Merged as `e16c0c9b62f486955483b0ce782167f53e687714`; main CI run `34226093232` passed. Not deployed.

## BB-130C CSV syntactic tokenizer — accepted, merged and CI verified

[Boundary/evidence](../reports/features/finance/bb-130c-intake-csv-syntactic-parser-20260908.md).
FinanceDatasetCsvTokenizer interprets raw fields from one physical line. Store call sites for
normal intake, archive combination and detection use the same extracted algorithm. Reading,
header lookup, lexical values, validation, policy and SQL stay with the store. No schema/identity,
column-zero, rights/provenance or runtime change. Finance RESEARCH / 0 SEK / NONE.
Merged as `a0f1ff2031016df72744574c5a4e2ee0810b3116`; main CI run `34192468991` passed. Not deployed.

## BB-130C CSV optional corporate-action correction — accepted, merged and CI verified

[Correction contract/evidence](../reports/features/finance/bb-130c-csv-corporate-action-column-zero-fix-20260907.md):
existing optional header lookup booleans distinguish absent columns from present index zero.
Both ex-dividend and split_ratio survive header reordering as candidate-bound evidence.
They remain excluded from canonical price identity. No schema/identity/lifecycle/rights change,
production data access or deployment. Historical incidence UNKNOWN; no historical rewrite.
This corrects only the reproduced defect; CSV parsing extraction is still deferred.
Merged as `946eb98f139824e65780bf93d41686ea3724c1a3`; main CI run `34188274546` passed all four jobs.

## BB-130C intake quarantine boundary — merged and CI verified, not deployed

[Bounded responsibility/evidence](../reports/features/finance/bb-130c-intake-safe-artifact-boundary-20260907.md).
`FinanceDatasetQuarantine` owns raw payload paths, download disk-space checks and physical
existence/deletion. FinanceDatasetIntakeStore retains SQL/lifecycle ordering, artifact checksum
binding, parsing, validation and promotion. Owner ingress remains its existing separate boundary.
No schema, v2/legacy ID, scientific or API contract changes. Merged as
`5a775b9f54784ea2f8562ea73299618ea7b0889f`; main CI run `34157988954` passed. Not deployed.


## BB-130C canonical product/revision v2 — merged and CI verified, not deployed

[Canonical contract](../reports/features/finance/bb-130c-canonical-product-revision-identity-v2-20260907.md):
new candidates may supply CanonicalProduct; canonical promotion requires strict invariant ASCII
source/product IDs. Normalized source/product and ordered content feed the explicit v2 hash and
observation keys. Separate equivalent candidates share one revision/row set. WIKI keeps existing
source key NASDAQ-WIKI and explicitly declares product PRICES. Old WIKI/PRICES rows remain untouched.
The existing manifest stores claims/algorithm without schema changes. Product is never rights,
provenance or suitability evidence. Owner-drop remains review-only. Legacy replay preserves stored
IDs; there is no migration, alias layer or historical rewrite. Intake extraction remains deferred.

## BB-130C backtest result identity — merged and CI verified, 2026-09-07

`useFinanceBacktestDetails` owns the existing backtest catalog/result read boundary.
The selected catalog identity and loaded result identity must match. A new selection
clears the prior curve and displays a busy state; failures retain the selected summary
with a local retry and no visualization. Aborted or stale results cannot replace the
current selection. Merged to main in `f0b4dbd73c50047c078227edff0bf9c0d5aa7bde`;
Actions `34082759615` passed.

BB-130C research-detail characterization (2026-09-06, published/CI verified): all nine read triggers and
catalog/result ownership are mapped in [evidence](../reports/features/finance/bb-130c-research-detail-characterization-20260906.md).
The later identity correction resolves the reproduced selected-summary/prior-curve mismatch;
robustness coupling was outside that historical checkpoint; E1 subsequently resolved the identity defect. Current C exit is approved above.


## Source evidence and future educational context — 2026-09-06

[Alpaca support evidence](../reports/features/finance/finance-alpaca-owner-support-evidence-20260906.md)
now documents the owner's written YES answers on private daily-bar storage, normalized
DB, backups, revisions/checksums, accumulation and derived research retention. Historical
SIP guidance is attributed to that correspondence. Older BB-125/128A lifecycle wording
below is historical; the unchanged runtime gate is still blocked, not newly authorized.
Remaining terms/termination/feed/policy/technical and owner-approval gates are in the record.

### Future Investopedia educational/hypothesis role — planned only

Owner intent: educational/reference material, terminology and concept explanations,
candidate research ideas and human-readable context. It is not market data, canonical
strategy-success evidence, scientific validation, execution authority or risk authority.
For precise mathematical/financial definitions prefer appropriate primary/technical sources.

External educational source → concept/hypothesis → existing BigBrain deterministic
research pipeline → independent evidence testing/falsification → robustness/risk gates →
ROBUST CANDIDATE, INCONCLUSIVE / NOT EVALUABLE, or REJECTED.

**AI may propose. Data must prove. Risk may veto.** A robust research candidate is not
execution approval. Source material cannot bypass any existing gate. No Knowledge Layer,
scraper, integration, content ingestion or new pipeline is implemented. Future source-use
rights and provenance must be reviewed before integrating content. Planning intent is
tracked without a newly allocated BB ID in [BACKLOG](../BACKLOG.md).


BB-130C published checkpoint (2026-09-06): `useFinanceObservation` owns the existing
observation/cache/refresh lifecycle and selected-ID reconciliation. The component retains
secondary/detail request effects and rendering; cache schema, APIs and safety are unchanged.
[Characterization and verification](../reports/features/finance/bb-130c-observation-lifecycle-20260906.md).
Implementation `5d80efbf3f7ee2bbb793c2dbf77c2f0466168d0f` passed CI
(Actions 34046148403); this does not complete C or change runtime.

BB-130 continuity note (2026-09-05): the [ordered stabilization plan](../architecture/bb-130-stabilization.md)
precedes further Finance expansion. Current source still has mixed provider-neutral
persistence ownership in EodhdMarketMemory and store-owned structural schema alongside
FinanceSchemaMigrator; BB-130C must reconcile these without a second DB or scientific
change. The dated delivery ledger below is historical per slice; current progress and
latest evidence are in [STATUS](../STATUS.md). RESEARCH / 0 SEK / NONE remains mandatory.

## BB-130B staged reads — published checkpoint, 2026-09-06

Observation remains the critical initial read. Overview, risk status/evaluations and
autonomous research hydrate when an observation can render, including compatible
last-known-good cache. Cache version/projection, one-in-flight refresh, visibility/online,
retry, degraded copy, single-loader and safety semantics are unchanged. Technical
research requests still wait for Details/research to open; their nine-read fan-out
remains measured debt. [Before/after evidence](../reports/features/platform/bb-130b-loading-20260906.md)
distinguishes request reductions from unproven latency improvements. No backend,
scientific, migration or production-evidence change; no deployment/mobile approval.
Implementation `b8bb896aba88faba00c5fde46ffd947d847c63c0` is published and CI verified
(Actions 34030095008); final documentation/recovery reconciliation is recorded in STATUS.

## BB-128C async/degraded design-system conformance — 2026-09-03

Finance initial loading and retry use the shared `BBLoadingIndicator` and `BBButton busy` primitives. The shared semantic tokens, accessibility contract and reduced-motion behavior are authoritative; the module does not copy UX-lab CSS or create a local spinner. Cached-state messaging remains visible but uses a compact warning treatment, with fetch label and timestamp represented as independent wrapping-safe elements.

BB-128B cache, revalidation, failure and request-deduplication semantics are unchanged. Owner testing during a real transient iPhone/PWA failure verified that last-known-good content remained visible and recovered after one retry. The first BB-128C owner review found duplicate loaders; the deployed micro-fix corrected them and the owner then stated `Jag är nöjd`, so BB-128C is `OWNER VISUAL VERIFIED`. Finance remains `RESEARCH / 0 SEK / NONE`.

BB-128C Web image `sha256:39389c5…` is deployed. Web/API/Sentinel are healthy, the deployed bundle carries the shared primitive markup and the read-only Finance endpoint remains available with no backend recreation or authority change. The later micro-fix image `sha256:1c10a3c…` was physically owner approved as recorded above.

## BB-128B read-only display resilience — 2026-09-02

The Finance Web first layer uses a versioned last-known-good cache for the bounded observation read model. On entry, compatible cached data renders immediately as stale while a background read revalidates it. A temporary observation failure retains the page and exposes `Försök igen`; only a first load with no usable cache shows the full unavailable state. Visibility and browser-online events trigger one deduplicated revalidation; there is no polling loop.

Cache version 1 stores only an explicit display-safe projection: fetch time, declared section, Finance safety/provider display status, latest market-data timestamp, bounded watchlist/chart history, historical-memory summary and retention summary. It is limited to 16 instruments, 400 points per instrument and 512,000 serialized characters. It does not store credentials, headers, unrestricted responses, full observation corpora, overview/risk/autonomous/detail payloads or action authority. Browser fetch time is never presented as market time.

The cache describes what BigBrain last knew; it cannot decide what BigBrain may do now. All acquisition, entitlement, research eligibility, risk and any future execution authority remain backend fail-closed. Detail-only features, backtests, robustness, datasets, backups, shadow and scheduler/governor/operations reads are lazy behind `Detaljer & forskning`. First-layer overview, risk and autonomous-research failures remain local to those panels. Finance remains `RESEARCH / 0 SEK / NONE`.

The Web-only BB-128B deployment was runtime verified on 2026-09-02. Web/API health and the Web-proxied Finance observation read returned HTTP 200; the deployed hashed bundle contains the versioned cache key, stale treatment and retry action. The API container and its Finance configuration were unchanged. Owner iPhone/PWA resilience/recovery behavior was verified on 2026-09-03; degraded-state visual polish is followed up by BB-128C.

## Alpaca Basic/IEX activation readiness — 2026-09-02

BB-128A adds no live provider. It projects a provider-specific candidate through the existing
entitlement/read-model boundary at `/api/v1/modules/finance/providers/alpaca/status`. The result is
`NOT ACTIVATED / HUMAN CONFIRMATION REQUIRED / ACQUISITION BLOCKED` while durable raw and
normalized storage, accumulation, backups/revisions, derived research evidence and post-account
retention remain unresolved. No secret value is a status field.

Basic is explicitly Alpaca `IEX`, real-time single-exchange coverage for US stocks/ETFs, not SIP,
NBBO or consolidated US coverage. The documented candidate transport is WebSocket and the Basic
subscription limit is 30 symbols. Deterministic future stream identity includes provider, plan,
feed, instrument, observation type, granularity and entitlement-policy version. Alpaca's `t` field
maps to market event time; no separate provider-processing timestamp is documented, so that mapping
remains `UNKNOWN`. A future adapter must assign receive and knowledge time locally while preserving
the existing causal ordering. Existing EODHD prospective shadow behavior is unchanged.

## BB-127 owner research datasets — 2026-09-01

Finance now records immutable noncanonical research dataset revisions and evaluates each declared purpose through `owner-research-eligibility-v1`. `CANONICAL ELIGIBILITY != RESEARCH ELIGIBILITY`, `OWNER APPROVAL != EXTERNAL RIGHTS VERIFICATION`, and `RESEARCH-ELIGIBLE != SUITABLE FOR EVERY EXPERIMENT`. Explicit denial and technical failure remain blocking; unresolved external evidence remains visible and owner-accepted only for compatible private research.

The existing BB-126 owner drop supports bounded XLSX packages without executing formulas, macros, external links or embedded content. Each `EXPORT_MANIFEST` historical sheet becomes a distinct research revision; workbook claims are cross-checked against cached sheet values. `CURRENT_METADATA` remains current snapshot evidence and cannot enter historical backtests. The existing deterministic daily engine can consume an eligible OHLCV research revision through an explicit lineage-bearing selector. Canonical readers and 13 promotion gates are unchanged.

## GOOGLEFINANCE GOOG owner intake — 2026-09-01

The first real owner package produced candidate `owner-drop-4891dca5274b57ca303e8d0d` from an immutable manually exported GOOGLEFINANCE ZIP. Its single matching embedded metadata sidecar was bounded and parsed as an owner claim. The catalog records `ApprovedByOwner` (policy meaning `APPROVED_BY_OWNER`), external rights `Unknown`, owner-declared `RAW`, canonical price basis `Unclear`, 3,126 accepted rows, one missing calendar session and zero canonical rows.

GOOG is not in the approved effective-dated mapping set, so ticker and owner-declared NASDAQ venue cannot establish historical identity. The candidate therefore remains `Rejected / BLOCKED`, independently of its otherwise valid OHLCV. Cross-source result is `InsufficientOverlap`; no EODHD/WIKI stitching occurred. Finance remains `RESEARCH / 0 SEK / NONE`.

## BB-126 owner-controlled dataset drop — 2026-09-01

The host path configured by `FINANCE_MARKET_DATA_DROP_PATH` is mounted read-only at `/finance-data/market-data-drop` in the API. An explicit `<dataset>.ready` marker claims a stable top-level CSV or ZIP-contained CSV; bytes are content-addressed and copied into the existing Finance quarantine before parsing. Same bytes and sidecar are idempotent, while changed evidence produces a distinct candidate.

The existing dataset catalog is the owner-readable result surface. It separates technical quality, historical identity mapping, overlap, provenance, rights and promotion eligibility. Sidecar statements remain unverified claims, `UNKNOWN` remains fail-closed, and all-pass owner evidence stops at `READY_FOR_EXPLICIT_PROMOTION_REVIEW`; no automatic canonical promotion was added. See the [owner runbook](../operations/runbooks/finance-owner-market-data-drop.md).

## BB-125 zero-cost historical-source qualification — 2026-09-01

Current first-party evidence leaves no candidate qualified for a bounded pilot. SimFin Free and
Alpaca Basic/free are `HUMAN CONFIRMATION REQUIRED`; Yahoo Finance/yfinance and Tiingo Starter are
not eligible for BigBrain's automated persistent canonical archive. Tiingo Starter explicitly
forbids durable storage, Yahoo requires prior permission for automated collection, and the
open-source yfinance client grants no Yahoo data rights. No provider request, account, credential,
adapter, candidate, canonical revision, runtime change or deployment occurred.

The existing entitlement/provenance boundary and BB-084 13-gate quarantine/promotion chain remain
authoritative. EODHD Free and WIKI stay independent; no provider histories are stitched. Finance
remains `RESEARCH / 0 SEK / NONE`. See the
[BB-125 report](../reports/features/finance/finance-bb-125-zero-cost-market-data-qualification-20260901.md).

## BB-124 anti-overfitting governance — 2026-09-01

`chronological-oos-walk-forward/v2` reuses BB-081 and reserves immutable chronological train, validation and holdout partitions with a 50-session embargo at both boundaries. Candidate parameters are all retained; selection uses validation evidence only; holdout is evaluated once after the rule is frozen. Existing persisted evaluations make repeated use explicit as `CONTAMINATED` rather than fresh OOS evidence. Insufficient partitions remain `INSUFFICIENT_DATA` with holdout `UNTOUCHED`.

The bounded `family-breadth-fail-closed-v1` rule requires broad positive validation behavior and a positive median before the selected candidate may reach holdout. It emits no p-value and is not DSR/PBO. Deterministic engineering controls cover no-signal noise, future-knowledge leakage, winner selection among noise, regime fragility and a deliberately causal positive series. All use BB-123's versioned conservative execution assumptions. `research-integrity-v2` requires both selection PASS and a fresh-at-selection/evaluated holdout. None of these states authorizes PAPER, LIVE, AUTO or execution.

## BB-123 deterministic execution realism — 2026-08-31

Historical research backtests now use `daily-next-session-open-v2` with an immutable `next-session-open-full-fill/v2` contract. Costs separately record fixed per-fill, per-share/minimum and proportional commissions; assumed full-spread; and adverse slippage. Spread is explicitly assumed because daily OHLCV contains no quotes. Buy fills add half-spread plus slippage; sells subtract them. Cash, whole shares, turnover, gross/net equity and benchmark behavior remain in the existing engine.

An intent may fill only on the exact next US session. Missing/invalid bars, zero quantity, insufficient cash, unavailable sale state and end-of-data produce durable rejection attempts rather than a later favorable fill. Daily aggregate volume is retained as input evidence but does not justify intraday participation or partial-fill claims, so fills remain explicitly full-liquidity assumptions. Old v1 runs remain readable and unchanged. BB-081's existing ladder consumes the same v2 contract; it is not a second simulator. Finance remains `RESEARCH / 0 SEK / NONE`.

## BB-122 historical security identity boundary — 2026-08-31

A deterministic 30-ticker WIKI feasibility cohort produced 3 `VERIFIED`, 17 `PARTIAL`, 5 `AMBIGUOUS` and 5 `UNRESOLVED` identities. SEC/issuer and exchange filings can establish selected issuer, venue, CIK and effective-event intervals, but current exchange directories cannot back-prove 2014–2016 membership. Price appearance/disappearance remains price coverage only—not IPO, listing, delisting, universe membership or corporate-action evidence.

The existing `CanonicalInstrument` and effective-dated `ProviderInstrumentMapping` model can represent a bounded mapping and already fails closed on missing/overlapping resolution. It has no durable structured CIK/source-document/event evidence chain, and WIKI intake remains deliberately bound to approved watchlist identities. BB-122 therefore assigns `STATE B`, adds no second security-master/provenance system and performs no promotion. `wiki-5713d7dccfa38f56` remains immutable at 3,722 rows/five instruments. Any future expansion requires a separately approved evidence-persistence design; Finance remains `RESEARCH / 0 SEK / NONE`.

## BB-121 WIKI recovery boundary — 2026-08-31

The retained WIKI artifact is `STATE A`: large and useful locally, so it must not be downloaded again. It is nevertheless only a 2014-01-02–2016-12-19 snapshot. Its 3,186 ticker strings and 2,155,310 accepted rows are price-history evidence; they do not themselves establish canonical security identity, venue history, listing/delisting, historical universe membership or point-in-time knowledge.

The five-symbol result is intentional. `FinanceDatasetIntakeStore` evaluates the whole candidate but promotes only rows whose ticker has an exact `EodhdCatalog.Watchlist` mapping. AAPL, JNJ, JPM and MSFT each contribute 748 raw snapshot rows and XOM 732; SPY/QQQ/IWM have zero. The resulting 3,722-row revision already covers all locally available WIKI sessions for every safely mapped symbol. Expanding to the other 3,181 tickers would require explicit historical instrument/venue mappings and a new immutable candidate/promotion decision; ticker text is not sufficient identity evidence.

All mandatory candidate gates remain authoritative. WIKI's public-domain/provenance, schema, OHLCV, duplicate-conflict, explicit survivorship limitation, corporate-action columns, retention and insufficient-overlap classification passed. The full artifact's `SurvivorshipUnknown` limitation remains; disappearing/appearing ticker strings are coverage observations only. Adjusted history remains unusable under BB-090's `ADJUSTED_SEMANTICS_INVALID` audit, while raw research remains reproducible.

Stooq remains `HUMAN CONFIRMATION REQUIRED`. Public historical pages do not constitute permission for automated acquisition, persistent private storage, backtesting, derived evidence or retention, and upstream supplier notices do not resolve those rights. No Stooq artifact or adapter is active.

## BB-120 historical evidence qualification — 2026-08-31

The authoritative external-file path remains `ExternalDatasetCandidate → QuarantineArtifact → ValidationEvidence → PromotionDecision → CanonicalDatasetRevision`. It already supports bounded CSV and ZIP-contained CSV, multi-year evidence, SHA-256 revisions, restart/idempotency, OHLCV-v1 and `cross-source-comparison-v1`; all 13 `dataset-promotion-v1` gates must pass. Generic gates cover integrity, license, provenance and entitlement/retention. Equity-specific gates cover field/price-basis semantics, session/date-time, OHLCV, duplicates, symbol mapping, survivorship, corporate actions and source overlap. Unknown rights or semantics remain manual review and cannot become canonical.

The current EODHD product is `Free`: 0 SEK, 20 calls/day and approximately one year of EOD history. Current first-party documentation places deeper history and Bulk EOD in paid products. The existing private non-commercial research/storage grant remains active-subscription scoped; redistribution is prohibited and post-expiry deletion remains mandatory. Free access to delisted instruments or separate splits/dividends capabilities is not proven and is therefore `UNKNOWN`/disabled. No paid capability was activated.

BB-120 found no missing technical capability needed for a qualified longer-OHLCV source and no newly qualified source. WIKI remains the sole promoted external-file revision; the Zenodo/Yahoo-derived artifact remains manual review. SEC EDGAR and Eurostat are credible zero-cost first-party sources for filings/reference and macro/statistical evidence respectively, but neither is a longer daily-OHLCV source compatible with this intake contract. FRED/ALFRED, Riksbank and ECB are already implemented behind source-specific macro adapters. No acquisition, pilot, canonical mutation, code change or deployment occurred.

## BB-119 authoritative readiness semantics — 2026-08-31

Finance readiness is a conjunction, not one vague `READY` flag. The read model separately exposes whether durable historical market/feature evidence exists; whether the pinned scheduler date is an eligible market session; whether all eight configured instruments are exact-session complete; whether an exact compatible feature lineage exists; whether scientific, resource, recovery/operations, maintenance and single-flight gates permit a run. The scheduler may run only when every required gate passes.

On a non-research day, historical evidence remains valid while `currentSessionRequired=false`, `requiredResearchDate=null`, current-session readiness is `NOT_REQUIRED_NON_RESEARCH_DAY`, feature lineage is `NOT_REQUIRED` and current instrument count is not applicable. On an eligible session, `universeIncomplete`, `featuresNotReady` and `featureLineageIncomplete` retain their existing fail-closed meanings. Operations consumes this same live projection rather than reverse-engineering data readiness from the latest opportunity reason.

BB-119 also makes Sentinel restart-safe for its configured Unix socket. Sentinel remains the only source for CPU, memory and configured-disk evidence; Finance invents no metrics and the governor still applies `BLOCK > DEFER > ALLOW`. No research run is triggered by status inspection.

Runtime verification at 2026-08-31 13:00 UTC confirmed historical evidence available, a non-research day with no required current session/lineage/universe count, matching operations semantics, no active run and governor `ALLOW` from a healthy fresh CPU/memory/configured-disk snapshot. Sentinel, API and Web were healthy; opportunities remained 10 and autonomous runs/experiments remained 0.

## BB-118 current deployed baseline — 2026-08-31

Finance is deployed in `RESEARCH` with budget `0 SEK` and execution authority `NONE`. Real trading is impossible: there is no broker, order contract, paper executor, LIVE mode or AUTO trading. Autonomous research is not autonomous trading; signals, candidate evidence, backtests, shadow predictions and BB-089 risk verdicts are research evidence only.

The current implemented chain is provider/entitlement-aware EODHD Free SQLite/WAL memory and immutable replay; `core-daily-v1` features; deterministic buy-and-hold/SMA10-20/momentum20 backtests; chronological OOS/embargo/walk-forward/parameter and cost sensitivity; WIKI plus FRED/Riksbank/ECB macro/vintage evidence; prospective shadow outcomes and research-only risk evaluations; bounded autonomous-research, scheduler, resource-governor and operations/recovery foundations. BB-089 delivers a research-only risk foundation, not the complete execution-grade BB-053 Hard Risk Engine. Paper execution, portfolio/trading controller, broker security adapter, execution verification/reconciliation, manual/live/limited-auto/AUTO and Brain trading integration remain unimplemented.

Read-only appliance inspection at 2026-08-31 12:04 UTC found: recovery healthy/clean; EODHD cadence enabled/healthy with last success and latest canonical session 2026-08-28; maintenance pause false; operations waiting/no attention/no active run; scheduler enabled/not running with 10 opportunities and latest `Skipped / nonResearchDay`; 0 autonomous runs and 0 experiments; governor `Defer / metricsUnavailable`. Persistent evidence counts are 105 market revisions, 29,890 observations, 16 feature revisions, 797 backtests, 25 robustness evaluations, 288 shadow predictions, 240 outcomes and 240 risk evaluations. Latest feature revision has 44,520 values; aggregate feature-value count is not exposed. Schema version is 93 (1/90/91/92/93). Exact current entitlement-end/deletion deadline is not exposed by the responsive status endpoints; the canonical active-account/subscription-only EODHD policy and one-month post-termination deletion duty remain authoritative.

Known current inconsistency: scheduler readiness reports `dataReady=false`, `universeIncomplete` and 0/8 instruments while operations reports `dataReadiness=READY`; governor separately lacks metrics and defers. Resolve this read-model contradiction before relying on unattended eligibility. Do not trigger research to diagnose it. The next owner decision is either A) strengthen scientific evidence/anti-overfitting first (recommended because evidence remains insufficient), or B) continue BB-053 execution-grade Hard Risk foundation while remaining RESEARCH-only.

The sections below preserve the chronological implementation history. Earlier statements such as provider absent, synthetic-only, startup-only cadence or scheduler default-off are historical slice truth and not the current appliance state.

BB-088 replaces the startup-only acquisition/shadow passes with one lightweight prospective cadence.
After BB-083 recovery, it checks local state every 30 minutes; EODHD requests are allowed only on
weekdays after 22:00 UTC and at most one successful provider cycle per UTC day. The existing adapter
caps retries at two with exponential backoff. Every cycle safely rebuilds deterministic features,
evaluates already-genuine outcomes and inserts eligible new predictions exactly once. Weekend,
holiday/no-new-session and restart are normal states; clock failure blocks new temporal evidence.

Read-only `/api/v1/modules/finance/overview` and `/finance/cadence/status` drive a human hierarchy:
actual watched-market breadth, transparent current strategy agreement, prospective results, then
the existing technical evidence under Details & research. `TargetLong` maps to POSITIVE and
`TargetFlat` to NEGATIVE research posture; ties/disagreement map to NEUTRAL and remain visibly
counted. These are not recommendations or orders. Graphs require at least two evaluated source
sessions and use an explicitly labelled equal-weight shadow-decision basket, never actual P/L.

BB-087 adds a persistent prospective shadow journal over approved EODHD current EOD. After BB-083 recovery and clock sanity, an idempotent source-state worker evaluates unchanged strategies against causal `core-daily-v1` features. Predictions pin knowledge cutoff and revision/version lineage; a later eligible source session appends an outcome. Old sessions whose future is already knowable are never labelled prospective.

Read-only `/api/v1/modules/finance/shadow/{predictions,scorecard,status}` surfaces and the Shadow research panel distinguish pending/evaluated prospective evidence from historical backtests and label small samples `BOOTSTRAPPING`. All records are `RESEARCH`; there is no broker, order, PAPER, LIVE/AUTO, recommendation or parameter-learning path. EODHD-derived shadow rows share provider deletion scope and are not placed in indefinite public-domain backup.

BB-086 adds no runtime capability: the bounded SPY/QQQ/IWM search failed closed before acquisition.
WIKI lacks all three ETF tickers; candidate host licenses did not cure underlying Yahoo/PiTrading/
undocumented exchange provenance, and Stooq remained technically blocked. Existing current EOD,
WIKI archive, quarantine, revisions, derived evidence and backups are unchanged. Prospective
shadow observation remains future read-only RESEARCH and immutable predictions may not self-modify.

BB-085 adds `FinanceDataProtectionStore`, maintenance-only backup/verify/restore/corruption
commands and `GET /api/v1/modules/finance/backups`. Backup selection is by provider/product/
policy plus candidate rights/provenance, not by shared database or symbol. COMPLETE manifests
are the only restorable state. Web shows sanitized read-only protection status; no delete,
restore or arbitrary backup control is exposed.

BB-084 adds read-only dataset state and a trusted maintenance-only intake workflow. External
CSV/ZIP artifacts remain quarantined until all `dataset-promotion-v1` gates pass. Web/API users
cannot submit URLs. WIKI historical archive and EODHD current EOD remain separate revisions;
the feature engine defaults to EODHD-only or an explicitly selected exact revision set.

BB-083 gates automatic workers behind recovery. EODHD records request start durably; an
unfinished request becomes interrupted, publishes no partial revision and suppresses same-day
symbol retry. Derived builders consume committed state. Future LIVE must force
`RECONCILIATION_REQUIRED` after unclean startup; no execution authority exists.

Status: M1 plus real EOD/archive memory, derived research evidence and BB-085 provider-tagged
data protection are implemented and runtime-verified. Finance is
read-only RESEARCH and has no broker connection, executor or external order capability.

Finance is a future first-party BigBrain module for research, simulation and eventually
policy-governed trading. It owns Finance domain state and must not read another module's
store. It starts inside the modular monolith; process isolation requires a later measured
security or workload need and an accepted ADR.

## Responsibilities

- Market Data and Market Observer normalize versioned historical/live observations.
- Strategy Engine produces deterministic, testable evidence.
- regime classification may enable, disable or weight strategies.
- Portfolio Engine models cash, positions, exposure and current equity.
- Risk Engine enforces hard policy below every proposer.
- Trading Controller is the only application boundary for order-related capabilities.
- Broker Adapter translates typed requests without exposing vendor contracts upstream.
- Execution Verification and reconciliation compare internal state with broker truth.
- Decision Journal records an append-oriented reconstruction chain.
- Finance UI presents state, previews, evidence, risk and emergency controls.

## Implemented M1 foundation

- `Money`, `Price`, `Quantity` and `Percentage` use `decimal` and reject invalid values.
  Currency is an explicit normalized three-letter value. Money rounds only through an
  explicit midpoint-to-even operation; domain values otherwise retain decimal precision.
- Instruments, venues, quote/OHLCV candles, timeframes and market observations are
  provider-neutral. Persistent/domain timestamps must use `DateTimeOffset` UTC; market,
  observation, evaluation and decision times remain separate for future latency metrics.
- `IFinanceStrategy` accepts verified observation/context and returns only a versioned
  evaluation/signal. It cannot return or submit an order.
- Risk and policy results are separate and default to `Missing`; missing or rejected data
  fails closed. A candidate becomes only a paper intent when both accept and mode is PAPER.
- The in-memory journal records NO TRADE and REJECTED as well as accepted paper intent,
  retaining observation, evaluation, decision and correlation identifiers.
- Paper order/fill, position and result are domain records only. No paper executor,
  persistence or external adapter exists.
- Finance is registered in the existing module registry with status `Research`, no widget
  and only `finance.research.read`.

The deterministic reference pipeline and fixture strategy exist to test architecture,
not as investment logic or evidence of profitability.

## Implemented BB-045 provider-neutral slice

- `MarketDataUse` defines LiveDisplay, HistoricalAnalysis, Backtest, WalkForward,
  PaperTrading, StrategyTraining, DerivedMetrics and LongTermStorage without loose strings.
- Entitlement policies bind ID/version, provider/product, safe evidence reference, UTC
  validity, per-use decisions, persistence, post-subscription retention and deletion.
- The evaluator returns effective allow/deny, original Allowed/Denied/Unknown, stable
  reason code and policy reference. Missing, unsupported, product-mismatched, expired,
  denied or unknown scope fails closed.
- Immutable dataset revisions and provenance envelopes bind checksum, adapter/schema,
  UTC source/retrieval time, instrument/venue, policy, quality and raw/derived lineage.
  Derived provenance requires input revisions and receives no automatic entitlement.
- `CanonicalInstrument` provides a stable BigBrain ID, Equity/ETF type, currency, venue,
  MIC, lifecycle and validity independent of any current ticker. Provider/product/symbol
  mappings use inclusive `valid_from`/`valid_to`; rename boundaries are historical and
  overlapping mappings for one instrument/product/MIC fail configuration.
- Synthetic input contracts normalize without IO into decimal daily OHLCV or separately
  typed cash-dividend/stock-split actions. Raw/adjusted basis, immutable revision and policy
  identity survive normalization; split ratios are exact positive rationals.
- Stable quality codes explain missing/ambiguous mappings, invalid ranges/volume/currency,
  duplicates and conflicts. Within one revision an exact duplicate is ignored with a
  finding; a conflicting duplicate is rejected and never overwrites the first observation.
- `MarketSession` separates local trading date from UTC instants and represents only
  explicit Trading, Closed or Unknown knowledge. Fixture calendars carry venue/MIC,
  timezone and evidence; `TimeZoneInfo` performs conversion and invalid/ambiguous DST
  local times fail rather than being guessed.
- Gap classification keeps ExpectedClosure, MissingObservation, ProviderGap,
  InvalidObservation and UnknownSession distinct. Only explicit provider-gap evidence may
  classify a generic absence as provider-specific; no prices or volumes are fabricated.
- Deterministic historical replay binds exactly one dataset revision and emits ordered
  session, quality, observation and corporate-action events inside a supplied UTC range.
  It uses observation availability timestamps and historical effective-date symbols;
  future observations/actions/mappings do not leak into an earlier replay window.
- Immutable revision assembly inherits members through an explicit parent, adds new facts
  append-only and replaces an active member only through a correction with original and
  replacement IDs, reason/evidence and exact UTC availability. Replacement preserves the
  logical observation identity while its immutable source-revision provenance remains.
- The catalog requires a linear acyclic supersession chain and selects the latest revision
  whose creation/availability is `<=` the supplied knowledge boundary. Exact old revision
  lookup never changes after later corrections. Member/correction output order is ordinal
  and independent of input collection order.
- `HistoricalDataAcquisitionRequest` and immutable acquisition batches bind future adapter
  output to exact provider/product, instrument/reference/MIC, date range, daily/raw-adjusted
  scope, UTC acquisition, timezone, pagination, provenance, policy and destination revision.
- The acquisition gate requires explicit HistoricalAnalysis, Backtest, DerivedMetrics,
  LongTermStorage and persistence permission before calling an adapter. Missing, unknown,
  denied or mismatched scope returns a stable denial. Fixture authorization is restricted
  to unmistakable `SyntheticFixture`/`Synthetic-`/`fixture:` evidence.
- The synthetic ingestion pipeline deterministically deduplicates identical batches and
  overlapping observations, rejects conflicting batch identity, calls the existing
  canonical normalizer, carries explicit gaps into replay evidence and delegates correction
  membership to the existing immutable assembler. Its journal contains policy/deletion,
  counts, findings and result revision, never authentication material.
  Journal quality findings aggregate normalization findings and the current acquisition's
  deduplicated explicit gap evidence, preserving finding code and revision-member identity.
  Gap findings do not increase accepted/rejected/duplicate observation counts; inherited
  revision gaps are not reported as newly acquired evidence.
  `AcquisitionJournalEntry.SummarizeQuality()` derives code-ordered finding counts and
  distinct observation-identity counts per code from that journal only. Repeated findings
  remain counted; identities may appear under multiple codes and include explicit gaps.
  It neither totals rejected bars nor certifies completeness when empty. Raw findings,
  observation counters and immutable revisions remain unchanged; the summary is computed
  on demand, with no additional persisted field or migration.
- `HistoricalDatasetManifest` binds exact revision membership to deterministic SHA-256,
  schema/storage versions, scope and coverage, acquisition and entitlement evidence,
  counts, correction lineage and retention/deletion obligations without credentials or
  provider payloads. Only complete manifests may be appended.
- `IHistoricalDataPersistence` defines exact revision, range bar, corporate-action,
  quality/gap, lineage, integrity, provider/product/policy enumeration and scoped deletion
  operations. Its in-memory implementation is a fixture correctness reference: immutable,
  idempotent for identical input, conflict-rejecting and atomic at its public boundary.
- Scoped deletion removes affected fixture payload/revisions while preserving a sanitized
  receipt with scope, deleted revision IDs, manifest fingerprints and policy evidence. It
  neither deletes unrelated revisions nor retains prices/actions as an audit workaround.
- `LiveMarketObservation` represents snapshot/five-minute/daily current evidence with
  canonical/provider/symbol/MIC identity, decimal OHLCV, explicit freshness/delay, session,
  quality/correction, stream/revision, policy/provenance and acquisition-journal reference.
  Event, provider, received and knowledge time are separate UTC facts; causal ordering and
  delayed-versus-realtime labels fail closed.
- `SyntheticLiveMarketFeed` emits deterministic fixture deliveries without wall-clock wait
  and preserves out-of-order event time, duplicate/correction evidence, missing observations,
  session boundaries and provider outages. Its entitlement gate requires explicit analysis,
  walk-forward, training, derived, storage and persistence rights.
- The only shadow rule is named `TEST-SYNTHETIC-MOMENTUM-NON-TRADING`. It sees only evidence
  known at evaluation time and creates a strategy/config/feature/risk/build-bound immutable
  prediction. A separate outcome later records gross/net return, favorable/adverse excursion,
  volatility and hypothetical costs. Metrics never mix full strategy-version keys.

The domain implementation has no network, production persistence, durable logging or
provider SDK. The benchmark tool performs bounded temporary JSONL/SQLite IO using only the
synthetic `ExampleData`/`Synthetic-EOD-Personal` fixtures and deletes its temporary files.

Production exchange-calendar resolution is deliberately absent. Only supplied fixture
knowledge can establish trading or closure; unknown dates remain unknown.
Renamed, inactive or delisted instruments remain historically addressable by canonical ID;
future backtests must resolve the provider reference at the historical session date.

This replay primitive is not the M3 backtest engine: it has no strategy, portfolio,
position, fill, fee, slippage, P&L, risk expansion, paper executor or order capability.

The shadow-learning fixture is likewise not PAPER or a production strategy. “Learning” in
this phase means observe → record → measure → compare → score → build evidence. It cannot
rewrite strategies/risk, promote versions, deploy code, allocate capital or create orders.

## Measured persistence direction (not activated)

The verified model requires future storage to support append-oriented revision metadata,
immutable member bodies, parent/supersession links, original→replacement correction chains,
UTC event/availability indexes, canonical observation identity, provider/product/policy
provenance, deterministic revision membership queries and entitlement/deletion metadata.
The 2026-08-11 repeatable benchmark compared JSONL and SQLite at 2,520, 126,000 and
1,260,000 deterministic rows. At the largest scale JSONL used 155,992,420 bytes and wrote
in 793.331 ms but required 153.477 ms for a 100-row instrument range scan. SQLite used
356,208,640 bytes and wrote in 9,674.985 ms, while the indexed range query took 0.053 ms
and transactional publication protected completeness. These single-host measurements are
architectural evidence, not precision promises.

The recommended direction is immutable append-oriented payload files with content hashes,
plus SQLite for transactional manifest publication, indexes, lineage and deletion scope.
Confidence is medium: backup/restore, concurrency, cancellation deletion across backups and
the exact payload format still require bounded validation before an ADR or product store.
No Finance migration, production database or retained provider payload is activated.

## Deliberately deferred

Persistence is deferred until its ownership, retention and journal integrity requirements
are designed. No migration or existing data store was changed. Custom Finance API/UI,
external market data, indicators, production strategies, full risk policy and paper
execution belong to later milestones.

## Market-data research baseline

BB-046 recommends daily raw OHLCV plus separately versioned corporate actions for a small
US/Nordic allowlist. Twelve Data is the primary EOD candidate because documented coverage
includes Nasdaq Stockholm; Tiingo and Massive remain US-specialized alternatives. No
provider is selected or activated. BB-071 now contains direct human evidence that the
submitted private use has storage and post-termination retention rights on a qualifying
Twelve Data Personal plan. Basic/free is insufficient, so cost-first comparison must
resolve Alpaca Basic/free IEX before a paid choice.
ADR 0021's provider-neutral direction is Accepted; that acceptance does not activate a
provider. See [provider selection](../architecture/finance/market-data-provider-selection.md).

BB-072 re-evaluated ten zero-cost/free-adjacent source products on 2026-08-11. No exact
product passed the complete local-retention, personal non-display backtesting, derived-use
and termination gate. EODHD Free Starter is the best conditional evaluation lead but is
limited to one year and requires deletion after expiry; Twelve Data Basic is the strongest
Nordic technical lead but its exact rights remain incomplete. The current decision is
`DO NOT INGEST YET`; see the
[BB-072 report](../reports/features/finance/free-historical-data-source-research-20260811.md).

The consolidated 2026-08-11 historical/live gate conditionally prefers Twelve Data Basic
as one provider for a tiny US-only bootstrap/current experiment. Its 800 credits/day and
8/minute make rate allowance, not disk, the first bottleneck. This is not authorization:
durable retention, forward-testing/derived-artifact scope, exchange restrictions and
termination deletion require written evidence and explicit owner approval. Nasdaq Nordic
delayed files do not pass the value-added-use gate. See the
[combined evaluation](../reports/features/finance/finance-free-market-data-provider-evaluation-20260811.md).

The former BB-071 State B is superseded for Twelve Data Personal. Human evidence supports
the submitted local storage/retention, research/testing, post-termination raw/derived/audit
retention and owner-personal-funds data use. It does not cover Basic, redistribution,
commercial/paying-subscriber, customer/third-party or materially different use. Twelve Data
is an entitlement-cleared paid fallback only; see the
[human confirmation report](../reports/features/finance/finance-twelve-data-human-entitlement-confirmation-20260811.md).

Finance applies “collect once, reuse when permitted” and free-first/cost-aware selection.
Every raw dataset and derived artifact carries provider, dataset/revision, retrieval,
instrument, quality and entitlement provenance. Allowed purposes are explicit; unknown or
expired rights fail closed. Derived metrics are not presumed exempt from provider terms.
The full model, decision/outcome evidence graph and bounded self-hosted storage direction
are defined in [market-data memory and provenance](../architecture/finance/market-data-memory-and-provenance.md).

The current product-owner constraint is stricter: external market-data budget is exactly
**0 SEK** until explicitly changed. BB-075's fresh sweep did not clear any exact free source.
Alpaca Basic/free IEX and EODHD Free Starter require human clarification; no account, key,
adapter or real data exists. Twelve Data Personal remains an inactive paid fallback. The
production observation reader stays fail-closed and now names the current zero-cost gate
rather than the superseded BB-071 State B.

BB-076 adds a narrower product-owner risk-acceptance class for legitimate zero-cost,
private, read-only personal research. Authorization is capability-specific and records the
evidence class, source/product, rationale and owner-acceptance version. Explicit negative
terms, paid requirements, prior permission and technical access controls remain blocking.
The first Stooq daily-download smoke encountered a JavaScript verification control; it was
not bypassed, so production remains no-provider/no-real-data.

BB-077 adds the first provider implementation behind the existing read-only boundary:
current `EODHD Free`, limited to one year of daily EOD for the eight-symbol US watchlist.
It is disabled without an API token plus explicit active-account/enable flags. Provider JSON
stops at the adapter; SQLite WAL and content-addressed raw payloads preserve canonical IDs,
provider symbols, MIC, raw OHLC, adjusted close, split-adjusted volume, policy, acquisition
time, checksum and revision. The read model/UI labels it REAL EOD/delayed, never live.

Retention is first-class: active-account use is allowed; verified termination blocks new
acquisition/replay and starts a one-month deadline. Preview enumerates raw payloads,
normalized rows, revisions and indexes; exact owner confirmation executes scoped deletion
and retains only a sanitized receipt.

BB-078 activated the configured Free credential without disclosing it. Eight bounded EOD
requests populated the production volume with 2,008 real observations for the complete
watchlist, eight payloads and eight immutable per-source revisions covering 2025-08-11 to
2026-08-10. Restart left journal request count unchanged at eight and preserved the memory;
the API/UI now renders REAL EOD/delayed data. Sanitized maintenance evidence can report
catalog counts and replay checksums without provider payloads or secrets.

BB-079 adds the provider-neutral `core-daily-v1` feature engine above canonical memory.
Exact market revision IDs plus versioned definitions/engine create immutable SQLite feature
revisions; raw close/OHLC is never mixed with adjusted close, warmup is explicit and every
value preserves causal knowledge time. The first real revision
`feature-5d0397a53d094a2f` holds 42,168 values (39,616 available, 2,552 warmup) from all eight
BB-078 source revisions. `GET /api/v1/modules/finance/features` provides bounded read-only
definition/latest/history inspection with an optional UTC `knowledgeAsOfUtc` causal cutoff,
and Web displays a compact indicator subset. These are
measurements, not recommendations. EODHD retention/deletion covers dependent feature rows,
revisions and indexes.

BB-080 adds the first production research-backtest capability. `daily-next-session-open-v1` consumes only exact immutable market and feature revisions, causally visible features and current simulated cash/long position state. Buy-and-hold/v1, SMA crossover/v1 and momentum/v1 return research intents only. Whole-share equal initial allocation, explicit zero/conservative cost models and seed participate in immutable run identity. SQLite retains event journal, simulated fills, equity/drawdown and metrics; `/api/v1/modules/finance/backtests` and run detail are read-only. EODHD deletion covers all dependent backtest evidence. There is no mutation endpoint, broker order, PAPER/LIVE mode or recommendation.

BB-081 adds `chronological-oos-walk-forward/v1`. Exact lineage plus split/embargo, fixed walk-forward, bounded diagnostic grid, cost ladder, sufficiency thresholds and `transparent-robustness-score-v2` create immutable evaluation IDs/checksums. `/api/v1/modules/finance/robustness` and exact detail are bounded read-only surfaces. A 50-session embargo isolates the current maximum feature lookback; test evidence cannot influence train runs or parameter selection. SQLite owns evaluation/window/sensitivity evidence, all of which inherits EODHD deletion scope. Numerical score labels never override `INSUFFICIENT_DATA` and grant no trading authority.

BB-082 rechecked longer zero-cost history on 2026-08-12. No provider passed both the
entitlement and technical-access gates: Stooq presented a JavaScript verification control,
EODHD Free remained bounded to roughly one year, and qualifying Alpha Vantage/Nasdaq Data
Link history required payment. The module therefore has no second provider, cross-provider
merge, overlap state or long-history revision. Existing provider-specific EODHD retention
and all derived lineage remain unchanged.

Conceptual read capabilities include portfolio, positions, pending orders, market data,
trading/risk state, daily P&L and history. Future mutation capabilities may include an
order preview, exact approved submission, cancellation and position close. Names and
HTTP contracts are intentionally not frozen by M0.

## Decision and trust flow

BB-089 makes the first Hard Risk Engine slice operational for new prospective RESEARCH decisions.
Shadow prediction identity is preserved and linked to a separate immutable risk evaluation; a
positive signal denied by risk remains `TargetLong + DENY`, never rewritten to neutral. Policy and
evaluations are read through `/api/v1/modules/finance/risk/status`, `/risk/policy`,
`/risk/evaluations` and `/risk/evaluations/{id}`. All surfaces are GET-only. Existing BB-087
predictions predate this engine and are not retroactively labelled as contemporaneously approved.

ResearchCapital is deterministic hypothetical simulation capital, not account cash, portfolio
value or buying power. v1 caps one instrument at 5% and rejects requests above 10%; `REDUCE` emits
requested/allowed/risk-adjusted research exposure, never broker quantity. Aggregate portfolio,
sector and spread gates await trustworthy evidence. Risk evaluations inherit source retention;
sanitized halt audit may remain independently.

## BB-092 bounded autonomous research

`finance-research-signals-v1` is a code allowlist over existing immutable feature values; it stores no expressions or executable user code. `POST /api/v1/modules/finance/research/autonomous/run` accepts only an idempotency key and a server-clamped experiment limit of 1–3. `GET /api/v1/modules/finance/research/autonomous` returns the high-level snapshot and latest run. Bounded read-only history is available at `/research/autonomous/runs`, `/runs/{runId}`, `/experiments` and `/experiments/{experimentId}`; catalogs use offset/limit (maximum 100), deterministic newest-first ordering and allowlisted filters only.

Run start is a durable SQLite single-flight transaction: one global run may be `Running`, irrespective of idempotency key. A same-key call returns the original running, completed or failed result; a different key receives `409 finance.research.alreadyRunning` while the lease is occupied. On startup, stale work becomes a complete recovered `FAILED` audit record before new work can start. `research_run_experiments` preserves explicit run lineage for partial and reused experiments. Per-experiment parameter attempts are immutable and family attempt totals are their actual sum, distinct from experiment count. Global and per-run verdict counts separately report rejected, inconclusive, not evaluable, promising and challenger outcomes.

Evidence selection consumes only the exact IDs/checksums returned by the current robustness build. It verifies the latest feature revision, its complete normalized source-market lineage, persisted evaluation/result identity, relational completeness, and the approved `momentum/v1` plus `sma-crossover/v1` identities. Both current families must exist before experiment creation. Older evaluations are never substitutes; incomplete or conflicting current evidence returns `409 finance.research.currentEvidenceUnavailable` and remains a durable failed-run audit result.

## BB-093 bounded research scheduling

`Finance:ResearchScheduler` is explicitly disabled by default. When enabled, `finance-research-scheduler-v1` checks hourly for one 02:00 UTC opportunity covering the previous completed US market-session date. The hour follows the normal 22:00 UTC provider window; the scheduler itself performs no acquisition and does not touch prospective shadow cadence. It uses only the latest/current opportunity after downtime, so missed days never create a catch-up storm.

Each `finance-research-scheduler-v1:yyyy-MM-dd` identity has one durable SQLite journal row and is also the BB-092 idempotency key. Recovery/data-not-ready/manual-research-busy are bounded `Deferred` states; non-session dates are `Skipped`; current-evidence or research failure is durable `Failed`. Restart reconciles the linked BB-092 run without duplicating experiments. `GET /api/v1/modules/finance/research/scheduler/status` and `/history` are read-only; history uses offset/limit up to 100. See ADR 0034. Final continuous-operation hardening remains future work.

## BB-094 scheduled-research resource governor

Scheduled work passes `finance-research-resource-governor-v1` after recovery/readiness and before opportunity claim. It reuses the Sentinel-backed system-metrics abstraction and evaluates a single snapshot: CPU ≥80%, memory ≥85% or available memory below 1,024 MiB defers; configured-disk free space below 10 GiB defers and below 2 GiB blocks. Missing, stale (>5 minutes), future-dated or failed critical metrics defer fail-closed. Multiple sorted reasons and compact metrics are journaled with the opportunity; no telemetry stream is retained.

Temperature and service-activity gating are explicitly unsupported because no trusted current contract exists. The scheduler stays disabled by default, manual BB-092 runs remain outside this unattended-work gate, and fixed experiment limits are unchanged. `GET /api/v1/modules/finance/research/governor/status` is read-only. See ADR 0035.

## BB-095 autonomous research operations

`finance-research-operations-v1` derives operational state from cadence, readiness, scheduler journal, governor audit, BB-092 runs and System Recovery. It stores only low-frequency scheduler liveness/failure-streak fields and unique operational incidents. Three consecutive true operational failures require attention; scientific rejection and ordinary data/resource deferrals do not. A completed scheduled cycle resets the active streak without deleting history.

Startup reconciliation preserves every experiment and repairs Started opportunities from their existing deterministic run identity. Enabled scheduler inactivity beyond 180 minutes or a data/resource wait beyond 24 hours becomes degraded. `MaintenancePaused` is deployment configuration, false by default, and prevents new scheduled work without history deletion or catch-up. Status and incidents are read-only at `/api/v1/modules/finance/research/operations/status` and `/incidents`. Existing WAL, transactions and startup `quick_check(1)` remain authoritative; no periodic full integrity check or forced checkpoint was added. See ADR 0036.

The scheduler's readiness gate is universe- and lineage-complete. For the current BB-092 families, the research universe is the eight instruments in `EodhdCatalog.Watchlist`. Each must have canonical evidence exactly through the required US market session. The selected feature generation must cover the same date, contain feature rows for every instrument, and have a normalized source-revision set exactly equal to the canonical observations selected through that date. `universeIncomplete`, `featuresNotReady`, and `featureLineageIncomplete` remain bounded, retryable deferrals. The scheduler never invokes acquisition or feature generation. Older deferred opportunities become explicitly `Skipped/superseded` when a newer opportunity is considered; missed research is not backfilled.

`research-integrity-v1` requires sample, held-out OOS/excess, expanding walk-forward, explicit hypothetical costs, revision lineage, attempt accounting, complexity and the existing robustness result. DSR and PBO/CSCV remain honestly not evaluable. A Challenger has no prospective, champion, risk or execution authority. Macro, background scheduling and negative controls are not used in v1; see ADR 0033.

```text
Strategy or AI proposes
        ↓
Risk Engine validates
        ↓
Policy permits or denies
        ↓
Trading Controller executes
        ↓
Broker Adapter communicates
        ↓
Execution Verification reconciles broker truth
```

Strategy agreement is evidence, never authorization. A successful API response is not
proof of execution. Uncertain results are reconciled and never blindly retried.

The future Autonomic layer uses Finance capabilities through the Trading Controller.
It cannot access broker credentials, the broker adapter or Finance storage directly,
and it cannot override risk, approval, mode or audit policy.

Finance does not freely “learn” into production. Evidence flows through collection,
measurement, backtest, validation, PAPER, review and explicit promotion. A new model,
parameter or strategy version has no live authority merely because historical metrics
improve.

## Product behavior

BB-074 implements an earlier read-only observation surface, distinct from the future
trading UI below. Finance owns `FinanceObservationSnapshot` and
`IFinanceObservationReader`; `GET /api/v1/modules/finance/observation` returns sanitized
RESEARCH safety, entitlement, watchlist, freshness/session/quality/data-kind and historical
memory metadata. `SafeDefaultFinanceObservationReader` returns no authorized provider,
BB-071 pending, denied ingestion/storage, no prices and no durable memory. The eight-symbol
US list is configured research scope, not authorization. Web renders explicit empty/error/
synthetic/stale/gap states and a textual, gap-aware SVG chart. It has no provider DTO,
credential, broker, order or mutation, and no synthetic runtime feed starts implicitly.
API and Web were deployed and technically runtime-verified 2026-08-11. Runtime returned the
safe default (RESEARCH, provider none, entitlement pending, all authority flags false,
eight unpriced watchlist entries, zero observations and no configured persistence), and
headless mobile/desktop verification found no external requests or blocking layout errors.
This is not a manual product-owner UI approval.

The UI will expose portfolio, equity curve, positions, pending orders, P&L, signals,
strategy performance, journal, risk and broker health. PAPER and LIVE must be visually,
semantically and accessibly unmistakable. A prominent STOP ALL TRADING control is
planned. Frontend state is never authoritative for mode, risk or execution.

See the [master roadmap](../architecture/finance/master-roadmap.md) and the proposed
[Finance boundary ADR](../adr/0017-finance-policy-governed-trading-boundary.md).
# BB-090 macro research boundary (2026-08-16)

Macro Memory is a separate Finance domain in the existing SQLite store, not an OHLCV extension and not an EODHD persistence responsibility. Pack v1 is `DFF`, `DGS2`, `DGS10`, `CPIAUCSL`, `UNRATE`; spread is derived. Observation/reference time and UTC knowledge time are distinct. Current-history CSV is revised-history exploratory unless an ALFRED vintage proves point-in-time availability. `macro-context-v2`, `market-regime-v2` and `us-equities-ny-v1` are deterministic/versioned. Point-in-time historical grouping uses the respective session close and latest available vintage per reference period. Revised-history grouping remains exploratory. Macro context is explanatory only and cannot select or mutate strategies. Missing macro data degrades macro read models only.

BB-090 closure adds one ordered Finance schema coordinator (`1,90,91,92`), Macro candidate quarantine/evidence, and secure optional `Finance:Fred` configuration. Runtime environment names are `FINANCE__FRED__ENABLED` and secret `FINANCE__FRED__APIKEY`; read models disclose only the booleans. Official vintage acquisition is bounded to first-party `api.stlouisfed.org` and CPIAUCSL/UNRATE. `POINT_IN_TIME_CAUSAL` queries never fall back to revised history.

Finalization runtime evidence uses official `fred/series/observations` JSON `output_type=2`. Vintage columns encode series plus vintage date; Finance validates that identity, derives closed real-time intervals from successive columns and uses the next UTC day at 00:00 as conservative knowledge time because the authority supplies a date rather than a release hour. Production point-in-time revisions `fred-9300bb944c8c319d` (CPIAUCSL) and `fred-5800c2de8f2ef185` (UNRATE) each contain 36 bounded observations for reference periods 2020-01 through 2020-03 and coexist with the unchanged revised-history revision. Repeating the same acquisition returns the same revision IDs and counts.

Adjusted-price research requires an explicit revision capability. Production audit v1 found 24 EODHD revisions with valid raw+adjusted source semantics and one preserved WIKI revision (`wiki-5713d7dccfa38f56`) with invalid historical adjusted semantics; raw research remains valid. Hard Risk universe and strategy approval are Finance policy configuration rather than EODHD or strategy branches. UI risk is matched only by prediction ID and aggregates exact multiple verdicts conservatively without hiding disagreement.

# BB-091 European macro/FX boundary (2026-08-17)

Macro Memory migration 93 adds provider-neutral provider/region/unit/frequency and explicit FX base/quote metadata. The bounded packs are Riksbank `SECBREPOEFF`, `SEKEURPMI`, `SEKUSDPMI` and ECB `EXR.D.USD.EUR.SP00.A`, `EXR.D.SEK.EUR.SP00.A`, `FM.D.U2.EUR.4F.KR.MRR_FR.LEV`. `EUR/SEK` means SEK per EUR. Current-history bootstrap is `REVISED_HISTORY_EXPLORATORY`; only exact evidence-class as-of queries are allowed and causal requests never fall back. Acquisition remains an unscheduled maintenance capability.

The bounded BB-045/073/082 extension (2026-12-12) adds daily Riksbank `SEKGBPPMI`
(`GBP/SEK`: GBP base, SEK quote, SEK per GBP) to the existing catalog, provider
allowlist and promotion parser. It retains the declared source Sveriges Riksbank,
Sweden group, `LocalResearchAttributionRequired`, positive FX validation and
acquisition UTC as revised-history knowledge time. Historical reference dates
never confer point-in-time causal admission. Keep Nasdaq-origin observations
through 2023-11-24 and ECB-derived observations from 2023-11-27 in separate source
artifact/revision intervals through the existing promotion entry point; no new
permanent processing is introduced. Work owns actual rights registration,
rollout and source retirement. This code extension uses synthetic verification
only and leaves Finance at `RESEARCH / 0 SEK / NONE`.

## Future account/strategy isolation safeguard (BB-106)

Any future brokerage portfolio must bind an explicit account identity to its strategy objective, risk
budget, portfolio state, decisions, evaluation metrics and execution authority. Conservative active,
speculative and long-horizon child-savings mandates must never share mutable strategy/risk/performance
state merely because Finance presents them in one module. Reusable market observations may be shared
only with compatible provenance and time semantics; research/training evidence must retain account and
mandate identity. This is an architecture/backlog safeguard only: no account, broker, order, PAPER,
LIVE/AUTO or execution capability is introduced, and current `RESEARCH / 0 SEK / NONE` remains binding.
## BB-129A bounded multi-dataset campaigns — 2026-09-03

`finance-research-campaign-v1` groups exact BB-127 revision IDs, dataset fingerprints, independent instruments, predeclared allowlisted momentum/SMA variants, policy versions, limitations, hard bounds, categorical dispositions and a deterministic checksum. Attempt ordinals count every dataset/variant outcome; histories are never concatenated. Read-only APIs are `/api/v1/modules/finance/research/campaigns` and `/api/v1/modules/finance/research/campaigns/{campaignId}`.

A result cannot become `ROBUST CANDIDATE` unless eligibility, schema, integrity, OOS, clean single-use holdout, cost and robustness gates all pass. Return cannot override a failed gate. BB-127 revisions currently lack BB-124-compatible feature/selection evidence, so the campaign reports not-evaluable evidence rather than using a weaker substitute. Finance remains `RESEARCH / 0 SEK / NONE`.

Runtime campaign `campaign-cac9adb016ada14f` pinned eight independent revisions for GBPSEK, OMXS30, VIX, AAPL, SPY, QQQ, SP500 and EURSEK at knowledge time `2026-09-03T08:30:00Z`. Its 24 attempts produced 15 `DATASET_INELIGIBLE` and 9 `INSUFFICIENT_DATA`, hence 24 inconclusive/not-evaluable outcomes and zero robust candidates. A deterministic replay returned the same ID/checksum without another logical campaign. API image `sha256:ce133d43…` is healthy; Alpaca remains inactive/blocked.

## BLS historical macro tables via GovInfo

The explicit `provider=BLS-GOVINFO` regime-analysis selection reuses the existing
macro memory, feature engine and read-only analysis of a saved backtest. The
pinned artifact carries 78 observations across two monthly series (CPI-U All Items
and civilian unemployment, both seasonally adjusted), three publication vintages,
and 15 distinct reference months per series. The GovInfo editions
[2015-11](https://www.govinfo.gov/app/details/ECONI-2015-11),
[2015-12](https://www.govinfo.gov/app/details/ECONI-2015-12) and
[2016-01](https://www.govinfo.gov/app/details/ECONI-2016-01) supply
government-authored BLS statistical table rows. The normalized artifact preserves
the original PDF SHA-256 digests, the cover data dates and the individual GovInfo
PREMIS preservation records. The API uses the next New York midnight after the
recorded archive dates (December 9, January 14 and February 16) and each US
session's close. Those cutoffs are conservative research boundaries, independent
of both the nominal issue date and the import time. Initial-release proof and
daily US rate series are outside this source. With no subsequent vintage, the
regime labels are unknown after one month from the final archive boundary.

`finance-govinfo-macro-import <pinned-normalized-json>` performs the bounded
local import and preserves the first stored acquisition time on repeat.
`GET /api/v1/modules/finance/research/regime-analysis?provider=BLS-GOVINFO&runId=<run-id>`
selects the exact qualified source and defaults to `PointInTimeCausal`.
Unqualified providers and changed artifacts cannot fall back to another source.
The existing FRED routes and default selection have separate lineage. GovInfo
supplies no market bars, trade authority, automatic strategy input or learning
admission.

On 2026-12-16, an isolated copy of the public-domain WIKI successor case
`backtest-b8b6e17b485cf703` retained checksum
`sha256:194c2337012d8612800b51c342b88bbc54b77a1300e4be6bc382d2d0dd9bd8cf`.
The authenticated analysis used revision `bls-govinfo-2b7babef3fda2450`, grouping
67 returns under observed inflation/labor labels and 238 under unknown macro
labels. SQLite integrity, repeat import and unauthenticated denial were checked.

### GovInfo crisis-period archive

The explicit `vintagePack=2020` selection carries a separate revision of 78
seasonally adjusted CPI-U/unemployment observations from the
[March](https://www.govinfo.gov/app/details/ECONI-2020-03),
[April](https://www.govinfo.gov/app/details/ECONI-2020-04) and
[May](https://www.govinfo.gov/app/details/ECONI-2020-05) issues. The conservative
session cutoffs follow their recorded April 8, May 13 and June 9 archive dates.
The same GovInfo selector with no vintage parameter still requests the 2015–2016
revision. Each request uses a single exact revision and reports unavailability
when the requested pack is absent. This interpretation leaves the existing
first-release FRED months and the gap between the two GovInfo periods distinct.

In isolated verification, the retained Alpaca MSFT historical replay
`backtest-e0702233c5471451` kept its exact original checksum
`sha256:3a7bd213326dc4958f295b218480f56b3519af284f035e18343c002bb59ca973`.
The authenticated analysis selected `bls-govinfo-4ebb5f808fbfe7e1` and classified
64 returns with observed CPI/labor context and 2,105 as unknown. The documented
4.4%, 14.7% and 13.3% releases become visible only after their corresponding
archive boundaries. These groups describe a bounded retrospective case.

## US Treasury par yield archive

The source is Treasury's first-party [daily par yield archive](https://home.treasury.gov/interest-rates-data-csv-archive/).
The publisher's [data catalog](https://catalog.data.gov/dataset/interest-rate-statistics-daily-treasury-yield-curve-rates)
identifies a CC0 dedication. The pinned 1990–2024 file covers 8,757 dated rows
from January 2, 1990 through December 31, 2024. The two-year and ten-year
maturities each provide 8,756 numeric rates and one explicit missing rate.
Finance preserves the original CSV hash and first local acquisition time.

`finance-treasury-yields-import <pinned-csv>` uses the existing Macro Memory
and stages the exact file locally. The existing authenticated regime analysis
selects it using `provider=US-TREASURY&runId=<saved-run-id>`. The one-run limit
keeps the query bounded. The source supports revised-history exploration.
Regime grouping requires both rates for the actual trading-session date.
Missing dates or maturities stay unknown. The archive documents reference
dates without verifying what was available at past decision cutoffs, so the
selector rejects point-in-time use. It keeps existing FRED and GovInfo
revisions independent.

In isolation, the original 306-session WIKI Alphabet Class C replay kept its
checksum while 301 returns received a daily curve classification and four
remained unknown. Repeat import preserved the original acquisition and revision.
No strategy, scheduler or Learning Ledger admission is granted by this source.

## Federal Reserve Board H.15 effective federal funds rate

`finance-board-h15-import <pinned-series-xml>` imports the exact H.15 source in
protected package `board-h15-effr-4c2627f731a2bcdc`. Finance records 26,468
daily observations under `FED-BOARD-H15` as revised-history evidence. The
original observed acquisition cutoff and bytes are retained. The existing US macro
context as-of reader preserves the provider identity. Repeat import yields the
same revision in any locale. Existing FRED revisions and polling are unaffected.

[Board series](https://www.federalreserve.gov/datadownload/Preview.aspx?pi=400&preview=H15%2FH15%2FRIFSPFF_N.D&rel=H15)
· [Board data reuse policy](https://www.federalreserve.gov/disclaimer.htm).

## Alpaca raw Alphabet Class C history

The existing local Alpaca Basic SIP intake accepts a distinct, bounded GOOG
scope, from 2016-12-20 through 2026-12-16. The exact mapping is Alphabet Inc.
Class C on Nasdaq. The issuer filing distinguishes GOOG Class C from GOOGL
Class A. The Alpaca scope starts the trading session after the retained WIKI
successor revision ends. Both revisions maintain independent source identity.
[Alphabet 2025 Form 10-K](https://www.sec.gov/Archives/edgar/data/1652044/000165204426000018/goog-20251231.htm).

The actual isolated native receipt
`alpaca-sip-history-0b6c984a1e6919e3664bc8510b442445f3967aecac13e3794acffde7d8fc0835`
contains 2,511 complete calendar sessions and no missing sessions. All
observations are raw OHLCV. The recorded 2022 split is visible in the raw
basis, and the intake preserves the original prices. The source supports
exploratory statistics with limitations. Native return backtesting, adaptive
research and canonical promotion remain ineligible. Existing WIKI runs and
the EODHD watch list keep their accepted scopes.
[Alphabet split disclosure](https://www.sec.gov/Archives/edgar/data/1652044/000165204422000071/R18.htm).
