# Deployment

Appliance boot/shutdown uses the [lifecycle runbook](../runbooks/bigbrain-appliance-lifecycle.md).
Docker and `bigbrain.service` must be enabled. The unit performs Compose preflight/readiness
and bounded stop without embedding secrets. External media and `/mnt/media` are noncritical.

## Finance Alpaca historical ETF research

The STANDARD API-only composition pins the six Alpaca research-intake files against the
deployed PR147 WIKI release. It keeps the Web image, schema 99 and all runtime settings,
including the existing EODHD and WIKI scheduler options. The explicit historical import command
is a separate one-off Finance maintenance entry point and is disabled by default. No provider
requests run during deployment or the isolated image probes.

## Finance scheduled WIKI evidence

The STANDARD API-only composition adds a single deterministic WIKI opportunity to the PR146
runtime. It pins the checked AAPL snapshot and as-of time, retains schema 99, and leaves the
EODHD and Web configurations intact. The existing isolation probes disable the WIKI option.
In production the job checks recovery and resources, records its outcome in scheduler history
and exposes the retained results as historical evidence through the Learning API.

The release settings permit one previously exposed replay per store. Acquisition, a local
reasoner, protected holdout and prospective admission use their own contracts.

## Finance #145 cutover preparation — current b792 baseline, 2026-12-30

The running API is `b7927246951b601221cdcc7b6fd98a7903f55ef7`, image
`sha256:8c7cf40b28d1cc351e44b13d4a414e365fbb0ebe41cc4243d7725ebe07879d35`.
The current #145 source plan resolves that exact predecessor composition and retains
#177's qualified GovInfo/use-hold paths and #178's recurring-authority guard.
The four schema/action application blobs remain pinned. Main integration was independently
checked at `ed3cd49ee93f67e2fe0158b92fa5bc7e46d17c44`; this is not approval of a
future cutover executor. Twenty-two focused source/recovery-plan tests pass.

The existing full isolated schema-99 restore, 99-to-100 migration and reopen proofs
remain valid for their sealed 2026-12-26 input. The plan explicitly labels this historical
scope: it does not certify current production reconciliation. The original WAL/action
rollback proofs used the then-current 4b1a363 binary. The present b792 binary must be
qualified against the existing isolated schema-100 copy; another full restore is not
required merely because the application version changed.

The b792 binary step is now verified in a bounded isolated drill: two starts each
on existing small schema-100 GovInfo (156 rows) and action fixtures (two revisions,
two event versions, 18 acquisitions including two action acquisitions). Native schema
readback, authentication and twelve selected tables' full typed identities passed after
each stop; both fixture sources' DB hashes stayed unchanged. No new full recovery copy
or production access was involved. Binary proof SHA-256:
`f5c246db078c2b544ecdd556c6336d334db1e87779e688761dcb1ce61fe5869f`.
This extends the binary qualification, not the old full-input scope or current seven-pack
reconciliation. Earlier incomplete attempts and cleanup timeout remain retained.

The minimal cutover uses the existing Finance volume and a new qualified filename selected
by `Finance__Eodhd__DatabasePath`. Preserve the mixed original, its SQLite files, FRED
material and PR139 original in place. Candidate and binary rollback must both use the same
new active schema-100 file, retaining later writes and WAL; the old DatabasePath is not a
rollback destination. All other environment, mounts, Web image/configuration and the six-household-database
backup contract remain unchanged. The approved BB-090 exception nevertheless requires
a clean stop of both API and Web before the final reconciliation; Web uptime is not
preserved through that separately approved window. Bind the accepted API image and selected path in the
actual Compose inputs consumed by the installed systemd unit as well as STANDARD's private
release/rollback snapshots. Render and compare those mappings; a new whole-host reboot
or exhaustive research-graph exercise is not an added delivery criterion.

Before the separately approved window, complete the reviewed executable path, current
b792 rollback qualification and qualified-copy reconciliation. After explicit owner approval:
verify the named operator's connected terminal/sudo; inhibit the applicable start paths;
cleanly stop API/Web and affected writers; verify process/file coverage and final reconciliation; publish the
qualified file exclusively; migrate and verify that file; then start and verify the accepted
API and persistent mapping. Missing evidence after the stop means `MANUAL_REVIEW_REQUIRED`,
without automatic restart. The closed #179 window/receipt gives no new #145 authority.
**Current status: preparation, execute remains disabled.** Source-plan PASS is not a
production command or a completed operational review.

All seven actual GovInfo imports (1,118 versioned observations in total) must be reconciled
with full native candidate/revision/observation fields, including actual acquisition times:

| Package | Native revision | Observations |
| --- | --- | --- |
| summer-2014 | `bls-govinfo-fd626f68750e716e` | 104 |
| late-2014 | `bls-govinfo-d43ccc82e300220a` | 78 |
| q1-2015 | `bls-govinfo-170137cc481dd9ab` | 78 |
| mid-2015 | `bls-govinfo-3cfd3eac49e5b976` | 156 |
| oct-2015 | `bls-govinfo-e7115146328f2567` | 26 |
| 2016-continuity | `bls-govinfo-da2d1234d0eb8b68` | 260 |
| wiki-2015-2016 | `bls-govinfo-9b69f0737976c8ae` | 416 |

Native imports, runtime selection and the complete seven-pack native export are verified.
The readonly transport/native-contract fix is independently approved and its identical
integrated checkpoint b74d80d passed all six CI52967926648 jobs. Actual export captured
7 candidates, 7 revisions and 1,118 observations with all native fields; package SHA-256
`5e492ff7163f2bb1bed0ff36336f484e1efa63fe21f8812bccfe2a37cb1518ad`,
transport receipt `295406aa5f77b023c4624f3c2c7ee5f695d549236826c7aa0eafdd29eef39640`.
The completed field comparison against the protected old schema-99 input found all
7/7/1,118 rows missing, not matching metadata. Comparison SHA-256:
`b1a1d68f4b85e288ef34bf93213f0fc992aa53aa3d82ad90bd96ac9c59ab1513`.
This is a current readonly snapshot, not writer-stop or final production reconciliation.
The separate qualified working copy below now contains these exact fields; the sealed old
input and its successful recovery proofs remain intact. Preparation capacity was observed
as 267,441,061,888 available bytes versus 108,384,141,312 for two additional full copies;
capacity must be rechecked before copying and before the separately approved cutover.

The separate working copy is now COMPLETE (2027-01-01): schema99, 54,192,611,328
bytes, SHA-256 `6ef7a38d721f2bfe35c0659e888fedbc99984e41423857364b2204e7af366acb`.
Its complete receipt SHA-256 is
`438b686c8f33de95e513c7460b8dbf2344cf874028b624fa7db8054234310226`.
Exactly 1,132 parameterized inserts added 7 candidates, 7 revisions and 1,118
observations. The completed native comparison has zero missing, unexpected or mismatched
rows/fields in all three tables, including the actual acquisition/created metadata and
legitimate Q1. Schema/history/actual sqlite_sequence stayed unchanged from the sealed base;
that base and all original recovery proofs remain intact. This is the seven-pack working
input, not a fully reconciled production activation input: current qualified deltas,
stopped writer/lease evidence, native counters, the executable cutover and separately
approved production release remain. The isolated copy has no release authority.

The remaining currentness gap is now observed: all eight EODHD/Free instruments in
this working copy end2026-12-24, while the actual healthy b792 cadence reports canonical
session2026-12-31 and last successful collection2027-01-01T00:26:25.9089646Z.
Readonly source response SHA81e37e37e37f68965becfd8d2b6689541fcf89b6ae248c01f8f7c064b4a3a31b;
copy comparison SHA7887f29aced6cd46319a89e4bc2c28a1e4846b2a1a1ad53f96938293746f3ba5.
Prepare the bounded qualified EODHD delta and its actual dependencies with the existing
export/restore patterns; retain the valid old-input and seven-pack evidence. This does
not require replacing unused Google series or rescanning all old result archives.

The bounded readonly key/state collector and stdin transport are independently approved
for checkpoint b69fabcda7796d77426d193841673bfafa4f60ec, tree
0279607e8079f49d5995c57795ade936e9b18c69. Transport code SHA-256
07d5acdc0c72f8049a3a21d578834e7fa735944abf9f748cfbd17631719d8d67;
26 integrated scope/transport fixtures PASS. The actual closed-copy metadata preflight
read no result/event bodies: 951497 encoded bytes in 2.21s, proof SHA-256
f793bcb78d47cea7f768f970695d8faeeb4b54c2fb6b695a7959687d70baca7b.
The verified finite stdin carries 951498 bytes with a 16760-byte code argument, avoiding
the observed Linux argument-size limit; its size proof is
54ee4a19d1e3c0497fbf6545ce427daa1dec7ff3988921dc1e861aa1dca55d17.
The first actual source attempt is INCOMPLETE: Budget.add rejected its combined
five-second/two-MB check. Its sanitized result SHA-256 is
a277a298a0df3241e179af15d9c1dbb010d9933e47e5885ed5292261ded8120d.
The exact exceeded predicate is UNKNOWN; no limit is raised on that evidence alone.
The readonly helper exited0 with PID0/noOOM after its structured failure, and the same
b792 API remains running/healthy. Its helper and intent are retained; there is no retry
or cleanup. A bounded diagnostic will distinguish time from byte usage without changing
the query or limits. Complete source keysets, native-row export/apply and stopped
reconciliation remain unverified.

The explicit budget diagnostic is independently approved at7c5f766bb44623b0fd2780677eab18822e5563bf,
tree7f9650a82f0e5beb665ae4231aa7541048d300b5; wrapper SHA-256
44d167c3117b8e5d25f4da8b1639b7644780830a54d9a9e01164190b53ad0d55.
39 integrated EODHD fixtures PASS. The reviewed collector, query, five-second/two-MB
limits and normal helper bytes remain unchanged. The diagnostic only adds whitelisted
Budget.add measurements at capture, verifies stopped-helper/API/volume-after identities
and records the separate diagnostic outcome. A genuine complete capture can be reused
only after every original capture gate passes; no automatic retry or scope promotion
follows. The diagnostic completed with result SHA-256
70ea8f77f3c2554e6a07099beeefa16ec95d5bed3f7a23792807551d9d7508d3
and receipt027a8d60f06d17aa47b44b280a8b75b5960f33cbda0b5783716892c1d9245c72.
Observed at capture:723251bytes (limit2000000),5.015529675409198seconds (limit5),
bytesExceeded=false/timeExpired=true while inventorying risk_evaluations. The time
bound is the verified cause; no byte excess was observed at capture. Complete source
keys remain UNKNOWN. The next bounded change is a fixed15s budget for exactly the
same metadata projection, retaining the2MB/key/body/isolation/resource limits.
It is independently approved atcb75abb94abb7e10d4f7d472845d546ec44733f0,
tree8116e40735e1b42215e3fd2871ad442cc57deb2f (42 focused cases PASS), normally
integrated with7 stopped-source producer/consumer cases PASS. The collector hash is
8cd05c0eaef54c4b3f703eb233bd100903a47ff06a271f08f10421b798253702; wrapper
76b97b357c9d21ec313a6d280ad4dcdd783f313322db191e73d38f20d6b881d0; query contract
76c39c81bbf5d8c655db38351b7b355f3d96a9508bcdd9bb23b2067ca4ac57fa.
Only the fixed time ceiling changes: typed inventory output and all SQL/columns/key/byte
guards remain identical, and the outer helper timeout remains30s. Actual new capture
outcome was initially UNKNOWN; approval permitted one bounded read, not a presumed PASS.
That actual run produced diagnostic result
b548d3ee07e059bb1298b8efd647968bfe1b968255ccc2225294ae79b1f6b075 and receipt
ef29f8df64c65ed48cf8179af5bae7716d593c1bdc68c5f61b457afc4e60312f.
The combined inventory-plus-header account reached2003023bytes at8.469930279seconds
(limit15) during collect_scope header processing: bytesExceeded=true/timeExpired=false.
Inventory had completed, but classification did not; complete source scope remains UNKNOWN.
This does not show oversized output or that headers alone exceeded2MB. The next minimal
change separates a fixed16MB cumulative header-read account from the unchanged2MB
inventory/single-value/stdin/output caps, keeping the same shared15s deadline, fixed
SQL/columns and all isolation guards. It is independently approved at
6da66db4490223341adb58c4440c7902e884762c/tree90488cdd5b028ce3fbd14be85d97c8215e8f06b5:
50 cases, SQL-literal comparison and an actual producer-to-existing-cutover-consumer
fixture PASS. The collector hash is
f81c1136cd26aa099679d1b4e53a43393c907f4f016bcc4bd66c47b3b49b5f1a; wrapper
bfe41846c7e98170aabbe59d944ca406c585d4d6b2dcec93a516f3ffd5bf34ad; query contract
dde26855c0fabf080219f4f5b85f1e7a711fb281c1cee2e12e1c19ce9aa1d10a.
Only the existing HEADERS-by-PK read uses the additional account. No new query,
column, body access or automatic retry is introduced. Its actual outcome remains
initially UNKNOWN; approval permitted one bounded read. That actual run completed
SCOPE_CAPTURED. Its1058847-byte source package has SHA-256
163e1056490a921a86c43bb03305e7874bfc32fd3c1b8c7c33e8fd1aad504a57; receipt
e89a8266e3894607d8112731523e7fc34111b08057774593910184d4e796a8e1 and intent
d7123014522eedb94e7e3567e24b522f1f0cc32c9d371c2290fd3b93a0798ea5.
New parent keys:32 revisions/4 features/299 backtests/12 robustness/4 research runs/
8 hypotheses/8 experiments/96 predictions/96 outcomes/96 risk evaluations/5 scheduler
opportunities/32 acquisitions. Classification yields298 EODHD-only backtests and one
held Google-GOOG dependency, with no mixed or unresolved feature cases. The Google
backtest-75a9d3296e3f9228 is already bound to the held intake in the existing retirement
contract and remains in the untouched original; no new Google header/body read was
needed to identify it. Existing changed state is only the research_operations row; actual
sequence counters are474 acquisitions and24 incidents. Full native rows, entitlement and
research dependency closure are not yet exported/verified by this metadata result.
CI53210247863 for6df4a03 completed SUCCESS. The first helper and diagnostic
evidence are retained without cleanup or automatic retry.
The helper permits only readonly Finance access and no network, service restart or release
authority. Scope integration db985af passed all six CI53170395314 jobs; earlier builder
CI is retained at its own scope.

Independent cutover review round2 approved4a42ada1a0b2331696eb2d38660efa08e447388f,
tree de3d6ce5ece4888b64a5d8354e0bbe5f9be28cd6 (80 cutover/operator/receipt and14
authenticated-readback cases PASS). Root integration870786a has exactly that tree.
The first-round producer/consumer path defect and its corrected actual-producer fixture
remain in history. This approves the bounded code, not native delta completeness,
production authority or a completed operational package.
The subsequent fa0226bccadbf17972c3db75f3cbeff1a0b37715/tree
1f12c718751bf4f390660d8215661cfee1f5f28e changes only one historical
Git-commit false-positive fingerprint in .gitleaksignore. The exact commit/path/rule/line
was independently checked against the Git blob: API_REVISION is the actual b792 Git
commit, not credential material. No rule or broader pattern is disabled. CI53172107068
completed SUCCESS; the approved application/operator code is unchanged.


Current executable-plan gaps are explicit. Readonly runtime inspection confirmed main,
WikiHistorical and EtfHistorical schedulers enabled, maintenancepause=false and both
ObservationRuntime/AlpacaDailyObservation enabled on the same unchanged b792 API.
The scheduler writes evaluation timestamps before maintenance/due checks; configuration
is bound once and there is no existing hotpause endpoint. A captured SOURCE inventory
is a snapshot, not proof it will remain unchanged until stop. [ADR0036](../../adr/0036-finance-autonomous-research-operations-recovery.md)
does not require last_scheduler_evaluation_utc, last_success_utc and updated_utc to
remain frozen while the source runs. Their final values still belong in the qualified
copy. The minimal pending implementation extends the existing stopped-source counter
bridge with exactly one operations-row refresh in the NEW99input: copy those three
SOURCE values only after verified stop, retain exact singleton/failure/incident/science/
policy/recovery comparisons, record separate raw capture/stopped hashes and the final
whole-input hash. This introduces no hotpause platform or additional owner decision;
the privileged change still requires tests and focused independent review. In addition, the temporary
startup environment had omitted the two nested scheduler disable flags even though
the worker exits only when all three flags are false. That exact two-setting fix is
independently approved at92af9c51743e9b28c196f85fd5a9ac5d28acb5ed, tree
9c49dbeb852749bda94e191bd0f8ebbb220ce5ce:81 Python cutover/operator/receipt,14
readback and1 compiled actual SchedulerWorker guard test PASS. Paused candidate and
paused b792 recovery now disable all three flags; permanent/reopen settings preserve
the whole original environment with only the declared DB path changed. This does not
claim a stable incumbent SOURCE or complete native data. ObservationRuntime is the hosted
worker and is disabled by the existing temporary setting. AlpacaDaily is a transport
configuration, not a second hosted worker. The separate finance-alpaca-daily-once CLI
remains a writing start path covered by the existing exclusive operator inventory. These
paths can write four same-database receipt/clock/mapping tables outside PARENTS16.
Their actual current delta/eligibility remains UNKNOWN and needs bounded disposition;
no global completeness or new full-archive requirement is inferred from enabled flags.

