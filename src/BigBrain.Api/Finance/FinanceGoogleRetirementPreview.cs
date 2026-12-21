using System.Diagnostics;
using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

// Preparatory metadata inventory only. No store constructor, configuration, file custody or mutation.
internal sealed class FinanceGoogleRetirementPreview
{
    internal const string Command = "finance-google-retirement-preview";
    internal const string Workbook = "owner-drop-9ed0c61e407dabaefa708b27";
    internal const string Csv = "owner-drop-4891dca5274b57ca303e8d0d";
    internal const string LegacyRun = "backtest-75a9d3296e3f9228";
    internal const string LegacyRevision = "research-a7f1880044c83ede";
    internal const string LegacyCampaign = "campaign-cac9adb016ada14f";
    internal const int MaximumJsonBytes = 262_144;
    private const int MaximumRows = 10_000;
    private const int MaximumMetadataBytes = 8_388_608;
    internal const int MaximumConfigurationHeaderBytes = 32_768;
    internal const int MaximumConfigurationHeaderTotalBytes = 16_777_216;
    private const int MaximumConfigurationHeaders = 2_500;
    internal const string RetainedConfigurationRelation = "backtest_runs.result_json.configuration:retainedNativeHeaders";
    private static readonly JsonSerializerOptions OutputJson = new(JsonSerializerDefaults.Web) { WriteIndented = true };
    internal sealed record Identity(string Source, string ArtifactSha256);
    internal sealed record Source(string CandidateId, string PersistedSource, string ArtifactSha256,
        string State, string? CanonicalRevisionId, long FileReferences, long CorporateActionRows);
    internal sealed record Dataset(string RevisionId, string CandidateId, string SourceClaim, string ArtifactSha256,
        string WorkbookSha256, string DatasetFingerprint, string OwnerDecisionEvidence, long CatalogCount, long StoredCount, bool CanonicalPromoted, long CanonicalRows, long CanonicalRevisions);
    internal sealed record Relation(string Table, string Identity, string[] References, long Count, string? Checksum = null, string? State = null);
    internal sealed record FileReference(string CandidateId, string LocatorSha256, long SizeBytes, string Sha256);
    internal sealed record CampaignDisposition(string CampaignId, long Attempts, long Inconclusive, long Robust, long Unknown);
    internal sealed record Decision(string Status, string ScopeSha256, bool ExecutionAuthorized, bool CopyRestoreSafe);
    internal sealed record Report(string Status, string Coverage, int SchemaVersion, Source[] Sources,
        Dataset[] Datasets, Relation[] Relations, string[] CheckedRelations, string[] Unverified, string[] Findings,
        FileReference[] Files, CampaignDisposition[] CampaignDispositions, Decision Decision);

    private readonly SqliteConnection connection;
    private readonly List<Relation> relations = [];
    private readonly List<FileReference> files = [];
    private readonly List<CampaignDisposition> dispositions = [];
    private readonly HashSet<string> checkedRelations = new(StringComparer.Ordinal);
    private readonly HashSet<string> inspectedTables = new(StringComparer.Ordinal);
    private readonly List<string> unverified = [
        "Raw custody, source/drop markers, staged files, prior copies and all backups: metadata plan only; not opened or reverified.",
        "UninspectedColumns:backtest_runs.result_json (known legacy run and all content after retained configuration headers); robustness_evaluations.result_json outside the native identity, plan lineage and run-reference fields; backtest_catalog_projection.summary_json outside the four native identity/lineage fields; other unlisted columns.",
        "Further transitive/encoded references and unknown schema extensions: unverified; listed relations are not a complete closure.",
        "SQLite deleted pages/WAL custody and erasure: not assessed; no deletion or copy safety conclusion."
    ];
    private readonly List<string> findings = [];
    private int metadataBytes;
    private int rowsRead;
    private FinanceGoogleRetirementPreview(SqliteConnection connection) => this.connection = connection;

    internal static bool IsCommand(string[] args) => args.Length > 0 && args[0].StartsWith("finance-google-retirement", StringComparison.Ordinal);

    internal static int Run(string[] args, TextWriter output)
    {
        try
        {
            if (args.Length != 6 || args[0] != Command) throw new ArgumentException("Expected explicit STORE and two exact source/hash pairs.", nameof(args));
            var report = Read(args[1], new(args[2], args[3]), new(args[4], args[5]));
            output.WriteLine(JsonSerializer.Serialize(report, OutputJson));
            return report.Findings.Length == 0 ? 0 : 2;
        }
        catch (Exception e) when (e is ArgumentException or IOException or InvalidDataException or SqliteException or JsonException or InvalidOperationException or FormatException or OverflowException or UnauthorizedAccessException)
        {
            // No path, configuration, payload or exception text in output.
            output.WriteLine(JsonSerializer.Serialize(new
            {
                status = "PreviewUnavailable",
                coverage = "Unverified",
                reason = e is ArgumentException ? "ExpectedCommandStoreAndTwoSourceSha256Pairs" : "IdentitySchemaOrReadBoundNotVerified"
            }, OutputJson));
            return 1;
        }
    }

