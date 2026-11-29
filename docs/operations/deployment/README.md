# Deployment

Appliance boot/shutdown uses the [lifecycle runbook](../runbooks/bigbrain-appliance-lifecycle.md).
Docker and `bigbrain.service` must be enabled. The unit performs Compose preflight/readiness
and bounded stop without embedding secrets. External media and `/mnt/media` are noncritical.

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