The bounded native metadata qualification and readonly host transport are independently
approved at632689fdd357b349eed20da00892c3507aa9ec5a, tree
e2f62f60890a6e6b1a3142a97a4c04deeca5ea2e (95 isolated fixtures PASS). Qualifier SHA
71079a62f878a3405886a0cf9620aea7d845029471cce50ff8919e9bafbf0395; host
a4ecadc19e56f168a4858ef307ecd6f0c302adb4bdce33b5f590acfe4605a940.
One coherent readonly WAL snapshot checks native entitlement/counts/PK dependency
closure without event/result bodies. Input984043bytes and44910-byte helper code
argument are verified offline; complete original artifact hashes bind the reduced input.
Only the three captured operations clocks may drift; failure markers remain protected.
Runtime4 admission streams100rows/2MB, emitting only PK/hash/whitelisted metadata on
difference. Stopped-helper/API/volume-after gates also apply to incomplete outcomes.
Actual outcome is UNKNOWN; this approves one metadata operation, not body export,
qualified-input mutation or production cutover.

The identical builder checkpoint a36256f passed all six CI53093314647 jobs and
87 integrated GovInfo cases. A temporary remote transport outage prevented observation
during copying; the user confirmed COMPLETE locally and the recovered filesystem/terminal
route then verified the existing receipt. No copy retry, restart or manual SQLite-file
cleanup occurred. The API remains healthy on b792724; no production switch was made.

The first export and diagnostic are retained. The diagnostic identified a reader contract
error at the observation predicate: the old synthetic fixture and reader incorrectly used
whole-package SHA for each observation. The accepted native parser uses the individual
release's artifact SHA. The corrected reader binds all 43 accepted release boundaries,
hashes, intervals and counts; candidate whole-package and normalized revision hashes
remain separate. All actual acquisition/created fields, NULLs and typed values are retained.
No database field was rewritten to make the old assertion pass. The first helper remains
stopped, and no retry ran before the concrete defect was identified, fixed, tested and reviewed.
 Preserve legitimate Q1 rows: the old reconstruction's
Q1 rehearsal exclusion is historical and cannot be carried into this reconciliation.
Equal normalized import checksums do not prove equal native acquisition metadata.
Use a bounded read-only transaction respecting committed WAL, not immutable access to the
active database. Reconcile only the required native rows before updating a separate qualified
copy; preserve the sealed old proof. Other final deltas still need stopped-state reconciliation.

For Google retirement, replace only the actual uses required by the approved delivery.
Neither the eighteen existing holds nor the #145 cutover require eighteen one-for-one
replacement series. Physical Google deletion, Learning Ledger and PAPER activation retain
their separate owner decisions. The original 34 requirements and eight Data Foundation
DoD points remain unchanged.

## Finance schema-100 rollback compatibility — historical preparation

Corporate-action preparation (2026-12-04) is Git-only. On 2026-12-10 the source proof
was extended from the original PR146 checkpoint to the exact deployed WIKI successor
`f18d827b50a8be0aef952fc2186fe1e520c30309` while retaining the original preparation test.
The API still installs through schema 99, and the WIKI result was verified through Learning API.
The corporate action pilot remains unexecutable; full-volume recovery is unresolved.

On 2026-12-13 the Git-only proof also passed against exact deployed main
`aaca9df06350605a337efbd0e195a501ec668bc7`. The current source plan pins the four
corporate-action files and resolves the accepted prior STANDARD composition, including WIKI
GOOG and cash-dividend settlement. A separate read-only probe verified both healthy current
images and the completed STANDARD receipt chain on BigBrain. The pilot plan stays source-only.
The owner-directed Google retirement
preview verified the known references and reported incomplete broader coverage. Permitted full
backup, isolated restoration and schema rollback evidence on an actual current-baseline copy
are still open.

On 2026-12-15 the existing STANDARD source composer was verified for the isolated
reader drill. It reconstructs the exact rollback and schema-100 candidate archives
from the same reviewed plan, with only the four corporate-action blobs different.
The current production reader remains `3154308fc79fc518708e705031eaeb95a5f28816`.
The Git-only plan is revalidated by the composer. Modified plans and normal latency
release admission of the pilot are rejected. The checks read no live receipts or
volumes and grant no migration execution.

Original Git-only source plan:
`python3 scripts/deploy-standard.py --revision 669696cbc756071f285a9664c3c8411c650e2033 --finance-corporate-actions-plan --source-plan`.
It pins exactly four API blobs on PR146 `8c69b190798609b9daf6ab2e683b46456ad66b9f`,
reuses the compatibility source contract and rejects runtime/execute options before host reads.
The existing receipt validator now recognizes the PR146 compatibility hop, requiring completed
prior receipts, composition/archive/build/base-image identity and unchanged Web. A separate
read-only check of the actual BigBrain PR146 image and completed receipt chain passed on
2026-12-04. The Git-only plan itself reads no runtime state.