    internal static Report Read(string store, Identity workbook, Identity csv, Action<SqliteConnection>? snapshotTestHook = null)
    {
        if (string.IsNullOrWhiteSpace(store) || !File.Exists(store) || !ValidIdentity(workbook) || !ValidIdentity(csv))
            throw new InvalidDataException("Existing STORE and exact source/artifact identities required.");
        using var c = new SqliteConnection(new SqliteConnectionStringBuilder
        { DataSource = Path.GetFullPath(store), Mode = SqliteOpenMode.ReadOnly, Pooling = false, DefaultTimeout = 1 }.ToString());
        c.Open();
        SQLitePCL.raw.sqlite3_limit(c.Handle, SQLitePCL.raw.SQLITE_LIMIT_LENGTH, MaximumJsonBytes * 3);
        using (var setup = c.CreateCommand())
        {
            setup.CommandText = "PRAGMA query_only=ON; PRAGMA trusted_schema=OFF; PRAGMA temp_store=MEMORY; BEGIN DEFERRED;";
            setup.ExecuteNonQuery();
        }
        var watch = Stopwatch.StartNew();
        var steps = 0;
        int CheckCatalogBudget(object? _) => ++steps > 50_000 || watch.Elapsed > TimeSpan.FromSeconds(30) ? 1 : 0;
        SQLitePCL.raw.sqlite3_progress_handler(c.Handle, 1000, CheckCatalogBudget, null);

        HashSet<string> InspectFeatureSources(FinanceGoogleRetirementPreview preview, HashSet<string> revisionIds)
        {
            // The unindexed row scan has its own budget and shares the original read snapshot.
            watch.Stop();
            var featureWatch = Stopwatch.StartNew();
            var featureSteps = 0;
            SQLitePCL.raw.sqlite3_progress_handler(c.Handle, 1000,
                _ => ++featureSteps > 50_000 || featureWatch.Elapsed > TimeSpan.FromSeconds(10) ? 1 : 0, null);
            try { return preview.Direct("feature_values", "revision_id", "source_revision_id", revisionIds); }
            finally
            {
                watch.Start();
                SQLitePCL.raw.sqlite3_progress_handler(c.Handle, 1000, CheckCatalogBudget, null);
            }
        }
        try
        {
            // This first read establishes the snapshot, including for all subsequent schema checks.
            var version = FinanceSchemaCompatibility.Version(c);
            if (version < FinanceSchemaMigrator.LatestVersion) throw new InvalidDataException("Unsupported schema.");
            snapshotTestHook?.Invoke(c);
            return new FinanceGoogleRetirementPreview(c).Inspect(version, workbook, csv, InspectFeatureSources);
        }
        finally { SQLitePCL.raw.sqlite3_progress_handler(c.Handle, 0, null, null); }
        // Closing the connection ends the read transaction; no checkpoint or journal-mode change.
    }

    private static bool ValidIdentity(Identity identity) =>
        identity.Source is "OWNER-DROP-UNKNOWN" or "Google Finance / GOOGLEFINANCE" or "Google Finance" or "GOOGLEFINANCE"
        && Hash(identity.ArtifactSha256);
    private static bool Hash(string value) => value.Length == 71 && value.StartsWith("sha256:", StringComparison.Ordinal) && value[7..].All(x => x is >= '0' and <= '9' or >= 'a' and <= 'f');

