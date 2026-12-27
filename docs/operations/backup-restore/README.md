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
with the read-only STANDARD command below. The source plan requires #179 as its predecessor.
The input directory is the protected schema-99 rehearsal and its existing migration receipts.

```bash
python3 scripts/deploy-standard.py --revision <candidate-sha> --finance-corporate-actions-plan \
  --source-plan --finance-qualified-recovery <private-recovery-directory>
```

The check binds the isolated receipt only. The final reconciliation and the production
predecessor are verified separately under the release conditions above.

The production switch requires separate owner approval and the existing release checks.
The generic BB-090 rule above continues to apply to every other migration.

Meal planner, shopping list, calendar, settings and lifecycle have named volumes but no
approved restore drill. Sentinel socket state is ephemeral. Any operator-created EODHD copy must retain exact provider and
provenance identity; no automatic cancellation deletion deadline applies
under issue #61, and BB-085 does not authorize making a new copy.

Grundstruktur. Ingen procedur är godkänd ännu; framtida runbooks ska skilja onlinebackup, restoretest, retention och moduldata.
