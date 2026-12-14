# AAPL split native research slice — 2026-12-13

Local implementation on exact `aaca9df06350605a337efbd0e195a501ec668bc7`, branch
`checkpoint/finance-aapl-split-research-20261213`. No commit, push or deployment.
HEAD and local `origin/main` matched at start; no remote fetch or current remote verification.

## Qualified event and scope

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

## Implemented seam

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

## Verification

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