    private Report Inspect(int version, Identity workbook, Identity csv,
        Func<FinanceGoogleRetirementPreview, HashSet<string>, HashSet<string>> inspectFeatureSources)
    {
        var sources = new[] { VerifySource(Workbook, workbook), VerifySource(Csv, csv) };
        var tables = Rows("sqlite_master", "name", "type='table' AND name NOT LIKE 'sqlite_%'");
        InspectLearningRoots();
        foreach (var row in Rows("dataset_candidates", "candidate_id", "artifact_sha256 IN ($a,$b)", workbook.ArtifactSha256, csv.ArtifactSha256))
            if (row[0] != Workbook && row[0] != Csv) findings.Add("SourceExpansion:artifactAlsoReferencedByCandidate:" + row[0]);
        foreach (var row in Rows("research_dataset_revisions", "revision_id,candidate_id", "artifact_sha256 IN ($a,$b)", workbook.ArtifactSha256, csv.ArtifactSha256))
            if (row[1] != Workbook) findings.Add("SourceExpansion:artifactAlsoReferencedByResearchRevision:" + row[0]);
        var datasets = new List<Dataset>();
        var revisionIds = new HashSet<string>(StringComparer.Ordinal);
        var heldRevisions = Rows("research_dataset_revisions", "revision_id,candidate_id,source_claim,artifact_sha256,workbook_sha256,dataset_fingerprint,owner_decision_evidence,observation_count,canonical_promoted",
            "candidate_id IN ($a,$b)", Workbook, Csv);
        foreach (var row in heldRevisions)
        {
            if (row[1] != Workbook || row[3] != workbook.ArtifactSha256 ||
                row[2] is not ("Google Finance / GOOGLEFINANCE" or "Google Finance" or "GOOGLEFINANCE") ||
                !Hash(row[4]) || !Hash(row[5]) || row[6] != FinanceDatasetIntakeStore.OwnerWorkbookDecisionEvidence)
                throw new InvalidDataException("Research source/artifact mismatch.");
            revisionIds.Add(row[0]);
        }

        // Scan canonical observation metadata once, even without a standalone revision_id index.
        var revisionFilter = JsonSerializer.Serialize(revisionIds.Order(StringComparer.Ordinal));
        var storedCounts = CountByRevision("research_dataset_observations", revisionFilter);
        var canonicalCounts = CountByRevision("observations", revisionFilter);
        var canonicalRevisionCounts = CountByRevision("revisions", revisionFilter);
        foreach (var row in heldRevisions)
        {
            var revision = row[0];
            var count = storedCounts.GetValueOrDefault(revision);
            var canonicalRows = canonicalCounts.GetValueOrDefault(revision);
            var canonicalRevisions = canonicalRevisionCounts.GetValueOrDefault(revision);
            var promoted = row[8] != "0";
            if (promoted) findings.Add("CanonicalPromotion:research_dataset_revisions:" + revision);
            datasets.Add(new(revision, row[1], row[2], row[3], row[4], row[5], row[6], Number(row[7]), count,
                promoted, canonicalRows, canonicalRevisions));
            if (count != Number(row[7])) findings.Add("ObservationCountDrift:" + revision);
            if (canonicalRows != 0 || canonicalRevisions != 0)
                findings.Add("CanonicalReference:" + revision);
        }
        if (datasets.Count != 18 || datasets.Sum(x => x.CatalogCount) != 154_345 || !revisionIds.Contains(LegacyRevision) ||
            datasets.Select(x => x.WorkbookSha256).Distinct(StringComparer.Ordinal).Count() != 1)
            findings.Add("SourceScopeDrift:expected18WorkbookRevisions154345ObservationsIncludingLegacyRevision");
        foreach (var hash in datasets.Select(x => x.WorkbookSha256).Distinct(StringComparer.Ordinal))
            if (Count("dataset_candidate_files", "candidate_id=$a AND sha256=$b", Workbook, hash) == 0)
                findings.Add("UnverifiedExtractedWorkbookArtifactReference");

        InspectBacktestCatalogLineage();
        InspectRobustnessResultLineage();

        // Only explicit lineage metadata is selected; retained configuration headers are read separately below.
        var runIds = JsonLineage("backtest_runs", "run_id", "market_revisions_json", revisionIds,
            "feature_revision_id", [], LegacyRun);
        if (checkedRelations.Contains("backtest_runs.market_revisions_json:knownRun") && !runIds.Contains(LegacyRun))
            findings.Add("LegacyRunMissingOrUnlinked");
        AddRunCounts(runIds);

        var featureIds = JsonLineage("feature_revisions", "revision_id", "source_revisions_json", revisionIds);
        // Include row-level sources before resolving dependants of a feature revision.
        featureIds.UnionWith(inspectFeatureSources(this, revisionIds));
        var additionalRuns = JsonLineage("backtest_runs", "run_id", "market_revisions_json", revisionIds,
            "feature_revision_id", featureIds, excludeRunId: LegacyRun);
        if (additionalRuns.Count > 0) findings.Add("DependencyDrift:additionalBacktestRuns");
        AddRunCounts(additionalRuns);
        runIds.UnionWith(additionalRuns);
        var evaluationIds = JsonLineage("robustness_evaluations", "evaluation_id", "market_revisions_json", revisionIds, "feature_revision_id", featureIds);
        evaluationIds.UnionWith(Direct("robustness_run_references", "evaluation_id", "run_id", runIds));
        var predictions = Direct("shadow_predictions", "prediction_id", "source_revision_id", revisionIds);
        predictions.UnionWith(Direct("shadow_predictions", "prediction_id", "feature_revision_id", featureIds));
        var outcomes = Direct("shadow_outcomes", "outcome_id", "source_revision_id", revisionIds);
        outcomes.UnionWith(Direct("shadow_outcomes", "outcome_id", "prediction_id", predictions));
        InspectExperiments(evaluationIds);
        var targets = new HashSet<string>(revisionIds, StringComparer.Ordinal) { Workbook, Csv };
        targets.UnionWith(featureIds); targets.UnionWith(runIds); targets.UnionWith(evaluationIds); targets.UnionWith(predictions); targets.UnionWith(outcomes);
        var campaigns = MetadataReferences("research_campaigns", "campaign_id", ["definition_json", "results_json"], targets);
        if (checkedRelations.Contains("research_campaigns.definition_json+results_json") && !campaigns.Contains(LegacyCampaign))
            findings.Add("LegacyCampaignMissingOrUnlinked");
        if (campaigns.Any(x => x != LegacyCampaign)) findings.Add("DependencyDrift:additionalCampaigns");
        targets.UnionWith(campaigns);
        targets.Add(LegacyRun);
        targets.Add(LegacyCampaign);
        targets.Add(LegacyRevision);
        InspectEmbeddedReferences(targets);
        InspectRetainedConfigurations(targets);
        if (featureIds.Count > 0 || evaluationIds.Count > 0 || predictions.Count > 0 || outcomes.Count > 0)
            findings.Add("DependencyDrift:featureRobustnessOrShadowReferences");
        foreach (var row in tables)
            if (!inspectedTables.Contains(row[0]) && row[0] != "finance_schema_migrations")
                unverified.Add("UninspectedTable:" + row[0]);
        return new("PREVIEW", "PartialExactRelationsOnly", version, sources, datasets.ToArray(), relations.ToArray(),
            checkedRelations.Order(StringComparer.Ordinal).ToArray(), unverified.ToArray(), findings.Distinct(StringComparer.Ordinal).ToArray(),
            files.ToArray(), dispositions.ToArray(), BuildDecision(sources, datasets));
    }

