# Finance historical dataset intake and quarantine

## Boundary

`ExternalDatasetCandidate → QuarantineArtifact → ValidationEvidence → PromotionDecision → CanonicalDatasetRevision`.
Canonical readers never parse an arbitrary download. Quarantine lives under the Finance data
volume and is excluded from Git. Candidate/manifests are durable SQLite metadata; raw files
are Finance-owned filesystem objects.

## Deterministic policy

`dataset-promotion-v1` evaluates all thirteen mandatory gates. `FAIL` becomes `REJECTED`,
`UNKNOWN` becomes `MANUAL_REVIEW_REQUIRED`, and only all-pass evidence becomes `APPROVED` then
atomically `PROMOTED`. An interrupted inspection returns to `DOWNLOADED`; no partial revision
exists. Repeating an already terminal candidate is idempotent. A changed artifact checksum
requires a new candidate revision.

OHLCV-v1 rejects malformed/non-positive or impossible bars before normalization. A candidate
passes the aggregate OHLCV gate only when rejected rows are at most 1%; all rejected counts
remain limitations. Conflicting duplicate keys fail. `cross-source-comparison-v1` requires at
least 20 overlapping sessions, uses latest EODHD evidence per symbol/session and classifies
relative close differences as consistent, minor, price-basis, material or insufficient.
Insufficient overlap is a recorded limitation, not evidence of equality.

## Owner-controlled drop boundary (BB-126)

The owner drop is an untrusted, read-only ingress mount, not Finance storage. Only a top-level
`.csv` or `.zip` accompanied by an explicit `.ready` marker is considered. The scanner rejects
symlinks/reparse points, unsafe names, unsupported or nested archive content, ZIP traversal,
configured size/file-count expansion limits and unstable bytes. It copies verified bytes through
a `.partial` file into the existing content-addressed quarantine and then invokes the same parser,
OHLCV rules, mappings, comparison and 13 gates.

An optional JSON sidecar is bounded and retained as an owner claim. It cannot assert entitlement,
price basis or historical identity. Owner-drop candidates therefore start with unknown license,
provenance, retention, price-basis and survivorship evidence. `UNKNOWN` produces manual review,
never canonical data. The inspection-only path also stops all-pass evidence at `APPROVED /
READY_FOR_EXPLICIT_PROMOTION_REVIEW`; a separate explicit promotion decision is required.

A ZIP with exactly one market CSV may carry one top-level `<csv-basename>.metadata.json`. BB-126
applies the same entry-count, expanded-size and traversal checks before reading it; embedded ready
markers and manifests never trigger processing. The sidecar may durably record
`APPROVED_BY_OWNER`, but this owner policy decision is orthogonal to external license/provenance
verification and does not satisfy those gates. Owner-declared price basis and venue likewise remain
claims until independently evidenced.

The first real package, manually exported GOOGLEFINANCE GOOG, validated 3,126 OHLCV rows but was
rejected because GOOG lacks approved historical identity/venue mapping. External rights, RAW
semantics and corporate actions also remain unresolved. Zero rows were promoted.

### Bounded workbook research intake (BB-127)

The same drop/quarantine boundary additionally accepts `.xlsx` or one XLSX inside a bounded owner
ZIP. The original artifact and extracted workbook retain independent SHA-256 identities. Before
ClosedXML opens cached values, BigBrain scans the OpenXML ZIP: traversal, macros/binaries,
embeddings, external links/relationships, unsafe relationship targets, excessive entries,
expanded/XML size, sheets, rows, columns or cells fail closed. Formula text—including exported
`__xludf.DUMMYFUNCTION(...)`—is never evaluated; only `CachedValue` is read.

`EXPORT_MANIFEST` is an owner claim and is cross-checked against actual sheet schema, observation
count and content. Each `OHLCV` or `CLOSE_ONLY` sheet becomes an independent immutable
`research_dataset_revision` with observations and fingerprint. README/SUMMARY/DISCOVERY and
`CURRENT_METADATA` are support/current-snapshot sheets, never historical datasets. Invalid source
rows remain in the immutable workbook, are counted and excluded from normalized research
observations; they are never repaired. Canonical observations are never written by this path.

Research suitability is evaluated per declared purpose by `owner-research-eligibility-v1`.
Canonical state is still decided only by `dataset-promotion-v1`; no research decision changes a
candidate's canonical state. Owner approval is a versioned policy evidence reference, not an
external license PASS. Explicit external denial, technical failure or schema incompatibility
blocks the purpose; unresolved identity/basis/actions remain limitations and prohibit semantic
claims such as accurate adjusted total return.

## Extended Market Memory — archived data verified on 2026-12-03

