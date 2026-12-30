# Finance market-data provider selection

## Extended Market Memory — source decision, 2026-12-03

| Source | Decision and evidence |
| --- | --- |
| EODHD Free | Keep the working eight-instrument EOD feed. The provider [lists](https://eodhd.com/help/plans) 20 calls/day and one year of EOD, splits and dividends. The [corporate actions endpoints](https://eodhd.com/financial-apis/api-splits-dividends) each cost one call. The [personal terms](https://eodhd.com/financial-apis/terms-conditions) and [retention FAQ](https://eodhd.com/help/storage) cover private storage, analysis and retention after cancellation. Reuse the acquisition adapter and durable attempt budget for any lower-frequency action collection. Account-specific action responses and Finance ingestion remain unverified. Separate event availability from effective date and use the explicit unadjusted dividend amount for raw-price accounting. EOD OHLC is raw, volume is split-adjusted and adjusted close already includes dividends and splits ([methodology](https://eodhd.com/help/methodology)). |
| Nasdaq WIKI | Reuse the retained public-domain snapshot and its existing immutable revision for bounded historical replay. The remaining ticker-only cohort needs historical identity evidence before broader canonical use. The snapshot has no SPY, QQQ or IWM. |
| Google Finance | The existing workbook has a research catalog with per-purpose limitations. The [Sheets help](https://support.google.com/docs/answer/3093281?hl=en) describes historical access restrictions and links to the [Finance Data Listing terms](https://www.google.com/intl/en/googlefinance/disclaimer/), which restrict copying, storage and reprocessing without written consent. The team found no applicable permission for this exported artifact, so expanded processing, new collection and canonical promotion stay on hold. The stored owner decision and external-rights field describe separate evidence. |
| Yahoo Finance / Zenodo | The [current Swedish terms](https://legal.yahoo.com/ie/sv/yahoo/terms/otos/index.html) require prior express permission for automated access or collection. That is the concrete blocker for direct yfinance acquisition. The [Zenodo deposit](https://zenodo.org/records/20192822) licenses the authors' curation under CC BY 4.0. Underlying market-data reuse remains unqualified for a new research import. Its separate adjusted close, unverified as-traded basis, current-equity selection and lack of an action feed also constrain any future use. If direct access is ever qualified, pin the yfinance version and request `auto_adjust=False`, `repair=False`, and `actions=True` explicitly ([parameters](https://ranaroussi.github.io/yfinance/reference/api/yfinance.download.html)). Preserve the vendor's basis and keep cash/split events separate from adjusted prices. |
| Alpaca Basic | Use qualified historical SIP daily bars for the bounded SPY, QQQ and IWM ETF research gap. [Basic](https://docs.alpaca.markets/us/docs/about-market-data-api) advertises 2016 onward, 200 requests/minute and a 15-minute limit. The [FAQ](https://docs.alpaca.markets/us/v1.4.2/docs/market-data-faq) confirms the historical SIP query rule. The [Alpaca terms](https://files.alpaca.markets/disclosures/library/TermsAndConditions.pdf) cover personal use and suspension of access, with no affirmative post-termination retention allowance found. The December 4 recheck established exact account access and bounded coverage; the December 10 import and replay are verified below. The existing [support evidence](../../reports/features/finance/finance-alpaca-owner-support-evidence-20260906.md) covers private storage/research in the documented scope. Direct C# REST reuses existing authentication/transport and requires only explicit parameters and pagination ([endpoint](https://docs.alpaca.markets/us/reference/stockbars)). An official SDK adds a dependency for this bounded use case. |
| Libraries | Qlib's [Yahoo collector](https://github.com/microsoft/qlib/tree/main/scripts/data_collector/yahoo) provides incremental and normalized workflows but inherits the Yahoo access limitation and is designed around Qlib's format. Finance already owns the calendar and revision lifecycle. [pandas-datareader 0.11.1](https://pypi.org/project/pandas-datareader/0.11.1/) is a published macro-focused release, distinct from the development branch. Existing FRED/ALFRED, Riksbank and ECB paths cover the verified archive. No new Python, R or framework dependency is needed for these steps. |

### U.S. macro data acquisition and backup scope, 2026-12-16

The schema-99 production inventory identified seven Riksbank revisions with
23,196 observations and four ECB revisions with 18,792 observations. Both
groups are catalogued as exploratory revisions with `LOCAL_RESEARCH` rights.
Riksbank's open-data terms allow reuse with its stated source and date rules.
The ECB policy applies to public ESCB statistics in their standard form
with attribution and restricts changes to the statistics and metadata.
Third-party values require their own permission. Preserve source, series and
the original artifact identities when determining each backup scope. The
inventory also identified both public-domain BLS-GovInfo revisions (156
observations) and the separate CC0 Treasury revision (17,514 observations).
A separate read-only check matched all 14 staged artifacts to their native
candidate digests and verified single-link regular files. These checks cover
the production catalog and its staged inputs. They add no copy authorization.
[Riksbank open data](https://www.riksbank.se/sv/om-riksbanken/om-webbplatsen/oppna-data--information-tillganglig-for-vidareutnyttjande/)
· [ECB reuse policy](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html)

The current [FRED Services terms](https://fred.stlouisfed.org/legal/) cover both
FRED and ALFRED. The service terms restrict archiving and use for development
or training. The API-specific terms also restrict both activities. A series
attribution label and the original statistical publisher do not establish
permission for the route used to acquire the existing files. The production
FRED acquisition option is disabled. Preserve the existing custody and keep
both import paths outside new backup and historical-learning scope until
their retention and use rights are established.
[API licence](https://fred.stlouisfed.org/docs/api/terms_of_use.html).

The retained point-in-time store has 72 observations across two FRED revisions of
CPIAUCSL and UNRATE, covering January–March 2020 reference periods. The bounded
custody read confirmed `fred-5800c2de8f2ef185` (UNRATE) and
`fred-9300bb944c8c319d` (CPIAUCSL), each with 36 rows and its own staged
single-link JSON whose streamed SHA-256 agrees with the immutable import record.
The 2020 GPO issues supply a separately sourced research path on their documented
availability dates. They do not duplicate the original ALFRED release timing.
A separate read-only inventory verified exploratory revision
`fred-a98118273a99adc9` and its graph CSV import record
`fred-candidate-41f1bd87e4079b47`. It contains 58,196 observations across CPIAUCSL
(955), DFF (26,342), DGS10 (16,858), DGS2 (13,098) and UNRATE (943). All five
staged CSVs are single-link regular files and their combined SHA-256 matches
the candidate. The historical catalog label `PublicDomainCitationRequested`
appears on all three FRED candidates. The graph CSV import record establishes
the recorded source and artifact identity. The original acquisition evidence
and permission to make a new backup remain unresolved.

The owner's existing decision authorizes this private local backup and isolated
restore within verified provider rights. The outstanding evidence is a governing
licence clause, including its version or effective date, or a written exception
from the Federal Reserve Bank of St. Louis. The evidence must cover retaining and
backing up the acquired files and their normalized SQLite records and provenance,
and recovering that material inside an isolated private Finance installation.

| Existing revisions | Evidence to bind to the rights document |
| --- | --- |
| `fred-5800c2de8f2ef185` (UNRATE) and `fred-9300bb944c8c319d` (CPIAUCSL) | The two JSON receipts from `api.stlouisfed.org/fred/series/observations` dated 2026-08-16 UTC, for 36 point-in-time versions each. The clause or exception must cover the general storage restriction (p) and API-specific restriction (l) for these files. |
| `fred-a98118273a99adc9` | Acquisition provenance for the five existing `fred.stlouisfed.org/graph/fredgraph.csv` files bound to `fred-candidate-41f1bd87e4079b47` (58,196 rows). A dated receipt, original export record or provider confirmation must link the retained package to acquisition under terms permitting the specified private use under general restriction (p). One written exception that identifies the existing files can supply both facts. |

One document can cover both routes. A point-in-time substitute or fresh series
download has its own acquisition and rights and does not resolve custody of
these originals. Leave the existing FRED copies in custody and keep them
outside the new recovery package. Model development and training remain outside
this request and FRED remains excluded from historical Learning Ledger input.
See the [FRED Services terms and API provisions](https://fred.stlouisfed.org/legal/terms/).

The earlier WIKI regime
replay returned all 390 causal classifications as unknown with the retained
vintage coverage.

The first-party [BLS archive](https://www.bls.gov/bls/news-release/) has dated
releases for historical inflation and unemployment, and BLS identifies its
statistical publications as public domain with attribution requested.
The [November 2015 employment release](https://www.bls.gov/news.release/archives/empsit_12042015.htm)
and [November 2015 CPI release](https://www.bls.gov/news.release/archives/cpi_12152015.htm)
establish distinct December 4 and December 15 embargo times at 08:30 EST.
Revisions published later must retain their own knowledge time. Do not equate the
headline unadjusted annual inflation change with seasonally adjusted CPIAUCSL,
or today's revised BLS API values with dated releases. BigBrain's direct archive
requests returned HTTP 403. The separate GovInfo route supplies the later 2015–2016
and 2020 production vintages, and the early-2014 candidate has isolated verification.
[BLS copyright policy](https://www.bls.gov/bls/linksite.htm) · [Early-2014 candidate](https://github.com/T-bear/BigBrain/pull/172).

The Board of Governors' archived H.15 releases independently identify a bounded
effective federal funds rate source. The releases dated February 10, 18 and 24
and March 4 and 10, 2014 contain 25 dated daily-rate cells from February 3 through
March 7. The March 4 release follows the documented March 3 Board closure.
Use the actual release date rather than inferring availability from the rate's
reference date or an expected Monday. The February 17 holiday cell is expressly
marked in the source; it is not evidence of a market session. March 17 did not
resolve at the tested archive path and falls outside this verified sample.
The Board describes a volume-weighted mean before March 1, 2016 and a
transaction-volume-weighted median thereafter. The New York Fed's 2015
statement identifies its own daily publication and names broker-supplied data
as the input under the old method. The Board's disclaimer permits copying its
own public-domain material with attribution and gives separate treatment to
non-Board material. The Board archive verifies dates and cells. The right to
use the embedded New York Fed series for a Finance data pack remains open,
and direct New York Fed reference-rate use carries separate attribution and
indemnification conditions. No H.15 pack entered Finance.
[New York Fed 2015 methodology statement](https://www.newyorkfed.org/markets/opolicy/operating_policy_150202.html)
· [New York Fed reference-rate terms](https://www.newyorkfed.org/privacy/termsofuse)
· [Board disclaimer](https://www.federalreserve.gov/disclaimer.htm)
· [H.15 method](https://www.federalreserve.gov/releases/h15/)
· [2014 release history](https://www.federalreserve.gov/feeds/H15.html)
· [February 24 release](https://www.federalreserve.gov/releases/h15/20140224/default.htm)
· [March 4 release](https://www.federalreserve.gov/releases/h15/20140304/default.htm)
· [New York Fed terms](https://www.newyorkfed.org/privacy/termsofuse).

### Issuer corporate-action follow-up, 2026-12-11

The existing Alpaca equity interval has 2,170 sessions per instrument. A bounded comparison
against the separately requested split/spin-off-adjusted daily series observed identical OHLCV
for MSFT, JPM, JNJ and XOM, and 929 changed AAPL dates through 2020-08-28. This is
provider-observed continuity, not proof of action completeness. Apple's
[issuer announcement](https://www.apple.com/newsroom/2020/07/apple-reports-third-quarter-results/)
identifies its four-for-one split and trading on the split basis from 2020-08-31.

[JPMorgan's investor site](https://jpmorganchaseco.gcs-web.com/ir/shareholder-information/dividend-history?mobile=1)
displays 35 cash events within the Alpaca equity interval (2017-01-04 through 2025-07-03
ex-dates). Its footer identifies Mergent as the data supplier and describes the table
as informational. The observed dates remain comparison metadata. Persistent use of
the Mergent series is unqualified. JPMorgan's own [May 19, 2025 declaration](https://www.jpmorganchase.com/ir/news/2025/jpmc-declares-common-stock-dividend-5-19)
independently confirms the regular USD 1.40 common-share cash amount, July 3 record
date and July 31 payable date for one event. The July 3 comparison ex-date agrees
with the standard effective [NYSE Rule 235](https://www.nyse.com/publicdocs/nyse/markets/nyse/rule-filings/filings/2024/SR-NYSE-2024-19.pdf)
under T+1. The rule has a case-specific exception, so a replay should preserve the
basis for each date and confirm coverage before asserting full return accounting.
Seven sample payable dates are weekends, which calls for retaining the issuer's
calendar dates and applying the existing versioned settlement model. JPMorgan's
[split history](https://jpmorganchaseco.gcs-web.com/ir/shareholder-information/stock-split-history)
lists predecessor splits with the latest in 2000.
For JNJ, the issuer's
[2023 Kenvue exchange offer](https://www.investor.jnj.com/investor-news/news-details/2023/Johnson--Johnson-Launches-Exchange-Offer-for-Separation-of-Kenvue-Inc/default.aspx)
was voluntary, and its [final results](https://www.investor.jnj.com/investor-news/news-details/2023/Johnson--Johnson-Announces-Final-Results-of-Exchange-Offer-and-Finalizes-Separation-of-Kenvue-Inc/default.aspx)
show that the oversubscribed exchange accepted a prorated portion of eligible tenders, with the published odd-lot exception. A passive non-tender
replay must not fabricate an automatic Kenvue distribution. These issuer facts do not
qualify other third-party action feeds or a generic total-return claim.

### Retained WIKI corporate actions, 2026-12-14

A read-only indexed inventory of the promoted `wiki-5713d7dccfa38f56` candidate
found 57 positive cash-dividend entries and one non-unit split ratio in the
2014-01-02–2016-12-19 canonical equity window. AAPL has 11 dividends and one
split, JNJ, JPM and MSFT have 12 dividends each, and XOM has 10. The five
per-symbol row counts are 748, 748, 748, 748 and 730 (3,722 total). These are
candidate-linked ex-date and split-ratio records. The stored action shape does
not supply declaration, record or payable dates. Future use must preserve that
limitation and apply matching raw or adjusted price semantics. Keep this archive
revision distinct from the later Alpaca action coverage.

### Individually verified common-share declarations, 2026-12-14

| Company | Issuer evidence | Retained Alpaca raw coverage checked |
| --- | --- | --- |
| JNJ | The [April 15, 2025 declaration](https://www.investor.jnj.com/investor-news/news-details/2025/Johnson--Johnson-Announces-63rd-Consecutive-Year-of-Dividend-Increase-Raises-Quarterly-Dividend-by-4-8/default.aspx) specifies USD 1.30, May 27 ex and record date, and June 10 payable date. The last split in its [issuer table](https://www.investor.jnj.com/stock-info/Stock-Split-Information/default.aspx) paid out on June 12, 2001. | Prior session, ex-date and payable date present. |
| XOM | The [May 2, 2025 filing exhibit](https://www.sec.gov/Archives/edgar/data/34088/000003408825000022/livef8k1q25991.htm) specifies USD 0.99, May 15 record date and June 10 payable date. The [issuer's split table](https://investor.exxonmobil.com/stock-info/stock-split-history) lists June 20, 2001 as its latest ExxonMobil entry. The filed declaration does not provide an exchange ex-date. | May 14, May 15 and June 10 sessions present. |
| JPM | The already sourced May 19, 2025 declaration supplies July 3 record and July 31 payable dates. July 3 is the quoted comparison ex-date. | July 2, July 3 and July 31 sessions present. |

The retained catalog shows 2,170 raw, rights-qualified observations per instrument.
These checks qualify specific source facts and the relevant observed session coverage.
Full corporate-action completeness, normalized ingestion and native replay remain
open. The [XOM investor dividend page](https://investor.exxonmobil.com/stock-info/dividends)
shows a QuoteMedia market-data notice and did not expose a history table in the
public read. No bulk table or new provider payload was acquired.

### Alpaca Basic corporate-action endpoint probe, 2026-12-13

The existing observation-transport account returned HTTP 200 from the
[Market Data corporate-action endpoint](https://docs.alpaca.markets/us/reference/corporateactions-1).
One bounded response for AAPL, MSFT, JPM, JNJ and XOM with process dates 2016-12-20–2025-10-31
contained 176 cash dividends and one forward split, with no continuation. No feed was
activated, and only aggregate diagnostics were retained. Restricting ex-dates to the
existing raw equity price window, 2016-12-20–2025-08-08, yielded 171 dividends.

| Symbol | Distinct in-window dividend ex-dates | Missing or empty record date, payable date, rate or CUSIP | Weekend payable date |
| --- | ---: | ---: | ---: |
| AAPL | 34 | 13 | 0 |
| MSFT | 34 | 13 | 0 |
| JPM | 35 | 13 | 7 |
| JNJ | 34 | 13 | 0 |
| XOM | 34 | 12 | 0 |

Alpaca documents process-date filtering, possible delivery delays and older processed rows
that can still be incomplete under `data_quality=complete`. The observed dividend payload
has ex-date, process date and optional record/payable dates. It supplies no announcement
date in the returned rows. The vendor rate for Apple's August 2020 cash dividend and the
4:1 split date and ratio matched [Apple's issuer release](https://www.apple.com/newsroom/2020/07/apple-reports-third-quarter-results/).
That comparison establishes these examples. It leaves whole-history rate basis,
corporate-action completeness and announcement knowledge open. Seven JPM weekend payable
dates align with the need for the deployed versioned settlement contract.

The [existing private-use clarification](../../reports/features/finance/finance-alpaca-owner-support-evidence-20260906.md)
covers historical bars and explicitly leaves separate corporate-action/reference datasets
open. API access alone grants no persistent action-retention classification. Retain the
existing issuer-qualified MSFT replay. Any new combined replay needs qualified action
evidence, source-specific retention, and split-aware accounting for AAPL. There is no
retained Alpaca action payload, new subscription, scheduler setting or trading permission.

### AAPL issuer split qualification, 2026-12-13

Apple's [SEC-filed 10-Q](https://www.sec.gov/Archives/edgar/data/320193/000032019320000062/aapl-20200627.htm)
identifies announcement on 2020-07-30, record date 2020-08-24 and the first split-adjusted
trading session on 2020-08-31, with a forward ratio of 4:1. The
[SEC's reuse statement](https://www.sec.gov/about/webmaster-frequently-asked-questions)
covers the public filing. This pins one event separately from any Alpaca corporate-action dataset.

A read-only check on BigBrain found the 2020-08-28 and 2020-08-31 bars in the fixed qualified
Alpaca raw equity revision. The split-session open divided by the prior close is below 0.30.
Applying the issuer's fourfold position conversion makes the gross marked-value change
less than ten percent across those marks before simulated costs. No individual market
prices were exported. The event is qualified for a bounded retrospective split calculation.
Native share, cost-basis and fill treatment, plus missing complete dividend evidence and
independent scope for vendor action retention, remain open. No new source or strategy was activated.

### Source recheck and ETF gap measurement, 2026-12-04

- **Google Finance.** Rechecked the [Sheets function restrictions](https://support.google.com/docs/answer/3093281?hl=en)
  and its linked [data listing terms](https://www.google.com/intl/en/googlefinance/disclaimer/).
  Nothing in those sources establishes permission to expand processing of the exported workbook.
  The cached-value intake establishes format and catalog research eligibility by purpose.
  The nine close-only series remain context/FX only, and the nine OHLCV series require rights and
  an appropriate price basis before a new replay. Keep the existing immutable catalog and avoid
  counting the duplicated GOOG CSV again.
  The current source-use hold is applied at the bounded backtest and candidate eligibility
  entry points before observation reads. The catalog retains its original capabilities and
  external-rights field and exposes a separate current hold. A workbook claim of PASS cannot
  establish the external permission needed to release this source hold. New campaign definitions identify
  the hold evaluation version; prior campaign evidence remains immutable.
- **Yahoo Finance.** Read the [current Swedish terms](https://legal.yahoo.com/ie/sv/yahoo/terms/otos/index.html)
  directly; automated collection requires prior express permission for any purpose. The private
  scale and the absence of an SLA do not determine the decision. The [Zenodo deposit](https://zenodo.org/records/20192822)
  independently confirms CC BY 4.0 for the deposit, with no established new grant for the underlying
  Yahoo data. Keep the inspected archive in quarantine. Its separate adjusted close and lack of
  corporate-action event files do not establish an as-traded execution or total-return basis.
- **Alpaca historical SIP.** Three read-only authenticated requests with the existing market-data
  credentials returned HTTP 200. The measured gap query for SPY, QQQ and IWM used daily bars,
  explicit SIP and raw adjustment, and a pinned symbol as-of of 2026-12-03. The one full-gap response
  had no continuation token. Each ETF had 2,414 unique dated bars from 2016-01-04 to 2025-08-08,
  the same date set and zero OHLCV-bound violations. The aggregate 7,242 bars cover the ETF interval
  immediately preceding EODHD's 2025-08-11 start. The check retained counts and dates only.
  [Basic plan](https://docs.alpaca.markets/us/docs/about-market-data-api) ·
  [Historical SIP rule](https://docs.alpaca.markets/us/docs/market-data-faq) ·
  [Bars endpoint](https://docs.alpaca.markets/us/reference/stockbars)
- **Alpaca lifecycle and implementation.** The original private support replies were checked
  on 2026-12-04. The 2026-09-06 reply says historical Basic SIP is licensed like IEX. The
  2026-09-09 reply confirms personal private Basic IEX API processing and retention of raw data,
  normalized data, backups and derivatives after cancellation or closure, subject to private use.
  Together they support this bounded historical SIP daily-bar research scope. Keep the two replies
  distinct from the generally published exchange agreements; NASDAQ OMX sections 2 and 10
  condition continued use on applicable requirements, and NYSE section 7 covers duration and
  survival. There is no inferred permission for distribution, commercial use, live SIP, corporate
  actions or a broader product. Direct REST in C# reuses existing transport and native acquisition
  contracts without introducing an SDK. Pin feed, adjustment, identity and append-only retrieval
  evidence. [Alpaca securities agreements](https://alpaca.markets/disclosures)


## Fixed DIA/ONEQ fund proxies — owner evidence, 2026-12-16

The current owner mandate covers proportional zero-cost benchmark proxy replacements for
private historical research. This is fund-price intake, not copied index levels, exact index
returns or financial advice. The owner supplied independently verified credential-probe
results on 2026-12-16: Basic SIP, raw, 1Day, pinned `asof=2026-12-03`; DIA and ONEQ each
HTTP 200, 2,753 identical unique trading sessions from 2016-01-04 through 2026-12-14,
zero OHLCV violations and no continuation. The probe persisted no raw data. This local
implementation did not repeat the probe, browse the references or acquire actual history.

The original September 6/9 support findings documented above explicitly cover this bounded
private historical SIP stock/ETF product: historical Basic SIP licensed like IEX, with private
processing and retention of raw/normalized data, backups and derivatives after cancellation.
Nasdaq conditions and private-use limits remain; this grants no broader product, redistribution,
commercial use, live SIP or trading authority.

- DIA: `US:ARCX:DIA`, ISIN `US78467X1090`, DJIA fund proxy. Primary
  [issuer listing and objective](https://www.ssga.com/se/en_gb/institutional/etfs/state-street-spdr-dow-jones-industrial-average-etf-trust-dia).
- ONEQ: `US:XNAS:ONEQ`, Nasdaq Composite tracking fund; primary
  [official listing/objective](https://www.sec.gov/Archives/edgar/data/205323/000020532326000016/filing10681.htm)
  and [Nasdaq Global Market listing](https://www.sec.gov/Archives/edgar/data/205323/000003540226000574/xslFormN-CEN_X01/primary_doc.xml).
  Its [10:1 split](https://www.fidelity.com/bin-public/060_www_fidelity_com/documents/mutual-funds/ONEQ-Share-Split.pdf)
  took effect at market open April 8, 2021. Both funds have distributions.

Raw OHLCV stays in separate product `Basic-SIP-Historical-IndexProxy-Raw-1Day-asof-2026-12-03-v1`
and adapter revision `alpaca-historical-index-proxy-v1`, with distinct instrument revisions.
Only exploratory raw price/volume/reference diagnostics are permitted. Returns, regimes,
learning and all other return-dependent purposes remain ineligible even within the range;
no split repair, adjusted series, exact-index or total-return claim is made.
[Local contract and focused verification](../../modules/finance.md#fixed-index-proxy-intake--local-implementation-2026-12-16).

## Fixed five-equity historical extension — owner evidence, 2026-12-10

Work independently verified production PR148: 7,242 ETF rows,
healthy WIKI and persisted SPY. See the deployed intake evidence below.
Work also performed an authenticated, zero-cost, read-only probe on 2026-12-10:
AAPL, MSFT, JPM, JNJ and XOM queried individually with `1Day`, `feed=sip`,
`adjustment=raw`, `asof=2026-12-03`, `start=2016-12-20T00:00:00Z`,
`end=2025-08-11T00:00:00Z`, `limit=10000`. Each returned HTTP 200, 2,170 unique
bars covering 2016-12-20 through 2025-08-08, no OHLCV errors and no continuation.
These are probe counts, not newly imported rows. The interval follows WIKI's 2016-12-19
end and precedes EODHD's 2025-08-11 start; sources remain separate revisions.

The existing private support evidence above applies to generic US stocks/ETFs, historical
daily SIP/IEX bars and private storage/retention. The owner authorizes these five known
identities under the same private zero-cost source scope. The equity lineage product is
`Basic-SIP-Historical-Equity-Raw-1Day-asof-2026-12-03-v1`; it identifies a bounded intake,
not a new provider offering or live/corporate-action entitlement. The ETF product is unchanged.

WIKI promotion and this intake reuse the EODHD watchlist canonical IDs. The owner supplies
these first-party fiscal-2025 issuer references to reinforce the existing identity evidence:

| Symbol | Canonical identity / pinned listing MIC | Issuer filing |
| --- | --- | --- |
| AAPL | `US:XNAS:AAPL` / XNAS | [Apple 2025](https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm) |
| MSFT | `US:XNAS:MSFT` / XNAS | [Microsoft 2025](https://www.sec.gov/Archives/edgar/data/789019/000095017025100235/msft-20250630.htm) |
| JPM | `US:XNYS:JPM` / XNYS | [JPMorgan Chase 2025](https://www.sec.gov/Archives/edgar/data/19617/000162828026008131/jpm-20251231.htm) |
| JNJ | `US:XNYS:JNJ` / XNYS | [Johnson & Johnson 2025](https://www.sec.gov/Archives/edgar/data/200406/000020040626000016/jnj-20251228.htm) |
| XOM | `US:XNYS:XOM` / XNYS | [Exxon Mobil 2025](https://www.sec.gov/Archives/edgar/data/34088/000003408826000045/xom-20251231.htm) |

Work verified the cited issuer records and the actual bounded provider probe. Listing MIC is distinct from the consolidated SIP feed.
Raw OHLCV is preserved as traded. Complete action history, including splits and spin-offs,
is absent: only bounded exploratory raw price/volume quality research is eligible. Return-based
backtests, performance, training, technical signals and adaptive ledger admission remain blocked;
there is no prospective or total-return claim. [Implementation contract](../../modules/finance.md#fixed-five-equity-extension--local-implementation-2026-12-10).
### Deployed Alpaca bounded research intake — 2026-12-10

PR #148 uses the existing C# REST transport and research intake; no new SDK or runtime is
required. The deployed API imported all three bounded ETF revisions at zero new subscription
cost, and the existing historical backtest engine persisted a representative SPY replay.
[Runtime verification and limitations](dataset-intake-quarantine.md#alpaca-private-etf-history--production-verification-2026-12-10).

## BB-082 bounded follow-up — 2026-11-29

**Historical assessment on 2026-11-29: Alpaca Basic historical daily bars, pending qualification at that date.**
Public documentation was read without credentials or market-data requests. This follow-up
reuses the [received support evidence](../../reports/features/finance/finance-alpaca-owner-support-evidence-20260906.md)
and does not repeat the earlier Stooq challenge probes or reopen the six answered questions.

| Dimension | Verified evidence and remaining limit |
| --- | --- |
| Cost / advertised coverage | The [current plan table](https://docs.alpaca.markets/us/docs/about-market-data-api) lists Basic as free, US stocks/ETFs, history since 2016, 200 historical calls/minute and exclusion of the latest 15 minutes. These are advertised limits, not measured per-symbol coverage. |
| Supported path | [Historical bars](https://docs.alpaca.markets/us/reference/stockbars): `GET https://data.alpaca.markets/v2/stocks/bars`, explicit symbols/start/end, `timeframe=1Day`, `feed=sip`, `adjustment=raw`, pinned `asof`, and `page_token` from `next_page_token`. Page limit is at most 10,000 total bars, not per symbol; a short page does not prove completion. No request was executed. |
| Feed / access | The [FAQ](https://docs.alpaca.markets/us/docs/market-data-faq) distinguishes historical SIP from paid recent SIP. The [historical overview](https://docs.alpaca.markets/us/docs/historical-stock-data-1) also says only IEX needs no subscription. Exact Basic-account SIP entitlement must therefore be checked against the applicable agreement/plan; documentation is not proof of this account's access. Authentication is required and remains untested. |
| Rights | The owner's 2026-09-06 support summary answers private daily-bar storage, normalization, backups, revision/checksum history, accumulation and derived results, including historical SIP. Raw correspondence was not independently inspected. Post-termination retention/deletion, separate audit artifacts and corporate-action/reference products remain unresolved; no new rights are inferred. |
| Coverage / lineage | Exact watchlist coverage, gaps, delisted/symbol mapping, raw/action consistency and retrieved revision provenance remain unmeasured. Advertised history does not establish a complete dataset or prospective knowledge time. |

Next practical dependency: resolve only the outstanding lifecycle/product terms and current
Basic historical-SIP applicability using the existing support evidence. An independently
authorized bounded access check can then measure exact symbols/dates and pagination. It must
preserve feed identity and retrieval time; no implicit EODHD/IEX/SIP stitching. Reuse the existing
acquisition request/batch, entitlement, normalizer and immutable revision boundaries if qualified;
the EODHD transport and live-IEX evidence do not establish a historical-SIP adapter.
No adapter, policy, account, key or acquisition was added. BB-082 remains open; the current
local development scope instead advances BB-045 journal quality aggregation.

## Current Alpaca evidence — 2026-09-06

[Owner-supplied written support evidence](../../reports/features/finance/finance-alpaca-owner-support-evidence-20260906.md)
answers the six submitted private storage/research uses; those questions are no longer
outstanding. Historical SIP is distinct from BB-128A real-time IEX. Activation is still
blocked pending current terms/plan/feed revalidation, unaddressed termination/product
scopes, reviewed policy/technical mapping and separate owner approval. Runtime policy
is unchanged. Older inquiry/qualification/next-step wording below is dated history and
is superseded on these specific answered questions; it must not trigger a duplicate inquiry.


## GOOGLEFINANCE manual owner evidence (2026-09-01)

A manually exported GOOG package is retained only as quarantined owner evidence. This is not an
active Google Finance provider adapter or a qualification of automated acquisition. The owner has
approved private BigBrain research use, while external Google/upstream storage and reuse rights
remain `UNKNOWN`. The candidate is promotion-blocked on historical identity, external rights,
price-basis and corporate-action semantics; no provider selection changed.

## BB-125 current zero-cost historical qualification (2026-09-01)

No assessed candidate reached the current `STATE A — QUALIFIED FOR BOUNDED PILOT` gate. SimFin
Free and Alpaca Basic/free are `STATE B — HUMAN CONFIRMATION REQUIRED`; Yahoo Finance is `STATE D`
for automated canonical intake, yfinance is separately an unsupported unofficial acquisition
mechanism, and Tiingo Starter is `STATE D` for persistent intake because current Terms explicitly
prohibit durable Starter storage. Attractive technical depth cannot override entitlement.

No account, key, request, download, adapter, candidate or promotion was created. EODHD Free remains
the sole active bounded provider, WIKI remains independent immutable archive evidence and Stooq
remains human-confirmation-required/no-acquisition. The shared matrix, dated first-party links and
unsent inquiries are in the [BB-125 report](../../reports/features/finance/finance-bb-125-zero-cost-market-data-qualification-20260901.md).

BB-088 keeps EODHD Free as the sole approved current provider and adds no entitlement. A normal
running appliance performs internal checks every 30 minutes but only attempts the bounded daily
EOD request cycle on weekdays after 22:00 UTC. Holidays may cause a healthy no-new-session result;
the worker never manufactures a bar or treats EOD as real-time.

## BB-086 ETF-history result (2026-08-15)

No zero-cost SPY/QQQ/IWM source passed the complete gate. WIKI has no target rows; Stooq remains
behind an access-control challenge; HF Data Library mixes explicitly attributable IEX data with
pre-2022 PiTrading/consolidated-tape data whose redistribution chain is not established; GitHub,
Kaggle and academic mirrors inherit similarly unresolved Yahoo or undocumented provenance.
Nasdaq Data Link ETFG/FUND is not an OHLCV history product. No adapter, account, key or artifact
was activated. Reassess only exact sources with first-party rights plus supported acquisition.

Historical archives are now evaluated as dataset candidates, not activated as current
providers. Nasdaq WIKI public-domain evidence cleared one exact mirror snapshot; Zenodo CC BY
curation did not clear its underlying Yahoo lineage. See the BB-084 research report.

Status: EODHD Free is active for bounded read-only daily EOD personal research after BB-078;
zero-cost live/near-live selection remains open. BB-071 separately has positive human
evidence for a qualifying paid Twelve Data Personal plan.
Prices and product terms below are time-sensitive observations, not permanent facts.

Current product-owner budget constraint: **0 SEK** for external Finance market-data services.

## Decision

EODHD Free is the selected and active zero-cost source for bounded daily EOD historical
research only. BB-078 acquired the complete eight-symbol watchlist in eight successful
requests without retry and activated durable local memory. It exposes the past year and
requires deletion of all covered copies within one month after expiry. No live/near-live
source is selected, and Twelve Data remains an inactive paid fallback.

The earlier live research reviewed Twelve Data Basic, Alpaca Basic/IEX, EODHD Free Starter
and Alpha Vantage Free. Its conditional Basic ranking is superseded by human evidence that
Basic is evaluation/trial only and a paid Personal plan is required.

BB-075 historically rechecked first-party evidence on 2026-08-11. Its result was **FAIL CLOSED**. Alpaca
Basic/free IEX and EODHD Free Starter require exact human clarification; Stooq, Nasdaq Data
Link and Finnhub lack complete product-specific rights evidence; Yahoo/yfinance and Alpha
Vantage are incompatible with the intended automation/research scope; FMP requires prior
written download/derivative approval. No exact free source passed under that earlier policy.

The earlier exact Basic/US pass resolved to **STATE B — HUMAN CONFIRMATION REQUIRED**.
Direct written correspondence from Liam at Twelve Data now confirms that the submitted
private/self-hosted personal use may store and retain data locally, conduct testing and
research, retain data (including derived data and audit metadata) after termination and use
the data for investment of only the owner's own funds on a qualifying **Personal plan**.
Basic is limited to evaluation/trial symbols and is insufficient. This clears entitlement
for that paid personal scope only; it does not select or activate Twelve Data. See the
[human confirmation report](../../reports/features/finance/finance-twelve-data-human-entitlement-confirmation-20260811.md).

Within the earlier paid-capable shortlist, Twelve Data remains the primary candidate
for M2 because its official EOD coverage includes Nasdaq Stockholm (`XSTO`) and other
Nordic exchanges, its reference model exposes MIC and optional FIGI/ISIN, and it supports
daily through intraday OHLCV. Tiingo is the preferred specialized comparison for long US
end-of-day history and corporate-action-aware raw/adjusted data. Massive is the US-depth
alternative when consolidated US coverage, delisted identifiers, flat files or later
minute data justify its higher and US-focused scope.

Public terms do not satisfy the intended durable evidence archive. Twelve Data permits
internal processing/storage during the applicable subscription scope but limits retention
to the permitted subscription duration and requires deletion within 30 days after expiry.
Tiingo permits local storage only during an active subscription, requires deletion after
expiry and requires written approval for derived data. Massive requires deletion of all
market data after termination and restricts non-display/derived use without a license.
Twelve Data is therefore an **entitlement-cleared paid fallback / qualified candidate** for
the submitted scope. Commercial/paying-subscriber, redistribution, customer/third-party,
business, unknown-market and materially different use are not covered and require renewed
review. No Twelve Data plan, account, credential, adapter or real-data ingestion exists.
Under the hard current budget Twelve Data is also **INACTIVE DUE TO ZERO-BUDGET CONSTRAINT**.

Selection follows this cost order: **(1) free, (2) local/open-source, (3) existing BigBrain
infrastructure, (4) paid only after verified need**. Twelve Data's positive entitlement does
not bypass that order. Alpaca Basic/free IEX is the next research candidate; its personal
use, storage, raw/normalized retention, replay/backtest, accumulation, backup/revision,
derived/audit, post-termination, personal-funds and IEX/exchange conditions remain unresolved.
No Alpaca inquiry is recorded as sent. Cost cannot relax licensing, provenance, security or
live-data quality.

BB-128A activation-readiness review on 2026-09-02 confirms from Alpaca's first-party documentation
that Basic provides real-time US stocks/ETF data from IEX only, supports at most 30 WebSocket
symbol subscriptions and uses distinct `v2/iex`, `v2/sip` and `v2/delayed_sip` feed identities.
IEX is one exchange and is not consolidated US/SIP evidence. Trade, quote and bar messages document
an RFC-3339 `t` market timestamp; a distinct provider-processing timestamp is not documented and
remains `UNKNOWN`. This technical clarification does not resolve durable storage, accumulation,
backup/revision, derived-evidence or termination-retention rights. Alpaca therefore remains
**STATE B — HUMAN CONFIRMATION REQUIRED / NOT ACTIVATED / ACQUISITION BLOCKED**.

The dated full zero-cost matrix and first-party source list are in the
[BB-075 report](../../reports/features/finance/finance-zero-cost-real-market-data-gate-20260811.md).

## BB-076 capability-scoped policy update

ADR 0022 permits `OwnerAcceptedPersonalResearch` for a legitimate 0-SEK source and exact
private read-only capability when no identified term prohibits it. It cannot override
payment, prior-approval, automation, retention or access-control restrictions.

Stooq's bounded official daily historical download is owner-accepted at the entitlement
evidence layer. A 2026-08-11 request returned a JavaScript verification challenge rather
than CSV, so the technical gate failed and BigBrain did not bypass or activate it. Alpaca
retained IEX use remains human-confirmation-required. EODHD's personal storage/analysis
grant applies while subscribed and carries a one-month deletion duty after expiry. BB-077
implemented that lifecycle and BB-078 subsequently activated the bounded EOD capability.

BB-082 repeated the bounded check on 2026-08-12. Both the Stooq terms route and the
documented `q/d/l` daily CSV route returned the same JavaScript proof-of-work/browser
verification page. This is an access control under ADR 0022 and the owner rule cannot
override it. pandas-datareader remains only a wrapper around that same route and supplies
no independent entitlement. EODHD Free remained approximately one year, Alpha Vantage
documented full daily output as premium-only, and Nasdaq Data Link classified QuoteMedia US
EOD as premium. No second provider is selected; no source precedence or stitching policy is
activated.

## BB-077 EODHD Free selection

Current first-party material checked 2026-08-11 names the tier `Free` rather than Free
Starter: €0, 20 calls/day, past-year EOD for any ticker after free registration/API key.
Terms expressly permit a non-professional individual to store, manipulate and analyze data
privately/non-commercially during the active subscription and require every copy deleted
within one month after termination/expiry. Redistribution/public access is prohibited.

Under ADR 0022, daily historical acquisition, active-account local storage, normalization,
private analysis and deterministic replay are selected and authorized. Post-expiry use and
retention are denied. Derived artifacts are not exempt from deletion. Corporate actions,
intraday and live are outside this selection. BB-078 crossed the credential boundary on
2026-08-11: exactly eight bounded EOD calls succeeded without retry for all configured
symbols. EODHD is now the **ACTIVE READ-ONLY EOD RESEARCH SOURCE** for these capabilities
only; it is not a live source, broker or global provider authorization.

## Dated entitlement matrix

The Twelve Data column includes direct provider correspondence reviewed 2026-08-11 for the
submitted personal use and a qualifying Personal plan. Other columns remain based on public
material reviewed 2026-08-10. Evidence is product/use specific.

| Requirement | Twelve Data | Tiingo | Massive |
| --- | --- | --- | --- |
| Personal/private eligibility | **Supported by human response** for the submitted use on Personal; Basic insufficient | **Confirmed**: individual API plan, internal consumption | **Confirmed**: individual, personal non-business use |
| US EOD | **Confirmed** | **Confirmed** | **Confirmed** |
| Swedish/Nordic EOD | **Confirmed** for listed EOD venues including XSTO/XOSL; exact instrument entitlement must be sampled | **Unclear** | **Unclear/not the documented stock focus** |
| Local raw storage while subscribed | **Supported by human response** on Personal for submitted scope | **Confirmed**, only while subscription is active | **Unclear**: API/flat-file access exists, but default terms call data display-only and restrict copying/non-display use |
| Maximum storage duration | **Local and post-termination retention supported** by human response for submitted Personal scope | **Confirmed** only as active-subscription duration; any shorter product limit remains unclear | **Unclear** while active |
| Deterministic private backtesting | **Supported within submitted testing/research scope** on Personal | **Unclear** because derived-data creation requires written approval | **Prohibited without additional license** under the non-display/derived-work restriction |
| Corporate-action storage | **Unclear** | **Unclear** despite EOD split/dividend fields | **Unclear** |
| Derived metrics/report retention | **Supported**, including after termination, for submitted Personal scope | **Prohibited without written approval** | **Unclear/prohibited without non-display license** |
| Raw retention after cancellation | **Supported by human response** for submitted Personal scope | **Prohibited**: promptly and permanently delete | **Prohibited**: cease use and delete all market data |
| Redistribution | **Prohibited** absent add-on/agreement | **Prohibited** absent permission | **Prohibited** absent consent/license |
| Exchange-specific restrictions/fees | **Confirmed possible; exact XSTO/product obligations unclear** | **Unclear for intended scope** | **Confirmed possible; US exchange agreements apply by dataset** |

The direct Twelve Data response supersedes the earlier public-text uncertainty only for the
submitted Personal-plan use. It does not authorize Basic or another provider/product.
BB-045 real ingestion remains blocked by cost-first selection and explicit activation approval.
The provider-neutral policy/provenance subset of BB-045 may proceed with synthetic
fixtures; only external adapter activation and persistence of provider data are blocked.

BB-072 completed its zero-cost review on 2026-08-11 across ten source/product paths. Free
access, public downloads or absence of authentication did not authorize ingestion.
Massive's default terms prohibit the needed non-display/strategy-derived use; FMP requires
prior written approval to download/create derivative works; Alpha Vantage and Stooq do not
provide a verified complete retention/backtesting grant; suitable Nasdaq Nordic history is
paid; Yahoo historical download is a paid interactive feature. The full evidence and rights
matrix are in the
[BB-072 report](../../reports/features/finance/free-historical-data-source-research-20260811.md).
BB-071's fail-closed standard still applies to the exact source/product/market.

The synthetic acquisition foundation does not change this decision. It proves only the
provider-neutral adapter handoff: a real adapter cannot be invoked by the prepared pipeline
unless one exact policy explicitly permits historical analysis, non-display backtesting,
derived metrics, long-term storage and persistence. `SyntheticFixture` policies are
structurally isolated from any external provider identity.

## Initial M2 dataset

- A small owner-approved allowlist of US and Swedish/Nordic equities and ETFs.
- One confirmed end-of-day candle per exchange session, raw/unadjusted OHLCV as source
  truth; corporate actions and any provider-adjusted series are stored separately.
- Daily granularity first. Hourly/minute data is deferred until a strategy demonstrates
  a requirement and licensing/cost/storage impact is reviewed. Tick/order-book data is
  explicitly out of scope.
- No indexes unless the selected dataset explicitly licenses their use; no crypto is
  needed to prove the architecture.

## Provider-neutral boundary

```text
provider HTTP/export
  → provider adapter DTOs
  → validation and canonical instrument mapping
  → immutable import/dataset version
  → canonical raw candle + corporate-action records
  → deterministic replay view
  → strategy/backtest
```

Provider DTOs, symbols, pagination and entitlements stop at the adapter. Canonical
instrument identity must include an internal immutable ID plus venue MIC, currency and
time-bounded provider-symbol mappings; ticker alone is not identity. Direct HTTP is the
default for M2 unless an SDK supplies a reviewed, necessary feature without widening the
dependency or secret boundary.

## Provenance and correction contract for BB-045

Every dataset/import and observation must preserve:

- provider and provider dataset/product identifier;
- canonical instrument ID, provider symbol, venue MIC and currency;
- interval, exchange session/date and canonical UTC timestamps;
- provider market timestamp/timezone and BigBrain ingestion timestamp;
- raw versus adjusted status, adjustment policy/version and corporate-action references;
- import/dataset ID, adapter/schema version, request scope and response checksum;
- provider revision/correction marker when available and BigBrain supersession link;
- validation result, missing/duplicate/gap findings and expected market calendar version.

Corrections append a new immutable dataset version. Published backtest evidence continues
to reference the old version until explicitly rerun. Deduplication uses canonical
instrument + venue + interval + session/open timestamp + source version; identical keys
with different values are corrections/conflicts, never silent overwrites.

## Time, sessions and bias constraints

Provider local timestamps are parsed with the recorded IANA exchange timezone and then
normalized to UTC. A versioned market calendar defines sessions, holidays, early closes
and daylight-saving transitions; absence of a candle is not automatically a gap.
Strategies may only observe data whose availability timestamp is at or before simulated
decision time. Adjusted prices must never leak a future split/dividend into an earlier
decision. Universe membership and delisted instruments must be time-bounded; otherwise
results carry an explicit survivorship-bias limitation and cannot qualify a strategy for
promotion.

## Operational expectations

Adapters use runtime-injected secrets, bounded pagination, rate-limit budgets with jitter,
timeouts and retry only for safe reads. Imports are idempotent. Outage, stale data,
partial pages, duplicate/missing candles and provider corrections are explicit results.
A second provider is a validation source, not silently mixed into one series. Provider
disagreement is journaled and resolved by a declared dataset policy.

Provider/account activation must also bind each dataset to an entitlement record:
product/tier, effective terms version, approved markets, permitted purpose, retention
deadline and deletion obligation. An expired or unknown entitlement fails closed. The
implementation must support quarantining an incomplete import, detecting duplicates and
calendar-aware gaps, and appending provider corrections without rewriting prior evidence.

## Sources reviewed

Primary provider documentation and terms were reviewed 2026-08-10:

- [Twelve Data API/reference model](https://twelvedata.com/docs/advanced),
  [Nordic EOD coverage](https://support.twelvedata.com/en/articles/12682324-end-of-day-eod-pricing-market-data),
  [pricing](https://twelvedata.com/pricing) and [terms](https://twelvedata.com/terms)
- [Tiingo EOD documentation](https://www.tiingo.com/documentation/end-of-day),
  [pricing](https://www.tiingo.com/about/pricing) and [terms](https://api.tiingo.com/tos/)
- [Massive stock API](https://massive.com/docs/rest/stocks),
  [flat files](https://massive.com/docs/flat-files/stocks/overview),
  [pricing](https://massive.com/pricing?product=stocks) and
  [market-data terms](https://massive.com/legal/market-data-terms-of-service)
- [Alpha Vantage documentation](https://www.alphavantage.co/documentation/) and
  [terms](https://www.alphavantage.co/terms_of_service/)
- [Finnhub pricing/coverage](https://finnhub.io/pricing-stock-api-market-data)
- [Nasdaq Data Link documentation](https://docs.data.nasdaq.com/docs/getting-started)
- [Interactive Brokers market-data documentation](https://www.interactivebrokers.com/campus/ibkr-api-page/twsapi-doc/)
- Stooq public download surface; no sufficiently explicit official API/storage license
  was located, so it is not eligible for automated M2 ingestion without clarification.

The zero-cost set was rechecked on 2026-08-11 using current first-party pricing, product
and terms material for EODHD, Twelve Data, Alpha Vantage, FMP, Massive, Stooq, Nasdaq
Nordic delayed/historical products, Yahoo Finance, Nasdaq Data Link and Tiingo's current
paid individual tier. The BB-072 report above is canonical for that dated comparison.

The BB-071 evidence relies particularly on Twelve Data Terms sections 2 and 16, Tiingo
Terms section 1.6, and Massive Market Data Terms sections 5 and 8. Provider replies must
identify the applicable product and override/addendum if they differ from these public
defaults. The ready-to-send inquiry is
[provider retention inquiry](provider-retention-inquiry.md).

### FRED temporary passivation — 2026-12-21

The owner directed temporary passivation of FRED. With the existing
`Finance:Fred:Enabled=false` setting, the API vintage client and both
maintenance import commands refuse intake. Active context filters FRED before
reading observation values. Macro status reports `PASSIVATED`, and the default
and explicit FRED regime selectors return unavailable. The qualified
BLS-GOVINFO and US-TREASURY selectors stay available; the as-of context retains
qualified H.15, European and other provider observations under their existing
evidence classes. Historical Learning Ledger continues to bind its exact WIKI
source. FRED is excluded from new research and backup. Existing originals,
catalog rows, historical observation classes and results stay in their current
custody. Different source evidence or another owner decision is required to
change that disposition.