    private void InspectBacktestCatalogLineage()
    {
        TryRelation("backtest_catalog_projection.summary_json:nativeLineage", () =>
        {
            // SQLite reads the four identity fields. Only identifiers of discrepant rows leave the query.
            const string projection = "backtest_catalog_projection";
            foreach (var row in Rows(projection, "run_id", $"""
                CASE
                    WHEN error IS NOT NULL OR summary_json IS NULL
                         OR length(CAST(summary_json AS BLOB))>{MaximumJsonBytes} THEN 1
                    WHEN json_valid(summary_json)=0 THEN 1
                    WHEN json_type(summary_json)<>'object'
                         OR json_type(summary_json,'$.marketRevisionIds') IS NOT 'array' THEN 1
                    WHEN (SELECT count(*) FROM json_each({projection}.summary_json)
                          WHERE lower(key) IN ('runid','checksum','featurerevisionid','marketrevisionids'))<>4 THEN 1
                    ELSE NOT EXISTS (
                        SELECT 1 FROM backtest_runs r
                        WHERE r.run_id={projection}.run_id AND r.checksum={projection}.checksum
                          AND json_extract({projection}.summary_json,'$.runId')=r.run_id
                          AND json_extract({projection}.summary_json,'$.checksum')=r.checksum
                          AND json_extract({projection}.summary_json,'$.featureRevisionId')=r.feature_revision_id
                          AND json_extract({projection}.summary_json,'$.marketRevisionIds')=r.market_revisions_json
                    )
                END
                """))
                findings.Add("BacktestCatalogLineageMismatch:" + row[0]);
        });
        TryRelation("backtest_catalog_projection.run_id:nativeCoverage", () =>
        {
            foreach (var row in Rows("backtest_runs", "run_id", """
                NOT EXISTS (SELECT 1 FROM backtest_catalog_projection p WHERE p.run_id=backtest_runs.run_id)
                """))
                findings.Add("BacktestCatalogProjectionMissing:" + row[0]);
        });
    }

    private void InspectRobustnessResultLineage()
    {
        TryRelation("robustness_evaluations.result_json:nativeLineage", () =>
        {
            foreach (var row in Rows("robustness_evaluations", "evaluation_id", $"""
                CASE
                    WHEN length(CAST(result_json AS BLOB))>{MaximumJsonBytes} OR json_valid(result_json)=0 THEN 1
                    WHEN json_type(result_json)<>'object'
                         OR json_type(result_json,'$.plan') IS NOT 'object'
                         OR json_type(result_json,'$.plan.marketRevisionIds') IS NOT 'array'
                         OR json_type(result_json,'$.underlyingRunIds') IS NOT 'array' THEN 1
                    WHEN (SELECT count(*) FROM json_each(robustness_evaluations.result_json)
                          WHERE lower(key) IN ('evaluationid','checksum','plan','underlyingrunids'))<>4
                         OR (SELECT count(*) FROM json_each(robustness_evaluations.result_json,'$.plan')
                             WHERE lower(key) IN ('featurerevisionid','marketrevisionids'))<>2 THEN 1
                    WHEN json_extract(result_json,'$.evaluationId') IS NOT evaluation_id
                         OR json_extract(result_json,'$.checksum') IS NOT checksum
                         OR json_extract(result_json,'$.plan.featureRevisionId') IS NOT feature_revision_id
                         OR json_extract(result_json,'$.plan.marketRevisionIds') IS NOT market_revisions_json THEN 1
                    WHEN EXISTS (
                        SELECT value FROM json_each(robustness_evaluations.result_json,'$.underlyingRunIds')
                        EXCEPT SELECT r.run_id FROM robustness_run_references r
                               WHERE r.evaluation_id=robustness_evaluations.evaluation_id
                    ) OR EXISTS (
                        SELECT r.run_id FROM robustness_run_references r
                        WHERE r.evaluation_id=robustness_evaluations.evaluation_id
                        EXCEPT SELECT value FROM json_each(robustness_evaluations.result_json,'$.underlyingRunIds')
                    ) THEN 1
                    ELSE EXISTS (
                        SELECT 1 FROM json_tree(robustness_evaluations.result_json) ref
                        WHERE lower(ref.key) IN ('runid','trainrunid','testrunid','validationrunid','selectedholdoutrunid')
                          AND ref.type<>'null'
                          AND (ref.type<>'text' OR NOT EXISTS (
                              SELECT 1 FROM robustness_run_references r
                              WHERE r.evaluation_id=robustness_evaluations.evaluation_id AND r.run_id=ref.value
                          ))
                    )
                END
                """))
                findings.Add("RobustnessResultLineageMismatch:" + row[0]);
        });
    }

    private void InspectLearningRoots()
    {
        TryRelation("learning_governance.snapshot_json:emptyNativeSeed", () =>
        {
            var empty = LearningLedgerSnapshot.Empty;
            var expected = JsonSerializer.Serialize(empty, JsonSerializerOptions.Web);
            var rows = Rows("learning_governance", "singleton", $"""
                singleton=1 AND version='{LearningLedgerSnapshot.Contract}' AND checksum=$a AND
                CASE WHEN length(CAST(snapshot_json AS BLOB))=length(CAST($b AS BLOB))
                    THEN snapshot_json=$b ELSE 0 END
                """, LearningIdentity.Hash(empty), expected, limit: 1);
            if (rows.Count != 1) throw new InvalidDataException("Unverified native learning seed.");
        });
        foreach (var table in new[] { "learning_finite_session", "recurring_research_program" })
            TryRelation(table + ".snapshot_json:emptyTable", () =>
            {
                if (Rows(table, "singleton", limit: 1).Count != 0)
                    throw new InvalidDataException("Nonempty learning storage requires separate lineage review.");
            });
    }

