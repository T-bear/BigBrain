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

On 2026-12-04 the deployed PR #146 API confirmed healthy EODHD cadence and a completed
research cycle with eight ready instruments. An indexed, read-only query found 80,568 retained
EODHD observation versions (10,071 per instrument), covering 332 distinct sessions per
instrument from 2025-08-11 through 2026-12-03. The 320 database payload entries and 320
hash-named JSON files were counted separately. The latest successful acquisition was
2026-12-04 at 00:05 UTC. The Finance database remained at schema 99.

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
| AAPL | 1980-12-12 | 11,523 | WIKI 748 sessions, Alpaca 2,170 raw sessions, EODHD current. Old interval and split-aware total return remain gaps. |
| MSFT | 1986-03-13 | 10,195 | WIKI 748, Alpaca 2,170 raw, EODHD current. Issuer cash dividends verified in the bounded MSFT replay. Old interval remains a gap. |
| JPM | 1980-01-02 | 11,761 | WIKI 748, Alpaca 2,170 raw, EODHD current. Full cash-action history remains a gap. |
| JNJ | 1980-01-02 | 11,759 | WIKI 748, Alpaca 2,170 raw, EODHD current. Full cash-action history remains a gap. |
| XOM | 1980-01-02 | 11,763 | WIKI 730, Alpaca 2,170 raw, EODHD current. Full cash-action history remains a gap. |
| SPY | 1993-01-29 | 8,455 | Alpaca 2,414 raw sessions with scheduled price-only replay, EODHD current. Pre-2016 and total-return coverage remain gaps. |
| QQQ | 1999-03-10 | 6,894 | Alpaca 2,414 raw sessions with scheduled price-only replay, EODHD current. This ETF cannot replace the Nasdaq Composite level. |
| IWM | 2000-05-30 | 6,599 | Alpaca 2,414 raw sessions with scheduled price-only replay, EODHD current. Pre-2016 and total-return coverage remain gaps. |
| GOOG | 2014-03-27 | 3,126 | Public-domain WIKI research revision with 378 verified pre-successor Class C sessions in production. Later coverage and action accounting remain open. |
| USDSEK | 2003-12-01 | 7,381 | Riksbank SEKUSDPMI revised-history FX, 5,022 persisted since 2006-08-17. Actual API provides 681 earlier observations through 2006-08-16. |
| EURSEK | 2000-01-03 | 8,397 | Riksbank SEKEURPMI revised-history FX, 5,021 persisted since 2006-08-17. Actual API provides 1,662 earlier observations through 2006-08-16. Existing ECB revision is independently tagged. |
| EURUSD | 2000-01-03 | 8,355 | ECB EXR.D.USD.EUR.SP00.A revised-history FX, 5,145 persisted since 2006-08-17. ECB lists daily reference rates since 1999-01-04. Earlier import remains open. |
| GBPSEK | 2003-12-01 | 7,224 | Riksbank SEKGBPPMI: 5,025 observations 2003-12-01–2023-11-24 and 763 observations 2023-11-27–2026-12-11 verified directly. Separate historical revisions by source regime. |
| SP500 | 1996-11-18 | 7,487 | FRED SP500 is a close-only price index with a rolling ten-year window and permission requirement. SPY can serve a separately labelled large-cap research proxy. |
| NASDAQ_COMPOSITE | 1980-01-02 | 11,770 | FRED NASDAQCOM is a copyrighted close-only index candidate marked pre-approval required. Exact index context is open. |
| DJIA | 1980-01-02 | 11,811 | FRED DJIA is a close-only index with provider copyright/permission restrictions and a limited window. Exact index context is open. |
| VIX | 2004-04-30 | 5,607 | FRED VIXCLS cites Cboe copyright and permission granted to FRED. Private retention and processing for this use need source-specific evidence. |
| OMXS30 | 2009-07-17 | 4,238 | No qualified implementation or source. Existing Swedish rate and FX context covers distinct uses. |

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

[Cboe's website content policy](https://www.cboe.com/use-of-content/) requires advance
approval for data reuse. Existing `volatility.20` measures realized volatility from
raw closes and is available as separately labelled research context. It has a different
definition from VIX implied volatility.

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
payment dates and adjusted/raw amount fields; splits returned an empty list. The account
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

### Qualified delta recovery — historical 2026-12-26 scope

On 2026-12-26, a read-only comparison against the protected combined
restore found an append-only qualified delta through the 2026-12-24 session.
It spans 32 EODHD Free revisions, 8,056 observations, 32 acquisitions,
four feature revisions, 280 backtests, 12 robustness evaluations and their
native dependent rows. It includes four completed research runs, eight
experiments, six scheduler opportunities and 96 each of predictions,
outcomes and risk evaluations. Twenty-four new outcomes reference
older predictions already in the base restore. The selected research-only
and macro identities and checksums were unchanged.

The protected incremental package `eodhd-free-delta-3190642664da1cce` passed
artifact digest verification and a native transaction on the previously
verified schema-100 isolated store. All expected delta counts and foreign
keys passed. The transaction was rolled back and baseline counts were
verified. The live scientific lease was outside the package.

A separately restored eligible database with its own path would leave
the mixed original available in its existing custody. The existing full
pre-migration snapshot contract still requires its own verified recovery
evidence. Current Compose pins the Finance database path and the existing
STANDARD path keeps schema and mount identity stable. The `#145` source plan
still has `executeSupported=false`. A supported production switch would
need a verified quiescent cutover and recovery for writes made after the
switch. The live lease owner was not established. Production switching remains subject to the existing release conditions.
Irreversible Google retirement still requires the reserved owner decision.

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