| Source | Read-only BigBrain evidence |
| --- | --- |
| Google Finance | 154,349 dated rows across 18 data sheets in the cached workbook, with no duplicate dates within a sheet. The importer already retained 154,345 rows in 18 research revisions, from 1980-01-02 at the earliest through 2026-08-31. It excluded one invalid MSFT and three invalid JNJ OHLC rows. The separate GOOG CSV matches all 3,126 workbook GOOG rows on date and OHLCV. No separate GOOG revision is needed. The workbook contains 154,349 dated source rows. Import excluded four inconsistent OHLC rows (one MSFT, three JNJ), retaining 154,345. Nine OHLCV series have catalog-level eligibility with limitations for bounded backtests and signals. Five index/context series and four FX series contain close only. No canonical rows exist. Catalog eligibility alone does not establish external rights or executed backtests. See the [provider decision](market-data-provider-selection.md#extended-market-memory--source-decision-2026-12-03). |
| Nasdaq WIKI | 2,155,310 accepted rows and 3,186 ticker strings in the candidate catalog. Direct SQLite reads confirm 3,722 observations in `wiki-5713d7dccfa38f56`, from 2014-01-02 through 2016-12-19. AAPL, JNJ, JPM and MSFT have 748 each, XOM has 730. XOM's 2014-04-29 and 2015-07-16 rows fail the OHLC bounds. The revision has 57 positive cash dividend records and one AAPL split record. The raw candidate's remaining ticker strings have no implied historical mapping. |
| Zenodo / Yahoo Finance | The archive checksum matches the published deposit. Its manifest and CSV files contain 207,158 rows, 20 equities and one VIX series, from 1982-01-04 at the earliest through 2025-03-28. The files include separate Close and Adj Close. The date/price checks found no duplicate dates, invalid numeric rows or inconsistent OHLC bounds. All 8,876 VIX rows and one UNH row have zero volume. No cash-dividend or split event file is included. The live candidate remains `ManualReviewRequired` and has zero canonical rows. |
| Macro and FX | SQLite contains nine revisions with five revised-history FRED series, three revised-history Riksbank series and three revised-history ECB series. Two causal ALFRED revisions cover CPIAUCSL and UNRATE, each with 36 vintage rows referencing January–March 2020. The regular status API shows a narrower FRED-oriented summary. Revised history remains exploratory. |
| EODHD | The retained observation index contains 78,560 EODHD observation versions across 39 revisions and 312 registered payloads. Each of the eight watchlist instruments has 331 distinct sessions from 2025-08-11 through 2026-12-02. As of the inspection, the existing worker reported healthy with its last successful collection at 00:08 UTC, and the 02:31 UTC deterministic research cycle completed with all eight instruments and ready feature lineage. The two retained experiments were inconclusive with pinned feature lineage and a recorded hypothetical cost model. The separate Learning Ledger read model was uninitialized (zero events and sessions). |

### Bounded model-free WIKI replay

The maintenance preview pins the exact WIKI candidate, canonical AAPL identity and artifact plus
snapshot checksums. The source admission commits 748 AAPL rows. The predeclared evaluation uses
391 sessions from 2014-06-10 to 2015-12-24, after the recorded June 2014 split and within the
existing development period. A split within the evaluation interval fails closed. Native daily
features and next-session-open buy-and-hold and momentum simulations use explicit conservative
costs. Source-acquisition time and the retrospective feature clock are recorded separately.

On 2026-12-03 the candidate preview read BigBrain's actual volume in read-only mode with no
network. It produced feature revision `feature-1c7b7c095f06b697`, a one-fill benchmark
`backtest-5ed32f0d052b2939`, and a 52-fill momentum run `backtest-520eaef02d382887`.
The preview does not write a backtest or learning event. The existing deterministic scheduler
continues to consume its EODHD lineage. This evidence supports raw-price historical simulation,
with no demonstrated total return, holdout performance or prospective observation.

### Scheduled WIKI evidence — production verification 2026-12-10

PR #147, main and API revision `f18d827b50a8be0aef952fc2186fe1e520c30309`,
was deployed on December 4 with the historical WIKI input pinned. After the initial resource
measurement was unavailable, the scheduler completed the opportunity at 19:47 UTC the same
day. The authenticated Learning API returned both retained 391-session historical simulations
again on December 10. Feature revision `feature-1c7b7c095f06b697` and both earlier preview
checksums matched (buy-and-hold and momentum). This is previously exposed historical
simulation evidence, outside adaptive admission and prospective observation. The existing
EODHD cadence was healthy through December 9, and its latest research run completed with
eight ready instruments. A read-only indexed inventory found 336 unique sessions per
instrument from 2025-08-11 to 2026-12-09 (88,616 retained observation versions across eight
instruments and 352 registered payloads). The Finance database remained on schema 99, with
18 Google Finance revisions (154,345 rows) whose external rights remained Unknown.
Execution authority remained NONE.

### Alpaca private ETF history — production verification 2026-12-10

[PR #148](https://github.com/T-bear/BigBrain/pull/148) exact accepted main and API
`4b5fd5ba5cd0b8f23c5deaa29f5c869acd89cd2d` passed CI 48552099457 and the STANDARD receipt.
After healthy API and Web checks, the existing EODHD cadence and WIKI persisted historical
checksums were reproduced. The one-off maintenance import recorded three provider-tagged,
noncanonical research revisions, each with 2,414 unique raw daily observations covering
2016-01-04 through 2025-08-08. Direct read-only database verification confirmed the counts,
coverage, `Pass` external rights within the private scope, `Raw` basis and canonical flag 0.
The existing calendar reports one missing session per ETF. Direct date-set verification found only 2025-01-09, a [Nasdaq market closure](https://ir.nasdaq.com/news-releases/news-release-details/nasdaq-announces-closure-its-us-markets-honor-national-day-0), with no extra sessions. Retain the original immutable revision and calendar version; no data were fabricated or filled.

| Symbol | Immutable revision ID (suffix after `alpaca-sip-history-`) |
| --- | --- |
| SPY | `e03ea45598e18c12e8c972129961e6b3e321229f8a8cc158c6c1629d5759f46c` |
| QQQ | `a0c089a77f79e88744f3db233089d7b3bb6130e16dbb055706ebf5eb56d3b33f` |
| IWM | `db4f6dec31b284eb44676a195dcd358c0821280c931f04e83034158dc4dc426d` |

The deployed bounded SPY research backtest persisted run `backtest-526f2a68545e7f0a`, checksum
`sha256:3296235b435f856bf375540e8584c266ff11aa3a3b4fff2172b029a5cec4bd36`, status RESEARCH.
Its raw-price simulation and conservative assumed execution costs do not establish historical
total return, prospective observation, adaptive learning, or robust performance. This is an
actual engine and persistence proof, with no feature revision required for buy-and-hold.
Separate EODHD and Alpaca revisions preserve source lineage. No automatic Alpaca schedule,
trading authority, new runtime dependency or paid service was introduced.

### Alpaca equity history — production verification 2026-12-11

[PR #150](https://github.com/T-bear/BigBrain/pull/150) exact main/API
`7d7eb378f308a8e57f5c3dce20b79803750b917c`, CI 48694609993 SUCCESS, STANDARD PASS.
API and Web were healthy afterwards. The bounded one-off import succeeded for all five equities.
Read-only SQLite verification confirmed 10,850 additional daily raw price/volume observations,
2,170 per symbol, 2016-12-20 through 2025-08-08, external rights Pass in private scope,
canonical flag 0. The original three ETF revisions remain at 7,242 observations; all eight
Alpaca revisions now total 18,092. The versioned calendar flags one missing session per
equity. No automatic fill or adjustment was used.

| Symbol | Immutable revision ID (suffix after `alpaca-sip-history-`) |
| --- | --- |
| AAPL | `2707f26a827df5b77e333f5c0634fe56838eb5ded59b32651f805468954d31aa` |
| JNJ | `0ba07c70150efe2350e9bcc9cab8f10211608bc0e13c3ef498fddd74c24049e2` |
| JPM | `c4fe78856371f83ef34b1c12266f756174086daf5f0f76c8da9716d34d8dbf18` |
| MSFT | `ab5741a9816b1012b7972baa834c60777a003764f8f99b777e03b8e29420901c` |
| XOM | `4de643e8dc23a978531c8d0383ce22d02076165bbbeb2669da91c55032a8195d` |

Actual stored purpose decisions are EligibleWithLimitations for exploratory statistics and
Ineligible for every other purpose on each of the five equity revisions. The three earlier ETF
revisions retain bounded historical backtest eligibility. Equity price/volume quality research
is available; return comparisons and backtest admission await complete action evidence.
Both scheduled WIKI backtest checksums reproduced after the release; EODHD cadence remained
healthy through 2026-12-10, with 337 unique sessions per instrument and 90,632 retained
observation versions in the December 11 pre-release inventory. No new external cost or
order authority. The scheduler reported Deferred with eight of eight instruments immediately
after the deployment; no completion claim for that opportunity.

### MSFT issuer cash-dividend pilot — local implementation, 2026-12-11

This bounded implementation starts from accepted main
`3de717a1b6b8791f4100ee294787c7b464fbb289`. It has no production execution evidence.
The owner's supplied Work findings are reused without a new source investigation or source
artifact read by Codex. Microsoft [Investor Relations](https://www.microsoft.com/en-us/investor/dividends-and-stock-history)
explicitly offers its own [dividend workbook](https://cdn-dynmedia-1.microsoft.com/is/content/microsoftcorp/Microsofts-Dividend-History):
19,977 bytes, SHA-256 `b2aae1dc29d7fc2b69c39ce84bb37e78e250461eabfa5af699540ac6074c4eaf`.
The quarterly table is bounded to 92 occupied rows (91 events plus its six-column header); two
additional historical annual/special sheets are retained but supply no pilot events.
The selected 34 cash events have ex-dates 2017-02-14–2025-05-15 and payable dates
2017-03-09–2025-06-12. Header, date order, positive amount, uniqueness and interval checks
fail closed. The existing hostile-OOXML validator runs before ClosedXML reads cached values;
formulas anywhere, macros, external links and unsafe packages are rejected. Only the exact
hash-pinned issuer artifact may contain its three inert printer-settings binary parts;
generic workbook validation retains the original binary-part rejection.
Work independently invoked the actual compiled parser against the exact retained source bytes
and verified the hash and all 34 selected events, without opening the production database.

The [issuer FAQ](https://www.microsoft.com/en-us/investor/faq) reportedly lists nine splits,
last effective 2003-02-18. Work separately observed HTTP 200 from the existing private Basic
SIP source with explicit `adjustment=split,spin-off`, `asof=2026-12-03`, exact historical
interval and limit: 2,170 identical dates and O/H/L/C/volume values, no continuation.
This is provider-observed continuity for this source/interval, not independent proof of every
corporate action or a guarantee about future events. There is no split accounting in this pilot.

The exact raw revision is
`alpaca-sip-history-ab5741a9816b1012b7972baa834c60777a003764f8f99b777e03b8e29420901c`,
2,170 observations from 2016-12-20 through 2025-08-08, instrument `US:XNAS:MSFT`.
Before replay, the implementation verifies the retained raw receipt hash, source identity and
every stored OHLCV value/date against its original response pages. It requires the complete
existing session set, allowing only the documented 2025-01-09 exceptional closure. It never
fills gaps. Other symbols, revisions, source identities and eligibility states are refused.
All five raw-equity capability sets remain immutable and exploratory-only; this combined
source context is admitted solely to the explicit pilot, without generic backtest eligibility,
campaign/scheduler integration, adaptive ledger admission or trading authority.

The explicit local command is
`finance-msft-dividend-replay <issuer-workbook-path> --acquired-utc <UTC-in-O-format>`.
The supplied timestamp must be the actual retained issuer acquisition time, on/after
2026-12-11, no later than the operator clock; it must be reused unchanged on repeat execution.
Dispatch returns before application services/workers are registered. Existing configured Finance
storage must already be initialized and compatible; no initialization, migration or unrelated
recovery runs. Native backtest tables are preflighted. PR145/schema100 and complete current
mixed-source backup rights remain separately blocked and unchanged.

The source bytes are retained through Finance's existing quarantine, with content hash,
issuer attribution and candidate metadata in `ManualReviewRequired`, never canonical promotion.
Exact normalized event dates/amounts, source hash/URL, acquisition time, price snapshot hash and
qualification evidence are serialized in native result configuration and candidate provenance.
An identical invocation reproduces the same run/checksum; changed custody bytes, acquisition
lineage or existing result identity fail closed. An interrupted unpublished staging artifact can be rebuilt from the same verified input.
A conflicting published artifact is preserved and rejected. No new central store, schema, provider setting,
external authentication, backup or deployment scaffolding is introduced.

`single-instrument-cash-dividends-v1` extends `DeterministicBacktestEngine` optionally.
The pilot fixes buy-and-hold, USD 100,000 hypothetical initial capital, whole shares, existing
conservative costs and next-session-open fills. Entitlement uses the carried position before
ex-date open fills: buying at that open receives nothing, selling there retains entitlement.
Receivables count in daily equity until payable-date open and cannot fund purchases; payment
transfers the receivable to cash once. Gross accounting follows the same filled quantities
before costs, consistently with the existing engine. There is no automatic reinvestment.
Ex-date, payable-date and preceding position sessions must exist; date-only announcements
must precede the ex-date. Announcement knowledge uses retrospective end-of-announcement-day,
separately from actual acquisition. No result is prospective, adjusted total return, complete
action coverage, holdout or robustness evidence. Absent action lineage and receivables are
omitted from serialization, preserving legacy configuration/result identities and checksums.

Local validation uses synthetic workbooks, response doubles and temporary databases only.
The pre-change native ETF checksum was measured as
`sha256:ab980276e545f148bd151bdd178053ea44ae8c57343f4a4a549421b79c09ecfb`;
WIKI buy-and-hold/momentum were
`sha256:8d763c74dc3651809b14dc04b11b28a01e55fa9768a3e73981e81c4d3185e81a` and
`sha256:8d5ad60e251fe2d0f3dc93ba14b68c9dfe657929a34f2ef35e38586e70591b28`.
These replace interrupted `BASELINE` test placeholders and pin synthetic compatibility;
they are not the deployed datasets' result hashes. Work must independently review, pin the
existing STANDARD release and verify the actual artifact/run and deployed legacy checksums.
No external requests, actual artifact/production reads, credentials, Docker, runtime changes,
commits, pushes, merges or deployments were performed by this implementation task.

Validation on 2026-12-11: test-project build with `--no-restore -m:1
-p:UseSharedCompilation=false -nodeReuse:false` PASS, zero warnings/errors. The xUnit in-process
runner passed **222 tests, zero failed/skipped**, selecting `FinanceCashDividendBacktestTests`,
`FinanceMsftDividendReplayTests`, `FinanceDeterministicBacktestTests`,
`FinanceBoundedHistoricalResearchTests`, `FinanceAlpacaHistoricalResearch*`,
`FinanceResearchDatasetTests`, `FinanceDatasetIntakeTests`, `FinanceBacktestPersistenceTests`,
`FinanceSchemaCompatibilityTests` and `FinanceWikiResearchSchedulerTests`. Coverage includes
entitlement timing/sale, unpaid cash exclusion, costs, no future effect on earlier decisions,
invalid/missing/duplicate evidence, exact source restrictions, unsafe workbooks, checksummed
quarantine idempotence/conflict preservation, every raw OHLCV field/date, native replay and
unchanged unrelated in-flight records. The success path for the real hash is deliberately not
exercised with real bytes; synthetic fixtures cannot pass that production hash gate.
`dotnet format whitespace . --folder --verify-no-changes --include <changed C# files>` and
`git diff --check` PASS. Full solution `dotnet format` is **environment-blocked** by MSBuild
build-host IPC; ordinary `dotnet test` is similarly blocked by named-pipe permissions.
The canonical documentation command is **environment-blocked** by `spawnSync git EPERM`;
the unchanged validator logic with a separately captured Git file list **passed** (298 Markdown
files, 62 unique backlog IDs) as the local fallback.
CI and full solution formatting remain pending in Work's delivery environment.

### Macro inventory and source selection — 2026-12-11

An indexed read-only database inventory found 90,137 macro observation versions across nine
revisions. FRED revised pack `fred-a98118273a99adc9` contains 58,196 rows across
CPIAUCSL (955), DFF (26,342), DGS10 (16,858), DGS2 (13,098) and UNRATE (943);
overall reference coverage 1947-01-01 through 2026-08-13. The two ALFRED point-in-time
revisions each contain 36 versions (UNRATE `fred-5800c2de8f2ef185`,
CPIAUCSL `fred-9300bb944c8c319d`), only 2020-01-01 through 2020-03-01.
ECB three revised revisions contain 16,804 rows (earliest 2006-08-17, latest 2026-08-15);
Riksbank three revised revisions contain 15,065 rows (2006-08-17 through 2026-08-14).
The latest-created revision overall was ECB's main refinancing operations rate, so
using the globally latest revision for US FRED features yielded the wrong source.
The correction selects FRED and explicit evidence class for US regime analysis, preserves
European region/class/as-of access, and applies session-close point-in-time cutoff.
See [ADR 0031](../../adr/0031-finance-macro-knowledge-time-and-us-session-calendar.md).
No macro revisions are rewritten, and the 72 vintage rows are not a broad causal history.

### Bounded early-2014 BLS archive evidence — 2026-12-20

Five U.S. Government Publishing Office `Economic Indicators` issues supply 130
BLS statistical observations for the explicit `2013-2014` GovInfo pack.
The fixture takes the seasonally adjusted all-items CPI-U and all civilian
workers' seasonally adjusted unemployment rate, with 13 monthly observations
per series and issue. Each number was checked using both layout extraction and
the PDF column coordinates. BLS and GovInfo describe the rights for
government-authored statistical tables. [BLS rights](https://www.bls.gov/bls/linksite.htm)
· [GovInfo rights](https://www.govinfo.gov/about/policies)

| Issue | Data as of | PREMIS ACP creation | First eligible boundary UTC | PDF SHA-256 |
| --- | --- | --- | --- | --- |
| [ECONI-2013-12](https://www.govinfo.gov/app/details/ECONI-2013-12) | 2014-01-10 | 2014-01-15 | 2014-01-16 05:00 | `a16834cebbbe45479c44eac509c735577cb0f3ff008711a7e47d67581769e498` |
| [ECONI-2014-01](https://www.govinfo.gov/app/details/ECONI-2014-01) | 2014-02-07 | 2014-02-13 | 2014-02-14 05:00 | `bf5e2c08c791906b8755a83eeef59b80ce8e41c3ff372c93712d84d50c29f916` |
| [ECONI-2014-03](https://www.govinfo.gov/app/details/ECONI-2014-03) | 2014-04-04 | 2014-04-09 | 2014-04-10 04:00 | `aaa30af3bcfab2b14bd780c8d7296402e2cbf07b452eb1c510f43bede8508db2` |
| [ECONI-2014-04](https://www.govinfo.gov/app/details/ECONI-2014-04) | 2014-05-02 | 2014-05-07 | 2014-05-08 04:00 | `dcc58b61d654d2bc84b28f1de81a418e74af667c3974d932c9dd2b4fa93bffbe` |
| [ECONI-2014-05](https://www.govinfo.gov/app/details/ECONI-2014-05) | 2014-06-06 | 2014-06-10 | 2014-06-11 04:00 | `786c618b9bfe52cad820898f36d50247fbc70e8ead6f8565294f6fd97dba165b` |

The selector starts coverage at the next New York midnight after the recorded
archive date. Each historical session applies the existing one-month freshness
limit to the latest issue eligible at that session's close. This preserves the
March gap after the January issue expires, the days before the April boundary,
and the June gap before the May issue becomes eligible. The February 2014 issue
has a separate January 2015 reprocessing event and remains outside this pack.
The March through May PDFs match PREMIS full-document fixity and were checked
independently by layout and PDF coordinates. [February PREMIS](https://www.govinfo.gov/metadata/pkg/ECONI-2014-02/premis.xml)
· [March PREMIS](https://www.govinfo.gov/metadata/pkg/ECONI-2014-03/premis.xml)
· [April PREMIS](https://www.govinfo.gov/metadata/pkg/ECONI-2014-04/premis.xml)
· [May PREMIS](https://www.govinfo.gov/metadata/pkg/ECONI-2014-05/premis.xml)

The normalized artifact digest is
`b0693277243eed2e97b3d3766c6e69b3d8525f46cf1a06468ed4232a1fcedba0`.
Fifteen focused tests passed. Import receipts report the actual pinned pack
row count. The explicit pack leaves source selection for the existing default
and 2020 vintages intact. In isolation, two CLI imports returned the same
revision `bls-govinfo-7a7083bfcf69ee71` and 130 observations, with the original
acquisition time preserved. The authenticated analysis of public-domain WIKI
replay `backtest-275b4f68904a4f76` preserved checksum
`sha256:7b3d2adf45cbab02c8aef7acda94bb2db1943039061f58dafc9c3d4e53cbcbd5`.
It classified 77 returns as low inflation and improving labor, 19 as low
inflation and stable labor, and 29 remained unknown. Rate and curve dimensions remained unknown throughout. The test
confirmed default pack selection and unauthenticated denial. It reused one
bounded WIKI result from the isolated backup, verified by exact revision and
checksum. The #145 isolated provider-tagged backup restored by checksum, migrated
to schema 100, passed restart and predecessor catalog readback, and preserved
all 130 rows and their timestamps. The authenticated endpoint on the restored
store returned the same three classification counts and WIKI checksum.
Historical deployment and grants remain separately governed.

### MSFT production verification, 2026-12-11

PR #152 merged at `fe3518fcd28abd32dc2fbab303a519db79ab8d0d`; exact main CI
48785641849 and STANDARD deployment completed. API and Web health were healthy.
With the verified issuer workbook and acquisition timestamp 2026-12-11T02:31:41.1899039Z,
two identical maintenance invocations returned `backtest-e0702233c5471451` and
`sha256:3a7bd213326dc4958f295b218480f56b3519af284f035e18343c002bb59ca973`
with 34 events. The native API returned the same checksum and 34 configured dividend
events, gross return 7.5327525, net return 7.5319956, final hypothetical equity USD 853199.56.
This is bounded retrospective buy-and-hold research with cash dividends, no reinvestment
or investment recommendation. The native detail endpoint caps the displayed equity curve. Indexed read-only database
verification confirmed all 2,170 persisted equity points, 34 dividend entitlements and 34
payments, and the exact checksum. The current scheduler returned Completed with 8/8
instruments and execution authority NONE; EODHD cadence remained Healthy through December 10. SPY legacy checksum
`sha256:3296235b435f856bf375540e8584c266ff11aa3a3b4fff2172b029a5cec4bd36`
and both WIKI checksums remain unchanged. The live research catalog retains all 18,092
Alpaca and 154,345 Google observations; the current source-use hold is active on all 18
Google revisions. No canonical eligibility or prospective/adaptive grant was added.

## Cash-dividend session settlement v2 — local implementation, 2026-12-12

Bounded BB-045/073/082 engine work starts from main
`280dd3908589bb12a8a52054ea16b1caea601ede`, branch
`checkpoint/finance-dividend-settlement-20261212`. The concrete v1 limitation is that
`BacktestCashDividendLineage.Validate` requires a payable-date bar and the engine assumes
`AtOpen(payable)` exists. A weekend payable date therefore cannot replay under v1.

`single-instrument-cash-dividends-v2` is an explicit opt-in settlement contract. It preserves
the original payable date and resolves the first scheduled session on or after it using the
existing configured calendar. Resolution skips only calendar-known non-session dates, then
requires that exact session's bar in the pinned instrument/revision and replay bounds.
It never searches for a later available bar. Unknown closures remain missing expected bars;
the existing calendar and its limited exceptional-closure coverage are unchanged.
Payable or booking dates beyond the interval fail closed, including an interval ending on
the payable weekend; this bounded contract requires every event to settle inside the interval.

Exact positive decimal amounts, ordered unique ex-dates, announcement < ex-date <= record
date <= payable date, at most 100 events, exact instrument/revision, source/acquisition
lineage and required ex/prior sessions retain their validation. Entitlement uses carried
shares before ex-date open fills; purchases at/after that open receive nothing, while sales
at/after it preserve the receivable. It remains in equity, unavailable as cash, until the
booking session. Settlement transfers it once before that session's fills, without double
counting or automatic reinvestment. This is daily replay, not an intraday execution model.

V2 uses the existing native configuration, events and persistence. Event detail includes
`payableDate`, `bookingSession`, `bookingTimeUtc`, `timing=BEFORE_SESSION_OPEN_FILLS` and
`calendarVersion`; booking fields remain null on entitlement and identify actual booking on
payment. Event session/time identify ex-date accrual or settlement open. Exact source decimal
amounts and entitlements are retained; displayed equity points retain the engine's existing
cent rounding. Announcement knowledge remains retrospective, not prospective acquisition
evidence. Changing future events cannot change earlier decisions or cash.

V1's payable-session requirement, event detail, limitation text and native JSON/hash remain
unchanged. The MSFT source-qualified entry explicitly stays v1-only; no raw-equity admission,
source rights, schema, package, scheduler, trading capability or split support is added.
PR152 actual MSFT evidence above and PR153 ETF/WIKI/EODHD evidence remain untouched.

Before changing production code, the unchanged generated MSFT fixture on `280dd390` yielded
`backtest-cb08e6650d45b633`, result checksum
`sha256:9d71eba171529328ecf6189ca4aae7118788dc7f18fb9502319ee14c975ac90d`,
and SHA-256 of the full Web-default result JSON
`4febef39665d3257b93675611684ca2e6431e0dddae173cfd60d29b66982cf1a`.
These measured values replace the interrupted assertion placeholder. They pin synthetic
compatibility only; no actual MSFT artifact or production result was read or replayed here.

Local validation on 2026-12-12: Release test-project build with `--no-restore -m:1
-p:UseSharedCompilation=false -nodeReuse:false` PASS, zero warnings/errors; existing packages
were restored from the local cache only. The xUnit in-process runner passed **249 tests,
zero failed/skipped**, selecting `FinanceCashDividend*`, `FinanceMsftDividendReplayTests`,
`FinanceDeterministicBacktestTests`, `FinanceBacktestPersistenceTests`,
`FinanceBoundedHistoricalResearchTests`, `FinanceAlpacaHistoricalResearch*`,
`FinanceEtfResearchSchedulerTests`, `FinanceWikiResearchSchedulerTests` and
`FinanceResearchSchedulerTests`. Coverage includes exact weekend/holiday settlement,
entitlement around replay purchases/sales, unavailable receivables, no earlier effect from
future events, missing expected bars, interval bounds, shared booking dates, native persistence
and idempotence, source/version rejection, v1 full JSON regression and legacy replay checks.
Changed-file `dotnet format whitespace . --folder --verify-no-changes`, documentation validation,
new link/anchor checks and `git diff --check` PASS. Prior intake/module evidence text and the
roadmap/backlog/status were verified byte-identical to main apart from these new sections.
These generated-fixture checks establish the settlement behavior and v1 compatibility.
The checkpoint has no qualified v2 data activation.

### Additional equity source findings — Work evidence, 2026-12-12

The owner supplied Work's three read-only Alpaca Basic SIP comparisons against the exact
retained raw receipt URLs, changing only `adjustment=split,spin-off` and preserving
`asof=2026-12-03`. JPM, JNJ and XOM each returned HTTP 200, 2,170 rows with identical dates
and O/H/L/C/volume, and no continuation. Retained raw receipt SHA-256 identities are:

| Symbol | Retained raw receipt SHA-256 |
| --- | --- |
| JPM | `c4fe78856371f83ef34b1c12266f756174086daf5f0f76c8da9716d34d8dbf18` |
| JNJ | `0ba07c70150efe2350e9bcc9cab8f10211608bc0e13c3ef498fddd74c24049e2` |
| XOM | `4de643e8dc23a978531c8d0383ce22d02076165bbbeb2669da91c55032a8195d` |

This establishes provider-observed continuity only, not complete corporate-action coverage.
Codex did not repeat the requests or read actual artifacts. Existing revisions, evidence IDs,
checksums and purpose decisions are unchanged; these observations confer no source entitlement.

Work identified the JPMorgan issuer [dividend history](https://jpmorganchaseco.gcs-web.com/ir/shareholder-information/dividend-history)
as a candidate containing calendar payable dates on non-session days, including Sunday
2021-01-31 and Saturday 2022-04-30. Its [split history](https://jpmorganchaseco.gcs-web.com/ir/shareholder-information/stock-split-history)
lists the most recent Chase predecessor split in June 2000. Those findings do not establish
an exact qualified dividend artifact. Work reports that the generic JPMorgan
[terms](https://www.jpmorganchase.com/legal/terms-and-conditions) restrict authored material;
no new raw issuer artifact, production source rights or general issuer importer is admitted.
The SEC [reuse FAQ](https://www.sec.gov/about/webmaster-frequently-asked-questions) explicitly
permits reuse of public EDGAR filing content, but exact, complete dividend event data for
this use remains unverified. Work owns further source qualification and release.
Apple's [2020 second-quarter filing](https://www.sec.gov/Archives/edgar/data/320193/000032019320000062/aapl-20200627.htm)
records the 4:1 split and 2020-08-31 as the first split-adjusted trading session; split replay
remains a separate engine change. Johnson & Johnson's [investor-site terms](https://investor.jnj.com/corporate/legal-notice/)
allow personal non-commercial downloads, with limits on modification and further reproduction.
This does not qualify a normalized JNJ event artifact or a recurring collector.
BB-045/073/082 and the Data Foundation DoD remain open; the master roadmap is unchanged.

## Google Finance replacement and PR145 preparation — 2026-12-12

The owner prioritized replacing the required research uses and planning source-specific
retirement within BB-045/073/082. The current source hold remains active. Deletion requires
separate explicit confirmation after the exact plan is verified. This is not permission
from either Google or Yahoo to copy, export, restore or process their data.

### Metadata inventory and replacement decisions

Read-only production catalog on API/main `06acd29b1a559d7b1b509842ad2c49e3582acb48`:
18 held workbook revisions, 154,345 observations, zero canonical promotions. All end on
2026-08-31. The separate rejected GOOG ZIP has zero promotions and its reported 3,126
observations are not an additional imported revision. The following periods and counts are
persisted catalog metadata, not a reread of the held price data.

| Google series | Earliest date | Observations | Qualified use or remaining gap |
| --- | --- | ---: | --- |
| AAPL | 1980-12-12 | 11,523 | WIKI 748 sessions, Alpaca 2,170 raw sessions, EODHD current. The AAPL 4:1 split is issuer-qualified and verified in the production four-session native replay on the exact Alpaca revision. Earlier history and full return accounting remain open. [PR160](https://github.com/T-bear/BigBrain/pull/160) |
| MSFT | 1986-03-13 | 10,195 | WIKI 748, Alpaca 2,170 raw, EODHD current. Issuer cash dividends verified in the bounded MSFT replay. Old interval remains a gap. |
| JPM | 1980-01-02 | 11,761 | WIKI 748, Alpaca 2,170 raw, EODHD current. The bounded issuer dividend replay is verified in production. Full cash-action history remains a gap. |
| JNJ | 1980-01-02 | 11,759 | WIKI 748, Alpaca 2,170 raw, EODHD current. The bounded issuer dividend replay is verified in production. Full cash-action history remains a gap. |
| XOM | 1980-01-02 | 11,763 | WIKI 730, Alpaca 2,170 raw, EODHD current. Full cash-action history remains a gap. |
| SPY | 1993-01-29 | 8,455 | Alpaca 2,414 raw sessions with scheduled price-only replay, EODHD current. Pre-2016 and total-return coverage remain gaps. |
| QQQ | 1999-03-10 | 6,894 | Alpaca 2,414 raw sessions with scheduled price-only replay, EODHD current. This ETF cannot replace the Nasdaq Composite level. |
| IWM | 2000-05-30 | 6,599 | Alpaca 2,414 raw sessions with scheduled price-only replay, EODHD current. Pre-2016 and total-return coverage remain gaps. |
| GOOG | 2014-03-27 | 3,126 | Public-domain WIKI has 378 verified pre-successor Class C sessions in production. The separate post-successor revision has 306 sessions through 2016-12-19, verified in production after [PR159](https://github.com/T-bear/BigBrain/pull/159). Later prices and action accounting remain open. |
| USDSEK | 2003-12-01 | 7,381 | Riksbank SEKUSDPMI revised-history FX, 5,022 persisted since 2006-08-17 plus 681 earlier observations in the separate deployed PR156 revision. |
| EURSEK | 2000-01-03 | 8,397 | Riksbank SEKEURPMI revised-history FX, 5,021 persisted since 2006-08-17 plus 1,662 earlier observations in the separate deployed PR156 revision. Existing ECB revision is independently tagged. |
| EURUSD | 2000-01-03 | 8,355 | ECB EXR.D.USD.EUR.SP00.A revised-history FX, 5,145 persisted since 2006-08-17 plus 1,988 earlier observations in the separate deployed PR156 revision. |
| GBPSEK | 2003-12-01 | 7,224 | Riksbank SEKGBPPMI: 5,025 observations 2003-12-01–2023-11-24 and 763 observations 2023-11-27–2026-12-11 deployed in PR156 as separate historical revisions by source regime. |
| SP500 | 1996-11-18 | 7,487 | FRED SP500 is a close-only price index with a rolling ten-year window and permission requirement. SPY can serve a separately labelled large-cap research proxy. |
| NASDAQ_COMPOSITE | 1980-01-02 | 11,770 | FRED NASDAQCOM remains a copyrighted index candidate. Alpaca ONEQ supplies 2,753 raw ETF sessions in production for exploratory proxy research. Exact index context remains open. |
| DJIA | 1980-01-02 | 11,811 | FRED DJIA remains a copyrighted index candidate with a limited window. Alpaca DIA supplies 2,753 raw ETF sessions in production for exploratory proxy research. Exact index context remains open. |
| VIX | 2004-04-30 | 5,607 | FRED VIXCLS cites Cboe copyright. The [first-party Cboe download](https://www.cboe.com/tradable-products/vix/vix-historical-data/) has personal one-copy rights and [separate restrictions on electronic storage and reuse](https://www.cboe.com/terms/). The existing SPY `volatility.20` feature was verified in production through 2026-12-15 for historical realized-volatility research. The implied-volatility index remains open. |
| OMXS30 | 2009-07-17 | 4,238 | Nasdaq lists OMXS30 under its [Nordic Classic entitlement](https://indexes.nasdaq.com/Index/Overview/OMXS30). The [GIW interface](https://indexes.nasdaq.com/docs/Nasdaq_Index_Methodology_Guide.pdf#page=11) describes programmatic access for credentialed clients/partners. No corresponding free retention and research entitlement is established. Swedish rate and FX context covers distinct uses. |

The five equity Alpaca intervals are 2016-12-20–2025-08-08 (raw, exploratory only
except the exact MSFT combined replay). The three ETF intervals are
2016-01-04–2025-08-08 (bounded private replay, raw without actions). WIKI uses
its original `wiki-5713d7dccfa38f56` for the five mapped equities, 2014-01-02–2016-12-19.
Earlier history, provider boundaries and no prospective eligibility remain explicit.
The current EODHD scheduler observed all eight ready with execution authority NONE and
budget 0 SEK. Actual ETF scheduler completed six price-only retrospective replays and
wrote native feature/result lineage visible in LearningOverview. Prior WIKI, SPY and
MSFT result checksums matched after release; FRED classified 390 returns in the WIKI
buy-and-hold regime view using revised history.

[Alphabet's listing history](https://abc.xyz/investor/faqs-and-general-information/)
and [2014 10-K](https://abc.xyz/assets/investor/static/pdf/2014_google_annual_report.pdf)
establish GOOG Class C listed from 2014-04-03. The retained WIKI artifact has 690 GOOG
rows from 2014-03-27, including five before that cutoff, plus 748 GOOGL rows. Keep share
classes separate, verify the 2015 successor and 2022 split where applicable, and leave
the first five GOOG rows out of any Class C replacement. The retained artifact hash matches, and the 685 rows through 2016-12-19 had zero invalid OHLCV rows, duplicates or action records. No active GOOG acquisition
or larger watchlist is implied.

[Riksbank API reuse terms](https://www.riksbank.se/en-gb/statistics/interest-rates-and-exchange-rates/retrieving-interest-rates-and-exchange-rates-via-api/faq--the-api-for-interest-rates-and-exchange-rates/)
permit private reuse of indicative rates. [Riksbank publication](https://www.riksbank.se/en-gb/statistics/interest-rates-and-exchange-rates/explanations--interest-rates-and-exchange-rates/frequently-asked-questions-about-exchange-rates/)
is at 16:15 Swedish time, with ECB-derived rates starting 2023-11-27. [ECB reuse terms](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html)
require attribution and disclosure of transformations. [ECB reference rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html)
normally publish around 16:00 CET, and both sources give reference rates for research context.
Historical downloads retain acquisition knowledge time and revised-history classification.
[FRED SP500](https://fred.stlouisfed.org/series/SP500), [DJIA](https://fred.stlouisfed.org/series/DJIA),
[NASDAQCOM](https://fred.stlouisfed.org/series/NASDAQCOM) and [VIXCLS](https://fred.stlouisfed.org/series/VIXCLS)
remain series-specific decisions. [Cboe publishes a separate VIX historical download](https://www.cboe.com/tradable_products/vix/vix-historical-data/) from 1990. Its intended-use classification remains open. No index payload was imported.

### Bounded GOOG replay and retirement follow-up

With the retained public-domain WIKI file mounted read-only and no provider network,
the candidate imported 378 pre-successor GOOG Class C observations (2014-04-03–2015-10-01)
into a fresh isolated database. The native buy-and-hold replay yielded
`backtest-f2afb968f911583a` with
`sha256:682157304da0d3615bb03d10490f0e3fc829f209b6fb9611b15b87e51af5de63`.
A repeat using the same inspection time returned the same revision and result.
PR #157 merged at `17729e3c4a7dec4c35190558be770a293f95b89b`. Exact main CI
48999219703 and STANDARD deployment passed on 2026-12-12. The production replay with
the same inspection time returned the same revision, 378 sessions, run ID and checksum.
The authenticated research catalog and backtest API returned the persisted data.
The Google source hold remains active on all 18 revisions and Yahoo has no research
catalog entry. Post-successor data and total return remain open. The 2015 issuer Class C
adjustment and successor conversion are linked in the
[module description](../../modules/finance.md#bounded-wiki-goog-replacement--2026-12-12).

### Bounded Alphabet successor — local implementation, 2026-12-13

The separate `wiki-goog-alphabet-class-c-successor-v1` revision uses research identity
`research:alphabet-inc-class-c:02079K107:20151005-20161219`. Source provenance and purpose
are recorded in the [module contract](../../modules/finance.md#bounded-wiki-alphabet-class-c-successor--local-implementation-2026-12-13).
The retained SHA-256 remains `dd5127aae478d270150904fcbad6e96a42e461e13c3d48a1587edb9b89cea43e`;
the source is never rewritten or copied wholesale. Existing public-domain retention and
publication classification are unchanged. The source code and generated tests contain no
retained market payload, private inputs or credentials.

Actual retained-source verification used a fresh network-disabled isolated SQLite store.
The original GOOG command returned the exact previously retained research revision and
backtest checksum. Two executions of the successor command returned byte-identical
summaries for 306 sessions, 2015-10-05 through 2016-12-19, and run
`backtest-b8b6e17b485cf703` with
`sha256:194c2337012d8612800b51c342b88bbc54b77a1300e4be6bc382d2d0dd9bd8cf`.
The actual-source proof is isolated and does not establish production installation.

Regression uses generated data and hard assertions captured against accepted main
`aaca9df06350605a337efbd0e195a501ec668bc7`: 378 rows/307 deferred,
artifact `beff377861eb526bb2284a3a3d79a678206f0b4510882968e31eace27a58154b`, normalized
SHA-256 `d46916b8ccd4b3c00b11bb516089e43fcb655f5f660d9ac31c69e1e257b8e492`, revision
`wiki-goog-research-beff377861eb526bb2284a3a3d79a678206f0b4510882968e31eace27a58154b`,
run `backtest-2da0659034900e22`, checksum
`sha256:4295b96494a163d50cd4aa5539ce74bbbcfdc79ab2242001600bb88d913594e8`.
These synthetic values are distinct from the actual replay evidence above.
Local verification on 2026-12-13: build PASS (zero warnings/errors), 50 focused WIKI,
research-dataset and bounded-history tests PASS via the xUnit in-process runner, API publish
PASS, diff whitespace PASS. Documentation validation PASS using the unchanged checks with
a precomputed Git file list because the sandbox denied Node's Git subprocess. The standard
VSTest runner was unavailable due to sandbox socket restrictions; no tests were skipped in
the direct run.

Work's actual-source proof/publication remains pending. With the retained input read-only,
reuse the original inspection timestamp and normal command in an isolated initialized
research database. Compare original artifact bytes, artifact hash, revision, normalized
lineage, run ID and checksum against accepted-main evidence before and after the successor
command. Require the original 378 rows and actual run/checksum recorded above unchanged.
Then verify the successor's 306 rows, October 5/December 19 endpoints, October 2 exclusion,
Class C-only mapping, distinct revision and repeat/reopen identity. If the pinned data do not
support those counts, stop and report the mismatch; do not alter the original contract.
Verify the normal research catalog/backtest entrypoints and preserved source hash. Publish
only the public-domain subset/provenance and sanitized evidence within Work's authorization.
No actual-source, production, publication or deployment step was run by this implementation.

The older completed campaign recorded 24 attempts, all inconclusive, and zero robust
candidates. Its source and disposition metadata can be distinguished from the numeric
legacy GOOG replay. The December PR139 recovery snapshot also carries catalog metadata
for all 18 held workbook revisions and both legacy dependency identities. Add that
existing copy to the retirement scope and keep it outside new copy or restore activity.

The [Cboe VIX history page](https://www.cboe.com/tradable-products/vix/vix-historical-data)
offers daily closing history from 1990. The [website terms](https://www.cboe.com/terms/)
allow one personal, non-commercial copy under stated conditions and restrict other
electronic storage, modification and derivative use without prior written consent.
The [FRED VIXCLS series](https://fred.stlouisfed.org/series/VIXCLS) identifies Cboe
copyright and FRED's permission. These sources leave reusable local Finance ingestion
unqualified. No VIX observations were acquired. Existing `volatility.20` measures
realized volatility from raw closes and is available as separately labelled research
context. VIX measures implied volatility.

### Retirement dependencies and migration ordering

The 18 research revisions reference workbook candidate `owner-drop-9ed0c61e407dabaefa708b27`
whose generic owner-drop source label cannot identify it alone. The rejected CSV candidate
is `owner-drop-4891dca5274b57ca303e8d0d`. Custody scope must verify both artifact identities,
source files/drop markers, staged files, any prior copies, normalized rows and derived rows.
Yahoo remains separately quarantined and is included in backup exclusion checks.

Metadata checks found one source-linked native GOOG backtest (`backtest-75a9d3296e3f9228`,
`research-a7f1880044c83ede`) with 6,253 events, one fill, 3,126 curve points and one
catalog projection. One completed campaign (`campaign-cac9adb016ada14f`) references eight
held revisions in definitions and results: AAPL, EURSEK, GBPSEK, OMXS30, QQQ, SP500, SPY
and VIX. Checked feature revision references, robustness run references and source lists,
shadow source revision IDs, and learning governance/finite/recurring snapshots had zero
matches. Further release preflight must re-derive the exact dependency set and validate
any other persisted caches/references before deletion. Retain allowed source IDs,
checksums, lineage, counts and disposition metadata. A rerun on a qualified source has
a new identity. Resolve the legacy run and campaign explicitly before requesting final
deletion authorization, without copying restricted derived price values into an audit record.

Preparatory implementation (2026-12-12): `finance-google-retirement-preview STORE
WORKBOOK_SOURCE WORKBOOK_SHA256 CSV_SOURCE CSV_SHA256` in the existing Finance host opens
only an explicitly supplied existing STORE, read-only with `query_only`, before host/configuration
startup. The source arguments must exactly match persisted source values for the two candidate
IDs above; hashes use the persisted `sha256:<64 lowercase hex>` format. These are identity
inputs, not an approval mechanism. Full artifact hashes are not recorded in this section and
must not be guessed from filenames. It checks catalog/file-reference hash agreement without
opening raw artifacts. Candidate IDs, original revision/fingerprint/evidence references and
run/campaign checksums remain unchanged. No source display-name search selects candidates.

One deferred read snapshot covers the shared schema guard (99 or the exact compatible 100
pilot), metadata identity checks, canonical-promotion references, row counts, feature and native
backtest lineage, robustness run/source references, shadow references and bounded campaign
definition/result metadata. Limits are 30 seconds / 50 million SQLite VM steps, 10,000 returned
metadata rows, 8 MiB cumulative metadata, 256 KiB per JSON field and depth 64. Oversized or
unsupported metadata is reported, never treated as zero dependencies. Observation values and
native result/event/fill/curve bodies are not selected; campaign JSON is never emitted wholesale.

Retained configuration check (2026-12-16): the preview can qualify the exact retained native
backtest configuration relation through read-only `SqliteBlob` access. It excludes the known
legacy run and reads only the fixed first properties `runId`, `checksum`, `configuration`,
stopping at the configuration's closing brace. Run ID, checksum and ordered market revision
IDs must agree with native row metadata. Decoded strings and property names throughout the
configuration are compared with exact scoped identities. Header reads are independently bounded
to 2,500 rows, 32 KiB per row and 16 MiB total, with an independent 8 MiB limit for the
corresponding native row metadata.
Only a completely supported pass adds `backtest_runs.result_json.configuration:retainedNativeHeaders`
to checked relations. Unknown layouts, metadata mismatches and limits remain unverified, never
zero-reference evidence. No full result validation or checksum recomputation is claimed.
The schema 99 read-only candidate completed this relation on BigBrain without a match.
An independent bounded reader verified 1,838 retained headers against the same source
and confirmed zero exact matches. The known held GOOG result and all result bodies were
outside the native preview. The candidate reported `UnverifiedExtractedWorkbookArtifactReference`
and a time-budget exception for the direct `feature_values` relation. The previous separate
bounded metadata pass checked 2,386,755 feature rows with zero direct scoped references.
The preview still returns `ReviewOnly`, with copy and execution false.

The learning checks compare the native empty governance seed and checksum in SQL without
selecting the stored snapshot. They verify empty finite-session and recurring-program tables
from singleton keys alone. A populated or changed root remains unverified.

Output always states `PartialExactRelationsOnly`. Native references outside supported
configuration headers, embedded manifest/cache references,
further transitive references and uninspected tables remain explicitly unverified. Source or
dependency drift is reported without expanding the selected candidates. Exit 0 means the
supported preview completed without findings, 2 means findings, and 1 means no usable preview;
none establishes deletion/copy safety. Existing backups (including PR139), raw custody, SQLite
erasure and final deletion confirmation remain outside this preparatory checkpoint. No execute,
delete, copy, cleanup, scheduler, schema or rights change is implemented. All replacement gaps
and PR145 recovery prerequisites below remain in force.

The 2026-12-13 read-only appliance preview on schema 99 matched 18 revisions and 154,345
stored rows, with zero canonical promotions. The indexed lookup confirmed the legacy GOOG
run, 6,253 events, one fill, 3,126 curve points, one catalog projection and no pending
projection. The legacy campaign retained eight source references and 24 completed attempts.
A broader dependency search did not complete within the preview bounds. The extracted
workbook has no separate matching candidate-file entry in the database, and the cleanup
scope still needs independent custody and lineage verification. This receipt authorizes no
mutation or copy.

#### Bounded synthetic retirement rehearsal — 2026-12-13

[FinanceGoogleRetirementRehearsalTests](../../../tests/BigBrain.Api.Tests/FinanceGoogleRetirementRehearsalTests.cs)
reuses the preview's generated native fixture, initialized at schema 99 for this run. The
fixture contains 18 revisions, 154,345 placeholder observations, one native run and one
24-attempt campaign. It exercises a single source-scoped transaction, commit and injected rollback
after derived-row removal and immediately before commit. Exact candidate IDs, artifact
hashes and revision/run/campaign IDs select rows; a similar candidate ID with the same
source display label survives. Qualified synthetic research and unrelated native rows are
compared in full, with FK enforcement, `foreign_key_check`, explicit checks for links without
declared FKs, and native retention-count reconciliation. No runtime deletion path is added.
The committed fixture enables SQLite `secure_delete` and uses SQLite's truncate
checkpoint. A generated marker confirmed present before retirement was absent from the
fixture DB and WAL afterward. This measures the generated SQLite files only.
Local verification on 2026-12-13: **PASS**, 21/21 focused preview/rehearsal tests.

Covered removal inventory: `dataset_candidates`, `dataset_candidate_files`,
`dataset_corporate_actions`, `research_dataset_revisions`, `research_dataset_observations`,
`backtest_runs`, `backtest_events`, `backtest_fills`, `backtest_equity`, `research_campaigns`,
plus trigger-maintained `backtest_catalog_projection`, `backtest_catalog_pending` and
`finance_retention_counts`. Unrelated canonical, feature, robustness and shadow sentinels
remain unchanged. A test-local, serializable receipt retains only source/revision IDs,
hashes, fingerprints, lineage, counts and run/campaign disposition (24 inconclusive, zero
robust candidates); price/result bodies, arbitrary JSON and file paths are excluded. This
proves a metadata representation, not a deployed or durably atomic audit receipt facility.

Separately supplied production metadata reported one matching direct native run among
1,690 runs, no linked robustness results, no matching sources in 50 feature and 64 robustness
revision metadata rows, no direct shadow references, no ledger scope/result and zero
finite/recurring snapshots. A separate bounded read verified 2,386,755 feature-value
source references against the 18 held revision IDs, with zero matches. The checked
row count matched the sum in the feature revision headers. No market or feature
values were selected.
Embedded result/manifest/cache references, transitive/encoded links and other persisted
relations remain unverified; preview coverage is still `PartialExactRelationsOnly`.
File metadata confirmed two package ZIPs and two ready markers in the bound owner drop,
and two separate single-link staged files per Google candidate in quarantine. The
database has one candidate-file record per ZIP and no Google corporate-action records.
The older two logical backup manifests identify NASDAQ-WIKI alone. The prior PR139
snapshot contains the held Google revision metadata. The 2026-12-14 file metadata check found these four distinct regular staged files.
Path association for the workbook is additionally corroborated by the existing importer's
fixed extraction target within the exact candidate directory. The CSV target retains
its original member filename.

| Candidate | Staged relative path under candidate directory | Bytes |
| --- | --- | ---: |
| Workbook | `artifact/BigBrain-GoogleFinance-XLSX-Codex-package.zip` | 5,390,177 |
| Workbook | `extracted/owner-workbook.xlsx` | 6,064,540 |
| CSV | `artifact/BigBrain-GOOG-GoogleFinance-drop-package.zip` | 53,488 |
| CSV | `extracted/googlefinance-goog-raw-daily-ohlcv.csv` | 154,432 |

Each file had one hard link. Read-only custody verification matched both owner-drop
ZIPs and both staged ZIPs against the persisted package SHA-256. The SHA-256 of
each staged extracted file matched its corresponding ZIP member, using streaming
hashes with no file extraction, retained copy or spreadsheet processing.

| Staged extracted file | Verified SHA-256 |
| --- | --- |
| `owner-workbook.xlsx` | `ca59dc3440ea148359f83a84d080fdec502041913f07b8dad97790284f9b8b73` |
| `googlefinance-goog-raw-daily-ohlcv.csv` | `4751bde6f03eabeda859971088a76616283848dd0503c78889de6ffadf5c0934` |

Both owner-drop ready markers are independent zero-byte files. The preview
finding `UnverifiedExtractedWorkbookArtifactReference` describes the missing
SQLite artifact-file reference. The independent stream check verifies the
actual staged file despite that catalog gap. Historical snapshot and filesystem
disposition remain open.

On the released schema-99 baseline, bounded read-only native JSON checks matched
one known projection in 1,692 summary rows, the two known candidates in 15
manifests, and no scoped IDs in 14 validation records and one campaign scorecard.
Only exact identifier matches were returned. This coverage adds to the direct
native-column check. Embedded result bodies and transitive or encoded references
outside those checked fields remain unverified.

On 2026-12-15 there were no exact scoped identifiers in the bounded embedded metadata of
nine research runs, 18 research experiments, one learning governance row or 67 robustness
evaluations. Finite/recurring learning and prospective candidate/result tables held no
payloads in the checked snapshot. The large native backtest-body inventory was stopped to avoid a whole-store read.
A separate bounded SQLite incremental read checked only the configuration header of all
1,761 other native runs, excluding the known held run. It cross-checked native IDs,
checksums and market revision lists against the corresponding columns. The scan read
approximately 11.1 MB and found no scoped identifier in those configurations. Native
metrics, events, fills, equity and result-body fields beyond the header were outside
this read.

The backup path inventory in the Finance volume found the known source-tagged WIKI
manifests, the two legacy pre-v93 SQLite copies, the restore-staging drill copy, and
the PR139 snapshot. The PR139 SQLite file had one hard link and was 8,937,517,056 bytes.
Earlier catalog evidence identifies the held Google revisions inside that snapshot. On
2026-12-16 the API's Finance volume mount was read-write. The legacy backup parent and
PR139 directory are owned by the API UID/GID, with modes 0755 and 0700 respectively.
The snapshot file is owned by that identity with mode 0600. These observed settings
do not establish protection from the API writer. Preserve the existing snapshot
pending an eligible replacement and exact disposition. Other custody outside the
checked Finance paths and effective ACLs remain unverified.

An immutable read-only inventory on 2026-12-17 queried only exact source IDs and
migration metadata in the four named SQLite snapshots. It selected no
observation values or result bodies and made no copies.

| Retained SQLite snapshot | Google candidates / revisions / legacy replay | FRED API vintage revisions | FRED revised CSV revision |
| --- | --- | ---: | ---: |
| `bb-091-pre-migration-20260817.db` | 0 / table absent / 0 | 2 | 1 |
| BB-090 `eodhd-market-memory.pre-v93.db` | 0 / table absent / 0 | table absent | table absent |
| PR139 `market-memory.db` | 2 / 18 / 1 | 2 | 1 |
| `restore-staging/bb090-closure-drill.db` | 0 / table absent / 0 | 0 | 0 |

All four had one hard link and no adjacent WAL or SHM at inspection.
The finite PR139 replacement check compared native keys and available stored
checksums, fingerprints and observation counts against a current read-only
production snapshot. No PR139-only records or compared identity changes were
found among 305 canonical revisions, 18 research revisions, four dataset
candidates, 42 feature revisions, 1,038 backtests, 37 robustness evaluations,
one campaign, nine macro revisions and ten macro candidates. This establishes
catalog coverage for those relations as of that check. The protected replacement
and disposition evidence below supersedes the earlier open recovery check.
The older snapshot remains in custody.
An immutable follow-up on 2026-12-20 queried the three exact FRED revision IDs
and reproduced the Google counts above. BB-091 and PR139 each contain both API
vintages and the separate revised pack `fred-a98118273a99adc9`. The revised
pack's import record names the FRED graph CSV endpoint and the retained
evidence is revised history only.
The live candidate `fred-candidate-41f1bd87e4079b47` references five single-link
staged CSVs totalling 932,112 bytes. Their ordered aggregate SHA-256 matched the
candidate and the revision contains 58,196 observation rows. This used streaming
hashes and an indexed count without exporting values.
The [FRED Services terms](https://fred.stlouisfed.org/legal/terms/) restrict
storage and archiving under the general terms and separately under the API
terms. Keep both lineages out of newly prepared backup or learning scopes
pending verified source-specific disposition. The independently acquired BLS
and Treasury records have their own rights and coverage. These checks cover
only the four named Finance snapshots. No observation values or result bodies
were selected, and no files were copied or removed.

#### Retirement decision scope

The workbook selector is the exact current catalog set below. The separate CSV
candidate has no research revision.

| Symbol | Exact research revision | Observations |
| --- | --- | ---: |
| AAPL | `research-2be8e5ba1eed5177` | 11,523 |
| DJIA | `research-b331cae376e6ba07` | 11,811 |
| EURSEK | `research-47dc8d7e58ef1d45` | 8,397 |
| EURUSD | `research-cdb636e8089893bd` | 8,355 |
| GBPSEK | `research-0e6f681db395214a` | 7,224 |
| GOOG | `research-a7f1880044c83ede` | 3,126 |
| IWM | `research-68718f33f3673157` | 6,599 |
| JNJ | `research-c7e095e457b17576` | 11,759 |
| JPM | `research-9cffa7a404f8bbc1` | 11,761 |
| MSFT | `research-6bb25da6cf184406` | 10,195 |
| NASDAQ_COMPOSITE | `research-e3bb16b754e33afa` | 11,770 |
| OMXS30 | `research-184f99fc38e72935` | 4,238 |
| QQQ | `research-3bd374f3e16ab5ad` | 6,894 |
| SP500 | `research-47786d03b307c393` | 7,487 |
| SPY | `research-2f345e7310ab29d1` | 8,455 |
| USDSEK | `research-ac9b03c52dfe1c7b` | 7,381 |
| VIX | `research-21d1aa170ea0a809` | 5,607 |
| XOM | `research-77db7bcbd7f2342a` | 11,763 |

The preview records exact candidate-file checksums and a hash of each persisted file
locator, without emitting the locator. It derives the legacy campaign's four counts
from the declared disposition and identity fields. Direct experiment-to-robustness
and experiment-to-run references use native table columns. Embedded result bodies
remain outside that proof. The sorted metadata scope has a SHA-256 review identity.
An altered disposition or scope produces a different digest. This identity grants
neither removal authority nor permission to copy or restore the current store.

The latest native preview verified scope
`sha256:7ac45d377e42bc6fe077b7c28082500c0d3a99767a7ea00252cd4a37d2237d96`
on schema 99. The known legacy Google run `backtest-75a9d3296e3f9228` has 6,253
event rows, one fill, 3,126 equity points and one catalog projection. The single
known campaign retains 24 completed inconclusive dispositions and zero robust
results. Metadata proved an empty native Learning Governance seed and zero
finite/recurring roots. The exact scope also binds the 18 held price revisions,
both candidates and their checksums. The native feature-values check reached
its combined read limit. The earlier independent exact feature reference
check and staged workbook file hash remain separate evidence.

The 2026-12-20 checkpoint resolves row-level feature source IDs before tracing
dependent backtests and robustness evaluations. The read-only scan has a separate
budget on the same SQLite snapshot, so reaching it leaves that relation unverified
while the remaining catalog checks keep their budget. A generated metadata fixture
proves transitive detection even when a feature header omits the held source.
An isolated read-only diagnostic on the live store reached the shared metadata-byte
bound before the final schema inventory. The preview now captures the schema inventory
before the bounded relations, and a fixture verifies that budget exhaustion preserves
the known scope and names the unverified relations. The 2,058 live backtest
market-revision arrays occupy 8,475,516 bytes. Filtering exact lineage references
inside SQLite kept unrelated arrays out of the matched-metadata budget. Malformed
metadata remains visible to the bounded verifier. The native header check uses
its separate 16 MiB allowance for stored lineage metadata and preserves the
existing limits on reading the result configuration itself. All 37 focused
preview/rehearsal tests passed.

The updated read-only CLI reproduced the earlier review digest on schema 99.
It verified 18 held revisions and 154,345 rows, retained backtest and robustness
lineage, campaign metadata and the retained native configuration headers.
The current aggregate feature-value relation still hit its bound, and the staged
workbook still has no extracted-file entry in the candidate catalog. A capped
relation is reported as unverified. Embedded result bodies and complete backup
custody remain open. The review grants no retirement, copy or restore authority.

The same-snapshot follow-up checked catalog projection coverage and the four
native identity/source fields against all 2,058 live backtest rows. It also checked
the embedded evaluation/plan identities and run references against the relational
metadata of all 79 live robustness results. No discrepancy was reported. These
checks return only identifiers of discrepant records, without returning result
values. The isolated live preview remained `ReviewOnly`, scope
`sha256:ffb4aa2094a5bf67e38d00c9102d71f55b4cff30299f8cf7eeb5f2b5944aa343`.
The feature-value scan retained its existing bound. All 45 focused tests passed.

A separate indexed read of the known GOOG run checked its 6,253 event identity
records in both live Finance and the PR139 archive. Both had 3,127 events with the
exact held market revision and 3,126 without a market revision. Feature IDs
matched their native run and sequence numbers matched their native rows. PR139
predates the catalog projection table. The live catalog had one matching
projection for that run. A separate bounded inventory sought each distinct
run ID through the leading column of the three child-table indexes. The live
snapshot had 2,058 run IDs in each of events, fills and equity. The immutable
PR139 snapshot had 1,038 in each. Both matched their native backtest sets
exactly. This covered parent/child identities only. Other retained event
bodies and unlisted fields remain outside these checks.

A separate bounded snapshot check compared decoded exact JSON keys and strings
against the two held candidate IDs, 18 revision IDs, known backtest and campaign.
Both live Finance and PR139 matched only the two expected candidate manifests.
There were no matches in the 13 live research-run results, 24 experiment
results, 16 non-null live candidate validations or live campaign scorecard.
PR139 had empty research-run and experiment tables, plus four candidate
validations and one campaign scorecard with no matches. The checks returned
counts and matched native candidate identities only. Other embedded representations
and archive paths remain unverified.

The preview includes these five exact-reference checks in its read-only snapshot.
An unparseable value or a breached size or row limit leaves the corresponding
field unverified. The revision totals now group each of the three tables in one
query. SQLite's production query plan shows one scan of the canonical
observations index for all held revision IDs. All 47 focused tests passed.
After a production attempt returned `IdentitySchemaOrReadBoundNotVerified`,
two bounded read-only diagnostics executed the same snapshot reader. The
readback verified schema 99, all five JSON fields, all three revision-count
relations and 18 held revisions with 154,345 rows. It returned `ReviewOnly`
with scope `sha256:5842f966affdae9da8dc82527539ef5f3fec44c760da8bd6101ad4ef6ef71194`.
The feature-value scan reached its bound, and the sole finding was the missing
workbook candidate-file reference. The independent indexed counts and JSON
checks above retain their individual scope.

On 2026-12-26 a separate metadata-only read completed this bounded relation
check without changing the preview. The exact set of 18 held workbook revisions
had digest
`sha256:46cd46e1d9feda0cab92a5200b395f7889f551bf8bc9c0bd3eb31133689892d1`.
The schema-99 production snapshot had zero exact Google source-revision
references across all 2,905,371 `feature_values` rows. The immutable PR139
original was read in place and had zero across all 1,937,187 rows for the
same exact set. This covers the direct `feature_values.source_revision_id`
relation in those two snapshots. Other result-body references, candidate-file
registration, and physical disposition still require their own evidence. The
production store and the PR139 original were not copied or modified.

As separate first-party replacement-source evidence, [OCC memo 50543](https://infomemo.theocc.com/infomemos?number=50543)
identifies Alphabet Class C GOOG (CUSIP `02079K107`), its 20:1 split, the
2022-07-01 record date, 2022-07-15 distribution and 2022-07-18 ex-date.
[Alphabet's SEC filing](https://www.sec.gov/Archives/edgar/data/1652044/000119312522167375/d294315d8k.htm)
reports the ratio, record date, distribution and expected start of adjusted
trading on July 18. The already restored Alpaca SIP raw GOOG revision
`alpaca-sip-history-0b6c984a1e6919e3664bc8510b442445f3967aecac13e3794acffde7d8fc0835`
contains the July 14, 15, 18 and 19 sessions. Its June 7, 10, 11 and 12, 2024
sessions also cover the first cash dividend. One bounded EODHD Free request
identified June 10, 2024 in the [provider's ex-date field](https://eodhd.com/financial-apis-blog/new-field-to-dividends-api).
The record date of June 10, payment date of June 17, and unadjusted USD 0.20
matched [Alphabet's filing](https://www.sec.gov/Archives/edgar/data/1652044/000165204424000079/goog-20240630.htm).
The raw revision remains exploratory. No normalization, import or replay
qualification was applied.

A follow-up read of the same exact retirement selector completed the typed
robustness-child and campaign dependencies in both stores. Of 2,154 live and
919 PR139 native robustness run references, none points to the held GOOG replay.
There were no held identifiers in live robustness windows (221), cost sensitivity
(455) or parameter sensitivity (210), or in the corresponding PR139 rows
(119, 185 and 84 respectively). Each store had one campaign. Its definition and
results referenced the held dataset, but neither contained a link to the held
replay. The live replay had one SQLite catalog projection and no pending
projection. The existing delete trigger invalidates these two relations for
the exact deleted run ID. PR139 predates the catalog projection. The check
returned only aggregate metadata from read-only snapshots and touched no
held artifacts. Other retained backtest bodies and external archive copies
remain outside this dependency check.

A separate read verified that the staged workbook's checksum matches all 18
native revision records. It found zero additional candidate-file rows for that
checksum. The protected WIKI archive still contained the checksummed 3,722
observations, with no aliases under the live API or Web mounts. The same
provider-tagged export and host publisher protected the full observed
canonical-only WIKI replay set in four bounded archives:
`finance-backup-426265ea1b5fee9a`, `finance-backup-6a037c91a9db2502`,
`finance-backup-77fd43d2a38321e3` and `finance-backup-a4afc9ebf2d6ca2d`.
Their manifest identities matched all 183 native backtests and three
robustness evaluations tied solely to WIKI canonical revision
`wiki-5713d7dccfa38f56` and feature revision `feature-3833eb92bb641e51`.

A cold-restore rehearsal found that the existing export omitted two
native companion relations. The same export now serializes the selected
`revisions` and `revision_price_capabilities` rows, with the original
timestamps and price-capability metadata. Both were published in the
protected companion archive `finance-backup-736dc3e7a5f4bb0b`; the
previous four archives needed no rewrite. Restoring solely from the five
protected archives into a fresh isolated database reproduced all 3,722
observations, all 183 backtests and all three evaluations. The native
foreign-key and integrity checks passed, and the authenticated API read
`backtest-275b4f68904a4f76` with its original checksum. Each archived
payload was checked against its manifest. This proof excludes other
providers and the separate WIKI research-only revisions. A separate verified
copy of this WIKI-only cold restore then passed the #145 schema-100 migration,
restart and catalog readback under the installed schema-99 predecessor.
Native checksums and all 183/3 result identities remained equal. This
exercises the archived canonical WIKI set; production migration still
requires the complete permitted backup.

The live API identity had write access to both the PR139 archive file and its parent. That
archive remains outside the protected replacement proof. The same API identity
also had write access to the BB-090 pre-v93 and restore-staging files. The
restore-staging and BB-091 parents were writable and traversable, while the
BB-091 file itself was not writable. These access probes made no write, delete
or rename attempt and do not establish replacement custody.

The #145 isolated rehearsal with the expanded #172 pack and one exact
public-domain WIKI native backtest preserved all 130 observations and the
WIKI result checksum. After checksum restore and schema-100 migration, the
predecessor catalog readback and the authenticated replay reproduced the
isolated analysis, with 77 improving-labor, 19 stable-labor and 29 unknown
returns. [Early BLS checkpoint](https://github.com/T-bear/BigBrain/pull/172)

A separate read-only projection on the released schema-99 store selected only
the two named production BLS-GovInfo revisions and the independently
qualified Treasury revision. With the expanded isolated BLS pack, the
provider-tagged sample contained 286 BLS observations and 17,514 Treasury
observations. The checksummed SQLite restore, schema-100 migration, restart,
predecessor catalog readback and integrity check passed. Candidate, revision
and observation hashes matched before and after the restore, including the
original production acquisition timestamps. The authenticated context read
preserved the April 10 boundary, returned BLS as causal and Treasury as
exploratory, and retained all 17,514 Treasury observations. This macro-only
proof leaves complete production archive coverage and protected replacement
custody open.

#### Protected replacement coverage and remaining scope, 2026-12-20

The production snapshot was compared with the protected WIKI manifests by
native revision, feature, backtest and robustness IDs. The following
provider-scoped native recovery artifacts were independently published in
private host custody. Each restored database was made from the archived
bytes, not a second production read. The scope was verified against its
manifest and exercised through isolated schema 100 migration, restart and
schema-99 predecessor catalog readback. The installed production schema
remains 99.

| Scope | Protected archive and restored data |
| --- | --- |
| WIKI research-only Alphabet Class C | `wiki-research-9c35e876c3df1e23`, two revisions (684 rows), both sealed receipts and two saved backtests verified through the authenticated API. |
| Alpaca Basic historical SIP raw daily bars | `alpaca-sip-7cb59560022ccc52`, all ten revisions (23,598 rows), ten sealed receipts and one independently bound native backtest. The private local scope follows the existing owner decision and does not settle termination rights. |
| Alpaca replays with issuer actions | `alpaca-issuer-replays-5317afeea4a25f23`, six saved replays with exact native issuer/SEC action lineage, restored with the SIP companion. The authenticated readback matched the seven saved replay checksums. |
| Alpaca Basic historical IEX evidence | `alpaca-iex-a916d0684393742e`, nine original daily receipts, seven mapping edges, one mapping manifest and one clock row. Exact owner-accepted policy and receipt checksums verified. Isolated restoration does not activate observation or execution authority. |
| BLS and Treasury | `public-macro-88ee7fcc67f5f69c`, all three BLS revisions and the single Treasury revision (17,800 observations), four original staged artifacts. Authenticated readback preserved causal BLS and exploratory Treasury separation. |
| First-party European policy rates | `europe-policy-rates-241916e04f0d2838`, ECB MRR and Riksbank policy rate (11,536 observations), two original staged artifacts. Restored source, series and exploratory class passed authenticated readback. |
| Exact European reference FX | `europe-reference-fx-1d02ae8a46d73c9a`, three directly sourced ECB revisions and the post-transition Riksbank GBP/SEK revision (13,041 observations), four original staged artifacts. Restored source, series and exploratory class passed authenticated readback. |

These native recovery packages are separate from the BB-085 WIKI JSON
inventory. The original source artifacts are preserved verbatim with the
native candidate provenance, source identity and acquisition date. The new
public/private recovery directories are owner-only. Archive files are
single-link and read-only, with no ancestor or alias mount in the live API
or Web containers. No runtime configuration or existing archive changed.

Eight replays outside the stored WIKI/Alpaca backtest archives are recoverable
from protected inputs. The existing model-free ETF builder was run entirely
in isolation on the SIP archive, including the three pinned sealed receipts
at their native quarantine locations. Use as-of `2026-12-11T17:30:00Z` and
revision-set checksum
`sha256:63d5408ef48722e42ca89f0fa3b4c2b1952ebce3d2facada46b638db1b8241ff`.
Its six persisted runs matched the production run IDs, checksums and three
transient feature identities. The read-only
`finance-historical-backtest-preview` ran against the WIKI cold restore at
`2026-12-03T10:40:00Z` with snapshot checksum
`sha256:ad5db63d5996463ea4ce23a9c28fe53e14aadcd137616dce6267f9bf997c405e`.
Both historical runs matched the production checksums and feature identity. These paths regenerate their transient
features. A persistent feature-table row is unnecessary for these eight
replays. No provider request, scheduler activation or model execution was
used in these rehearsals.

The private `historical-terminal-abe2c2f7260d7daf` manifest binds the two
original completed scheduler rows to the same eight run, checksum and feature
identities. After regenerating the replays on isolated copies, restore each exact
`terminalOpportunity` into `research_schedule_opportunities` and check its
`replayIdentities` through the corresponding historical evidence view.
The native WIKI and ETF views returned both terminal statuses and all eight
exact results after schema 100 migration, restart and predecessor readback.
Both rows retain the original RESEARCH / 0 SEK / NONE evidence. The
private `cadence-evidence-47fbbc5d269e68c4` package separately preserves the
single BB-088 timestamp/status row. The original columns and values survived
schema 100 migration, restart and predecessor readback in isolation.
The test did not require a new copy of EODHD prices or an active cadence.

The 2026-12-20 owner decision authorizes source-tagged protected local
copies and isolated restore for qualified data under the applicable provider
terms. The EODHD Free scope is exactly 408 production revisions and 102,720
observations with the attributable source, research, result, risk and
operational records. ADR 0028 restricted private handling remains in force.
Google and Zenodo/Yahoo are excluded. This decision does not authorize
redistribution or Google destruction.

The restricted package `eodhd-free-0356371926738e9d` completed
on 2026-12-21. Its manifest verifies 436 artifacts, including all 408
source payloads and 28 provider-selected native tables. The protected
restore recovered 408 revisions, 102,720 observations, 410 acquisition
records, 54 feature revisions, 1,863 backtests, 44,214,778 event rows and
76 robustness evaluations. It also recovered 24 completed experiments,
13 terminal research runs, their 63 scheduler opportunities, the linked
operational evidence, 1,218 shadow predictions, 1,170 outcomes and 1,170
risk evaluations. It preserved the exact terminal states and left the
isolated scientific lease empty.

The source-tagged archive passed artifact hashes, SQLite integrity and
foreign-key checks, isolated schema 99 restore, schema 100 migration,
restart and predecessor readback. Authenticated EODHD backtest, robustness,
shadow and risk details matched their native identities. The deployed
H.15 baseline `3dd24f16b662c9585382f5630fd9567d46f8cc73` also reopened the
same isolated schema-100 store and returned the same catalog. The package
is stored outside the live API and Web mounts with owner-only access.

A second isolated read used the previously restored copies together on
schema 100. The admitted EODHD, WIKI, Alpaca SIP/IEX and public macro sets
composed with exact native-key conflict checks. The resulting store had
409 canonical revisions, 106,442 canonical observations, 24,282
research-only observations, 16 macro revisions with 86,256 observations,
2,063 backtests, 79 robustness evaluations and 65 terminal scheduler
opportunities. The existing two WIKI terminal replays and six ETF terminal
replays were included. The only overlap among the ETF replay sets matched
the retained run checksum. Foreign-key and authenticated macro context
checks passed, along with two WIKI result checksums. The combined scope
excluded held Google and unqualified FRED and Yahoo data. No scientific
lease or model authority was introduced into the isolated store.

### PR139 exact replacement and disposition, 2026-12-21

The existing combined isolated restore was compared directly with the retained
8,937,517,056-byte PR139 `market-memory.db`. The catalog-only comparison used one
read-only transaction per database and selected native identities, available
stored checksums/fingerprints, counts and selected states. The recovery set was
not recreated. The PR139 file had one hard link and no adjacent WAL, SHM or
rollback journal. Its streamed file fingerprint was
`sha256:186dc024b50f7aaa7ab336ca213ad82c15e2ca8ec90ea98201fa317b33f286d4`.
The file identity and timestamps were unchanged during hashing. The deployed API
identity still has write access to the file and its containing directory.

| PR139 relation | Direct comparison with the protected replacement |
| --- | --- |
| Canonical market and feature revisions | All 305 market and 42 feature revisions matched on native ID, checksum and counts. |
| Backtests and robustness | 1,037 of 1,038 backtest checksums and all 37 robustness checksums matched. The excluded backtest is the held Google replay. |
| Dataset metadata | The WIKI candidate matched on source, archive bytes, archive SHA-256 and canonical binding. The two exact Google candidates and 18 revisions in the retirement selector, one legacy replay and one campaign were absent as intended. Zenodo candidate `zenodo-20192822-v1` remains quarantined. |
| Macro metadata | Six revisions and six candidate bindings matched the retained source and artifact hashes. The three FRED revisions and linked candidates remain excluded pending the route-specific evidence. ECB candidate `ecb-candidate-cec0507f8bd6b80e` was rejected and has no promoted revision. Live read-only Finance still shows Yahoo retained in manual review and the ECB candidate rejected without a linked revision. |
| Operational and learning metadata | The singleton governance checksum, all 44 scheduler opportunity IDs and states, all 906 prediction IDs and states, all 858 outcome IDs and their prediction references, and all 858 risk evaluation IDs matched. These are identity and state checks against the existing native payload recovery evidence. |

The rejected ECB candidate is now covered by the owner-only package
`pr139-ecb-rejected-b2d4f531e7f4d288`. An immutable read selected the
one native ECB metadata row from PR139 by exact provider and candidate ID.
Its recorded checksum and schema fingerprint matched the prior inventory.
An isolated SQLite restore reopened the row with its original FAIL /
REJECTED status and no canonical revision. The rejected provider payload
remains in its existing custody. The package holds metadata only. PR139's
file identity and timestamps were unchanged during the check.

The file is a mixed-custody retirement candidate. Keep it until the preserved
FRED lineage has a lawful verified replacement or a documented source-specific
disposition and the owner separately approves irreversible Google retirement
for the exact file. The proposed Google scope covers only this named PR139
database alongside the separately reviewed live and staged Google scope.
Keep BB-091 and the non-Google backup sets outside the PR139 operation. Before
any approved removal, recheck the selected file identity, link count, adjacent
SQLite files and its recovery role. After removal, verify the intended path
is absent, the protected manifests remain intact and Finance's authenticated
readback and runtime still pass. No file was copied or removed.

Remaining production recovery gaps in the same inventory:

| Scope | Excluded or unresolved evidence |
| --- | --- |
| FRED custody | Three revisions, 58,268 rows, including 72 API-vintage rows. Existing custody remains. The published FRED service and API terms contain route-specific archive restrictions. New copies of the three FRED originals require the applicable exception or permission covering the graph export and the two API vintages. |
| Excluded candidates | The held Google set is the exact retirement selector above, with its one legacy run and completed campaign. Keep existing copies until authorized disposition. Yahoo remains quarantined, and the one rejected ECB artifact has no promoted revision. |
| Learning authority | The current store had no prospective candidates/results or active finite/recurring learning sessions. Historical activation still requires the separate trusted profile, protected journal and reserved owner decision. |

Protected package `riksbank-legacy-fx-99807da5d944fc6d` holds five
owner-authorized Riksbank revisions, 17,411 observations and five original
source artifacts. The exact native rows and artifacts passed isolated schema
100 migration, restart and predecessor readback. The restored provenance
preserves three pre-transition releases and two cross-transition releases. The qualified
GBP/SEK revision begins on the documented 2023-11-27 transition; publication
attribution remains Sveriges Riksbank, with the ECB calculation provenance.
The ECB series metadata identifies the ECB as source for the three exact
series. [Riksbank source transition](https://www.riksbank.se/en-gb/statistics/interest-rates-and-exchange-rates/retrieving-interest-rates-and-exchange-rates-via-api/faq--the-api-for-interest-rates-and-exchange-rates/)
· [ECB reuse policy](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html)
· [ECB EUR/USD series](https://data.ecb.europa.eu/data/datasets/EXR/EXR.D.USD.EUR.SP00.A)
· [ECB EUR/SEK series](https://data.ecb.europa.eu/data/datasets/EXR/EXR.D.SEK.EUR.SP00.A)

The exact FRED and legacy Riksbank macro revisions are:

| Provider revision | Observations | Source scope |
| --- | ---: | --- |
| `fred-5800c2de8f2ef185` | 36 | API vintage |
| `fred-9300bb944c8c319d` | 36 | API vintage |
| `fred-a98118273a99adc9` | 58,196 | Graph CSV |
| `riksbank-59a0bf52c63b994b` | 5,025 | GBP/SEK, pre-transition |
| `riksbank-6c240515b912e8d4` | 5,021 | EUR/SEK, crosses transition |
| `riksbank-8831f43793dfc2ed` | 1,662 | EUR/SEK, pre-transition |
| `riksbank-93257f77777353ae` | 681 | USD/SEK, pre-transition |
| `riksbank-e886713bdcaad783` | 5,022 | USD/SEK, crosses transition |

The Federal Reserve Board's first-party H.15 SDMX archive provides a
replacement source for the DFF reference interval. The exact daily series
`H15/H15/RIFSPFF_N.D` has 26,468 consecutive observations from 1954-07-01
through 2026-12-17, including all 26,342 dates in the FRED DFF interval
through 2026-08-13. Protected package `board-h15-effr-4c2627f731a2bcdc`
binds the Board archive digest to the extracted series and verified readback
from sealed custody. A disposable Finance store restored the series through
the native macro writer and as-of reader as `fed-board-h15-d9fa959c33a7bc4e`,
using the observed acquisition time `2026-12-20T19:36:29.009694Z`. The
isolated schema 100 migration, restart and predecessor each returned all
26,468 exact rows as revised-history evidence. The causal and pre-acquisition
reads returned zero. PR #175 merged as `3dd24f16b662c9585382f5630fd9567d46f8cc73`.
Exact main CI, STANDARD and authenticated production readback passed. The
pinned maintenance import promoted all 26,468 rows under `FED-BOARD-H15`.
The historical cutoff and causal exclusions held, and the saved WIKI
replay checksum matched its prior evidence. Protected package
`board-h15-production-4350403a546aa2ec` preserves the promoted revision,
exact source artifact and original native candidate metadata. Its cold
restore passed schema 100 migration, restart and deployed H.15 predecessor
readback. The FRED original keeps its distinct acquisition route, revision
and custody.
[Board series](https://www.federalreserve.gov/datadownload/Preview.aspx?pi=400&preview=H15%2FH15%2FRIFSPFF_N.D&rel=H15)
· [Board reuse policy](https://www.federalreserve.gov/disclaimer.htm)
· [FRED service and API terms](https://fred.stlouisfed.org/legal/terms/)

The two COMPLETE WIKI originals from the live API's writable backup directory,
`finance-backup-3b093584173d74f6` and `finance-backup-8b549915b4e4129c`,
now have byte-identical copies in protected package
`wiki-originals-58ca3be83a8ba469`. Their 495,977,922 and 495,977,949 byte
payloads were streamed under the existing owner-authorized WIKI scope using
the already captured manifest commitments. The sealed copies match the original
source policy, 3,722 observations, one feature, 183 backtests and three
robustness identities, and exclude the exact held Google identities.
The protected split archives remain the exercised native cold restore path.
The originals remain in the live directory, so original disposition and
complete H5 cutover remain open.

No complete protected replacement or production migration follows from
these scoped restores. Keep PR139 and the existing held copies in custody
until the remaining provider and operational evidence is resolved.

| Item | Proposed disposition | Evidence still needed before irreversible action |
| --- | --- | --- |
| Workbook and CSV candidates, 18 research revisions and 154,345 rows | Keep a metadata receipt with candidate/revision IDs, both package checksums, workbook and dataset fingerprints, original provenance, counts and disposition. Remove only the two exact candidates and the rows joined to their scoped revisions. | Reconcile the decision receipt with the exact current baseline. Close relevant embedded lineage across retained records without acquiring held price/result values. |
| Known native GOOG run and completed campaign | Keep original IDs/checksums and 24-inconclusive/zero-robust disposition. Remove only the scoped native run bodies and projection and the exact campaign bodies. | Verify that retained archives and result caches have no operational dependency on those bodies. |
| Two ZIPs and two ready markers in the owner drop, two separate ZIP/extracted pairs in quarantine | Bind paths to the respective candidate and retire each confirmed original once. The container drop view is a bind alias. | Re-verify the matched package, extracted-file hashes and ready markers immediately before a confirmed operation. |
| December PR139 full SQLite snapshot | Preserve in its existing custody during preparation. Replace its recovery role with an eligible, independently protected backup that clears the isolated restore proof. | Resolve source-specific retirement of the exact old snapshot and any independently verified copies. |
| Unrelated provider data and evidence | Preserve unchanged. Keep Yahoo outside the authorized backup scope. | Verify remaining classes and obtain explicit confirmation for the final irreversible Google scope. |

The intended sequence is exact-scope verification and receipt preservation, separately
approved source retirement, absence and SQLite storage verification, permitted
provider-tagged backup, isolated restore, schema-100 migration and predecessor readback.
A qualified WIKI-only isolated proof can exercise that last path before the full store is eligible.

Use source-scoped maintenance only after replacement and explicit irreversible-action
approval. Prove the exact retirement set and unrelated row preservation first on generated
fixtures. Verify storage handling for deleted SQLite pages and WAL via the SQLite API and
existing maintenance contract, plus raw/derived artifact inventory. Logical row absence
alone is insufficient to classify a complete database copy as permitted. A generated SQLite 3.46.1 fixture verified transactional rollback, unrelated-row preservation and absence of an oversized retired marker after secure deletion and SQLite checkpoint. That fixture does not establish production custody or erasure. No manual WAL/SHM
deletion. After permitted custody and absence are verified, follow [ADR 0028](../../adr/0028-finance-provider-tagged-backup-restore-and-cleanup.md)
and the [full pre-migration snapshot contract](../../operations/backup-restore/README.md#befintligt-modulunderlag).
Create the permitted complete source-tagged snapshot, verify isolated restore and schema 100
migration/rollback on an actual current-baseline copy. No production schema migration follows
from this inventory; the live migration ledger remains at 99.

Two bounded AAPL.US probes on the active EODHD Free account returned HTTP 200 on 2026-12-12.
For 2025-12-15–2026-12-11, dividends returned four entries with currency, ex/record/declaration/
payment dates and adjusted/raw amount fields; splits returned an empty list. On
2026-12-16, two further explicit Free endpoint probes returned one issuer-confirmed
split each: AAPL 4:1 on August 31, 2020, and KLAC 10:1 on June 12, 2026. Each
bounded probe consumed one call. The account reported its 20-call ceiling, and
the probes retained no payload or market observation. [Apple SEC notice](https://www.sec.gov/Archives/edgar/data/320193/000032019320000060/a8-kexhibit991q3202062.htm),
[KLA SEC notice](https://www.sec.gov/Archives/edgar/data/319201/000119312526212093/d116682dex991.htm). The account
reported the Free 20-call ceiling and the post-probe usage endpoint showed two calls.
[Plan details](https://eodhd.com/help/plans) and [personal storage terms](https://eodhd.com/help/storage)
support the fixed free product and private provider-tagged retention. Empty splits establish
endpoint access for the tested request only. No corporate-action payload was retained,
and no pilot or migration was activated.

## Current source decisions (updated 2026-08-31)

- WIKI mirror `kmfranz/trading_pairs`: public-domain evidence is first-party Nasdaq Data Link;
  LFS pointer and downloaded SHA-256 agree. The 2016 snapshot passed and only AAPL, MSFT, JPM,
  XOM and JNJ were promoted to `wiki-5713d7dccfa38f56`.
- Zenodo DOI `10.5281/zenodo.20192822`: CC BY 4.0 covers author curation, but the record says
  rows came from Yahoo Finance/yfinance. Underlying redistribution provenance is unresolved,
  so it remains quarantined/manual-review and published zero canonical rows.
- BB-086 verified that the retained WIKI artifact has zero SPY/QQQ/IWM rows. Eight bounded ETF
  candidates failed before acquisition: no new raw artifact entered quarantine. Host-level CC0,
  CC BY or MIT cannot replace missing underlying market-data rights; Stooq's browser verification
  remains a technical stop condition. Candidate research evidence lives in the BB-086 report.
- BB-120 revalidated that EODHD Free exposes approximately one year at 20 calls/day; longer
  history and Bulk EOD are paid capabilities. Delisted and separate corporate-action access on
  the active Free product remains `UNKNOWN`. No request may infer entitlement from endpoint
  reachability.
- SEC EDGAR and Eurostat have first-party zero-cost/public reuse evidence but are filings/reference
  and macro/statistical sources, not longer daily-OHLCV artifacts. They require their existing or
  a separately approved source-specific semantic path; they are not forced through OHLCV-v1.
- No BB-120 candidate cleared every rights, provenance and technical gate. Zero artifacts were
  acquired, zero candidates were added and zero canonical revisions were created.
- BB-121 classifies the persisted WIKI snapshot as `STATE A`: retain and reuse; do not redownload.
  The candidate was validated as one immutable artifact, while canonical insertion deliberately
  selected exact `EodhdCatalog.Watchlist` mappings. Five mapped equities already contain all of
  their available 2014–2016 rows; the other ticker strings are not canonical identities.
- Reusing the same bytes for a wider cohort would require a distinct candidate/revision decision
  and explicit historical instrument, venue and validity mappings. It must not overwrite or widen
  `wiki-5713d7dccfa38f56`, and no provider may be stitched into another revision.
- A bounded read of the retained WIKI artifact on 2026-12-17 identified a separate
  non-survivor candidate, Whole Foods Market (WFM). Its 732 rows cover
  2014-01-02–2016-12-19, with 16 absent sessions compared with the accepted AAPL
  calendar, one OHLCV validation failure, zero split flags and eleven dividend
  flags. The longest complete date window has 197 sessions
  (2016-03-11–2016-12-19); that count does not establish row-level eligibility
  for the window. The [issuer annual report](https://www.sec.gov/Archives/edgar/data/865436/000086543616000366/wfm10k2016.htm)
  provides contemporary identity, and its [2017 Form 8-K](https://www.sec.gov/Archives/edgar/data/865436/000114420417045261/v474128_8k.htm)
  records the acquisition/delisting. No WFM revision was created. Its absent
  sessions and cash-action provenance need explicit treatment before replay,
  and one such sample cannot reconstruct a historical universe.
- Stooq remains `HUMAN CONFIRMATION REQUIRED`; browser-visible history and technical URLs are not
  entitlement evidence. No access-control challenge may be automated or bypassed.
- BB-122 confirms that WIKI ticker text and price-date coverage are not historical security
  identity. Existing effective-dated mappings can express a proven interval, but promotion also
  needs durable authority/source-document, stable-identifier, event, venue and limitation lineage.
  Current exchange directories cannot back-prove 2014–2016 membership. The bounded pilot is
  `STATE B`: selected filings work, but reconstruction is substantially manual. No cohort mapping
  or promotion occurred and no identity/provenance system was duplicated.

## Retention and cleanup

Public-domain WIKI quarantine/canonical evidence is indefinite and backup-eligible when the
backup inventory supports source tags. CC BY evidence retains attribution. Manual-review
artifacts remain until an explicit cleanup decision. Rejected large payloads may later be
removed while retaining sanitized manifest/evidence; cleanup never deletes canonical data.
EODHD retention/deletion remains independent and must never match WIKI/Zenodo by shared symbol.

BB-085 implements the cleanup state `Retained → CleanupPending → PayloadDeleted` only for
aged `Rejected` candidates. The raw payload may be removed, but candidate/file metadata,
SHA-256, manifest, provenance, validation and rejection evidence remain. Restart resolves
an interrupted pending state from actual payload presence. `ManualReviewRequired` and
`Promoted` are not automatic cleanup targets; canonical tables are outside this operation.

## Macro candidate evidence (BB-090 closure)

Macro Memory uses the same evidence philosophy without forcing macro rows through equity OHLCV validation. A FRED artifact is copied into Macro quarantine before parsing; the candidate records the first-party source URL, provider, artifact names/hash, acquisition time, rights evidence, expected series IDs, schema fingerprint, validation result and promotion decision. Only `PASS` can reference an immutable Macro revision. Malformed or wrong-series candidates remain `FAIL/REJECTED` and have no canonical revision. Re-ingesting the same artifact is idempotent.

Revised-history CSV and official API vintage evidence coexist as distinct evidence classes. A point-in-time request must select `POINT_IN_TIME_CAUSAL` explicitly and never falls back to `REVISED_HISTORY_EXPLORATORY`. The optional API key is runtime secret configuration only and is never candidate provenance.

### Mixed-custody release dependencies — 2026-12-21

The FRED hold can be applied at the acquisition and active query boundaries
without a data migration. The existing Finance data volume and PR139 still
contain held FRED alongside other sources. PR139 also contains the scoped
Google set; deleting the whole file would delete held FRED from that copy.
The Google maintenance preview is read-only and has no guarded removal path
that establishes exact Google erasure from the mixed SQLite file, its WAL and
deleted page custody while preserving FRED. Keep PR139 and the existing
originals. The already verified source-tagged recovery proofs continue to
cover the eligible material.

The schema 100 migration adds EODHD-only schema objects. Source passivation
changes neither the physical contents of the mixed database nor the need
for a recoverable pre-migration state. A full file copy would capture held
FRED; a source-tagged restore recovers the eligible scope only. The existing
STANDARD backup excludes the Finance volume and rejects a production schema
change. The source-only plan in #145 therefore remains ineligible for
production execution. Preserve the existing recovery evidence and keep
both live operations open until each has a permitted, verified recovery path.

### GovInfo BLS summer and early autumn 2014 vintages

The explicit `summer-2014` pack adds 104 observations in the seasonally
adjusted all-items CPI-U and all civilian workers' unemployment rate. PDF
layout and coordinate extraction independently matched each value. The
full-document PDF digests match GovInfo PREMIS. The contemporaneous
ingestion date also matches MODS. PREMIS records an October 2022 access
reprocessing event for these issues, as it does for the previously
admitted May issue. The current PDF fixity and the archive ingestion dates
are recorded separately. [BLS rights](https://www.bls.gov/bls/linksite.htm)
· [GovInfo rights](https://www.govinfo.gov/about/policies)

| Issue | Data as of | PREMIS ingestion | First eligible boundary UTC | PDF SHA-256 |
| --- | --- | --- | --- | --- |
| [June](https://www.govinfo.gov/metadata/pkg/ECONI-2014-06/premis.xml) | 2014-07-03 | 2014-07-10 | 2014-07-11 04:00 | `22ad1fbfcbfa1f4b898737e0e2aaa2eb636f2c84e14a6c88a76561473d192ad3` |
| [July](https://www.govinfo.gov/metadata/pkg/ECONI-2014-07/premis.xml) | 2014-08-05 | 2014-08-08 | 2014-08-09 04:00 | `e8c96a8e318708a9f663a937f9a6925821b02647ffb3197ef3a461c2b47ee3de` |
| [August](https://www.govinfo.gov/metadata/pkg/ECONI-2014-08/premis.xml) | 2014-09-05 | 2014-09-11 | 2014-09-12 04:00 | `212055efa1bad14de8c8f2db153e223f2839cb1ccd74e23ed2c0cc7b0c33c3da` |
| [September](https://www.govinfo.gov/metadata/pkg/ECONI-2014-09/premis.xml) | 2014-10-03 | 2014-10-09 | 2014-10-10 04:00 | `1c5e5c985228a8ac329d29baef612d51e4cb8ccdb51ab17723b4775029e74f76` |

The normalized digest is
`54c8b9ff451adf0be5f6656df304a67217a796f110423e30d2c6b14eb6f0e9bb`.
Each session uses the one-month freshness limit of its latest eligible issue.
The first boundary, gaps between issues and cutoff after the last eligible
issue keep their unknown classifications. The three earlier pack selectors
and their existing persisted identities retain their separate scope.

### Bounded late-2014 BLS archive evidence — 2026-12-26

The explicit `late-2014` pack adds 78 observations from the seasonally adjusted
all-items CPI-U and all civilian workers' unemployment tables. PDF layout and
coordinate extraction independently matched all values. Full-document SHA-256
matches GovInfo PREMIS. The contemporaneous ingestion date matches MODS.
PREMIS separately records an October 2022 access reprocessing event for
each issue. The January 2015 boundary protects the published December
unemployment revisions. [BLS rights](https://www.bls.gov/bls/linksite.htm)
· [GovInfo rights](https://www.govinfo.gov/about/policies)

| Issue | Data as of | PREMIS ingestion | First eligible boundary UTC | PDF SHA-256 |
| --- | --- | --- | --- | --- |
| [October](https://www.govinfo.gov/metadata/pkg/ECONI-2014-10/premis.xml) | 2014-11-07 | 2014-11-14 | 2014-11-15 05:00 | `bb212cebf1f8b02c4c69bc20ed2c1bae52b8fe3a5fb7e492ed3f070b302aaee1` |
| [November](https://www.govinfo.gov/metadata/pkg/ECONI-2014-11/premis.xml) | 2014-12-05 | 2014-12-10 | 2014-12-11 05:00 | `cf3745702576dc1bcfe2de3c7d67f87a45bf1b3415def002bbce7fb302a48994` |
| [December](https://www.govinfo.gov/metadata/pkg/ECONI-2014-12/premis.xml) | 2015-01-09 | 2015-01-14 | 2015-01-15 05:00 | `af9ddf172a773ae74fbde4e664e315241da7940f084251d6f38b0ab31be86fd8` |

The normalized digest is
`d01a63cb890bb03e7a50bc92adce26c14b80c4d239a3fcf099afd18fc942acb3`.
Two isolated imports returned `bls-govinfo-d43ccc82e300220a` with 78 rows
and preserved the original acquisition time. The owner-only recovery
package `bls-govinfo-late-2014-d01a63cb890bb03e` passed isolated SQLite
schema 99 restoration and exact row comparison. The authenticated read
classified 58 of 377 returns in WIKI `backtest-f2afb968f911583a` as low
inflation and improving labor. The other 319 kept unknown inflation and
labor, and rates and yield curve were unknown throughout. The original
backtest checksum matched and the archive was unchanged. Each issue starts
after its own ingestion with the same one-month freshness bound. Existing
pack identities remain independent and FRED remains passivated.

### Bounded first-quarter 2015 BLS archive evidence — 2026-12-26

The explicit `q1-2015` pack adds 78 seasonal CPI-U and all civilian
workers' unemployment observations. Full-document SHA-256 matched the
GovInfo PREMIS records and the ingestion dates matched MODS. PDF layout
and coordinate extraction independently matched every selected value.
The first eligible cutoff is the next New York midnight after ingestion.

| Issue | Data as of | PREMIS ingestion | First eligible boundary UTC | PDF SHA-256 |
| --- | --- | --- | --- | --- |
| [January](https://www.govinfo.gov/metadata/pkg/ECONI-2015-01/premis.xml) | 2015-02-06 | 2015-02-13 | 2015-02-14 05:00 | `44d407d9f4ac9828903c65407e326319c6e8060480f13b08aa1a9364a328322d` |
| [February](https://www.govinfo.gov/metadata/pkg/ECONI-2015-02/premis.xml) | 2015-03-06 | 2015-03-11 | 2015-03-12 04:00 | `9efdc2db9e1a21a58b20365ad4d50620afbe225ad16321f3f1d1728db07bfcca` |
| [March](https://www.govinfo.gov/metadata/pkg/ECONI-2015-03/premis.xml) | 2015-04-03 | 2015-04-09 | 2015-04-10 04:00 | `e125f5e9a34641d70d2c143e692a06959daf8f8fb862e2e847aa47ec5b44c6ba` |

The normalized digest is
`1aa58c3b87f73d32b33b5ce80ce2ab5d3cd8c82ba8f9e6b4c946bba86d32443e`.
Two isolated imports returned `bls-govinfo-170137cc481dd9ab` with the original
acquisition time. The owner-only recovery package
`bls-govinfo-q1-2015-1aa58c3b87f73d32` passed exact row readback from
schema 99. The authenticated WIKI analysis preserved the original backtest
checksum. Of 377 returns, 20 were low inflation and improving labor,
38 low inflation and stable labor, and 319 stayed unknown. Rates and curve
remained unknown. The other archive selectors retain their prior identities.


### Bounded mid-2015 BLS archive evidence — 2026-12-26

The explicit `mid-2015` pack adds 156 CPI-U and all civilian workers'
unemployment observations. The PDF SHA-256 matched PREMIS, original
ingestion dates matched MODS, and PDF layout and coordinates matched all
selected seasonal observations. The archive cutoff remains the next New
York midnight after ingestion, with the established one-month freshness
limit and no fallback when an issue is unavailable.

| Issue | Data as of | PREMIS ingestion | First eligible boundary UTC | PDF SHA-256 |
| --- | --- | --- | --- | --- |
| [ECONI-2015-04](https://www.govinfo.gov/metadata/pkg/ECONI-2015-04/premis.xml) | 2015-05-08 | 2015-05-13 | 2015-05-14T04:00:00+00:00 | `6d64ce73f787303291ebe7bf39c424c9b949bf19c8dd198a20455a50e8fc3990` |
| [ECONI-2015-05](https://www.govinfo.gov/metadata/pkg/ECONI-2015-05/premis.xml) | 2015-06-05 | 2015-06-11 | 2015-06-12T04:00:00+00:00 | `9698368b5417546396356389dba3cd2e4a0a5d271c764f4e66a50e8024914abb` |
| [ECONI-2015-06](https://www.govinfo.gov/metadata/pkg/ECONI-2015-06/premis.xml) | 2015-07-02 | 2015-07-09 | 2015-07-10T04:00:00+00:00 | `d854bfb9d4fe81b64857f8ab7ff78f7f424e7d497fe2fe5cad45d7f3f331b9bf` |
| [ECONI-2015-07](https://www.govinfo.gov/metadata/pkg/ECONI-2015-07/premis.xml) | 2015-08-07 | 2015-08-13 | 2015-08-14T04:00:00+00:00 | `efc06f5af10c89ada94472e3c4f237ea5549e4de99b9b4bc6b1461552bdfad94` |
| [ECONI-2015-08](https://www.govinfo.gov/metadata/pkg/ECONI-2015-08/premis.xml) | 2015-09-04 | 2015-09-14 | 2015-09-15T04:00:00+00:00 | `90125747b53ea66a5646c8526f5d4d9dacecb851da8e9a462b09d07f9b055181` |
| [ECONI-2015-09](https://www.govinfo.gov/metadata/pkg/ECONI-2015-09/premis.xml) | 2015-10-02 | 2015-10-08 | 2015-10-09T04:00:00+00:00 | `bbe0e9966c41b251b5db5a038effcf4fa716d14ea32fc29a5467b16c3d112436` |

The normalized digest is
`9f939e0ed732a80c33f4bbdf061a4252fcb38202683f5fca430385149ffba6fd`.
Exact isolated import and restart readback preserved revision
`bls-govinfo-3cfd3eac49e5b976` and the original acquisition time.
Owner-only package `bls-govinfo-mid-2015-9f939e0ed732a80c` passed
isolated schema 99 recovery. Authenticated WIKI readback kept the
original result checksum. The selected pack classified 55 returns as
low inflation and improving labor and 40 as low inflation and stable
labor. 282 stayed unknown and rate and curve classifications remained
unknown. Existing packs retain their original identities.

### Bounded October 2015 BLS archive evidence — 2026-12-26

The explicit `oct-2015` pack adds 26 seasonal CPI-U and all civilian
workers' unemployment observations. ECONI-2015-10 includes data available
as of 2015-11-06. GovInfo PREMIS ingestion and MODS record creation both
date to 2015-11-12. The first eligible boundary is 2015-11-13 05:00 UTC.
PDF layout and coordinates matched all 26 values. Its SHA-256
`301000f241435f303b8922aef371af52e307115ff8cf0d0a6dc7b3141ebf5324`
matched the recorded full-document PREMIS checksum.
[October PREMIS](https://www.govinfo.gov/metadata/pkg/ECONI-2015-10/premis.xml)

The normalized digest is
`16428ed0ee57df3e8d1f5595cedf84e30269e68dec1c58daf9cda3adac61a44a`.
The native import preserved the original acquisition on repeat and
returned `bls-govinfo-e7115146328f2567`. Protected package
`bls-govinfo-oct-2015-16428ed0ee57df3e` passed isolated schema 99
readback. The authenticated WIKI analysis for `backtest-b8b6e17b485cf703`
kept its original checksum. Of 305 returns, 20 were low inflation and
improving labor while 285 remained unknown. Rate and curve classifications
remained unknown. The existing per-issue cutoff and freshness cap preserve
unknown states outside the approved window.


### Bounded March–December 2016 BLS archive evidence — 2026-12-26

The explicit `2016-continuity` pack adds 260 CPI-U and all civilian
workers' unemployment observations. Full-document SHA-256 matched PREMIS,
ingestion dates matched MODS, and PDF layout and coordinates matched every
selected seasonal observation. Each issue's exact identity, source URL and
publication boundary are pinned in the normalized artifact. The one-month
freshness rule keeps the archive's publication gaps visible.

| Issue | Data as of | PREMIS ingestion | First eligible boundary UTC | PDF SHA-256 |
| --- | --- | --- | --- | --- |
| [ECONI-2016-02](https://www.govinfo.gov/metadata/pkg/ECONI-2016-02/premis.xml) | 2016-03-04 | 2016-03-10 | 2016-03-11T05:00:00+00:00 | `e6162eec80f9432ac06a3679050515e9da8d8f7dca4cc94ecd45d9af75816185` |
| [ECONI-2016-03](https://www.govinfo.gov/metadata/pkg/ECONI-2016-03/premis.xml) | 2016-04-04 | 2016-04-07 | 2016-04-08T04:00:00+00:00 | `9848dea895d8d66fa02c1ccf655ddf489a050e3c6954f6f73d55a1a38e051f6f` |
| [ECONI-2016-04](https://www.govinfo.gov/metadata/pkg/ECONI-2016-04/premis.xml) | 2016-05-06 | 2016-05-11 | 2016-05-12T04:00:00+00:00 | `6ea9516b7eac275a1c9b03e6db1d255b7b87deefb8b5f581366e4de42f0dd112` |
| [ECONI-2016-05](https://www.govinfo.gov/metadata/pkg/ECONI-2016-05/premis.xml) | 2016-06-03 | 2016-06-08 | 2016-06-09T04:00:00+00:00 | `74e690daa12e45e6df0ff8188cf2c4f3cb07fa664766b859efd95f7e69e6c123` |
| [ECONI-2016-06](https://www.govinfo.gov/metadata/pkg/ECONI-2016-06/premis.xml) | 2016-07-08 | 2016-07-13 | 2016-07-14T04:00:00+00:00 | `764cb9e75726f6cbbad2aef5a76f03f71fe1ad5861fbb8633471711b8674bcbd` |
| [ECONI-2016-07](https://www.govinfo.gov/metadata/pkg/ECONI-2016-07/premis.xml) | 2016-08-05 | 2016-08-11 | 2016-08-12T04:00:00+00:00 | `3eedc8f4a478a91820333feb9a958ac661a5453c5ef0be8d392a1b4a84602d27` |
| [ECONI-2016-08](https://www.govinfo.gov/metadata/pkg/ECONI-2016-08/premis.xml) | 2016-09-02 | 2016-09-12 | 2016-09-13T04:00:00+00:00 | `309946fa23c1ccc419d69ecf858737389cf502ff7f86b1a02779182833ccc5ce` |
| [ECONI-2016-09](https://www.govinfo.gov/metadata/pkg/ECONI-2016-09/premis.xml) | 2016-10-07 | 2016-10-14 | 2016-10-15T04:00:00+00:00 | `7cae4515ca6344ab859904a96ab3bb417b69fe0d896e31b69d39b952b6cd0ef1` |
| [ECONI-2016-10](https://www.govinfo.gov/metadata/pkg/ECONI-2016-10/premis.xml) | 2016-11-04 | 2016-11-09 | 2016-11-10T05:00:00+00:00 | `51f5bc36bfe3ab55e0760d012656531f874143ed8f2044353db5f8a943be6d01` |
| [ECONI-2016-11](https://www.govinfo.gov/metadata/pkg/ECONI-2016-11/premis.xml) | 2016-12-06 | 2016-12-12 | 2016-12-13T05:00:00+00:00 | `f828e7dab32637a8cb1b12aa0ec8219fb8f7e45e06df9be33dc9b1135f94f142` |

The normalized digest is
`4550765521483bc138cc2fb62d083b5a4dad60edb98bf7792dc9b28e97b3e2f2`.
The native import preserved acquisition time on repeat and returned
`bls-govinfo-da2d1234d0eb8b68`. Package
`bls-govinfo-2016-continuity-4550765521483bc1` passed exact isolated
schema 99 restoration. The authenticated WIKI replay
`backtest-b8b6e17b485cf703` retained its checksum. The selected pack
classified 189 of 305 returns with low inflation and improving (26),
stable (140) or deteriorating (23) labor. The other 116 remained unknown.
Rates and yield curve were unknown throughout.

Across the existing and candidate selectors, a read-only date comparison
found archival availability windows for 356 of 378 sessions in the
earlier WIKI replay and 295 of 306 in the later replay. The remaining
eleven later sessions fall before the November 2015 archive boundary or
inside documented 2016 publication gaps. This measures source coverage
across distinct selectors. Each authenticated classification still
selects a single vintage pack.

### Explicit GovInfo selection for the 306-session WIKI replay

The optional `wiki-2015-2016` pack combines the 16 already qualified
August 2015 through November 2016 issues from `mid-2015`,
`oct-2015`, `2015-2016` and `2016-continuity`. Its normalized SHA-256 is
`90593749ec29b86558a718de7bcb64907ad5b2f5d095146cdeb371d2a7c48c5d`.
Every source issue retains its published values, PDF checksum, original
archive date and conservative publication boundary. This selection uses
per-vintage freshness, including within the legacy default's winter
interval. Earlier selectors and revisions remain available unchanged.

Repeat import returned native revision `bls-govinfo-9b69f0737976c8ae`
with the same acquisition time. Protected archive
`bls-govinfo-wiki-2015-2016-90593749ec29b865` passed isolated schema-99
readback, schema-100 migration and two starts with #145 candidate
`aed9274`, and independent schema-99 restoration. All 416 observations
and the native candidate and revision matched.

The authenticated isolated regime analysis preserved
`backtest-b8b6e17b485cf703` and its saved checksum. It classified 289 of
305 returns as low inflation and improving (69), stable (197) or
deteriorating (23) labor. The other 16 remained unknown. Rates and yield
curve remained unknown throughout. FRED was passivated, unauthenticated
access returned 401, and no strategy decision or production state changed.

### Summer GovInfo — accepted #179 source binding, 2026-12-29

The existing #177 checkpoint incorporates accepted recovery-code main
0ec55fd11611a4d7ea445994c4290598f5f0a310, tree
231d34a1d1258635bdb85006bf562f813eb1cc40, by a normal merge preserving history.
The expected application predecessor remains a7449e9c38b6820c8cbbd606c829df31511f5a29
(the accepted #179 composition with exact main CI 52297590463 PASS), because
recovery reuses that qualified application image. The recovery-code revision is
not a newly deployed application identity. The two API blobs are byte-identical
to e1fc73d and published 7404f4a; existing archive, fixture and replay evidence
remains credited to its exact scope. Google-hold source is unchanged and
runtimeSettings remains empty. Git-only probes accept the composed source and
reject the old candidate, a bare predecessor and new EODHD enablement.

The owner-approved #179 maintenance is complete. STANDARD recovered the accepted
application a7449e9 using recovery code0ec55fd with exact main CI52543652457 PASS.
The healthy native compiled identity, Google direct exclusion, all18 catalog source
holds, WIKI305-session prior checksum, saved-result preservation, FRED passivation
and RESEARCH/0SEK/NONE are verified in service. Root closure verified native schema99,
history17 unchanged, empty Learning Ledger/finite/recurring authority and zero lease
rows, then restored only the original start controls without a service start.
[Decision/evidence packet #180](https://github.com/T-bear/BigBrain/pull/180) retains
exact receipts and abort history; historical UNKNOWN is not rewritten.

#177 is delivered as actual application376d19ed51a1ae6a152ed5bf9bb5bfa35021b36e,
with exact main CI52590408962 and STANDARD PASS. The image/native compiled
identity match. Seven exact pinned inputs were imported with their qualified
native identities, covering1,118 observation versions in those packs. Their
retained schema99 package artifacts and checksums match; no new restore/copy was
needed. Explicit runtime WIKI selectors matched the isolated classifications,
including289 known and16 UNKNOWN returns on the305-return joined selector.
Rates/curve remain UNKNOWN. Google direct exclusion/18source flags, saved
checksums, FRED passivation, auth401 and RESEARCH/0SEK/NONE remain verified.
Runtime proof SHA37eb10caa77058b280922bcb9eb7aa1fcfd5b2d1649565f5d8568b0c32c09c0f.

This actual application is #178's predecessor. Its source-only defensive
journal-path correction does not activate a journal, grant, model or PAPER.
#145's final current projection must retain all seven admitted vintages and
actual metadata; its old isolated Q1-fixture exclusion cannot be generalized to
production. Older qualified snapshots and scoped restore proofs stay unchanged.