    private Source VerifySource(string id, Identity expected)
    {
        var rows = Rows("dataset_candidates", "candidate_id,source,artifact_sha256,state,canonical_revision_id,hosting_platform", "candidate_id=$a", id);
        if (rows.Count != 1 || rows[0][1] != expected.Source || rows[0][2] != expected.ArtifactSha256 ||
            rows[0][5] != "Owner-controlled local drop" || rows[0][3] != (id == Workbook ? "ManualReviewRequired" : "Rejected"))
            throw new InvalidDataException("Candidate identity mismatch.");
        if (rows[0][4].Length != 0) findings.Add("CanonicalPromotion:dataset_candidates:" + id);
        var files = Count("dataset_candidate_files", "candidate_id=$a AND sha256=$b", id, expected.ArtifactSha256);
        if (files == 0) throw new InvalidDataException("Artifact reference missing.");
        foreach (var row in Rows("dataset_candidate_files", "path,size_bytes,sha256", "candidate_id=$a", id))
        {
            if (!Hash(row[2]) || Number(row[1]) < 0) throw new InvalidDataException("Invalid file metadata.");
            this.files.Add(new(id, Digest(row[0]), Number(row[1]), row[2]));
        }
        return new(id, rows[0][1], rows[0][2], rows[0][3], rows[0][4].Length == 0 ? null : rows[0][4], files, Count("dataset_corporate_actions", "candidate_id=$a", id));
    }

    private void AddRunCounts(HashSet<string> runIds)
    {
        foreach (var table in new[] { "backtest_events", "backtest_fills", "backtest_equity", "backtest_catalog_projection", "backtest_catalog_pending" })
            foreach (var id in runIds.Order(StringComparer.Ordinal))
            {
                var count = Count(table, "run_id=$a", id);
                relations.Add(new(table, id, [id], count));
                var expected = table switch { "backtest_events" => 6253, "backtest_fills" => 1, "backtest_equity" => 3126, "backtest_catalog_projection" => 1, _ => 0 };
                if (id == LegacyRun && count != expected) findings.Add("LegacyRunCountDrift:" + table);
            }
    }

    private HashSet<string> JsonLineage(string table, string key, string json, HashSet<string> targets,
        string? directColumn = null, HashSet<string>? directTargets = null, string? onlyRunId = null,
        string? excludeRunId = null)
    {
        var result = new HashSet<string>(StringComparer.Ordinal);
        var relation = table + "." + json + (onlyRunId is null ? "" : ":knownRun");
        var filter = onlyRunId is not null ? key + "=$a" : excludeRunId is not null ? key + "<>$a" : "1=1";
        var lineage = table + "." + json;
        var directMatch = directColumn is null ? "0" :
            directColumn + " IN (SELECT value FROM json_each($b, '$.features'))";
        var suspects = $"""
            CASE
                WHEN {lineage} IS NULL OR length(CAST({lineage} AS BLOB))>{MaximumJsonBytes} THEN 1
                WHEN json_valid({lineage})=0 THEN 1
                WHEN json_type({lineage})<>'array' THEN 1
                WHEN EXISTS (SELECT 1 FROM json_each({lineage}) AS source
                             WHERE source.type<>'text' OR source.value IN (SELECT value FROM json_each($b, '$.markets'))) THEN 1
                ELSE {directMatch}
            END
            """;
        var identities = JsonSerializer.Serialize(new { markets = targets, features = directTargets });
        TryRelation(relation, () =>
        {
            // Keep malformed metadata visible while leaving unrelated lineage arrays in SQLite.
            foreach (var row in Rows(table, key + "," + BoundedJson(json) + (directColumn is null ? "" : "," + directColumn) + ",checksum",
                         filter + " AND " + suspects, onlyRunId ?? excludeRunId, identities))
            {
                using var document = Parse(row[1]);
                if (document.RootElement.ValueKind != JsonValueKind.Array || document.RootElement.EnumerateArray().Any(x => x.ValueKind != JsonValueKind.String))
                    throw new InvalidDataException("Unsupported lineage JSON.");
                var references = document.RootElement.EnumerateArray().Select(x => x.GetString()!).ToArray();
                if (!references.Any(targets.Contains) && !(directColumn is not null && directTargets!.Contains(row[2]))) continue;
                result.Add(row[0]);
                if (references.Any(x => !targets.Contains(x))) findings.Add("MixedOrExpandedSources:" + table + ":" + row[0]);
                if (table == "backtest_runs" && row[0] == LegacyRun &&
                    (references.Length != 1 || references[0] != LegacyRevision || row[2] != "research-no-features-v1"))
                    findings.Add("LegacyRunLineageDrift");
                relations.Add(new(table, row[0], directColumn is null ? references : references.Append(row[2]).ToArray(), 1, row[^1]));
            }
        });
        return result;
    }

    private HashSet<string> Direct(string table, string key, string column, HashSet<string> targets)
    {
        var result = new HashSet<string>(StringComparer.Ordinal);
        TryRelation(table + "." + column, () =>
        {
            // Grouping reads identity columns only, even when the row also contains protected values.
            foreach (var row in Rows(table, key + "," + column + ",COUNT(*)",
                         column + " IN (SELECT value FROM json_each($a)) GROUP BY " + key + "," + column,
                         JsonSerializer.Serialize(targets.Order(StringComparer.Ordinal))))
            { result.Add(row[0]); relations.Add(new(table, row[0], [row[1]], Number(row[2]))); }
        });
        return result;
    }

