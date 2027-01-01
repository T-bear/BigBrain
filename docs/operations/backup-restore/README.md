# Backup and Restore

## Nivå 2-grind – evidens och återstående verifiering

Bedömning 2026-10-27 mot accepterad main `82fd7bba0dfe41196902bba200d05426f1af2bde`:
**BLOCKED för självständig deployment av databasändringar** enligt den föreslagna
[riskpolicyn](../../../AGENTS.md#3-riskbaserad-arbetsinsats). Detta är dokumentationsgranskning,
inte en ny backup, restore eller produktionsinspektion. Separat granskning krävs tills både
daglig backup och isolerat återställningsprov från verklig backup är verifierade.

| Krav/evidens | Faktiskt underlag | Bedömning |
| --- | --- | --- |
| Viktiga hushålls-/Media-databaser | Befintlig [sexdatabasrutin](../runbooks/approved-operations.md#reused-mechanisms-and-boundaries) omfattar Meal Planner, Media acquisition, Shopping List, Calendar, Settings och Lifecycle i fem mounts. SQLite onlinebackup och per-databas-konsistens; inte atomär backup över alla databaser. | Implementerad omfattning, inte bevis för daglig drift. Finance och övriga volymer omfattas inte. |
| Verklig backup och isolerad återläsning | [Operationsrapport vid 7971fa2](https://github.com/T-bear/BigBrain/blob/7971fa2c8cb2345d6bcd71627923a7d2e33417b9/docs/reports/features/family/school-meals-preparation-20261023.md#skollunch-v3--sealed-operator-deployment-2026-10-25) dokumenterar operatörens PASS för sex databaser, integritet, foreign keys, schema, SHA-256 och isolerad readback 2026-10-25. Agentens manifestläsning nekades. | Ägarrapporterad evidens, inte självständigt verifierad här. Befintlig [backupkod](../../../scripts/approved-ops/backup_support.py) återöppnar backupkopian för integritet/schema/hash; separat återställningsförfarande är inte verifierat. Ett lyckat isolerat återställningsprov enligt den nya grinden är därför UNVERIFIED. Full produktionsrestore krävs inte. |
| Daglig backup | Det granskade underlaget visar engångsbackuper och en godkännandestyrd rutin; ingen verifierad daglig körserie för viktiga databaser. | UNVERIFIED, därmed grinden BLOCKED. Ingen slutsats att servern saknar andra backuper. |
| Senaste avgränsade backupförsök | [Publicerad operationsuppföljning aa5db2a](https://github.com/T-bear/BigBrain/blob/aa5db2a418654ad3dd8c0e3c6c8355fcea974e73/docs/operations/runbooks/approved-operations.md#approved-merges-completed-root-backup-gate-blocked--2026-10-27): verify-backup och backup-approved nekades av gatewayen; exakt intern orsak okänd. | Inget nytt PASS; ingen omkörning eller åtkomst till skyddade filer i detta uppdrag. |

Minsta kvarstående bevis: sanerade körkvitton som styrker faktisk daglig backup och täckning
för berörda viktiga databaser, samt ett verifierbart isolerat återställningsprov från en verklig
backup med revision, tidpunkt, manifestintegritet och läsbart/användbart återställt datalager.
Återanvänd befintlig evidens om den kan styrkas; skapa inte en extra backup av processvana.
Syntetiska tester ersätter inte verkligt backupunderlag. Återställningsprovet får inte använda
eller skriva till produktionsdatabaser. Ingen ny backuplösning, scheduler eller körning beställs här.
Databasändringen behöver fortfarande sin egen riskmotiverade recovery och granskning.

## H5 repo-kandidat — 2026-11-28, inte installerad

Implementation och P1-01 är nu mergade via PR126/main `7e3f2e7`; ingen installation
eller ny verklig backup-/restoreevidens följer. Det
[förberedda releasekontraktet](../deployment/README.md#h2h5-release-contract--review-preparation-2026-11-28)
kräver verifierad befintlig custody, rättigheter, verklig återläsning och reversibel
cutover innan exekvering. Okända kopior/rättigheter förblir UNKNOWN/STOP; äldre
kopior bevaras och får inte raderas, flyttas eller göras skrivbara som genväg.

Den auktoriserade [H2/H5-kandidaten](../runbooks/finance-research-isolation-qualification.md#bounded-h2h5-implementation-candidate--2026-11-28)
separerar läsande inventory/verify från initiering och staging-cleanup. Kandidatens
`ReadOnlyArchive` förbjuder skapande/cleanup i arkivet; restore-scratch är separat.
Hostpubliceraren bevarar providerformat och exakta manifest, kräver betrodd exporthash,
publicerar endast tidigare verifierad WIKI PublicDomain och ersätter/raderar inga kopior.
Nya explicita maintenance-kommandon är `finance-backup-initialize` och
`finance-backup-cleanup-staging`; de gamla körinstruktionerna nedan är inte körorder.
Kandidatens arkivmount är read-only, utanför container-skrivbara källor/föräldrar/alias.
Kodflaggan är inte OS-skydd. Host-/UID-/ACL-/mountverifiering, granskad cutover,
befintliga kopiors custody och verkligt restoreprov återstår. Ingen backup flyttad,
kopierad eller borttagen i uppdraget; inga source rights eller BB-132K-beslut ändras.
Den historiska varningen om skrivande verifierings-CLI nedan avser tidigare kod/runtime.
Kandidaten är endast syntetiskt verifierad; strikt skrivfri verklig DB-inventering kräver
även separat verifierad read-only källgräns, inklusive WAL/SHM och metadata.

## Finance Release 1 — skrivskyddad verifiering 2026-11-11

Båda inventerade WIKI-backuperna från 2026-08-15/16 finns kvar: faktiska filstorlekar och SHA-256
matchar manifestens artefakt-/content-fingerprints (**PASS**, utan kopiering eller restore).
[Exakta identiteter, datatäckning och läsmetod](../../reports/features/finance/finance-bb-087-prospective-shadow-foundation-20260815.md#backup-evidence-and-exact-releaserollback-preparation).
Detta styrker enbart respektive äldre PublicDomain WIKI-artefakt, inte aktuella EODHD-utfall,
daglig backup eller återställningsbarhet av hela Finance/dependent-store-releasen.
Skyddade operatörsbackup-/kvittoområden finns men är inte läsbara under aktuell identitet;
inga slutsatser om att övriga backuper saknas. Ny restore är inte auktoriserad eller utförd.
Den befintliga maintenance-kommandovägen konstruerar skrivande lagring och rensar staging;
`finance-backup-verify` är därför inte använd som en strikt skrivskyddad CLI.
Nivå-2-grindens kvarstående evidenskrav och Finance nivå 3 gäller fortsatt.

## Befintligt modulunderlag

Nedan bevaras tidigare modulbeskrivningar och deras begränsningar. De är inte körorder;
[frysningsregistret](../freezes.md) och senare avgränsade godkännanden har företräde.

BB-088 cadence rows are operational timestamps/status and add no copied market payload. Prospective
predictions/outcomes retain their existing EODHD source-dependent classification from BB-087;
the overview is derived on read and creates no independent backup artifact.

BB-085 implements Finance provider-tagged backup. WIKI public-domain canonical memory plus
exact WIKI-only feature/backtest/robustness lineage is eligible for local indefinite backup.
EODHD stays outside that WIKI-only class: private retention is now
`LongTerm/None` under issue #61, but EODHD remains separately classified
as `Restricted` and is never automatically copied or restored.

Maintenance commands (no provider calls):

```bash
docker compose run --rm --no-deps --entrypoint dotnet api BigBrain.Api.dll finance-backup-create
docker compose run --rm --no-deps --entrypoint dotnet api BigBrain.Api.dll finance-backup-inventory
docker compose run --rm --no-deps --entrypoint dotnet api BigBrain.Api.dll finance-backup-verify <backup-id>
docker compose run --rm --no-deps --entrypoint dotnet api BigBrain.Api.dll finance-backup-restore-drill <backup-id>
docker compose run --rm --no-deps --entrypoint dotnet api BigBrain.Api.dll finance-backup-corruption-drill <backup-id>
docker compose run --rm --no-deps --entrypoint dotnet api BigBrain.Api.dll finance-quarantine-cleanup-drill
```

Backup writes to `.staging-*`, hashes the deterministic data artifact, then publishes data
and a COMPLETE manifest. Incomplete staging is never inventoried. Accepted runtime historically removed it on restart;
the H5 candidate removes it only through explicit maintenance cleanup, never from a protected archive.
Restore drills copy into isolated staging, verify SHA-256 and compare revision/count/lineage,
then remove staging; they never overwrite canonical state. Low disk fails before publication.
Cleanup affects only retention-aged rejected raw payloads and retains manifests/audit evidence.

BB-090 schema closure uses a separate full SQLite pre-migration snapshot only for migration recovery. Stop API/Web first, retain the snapshot inside the protected Finance backup inventory, hash it, and label every provider class: EODHD copies remain source-tagged and require separately approved scope,
WIKI is public-domain, and Macro follows its revision rights. Run `finance-evidence-counts` on the source and an isolated copy, then `finance-schema-status` only on the copy. Production migration is allowed only when versions and all evidence counts match. `finance-schema-status` applies missing ordered migrations transactionally and is restart-safe; it never resets the database. The closure snapshot is not a new indefinite entitlement for provider-restricted payloads.

### Owner-approved BB-090 exception for the single PR #145 switch

The owner approved an exception on 2026-12-27 for the planned switch in [PR #145](https://github.com/T-bear/BigBrain/pull/145).
For this switch only, the pre-migration recovery input may be a protected, independently
restorable schema-99 SQLite database containing all qualified material and its necessary
dependencies. Keep the mixed incumbent database, passivated FRED material and PR139 original
in their existing custody and locations. Existing source rights and holds govern the scope.

Before the switch, verify scientific lease ownership and a clean stop of API/Web and all
other writers. Reconcile the final committed state under that write stop, including
WAL-visible changes, against the recovery input. Match qualified native keys and evidence,
dependent state and allowed artifacts and their hashes. Document each held exclusion.
Bind the exact recovery input and its copy to protected receipts and equal schema and evidence
counts. Migrate and reopen only an isolated copy using the existing BB-090 checks, and
recheck the paused boundary before any production change.

After the new store has accepted writes, stop the writers and use the exact verified
compatible predecessor binary against the same active schema-100 database and mount.
Keep the SQLite recovery state together with the database, including WAL and SHM as
applicable. Verify committed writes and authenticated readback before resuming activity.
On uncertainty, preserve all files and use the existing manual reconciliation procedure.

Bind the existing isolated rehearsal and its native evidence to the exact Git source plan
with the read-only STANDARD command below. The current source plan binds the actual b792724 predecessor, retaining the delivered #179/#177/#178 protections; old isolated receipts keep their original predecessor scope.
The input directory is the protected schema-99 rehearsal and its existing migration receipts.

```bash
python3 scripts/deploy-standard.py --revision <candidate-sha> --finance-corporate-actions-plan \
  --source-plan --finance-qualified-recovery <private-recovery-directory>
```

The check binds the isolated receipt only. The final reconciliation and the production
predecessor are verified separately under the release conditions above.

The production switch requires separate owner approval and the existing release checks.
The generic BB-090 rule above continues to apply to every other migration.


### PR145 bounded STANDARD cutover commands — review checkpoint

This implementation is separate from the historical source-plan binding above.
`--finance-corporate-actions-plan --source-plan` still reports `executeSupported: false`:
it does not issue production authority. The executable lane is the explicit
`--finance-corporate-actions-cutover <root-authority>` command below. No PR145
production approval has been recorded by this preparation. The actual current
EODHD native export/apply and final qualified scope remain prerequisites; the
seven-import working-copy COMPLETE alone cannot satisfy them.

Use the reviewed candidate commit/tree, its exact CI and the already qualified
b792 predecessor image. Keep the existing full isolated recovery proof and the
current predecessor binary proof. Do not repeat a full restore or scan the old
event graph. The original mixed store, its SQLite files, FRED material, PR139
original and old sealed input stay in their existing locations. The separately
prepared current schema-99 input remains protected after a different active copy
has migrated to 100. The two native sequence counters may advance in that input
only through the request-bound, allowlisted counter step; its receipt binds the
approved prepared hash to the final retained input hash.

**Prepare the private bindings, without root or production changes.** The delivery
agent supplies a reviewed private `bindings.json` with an `authority` object
matching `validate_cutover_authority()` and a complete private mode-0600 qualified-scope draft (`qualifiedScopeDraftPath`).
The latter is installed as the authority's root-owned `qualifiedScopePath` only
after the production approval.
Its values come from the final prepared COMPLETE/delta/apply receipts and the
existing recovery proofs, rather than a new database copy. This is a compilation
of evidence, not an additional owner decision. Until the actual native export/apply
proof exists, its inputs are PENDING. Until the reserved window is approved, keep
`ownerApprovalSha256` unbound; do not generate or install a valid authority using
a placeholder approval digest. The scope contains:

- `historicalProofs` with their existing exact digests and qualified scopes;
- only the bounded native keys/fields needed for the observed final delta;
- a `readback` pair (`runId`, native `sha256:` checksum) from qualified evidence;
- documented held exclusions and no unresolved exclusions;
- optional explicit treatment of the three derived caches; never copy mixed-source
  global retention counts into the qualified target;
- `sourceInventory` from the reviewed EODHD capture receipt: `collectorPath`,
  `collectorSha256`, `packagePath`, `packageSha256`, `inventoryFieldPath`,
  `inventorySha256`, `queryContractSha256` and `queryContract`.

SOURCE inventory compares the captured mixed SOURCE with the stopped SOURCE using
the exact hash-bound collector and projection. It does not compare the whole
mixed source to the qualified input. Keep raw `source-result.json` bytes and their
inventory order. A `SCOPE_CAPTURED` key inventory is neither a native row export
nor an apply proof. Reused native export/apply proofs cover copied immutable
bodies; this metadata comparison must not relabel pending entitlement/closure
checks as complete. Actual final reconciliation remains required.

The following read-only preparation fills code/configuration hashes and validates
all authority fields. `$REV`, `$BINDINGS`, `$DRAFT` and the private paths are set
from the exact reviewed decision package; do not put secrets in command output.

```bash
umask 077
python3 -I -B - "$REV" "$BINDINGS" "$DRAFT" <<'PY'
import hashlib, importlib.util, json, os, subprocess, sys
from pathlib import Path
revision, bindings, output = sys.argv[1:]
assert subprocess.check_output(['git','rev-parse','HEAD']).decode().strip() == revision
assert not subprocess.check_output(['git','status','--porcelain'])
spec = importlib.util.spec_from_file_location('standard', 'scripts/deploy-standard.py')
standard = importlib.util.module_from_spec(spec); spec.loader.exec_module(standard)
bindings = json.loads(Path(bindings).read_bytes())
value = bindings['authority']
assert value['revision'] == revision
value['operatorCodeSha256'] = {}
for name in ('finance-corporate-cutover-operator.py', 'finance-corporate-cutover-receipt.py', 'finance-govinfo-native-export.py'):
    body = subprocess.check_output(['git','show',revision+':scripts/diagnostics/'+name])
    value['operatorCodeSha256'][name] = 'sha256:'+hashlib.sha256(body).hexdigest()
model = json.loads(subprocess.check_output(['docker','--host','unix:///var/run/docker.sock','compose','--project-directory',value['bootProjectDirectory'],'config','--format','json']))
value['bootBaselineSha256'] = standard.cutover_digest(model)
value['qualifiedScopeSha256'] = 'sha256:'+hashlib.sha256(Path(bindings['qualifiedScopeDraftPath']).read_bytes()).hexdigest()
value['sevenGovInfoNativeMetadataSha256'] = 'sha256:'+hashlib.sha256(Path(value['nativeGovInfoPackagePath']).read_bytes()).hexdigest()
body = (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
standard.validate_cutover_authority(body, revision)
fd = os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
with os.fdopen(fd,'wb') as stream: stream.write(body); stream.flush(); os.fsync(stream.fileno())
print('PR145_AUTHORITY_DRAFT_VALIDATED')
PY
```

**Only after the separate PR145 window approval:** the named operator uses two
connected local interactive terminals with sudo. Keep terminal A connected while
STANDARD waits; use terminal B for the root producer. Install the exact approved
draft as a new root-owned, group-1000, mode-0640 authority file. Refuse an existing
file or symlink; never overwrite another window's evidence. Root code below is
started through a SHA check of the reviewed bytes before `compile`, not an
unchecked root import from the user-writable checkout.


```bash
# Exact source digests and destination paths are from the approved private package.
install_finance145_evidence() {
  sudo -n python3 -I -B -c '
import hashlib,os,stat,sys
from pathlib import Path
expected,source,target=sys.argv[1:]
assert os.isatty(0) and os.isatty(1)
fd=os.open(source,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
with os.fdopen(fd,"rb") as stream:
    info=os.fstat(stream.fileno())
    assert stat.S_ISREG(info.st_mode) and info.st_uid==info.st_gid==1000 and info.st_nlink==1
    assert stat.S_IMODE(info.st_mode)==0o600 and 0<info.st_size<=1000000
    body=stream.read(1000001)
    assert hashlib.sha256(body).hexdigest()==expected.removeprefix("sha256:") and len(body)==info.st_size
path=Path(target)
assert path.is_absolute() and ".." not in path.parts and path.is_relative_to("/home/enigma/.local/state/")
assert path.resolve(strict=False)==path and path.parent.is_dir()
directory=os.open("/",os.O_RDONLY|os.O_DIRECTORY)
try:
    for component in path.parts[1:-1]:
        child=os.open(component,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory)
        os.close(directory);directory=child
    fd=os.open(path.name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o640,dir_fd=directory)
finally:
    os.close(directory)
with os.fdopen(fd,"wb") as stream:
    os.fchown(stream.fileno(),0,1000);os.fchmod(stream.fileno(),0o640)
    stream.write(body);stream.flush();os.fsync(stream.fileno())
print("PR145_ROOT_EVIDENCE_INSTALLED")
' "$1" "$2" "$3"
}
install_finance145_evidence "$SCOPE_SHA" "$SCOPE_DRAFT" "$SCOPE"
install_finance145_evidence "$DRAFT_SHA" "$DRAFT" "$AUTHORITY"
```

Inventory known API/CLI/restore/host/cron/timer/agent starters and pause other
manual and agent work. Retain that operator inventory. Check user crontabs and
system timers; a zero active research count is insufficient. Reuse the #180 start
controls: assert `bigbrain.service` was enabled, assert neither exact maintenance
path exists, create the root-0600 marker and exact root-0600 drop-in below, disable
the unit **without `--now`**, then daemon-reload. This does not stop any service.
Record the initial unit state and actual marker/drop-in identities in the private
window evidence. No old #179 wrapper, receipt, run ID or host epoch is reused.

```bash
test -t 0 && test -t 1 && sudo -v
test "$(systemctl is-enabled bigbrain.service)" = enabled
sudo -n sh -ceu '
m=/run/bigbrain-finance-maintenance.block
d=/run/systemd/system/bigbrain.service.d
p=$d/90-finance-maintenance.conf
for f in "$m" "$p" /etc/systemd/system/bigbrain.service.d/90-finance-maintenance.conf; do
  test ! -e "$f" && test ! -L "$f"
done
test ! -L "$d"
if test -e "$d"; then test -d "$d" && test "$(stat -c %u "$d")" = 0; else mkdir -m0755 "$d"; fi
(umask 077; set -C; : > "$m"; printf "[Unit]\nConditionPathExists=!/run/bigbrain-finance-maintenance.block\n" > "$p")
systemctl disable bigbrain.service
systemctl daemon-reload
'
test "$(systemctl is-enabled bigbrain.service)" = disabled
if systemd-analyze condition 'ConditionPathExists=!/run/bigbrain-finance-maintenance.block'; then exit 1; else test "$?" = 1; fi
systemctl show bigbrain.service -p ActiveState -p DropInPaths -p UnitFileState
```

STANDARD checks both terminal ends and capacity before effects, including actual
Docker restart policies (`no`/`unless-stopped` only). It cleanly stops existing
Web and API itself. Do not use `systemctl stop bigbrain.service`, Compose `down`,
a volume replacement, a whole-host restart or a manual SQLite-file removal.

```bash
# Terminal A; AUTHORITY is the separately approved root-owned file.
python3 -I -B scripts/deploy-standard.py --revision "$REV" \
  --finance-latency-release --finance-corporate-actions-cutover "$AUTHORITY" --execute
```

Terminal B uses the actual private `RUN` printed by A. `OPERATOR_SHA` is the
operator script's exact digest from the approved authority. Define this wrapper
in that terminal and use the appropriate root preset at each real stop boundary:

```bash
finance145_root() {
  sudo -n python3 -I -B -c 'import hashlib,sys; from pathlib import Path; expected,path=sys.argv[1:3]; sys.argv=[path]+sys.argv[3:]; body=Path(path).read_bytes(); assert hashlib.sha256(body).hexdigest()==expected.removeprefix("sha256:"); exec(compile(body,path,"exec"),{"__name__":"__main__","__file__":path})' \
    "$OPERATOR_SHA" "$PWD/scripts/diagnostics/finance-corporate-cutover-operator.py" "$@"
}
finance145_root --run "$RUN" --phase prepared --authority "$AUTHORITY" --action prepare
# Only after PR145_PREPARE_COMPLETE and the exact root receipt exists: Enter in A.
# At the subsequent migrated stop boundary:
finance145_root --run "$RUN" --phase migrated --authority "$AUTHORITY" --action verify
# If A explicitly requests rollback instead, use rollback, then recovered:
# finance145_root --run "$RUN" --phase rollback --authority "$AUTHORITY" --action rollback
# finance145_root --run "$RUN" --phase recovered --authority "$AUTHORITY" --action recovered
```

`prepare` verifies stopped writers and scientific lease, fresh SOURCE inventory,
qualified native scope and all seven imports before its two-counter step. It
publishes a different active copy exclusively, reads its actual destination bytes
back to verify SHA, updates the actual default Compose mapping with `!override`,
and emits the host audit, scoped/native comparison and assembled root receipt.
The first candidate start is paused. It performs authenticated qualified checksum
readback, stops again, and waits for `verify` before enabling normal activity.
Rollback also uses a paused b792 start on that **same active 100 file**, authenticated
readback, another clean stop and `recovered` receipt. Root reconciliation and
STANDARD both compare the actual committed-state witness before normal b792
activity or Web is resumed. WAL/SHM are retained as SQLite requires.

Any missing/unknown evidence, new SOURCE parent/state, holder, lease, failed stop,
changed custody/mount/daemon epoch, disconnect or failed readback leaves the
window in `MANUAL_REVIEW_REQUIRED`. Preserve every artifact and SQLite file.
Do not rerun an intent-bearing failed step, fabricate a receipt, restore an older
input, or manually start the old API/research. A manual review determines the next
bounded action under the existing window; no automatic recovery is authorized.

**Close only after verified PASS or verified same-file ROLLED_BACK.** The local
operator first checks actual healthy API image/revision/new DatabasePath, the same
Web identity, the root migrated/recovered receipt and actual default Compose
model against its `persistentMappingSha256`. Retain the output in the private
window evidence. Verify the marker/drop-in identities against that window's root
host audit and that the unit is still disabled. Only then remove those two exact
controls and restore the recorded initial enabled state:

```bash
# Preconditions above are operator checks against the current window, not optional.
sudo -n sh -ceu '
m=/run/bigbrain-finance-maintenance.block
p=/run/systemd/system/bigbrain.service.d/90-finance-maintenance.conf
test "$(systemctl is-enabled bigbrain.service)" = disabled
for f in "$m" "$p"; do
  test ! -L "$f" && test -f "$f"
  test "$(stat -c %u:%a:%h "$f")" = 0:600:1
done
test ! -s "$m"
test "$(cat "$p")" = "$(printf "[Unit]\nConditionPathExists=!/run/bigbrain-finance-maintenance.block\n")"
rm -- "$m" "$p"
systemctl daemon-reload
systemctl enable bigbrain.service
'
```

There is no service start or `--now` in closure. Verify API/Web container IDs,
PIDs and StartedAt stayed unchanged across these control changes and save the
closure output. If the run failed after a stop, this closure is not available:
keep the barriers and perform the existing manual reconciliation. The script
implements the stop/audit/publication/recovery boundaries; the named local
operator supplies the inventory, installs/removes these exact start controls and
confirms each real stopped boundary. PAPER, Learning Ledger, Google deletion,
other provider replacements and any new external cost remain outside this window.

Meal planner, shopping list, calendar, settings and lifecycle have named volumes but no
approved restore drill. Sentinel socket state is ephemeral. Any operator-created EODHD copy must retain exact provider and
provenance identity; no automatic cancellation deletion deadline applies
under issue #61, and BB-085 does not authorize making a new copy.

Grundstruktur. Ingen procedur är godkänd ännu; framtida runbooks ska skilja onlinebackup, restoretest, retention och moduldata.

## PR145 — schema-only reconciliation layout, 2026-12-28

The existing qualified schema-99 input remains covered by its already verified
digest `5bf19006fbb9bac3fc4432d61c4e2209898dca3671d03a82c4b814fc5d67f15b`
and the separate PR145 recovery receipts. This preparation reuses them; it does
not rerun the full restore/migration or recopy the 54,192,070,656-byte database.

The existing [read-only diagnostic](../../../scripts/diagnostics/finance-runtime-readonly.py)
now has an explicit local `layout` mode for an already verified, self-contained,
inactive qualified input. Like its snapshot mode, it refuses noninteractive
hidden-path input and any WAL/SHM/journal sidecar. It opens mode=ro/immutable=1
with query_only enabled. Never use immutable on production or a WAL-dependent file.

The scope/DoD is limited to deterministic schema metadata, explicit unresolved
key/internal/generated-column dispositions, no financial-row reads/writes,
closed-input safeguards and actual qualified-input metadata evidence. Five
focused tests passed, including SQLite authorizer rejection of any user-table
row read or DML, escaped/composite keys, foreign keys, no default/data value
output, stable layout identity, explicit unresolved state and byte preservation.
No source, API, entitlement, privilege, grant or production route is changed.

The qualified input's metadata-only run found 59 tables: 58 user tables with
declared primary keys and sqlite_sequence without a declared primary key.
There are 432 column declarations and four declared foreign-key entries.
Layout digest:
`3945a79171b1569ec1343e1196e94d12b9039a81e39ea0d42338cb1a128f12f4`.
The original file's device/inode/size/mtime and absent-sidecar state were unchanged.
An authorizer denied user-table row reads and writes during the run. No price,
result, sequence value or other financial/scientific row was selected.

The existing finance-evidence-counts command covers 12 tables present at schema 99;
its two action tables are absent before schema 100. Another 46 user tables and
sqlite_sequence are outside that count command. Preserve counts as valid count
evidence, not a complete field/referential reconciliation.

Before the separately approved final switch, the exact qualified projection
still needs its stopped-boundary key/field/checksum and logical-lineage comparison.
sqlite_sequence requires an explicit identity-preservation disposition; do not
silently omit it, infer uniqueness, or treat a schema layout as compared rows.
Declared foreign keys do not describe every application-owned lineage reference.
The tool explicitly reports comparisonExecuted, writerStopVerified,
inputContentHashReverified, sourceRightsReverified and logicalReferenceCoverageVerified
as false. Prior source/recovery qualification remains credited to its own receipts,
not recertified by this metadata operation. No production query, new backup,
held-material copy or schema change occurred.

### Explicit counter identity and bounded pre-stop evidence

SQLite's [file-format contract](https://www.sqlite.org/fileformat2.html#the_sqlite_sequence_table)
and [AUTOINCREMENT rules](https://sqlite.org/autoinc.html) define sqlite_sequence
as historical high-water state. It is not replaced by MAX of the currently
retained IDs. The new read-only library helper sequence_identity checks the
actual name/seq schema, observed unique names, integer range and referenced
table presence, then hashes the complete ordered counter metadata. It neither
creates nor changes counters and does not infer a key without checking it.
It is separate from the metadata-only layout command.

Eight focused tests now pass. Additional synthetic cases prove preservation of
a deleted high watermark across a SQLite copy, rejection of a counter reset,
missing/duplicate/untyped/dangling state, and counter advancement from repeated
INSERT OR IGNORE while the retained incident row remains identical.
The latter matches the SQL mechanism in FinanceResearchOperations, not an
attribution of the actual historical production counter changes.

A bounded 2026-12-28 read-only counter projection found two rows in both the
qualified copy and live snapshot, with different complete counter hashes.
Field isolation found acquisitions=442 in both; research_operational_incidents
was 1 in the copy and 24 in the live snapshot. The qualified counter hash was
632c32e62b8906d664826cb393cb9b7be76a62ebd2ff85f2a08a01b04335a808;
the live counter hash was
3f03f7b99f7964597613edb9424ea7afdac99b2a152aec43a18c0f9893eaf5be.

A separate bounded snapshot compared every field of the one retained operational
incident row: row count, maximum retained ID and full row digest matched.
The shared field digest was
ea7cf1ce8bcc00491dab745c153ee1ed996cdc9f3e982106dee6ed71d59d5115.
No opportunity identifier or reason was exported. The cause of the historical
sequence difference is not established by these observations. They do establish
that retained-row equality alone does not establish counter equality.

Production was accessed only by a network-disabled, non-root, read-only,
capability-dropped transient reader, with mode=ro/query_only and a SQLite
authorizer allowing only the declared counter or operational-incident scope.
The reader exited; no price/backtest-result row, provider, model or write was used.
The qualified original's identity and recovery files remained unchanged.
These are pre-stop observations, not final reconciliation or writer-stop proof.
At the approved final boundary preserve the actual qualified counter state and
its allowed dependencies in the new input; do not mutate the existing sealed
rehearsal, reset counters to current maxima, omit sqlite_sequence or reuse these
moving-state values as a future stopped receipt.

### Full-field identity primitive — isolated preparation only

The observed 46-table count gap also requires a field-comparison primitive.
The same diagnostic now exposes table_identity as a library helper, without
adding a production CLI or automatic scan. Its caller must already have an
explicit read transaction and query_only enabled on the approved qualified
input. It discovers all declared fields and the ordered native primary key,
rejecting absent/unkeyed/internal/generated tables and NULL primary-key parts.
It streams rows in binary key order and hashes length-framed typed fields:
NULL, integer, exact real representation, text and blob remain distinct.
Only table/column/key metadata, row count and digest are returned; no row values.
The helper neither writes nor certifies the caller's source rights or write stop.

Twelve focused tests pass. The four additional cases verify that equal row
counts do not hide changed values or SQLite storage classes, composite/quoted
keys and different insertion orders reproduce, private text/blob values never
appear in the receipt, all fields are read, and missing transaction/query-only,
unknown tables, unresolved keys, generated columns and NULL keys are rejected.
All full-field runs used synthetic in-memory fixtures. No financial table was
scanned in production or in the 54 GB qualified copy for this implementation.

At the approved final boundary compare the same explicitly qualified source
projection and candidate input, in stable read snapshots, using the existing
source/dependency disposition. Do not compare the held mixed original as though
it were eligible, silently drop a table/column, or treat a matching row count as
a field comparison. Bind table identities to both input identities and the
schema-layout receipt; reconcile sqlite_sequence separately. Source filters,
application-level references and expected schema-99/100 differences still
require their existing explicit dispositions. A table digest alone reports
comparisonExecuted=false, writerStopVerified=false and
logicalReferenceCoverageVerified=false. This isolated helper does not complete
final reconciliation, license qualification, the migration or production release.

### Declared and application-owned reference coverage

A bounded 2026-12-28 foreign_key_check on the same closed, qualified schema-99
input returned zero violations across its four declared entries in 66 ms.
The connection used mode=ro/immutable=1, query_only, an explicit read transaction,
a five-second progress budget and an authorizer denying writes and reads outside
the seven referenced child/parent tables plus the SQLite catalog. No price or
backtest-result table was read. Source device/inode/size/mtime and absent-sidecar
state were unchanged. This check is for this exact qualified copy, not a future
stopped production state or the complete application dependency graph.

The declared relationships are observation_mapping_receipts to its receipt and
manifest parents, prospective_daily_results to prospective_daily_candidates,
and shadow_outcomes to shadow_predictions. No new constraint was installed.

Existing source also stores dependencies without SQL REFERENCES:

| Native source | Fields that need their existing dependency disposition |
| --- | --- |
| [Backtest store](../../../src/BigBrain.Api/Finance/FinanceBacktestStore.cs) and [persistence](../../../src/BigBrain.Api/Finance/FinanceBacktestPersistence.cs) | events/fills/equity run_id; run feature_revision_id and market_revisions_json |
| [Read projections](../../../src/BigBrain.Api/Finance/FinanceReadProjections.cs) | pending/projection run_id and projected checksums/summaries |
| [Feature store](../../../src/BigBrain.Api/Finance/FinanceFeatureStore.cs) | feature_values revision and definition identity; source_revision_id and source_revisions_json |
| [Robustness store](../../../src/BigBrain.Api/Finance/FinanceRobustnessStore.cs) | child evaluation_id, referenced run_id, feature revision and market-revision lineage |
| [Autonomous research](../../../src/BigBrain.Api/Finance/FinanceAutonomousResearch.cs) | run/experiment association, hypothesis_id and robustness_evaluation_id |
| [Campaign store](../../../src/BigBrain.Api/Finance/FinanceResearchCampaigns.cs) | definition_json, results_json and scorecard_json native references |

This is a source-verified worksheet, not an exhaustive reference validator or
proof that every referenced ID must belong to a single SQL table. Resolve
canonical/research/special revision identities through their native contracts;
do not invent a common revision namespace or silently ignore embedded fields.
The existing exact raw-artifact/dependency receipts remain credited. Full final
field comparison and the application-owned lineage disposition are still open;
logicalReferenceCoverageVerified remains false.

Source inspection also confirms that the already used reconstruction script
explicitly copies name/seq from its qualified source; it does not calculate
MAX(id). Its recorded script SHA-256 is
85f8e5ad31a792fe84d809452c778aba88136003b8a77e68315a22b75a834642.
It already includes foreign_key_check and quick_check. Reuse those operations
and the existing recovery proof; no replacement reconstruction routine was
implemented or run. The observed moving-state counter delta is not evidence
that this script lost a counter. A final source still needs the actual stopped
state and its source qualification. The existing original remains sealed.

A concrete native identity exception is research-no-features-v1 in
[FinanceResearchDatasets](../../../src/BigBrain.Api/Finance/FinanceResearchDatasets.cs):
research backtests intentionally persist that marker as feature_revision_id.
It is not a missing feature-store row. A generic foreign-key assumption across
all backtests would reject this supported path; preserve its native lineage
and source eligibility instead of inventing or materializing a feature revision.

An isolated namespace boundary test reproduced temporary-table shadowing of an
unqualified main-table identity. The diagnostic now explicitly uses main for
catalog, table PRAGMAs, row reads and counter metadata. A regression with an
incompatible temporary table confirms that both the qualified main layout and
its full-field identity remain unchanged. Thirteen focused preparation tests
and four existing diagnostic regressions pass (17 total). Earlier qualified
observations used fresh connections without temporary objects; this fix changes
no recovery file or previously observed main-table content.


### Qualified application-reference evidence — 2026-12-28

[PR #145](https://github.com/T-bear/BigBrain/pull/145) records the relationship
worksheet and bounded results for the existing sealed schema-99 input, previously
qualified SHA-256 5bf19006fbb9bac3fc4432d61c4e2209898dca3671d03a82c4b814fc5d67f15b.
No full input rehash, new recovery copy or production read was performed.

| Qualified scope on that old input | Observed result |
| --- | --- |
| Ten research/experiment/hypothesis/robustness key relationships | Zero missing parents; optional native run reference respected |
| Four intake/capability/canonical-macro key relationships | Zero missing non-NULL parents; one optional macro reference NULL |
| All 59 feature source-revision header lists | 9,924 references resolve to canonical revisions; valid nonempty string arrays |
| Eight schedule/incident/catalog/shadow/risk-to-shadow relationships | Zero missing non-NULL parents; 55 of 72 schedule run references NULL |
| Catalog run-key coverage | All 2,343 runs projected; zero pending, missing or overlapping keys |
| Shadow feature-source membership | 24 absent/Invalidated; 1,290 member/Pending; no other persisted-state combination |
| Risk source and feature references | All 1,266 of each resolve to the respective stored parents |
| Robustness feature and market headers | 91 stored feature references and 18,301 canonical market references resolve; no malformed/empty list |

These are 22 additional native key relationships plus separately scoped header
checks, not a complete graph. Their fresh mode=ro/immutable=1/query_only read
transactions used five-second SQLite progress budgets and authorizers restricted
to selected main-schema key/state/source-list fields. Every completed check
preserved file device/inode/size/mtime and absent-sidecar state. No raw private ID,
normalized price or result body was emitted. The earlier ten/four batches took
355.1/93.5 ms; the later eight-relationship batch took 447.6 ms, its concrete shadow
membership/state follow-up 9.4 ms, and risk/robustness-only headers 79.0 ms.

The 24 absent shadow memberships are exactly the 24 already Invalidated records.
[FinanceShadowResearch](../../../src/BigBrain.Api/Finance/FinanceShadowResearch.cs)
and its effective-state contract preserve invalidated history; existing shadow
research/causality tests cover exclusion and retained outcomes. Persisted Pending
is not an assertion about the API's effective state when an outcome exists.
Historical cause is UNKNOWN. Do not repair, relink, delete or reclassify this history.

A combined attempt including native backtest_runs.feature_revision_id and
market_revisions_json was interrupted by its five-second SQLite budget before
complete output (process exit 1 after 6.53 seconds). That native-header check is
NOT_VERIFIED; it was not retried and the budget was not increased. No latency cause
is asserted. Python streaming alone does not establish bounded SQLite physical I/O
on the large archived tables. The successful smaller header/projection checks do
not replace native backtest-header, large child-table or embedded-JSON coverage.
Preserve the native research-no-features-v1 marker and separate canonical/research
revision namespaces when resolving those remaining dependencies.

completeLogicalReferenceCoverageVerified=false and writerStopVerified=false remain
explicit. Full all-field comparison, current committed deltas and final protected
input reconciliation still require their approved stopped boundary. #145 stays
source-only; its unpublished original worktree, mixed original, passivated FRED and
PR139 originals are preserved. Reuse the valid full isolated recovery/rollback
proofs. This read-only preparation itself granted no production authority. The
separately approved #179 maintenance has since completed, as recorded below;
#145 cutover, Learning Ledger and PAPER activation remain separate owner decisions.
RESEARCH / 0 SEK / NONE.


### Qualified old-input field and counter comparisons — 2026-12-29

Two later bounded, typed and primary-key-ordered comparisons matched every stored
field in 34 small tables between the existing qualified schema-100 source and its
existing schema-99 reconstruction: 358 rows and 229 columns. The nine research/
authority tables matched 115 rows/43 columns (370.4 ms); the other 25 small metadata
tables matched 243 rows/186 columns (614.3 ms). This includes the full 91-row
robustness_evaluations payloads, 59 feature revisions, 13 dataset candidates and
12 research dataset revisions. The paired reports are SHA-256
a01fa57d777cd01dbda113d87506173a30689315e998246e10a5343054c7fa82 and
895370885c3ecae9d0e437cf5b7eb9f8908801abd56b25e53e392feb388723bf.

Each comparison used the accepted table_identity reader, explicit read-only/
query_only transactions, a five-second SQLite budget and admission of at most
100 rows/2 MB per table before materialization. The schema-100 source's nonempty
WAL was respected with ordinary mode=ro. Immutable was used only for the already
qualified closed schema-99 target with no sidecars. Database identities remained
unchanged. No copy, DML, checkpoint, vacuum, migration or manual cleanup occurred.

A separate 2.618 ms comparison using the accepted sequence_identity reader matched
both complete OLD-input counter rows: SHA-256
632c32e62b8906d664826cb393cb9b7be76a62ebd2ff85f2a08a01b04335a808 on each side.
Report SHA-256: 55792ff2913f38fcef7d5eab11939f8f6edefbd7864ac4bb56a620534cc7292b.
The source WAL and closed target were treated as above, with unchanged database
identities. This closes the isolated source-to-reconstruction counter question;
the earlier dated live/copy incident-counter difference still requires the actual
final stopped source. Never substitute MAX(id) for historical counter state.

The 34-table comparison leaves 24 of the 58 user tables outside that OLD-input
all-field report. Six have explicit reconstruction dispositions: acquisitions
projects the schema-99 columns without endpoint; finance_schema_migrations comes
from the native schema-99 reference; the three macro tables exclude the one old
78-observation fixture revision; research_schedule_opportunities adds the one
previously protected terminal row. The other 18 include result/child archives,
feature values, canonical/research observations, payload/revision metadata and
remaining risk/shadow/robustness relations. sqlite_sequence is separate from the
58 user tables and has the paired proof above. These scopes are not a production
completion percentage or 24 newly imposed tests. Existing count, reference,
pre-stop field, artifact and recovery receipts remain valid within their scopes.
Full application/JSON reference coverage and final current-input parity remain
unverified; no broad archive scan was repeated or budget increased.


### Targeted native backtest-header question — 2026-12-30

The earlier interrupted broad header read was not retried. Schema/EXPLAIN showed
that run_id lookups use the existing native primary-key index and that the
feature_revision_id/market_revisions_json columns precede result_json. Catalog
keys came from its covering primary-key index. A new bounded attempt selected at
most 100 admitted IDs per batch, with a 2 MB header-byte admission, five-second SQL
budget per batch, 30-second total budget and an authorizer denying all result-body
and non-selected column reads. It opened only the already qualified closed
schema-99 input with mode=ro/immutable=1/query_only; no sidecar or database identity
changed.

That attempt stopped after 494 classified headers in 7,632.237 ms: 490 stored-feature
headers with 88,341 canonical market references and four native no-feature research
headers with four research references. An additional feature reference did not
match either admitted case. Four complete batches and part of the fifth were
classified; no full 2,343-header result is claimed. Private report SHA-256:
f900124a260330b05c8b026a6f4e592df31a5cc2da25643b26747454916c4eb6.
This was an unresolved namespace, not a budget timeout or proven orphan.

A separate concrete question captured one unresolved header only from that fifth
100-key set, using native run/feature PK joins and the same two-column admission:
100 admitted headers total 445,741 bytes, 4.806 ms, unchanged input/no sidecars.
The old batch query had no explicit row ORDER BY, so an exact historical failure
ordinal was not inferred. Context report SHA-256:
e011545ed7876cfb00d15740d226e7f959696ea7925ab6055ea3651fabc01878.
No private run/feature/market identifier or result body is published.

The selected market reference exactly matches the native IWM research pin.
[FinanceEtfHistoricalResearch](../../../src/BigBrain.Api/Finance/FinanceEtfHistoricalResearch.cs)
derives `feature-<checksum-prefix>` in memory and persists the BacktestResult,
without inserting a feature_revisions row. The native ETF scheduler binds that
feature ID to HistoricalLineage.FeatureChecksum and the exact research market pin.
This is a supported derived-feature namespace, separate from both stored canonical
features and research-no-features-v1. Source-disposition report SHA-256:
6dd0535acdf3b3d919b88050c2d55b1c98d123444f33bcbbdbe8fe1c81e550df.
The particular row's lineage/checksum binding has not been read or verified.
The inspected native schema has no separate configuration/HistoricalLineage column;
that binding is retained only inside result_json, which was not opened. A separate
retained proof or applicable bounded reader would be needed for that exact binding.
Complete native-header and logical-reference coverage remain UNKNOWN. No row was
excluded, repaired or materialized, and no further batch or result-body read ran.

### Current qualified-input change after #177

[The delivered #177](https://github.com/T-bear/BigBrain/pull/177) admitted seven
qualified native GovInfo vintage packs, containing 1,118 observation versions,
on application 376d19ed51a1ae6a152ed5bf9bb5bfa35021b36e. Runtime proof SHA-256
37eb10caa77058b280922bcb9eb7aa1fcfd5b2d1649565f5d8568b0c32c09c0f binds the
native import log and all seven selected canonical revisions. This is coverage
of those packs, not a measured whole-database net addition.

Q1-2015's native production revision bls-govinfo-170137cc481dd9ab is exactly the
ID excluded by the old reconstruct.py as its isolated test_revision. That script
and its SHA-256 85f8e5ad31a792fe84d809452c778aba88136003b8a77e68315a22b75a834642
remain unchanged. The old exclusion is valid for that old fixture input only.
The final qualified activation input must reconcile and include all seven admitted
vintages with their actual canonical metadata and artifact lineage; carrying the
old fixture-specific exclusion forward would omit now-admitted Q1 evidence.
That seven-pack update is now verified in a separate schema99 working copy (2027-01-01):
exactly7 candidate,7 revision and1,118 observation rows added, zero native field differences
against the actual readonly export5e492ff7163f2bb1bed0ff36336f484e1efa63fe21f8812bccfe2a37cb1518ad.
Copy SHA-256:6ef7a38d721f2bfe35c0659e888fedbc99984e41423857364b2204e7af366acb;
complete receipt438b686c8f33de95e513c7460b8dbf2344cf874028b624fa7db8054234310226.
The old sealed5bf input was not modified; its full restore/migrate/reopen proofs are reused.
Schema/history/native sequence remained unchanged in this update. It grants no cutover
and does not substitute for final current qualified-state/counter reconciliation under
verified writer stop. [Current source and release plan](../deployment/README.md#finance-145-cutover-preparation--current-b792-baseline-2026-12-30).
The old sealed input and its successful recovery/migration/rollback proofs stay
intact. #145 is source-only; no production cutover defect is asserted or executed.

The owner-approved narrow BB-090 exception permits the named fully reconciled,
independently recoverable qualified schema-99 activation input in place of a new
physical copy of the mixed incumbent. All applicable writer-stop, protected
custody, evidence comparison, isolated migration/restart and same-active-store
binary rollback requirements remain. Original mixed database, FRED material and
PR139 originals stay at their existing paths/custody. Before a separately approved
#145 switch, bind the actual then-deployed predecessor and complete the final
stopped, WAL-visible eligible field/artifact/reference reconciliation and exact
protected-input recovery evidence. The completed #179 maintenance is evidence for
its own window; it does not approve or certify the future #145 writer boundary.

[The phase-3 criteria](../../architecture/finance/master-roadmap.md#approved-ten-phase-waterfall-and-measurable-completion-criteria)
remain open: purpose-qualified coverage and retained history, identity/action/
basis/session/quality and causal lineage, plus measured applicable persistence/
backup/restore/retention. The next concrete recovery dependency is the final
current qualified projection above. Existing corporate-action, identity/quality and coverage limits retain their declared
scope and disposition. The original eight criteria govern this delivery, rather
than all broader Finance backlog work. No original DoD or product requirement is
replaced, and no new gate is introduced.



### #178 delivered and bounded acquisition readback — 2026-12-30

Main/application b7927246951b601221cdcc7b6fd98a7903f55ef7 passed exact main CI
52675834379 (five required jobs PASS, optional package SKIP), ordinary STANDARD
and native/runtime verification. Its release receipt SHA-256 is
1341bb4b13878ce93bbe6328fd80ceba035390da4ced428cb828ae4d29fd18d6;
runtime proof SHA-256 is
db135dad419518beed55d951e1e01840c914a9d8b4324fbb1f86f1c8ea86eac0.
Saved checksums, 18 Google holds/exclusion, bounded WIKI macro classifications,
FRED passivation, authentication denial, empty native Ledger and RESEARCH / 0 SEK /
NONE remained verified; Web and scheduler were unchanged. The journal-path guard
changes no runtime setting, provisions no journal and activates no learning.

The bounded existing read path observed enabled/Healthy cadence, reliable clock,
last successful collection 2026-12-30T00:08:22.3785824Z and latest canonical session
2026-12-29. All eight watchlist instruments reported that latest session and
260 chart points. Response proof SHA-256:
02fbee5122bf1adc28b09f1d037887da536cede66dd8621a51c2129853829b8a.
This credits actual current collection state for DoD 2 without claiming continuous
soak, complete per-instrument archived history or verified zero gaps/corrections.
No provider/acquisition operation was requested by the readback. The existing
BB-165 read-model limitation remains separately visible; it is not a new DoD.

### Original Data Foundation DoD — owner order 2026-12-03

The owner order at 2026-12-03T10:36:20Z, section 14, defines the following eight
criteria for this data-foundation delivery. They are retained here in their
original wording; existing broader Finance backlog items do not replace them.
The assessment credits the dated evidence above and the delivered #179/#177/#178,
including the bounded current-cadence observation. It does not declare all eight
criteria complete.

| Original approved criterion | Current bounded evidence and explicit remainder |
| --- | --- |
| 1. Befintliga historiska dataset inventeras, valideras och nyttjas där lämpliga. | Existing WIKI, Alpaca, EODHD and permitted macro inventories, source checks, replay and #177 runtime use are credited. Google remains held and Yahoo quarantined. The exact final #145 activation input is not yet reconciled. |
| 2. Finance får längre historik, bredare instrumentunderlag och fungerande kontinuerlig datainsamling. | Delivered WIKI/Alpaca historical breadth and existing EODHD acquisition evidence remain valid for their declared scopes. #177 adds qualified macro-vintage coverage. The #178 bounded readback found enabled/Healthy cadence and the latest session on all eight instruments; it does not certify uninterrupted collection or universal universe/horizon completeness. |
| 3. Yahoo Finance omprövas och EODHD, Alpaca samt relevanta kostnadsfria bibliotek utvärderas och nyttjas där konkret värde tillförs. | Existing provider decisions and bounded EODHD/Alpaca use are reused. Yahoo remains explicitly unqualified; no restriction is bypassed. A new library/provider is not introduced merely to add a check. |
| 4. Historiska priser, utdelningar, aktiesplittar, valutor och makrodata hanteras korrekt utifrån tillgängligt underlag. | Existing price/FX and bounded issuer/action proofs are credited; seven #177 vintages are verified in runtime. Unknown rates/curve and unsupported uses remain explicit. #145/schema-100 action integration and final qualified recovery admission remain pending. Missing source evidence is not inferred. |
| 5. Analys- och forskningsmotorerna kan faktiskt använda kvalificerade historiska data. | Delivered qualified historical replays and #177 WIKI regime selections show actual bounded use. Saved positive/negative history is retained. This does not claim or activate unrestricted local-model learning. |
| 6. Befintlig arkitektur, forskningshistorik, samtliga 19 produktkrav och alla 15 Snowball- och portföljkrav bevaras. | All 34 requirements and architecture remain unchanged; #179 closure verified the same 17 research-history rows, and #177 verified saved checksums. Original mixed database, FRED and PR139 custody are preserved. The accepted #183 evidence checkpoint changed only canonical documentation; current #145 preparation is tracked separately in the deployment plan. |
| 7. Relevanta tester, CI, merge, driftsättning och faktisk driftverifiering genomförs inom befintliga mandat. | #179, #177 and #178 have completed release/runtime evidence. #145 is source-only with credited isolated proofs; applicable final reconciliation, release and separately approved cutover remain. |
| 8. Ingen ny kostnad, onödig komplexitet, omskrivning eller administrativ grind införs. | RESEARCH / 0 SEK / NONE. Existing readers, manifests, runbooks and full isolated recovery proofs are reused. The new isolated seven-pack copy addresses the observed missing native GovInfo fields; bounded EODHD key/state reads address the observed currentness gap. These required preparations do not imply repeating the full restoration or old event archive scans, adding a provider/dependency, or creating another owner-acceptance gate. |

> DoD avser den aktuella datagrundsleveransen, inte fullständig implementation av hela Finance. Redovisa uttryckligen kriterier som inte kan uppfyllas. Begränsningar får inte döljas genom omdefinition av DoD.

The complete eight-criterion delivery is not declared PASS here. The concrete
remaining phase-3 recovery work is the current eligible projection and final
#145 reconciliation/release described above, together with the declared existing
identity/action/quality and coverage dispositions. Existing unsupported identity/action/quality and coverage limitations
must keep their declared scope and disposition. No dependent phase is closed or
activated by a green documentation check.
