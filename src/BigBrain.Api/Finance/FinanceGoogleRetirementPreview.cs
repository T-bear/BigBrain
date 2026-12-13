using System.Diagnostics;
using System.Globalization;
using System.Text.Json;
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
    private static readonly JsonSerializerOptions OutputJson = new(JsonSerializerDefaults.Web) { WriteIndented = true };
    internal sealed record Identity(string Source, string ArtifactSha256);
    internal sealed record Source(string CandidateId, string PersistedSource, string ArtifactSha256,
        string State, string? CanonicalRevisionId, long FileReferences, long CorporateActionRows);
    internal sealed record Dataset(string RevisionId, string CandidateId, string SourceClaim, string ArtifactSha256,
        string WorkbookSha256, string DatasetFingerprint, string OwnerDecisionEvidence, long CatalogCount, long StoredCount, bool CanonicalPromoted, long CanonicalRows, long CanonicalRevisions);
    internal sealed record Relation(string Table, string Identity, string[] References, long Count, string? Checksum = null, string? State = null);
    internal sealed record Report(string Status, string Coverage, int SchemaVersion, Source[] Sources,
        Dataset[] Datasets, Relation[] Relations, string[] CheckedRelations, string[] Unverified, string[] Findings);

    private readonly SqliteConnection connection;
    private readonly List<Relation> relations = [];
    private readonly HashSet<string> checkedRelations = new(StringComparer.Ordinal);
    private readonly HashSet<string> inspectedTables = new(StringComparer.Ordinal);
    private readonly List<string> unverified = [
        "Raw custody, source/drop markers, staged files, prior copies and all backups: outside preview; not opened.",
        "UninspectedColumns:backtest_runs.result_json; robustness_evaluations.result_json; backtest_catalog_projection.summary_json; dataset_candidates.manifest_json/validation_json; research_campaigns.scorecard_json; other unlisted columns.",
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
        SQLitePCL.raw.sqlite3_progress_handler(c.Handle, 1000,
            _ => ++steps > 50_000 || watch.Elapsed > TimeSpan.FromSeconds(15) ? 1 : 0, null);
        try
        {
            // This first read establishes the snapshot, including for all subsequent schema checks.
            var version = FinanceSchemaCompatibility.Version(c);
            if (version < FinanceSchemaMigrator.LatestVersion) throw new InvalidDataException("Unsupported schema.");
            snapshotTestHook?.Invoke(c);
            return new FinanceGoogleRetirementPreview(c).Inspect(version, workbook, csv);
        }
        finally { SQLitePCL.raw.sqlite3_progress_handler(c.Handle, 0, null, null); }
        // Closing the connection ends the read transaction; no checkpoint or journal-mode change.
    }

    private static bool ValidIdentity(Identity identity) =>
        identity.Source is "OWNER-DROP-UNKNOWN" or "Google Finance / GOOGLEFINANCE" or "Google Finance" or "GOOGLEFINANCE"
        && Hash(identity.ArtifactSha256);
    private static bool Hash(string value) => value.Length == 71 && value.StartsWith("sha256:", StringComparison.Ordinal) && value[7..].All(x => x is >= '0' and <= '9' or >= 'a' and <= 'f');

    private Report Inspect(int version, Identity workbook, Identity csv)
    {
        var sources = new[] { VerifySource(Workbook, workbook), VerifySource(Csv, csv) };
        foreach (var row in Rows("dataset_candidates", "candidate_id", "artifact_sha256 IN ($a,$b)", workbook.ArtifactSha256, csv.ArtifactSha256))
            if (row[0] != Workbook && row[0] != Csv) findings.Add("SourceExpansion:artifactAlsoReferencedByCandidate:" + row[0]);
        foreach (var row in Rows("research_dataset_revisions", "revision_id,candidate_id", "artifact_sha256 IN ($a,$b)", workbook.ArtifactSha256, csv.ArtifactSha256))
            if (row[1] != Workbook) findings.Add("SourceExpansion:artifactAlsoReferencedByResearchRevision:" + row[0]);
        var datasets = new List<Dataset>();
        var revisionIds = new HashSet<string>(StringComparer.Ordinal);
        foreach (var row in Rows("research_dataset_revisions", "revision_id,candidate_id,source_claim,artifact_sha256,workbook_sha256,dataset_fingerprint,owner_decision_evidence,observation_count,canonical_promoted",
                     "candidate_id IN ($a,$b)", Workbook, Csv))
        {
            if (row[1] != Workbook || row[3] != workbook.ArtifactSha256 ||
                row[2] is not ("Google Finance / GOOGLEFINANCE" or "Google Finance" or "GOOGLEFINANCE") ||
                !Hash(row[4]) || !Hash(row[5]) || row[6] != FinanceDatasetIntakeStore.OwnerWorkbookDecisionEvidence)
                throw new InvalidDataException("Research source/artifact mismatch.");
            if (row[8] != "0") findings.Add("CanonicalPromotion:research_dataset_revisions:" + row[0]);
            var count = Count("research_dataset_observations", "revision_id=$a", row[0]);
            var canonicalRows = Count("observations", "revision_id=$a", row[0]);
            var canonicalRevisions = Count("revisions", "revision_id=$a", row[0]);
            datasets.Add(new(row[0], row[1], row[2], row[3], row[4], row[5], row[6], Number(row[7]), count,
                row[8] != "0", canonicalRows, canonicalRevisions));
            revisionIds.Add(row[0]);
            if (count != Number(row[7])) findings.Add("ObservationCountDrift:" + row[0]);
            if (canonicalRows != 0 || canonicalRevisions != 0)
                findings.Add("CanonicalReference:" + row[0]);
        }
        if (datasets.Count != 18 || datasets.Sum(x => x.CatalogCount) != 154_345 || !revisionIds.Contains(LegacyRevision) ||
            datasets.Select(x => x.WorkbookSha256).Distinct(StringComparer.Ordinal).Count() != 1)
            findings.Add("SourceScopeDrift:expected18WorkbookRevisions154345ObservationsIncludingLegacyRevision");
        foreach (var hash in datasets.Select(x => x.WorkbookSha256).Distinct(StringComparer.Ordinal))
            if (Count("dataset_candidate_files", "candidate_id=$a AND sha256=$b", Workbook, hash) == 0)
                findings.Add("UnverifiedExtractedWorkbookArtifactReference");

        // Only explicit lineage metadata is read. Never select backtest/robustness result_json or value bodies.
        var runIds = JsonLineage("backtest_runs", "run_id", "market_revisions_json", revisionIds,
            "feature_revision_id", [], LegacyRun);
        if (!runIds.Contains(LegacyRun)) findings.Add("LegacyRunMissingOrUnlinked");
        AddRunCounts(runIds);

        var featureIds = JsonLineage("feature_revisions", "revision_id", "source_revisions_json", revisionIds);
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
        var targets = new HashSet<string>(revisionIds, StringComparer.Ordinal) { Workbook, Csv };
        targets.UnionWith(featureIds); targets.UnionWith(runIds); targets.UnionWith(evaluationIds); targets.UnionWith(predictions); targets.UnionWith(outcomes);
        var campaigns = MetadataReferences("research_campaigns", "campaign_id", ["definition_json", "results_json"], targets);
        if (!campaigns.Contains(LegacyCampaign)) findings.Add("LegacyCampaignMissingOrUnlinked");
        if (campaigns.Any(x => x != LegacyCampaign)) findings.Add("DependencyDrift:additionalCampaigns");
        // A direct scan without a source index can exhaust the remaining metadata query budget.
        // Leave the indexed run and campaign evidence available if this final scan cannot complete.
        featureIds.UnionWith(Direct("feature_values", "revision_id", "source_revision_id", revisionIds));
        // These legacy snapshots can embed bars/features/results, not just lineage metadata.
        // Do not load their JSON in a metadata-only preview.
        unverified.Add("UnverifiedReferences:learning_governance.snapshot_json; learning_finite_session.snapshot_json; recurring_research_program.snapshot_json (may embed price/result bodies).");
        if (featureIds.Count > 0 || evaluationIds.Count > 0 || predictions.Count > 0 || outcomes.Count > 0)
            findings.Add("DependencyDrift:featureRobustnessOrShadowReferences");
        foreach (var row in Rows("sqlite_master", "name", "type='table' AND name NOT LIKE 'sqlite_%'"))
            if (!inspectedTables.Contains(row[0]) && row[0] != "finance_schema_migrations")
                unverified.Add("UninspectedTable:" + row[0]);
        return new("PREVIEW", "PartialExactRelationsOnly", version, sources, datasets.ToArray(), relations.ToArray(),
            checkedRelations.Order(StringComparer.Ordinal).ToArray(), unverified.ToArray(), findings.Distinct(StringComparer.Ordinal).ToArray());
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
        TryRelation(relation, () =>
        {
            foreach (var row in Rows(table, key + "," + BoundedJson(json) + (directColumn is null ? "" : "," + directColumn) + ",checksum",
                         filter, onlyRunId ?? excludeRunId))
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
            foreach (var target in targets.Order(StringComparer.Ordinal))
                foreach (var row in Rows(table, key + ",COUNT(*)", column + "=$a GROUP BY " + key, target))
                { result.Add(row[0]); relations.Add(new(table, row[0], [target], Number(row[1]))); }
            // Validate even an empty target set; missing tables must not look like zero matches.
            if (targets.Count == 0) Rows(table, key + "," + column, "0=1");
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
                long attempts = 0;
                foreach (var value in row.Skip(1).Take(columns.Length))
                {
                    using var document = Parse(value);
                    FindReferences(document.RootElement, targets, matches);
                    if (table == "research_campaigns")
                    {
                        FindDatasetReferences(document.RootElement, sourceReferences);
                        if (document.RootElement.ValueKind == JsonValueKind.Array) attempts = document.RootElement.GetArrayLength();
                    }
                }
                if (matches.Count == 0) continue;
                found.Add(row[0]);
                if (table == "research_campaigns")
                {
                    if (sourceReferences.Any(x => !targets.Contains(x))) findings.Add("MixedOrExpandedSources:" + table + ":" + row[0]);
                    if (row[0] == LegacyCampaign && sourceReferences.Count != 8) findings.Add("LegacyCampaignSourceCountDrift");
                    if (row[0] == LegacyCampaign && (attempts != 24 || row[^1] != "Completed")) findings.Add("LegacyCampaignDispositionDrift");
                    matches.UnionWith(sourceReferences);
                }
                relations.Add(new(table, row[0], matches.Order(StringComparer.Ordinal).ToArray(), attempts, row[^2], row[^1]));
                if (table != "research_campaigns") findings.Add("DependencyDrift:" + table + ":" + row[0]);
            }
        });
        return found;
    }

    private static void FindReferences(JsonElement element, HashSet<string> targets, HashSet<string> matches)
    {
        if (element.ValueKind == JsonValueKind.String && targets.Contains(element.GetString()!)) matches.Add(element.GetString()!);
        else if (element.ValueKind == JsonValueKind.Array)
            foreach (var child in element.EnumerateArray()) FindReferences(child, targets, matches);
        else if (element.ValueKind == JsonValueKind.Object)
            foreach (var property in element.EnumerateObject()) FindReferences(property.Value, targets, matches);
    }

    private static void FindDatasetReferences(JsonElement element, HashSet<string> references)
    {
        if (element.ValueKind == JsonValueKind.Array)
            foreach (var child in element.EnumerateArray()) FindDatasetReferences(child, references);
        else if (element.ValueKind == JsonValueKind.Object)
            foreach (var property in element.EnumerateObject())
            {
                if (property.Name.Equals("datasetRevisionId", StringComparison.OrdinalIgnoreCase) && property.Value.ValueKind == JsonValueKind.String)
                    references.Add(property.Value.GetString()!);
                else if (property.Name.Equals("datasetRevisionIds", StringComparison.OrdinalIgnoreCase) && property.Value.ValueKind == JsonValueKind.Array)
                    foreach (var child in property.Value.EnumerateArray())
                    {
                        if (child.ValueKind != JsonValueKind.String) throw new InvalidDataException("Unsupported campaign reference.");
                        references.Add(child.GetString()!);
                    }
                else FindDatasetReferences(property.Value, references);
            }
    }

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
    private long Count(string table, string where, string a, string? b = null)
    {
        var count = Number(Rows(table, "COUNT(*)", where, a, b).Single()[0]);
        checkedRelations.Add(table + ":" + where);
        return count;
    }

    private List<string[]> Rows(string table, string columns, string where = "1=1", string? a = null, string? b = null)
    {
        // Names are code constants; values are always bound. No user-supplied SQL/connection string.
        using var command = connection.CreateCommand();
        command.CommandText = $"SELECT {columns} FROM {table} WHERE {where} LIMIT {MaximumRows + 1}";
        if (a is not null) command.Parameters.AddWithValue("$a", a);
        if (b is not null) command.Parameters.AddWithValue("$b", b);
        using var reader = command.ExecuteReader();
        var result = new List<string[]>();
        while (reader.Read())
        {
            if (++rowsRead > MaximumRows) throw new InvalidDataException("Metadata row bound exceeded.");
            var row = new string[reader.FieldCount];
            for (var i = 0; i < row.Length; i++)
            {
                // GetBytes is not available for TEXT; SQL caps JSON before it reaches this reader.
                row[i] = reader.IsDBNull(i) ? "" : Convert.ToString(reader.GetValue(i), CultureInfo.InvariantCulture)!;
                metadataBytes = checked(metadataBytes + System.Text.Encoding.UTF8.GetByteCount(row[i]));
                if (row[i].Length > MaximumJsonBytes || metadataBytes > MaximumMetadataBytes)
                    throw new InvalidDataException("Metadata byte bound exceeded.");
            }
            result.Add(row);
        }
        inspectedTables.Add(table);
        return result;
    }
}