    private HashSet<string> MetadataReferences(string table, string key, string[] columns, HashSet<string> targets)
    {
        var found = new HashSet<string>(StringComparer.Ordinal);
        TryRelation(table + "." + string.Join('+', columns), () =>
        {
            foreach (var row in Rows(table, key + "," + string.Join(',', columns.Select(BoundedJson)) + ",checksum,status"))
            {
                var matches = new HashSet<string>(StringComparer.Ordinal);
                var sourceReferences = new HashSet<string>(StringComparer.Ordinal);
                using var definition = Parse(row[1]);
                using var results = Parse(row[2]);
                // ResearchCampaignDefinition / ResearchCampaignResult: only declared identity fields.
                if (definition.RootElement.ValueKind != JsonValueKind.Object || results.RootElement.ValueKind != JsonValueKind.Array)
                    throw new InvalidDataException("Unsupported campaign metadata.");
                if (definition.RootElement.TryGetProperty("datasetRevisionIds", out var ids))
                    foreach (var id in StringArray(ids)) sourceReferences.Add(id);
                long attempts = results.RootElement.GetArrayLength(), inconclusive = 0, robust = 0, unknown = 0;
                var runReferences = new HashSet<string>(StringComparer.Ordinal);
                foreach (var result in results.RootElement.EnumerateArray())
                {
                    if (result.ValueKind != JsonValueKind.Object || !result.TryGetProperty("datasetRevisionId", out var revision) ||
                        revision.ValueKind != JsonValueKind.String) throw new InvalidDataException("Unsupported campaign result identity.");
                    sourceReferences.Add(revision.GetString()!);
                    if (result.TryGetProperty("backtestRunId", out var run) && run.ValueKind != JsonValueKind.Null)
                    {
                        if (run.ValueKind != JsonValueKind.String) throw new InvalidDataException("Unsupported campaign run identity.");
                        runReferences.Add(run.GetString()!);
                    }
                    var disposition = ReadDisposition(result);
                    if (disposition == ResearchCampaignDisposition.InconclusiveNotEvaluable) inconclusive++;
                    if (disposition == ResearchCampaignDisposition.RobustCandidate) robust++;
                    if (disposition is null) unknown++;
                }
                matches.UnionWith(sourceReferences.Where(targets.Contains));
                matches.UnionWith(runReferences.Where(targets.Contains));
                if (matches.Count == 0) continue;
                found.Add(row[0]);
                if (table == "research_campaigns")
                {
                    if (sourceReferences.Any(x => !targets.Contains(x))) findings.Add("MixedOrExpandedSources:" + table + ":" + row[0]);
                    if (row[0] == LegacyCampaign && sourceReferences.Count != 8) findings.Add("LegacyCampaignSourceCountDrift");
                    if (row[0] == LegacyCampaign && (attempts != 24 || row[^1] != "Completed")) findings.Add("LegacyCampaignDispositionDrift");
                    matches.UnionWith(sourceReferences);
                    matches.UnionWith(runReferences);
                    dispositions.Add(new(row[0], attempts, inconclusive, robust, unknown));
                    if (unknown != 0) unverified.Add("UnverifiedCampaignDisposition:" + row[0]);
                    if (row[0] == LegacyCampaign && (inconclusive != 24 || robust != 0 || runReferences.Any(x => !targets.Contains(x))))
                        findings.Add("LegacyCampaignDispositionDrift");
                }
                relations.Add(new(table, row[0], matches.Order(StringComparer.Ordinal).ToArray(), attempts, row[^2], row[^1]));
                if (table != "research_campaigns") findings.Add("DependencyDrift:" + table + ":" + row[0]);
            }
        });
        return found;
    }

    private static string[] StringArray(JsonElement value)
    {
        if (value.ValueKind != JsonValueKind.Array || value.EnumerateArray().Any(x => x.ValueKind != JsonValueKind.String))
            throw new InvalidDataException("Unsupported identity array.");
        return value.EnumerateArray().Select(x => x.GetString()!).ToArray();
    }

    private void InspectRetainedConfigurations(HashSet<string> targets)
    {
        TryRelation(RetainedConfigurationRelation, () =>
        {
            // Stored lineage metadata and header I/O have separate bounded allowances.
            var rows = Rows("backtest_runs", "rowid,run_id,checksum," + BoundedJson("market_revisions_json"),
                "run_id<>$a ORDER BY rowid", LegacyRun, limit: MaximumConfigurationHeaders, configurationMetadata: true);
            if (rows.Count > MaximumConfigurationHeaders) throw new InvalidDataException("Header row bound exceeded.");
            var bytes = 0;
            foreach (var row in rows)
            {
                using var markets = Parse(row[3]);
                using var blob = new SqliteBlob(connection, "backtest_runs", "result_json", Number(row[0]), readOnly: true);
                using var header = ReadConfigurationHeader(blob, ref bytes);
                var root = header.RootElement;
                var configuration = root.GetProperty("configuration");
                // Exact native spelling and one unambiguous lineage field; unknown casing is unsupported.
                var marketFields = configuration.EnumerateObject()
                    .Where(x => x.Name.Equals("marketRevisionIds", StringComparison.OrdinalIgnoreCase)).ToArray();
                if (root.GetProperty("runId").GetString() != row[1] || root.GetProperty("checksum").GetString() != row[2] ||
                    marketFields.Length != 1 || marketFields[0].Name != "marketRevisionIds" ||
                    !StringArray(marketFields[0].Value).SequenceEqual(StringArray(markets.RootElement), StringComparer.Ordinal))
                    throw new InvalidDataException("Native header metadata mismatch.");
                var matches = new HashSet<string>(StringComparer.Ordinal);
                FindConfigurationReferences(configuration, targets, matches);
                if (matches.Count == 0) continue;
                relations.Add(new(RetainedConfigurationRelation, row[1], matches.Order(StringComparer.Ordinal).ToArray(), 1, row[2]));
                findings.Add("DependencyDrift:retainedBacktestConfiguration:" + row[1]);
            }
        });
    }