There is **no pilot execute path**: disabled acquisition still installs schema 100 at startup.
STANDARD's six-database backup excludes Finance; its API probe uses empty Finance tmpfs, and
`same_data` rejects schema changes. Those checks cannot establish migration/recovery safety.
Before a future checked execute path: separately authorize the restricted EODHD copy scope;
retain a hashed, provider-tagged full pre-migration Finance snapshot in protected inventory;
prove isolated restore, schema/data versions, evidence counts, provenance, checksum and applicable
retention/deletion requirements; then test candidate migration/restart and PR146 reader rollback
against that restored data. Bind authentic PR146 image/receipt proof and current recovery evidence
to the accepted candidate before any separately authorized release. See the
[snapshot contract](../backup-restore/README.md#befintligt-modulunderlag) and
[Finance provenance contract](../../architecture/finance/market-data-memory-and-provenance.md).
No new copy scope, approval mechanism or build/recovery implementation is introduced here.

The STANDARD API-only runner can deploy the compatibility API from the verified WIKI preview
release `d2368654baaf5db0e63055bd8cbafabb8ce9ff31`. It validates the existing WIKI release
receipts and exactly seven API source blobs against the previous composition. The release
keeps the Web image and EODHD settings and uses the existing STANDARD recovery and probes.

Startup still installs through schema 99. The API accepts schema 100 only when the migration
record and affected SQLite definitions match the PR #145 migration. Price acquisition decisions
exclude corporate-action requests. Global spacing and daily budget include requests for both
types of data. Source deletion refuses schema 100, including a deletion preview created
under schema 99.

This API can serve as the image rollback baseline for a subsequent migration. Validate its
deployed revision and the Finance backup and recovery scope before migrating. An image rollback
to the earlier WIKI preview API cannot read schema 100.

## Finance WIKI preview — 2026-12-03

The STANDARD API-only runner pins the four Finance application files from
`a86dddfaaf2445f01debdb73abf16c485d8bf2b6` and verifies the prior image and receipt chain for
PR143 main `aa5d60cdbd66a78274326a7c87a8e29e7c3411d9`. The WIKI transition admits these exact
source blobs. EODHD, scheduler and Web configuration carry forward. The release reuses the
existing Finance schema, pinned image bases, locks, backup, two-start probes, and API-only
image and configuration rollback. The [focused tests](../../../tests/deployment/test_finance_wiki_release.py)
cover invalid provenance, out-of-scope source/configuration edits and API-only rollback.

```sh
python3 scripts/deploy-standard.py --revision ACCEPTED_MAIN_SHA --finance-latency-release --source-plan
python3 scripts/deploy-standard.py --revision ACCEPTED_MAIN_SHA --finance-latency-release
# Execute after the accepted source and existing operational checks pass.
python3 scripts/deploy-standard.py --revision ACCEPTED_MAIN_SHA --finance-latency-release --execute
```

Omit the EODHD opt-in flag to preserve the running configuration. After release, verify API
identity, EODHD cadence and scheduler. Run the authenticated operator-side
`finance-historical-backtest-preview` command and compare feature and result checksums with the
[BigBrain read-only replay](../../architecture/finance/dataset-intake-quarantine.md#bounded-model-free-wiki-replay).

On 2026-12-03, BigBrain's running API and Web matched the PR143 STANDARD receipt chain.
The private 2026-12-01 Finance snapshot matched the receipt's 8,937,517,056 bytes and reopened
read-only. The sample verified the expected research tables and 3,722 WIKI rows. The snapshot
contained EODHD SPY sessions through 2026-10-02. Current full-volume restore remains unverified.

## PR129 / BB-045 — bounded API-only candidate, 2026-11-29

**PR130 failure investigation, 2026-11-29:** the supplied main baseline is
`f5950dbc1989f4fad3111e2d02bb910b0a767887`; the operator reports an attempted deployment
ending in `MANUAL_REVIEW_REQUIRED`. Successful deployment is **not established**.
The local diagnostics correction below is not published or deployed. Publication/merge and
production execution are excluded from this investigation sandbox.
`deploy-standard.py --finance-pr129-release` reconstructs API source from
`873013d2c2f2c0c326acdec7eebd35c87c642ce5` and replaces only
`src/BigBrain.Modules/Finance/HistoricalDataAcquisition.cs` from accepted PR129 merge
`2c4548ff443dfa835b6ed8b0aa38d37dcb0faae5`. The deployed-base and PR129-parent blobs both
equal `706b23162ba36c0850d8c957e65ee5b4fd706eb4`; the replacement is
`ce82e3bcdf09a47e7c8eeda52442f85c13dd9088`. Other intervening Finance changes are excluded.

The mode pins the owner-retrieved API/Web images, revisions, Compose hashes and amd64
platform in `PR129_RUNTIME`. API's inherited container composite label is insufficient:
the existing accepted-prior-composite validator must pass, followed by private build receipt,
Git tree/archive, pinned Dockerfile and SDK/runtime base-digest verification. Web's private
completed receipt must match its running image. Existing Compose reconstruction and effective
configuration checks still apply. Missing or mismatched evidence stops before build; no
label-only fallback or receipt reconstruction is permitted. These private host records have
not been read in the sandbox and remain an operator preflight requirement.

Only API is built, probed, replaced or rolled back. Web remains in the unchanged-service
snapshot. The old SDK/runtime digests are reused, and runtime-version drift is rejected.
The composition receipt and image/container composite labels identify the single-blob source
overlay; the new revision label alone does not claim a full-main build. The existing lock,
journal, backup, isolated two-start probes, configuration/data identity checks and image-only
rollback remain in force. Six-database backup coverage is unchanged; this pure journal-finding
change adds no schema/data migration or Finance-data access to the release tooling.

After review, authorized merge and exact merged-main CI, operator preflight is:
`python3 scripts/deploy-standard.py --revision ACCEPTED_MAIN_SHA --finance-pr129-release`.
Its existing exit 2 means data/backup checks are deferred, not deployment PASS. The authorized
operator execution adds `--execute`; it must pass the deferred checks before switching API.
Default STANDARD and the older ingress mode retain their original restrictions. This mode
does not authorize H2/H5, issue57, provider work, orders or configuration/permission changes.
Focused offline regression coverage is in `tests/deployment/test_finance_pr129_release.py`.

### PR130 failure trace and read-only reconciliation — 2026-11-29

Scope: source investigation, synthetic reproduction, minimal diagnostics and regression tests.
No Docker, production receipts/secrets/data, restart, production mutation, push or merge in
the sandbox. No H2/H5 or issue57 work. Existing runtime/rollback and manual-review guards remain.
The runner is privileged deployment tooling; this local result is not independent candidate
review or authority to install/execute it.

**Reported evidence, not independently re-read here:** candidate API image
`sha256:fd62d9cd6b5a3b9beb66dd42ec717c525dd29270c8cb450aa6221503b798d435` remains healthy;
expected composition is
`sha256:adf89c9151d77ebac3a5dddbf1a6366b906980614fd34880715137d8e62558d4`.
Old image exists; Web is unchanged and healthy. Parent reports verification of saved source
blob, build receipt, composition digest, exact API/Web Compose hashes, HTTP, baseline environment
equality, image Config differing only in Labels, backup digest, `same_data` for all three
recorded checks, timesync and writable layer. Original full container inspect and other-service
snapshot were not found persisted. None of this supplies the missing exception messages.

Reported journal, in order:

```text
PREPARING BUILDING
HELPER_STARTED HELPER_VERIFIED
PROBE_API_ROLLBACK_1 PROBE_API_ROLLBACK_2
PROBE_API_CANDIDATE_1 PROBE_API_CANDIDATE_2
HELPER_STARTED HELPER_VERIFIED
SWITCHING_API
HELPER_STARTED HELPER_VERIFIED
ROLLING_BACK MANUAL_REVIEW_REQUIRED
```

Source deductions assume the complete journal came from the supplied runner revision, with
durable appends succeeding. `SWITCHING_API` records intent, not a successful switch.
The first helper pair belongs to backup; the second to pre-switch data verification.
`ROLLING_BACK` is emitted only after the exception handler's data and other-service checks
succeed. Thus the third pair belongs to that recovery precheck. The primary exception was
neither `Uncertain`, `KeyboardInterrupt` nor `SystemExit`, and `helper_incomplete` was false
when the handler selected recovery. Recovery then raised before recording `ROLLED_BACK`.

| Exact branch family | Synthetic proof / implication |
| --- | --- |
| `switch → stop/current/compose/identify/wait_healthy` fails; recovery prechecks pass; recovery fails | All are possible call sites from phases alone. Candidate health narrows their interpretation but does not identify the exception. |
| `identify_replacement` rejects candidate fingerprint; ID is never registered; recovery `stop` rejects it | Exact sequence reproduced with a healthy candidate, only the original stop, no rollback Compose. A failed Compose followed by failed identification also reproduces it. |
| Identification succeeds; fingerprint or ID changes at health check; recovery `stop` refuses | Both exact sequences reproduced with a healthy candidate. These are injected hypotheses, not observed production drift. |
| Health check fails; recovery stop command fails before stopping candidate | Exact sequence reproduced. Current health does not disprove an earlier HTTP deadline or transient failure. |
| Switch succeeds; post-switch `helper_data` fails **before** `HELPER_STARTED`; recovery check succeeds; recovery stop fails | Exact sequence reproduced via `BackupImageIdentity`. Other pre-start sites include current/volume/image lookup, operator/sources checks, directory creation and intent persistence. |
| Post-switch helper succeeds; final `others()` check fails | Recovery requires a **fourth** helper pair; synthetic trace differs. This ordinary path does not fit the supplied complete journal. |
| Recovery reaches rollback Compose/identification/health, final API/Web health, or post-recovery data check before its helper starts | Phases alone do not exclude these. Synthetic rollback-health failure gives the same sequence but leaves the old image; the reported candidate observation excludes that final state absent later external action. |

`HELPER_VERIFIED` means the helper check completed, not that the deployment passed. The
absence of a fourth helper pair rules out a completed recovery postcheck helper, not all
recovery work. A currently healthy candidate does **not** prove it was never stopped or
restarted; time-bounded lifecycle evidence is needed. Old image availability does not prove
rollback occurred. Image Config/environment/Compose equality cannot prove equality of the
entire container fingerprint (which also includes full HostConfig, mounts and network names).

**Confirmed defect and local fix:** `execute()` previously retained neither the primary nor
recovery exception in the journal and replaced recovery failure with
`RollbackFailedManualReview`. It now attaches operation, fixed exception kind and allowlisted
reason to existing failure phases; `ROLLING_BACK` retains the primary failure and a failed
recovery records both. One sanitized exception context preserves failed-Compose information
when subsequent identification also fails. Unknown messages become a fixed kind; no exception
text, traceback, command arguments/output or environment values are logged. Existing phase
ordering, identity checks, rollback decisions and terminal guards are unchanged.
New runs exclusively save private mode-0600 `runtime-baseline.json`: original IDs/images,
start times/fingerprints and the already captured other-service snapshot. No raw inspect or
environment is added. This supports future unchanged-runtime comparisons; it neither provides
historical missing evidence nor supports reconstructing changed runtime contracts from hashes.
No additional runtime-matching or rollback bug is established by the supplied evidence.

**Bounded operator follow-up, read-only and outside this sandbox:**

1. Preserve the original journal and all existing artifacts unchanged. Verify the executed
   runner revision and capture a separate, sanitized reconciliation record bound to that run
   and the current candidate ID/image. Reuse the parent's checks with their timestamps and
   exact subjects; do not relabel them as checks performed here.
2. Inspect only existing metadata/evidence: candidate ID, image/composite, state, start time,
   restart count, effective runtime fields, Web identity and current other-service identities.
   Compare locally without emitting raw environment or private paths. If available, read the
   retained original container metadata, a contemporaneous original inspect/fingerprint or
   prior service snapshot. Do not recreate a container to fabricate a baseline.
3. Check retained operator stderr and finite daemon lifecycle history for the known API IDs
   over the original run interval (fixed start **and end**, no follow/wait). Missing or expired
   history stays UNKNOWN. This may distinguish identify/health/stop/recreation paths, but
   today's state alone cannot recover the original exception or transient behavior.
4. Compare all available original runtime fingerprint inputs and the original other-service
   identity set. Saved Compose and old image Config can corroborate explicit settings, but
   cannot recreate historical daemon defaults/HostConfig, actual mount mappings or other
   containers' IDs/start times. Without authentic original evidence, complete runtime equality
   and preservation of all other services remain **NOT VERIFIABLE**. Reuse the existing backup
   and data-check evidence; no new helper, database read or production copy is part of these checks.
5. Record present health, proven source delivery and unresolved historical checks separately.
   The healthy candidate can remain in place while these read-only checks are assessed;
   another restart is not needed to gather them. This is **not deployment PASS** or permission
   to clear the guard. Do not append PASS, rewrite/delete the journal, invent a baseline, or
   bypass `PreviousRunNeedsReview`. No reconciliation executor/override is introduced. If
   original evidence remains missing, complete certification under the existing contract is
   unavailable; a later bounded operational decision must explicitly address that gap.

Local verification, 2026-11-29: **168 PASS, 1 SKIP** across the following commands (each with
`BIGBRAIN_STANDARD_SYNTHETIC_DOCKER=0 PYTHONDONTWRITEBYTECODE=1`):

- `python3 -m unittest discover -s tests/deployment -p 'test_finance_pr129_release.py' -q`: 34 PASS.
- `python3 -m unittest discover -s tests/deployment -p 'test_standard_deployment.py' -q`: 121 PASS,
  1 explicit Docker opt-in test SKIP.
- `python3 -m unittest discover -s tests/deployment -p 'test_media_oneoff.py' -q`: 13 PASS.

Coverage includes healthy unverified candidate retention, failed recovery, unknown-message
sanitization, exclusive baseline persistence, no database restore, unchanged Web and blocked
retry. Helpers/probes are simulated around real runner control flow and synthetic SQLite/WAL
data; this is not production or daemon verification. `git diff --check` PASS. Direct
`node scripts/verify-documentation.mjs` was blocked by `spawnSync git EPERM`; the same validator
checks PASS (298 Markdown files, 59 unique backlog IDs) using a temporary copy with only its
Git-listing subprocess replaced by the separately captured output of the exact same
`git ls-files --cached --others --exclude-standard` command. Repository validator unchanged.
Live `git ls-remote` could not verify GitHub main because local SSH configuration permissions
were rejected; local HEAD and cached origin/main equal the supplied baseline. Full CI,
independent candidate review, production reconciliation and deployment are NOT RUN.

<a id="research-overview-release-dependency-20261130"></a>

## Combined research overview — remaining release dependency, 2026-11-30

**Historical system-test planning/source inspection only; no deployment or production metadata/journal read.**
The later [authorized tooling implementation](#research-overview-release-tooling-20261130) supersedes the tooling gaps below, not the historical evidence.
The [system-test attempt](../../architecture/finance/master-roadmap.md#research-overview-system-verification-20261130)
starts at accepted main `9e58143509b328f0dcf9db501144dfdf8cc1cd5c`, tree
`64740d997103563bda070c5c04d32041209bc9e0`, integrating PR134–136. Synthetic native API and component
checks pass; rendered browser testing is environment-blocked. Production release is not established.
The original PR130 trace above remains **MANUAL_REVIEW_REQUIRED**. Its reported healthy candidate,
missing original full runtime/other-service baseline and unknown primary/recovery exceptions are
unchanged historical evidence, not newly verified facts.

**Two concrete dependencies remain beyond browser/manual verification:**

1. **Historical run reconciliation.** Follow the five read-only operator steps above using only
   retained authentic evidence. Preserve journal/artifacts; record current observations separately,
   with exact subject and timestamp. Missing original fingerprint inputs/other-service identities
   cannot be recovered from today's health or reconstructed from image/Compose alone. If still
   absent, complete historical certification remains NOT VERIFIABLE and needs the already stated
   bounded operational decision. `no_pending_run()` accepts only terminal `PASS`, `ROLLED_BACK` or
   `PRE_SWITCH_FAILED`; an unchanged manual-review journal blocks execution with
   `PreviousRunNeedsReview`. There is no reconciliation override in the current runner. No deletion,
   false PASS, alternative state directory or restart is a valid way to clear that dependency.
2. **A release composition that actually contains this overview.** Current
   `--finance-pr129-release` pins the old API source plus exactly one acquisition-file overlay and
   leaves Web unchanged. `pr129_source_contract()` rejects subsequent application changes with
   `PR129UnreviewedSource`. The learning API and new Web panels cannot enter that mode. Normal
   STANDARD's `APP_FILES` does not admit these Finance files, and composite runtimes retain their
   existing provenance checks. Web-only is also insufficient: the learning view needs the new
   `GET /api/v1/modules/finance/research/learning` endpoint. No executable release mode for PR134–136
   was found in the existing procedure; changing the revision argument cannot supply one.

**Ordered plan, with the current executable portion distinguished from pending implementation:**

- Source-only checks can run now in the repository (performed in this task):

  ```sh
  git rev-parse 9e58143509b328f0dcf9db501144dfdf8cc1cd5c^{tree}
  git rev-parse 118076a23a99a9278913094c281033065e945664^{tree}
  git diff --name-only 2c4548ff443dfa835b6ed8b0aa38d37dcb0faae5 9e58143509b328f0dcf9db501144dfdf8cc1cd5c -- src/BigBrain.Api/Finance src/BigBrain.Modules/Finance src/BigBrain.Web
  ```

  Trees match; the diff includes `FinanceEndpoints.cs`, `FinanceLearningOverview.cs`, acquisition
  changes, Web API/types and all three overview panels, outside the PR129 contract. These are
  source checks, not a production preflight or executed runner rejection.
- On a separately authorized operational follow-up, perform the existing bounded read-only
  reconciliation first. Do not invoke deployment/preflight against production in this task.
  A missing historical baseline is an explicit decision dependency, not a request to retry PR130.
- Once the actual runtime composition is known and its historical gap is explicitly addressed,
  prepare the smallest compatible API+Web release through the existing deployment machinery:
  enumerate exact accepted source/blob changes and dependencies, retain verified runtime/build
  provenance and unchanged configuration, and include the learning endpoint with its Web consumer.
  Review any schema/startup consequences against that actual baseline. Do not substitute full main,
  H2/H5 or issue57 delivery for this bounded overview. This release-tooling work is **not implemented
  or authorized for execution by this system-test task**; no new administrator gate is proposed.
- The resulting accepted release contract must name its exact preflight and execution command.
  Current `python3 scripts/deploy-standard.py --revision ACCEPTED_MAIN_SHA --finance-pr129-release`
  remains exclusively the older one-file release; it is **not** a command for this overview.
  There is no honest working `--execute` command to give for the overview until the composition
  dependency is implemented. Preserve existing source/CI/provenance, backup/data identity,
  isolated two-start probes, unchanged-service checks and image-only rollback requirements.
- After separate release authority and successful preflight/deferred checks, execute that reviewed
  command, bind evidence to exact accepted SHA/tree/images, verify runtime and readable research
  routes, then record physical iPhone/PWA acceptance separately. Keep the old PR130 journal intact;
  a later successful release must have its own evidence and cannot rewrite historical failure.

No runner, guard, runtime, image, journal, database, key, grant or permission changed here.

<a id="research-overview-release-tooling-20261130"></a>

## Combined overview — bounded release tooling, 2026-11-30

**Implemented locally; no push, merge, deployment, production metadata/data/secret read or runtime
reconciliation performed.** This owner-authorized milestone supersedes the earlier *unimplemented
composition/override* statements above; their historical system-test results and PR130 uncertainty
remain intact. GitHub read-only commit lookup independently confirms main `9e58143509b328f0dcf9db501144dfdf8cc1cd5c`,
tree `64740d997103563bda070c5c04d32041209bc9e0`. SSH `ls-remote` remains unavailable in this environment.
Current branch is `checkpoint/finance-research-systemtest-20261130`; both original uncommitted documents
are preserved. No new administrative gate or general risk classification is introduced.

### Exact composition and dependencies

[The existing runner](../../../scripts/deploy-standard.py) now has `--finance-overview-release`.
It reconstructs API base `873013d2c2f2c0c326acdec7eebd35c87c642ce5` plus the existing PR129 acquisition
blob `ce82e3bcdf09a47e7c8eeda52442f85c13dd9088`, and the separately deployed Web source
`1e3d203477cc81e8b1e58780dd4a758926469b7d`. These Git inputs are verified locally; their association
with **current runtime** remains conditional on authentic retained receipts and actual metadata.
The runtime contract pins the reported PR130 API image/composition above and the PR108 Web image
already recorded in `PR129_RUNTIME`. A different runtime fails closed; this is one bounded release,
not a generic selective upgrade mechanism.

Only the ten-line learning GET insertion from PR136 is applied to baseline `FinanceEndpoints.cs`,
plus `FinanceLearningOverview.cs` and the 13 changed Web blobs. The other main endpoint change,
H2/H5/security/data-protection/prospective changes, and later acquisition-summary changes do not
enter the composition. Existing PR129 ingestion fix and PR108 meal-planner behavior remain.
The read projection reuses existing learning, finite/recurring/historical, evaluation and SQLite
contracts; no migration, startup registration, scheduler, model or configuration change is added.
All other build-context files are preserved from their respective baselines, verified by a full
synthetic tree comparison. Web bytes equal the accepted overview Web tree.

Exact changes relative to that composite baseline (Git blob IDs; `new` means absent):

| File | Before blob | Release blob |
| --- | --- | --- |
| `src/BigBrain.Api/Finance/FinanceEndpoints.cs` | `8f6ed2bf2fc2b5ac837512859977a86570e70b5c` | `f9ad35f918df754a9a5938ce74964d8253aa95b1` |
| `src/BigBrain.Api/Finance/FinanceLearningOverview.cs` | `new` | `3ac53c2badd5993f5dce14612e918bf171d0db1d` |
| `src/BigBrain.Web/src/api.ts` | `2cc89e1b1478d306e2b02537d6847c9d879f3e92` | `05ec75143f39472166b9f994bc9c409500272e27` |
| `src/BigBrain.Web/src/finance/FinanceAnalysisResults.test.tsx` | `new` | `fd35c6b9f9c0f729b1d2b311e2de8e0f370d5407` |
| `src/BigBrain.Web/src/finance/FinanceAnalysisResults.tsx` | `new` | `a9a31f08262b35fb5223ac73c7cfb73a01fa9b0d` |
| `src/BigBrain.Web/src/finance/FinanceLearning.test.tsx` | `new` | `970f0bdfe2a29ab858a3cc2aeefb20c9809f8216` |
| `src/BigBrain.Web/src/finance/FinanceLearning.tsx` | `new` | `48d7443cbadff365ebc02d1a81124b721280ba1f` |
| `src/BigBrain.Web/src/finance/FinanceObservation.test.tsx` | `1ecdab5f5caf82c8bea02d9306d0a90f93d91b90` | `86e4f632f5c3456ca9ba1ac91e2fe799950a302d` |
| `src/BigBrain.Web/src/finance/FinanceObservation.tsx` | `882ac3625257626ff52c294fb93f7fc92ec4186a` | `5e24e5cb30d0815fbc0b989a5a2ed694b9cb4c64` |
| `src/BigBrain.Web/src/finance/financeLearningFixture.ts` | `new` | `a377efdeb77a98355ac2f81f4bb34eef280b701e` |
| `src/BigBrain.Web/src/finance/financeLearningTypes.ts` | `new` | `9fb8be95e89ddc33eb954f52d4fb53395dc9da53` |
| `src/BigBrain.Web/src/finance/financeResultTypes.ts` | `new` | `16f3ee82790422c5262585e431f9a82110eb47dd` |
| `src/BigBrain.Web/src/finance/useFinanceResultRead.ts` | `new` | `22b68efcb0906302247ab2ee06d4629deb7e8cb7` |
| `src/BigBrain.Web/src/styles/modules.css` | `377397dab90bd378816e3dc820f5e919762442fc` | `33d5a0a0dc785575881867376e923d5e39f828d9` |
| `src/BigBrain.Web/src/types.ts` | `d3fe6bce20daee97518ea5b27cb8c658382bdca0` | `c1e1519a5bab4fd6adf2692fe3102e95851b5cd7` |


Source-only reproduction, executable now without Docker or runtime reads:

```sh
python3 scripts/deploy-standard.py --revision 9e58143509b328f0dcf9db501144dfdf8cc1cd5c \
  --finance-overview-release --source-plan
```

This also enumerates exact unchanged `global.json`, `Directory.Build.props`, `.dockerignore`,
all baseline `.csproj` blobs, API/Web Dockerfiles, Web package/lock and nginx configuration.
**No package, project reference or build-input dependency change.** API SDK/runtime digests must
match the retained, verified original build receipt; they are not guessed from today's tags.
Web reuses the accepted PR108 pins:
`node@sha256:fb4cd12c85ee03686f6af5362a0b0d56d50c58a04632e6c0fb8363f609372293` and
`nginxinc/nginx-unprivileged@sha256:0c79d56aee561a1d81c63f00eee5fb5fe29279560cdc55e91425133104c7fbe6`.
The generated Web recipe preserves PR108's readable-dist/nginx-copy mode fix under a private umask.
Both images carry the new composition digest and accepted tooling-main revision. Runtime configuration,
environment, mounts, networks and unrelated services must match the captured baseline. Existing CI,
source receipts, private backups, schema/data identity, candidate **and rollback** two-start probes
for both roles, serial API→Web switch and image-only rollback remain in force. No database restore.

### Forward reconciliation: separate present evidence, immutable historical failure

`--reconcile-run RUN --accept-historical-gap` performs the normal read-only preflight and current
runtime/source/configuration checks, then exclusively creates a separate mode-0600
`$HOME/.local/state/bigbrain-standard/forward-<uuid>.json` under the existing deployment lock.
This command writes only that operational record and lock/state bookkeeping; it never builds,
backs up, starts, stops or replaces a service. It requires the already existing explicit operational
authority; none is exercised by this coding task.

The record states `decision=FORWARD_ONLY`, `historical.status=NOT_VERIFIABLE`, historical full
runtime baseline/other-service preservation/primary exception/recovery exception all `UNKNOWN`.
It binds the original run ID and SHA-256 of its existing journal/build/receipt/provenance/composition/
archive/Dockerfile/baseline/release/rollback artifacts. The original run directory is never written.
Current timestamped API/Web IDs, images, start times and fingerprints, other-service identities and
independently checked current source provenance are stored **separately**. No field certifies the
historical run, and no PASS is appended or inferred from current health.

A later overview preflight/execution must explicitly supply `--reconciliation FILE`. The guard
rechecks private file ownership/modes, original hashes, exact manual-review run and exact current
baseline/provenance. Missing, malformed, unresolved, stale or mismatched evidence blocks; another
unfinished run still blocks. There is no implicit latest-record selection, alternate state directory,
general bypass or historical success relabeling. Record creation alone grants no deployment authority.
The new release also retains a hash reference to the forward record and gets its own normal journal.

### Operator inputs and concrete next commands (NOT RUN here)

The exact run ID, original interval, original runner SHA and missing exceptions cannot be supplied
from this checkout. Do not invent them. Discover the API's existing run through its filtered Compose
metadata; existing commands below are read-only and disclose no environment values:

```sh
docker --host unix:///var/run/docker.sock ps -aq --no-trunc \
  --filter label=com.docker.compose.project=bigbrain-sprint1 \
  --filter label=com.docker.compose.service=api
docker --host unix:///var/run/docker.sock inspect --format \
  '{{.Id}} {{.Image}} {{.State.Running}} {{.State.Health.Status}} {{.State.StartedAt}} {{.RestartCount}} {{index .Config.Labels "org.opencontainers.image.revision"}} {{index .Config.Labels "org.bigbrain.source.composite"}}' API_ID
# Use the same filter/format for service=web. Inspect the following path locally, not in published output:
docker --host unix:///var/run/docker.sock inspect --format \
  '{{index .Config.Labels "com.docker.compose.project.config_files"}}' API_ID
```

Expected evidence locations are the discovered API `release.json` parent under
`$HOME/.local/state/bigbrain-standard/run-<uuid>/`, the prior source build directory there identified
by `provenance.json.buildReceiptSha256`, and Web's discovered `release.json` parent under
`$HOME/.local/state/bigbrain-web-composite/run-<uuid>/`. Required original artifacts are listed above;
Web requires `candidate.json` and a completed `journal.jsonl`. Keep Compose/baseline artifacts private:
they contain configuration, potentially secrets. Read them only through the existing runner comparisons;
never print raw inspect, environment, Compose, stderr or application logs. No database path or contents
are needed for reconciliation. Existing backup receipt evidence is retained, not recertified by a new read.

To capture **current** fingerprints/other-service identity hashes without printing their inputs, an
operator can reuse the existing methods in the accepted checkout (read-only metadata commands):

```sh
python3 - <<'PY'
import importlib.util, json
from pathlib import Path
spec = importlib.util.spec_from_file_location('d', 'scripts/deploy-standard.py')
d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d)
x = d.Deployment(d.OVERVIEW_SOURCE, {}, None, Path.home()/'.local/state/bigbrain-standard')
originals = {r: x.current(r) for r in d.ROLES}
for role, c in originals.items():
    d.healthy(c); d.http_health(role)
print(json.dumps({'observedAtUtc': d.backup.utc(),
                 'currentOnly': d.runtime_baseline(originals, x.others())}, sort_keys=True))
PY
```

Keep raw IDs privately; publish only needed image/revision/digest/status metadata. For historical
lifecycle corroboration, use `docker --host unix:///var/run/docker.sock events --since START_UTC
--until END_UTC --filter container=ORIGINAL_OR_CANDIDATE_ID --format '{{.TimeNano}} {{.Action}}'`,
with authentic, finite bounds from the original journal and retained operator evidence. No follow,
restart or unbounded logs. Absence of retained history remains UNKNOWN. An authentic original
fingerprint/other-service snapshot, if found, is historical evidence; current snapshots cannot replace it.

After normal acceptance/CI of this tooling and separate operational authority, substitute exact
accepted tooling-main SHA and discovered run/record names:

```sh
# First preflight may correctly stop at PreviousRunNeedsReview.
python3 scripts/deploy-standard.py --revision ACCEPTED_TOOL_MAIN_SHA --finance-overview-release
# Explicit forward decision; current metadata only, original journal remains unchanged.
python3 scripts/deploy-standard.py --revision ACCEPTED_TOOL_MAIN_SHA --finance-overview-release \
  --reconcile-run run-EXACT_EXISTING_UUID --accept-historical-gap
python3 scripts/deploy-standard.py --revision ACCEPTED_TOOL_MAIN_SHA --finance-overview-release \
  --reconciliation "$HOME/.local/state/bigbrain-standard/forward-EXACT_CREATED_UUID.json"
# Only with separate release authority; data/backup/restart checks remain deferred until execution.
python3 scripts/deploy-standard.py --revision ACCEPTED_TOOL_MAIN_SHA --finance-overview-release \
  --reconciliation "$HOME/.local/state/bigbrain-standard/forward-EXACT_CREATED_UUID.json" --execute
```

Default preflight still exits 2 with data/backup/restartability **DEFERRED**, not PASS. A changed image,
configuration or other-service identity invalidates the forward baseline; do not edit the evidence to fit.

### Reproducible browser runner and actual verification

[Standalone launcher](../../../scripts/test-finance-overview-browser.py) stages the exact composition,
uses disposable offline Web dependencies, builds production Web, and runs the
[fixture HTTP/browser journey](../../../tests/browser/finance-overview.mjs). It uses unprivileged
bubblewrap, cleared environment, private filesystem/network namespace, dropped capabilities,
private loopback and existing offline Puppeteer/Chromium. Only source, tools and synthetic fixtures
are mounted. No native production API, account, credential, model, order or external network route.
Unknown HTTP routes, non-GET requests and credential/cookie-bearing requests fail; browser requests
outside its local fixture origin are blocked. No network download or new repository dependency.

```sh
# In a suitable isolated parent environment, point to existing offline package/binary directories:
PYTHONDONTWRITEBYTECODE=1 python3 scripts/test-finance-overview-browser.py \
  --web-node-modules /OFFLINE/web/node_modules \
  --puppeteer-node-modules /OFFLINE/puppeteer/node_modules \
  --browser /OFFLINE/chromium/chrome-headless-shell
```

The offline inputs inspected here were Web's existing staged lockfile installation, Puppeteer
25.16.0 and Playwright's cached Chromium/headless-shell build 1208; Chrome 156.0.8078.47 also exists.
The repository's existing Firefox BiDi loading probe needs a running debugger/app and does not
exercise this semantic journey. The new launcher prints its disposable source/results directory.
It writes actual per-viewport screenshots and `result.json` only if execution reaches those steps;
exit 0 requires the complete journey, exit 2 reports namespace/loopback BLOCKED with browser NOT RUN.
The prepared cases cover 1440×900, 390×844, 320×568; partial/missing/empty coverage; historical A/B and
mismatched identity; exact hypothesis/experiment/evaluation/run; five prospective states; learning
attempts 1/2, negative/insufficient/no-useful evidence, rationale escaping, long IDs, stale/retry/cache
reopen and horizontal overflow, using pointer/keyboard controls. **Prepared cases are not passed tests.**

Actual results, 2026-11-30:

| Check | Result and limit |
| --- | --- |
| Deployment regressions | **180 PASS, 1 SKIP**: overview 12, PR129 34, STANDARD 121 plus one explicit Docker opt-in SKIP, Media 13. Synthetic Docker/helper calls and fixture SQLite; no real daemon. Source-plan, complete source/dependency tree, both image builds with pinned bases, unchanged configuration, API+Web probes, Web-failure rollback preserving post-backup writes, immutable journal/unknown history, missing/invalid/insecure/mismatched/stale/other-pending evidence covered. |
| Exact composed API | **PASS** offline restore and Release build, zero warnings/errors. **189 PASS**, zero errors/failures/skips/not-run, 58.765 s across learning overview/ledger, finite, recurring, historical, autonomous, backtest persistence, robustness, acquisition and EODHD integration classes. Base test tree plus the four PR136 learning/finite/recurring/historical test files; no excluded H2/H5/issue57 tests or functionality substituted. |
| Exact composed Web | **PASS** TypeScript + Vite 8.1.5 production build; assets `index-7_QhBUV7.js`, `index-WnZVIS61.css`. **86 PASS** in the four existing overview/analysis/learning/cache jsdom suites. Initial read-only dependency mount prevented TypeScript cache writes; disposable copies fixed the launcher, without dependency/source changes. |
| New browser harness | **PASS only for fixture parsing and JavaScript syntax**. Actual standalone invocation **BLOCKED**, exit 2 before Web/browser startup: private namespace/loopback unavailable. No browser case, screenshot, real HTTP system request, visibility or overflow assertion executed. No sandbox relaxation. |
| Documentation / scope | **PASS** 298 Markdown files / 61 unique backlog IDs using the unchanged validator checks in a temporary copy with only Git-list acquisition replaced by separately captured identical `git ls-files` output. Direct invocation was **BLOCKED** by `spawnSync git EPERM`. Diff whitespace and all 15 SB1–SB12/PM1–PM3 rows byte-identical to main **PASS**. No product phase, backlog item or owner UX approval closed. |
| Operational evidence | **NOT RUN**: production preflight, current reconciliation, Docker image builds/probes, runtime/data verification, CI for this uncommitted tooling, deployment, iPhone/PWA. |

Deployment test commands (ordinary CI already discovers `tests/deployment/test_*.py`):

```sh
BIGBRAIN_STANDARD_SYNTHETIC_DOCKER=0 PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/deployment -p test_finance_overview_release.py -q
BIGBRAIN_STANDARD_SYNTHETIC_DOCKER=0 PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/deployment -p test_finance_pr129_release.py -q
BIGBRAIN_STANDARD_SYNTHETIC_DOCKER=0 PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/deployment -p test_standard_deployment.py -q
BIGBRAIN_STANDARD_SYNTHETIC_DOCKER=0 PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/deployment -p test_media_oneoff.py -q
```

Native and Web build/tests ran in the existing unprivileged bubblewrap/seccomp harness with
staged composite sources, cleared environment, private temporary filesystem, offline caches,
no host home/data/admin sockets, and denied socket/connect calls. Native HTTP remains in-process
TestServer; the browser fixture server is a separate, still unexecuted layer. The earlier **241**
main-source native tests above remain historical evidence for main, not this composite's test count.

Remaining blockers: actual browser execution in the suitable parent environment, candidate CI,
current operator reconciliation/provenance, real image builds plus deferred backup/schema/two-start
checks, separately authorized release and physical iPhone/PWA acceptance. No claim of whole-product
completion, useful causal learning, issue57 audit or verified independent prospective performance.


<a id="finance-operational-correction-20261201"></a>

## Finance operational correction — accepted PR139, 2026-12-01

The owner reports the overview composite is deployed. This task did not inspect containers,
production data, credentials or runtime configuration. It reconstructs the documented composition
locally and tests a **four-file API delta**. The baseline remains API `873013d2c2f2c0c326acdec7eebd35c87c642ce5`,
PR129 acquisition blob `ce82e3bcdf09a47e7c8eeda52442f85c13dd9088`, the existing learning GET insertion
and `FinanceLearningOverview.cs`; retain all already deployed overview Web bytes.

| API file under `src/BigBrain.Api/Finance/` | Bounded candidate change |
| --- | --- |
| `FinanceBacktestStore.cs` | Full native parsing plus SQL/JSON identity agreement; process-local immutable catalog summaries invalidated by same-connection SQLite `data_version`. Detail reads/writer/checksums are retained. |
| `EodhdFinanceMarketData.cs` | Keep PR129 acquisition fix; add `ix_observations_canonical_read` and indexed canonical observation selection. No table/column or evidence rewrite. |
| `FinanceEodhdAcquisitionCycle.cs` (new) | Existing EODHD Free daily transport, completed-session catch-up, atomic daily reservations/budget, spacing, cancellation and response scope checks. |
| `FinanceProspectiveCadence.cs` | Use that cycle in the existing worker; retain feature/shadow lifecycle. Include the current session-calendar and entitlement predicates. **Keep the deployed scalar invalidated-count projection**, because `shadow.Invalidated` belongs to a later main shadow contract. |

Final formatted blobs verified from accepted main `7da989ddcad0c8a5b95be344439512d6000a642e`
(tree `c1c81603d81a51325b958af3946da968325365f7`). The earlier pre-format
`FinanceBacktestStore.cs` hash `e85428fc89ac3991d66bd53199e6aa28f07f328e` is superseded:

- `FinanceBacktestStore.cs`: `f53d491ed09884c9674a15c8601c79bc2d9a9a18`.
- `EodhdFinanceMarketData.cs`: `34bf0792ddea2d306cf1f20009dfd58770983e6b`.
- `FinanceEodhdAcquisitionCycle.cs`: `dd195c3bfae833e16a4aa3c28c11552937154364`.
- `FinanceProspectiveCadence.cs`: accepted blob `67315d22c3c55e32fd5dde3ca6447165deb0da56`;
  release blob `6ed8705bd5b39bab95d1c5fe4c0c36ca6661bc69` after only the deployed scalar
  projection is retained as specified above.

A local synthetic tree comparison confirms exactly those four source paths change relative to the
overview composition; all Web and other build-context files remain byte-identical. Do not copy all
main or silently pull in newer shadow/security/runtime dependencies to compile this correction.
No `Program.cs`, endpoint, Web, Compose, access-control or deployment-runner change is needed for
the API behavior. The new index is constructed at normal Finance initialization: it consumes disk
and startup time on the actual database; those costs are **not production-verified**. No replacement
of a live database beneath the cache is supported; normal process shutdown/reopen resets it.
[Measurements, correctness limits and focused verification](../../architecture/finance/master-roadmap.md#operational-research-correction--2026-12-01)
are separate from production latency or release acceptance.

The next operational steps are consolidated in the bounded follow-up below. The historical
product measurements above do not establish deployment, account state or production latency.

<a id="finance-operational-release-20261201"></a>

## PR139 API-only release preparation — 2026-12-01

**Later owner report, 2026-12-02:** API-only deployment from accepted main
`bc18db1d192181519d3becfac950efd6f1f7491e` succeeded, deterministic scheduler enabled,
Web unchanged. The preparation-only statements below describe 2026-12-01, not the current
owner-reported deployment. See [targeted operational follow-up](#finance-runtime-follow-up-20261202).

**Implemented locally; NOT deployed or activated.** Owner scope is preparation only: no production
metadata/data/configuration or secrets accessed, no push/merge. GitHub commit lookup confirmed
`main=7da989ddcad0c8a5b95be344439512d6000a642e`; local HEAD/origin/main agree. SSH `ls-remote`
failed on system SSH configuration permissions; no permission/configuration change was attempted.
The branch is `checkpoint/finance-operational-release-20261201`. Accepted product tests and
architecture were not reopened. All 15 SB1–SB12/PM1–PM3 rows remain unchanged.

The existing runner's `--finance-operational-release` reconstructs the exact overview composition,
then applies only the four blobs above. Expected deployed revision is
`6c2bce8f61f7b2ce4e3593a18422a5dc8961c947`. Both actual image IDs must match the **same completed
private overview receipt**, its composition digest, immutable image labels, source archive/tree and
pinned build bases. Runtime IDs/digests are read from that verified receipt during future preflight,
not invented here. Missing, changed or non-PASS evidence stops. The historical PR130 UNKNOWN remains
immutable: only the content-bound forward decision already consumed by that completed overview
release is reused; any other pending run still stops.

Only API is built, probed and replaced. Web stays in the unchanged-other-service snapshot, with its
exact image, container identity, start time and configuration. API entrypoint, privileges, mounts,
networks, ports, password and provider settings remain unchanged. The shared lock, accepted-main/CI
checks, six-database backup, two-start candidate/rollback probes and image-only rollback are reused.
No database restore, new provider/model, order or capital path is introduced. Default mode preserves
all scheduler settings. The optional `--enable-deterministic-scheduler` changes **only** these existing
API settings in the candidate's private manifest:

| Setting | Candidate value |
| --- | --- |
| `Finance__ResearchScheduler__Enabled` | `true` |
| `Finance__ResearchScheduler__RecurringProgramMode` | `false` |
| `Finance__ResearchOperations__MaintenancePaused` | `false` |

Rollback restores the original settings. The receipt records whether activation was requested.
This avoids the ineffective procedure of editing `.env` while recreating a service from an already
resolved private `release.json`. The option is available only in this bounded transition, not as a
standalone configuration editor or a second deployment after PR139 has replaced `6c2bce8`.

### Commands and activation sequence (not executed here)

Source-only reproduction is executable now, without Docker, runtime reads or provider requests:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/deploy-standard.py \
  --revision 7da989ddcad0c8a5b95be344439512d6000a642e \
  --finance-operational-release --enable-deterministic-scheduler --source-plan
```

For the later authorized operator, after this tooling has passed ordinary acceptance/CI and is in
accepted main, run from that clean checkout. `release_revision` is the accepted **tooling** revision;
application inputs remain fixed to the composition above. Choose whether activation belongs in the
same deployment before executing. Omit `--enable-deterministic-scheduler` from both commands to ship
only the API fix. No `--compose` override or reconciliation rewrite is needed.

```sh
release_revision=$(git rev-parse HEAD)
PYTHONDONTWRITEBYTECODE=1 python3 scripts/deploy-standard.py \
  --revision "$release_revision" --finance-operational-release --enable-deterministic-scheduler
PYTHONDONTWRITEBYTECODE=1 python3 scripts/deploy-standard.py \
  --revision "$release_revision" --finance-operational-release --enable-deterministic-scheduler --execute
```

Preflight retains the runner's existing exit **2** with `data inventory/schema/backup DEFERRED`; it is
not a claim of executable readiness. Existing exact-main/CI and runtime/backup checks still apply.
Do not execute the unaccepted working tree or deploy full main to bypass a stopped preflight.

Before opting into activation, use the existing owner/operator account evidence and sanitized
booleans/dates: current **EODHD Free** entitlement, enabled/account-active, token present, expiry and
recovery clock status. No signup, replacement key or provider request is needed for preparation.
The accepted implementation limits this worker to the existing eight instruments, daily EOD,
one-year history, 20 recorded calls/day, 3.1-second spacing and next-UTC-day retry eligibility.
These are repository-recorded account limits, not a fresh provider-terms verification. Other use of
the same account shares its budget. The option does not change EODHD, FRED, Alpaca, observation or
reasoner flags. A disabled/expired provider remains disabled/expired; it must not be silently enabled
by deployment. Recovery, exact session/feature readiness, existing metrics governor and single-flight
checks remain authoritative. Preserved scheduler timing/experiment settings apply (defaults:
02:00 UTC, 60 minutes, two experiments). No finite/LLM recurring mode is enabled.

After an eligible cycle, use authenticated `/api/v1/modules/finance/research/scheduler/status`,
`/research/scheduler/history`, `/research/operations/status`, `/research/autonomous/runs`,
`/backtests` and `/robustness` to verify one completed opportunity, experiment/result IDs/checksums
and no duplicated research effect on later ticks. Check `/cadence/status`, `/observation`, `/features`
and `/api/v1/system/recovery` for all eight target-session dates, matching feature lineage and clock
readiness. Do not manually trigger extra research/acquisition to make counters nonzero. Separate
learning-session counts may remain zero. Retain `RESEARCH / 0 SEK / NONE`.

### Index startup, storage and HTTP limits

The only new SQLite schema object is `ix_observations_canonical_read` on
`observations(instrument_id,session_date,acquired_utc DESC,revision_id DESC)`. Normal API initialization
builds it; it consumes database/WAL/temporary space and startup time. Image rollback retains an
already created index and all subsequent writes; it does not drop the index or restore a database.
The existing runner backs up **six household databases only**; `/finance-data` is excluded, and API
probes use empty temporary Finance storage. Thus neither the backup receipt nor the 60-second
isolated health probe proves index-build time/space or recoverability of the existing Finance DB.
The actual replacement still has its existing 100-second health deadline. No deadline was enlarged,
no arbitrary disk threshold or new acceptance gate was added.

During separately authorized operational verification, record free space on the actual Finance
volume and API temporary filesystem, DB/WAL sizes, startup-to-healthy duration and available space
after initialization. Use the established private operator path; never dump database contents,
resolved Compose, tokens or logs. Actual required index-build space/time and Finance backup/restore
evidence are **not verified by this preparation**. No Finance copying/backup privilege was added.
An observed timeout, insufficient space or unverifiable recovery condition is a concrete release
blocker to report with sanitized evidence; do not extend timeouts or retry blindly. Existing known
failures use image rollback; uncertain outcomes retain `MANUAL_REVIEW_REQUIRED`.

The existing health check does not exercise authenticated Finance reads. After the later restart,
with the UI closed, measure first and repeated catalog/observation requests through native API and
Web proxy. The following operator command keeps the password out of argv, history and output;
it prints only route, request order, status, response size and elapsed time. It does not write data
or invoke research/provider/model endpoints. No invocation was made in this assignment.

```sh
python3 - <<'PYHTTP'
import getpass, time, urllib.error, urllib.request
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RuntimeError('redirect rejected')
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
token = getpass.getpass('Existing Finance password: ')
routes = [('native', 18080), ('proxy', 13000)]
if input('First route [native/proxy]: ').strip() == 'proxy': routes.reverse()
for endpoint in ('backtests', 'observation'):
    for route, port in routes:
        for attempt in (1, 2):
            request = urllib.request.Request(
                f'http://127.0.0.1:{port}/api/v1/modules/finance/{endpoint}',
                headers={'Authorization': 'Bearer ' + token})
            start = time.perf_counter()
            try:
                with opener.open(request, timeout=15) as response:
                    body = response.read()
                    status, size = response.status, len(body)
            except urllib.error.HTTPError as error:
                status, size = error.code, 0
            except (OSError, RuntimeError):
                status, size = 'FAILED', 0
            print(route, endpoint, attempt, status, size, round(time.perf_counter()-start, 3))
PYHTTP
```

The first route's first catalog request is process-cold only if no earlier reader warmed it.
Both routes reach the same API/cache: the second route is already warm, not a second cold result.
Reverse route order on the next otherwise-authorized restart to collect the other cold path.
Do not claim production latency success from synthetic tests or raise the existing 15-second budget.
Check the unchanged iPhone catalog/details panels and password protection after HTTP verification.

<a id="finance-runtime-follow-up-20261202"></a>

### Targeted runtime follow-up — 2026-12-02

**Current candidate, 2026-12-02 — implemented locally; unpublished, not deployed.** The owner
authorized the three bounded corrections on `checkpoint/finance-runtime-latency-20261202`:
durable catalog summaries, exact retention counts outside GET, and one corrected API-only
follow-up from deployed `bc18db1`. Existing diagnostics are retained below as historical
preparation; their requests for further diagnostic loops/config-only machinery are superseded.

Operator evidence supplied for this candidate: PR139 provenance **MATCHED** after comparing
exactly the API SDK/runtime base subset (the overview receipt also contains Web bases).
The diagnostic fix is preserved and covered by an end-to-end synthetic receipt regression.
Microsoft.Data.Sqlite aggregates from the **private inactive PRE-INDEX snapshot**: 1,038 runs,
3,534,664,119 JSON bytes, maximum 11,525,764 bytes; JSON aggregate 46.285 s. Exact counts:
80,274 observations (3.475 s), 1,937,187 feature values (26.570 s), 8,390,282 events (47.600 s),
189,159 equity rows (6.968 s), 52,850 fills (3.341 s); other counts below 0.2 s. The snapshot
predates the canonical index; its old-autoindex scan does **not** show a missing live index.
Catalog plan has a partial temporary sort. Canonical traversal hit its budget, exit 134:
**no completed full traversal**. Native/proxy still timed out at 25 s; scheduler healthy/deferred
`universeIncomplete`, EODHD false. These operator measurements are not independently reread here.

Implementation: additive Finance-owned projection tables/index/triggers; original JSON and all
research history remain untouched. Existing rows enter a durable pending queue; a recovery-gated
background worker fully deserializes and validates each result's SQL/JSON run ID/checksum before
publishing its summary. Native backtest writes publish their summary in the same transaction.
Other/older writers invalidate summaries transactionally; reads cannot return stale or partial
catalogs. Malformed results remain stored and cause a fixed error. Full-result retrieval remains
available and also checks SQL/JSON identity. Catalog GET reads only ordered summaries, without
a process cache or global monitor. Observation retains the existing complete canonical traversal.

Fourteen counters are initialized with snapshot COUNTs outside requests. Transactional insert/
delete deltas reconcile concurrent writes in a short publication transaction, avoiding a writer
lock for the full scan. Readiness is explicit: an uninitialized catalog or count returns **503
Problem Details**, code `finance.readProjection.initializing`, never zero/partial invented data.
SQLite progress cancellation interrupts long scans; interrupted work resumes after restart.
A single largest-result parse is the cancellation granularity within JSON validation. Successful
response contracts, deterministic scheduler, account settings and all SB1–SB12/PM1–PM3 remain.

The follow-up extends the existing runner with `--finance-latency-release`, bound to the completed
`bc18db1` build/receipt/composition and its unchanged Web. It overlays exactly six API files onto
the deployed composition; Program/endpoint changes are bounded hunks, not a full-main deployment.
`--enable-eodhd` changes only normalized `Finance__Eodhd__Enabled=true`, rejects ambiguous aliases,
missing/inactive credentials, expired entitlement and scheduler drift. Existing token, Free account,
expiry, BaseUrl, cadence and scheduler settings are preserved. No config-only release machinery.
Existing locks, exact-main/CI, private receipts, image identity, backup, two-start probes, other-service
checks and image/configuration rollback remain in force; rollback never restores a database.

**Local verification and cost — PASS (2026-12-03):** 11 API persistence tests, 8 latency release tests, 4 diagnostic tests; documentation validation and diff check passed. The final projection implementation on the representative 8.29 GB synthetic fixture completed initialization in 197.1 s, returned HTTP-equivalent 503 while pending and 200 when ready, verified all fourteen counts, cancellation and restart. Fresh-process catalog/observation reads took 73.0/121.5 ms, repeats 28.5/20.9 ms. Full largest result retrieval took 190 ms. These are synthetic reader/serializer measurements, not live transport or production performance. The reproducible synthetic
[projection probe](../../../scripts/diagnostics/finance-runtime-projection-scale.cs) uses the exact
composed API, matching SQL/JSON identities and engine-shaped arrays (not recomputed scientific
checksums). HTTP-equivalent timings include the actual endpoint result serializer to a null response
stream, without network/auth/proxy transport. Process-cold and OS-cache-cold are distinct; no cache
flush, timeout increase or production-speed claim. Raw sanitized output stays in ignored TestResults.

**Prepared commands, only after later publication, accepted merge/main-CI and existing operational
prerequisites.** No execution is authorized by this candidate handoff:

```sh
python3 scripts/deploy-standard.py --revision ACCEPTED_MAIN_SHA --finance-latency-release --enable-eodhd --source-plan
python3 scripts/deploy-standard.py --revision ACCEPTED_MAIN_SHA --finance-latency-release --enable-eodhd
# After the existing backup/recovery and operator preconditions are satisfied:
python3 scripts/deploy-standard.py --revision ACCEPTED_MAIN_SHA --finance-latency-release --enable-eodhd --execute
```

Preflight exit 2 still means deferred data/backup checks, not PASS. The runner's six household
backups and empty-Finance probes do **not** establish a Finance backup/restore or production-scale
initialization proof. Preserve and verify the existing private Finance backup/restore evidence
before execution; do not extend copying privileges. Supplied snapshot aggregates do not prove a
restore. Actual build/image probes, backup checks, EODHD account entitlement, remote main/CI and
production HTTP remain **NOT RUN / operator prerequisites**. No H2/H5/issue57, provider, capital,
orders, Web or unrelated services enter this correction. No production data/credentials accessed.

**Historical diagnostic preparation (superseded by the candidate above):**

**Prepared; production diagnosis/configuration transition BLOCKED on operator evidence.**
Owner reports authenticated status reads at 6–87 ms, native and proxy catalog/observation
timeouts at 25 s, database size 8,937,517,056 bytes and a verified private SQLite backup.
EODHD is disabled, account-active and token-present; scheduler is enabled, recurring mode
false and the 2026-12-01 opportunity deferred as `universeIncomplete`. These are owner
observations, not Codex production measurements. No production DB, payload, token, container
or private release artifact was accessed by Codex. No runtime change, push, merge or deployment.

**Exact source, not full main.** Read-only remote lookup confirmed main and local HEAD
`bc18db1d192181519d3becfac950efd6f1f7491e`, tree `f9011604a2191aad1b901aca5d955597d6eb0828`.
The runner reconstructs API base `873013d`, PR129 acquisition overlay, overview learning GET
and implementation, then the four PR139 blobs/scalar adaptation listed above. Program/DI and
the remaining Finance stores come from that base. API image revision should be `bc18db1`;
unchanged Web keeps revision `6c2bce8` and its overview composition label. The actual immutable
image IDs, composition digest and completed receipt hashes require operator collection below;
neither a main SHA nor the owner report supplies those missing values.

Source facts from that reconstruction:

- `FinanceEndpoints.cs` uses synchronous `GetCatalog()` / `GetSnapshot()` without a request
  cancellation token. A client timeout does not cancel those reads. Both routes share one API
  and singleton `EodhdFinanceBacktestReader` (`Program.cs`). Repeating a timed-out request can
  queue behind its still-running catalog monitor lock.
- `FinanceBacktestStore.cs:ReadBacktestCatalog` selects **every** `result_json`, fully parses
  events/fills/curves, validates SQL/JSON identity, and retains summaries. Its process-local
  monitor covers connection, `data_version` check and the full read. `data_version` changes
  after committed changes **anywhere in the database** on other connections, not just backtest edits. Scheduler operations updates
  and cadence updates use other connections. Warm-hit measurements require no intervening commit.
  The catalog ORDER BY also needs a temporary sort with the source-declared indexes.
- `EodhdFinanceMarketData.cs:Snapshot` enumerates all canonical keys and latest rows, parses
  them, then calls `Retention`: **14 exact table counts**, including backtest events/equity and
  feature/robustness history, on every GET. The canonical index accelerates latest-row selection;
  it does not eliminate the DISTINCT index scan, final sort, materialization or retention counts.
  Disabling the provider does not bypass this read work. The response's 260 chart points per
  instrument do not bound database work.
- Neither source inspection nor total database size attributes the observed 25 s timeouts to
  SQL, parsing, monitor wait, SQLite contention, storage or thread scheduling. Fast status
  responses do not establish which expensive-read phase is slow. No speculative API fix made.

**Synthetic scale evidence.** The [manual probe](../../../scripts/diagnostics/finance-runtime-scale.cs)
was built in Release against the reconstructed API, with the existing friend-assembly name
`BigBrain.Api.Tests`; it calls the actual readers directly, never the API host. Cached offline
restore/build passed with zero warnings/errors. Execution used an empty environment except
PATH and a task-owned `SQLITE_TMPDIR` on workspace disk, no credentials or provider/model clients.
Namespace isolation was unavailable (`bwrap` network setup denied); no isolation claim follows.
Fixtures repeat engine-shaped synthetic results with matching SQL/JSON IDs; they are load fixtures,
not checksum-recomputed scientific evidence. Local disk/OS cache effects are included. These are
reader timings, not production HTTP timings, and database size alone cannot match its distribution.

| Actual reader / synthetic workload | Elapsed | Cumulative managed allocations |
| --- | ---: | ---: |
| Catalog, 512 runs, reader-cold | 4,373.5 ms | 1,833,164,128 bytes |
| Same catalog, warm | 0.108 ms | 856 bytes |
| After changed cadence row on another connection, 512 runs | 3,909.7 ms | 1,828,877,224 bytes |
| Catalog, 4,096 runs, reader-cold | 169,181.7 ms | 14,632,475,336 bytes |
| Same catalog, warm | 0.034 ms | 856 bytes |
| Observation, first after large fixture writes | 56,696.6 ms | 1,617,216 bytes |
| Observation, repeated | 470.0 ms | 1,566,360 bytes |

Final fixture: **8,346,943,488 bytes**, 4,096 runs / 3,593,595,832 result-JSON bytes,
2,080,000 observations / 2,080 canonical keys and 9,248,768 backtest events. Other retention
tables are empty or contain only the initial engine result's children, not a reconstruction
of production. Both readers exceeded 25 s at this larger synthetic scale. Subsequent warm
observation/event counts took 105.6/102.7 ms; the JSON-byte aggregate itself took 29,521.8 ms.
Those later timings do not attribute the first observation's 56.7 s to a particular SQL phase.
No cache eviction, kernel tuning or production performance claim was used.

The recorded 4,096-run follow-up UPDATE repeated the existing cadence value: 0.016 ms was
another cache hit, **not** an invalidation/reload test. The probe label now distinguishes that
same-value update. These allocations are cumulative, not peak resident memory. Two earlier large
fixture preparations failed with SQLite disk-full in the shared `/tmp`; passing measurements use
`SQLITE_TMPDIR` supplied **before process launch** on workspace disk. No product timeout changed.
Aggregate output is retained locally at `TestResults/finance-runtime-latency/scale-3.jsonl`.
Read-only EXPLAIN on that synthetic database with Python SQLite 3.46.1 confirms the catalog's
temporary sort, canonical covering-index scan/latest-row lookup/final sort, and a covering-primary-
index scan for event COUNT. This is separate engine evidence, saved as `plans.json` beside the log;
it does not assert the live engine's plan. Large disposable fixture databases are removed afterward.

**Safe operator collection (not run against production).** From this repository use the
[aggregate diagnostic](../../../scripts/diagnostics/finance-runtime-readonly.py), with the UI
closed and no concurrent manual Finance requests. Existing operator access only; no sudo,
permission changes, new packages, provider calls, DB copying, checkpoint, ANALYZE or restart.
Run provenance first; STOP on mismatch. It checks current PR139 artifacts/images and retained
Web identity; it is evidence collection, not complete release approval or drift verification.
It prints only provenance digests and allowlisted setting booleans. It does not print resolved
Compose, environment, paths, credentials or logs.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/diagnostics/finance-runtime-readonly.py provenance
PYTHONDONTWRITEBYTECODE=1 python3 scripts/diagnostics/finance-runtime-readonly.py snapshot
```

For `snapshot`, enter the **existing verified, inactive, self-contained backup** filename at
the hidden prompt. Do not select the live database or copy a WAL database's main file alone.
The reader refuses WAL/SHM/journal sidecars, uses `mode=ro&immutable=1`, query-only and memory
temporary storage. It returns counts, JSON byte/character totals/max/mean, index metadata,
query plans and first/repeated SQL traversal timings. A 60 s backup-only SQL progress budget and 180 s
total SQL budget stop further work; a slow filesystem call itself may outlast a VM callback.
Python SQLite version is printed: its plan is evidence for that backup/engine, not proof of
the production Microsoft.Data.Sqlite plan. Backup results cannot measure live locks or the
API's JSON parse time, and may predate current writes. Never upload the database.

In two operator terminals, run the finite 26-s kernel sampling command first, then one HTTP
probe. `proc` selects the one running API container's host PID via read-only Docker metadata;
enter `native` and `backtests` for `http`. Do not grant new access if metadata/proc reads fail.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/diagnostics/finance-runtime-readonly.py proc
# In the other terminal, during those samples:
PYTHONDONTWRITEBYTECODE=1 python3 scripts/diagnostics/finance-runtime-readonly.py http
```

`proc` emits aggregate thread states, CPU/runqueue/switch counters, kernel wait categories and
process-owned file-lock/blocked-lock counts. Compare counters over the sample interval; thread
turnover can reduce totals. It does not attach a tracer or reveal stacks, process arguments,
thread names or file identities. A futex wait does not identify the catalog monitor; zero file
locks does not exclude transient SQLite waits or OFD locks. Managed monitor duration and .NET
thread-pool queue timing remain **unmeasured**, not zero.

`http` sends exactly one authenticated GET with a 25 s wall budget, rejects redirects/proxies,
discards the body and prints status, bytes, time-to-headers and elapsed time. After a successful
first request only, repeat for a potential warm read; then select proxy, and similarly observation.
Stop on timeout/non-200, retain the paired samples, and do not start a second request against
possibly unfinished synchronous work. The owner has already established both paths time out;
one paired trace is sufficient initially. No retry loop or longer timeout. Label the first read
**first observed/cache state unknown** unless an independently authorized restart and absence of
prior reads prove process-cold. No restart/cache flush is authorized here. Even a repeat can miss
after a commit; native and proxy do not have separate caches. Return only these sanitized outputs.

**Smallest configuration transition, prepared but not executable yet.** The supported application
setting is `Finance__Eodhd__Enabled=true` in the API's effective private release manifest. Preserve
the existing token, active-account and expiry values, BaseUrl, all cadence/scheduler timings and
limits. Require existing account evidence to cover EODHD Free acquisition now; a local true flag
is not an account-entitlement check and an expired date must not be erased. Preserve scheduler
enabled=true, recurring=false, maintenance-paused=false; do not re-enable finite/LLM programs.
No new key, provider, rights, model, capital, orders, H2/H5 or issue57 scope. All SB1–SB12/PM1–PM3
requirements and accepted retention/use rights remain unchanged.

This setting is bound once at startup. Editing `.env` does not update the already-resolved
`release.json`; changing a file without recreating API does not reload its singleton options.
Enabling it also activates already-registered feature (12 s), reference-backtest (18 s) and
robustness (24 s) startup workers, in addition to cadence after recovery. It is not a polling-only
switch. Do not claim current latency is resolved or promise an immediate successful scheduler
run: recovery, exact eight-instrument session coverage, feature lineage, governor and single-flight
remain gates. Cadence retains eight symbols, prior-year daily EOD, 20 recorded calls/day,
3.1-s spacing and next-UTC-day retry eligibility; other use of the account still shares its limits.

The current `--finance-operational-release` accepts the completed **6c2bce8 overview** as its
starting state and validates that receipt; it cannot rerun from deployed `bc18db1`. There is
**no supported post-PR139 config-only mode in this revision**. Do not edit the previous receipt,
relax its baseline, use full-main deployment or manually recreate from an unverified manifest.
The bounded follow-up mechanism to prepare after receipt collection is a single-use **API
configuration-only transition**: bind the completed `bc18db1` receipt/composition and exact images,
clone its private resolved manifest into a new release record, change only that one normalized
setting, and reuse the exact API image (no build/pull). Preserve both image/source labels; record
configuration provenance separately. Reject duplicate setting aliases/drift, preserve all other
settings/access/mounts/networks, snapshot Web/other-service identity, retain existing backup,
restart/rollback probes and lock/check controls. Recreate only API; rollback restores the original
API configuration/image while retaining data written since activation. No old receipt rewrite,
database restore or new privilege. This needs a bounded runner extension and focused synthetic
tests, including configuration verification/rollback when the image ID is unchanged: existing
`wait_healthy` activation checks distinguish candidate from rollback by image inequality, which
does not identify a configuration-only transition. No such execution flag is claimed or
implemented by these diagnostic instructions.

**Decision point:** collect aggregates/current provenance first. If they do not isolate the slow
phase, report that limit; any additional application timing instrumentation needs a separately
bounded candidate. Do not substitute another synthetic-only diagnosis or widen deployment scope.

Verification: **PASS** exact-composite Release build, completed larger-scale reader probe,
four focused synthetic diagnostic tests (aggregate secrecy/read-only backup, sidecar rejection,
bounded/no-redirect HTTP and finite kernel sampling), documentation checks and whitespace.
Direct documentation validation initially passed; final direct invocation was blocked by
`spawnSync git EPERM`. The final check uses an unchanged validator in a temporary copy with only
Git file-list acquisition replaced by separately captured output of the identical Git command.
Production provenance/metrics, account expiry/evidence and configuration-only runner execution:
**PENDING / NOT RUN**. Web, access code, all 15 SB/PM requirements and deployment runner unchanged.

### Preparation evidence and remaining work

**193 PASS, 1 SKIP**: 13 new operational tests, 12 overview, 34 PR129, 121 STANDARD plus its
existing explicit Docker opt-in skip, and 13 Media. Synthetic receipts/SQLite and mocked Docker only.
Coverage includes exact full-tree composition, final main blobs/scalar adaptation, receipt/image/base
binding, historical forward evidence, API-only build/switch/probes, password/settings preservation,
activation rollback, startup deadline failure, post-backup writes, service drift and uncertain outcomes.

```sh
for suite in finance_operational_release finance_overview_release finance_pr129_release standard_deployment media_oneoff; do
  BIGBRAIN_STANDARD_SYNTHETIC_DOCKER=0 PYTHONDONTWRITEBYTECODE=1 \
    python3 -m unittest discover -s tests/deployment -p "test_${suite}.py" -q || break
done
```

Source-plan and all 15 unchanged SB/PM rows **PASS**; `git diff --check` **PASS**. Documentation:
**PASS**, 298 Markdown files/62 unique backlog IDs, using unchanged validator checks with only Git
file-list acquisition supplied from the identical separately run command in a temporary copy.
Direct validator invocation was **BLOCKED** by `spawnSync git EPERM`. No repository validator change.
Product tests were not repeated. Runtime preflight, actual receipts/images, CI for this local tooling,
index resource measurements, authenticated cold/warm HTTP, scheduler progress and iPhone acceptance
are **NOT RUN**. No current-runtime defect or account state is inferred. Concrete limits: unpublished
tooling, this environment's SSH failure, and the runner's excluded Finance backup/real-data index
probe scope. Operator evidence is needed for those operational claims; no new gate is added.

## H2/H5 release contract — review preparation 2026-11-28

**REVIEW CHECKPOINT / RISK 3 / CUTOVER STOP / NOT RUNTIME QUALIFIED.**
The owner authorized bounded repository preparation after PR126 and requested deployment;
this assignment expressly excludes execution and merge. Dedicated checkpoint:
`checkpoint/finance-isolation-release-20261128`. DoD: source-backed minimum contract,
exact bindings, ordered cutover/rollback with fail-closed gates, synthetic positive/negative
controls, canonical reconciliation and scoped checks, review publication if permitted.
Waterfall: requirements → source/dependency mapping → contract → synthetic verification.
No new service, installer, grant, policy exception or general release platform is proposed.

### Accepted source and existing mechanisms

[PR126](https://github.com/T-bear/BigBrain/pull/126) merged candidate
`85277246888c2416d6d81781182c53ee46bf2b93` into accepted main
`7e3f2e7b6e0eaee859d4f222e63552250a1368fa`; both have tree
`ac066f0b353c9b7420b8c3521e1afec02444bf61`.
GitHub readback on 2026-11-28 confirms that main and
[merge CI 46161852212](https://github.com/T-bear/BigBrain/actions/runs/46161852212)
SUCCESS: backend, frontend, documentation, secrets and Finance RESEARCH synthetic isolation
succeeded; the non-required TEST candidate package was **SKIPPED**, not successful.
This supersedes earlier publication-blocked statements for PR126 only. It proves neither
an installed image nor host qualification. [Qualification history and evidence limits](../runbooks/finance-research-isolation-qualification.md)
remain intact; local CI is not independent prospective time evidence under ADR 0029.

| Existing source | Verified behavior and compatibility decision |
| --- | --- |
| [STANDARD](../../../scripts/deploy-standard.py): `git_guard`, `release_config`, `runtime_matches` | Source allowlist excludes this Finance change. Release snapshots preserve existing external network identities and mounts; runtime fingerprint rejects network/mount/config drift. **Not compatible with H2/H5 cutover.** |
| Same runner, `--finance-ingress-release` | Pins `38698f3377327dfe8c18ae29ef720935faf24b23`, exact prior API/Web revisions and source/build inputs. PR126 changes `FinanceDataProtection.cs` relative to that pin. `FinanceIngressSourceChanged` is a mandatory stop, not a switch to update. Media modes and Web-only release do not authorize this change. |
| [Offline candidate renderer](../../../scripts/finance-isolation-candidate.py): `render` | Complete normalized model, API removed from Media; seven exact IPv4 adapter destinations; archive bind read-only; ordered dual-family rules plus first-jump requirements. Emits `REVIEW_ONLY_NOT_INSTALLED` and blocked release. It does not discover topology, install rules, create networks or prove effective mounts. |
| [Host publisher](../../../scripts/finance-archive-publish.py) and [reader](../../../src/BigBrain.Api/Finance/FinanceDataProtection.cs) | Existing WIKI export plus separately trusted manifest digest, exact-byte/no-replace publication, protected reader, private scratch. Neither provisions host custody nor protects old copies still reachable through writable storage. |
| [Archived gateway](../runbooks/approved-operations.md#fryst-och-arkiverat-skollunchspår--2026-11-01), ADR 0001/0003 | Old gateway/worker execution remains frozen; Sentinel v1 is read-only. API/Web/Brain cannot become installers. Existing operator rights are not evidence of permission to bypass these boundaries. |

**Executor UNKNOWN / STOP.** No compatible accepted installation mechanism was established.
This contract defines conditions for a later reviewed, bounded operator operation; it does
not authorize direct Compose/firewall commands or extend STANDARD. A concrete executor and
its authority must be independently reviewed before any host mutation. If it requires a
new Sentinel capability or contradicts an accepted invariant, record the exact conflict
and stop for the applicable architecture decision; no implementation workaround.

**Shared-network blocker:** `render` replaces the top-level `default` network definition,
while Web/Sentinel still reference it. An unchanged service dictionary does not preserve
its effective network. Current network IDs/IPAM/bridge/membership are **UNKNOWN** here.
Before approval, demonstrate how the exact plan preserves Sentinel's existing container,
network identity, addresses, transport and access without reconnect/recreate or altered
policy. If a new network would require a Sentinel change, this candidate cannot execute
within scope. Do not apply the full model with an all-services operation. Multiple Media
bridges, non-default adapter URLs, IPv6-dependent Media flows or extra ingress paths also
require a separately reviewed compatible plan; the renderer supports only one Media bridge.

### Required binding and evidence gates

One private release record binds all inputs below, with observation time, collector role,
verification result and evidence reference. Public summaries contain sanitized labels,
counts and results only; no private addresses, paths, identities, environment values or
credentials. Raw configuration stays in existing protected operator custody. Hashes prove
binding, not truth, source rights or authorization. **UNKNOWN, missing, stale after a relevant
change, contradictory, FAIL or required SKIP means STOP**; no default, waiver or automatic retry.

| Gate | Required exact evidence before its dependent step | Current evidence |
| --- | --- | --- |
| G0 source/authority | Accepted source SHA/tree above; reviewed contract/executor SHA/tree, candidate diff and independent risk-3 review; exact relevant CI; bounded operator mandate and window, affected resources, abort owner and recovery access. Recheck main/diff if acceptance moves. | Source/merge CI verified. Contract review, executor and operational mandate **PENDING/UNKNOWN**; this turn excludes execution. |
| G1 image/config | For each candidate and rollback API/Web: immutable local image ID and available digest, platform, build source/tree/archive hash, Dockerfile/build-input/base-image digests, build receipt, runtime UID/entrypoint and configuration. Verify compiled source including protected-reader repair; no inherited OCI label, movable tag or mixed Finance source accepted alone. Bind exact baseline Compose inputs/overrides and per-service effective config hashes, plan bytes/hash, renderer blob SHA, full output/rules/jump-order hashes, archive identity and receipt hashes. Sanitized model alone cannot bind actual secrets/config. Require an allowlisted delta and exact private equality for everything else. | Installed identities, builds and config **UNKNOWN**. No image build or credential read here. |
| G2 effective topology/access | Dated inventory of all running/stopped relevant containers, privileges, capabilities/devices/namespaces, mounts/parents/aliases, UID mappings and network IDs/memberships. Complete IPv4/IPv6 subnets, bridges, reserved adapter addresses/ports, DNS, host aliases, loopback/LAN/published endpoints, DNAT/userland proxies, external/reverse/Tailscale/subnet routes and proxies. Verify Docker firewall backend, bridge netfilter, both families' effective hook ordering before existing accepts, and address reservation/drift behavior. Include owner access, API→Sentinel and all legitimate Media dependencies. | Earlier H1/nonprivilege observations are scoped owner evidence only. Effective current topology/rules/proxy coverage **UNKNOWN**; H2 unqualified. |
| G3 data/rollback | Current schema/data compatibility across old/new images and all intervening code, verified important-database coverage, actual backup receipts and a successful isolated restore from a real backup. Preserve hashes, provider/revision/lineage/counts and evidence of usable restored stores. Include API-hosted household data and Finance; STANDARD's six-database backup excludes Finance. Daily-backup evidence remains separately required by the [backup gate](../backup-restore/README.md#nivå-2-grind--evidens-och-återstående-verifiering); no synthetic substitute. Prove both images restart safely with isolated authorized copies and no providers. | Coverage, current schema compatibility, daily operation and applicable real restore **UNKNOWN**. Old WIKI checks are not full Finance recovery evidence. |
| G4 archive custody | Inventory every existing backup class/copy, including partial files, container layers, old Finance backup paths and BB-132K. Provider read/copy/use/restore/retention rights must be explicit. Verify publisher-only host custody (0700 directory, 0400 files), mapped reader UID readability through a read-only mount, parent ownership/ACLs, no writable alias/ancestor/volume backing or indirect delete API/credential. Confirm no compromised container can unlink, rename, overwrite or chmod any backup. Pre-provisioning method/authority must be reviewed separately. | Effective custody and disposition **UNKNOWN**. Adding a protected WIKI copy does not satisfy H5 for accessible existing copies. Preserve originals; unresolved writable old backups mean H5 STOP. |
| G5 remaining qualification | H3 authoritative credential-capability/custody metadata and H4 effective access-policy/necessity evidence from the owner, as specified in the [qualification runbook](../runbooks/finance-research-isolation-qualification.md#h3h4--exact-owner-provided-metadata). All five host conditions, CI guarantees and owner STATUS note are needed for risk 2. | H3/H4 **PENDING owner evidence**. Neither release nor these fixtures imply risk-2 admission. |

### Ordered cutover contract — conditional, not executable authorization

1. **Before preparation:** satisfy G0; resolve the executor/shared-network blockers and freeze
   the exact resource list. A future operator may affect only the approved API/Web instances,
   bounded network/rule objects and separately authorized archive resources. No grants,
   providers, schema changes, general Docker/root access or gateway/Sentinel edits follow.
   Record existing out-of-band recovery access; the owner must retain service/control access
   throughout the planned stages. An untested recovery path blocks the window.
2. **Before any switch:** complete G1–G4 and record G5's independent status. Verify retained
   old images/config/networks, restore evidence and a reviewed reverse plan for every mutation.
   Resolve older backup custody without moving/deleting/overwriting originals under this
   contract. If preservation and H5 cannot both be met, STOP for separately scoped disposition.
   Stage only isolated, rights-approved artifacts. No production restore, migration or research
   startup is allowed. Unknown startup effects of the source delta stop the release.
3. **Before removing a network attachment:** approved operator prepares only named new
   resources and denial rules, with exact before/after snapshots and a durable phase receipt.
   Verify first jumps into `BBF_PRE` in raw PREROUTING, `BBF_INPUT` in filter INPUT and
   `BBF_FORWARD` in filter DOCKER-USER for both families, before pre-existing accepts;
   preserve unrelated rules. The plan must cover the transition while old and new identities
   coexist. The renderer alone does not supply that transition plan. Unknown chain collisions,
   conntrack/DNAT behavior, crash recovery or rule persistence after Docker/host restart STOP.
4. **Before replacement:** verify denials and retained owner/Media access under the approved
   test scope below. Bind the pre-existing protected archive read-only; prove mapped reader
   access and inability to write using disposable canaries, never real backup deletion.
   Only then may the reviewed executor switch the exact API/Web resources in its approved
   dependency order. Sentinel and other services remain unchanged. Do not attach the new API
   to Media as a temporary availability fix. Never merge Compose lists that retain it.
5. **After replacement, before release PASS:** verify actual image/config/mount/network IDs
   against G1, health, full positive/negative matrix and data/custody continuity. Repeat after
   the bounded restart only if separately authorized in the operational plan. Address drift,
   unexpected service changes, loss of required access or any missing result trigger the
   rollback decision below. No PASS from HTTP health alone. Preserve old resources/copies.
6. **Close:** record exact phase/results, residual UNKNOWNs and whether cutover or rollback
   occurred. H2/H5 receive only the scope actually proven. H3/H4 and owner risk-2 acceptance
   remain separate; no runtime qualification or owner acceptance is recorded by this preparation.

### Positive and negative acceptance matrix

These are requirements for separately authorized operator evidence, **NOT RUN** here.
Network denial must be demonstrated as an enforced routing/firewall denial, not a 401,
wrong credential, dead service, timeout of unknown cause or synthetic rule verdict alone.
Use controls proving the intended destination is healthy and that the test originated
under the actual Media/container principal; publish only sanitized results.

| Positive control that must remain usable | Required negative control |
| --- | --- |
| Owner→Web→API, existing authenticated Finance access, API→Sentinel read-only metrics; baseline Media peer flows and needed external downloads/DNS. | Every Media principal→API/backend, Web `/api/` and `/health`, host published aliases/ports, reverse/external proxies, DNAT/userland proxy and IPv6 routes denied. Cover every inventoried path; unenumerated paths STOP. |
| API→Jellyfin 8096, Sonarr 8989, Radarr 7878, Prowlarr 9696, Audiobookshelf 80, Librarr 5050, qBittorrent 8080; actual approved read-only feature probes including playback/poster paths. Matching established replies work. | Media-initiated NEW/ESTABLISHED-original, wrong source/destination/port/conntrack original tuple, spoofed source and non-API backend→Media exceptions denied. No order/download creation, provider request or user-data mutation as a test. |
| Protected reader verifies trusted manifest/payload; scratch restore/corruption detection rejects corruption and leaves original bytes/modes unchanged. Existing services retain data access. | Under each relevant container principal, attempts to create/overwrite/unlink/rename/chmod disposable archive canaries denied, including parent/alias and indirect interfaces. Tests use exact equivalent custody/mounts; mocked permissions or host-operator EACCES are insufficient. Existing/partial publication cannot be replaced, wrong hash/rights/links rejected. |

### Ordered rollback and interruption gates

1. On a failed gate, stop progression and record the last confirmed phase. Before any mutation,
   leave the baseline running. After an uncertain mutation, **MANUAL_REVIEW_REQUIRED**: do not
   replay commands or assume the old state. Reconcile exact resource IDs and durable receipts.
2. Preserve every original/partial/completed backup, image and receipt. Verify the approved
   recovery identity still has access; establish that the failed candidate is the exact owned
   replacement before stopping it. Unknown IDs, data/schema drift, OOM/uncertain exit or loss
   of access block automatic recovery. There is no automatic database restore or chmod.
3. Restore service access using retained exact baseline images/config/mounts only if G3 proves
   compatibility and the reviewed reverse sequence preserves current custody and denials.
   The old API's Media attachment cannot be silently restored as an isolation exception.
   If protected rollback cannot both restore required service access and preserve the boundary,
   STOP for operator/owner disposition; do not claim safe rollback. This feasibility must be
   demonstrated before cutover, while rollback resources are still intact.
4. Verify original image/config identities, health, owner/Media/Sentinel access, data integrity
   and backup readability/protection. Only then consider removal of precisely this attempt's
   unused rule/network objects, with explicit authorization and proof no dependency remains.
   Never flush firewall tables, prune volumes/images, remove archive files or use all-services
   teardown. Required denials remain; unrelated policy and frozen resources stay unchanged.
5. Record rollback result and H2/H5 status honestly. Restoring availability alone is not isolation
   qualification. An incomplete reverse plan, unverified restored state or any unknown authority
   remains STOP. No automatic retry; at most two bounded repairs of demonstrated failures in
   this preparation assignment, with no runtime repair authority.

Synthetic/check results are maintained in the
[qualification runbook](../runbooks/finance-research-isolation-qualification.md#release-contract-preparation--2026-11-28).

## BigBrain #101 – stöd för dubbla tidigare privata releaser (kandidat 2026-11-18)

Den generella STANDARD API+Web-runnern har en avgränsad kompatibilitetskorrigering
för när API kör ett godkänt privat STANDARD-releaserecept medan Web kör ett separat
godkänt privat Web-composite-recept. Båda måste ha verifierad sökväg, ägare och
filrättigheter, oförändrade tjänstdefinitioner, överensstämmande Docker Compose
config-hashar och samma existerande nätverksidentitet. API:s volymer och Media-nät
bevaras. Inga godtyckliga releasefiler, nya nätverk eller inlästa hemligheter
accepteras som bevis enbart utifrån filnamn.

För den exakta tidigare API-composite som är känd från driften krävs dessutom
privat STANDARD-kvittens med korrekt API-image/revision och journalens avslutande
PASS. En annan composite, utebliven kvittens, oväntad filändring eller oklart
nätverk ska fortfarande blockera. Endast Nginx-cachekatalogernas observerade
metadataändringar i `/var` och `/var/cache` tillåts som extra rollback-lagerposter;
nya/raderade föräldrakataloger och andra filer nekas.

**Status:** kodkandidat och syntetiska regressionstester. Inte produktion. Den
ordinarie deploymenten får användas först efter accepterad main, fullständig
relevant CI och obligatorisk nivå-3-granskning av exakt kandidat. Ingen direkt
`docker compose up`-genväg och ingen datamigrering ingår.

## Finance EODHD Free

EODHD is disabled by default. The named `finance-market-data` volume is mounted only into
API at `/finance-data`; it is not part of backup automation. Configure secrets and lifecycle
through `FINANCE__EODHD__APITOKEN`, `FINANCE__EODHD__ENABLED`,
`FINANCE__EODHD__ACCOUNTACTIVE` and, only after verified termination,
`FINANCE__EODHD__ENTITLEMENTENDSATUTC`. Never render resolved Compose configuration when a
token is present. Use the [retention/deletion runbook](../runbooks/finance-eodhd-retention-deletion.md)
for enablement, expiry and destructive maintenance.

BB-078 deployed the enabled read-only path on 2026-08-11. The persistent volume contains
real EODHD Free memory and must be preserved on recreation. Use the runbook's sanitized
runtime-evidence command to verify counts/replay without printing the token or raw payloads.

Grundstruktur. Ingen ny normativ deploymentprocedur införs i denna fas.

## Ägarbeslut om riskpolicyns ikraftträdande – 2026-10-27

Produktägaren har den **27 oktober 2026 uttryckligen beslutat att aktivera** den redan accepterade
riskbaserade delegeringsmodellen. Detta registrerar ett fattat beslut, inte ett nytt policyförslag.
Auktoritativ policyrevision är **`cb7d1e70bc28cc3c4db4c15aa872f426f82d09f8`**;
[AGENTS avsnitt 3, 7 och 8 vid denna revision](https://github.com/T-bear/BigBrain/blob/cb7d1e70bc28cc3c4db4c15aa872f426f82d09f8/AGENTS.md)
styr nivåer, granskning och delegering. Policyn accepterades ursprungligen via
[PR #6](https://github.com/T-bear/BigBrain/pull/6), kandidat
`0ba2845226a016d9ab73bd445981ee0309001e12`; AGENTS och TESTING är oförändrade mellan kandidaten
och angiven policyrevision.

**Ikraftträdandevillkor:** beslutet får tillämpas först när denna beslutsdokumentation har mergats
till main och relevant main-CI för just den mergecommiten är godkänd. Verifiera publicerad merge-SHA
och workflowens motsvarande `head_sha`; `backend`, `frontend`, `documentation` och `secrets` ska
alla vara `completed/success`. Publicering, PR-CI eller tidigare main-CI uppfyller inte detta villkor.
När båda villkoren är uppfyllda gäller beslutet utan ett nytt allmänt policybeslut. GitHub-merge
och CI-kvitton fastställer den faktiska ikraftträdandetidpunkten; denna checkpoint påstår inte
att merge eller ikraftträdande redan har skett.

Beslutet gäller **endast nya, uttryckligen auktoriserade uppdrag från denna tidpunkt**, inom deras
godkända scope och riskram. Ingen retroaktiv eller generell auktorisering av äldre uppdrag följer.
Tidigare giltiga driftbeslut behåller sin ursprungliga omfattning men får ingen utökad delegering.

- Nivå 1: autonom teknisk leverans inom godkänt scope och befintliga kontroller.
- Nivå 2: autonom leverans med relevanta kontroller; [backupgrinden](../backup-restore/README.md#nivå-2-grind--evidens-och-återstående-verifiering)
  för autonoma databasdeploymenter förblir **BLOCKED**. Separat granskning krävs tills faktisk
  daglig backup och ett lyckat isolerat återställningsprov från verklig backup har verifierats.
- Nivå 3: autonom merge/deployment inom på förhand godkänt uppdrag och riskram först efter
  godkänd faktisk oberoende granskning av exakt kandidat-SHA/tree mot rätt main-baslinje.
  Inget nytt rutinmässigt ägargodkännande av varje SHA/deployment krävs inom denna ram.

Finance och hela BB-158 förblir [frysta](../freezes.md). Utökad ekonomisk risk, nya kostnader,
mandatutökning, hävning av frysningar och andra reserverade beslut kräver separat ägarbeslut.
Gateway, admin-ACL, root-approvals, säkerhetsgränser, leverantörsvillkor och användardata lämnas
oförändrade; ingen produktionsåtgärd följer av registreringen. P1-reglerna, två ordinarie reviewvarv,
högst två avgränsade reparationsförsök, verifierat säker rollback eller bevarat tillstånd vid hinder,
resursram och sekretess gäller enligt policyn. Obligatorisk iPhone/PWA-acceptans förblir ägarens
separata manuella acceptans och ersätts inte av CI eller teknisk leverans.

**Övergångsregel för denna aktiverings-PR:** befintligt krav på uttryckligt ägargodkännande av
exakt kandidat-SHA gäller. Aktiveringsbeslutet är inte ett förhandsgodkännande av en okänd kandidat.
[Ruleset 25987490](https://github.com/T-bear/BigBrain/rules/25987490) verifierades aktivt 2026-10-27:
PR, uppdaterad main och de fyra CI-kontrollerna krävs; force-push och deletion skyddas, inga
bypass-aktörer finns. GitHub kräver noll numeriska review approvals, vilket inte ersätter policyns
krav på faktisk oberoende granskning där den gäller. Reglerna ändras inte och ska kontrolleras
vid merge. Repositoryts förbud mot squash/rebase gäller även om rulesetet tekniskt tillåter dem.

## Uppföljning av riskpolicyn

Tidigare checkpointstatus och verifieringshistorik bevaras i
[dokumentet före beslutsregistreringen](https://github.com/T-bear/BigBrain/blob/cb7d1e70bc28cc3c4db4c15aa872f426f82d09f8/docs/operations/deployment/README.md#uppföljning-av-riskpolicyn).
Historiska formuleringar om ännu ej fattat policybeslut eller väntande granskning är inte aktuella
stoppvillkor; det daterade ägarbeslutet och dess ikraftträdandevillkor ovan gäller.

Efter uppfyllda ikraftträdandevillkor ovan, inte enbart dokumentationsmerge,
registreras de fem första verkliga deploymenterna här, med länkar till befintliga driftkvitton.
Ingen ny rapportserie eller mätinfrastruktur behövs. För varje leverans anges revision/run-ID,
risknivå, datum, utfall, antal extra ägaringrepp och deras orsak, blockerade försök samt rollbacks.
Extra ägaringrepp är begärd ytterligare manuell ägaråtgärd efter det ursprungliga auktoriserade
uppdraget, inklusive upprepade beslut och nödvändiga operatörsåtgärder om ägaren utför dem.
Obligatorisk iPhone/PWA-acceptans redovisas separat. Administratörsåtgärd utförd av annan person
redovisas som sådan, inte som ett ägaringrepp. Antalet får inte döljas genom omklassificering.

Mål: högst två extra ägaringrepp totalt för fem deploymenter. Notera blockerade leveransförsök
även om deployment ännu inte genomförts; de får inte försvinna ur mätningen. Ett stopp före
containerbyte är ingen deployment och fyller inte en av de fem platserna. En verklig deployment
med rollback räknas och markeras som sådan. Mätmålet kringgår inga bindande kontroller.

Uppföljning 2026-10-30: **2/5 verkliga deploymenter** efter ikraftträdandet,
varav en med rollback och en lyckad. Båda gäller Web-only STANDARD (nivå 1).

- **1/5 – 2026-10-30, PR #17:** [PR](https://github.com/T-bear/BigBrain/pull/17),
  main-revision `32d2193c9f1bce4051f935943ad5f47b79e541cb`,
  [main-CI](https://github.com/T-bear/BigBrain/actions/runs/41038495504) godkänd.
  Kandidaten byggdes och Web-containern startades, men hälsokontrollen
  misslyckades. Diagnostiken visade att Nginx nekades läsning av
  `default.conf`. Automatisk **ROLLBACK PASS**; föregående Web-image
  återställdes och verifierades healthy med HTTP 200 för startsida och ikon.
  iPhone/PWA-acceptans: inte utförd för den misslyckade kandidaten.
  Extra ägaringrepp: **minst 3** separata diagnostikkörningar, utöver
  korrigerings- och publiceringsåtgärder; exakt totalantal inte avstämt.
  Korrigeringen publicerades i [PR #18](https://github.com/T-bear/BigBrain/pull/18).
- **2/5 – 2026-10-30, PR #19:** [PR](https://github.com/T-bear/BigBrain/pull/19),
  main-revision `4719fe1c6cb25dbd370d411355fe41a487e7ed00`,
  [main-CI](https://github.com/T-bear/BigBrain/actions/runs/41044717981) godkänd.
  Kandidatbygge, Web-byte, containerhälsa och HTTP-kontroller godkändes;
  deploy-skriptet rapporterade **PASS**, exitkod 0, utan rollback.
  Endast Web återskapades enligt skriptets rapport.
  Extra ägaringrepp efter det auktoriserade uppdraget: **0 rapporterade**.
  Separat obligatorisk iPhone/PWA-acceptans: **PASS, uttryckligen godkänd av ägaren**.

Runtimeutfallen ovan bygger på ägarens redovisade terminalresultat.
Separata publicerade runtimekvitton saknas; PR- och CI-länkarna styrker
kodrevision och automatiska kontroller, inte runtimeutfallet.
Målet om högst två extra ägaringrepp kan inte redovisas som uppfyllt:
minst tre är belagda efter första försöket.

Ingen historisk deployment räknas retroaktivt. Tidigare verifiering visar SchoolLunch v3 på
`ff17bf46` och senare korrigeringar mergade i `82fd7bba`; se
[daterad operationsuppföljning](https://github.com/T-bear/BigBrain/blob/aa5db2a418654ad3dd8c0e3c6c8355fcea974e73/docs/operations/runbooks/approved-operations.md#approved-merges-completed-root-backup-gate-blocked--2026-10-27).
Detta är återanvänd historisk runtimeevidens, inte en ny driftkontroll. Kontrollera aktuell
runtime före en verklig nivå 1-pilot av skolmat. Om avsedd version redan körs görs ingen
konstgjord redeployment. Databas- eller privilegieändringar får inte ingå under nivå 1-etiketten.
Pilot får starta som ett nytt uttryckligen auktoriserat uppdrag efter uppfyllda ikraftträdandevillkor
och verifierade befintliga driftgrindar. Leverantörsvillkor bevaras; inget installerat skydd får kringgås.

### Uppföljning 2026-11-03 – 3/5 verkliga deploymenter

**3/5 – Skollunch, API+Web, PR #33, 2026-11-03.**

- Accepterad merge-revision:
  `80fa231773dace31dda60ad0a32c69c1a42b5e50`.
- [Main-CI](https://github.com/T-bear/BigBrain/actions/runs/41707389683):
  backend, frontend, documentation och secrets PASS.
- Produktägarens terminalrapport: STANDARD API+Web
  `--execute` avslutades med `PASS: API+Web replaced`.
  Ingen rollback rapporterades.
- Ett tidigare startförsök stoppade före deployment.
  Diagnostik och ett nytt kontrollerat försök utfördes.
  Minst två ytterligare operatörskörningar är redovisade;
  exakt antal extra ägaringrepp är inte fullständigt avstämt.
- iPhone/PWA: båda skolornas aktuella matsedlar för
  vecka 45 visades, med källhänvisningar.
- **Manuell UX-acceptans: PASS, uttryckligen godkänd av
  produktägaren 2026-11-03.**
- Eventuella framtida UX-förbättringar förs som
  separata issues, inte som fortsatt leveransarbete.

Driftuppgifterna bygger på produktägarens redovisade
terminalutskrift. CI och merge-SHA är separat verifierade.
Detta innebär ingen ny deployment.

## Controlled Finance daily acquisition / API revision

[BB-132F1 operator gate](../runbooks/finance-controlled-acquisition.md) defines the exact-revision
build helper, external Compose pass-through and maintenance-only single acquisition. UNKNOWN
revision is honest and blocks acquisition. Credentials do not enable observation runtime.
Publication is not permission to deploy, recreate services, configure keys or call Alpaca.

## BB-158 / PR #72 – föreslagen engångs-Web-release för sammansatt runtime (2026-11-10)

**REVIEW-KANDIDAT, EJ GODKÄND FÖR EXECUTE.** Den vanliga deploy-web-only.sh
avvisar PR #72 eftersom den även innehåller fem redan mergade dokumentfiler.
Den generella deploy-standard.py avvisar den skyddade sammansatta
API/Web-konfigurationen med CompositeRuntimeRequiresReview. Dessa spärrar
får inte kringgås med manuellt Docker-byte eller uppluckrad generell policy.

scripts/deploy-web-composite-pr72.py är en **engångsväg för exakt**
main 3112868d73c7ef986b4fba5c9a09eb0deb9cd0f9 och PR #72,
inte ett generellt releaseverktyg. Skriptet gör följande:

1. Skrivskyddad preflight: huvud-SHA och PR-identitet, exakt 11-filsdiff,
   fyra gröna main-CI-jobb, rätt skyddade API-/Web-imageidentiteter,
   tidigare Compose-hash, nätverk, Web-UID, HTTP, hälsa och lokala
   basimages verifieras. Oförutsedd ändring stoppar.
2. Efter separat godkänd oberoende granskning av **releaseverktygets exakta
   checkpoint**, --execute med befintlig Web-lock: bygg endast Web från
   accepterad SHA, med lokal digest-låst Node/Nginx-bas. API-image och
   databaser byggs inte om.
3. Skapa en privat 0600-manifestfil som innehåller **enbart Web-tjänsten**
   och dess befintliga externa nätverk. Ingen API-miljö eller API-secrets
   kopieras till Web. Granska löst Compose innan byte.
4. Byt enbart Web med --no-deps --no-build --pull never; bevara gamla
   Web-imagen. Verifiera health/HTTP/ikon, att den gamla importlänken
   saknas samt att API och övriga containrar behållit identitet.
5. Vid verifierat Web-fel: försök säkert återställa enbart den tidigare
   Web-imagen. Okänd drift- eller rollbackstatus markeras
   MANUAL_REVIEW; ingen blind retry eller databasrestore. Bevara
   privat journal och tidigare images. iPhone/PWA-acceptans är separat.

**Preflight (ingen containerändring):**

    python3 scripts/deploy-web-composite-pr72.py

**Senare, endast efter oberoende granskning och giltig releaseauktorisering:**

    python3 scripts/deploy-web-composite-pr72.py --execute

Denna dokumentation innebär ingen frisläppning, driftsättning, generell
root-auktorisering eller automatisk återstart av BB-158.

### PR #73 – verklig Web-deployment misslyckades och återställdes 2026-11-10

Produktionsförsöket efter PR #73 kördes mot accepterad main, med godkända
förkontroller. Ny Web-image fick Nginx-fel Permission denied för
/etc/nginx/conf.d/default.conf och kunde inte bli healthy. Isolerad
UID-101-verifiering fastställde mode 0600 i kandidatens konfigurationsfil
mot mode 0644 i den tidigare fungerande Web-imagen. Bygg-worktreets
restriktiva umask hade fortplantats in i Docker COPY. Skriptet saknade
en icke-root verifiering av imagefilernas läsbehörighet före Web-byte.

**Automatisk rollback: PASS.** Föregående Web-image återställdes,
Webs HTML/ikon svarar HTTP 200, API-containerns identitet och hälsa
är oförändrade och inga databasåtgärder gjordes. Privata journalen
slutar ROLLED_BACK; main förblev e8a43ac (PR #73).
Den gamla BB-158-importlänken är därför fortfarande synlig.

Vid rollback skapade Compose en privat Web-only previous.json med
oförändrad konfigurationshash, men ny Compose-originsökväg.
Korrigeringscheckpointen bevarar stoppreglerna: tillåt endast just
den tidigare återställningsmanifesten från skyddad privat state,
efter verifierad avslutad ROLLED_BACK och kandidat-/imagekvitto.
Bygg kandidatens Nginx-konfiguration med explicit mode 0644 och
kontrollera från UID 101 i nätverkslös, behörighetsbegränsad container
att konfiguration och UI-assets är läsbara och den gamla länken
saknas **före** det första produktionsbytet. Ogiltiga kandidater
ska stoppas före switch; inga manuella Docker-rättighetsändringar.

Detta är ny review-kod och ger inte automatiskt ett andra
deploymentförsök. Befintliga review-/CI-/rollbackkrav gäller.

### PR #76 – verifierat HTTP-fel och skyddad rollback (2026-11-10)

Efter grön main-CI och godkänd preflight startade den nya Web-containern
och rapporterade kortvarigt healthy, men fullständig HTTP-kontroll fick
WebHealthTimeout. Releaseverktyget utförde **ROLLBACK PASS**. Tidigare
Web-image återställdes, API:s containeridentitet, hälsa och image var
oförändrade och main ändrades inte. Den gamla importlänken syns tills
en senare godkänd Web-release faktiskt lyckas.

Rotorsaken verifierades i den byggda kandidatimagen: Nginx-konfigurationen
var nu läsbar (0644), men manifest.webmanifest och ikonfilerna hade mode
0600 från det privata worktreet och Nginx gav HTTP 403. En korrigerad,
isolerat byggd Web-image med chmod -R a+rX /app/dist passerade både
icke-root läsbarhetsprov för samtliga statiska filer och verklig HTTP 200
på startsida, JS, ikon, PWA-manifest och gamla importbokmärket.
Den tidigare trasiga bilden misslyckades på ikon-HTTP 403 med exakt
samma isolerade prov. Dessa är **förproduktionsbevis**, inte bevis för
deployment eller faktisk iPhone/PWA-acceptans.

Releasecheckpointen kräver därför att byggsteget normaliserar **endast**
genererade publika filer. Före första produktionsbyte krävs både
nätverkslös UID-101-läsbarhetskontroll och separat Nginx/HTTP-smoketest
av **exakt kandidatimage**, i ett isolerat Docker-körningstillfälle
utan hostportar, nätverksåtkomst, monterade volymer eller API-nycklar.
Skripten ska fail-closed vid avvikelse. Detta är inte ett godkännande för
att upprepa deployment utan accepterad ny PR, granskning och grön main-CI.


## PR #108 – isolerad Web-only-release mot privat STANDARD-runtime (kandidat 2026-11-19)

**Föreslagen nivå-3-releaseverktygskorrigering, inte godkänd för execute.**
PR #108 innehåller fyra UI-/testfiler (skolmat över middag, Rosenfeldts
ordinarie alternativ; ingen API- eller DB-ändring). Ägarens UX-scope är
godkänt och alla fyra PR-kontroller är gröna. Nuvarande Web kör däremot
från en privat, journalförd STANDARD-releasekomposition och kan **inte**
säkert återskapas med vanliga scripts/deploy-web-only.sh, eftersom Compose-
hash och Web-användarkontrakt skiljer sig. Det gamla skriptet ska inte köras
för #108 och den befintliga checkpointen ska inte återställas.

scripts/deploy-web-composite-pr108.py är ett **föreslaget engångsverktyg**
med enbart Web-byte. Det är inte en alternativ generell releasekanal.
Verifieringskedja:
- --runtime-only: skrivskyddad verifiering av nuvarande Web/API, privata
  STANDARD-manifestets ägare/läge, dess sista journal-PASS, två exakta Compose-
  hashar, image-digests, UID 101, nätverk, portar, mountfri Web och HTTP.
- Ordinarie preflight kräver att releaseverktygets **separata PR först** är
  accepterad med tillämplig oberoende risk-3-granskning; dessutom ska #108
  vara mergad med exakt original-head och ingå i aktuell main utan andra
  bygginputändringar. Båda #108-head och aktuell main ska ha fyra gröna CI.
  PR-ordningen är valfri, men ingen ytterligare fil eller kodändring tolereras.
- Ett framtida --execute använder delad release-lock, skyddat privat kvitto,
  lokal digest-låst Node/Nginx och en isolerad Web-bildprob utan nätverk,
  samt återanvänder den redan godkända privata Web-composite-katalogen som
  STANDARD-runnern validerar vid senare releaser.
  hemligheter eller produktionsportar. Endast Web-tjänsten kan återskapas via
  exakt verifierat, tvångsbegränsat privat Compose-manifest; API, Finance,
  Media och databaser lämnas orörda. Okänt utfall stoppar med MANUAL_REVIEW
  utan blind omstart. Vid verifierat misslyckande används endast gammal
  Web-image/privat rollbackrecept.
- Separat manuell iPhone/PWA-acceptans krävs efter eventuell deployment.

**Ingen merge/deployment ingår i checkpoint-publicering eller i detta
förslag.** Kod, test och dokumentation måste granskas oberoende och accepteras
i main innan verktyget får --execute. Ingen frysning hävs. GitHub-merge av
#108 ska ske separat enligt aktuell besluts- och driftkedja.


### PR #108 – GitHub-krävd branchuppdatering före merge (2026-11-19)

Efter accepterad PR #109 krävde GitHub att PR #108 uppdaterades mot ny
`main`. Den skyddade uppdateringen skapade ett nytt merge-head
`f3b9f5958b69dc41af44ee726e78612ad8f7900d` med föräldrar
`60f8818a7aa46e39c29e729bdf537fe9b1f27765` (ursprunglig
granskad Web-kandidat) och `d96813b1850adbf667529c87f5940c37f52b99d8`
(accepterat releaseverktyg). GitHub merge av PR #108 är
`0b5f9fc8d8c20f271b00700c491665fbef3a7b8b`; obligatorisk
main-CI blev grön. De fyra ursprungliga Web-filerna är oförändrade.

Den ursprungliga releasegrinden kräver exakt tidigare head och stoppar
korrekt med `PR108NotAccepted`. Föreslagen korrigering accepterar
**endast** den dokumenterade, exakta uppdaterade head-identiteten och
verifierar båda dess föräldrar, att den ingår i accepterad main,
befintlig PR-merge, exakt diff/bygginput och gröna CI. Ingen generell
tillåtelse för andra framtida head, inga förändringar i behörighet,
rollback, image eller runtime. Korrigeringen ska publiceras och granskas
som separat nivå-3-checkpoint innan `--execute` får användas.

## Finance #179 — bounded scientific maintenance checkpoint, 2026-12-28

**ACCEPTED #181 APPLICATION BOUNDARY; explicit recovery checkpoint below remains under review.**
The original boundary is accepted as main a7449e9c38b6820c8cbbd606c829df31511f5a29,
with independently reviewed tree 848a8a1dd47894c55d8f36c29ab6506fccb65f43 and passing
exact main CI 52297590463. This implements only the missing STANDARD stop boundary specified in
[decision packet #180](https://github.com/T-bear/BigBrain/pull/180).
Baseline main is `4b1a36350d3c5e27805dd37fb47a032796dd40af`.
No production, privilege, database, source hold or service configuration was changed.

The authorized scope/DoD is: reuse the existing clean stop and release path;
bind the operator evidence to that stopped run before compose-up; continue only
with complete valid evidence; fail to manual review without automatically
restarting old research; verify valid/invalid paths and ordinary regression
behavior in isolation; publish the exact candidate for review. Production
maintenance, merge/use of the privileged deployment change, journal activation,
#145 migration and PAPER remain subject to their existing decisions.

### Scope and execution

Only the existing `finance-regime-source-hold-api` plan with exact 75bdd78
predecessor may select `--finance-scientific-maintenance`. Its executable
release now requires that explicit option. Other source plans cannot opt in,
and read-only `--source-plan` is unchanged. No general stopped-baseline waiver,
new provider, environment setting, migration or lease-deletion command is added.

After separate production authorization and the operator's approved start
barriers, the bounded command is the existing STANDARD command plus the option:

```sh
python3 scripts/deploy-standard.py --revision ACCEPTED_MAIN_SHA --finance-latency-release --finance-scientific-maintenance --execute
```

Run it in the existing local tmux/operator terminal. Before any run preparation
or mutation, the runner requires an interactive operator terminal. Initial
absence is rejected while the incumbent API remains running. The terminal check
is repeated at the actual post-stop operator boundary. Healthy preflight, exact
source/runtime guards, build, permitted backups, isolated restartability probes
and pre-switch guards still precede the existing clean API stop.
The root-owned 0600 regular block marker from #180 must already exist and retain
the same device/inode/mtime throughout. The runner does not create that marker,
disable systemd or elevate itself; the authorized operator performs those steps.

Immediately after clean stop, the runner verifies the original API ID/image/config,
PID zero, exact Finance volume and database setting, then writes a new 0600
`scientific-maintenance-request.json` inside the existing private run directory.
It contains a fresh nonce and binds the accepted revision, stopped API identity,
volume, the host-kernel mount device of all three subject paths, three file
names, schema 99 and start-marker identity. FUSE subject mounts or divergent
subject devices are rejected. Its SHA-256 is
recorded in `AWAITING_SCIENTIFIC_MAINTENANCE` in the existing release journal.

There is one local operator input boundary, without polling or automatic retry.
The administrator performs #180's actual post-stop audit and, where separately
authorized, the exact orphan disposition. The root receipt must then be placed
in that run directory as `scientific-maintenance-receipt.json`, owned by root,
group-readable by the invoking operator's effective group, mode 0640, a single
regular file with one link and at most 16 KiB. No symlink, concurrent modification,
ordinary-user-owned substitute or replay from another request is accepted.
After a verified stop, loss of the terminal, EOF, interrupt, missing file or
invalid receipt leaves manual review without automatically restarting the old
API or research; there is no automatic resume command.

### Required receipt

This is trusted operator attestation of the host audit, not an autonomous
root-process scanner or a signature against a malicious administrator. Root
custody and request binding cannot establish that an unperformed audit occurred.
Never fill the checks merely to make validation pass. The local administrator
must retain the actual lsof/fuser, namespace/controller and scientific-state
evidence under #180's existing private custody.

| Fields | Required value |
| --- | --- |
| version; requestSha256 | Integer 1; SHA-256 prefixed with sha256: for this exact request file |
| checks | Exactly the ten named checks below, each JSON true |
| files | Exactly the database, WAL and SHM names; each present file matches the bound host device, has its own positive inode and nonnegative bytes (database bytes must be positive); only a sidecar may be null after normal SQLite close |
| schemaVersion | Integer 99 |
| lsofExit; lsofWarnings; holderCount | Integer 1; empty array; integer 0 |
| fuserExit; fuserHolderCount; auditErrors | Integer 1; integer 0; empty array of actual errors (not fuser's normal stderr table) |
| researchPendingOrRunning; recurringPrograms; finiteOrLearningUnsettled | Integer 0; integer 0; JSON false |
| historyBeforeSha256; historyAfterSha256 | Matching sha256: plus 64 lowercase hex characters, from the operator's retained scientific-state comparison |
| lease | Exactly disposition, rowsAfter, deletedRows, totalChanges and ownerSha256 as specified below |

The ten checks are `bootAndSystemdStartsBlocked`,
`otherAuthorizedLaunchersBlocked`, `exclusiveOperatorWindow`,
`apiCgroupEmpty`, `allConsumersAndNamespacesAccounted`,
`noFileHoldersOrLocks`, `fuseExemptionsQualified`,
`scientificAuthoritySettled`, `sqliteRecoveryFilesPreserved` and
`researchHistoryPreserved`.

For `AbsentAfterStop`, rowsAfter/deletedRows/totalChanges must all be integer
zero and ownerSha256 null. For `ExactOrphanRemoved`, rowsAfter must be zero,
deletedRows/totalChanges exactly one and ownerSha256 the retained hash of the
exact separately approved orphan owner. No unknown disposition, other DML,
unsettled authority, holder or unresolved warning is admitted. No root receipt
grants permission for deletion: the separate production mandate governs that
operator action before the receipt exists. Duplicate or unexpected JSON keys
and truthy substitutes such as 1 or "true" are rejected.

After receipt validation the runner rechecks request/marker identity, the stopped
API, other services, accepted source/provenance and its existing data guard.
It journals `SCIENTIFIC_MAINTENANCE_VERIFIED` with request and receipt hashes
before the sole API compose-up. Web and all ordinary execution guards stay intact.
The example builder in the [offline tests](../../../tests/deployment/test_finance_scientific_maintenance.py)
documents the exact JSON shape using synthetic values only.

### Failure and recovery

Once the maintenance stop is entered, any failure records
`MANUAL_REVIEW_REQUIRED`; it never invokes old-image compose-up.
A positively identified candidate that started before a later failure is
cleanly stopped through the existing stop function. Uncertain identity or
cleanup is retained explicitly for manual reconciliation; no force-kill or
unverified stop is attempted. The same database and SQLite recovery files remain;
there is no database restore, source deletion, schema downgrade or grant renewal.
Controllers/markers are not automatically removed by failure handling.

The default non-maintenance release/rollback paths are preserved. A manual-review
run blocks an ordinary automatic retry through the existing pending-run guard.
A future recovery requires the existing reconciliation and separate applicable
authority, not a second invocation pretending the stopped incumbent is healthy.
After a real #179 PASS, the authenticated Google-hold/WIKI/FRED and runtime
verification from #180 still applies before the operator restores approved
controllers. This implementation neither performs nor certifies that production
verification.

Initial isolated validation on 2026-12-28: all 20 focused tests PASS, including
both lease-disposition branches, missing/invalid/stale evidence, custody,
inaccessible terminal/interruption, marker/mount drift, blocked retry and
post-start candidate failure. Full deployment discovery: 432 tests, 429 PASS,
three existing SKIP, zero failures/errors. Documentation and whitespace checks
PASS. Source-plan validation and exact CI are recorded with the published
candidate; these local results do not certify a production audit or deployment.
The roadmap was byte-compared with main and the complete R1–R19, SB1–SB12,
PM1–PM3 set was verified. Application/infrastructure source inputs are unchanged.

P1 terminal correction: the initial-terminal regression reproduced the reviewed
failure against 08c2b40. The early scope guard now checks the terminal before
run-directory creation, build, backup or API stop. A separate regression removes
the terminal only after PID zero and the AWAITING boundary; the original API
stays stopped under MANUAL_REVIEW_REQUIRED and the normal retry guard blocks.
Both outcomes and the other 19 focused cases pass (21 total). The post-stop
terminal check and all receipt, history, lease and production conditions remain.


### Explicit recovery of the stopped #181 run — review checkpoint, 2026-12-28

**IMPLEMENTED / ISOLATED TESTS ONLY.** The actual accepted application run reached
its clean API stop and wrote its nonce-bound request, then entered
MANUAL_REVIEW_REQUIRED with operation maintenance.api and a sanitized OSError.
The original log cannot distinguish operator input failure from receipt-open
failure; the cause remains UNKNOWN. The new ordinary boundary records separate
operator-input and receipt operations for future diagnosis. No inferred terminal
cause or unobserved repair is part of this checkpoint.

The incumbent is stopped and may not be restarted merely to satisfy healthy
preflight. The ordinary STANDARD path and its healthy-baseline rules remain
unchanged. The new explicit recovery command is only for the recorded accepted
#181 application revision a7449e9 and that exact stopped API/request:

```sh
python3 scripts/deploy-standard.py --revision ACCEPTED_RECOVERY_MAIN_SHA --finance-latency-release --finance-scientific-maintenance --resume-scientific-maintenance-run PRIVATE_RUN_NAME --execute
```

This is not authorized by publishing the command. Before production use, the
exact recovery-code SHA/tree must pass CI and the required independent review,
be merged, and pass exact main CI. The separately approved #179 operator window
and all root-audit/receipt requirements still apply. The connected operator runs
recovery only after the complete root receipt already exists; no input wait,
polling, automatic retry or missing-receipt placeholder is used on this path.

The explicit recovery argument combination is checked immediately after CLI
argument parsing, before state or Docker access. The imported backup-helper
entrypoint remains independent of CLI arguments. Direct synthetic helper tests
cover both data verification and the real generic backup/manifest verification;
separate CLI tests reject conflicting recovery flags before any state access.

The recovery-code revision must be current remote main and the clean checkout.
The application image remains the already built and qualified a7449e9 image.
Both source revisions require their exact CI, ancestry is checked, and differences
from a7449e9 are restricted to this deployer, its maintenance/recovery tests,
STATUS and this runbook. The complete application composition plans must match.
No runtime/build input, settings, API capability, provider or migration delta is
admitted. This explicit code/application distinction does not relax git_guard
for any ordinary release mode. Keep unrelated merges, including #183, outside
this recovery window; they would change the guarded execution source.

Recovery requires the preserved private request hash from AWAITING to match its
file and a final MANUAL_REVIEW_REQUIRED/OSError at that exact old operation. It
requires the same API ID/image/config/start/finish identity, PID zero and clean
exit, the same Finance volume/device and root marker. The recorded Web and every
other service must still match. Any other pending run blocks, except the exact
historical manual run covered by the already accepted forward-only reconciliation.
The correction checkpoint reuses normal STANDARD's inherited reference and
validate_reconciliation, binding its file hash, retained original evidence,
recorded baseline/provenance and NOT_VERIFIABLE/UNKNOWN historical status.
It neither creates a new forward decision nor modifies an old journal. The
current recovery run must independently pass its request/phase/stopped checks;
a reconciliation cannot substitute for them. Pending runs and the inherited
reconciliation are rechecked before candidate start. Any additional manual or
in-progress run, missing reference, changed hash/evidence or misbound baseline
blocks without automatic API/research restart. Stable regular
single-link private metadata is read without following symlinks; duplicate JSON
properties and changing evidence are rejected.

The original source archive, Dockerfile, build/runtime receipts, configuration,
composition/provenance, actual backup manifest/payloads and two-start candidate
and predecessor proof must match. The existing immutable images, backups and
restore/restart proofs are reused. There is no new build, provider call, full
Finance copy, restore, schema change, retrospective PASS or historical-gap waiver.
Only the original owned, stopped, isolated probes/helpers may be excluded from
the other-service comparison; their identity, image, isolation and mounts are
rechecked. Unknown or active consumers block.

A stopped API cannot execute the existing container-user time-bind stat. The
bounded replacement is a fresh stat-only process in the same qualified candidate
image, as UID 1654, with no network, ports, added capabilities or production-data
mount. It has a read-only root filesystem, no-new-privileges, bounded resources
and only the existing read-only /run/systemd/timesync bind. Wrong user, entrypoint,
mount or privileges reject before start. It never runs the API, a model or old
research. Its observed device/inode must match the host; the newly started API
must subsequently pass the normal container-user time identity and health checks.

A single exclusive scientific-maintenance-resume.json records the accepted
execution/application revisions, original journal digest and evidence/receipt
hashes. The old failed journal prefix, request and frozen receipts remain intact;
new recovery phases are appended. Any interrupted or failed recovery intent
blocks another attempt pending review. Shared receipt, stopped-state, source,
other-service and data guards precede the sole candidate compose-up. Failure
leaves MANUAL_REVIEW_REQUIRED; only a positively identified failed new candidate
may be cleanly stopped. No old API/research restart or database restore occurs.

The actual operator's read-only post-stop evidence is maintained in
[decision packet #180](https://github.com/T-bear/BigBrain/pull/180): original API
process/cgroup gone, unchanged boot/Docker identity, warning-free empty lsof/fuser,
schema 99, no pending/running research or finite/recurring authority, a verified
native empty Learning Ledger and unchanged identity of 17 native research-history
rows. One lease row remains; its native schema has no trigger or incoming foreign
key. This is not a deletion or complete release receipt. Exact approved orphan
handling, final file/authority/history checks and the root receipt still precede
recovery. Original mixed database, FRED material and PR139 originals stay in place.
#145 cutover, Learning Ledger, Google deletion and PAPER remain separately excluded.
All 34 requirements and eight Data Foundation DoD points are retained; phase 3
remains open. RESEARCH / 0 SEK / NONE.