    // Read exactly through the third property's closing brace, without buffering any result-body suffix.
    // The native writer uses this fixed order. Validate each name before reading its value.
    internal static JsonDocument ReadConfigurationHeader(Stream blob, ref int totalBytes)
    {
        var buffer = new byte[MaximumConfigurationHeaderBytes + 1];
        var count = 0;
        var single = new byte[1];
        var total = totalBytes;
        byte ReadByte()
        {
            if (count == MaximumConfigurationHeaderBytes || total >= MaximumConfigurationHeaderTotalBytes)
                throw new InvalidDataException("Configuration header byte bound exceeded.");
            if (blob.Read(single, 0, 1) != 1) throw new InvalidDataException("Incomplete configuration header.");
            total++;
            return buffer[count++] = single[0];
        }
        byte Next()
        {
            byte value;
            do { value = ReadByte(); } while (value is (byte)' ' or (byte)'\t' or (byte)'\r' or (byte)'\n');
            return value;
        }
        void Expect(byte value)
        {
            if (Next() != value) throw new InvalidDataException("Unsupported configuration header.");
        }
        string ReadString()
        {
            Expect((byte)'"');
            var start = count - 1;
            while (true)
            {
                var value = ReadByte();
                if (value == (byte)'\\') { ReadByte(); continue; }
                if (value == (byte)'"') break;
            }
            return JsonSerializer.Deserialize<string>(buffer.AsSpan(start, count - start))!;
        }
        try
        {
            Expect((byte)'{');
            foreach (var name in new[] { "runId", "checksum", "configuration" })
            {
                if (name != "runId") Expect((byte)',');
                if (ReadString() != name) throw new InvalidDataException("Unsupported configuration header order.");
                Expect((byte)':');
                if (name != "configuration") { ReadString(); continue; }
                Expect((byte)'{');
                var depth = 1;
                var inString = false;
                while (depth != 0)
                {
                    var value = ReadByte();
                    if (inString && value == (byte)'\\') { ReadByte(); continue; }
                    if (value == (byte)'"') { inString = !inString; continue; }
                    if (inString) continue;
                    if (value is (byte)'{' or (byte)'[') depth++;
                    if (value is (byte)'}' or (byte)']') depth--;
                    if (depth > 63) throw new InvalidDataException("Configuration depth exceeded.");
                }
            }
            // Close only our synthetic envelope. JsonDocument validates UTF-8, escapes and nested JSON.
            buffer[count] = (byte)'}';
            return JsonDocument.Parse(buffer.AsMemory(0, count + 1), new JsonDocumentOptions { MaxDepth = 64 });
        }
        finally { totalBytes = total; }
    }

    private static void FindConfigurationReferences(JsonElement value, HashSet<string> targets, HashSet<string> matches)
    {
        switch (value.ValueKind)
        {
            case JsonValueKind.String:
                if (targets.Contains(value.GetString()!)) matches.Add(value.GetString()!);
                break;
            case JsonValueKind.Array:
                foreach (var item in value.EnumerateArray()) FindConfigurationReferences(item, targets, matches);
                break;
            case JsonValueKind.Object:
                foreach (var property in value.EnumerateObject())
                {
                    if (targets.Contains(property.Name)) matches.Add(property.Name);
                    FindConfigurationReferences(property.Value, targets, matches);
                }
                break;
        }
    }

    private static ResearchCampaignDisposition? ReadDisposition(JsonElement result)
    {
        if (!result.TryGetProperty("disposition", out var value)) return null;
        if (value.ValueKind == JsonValueKind.Number && value.TryGetInt32(out var number) && Enum.IsDefined((ResearchCampaignDisposition)number))
            return (ResearchCampaignDisposition)number;
        if (value.ValueKind == JsonValueKind.String && Enum.TryParse<ResearchCampaignDisposition>(value.GetString(), out var parsed) &&
            Enum.IsDefined(parsed) && parsed.ToString() == value.GetString()) return parsed;
        return null;
    }

    private void InspectExperiments(HashSet<string> evaluations)
    {
        var experiments = Direct("research_experiments", "experiment_id", "robustness_evaluation_id", evaluations);
        var runs = Direct("research_run_experiments", "run_id", "experiment_id", experiments);
        // Both the join table and later denormalized run_id exist in the native model.
        foreach (var id in experiments.Order(StringComparer.Ordinal))
            TryRelation("research_experiments.run_id:" + id, () =>
            {
                foreach (var row in Rows("research_experiments", "run_id", "experiment_id=$a", id))
                    if (row[0].Length != 0) runs.Add(row[0]);
            });
        foreach (var id in runs.Order(StringComparer.Ordinal))
            TryRelation("research_runs.run_id:" + id, () =>
            {
                foreach (var row in Rows("research_runs", "run_id,state", "run_id=$a", id))
                    relations.Add(new("research_runs", row[0], experiments.Order(StringComparer.Ordinal).ToArray(), 1, State: row[1]));
            });
        if (experiments.Count != 0 || runs.Count != 0) findings.Add("DependencyDrift:researchExperimentsOrRuns");
    }

    private void InspectEmbeddedReferences(HashSet<string> targets)
    {
        const int rowLimit = 1_000;
        var ids = JsonSerializer.Serialize(targets.Order(StringComparer.Ordinal));
        var columns = new[]
        {
            (Table: "research_runs", Key: "run_id", Json: "result_json"),
            (Table: "research_experiments", Key: "experiment_id", Json: "result_json"),
            (Table: "dataset_candidates", Key: "candidate_id", Json: "manifest_json"),
            (Table: "dataset_candidates", Key: "candidate_id", Json: "validation_json"),
            (Table: "research_campaigns", Key: "campaign_id", Json: "scorecard_json")
        };
        foreach (var (table, key, column) in columns)
        {
            var relation = $"{table}.{column}:exactReferences";
            TryRelation(relation, () =>
            {
                // SQL returns only a row identifier and reference status, never a JSON body.
                var rows = Rows(table, $"""
                    {key}, CASE
                        WHEN {column} IS NULL THEN 0
                        WHEN length(CAST({column} AS BLOB))>{MaximumJsonBytes} OR json_valid({column})=0 THEN -1
                        ELSE EXISTS (
                            SELECT 1 FROM json_tree({table}.{column}) item
                            WHERE (item.type='text' AND item.value IN (SELECT value FROM json_each($a)))
                               OR (typeof(item.key)='text' AND item.key IN (SELECT value FROM json_each($a)))
                        )
                    END
                    """, a: ids, limit: rowLimit);
                if (rows.Count > rowLimit || rows.Any(row => row[1] == "-1"))
                    throw new InvalidDataException("Embedded reference metadata could not be verified.");
                foreach (var row in rows.Where(row => row[1] == "1"))
                {
                    if (table == "dataset_candidates" && row[0] is Workbook or Csv ||
                        table == "research_campaigns" && targets.Contains(row[0]))
                        continue;
                    findings.Add($"DependencyDrift:embeddedReference:{relation}:{row[0]}");
                }
            });
        }
    }

    private Decision BuildDecision(Source[] sources, List<Dataset> datasets)
    {
        // This digest identifies a review scope, never an approval or proof of erasure.
        var metadata = JsonSerializer.Serialize(new
        {
            Sources = sources.OrderBy(x => x.CandidateId, StringComparer.Ordinal),
            Datasets = datasets.OrderBy(x => x.RevisionId, StringComparer.Ordinal),
            Files = files.OrderBy(x => x.LocatorSha256, StringComparer.Ordinal),
            Relations = relations.OrderBy(x => x.Table, StringComparer.Ordinal)
                .ThenBy(x => x.Identity, StringComparer.Ordinal)
                .ThenBy(x => string.Join(',', x.References), StringComparer.Ordinal),
            Campaigns = dispositions.OrderBy(x => x.CampaignId, StringComparer.Ordinal),
            Findings = findings.Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal),
            Unverified = unverified.Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal)
        });
        return new("ReviewOnly", Digest(metadata), false, false);
    }

    private static string Digest(string value) => "sha256:" + Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(value)));

    private void TryRelation(string name, Action inspect)
    {
        try { inspect(); checkedRelations.Add(name); }
        catch (Exception e) when (e is SqliteException or InvalidDataException or JsonException)
        { unverified.Add("UnsupportedOrBoundExceeded:" + name); }
    }

    // CASE prevents oversized JSON from being materialized in managed memory, before parsing.
    private static string BoundedJson(string column) => $"CASE WHEN length(CAST({column} AS BLOB))<={MaximumJsonBytes} THEN {column} ELSE NULL END";
    private static JsonDocument Parse(string value)
    {
        if (value.Length == 0) throw new InvalidDataException("Missing or oversized metadata.");
        return JsonDocument.Parse(value, new JsonDocumentOptions { MaxDepth = 64 });
    }
    private static long Number(string value) => long.Parse(value, CultureInfo.InvariantCulture);
    private Dictionary<string, long> CountByRevision(string table, string revisionFilter)
    {
        const string filter = "revision_id IN (SELECT value FROM json_each($a)) GROUP BY revision_id";
        var counts = Rows(table, "revision_id,COUNT(*)", filter, revisionFilter)
            .ToDictionary(row => row[0], row => Number(row[1]), StringComparer.Ordinal);
        checkedRelations.Add(table + ":revisionCounts");
        return counts;
    }

    private long Count(string table, string where, string a, string? b = null)
    {
        var count = Number(Rows(table, "COUNT(*)", where, a, b).Single()[0]);
        checkedRelations.Add(table + ":" + where);
        return count;
    }

    private List<string[]> Rows(string table, string columns, string where = "1=1", string? a = null, string? b = null, int limit = MaximumRows,
        bool configurationMetadata = false)
    {
        // Names are code constants; values are always bound. No user-supplied SQL/connection string.
        using var command = connection.CreateCommand();
        command.CommandText = $"SELECT {columns} FROM {table} WHERE {where} LIMIT {limit + 1}";
        if (a is not null) command.Parameters.AddWithValue("$a", a);
        if (b is not null) command.Parameters.AddWithValue("$b", b);
        using var reader = command.ExecuteReader();
        var result = new List<string[]>();
        var configurationBytes = 0;
        ref var bytes = ref (configurationMetadata ? ref configurationBytes : ref metadataBytes);
        var byteLimit = configurationMetadata ? MaximumConfigurationHeaderTotalBytes : MaximumMetadataBytes;
        while (reader.Read())
        {
            if (++rowsRead > MaximumRows) throw new InvalidDataException("Metadata row bound exceeded.");
            var row = new string[reader.FieldCount];
            for (var i = 0; i < row.Length; i++)
            {
                // GetBytes is not available for TEXT; SQL caps JSON before it reaches this reader.
                row[i] = reader.IsDBNull(i) ? "" : Convert.ToString(reader.GetValue(i), CultureInfo.InvariantCulture)!;
                bytes = checked(bytes + Encoding.UTF8.GetByteCount(row[i]));
                if (row[i].Length > MaximumJsonBytes || bytes > byteLimit)
                    throw new InvalidDataException("Metadata byte bound exceeded.");
            }
            result.Add(row);
        }
        inspectedTables.Add(table);
        return result;
    }
}
