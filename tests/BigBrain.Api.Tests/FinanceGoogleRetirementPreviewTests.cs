using System.Security.Cryptography;
using System.Text.Json;
using BigBrain.Api.Finance;
using Microsoft.Data.Sqlite;
using Preview = BigBrain.Api.Finance.FinanceGoogleRetirementPreview;

namespace BigBrain.Api.Tests;

public sealed class FinanceGoogleRetirementPreviewTests
{
    [Fact]
    public void ExactMetadataPreviewIsBoundedReadOnlyAndPreservesUnrelatedData()
    {
        using var f = new Fixture(fullCounts: true);
        var before = SHA256.HashData(File.ReadAllBytes(f.Path));
        var walBefore = File.Exists(f.Path + "-wal") ? SHA256.HashData(File.ReadAllBytes(f.Path + "-wal")) : null;
        var reads = new HashSet<string>(StringComparer.Ordinal);
        var result = Preview.Read(f.Path, Fixture.Workbook, Fixture.Csv, c =>
        {
            Assert.Equal(SqliteOpenMode.ReadOnly, new SqliteConnectionStringBuilder(c.ConnectionString).Mode);
            Assert.False(new SqliteConnectionStringBuilder(c.ConnectionString).Pooling);
            using var command = c.CreateCommand();
            command.CommandText = "PRAGMA query_only";
            Assert.Equal(1L, command.ExecuteScalar());
            command.CommandText = "DELETE FROM dataset_candidates";
            Assert.Throws<SqliteException>(() => command.ExecuteNonQuery());
            SQLitePCL.raw.sqlite3_set_authorizer(c.Handle, (_, action, table, column, _, _) =>
            {
                if (action == SQLitePCL.raw.SQLITE_READ)
                    reads.Add(table.utf8_to_string() + "." + column.utf8_to_string());
                return SQLitePCL.raw.SQLITE_OK;
            }, null);
        });
        Assert.Empty(result.Findings);
        Assert.Equal("PartialExactRelationsOnly", result.Coverage);
        Assert.Equal(18, result.Datasets.Length);
        Assert.Equal(154_345, result.Datasets.Sum(x => x.StoredCount));
        Assert.All(result.Datasets, d => { Assert.False(d.CanonicalPromoted); Assert.Equal(0, d.CanonicalRows); });
        Assert.Contains(result.Relations, r => r.Table == "research_campaigns" && r.Identity == Preview.LegacyCampaign && r.References.Length == 8 && r.Count == 24 && r.State == "Completed");
        Assert.Contains(result.Relations, r => r.Table == "backtest_events" && r.Count == 6253);
        Assert.Equal("ReviewOnly", result.Decision.Status);
        Assert.False(result.Decision.ExecutionAuthorized || result.Decision.CopyRestoreSafe);
        Assert.Equal(result.Decision.ScopeSha256, f.Read().Decision.ScopeSha256);
        Assert.Contains(result.Files, file => file.CandidateId == Preview.Workbook &&
            file.Sha256 == Fixture.Workbook.ArtifactSha256 && file.LocatorSha256.StartsWith("sha256:", StringComparison.Ordinal));
        var campaign = Assert.Single(result.CampaignDispositions);
        Assert.Equal(24, campaign.Inconclusive);
        Assert.Equal(0, campaign.Robust);
        Assert.Equal(0, campaign.Unknown);
        Assert.DoesNotContain(reads, x => x.EndsWith(".close", StringComparison.Ordinal) || x.EndsWith(".volume", StringComparison.Ordinal) ||
            x.EndsWith(".result_json", StringComparison.Ordinal) || x.EndsWith(".event_json", StringComparison.Ordinal) ||
            x.EndsWith(".snapshot_json", StringComparison.Ordinal) || x.EndsWith(".fill_json", StringComparison.Ordinal) || x.EndsWith(".point_json", StringComparison.Ordinal));
        var json = JsonSerializer.Serialize(result);
        Assert.DoesNotContain("PROTECTED_BODY", json, StringComparison.Ordinal);
        Assert.DoesNotContain("private-fixture-path", json, StringComparison.Ordinal);
        Assert.Equal(before, SHA256.HashData(File.ReadAllBytes(f.Path)));
        if (walBefore is not null) Assert.Equal(walBefore, SHA256.HashData(File.ReadAllBytes(f.Path + "-wal")));
        Assert.Contains(result.Unverified, x => x.StartsWith("UninspectedTable:", StringComparison.Ordinal));
    }

    [Theory]
    [InlineData("UPDATE dataset_candidates SET source='Yahoo Finance' WHERE candidate_id=$a")]
    [InlineData("UPDATE dataset_candidates SET artifact_sha256='sha256:wrong' WHERE candidate_id=$a")]
    [InlineData("DELETE FROM dataset_candidate_files WHERE candidate_id=$a")]
    [InlineData("UPDATE research_dataset_revisions SET source_claim='NASDAQ-WIKI'")]
    [InlineData("UPDATE research_dataset_revisions SET artifact_sha256='sha256:wrong'")]
    public void RejectsWrongProviderOrArtifactBeforeSelectingDependencies(string mutation)
    {
        using var f = new Fixture(); f.Execute(mutation, Preview.Workbook);
        Assert.Throws<InvalidDataException>(() => f.Read());
        using var output = new StringWriter();
        Assert.Equal(1, Preview.Run(f.Args(), output));
        Assert.DoesNotContain("Yahoo", output.ToString(), StringComparison.Ordinal);
    }

    [Fact]
    public void ExactIdsAreRequiredAndSourceExpansionIsNotSilentlyIncluded()
    {
        using var f = new Fixture();
        f.Insert("dataset_candidates", new() { ["candidate_id"] = "unrelated-same-artifact", ["artifact_sha256"] = Fixture.Workbook.ArtifactSha256 });
        var r = f.Read();
        Assert.Contains("SourceExpansion:artifactAlsoReferencedByCandidate:unrelated-same-artifact", r.Findings);
        Assert.Equal(2, r.Sources.Length);
        f.Execute("UPDATE research_dataset_revisions SET candidate_id='unrelated-same-artifact' WHERE revision_id=$a", Preview.LegacyRevision);
        Assert.Contains("SourceExpansion:artifactAlsoReferencedByResearchRevision:" + Preview.LegacyRevision, f.Read().Findings);
    }

    [Fact]
    public void PromotionAndExactDependencyDriftRemainVisible()
    {
        using var f = new Fixture();
        f.Execute("UPDATE research_dataset_revisions SET canonical_promoted=1 WHERE revision_id=$a", Preview.LegacyRevision);
        f.Execute("UPDATE dataset_candidates SET canonical_revision_id='canonical-fixture' WHERE candidate_id=$a", Preview.Workbook);
        f.Insert("feature_revisions", new() { ["revision_id"] = "feature-extra", ["source_revisions_json"] = JsonSerializer.Serialize(new[] { Preview.LegacyRevision, "unrelated-revision" }) });
        f.Insert("backtest_runs", new() { ["run_id"] = "backtest-extra", ["market_revisions_json"] = "[]", ["feature_revision_id"] = "feature-extra" });
        f.Insert("robustness_run_references", new() { ["evaluation_id"] = "evaluation-extra", ["run_id"] = "backtest-extra" });
        f.Execute("UPDATE learning_governance SET snapshot_json=$a", JsonSerializer.Serialize(new { run = "backtest-extra" }));
        var report = f.Read();
        Assert.Contains(report.Findings, x => x.StartsWith("CanonicalPromotion:", StringComparison.Ordinal));
        Assert.Contains("MixedOrExpandedSources:feature_revisions:feature-extra", report.Findings);
        Assert.Contains("DependencyDrift:additionalBacktestRuns", report.Findings);
        Assert.Contains(report.Relations, x => x.Identity == "evaluation-extra" && x.Table == "robustness_run_references");
        Assert.Contains(report.Unverified, x => x.Contains("learning_governance.snapshot_json", StringComparison.Ordinal));
    }

    [Fact]
    public void OversizedUnrelatedRunLineageDoesNotHideKnownRunOrItsCounts()
    {
        using var f = new Fixture(fullCounts: true);
        f.Execute("UPDATE backtest_runs SET market_revisions_json='[' || quote(hex(zeroblob(262144))) || ']' WHERE run_id='unrelated-run'");
        var report = f.Read();
        Assert.Contains("UnsupportedOrBoundExceeded:backtest_runs.market_revisions_json", report.Unverified);
        Assert.DoesNotContain("LegacyRunMissingOrUnlinked", report.Findings);
        Assert.Contains(report.Relations, relation => relation.Table == "backtest_events" &&
            relation.Identity == Preview.LegacyRun && relation.Count == 6253);
    }

    [Fact]
    public void LegacyCampaignMetadataUsesExactIdsAndDetectsExpandedSourceSet()
    {
        using var f = new Fixture();
        f.Execute("UPDATE research_campaigns SET results_json=$a", JsonSerializer.Serialize(new[] {
            new { datasetRevisionId = Preview.LegacyRevision + "-not-an-exact-match", note = "PROTECTED_BODY" }
        }));
        var report = f.Read();
        Assert.Contains("MixedOrExpandedSources:research_campaigns:" + Preview.LegacyCampaign, report.Findings);
        Assert.DoesNotContain("PROTECTED_BODY", JsonSerializer.Serialize(report), StringComparison.Ordinal);
        f.Execute("UPDATE research_campaigns SET definition_json='{}'");
        Assert.DoesNotContain(f.Read().Relations, x => x.Table == "research_campaigns");
    }

    [Fact]
    public void ChangedLegacyDispositionChangesReviewScopeAndNeverGrantsAuthority()
    {
        using var f = new Fixture();
        var before = f.Read();
        f.Execute("UPDATE research_campaigns SET results_json=json_set(results_json,'$[0].disposition','RobustCandidate')");
        var after = f.Read();
        Assert.NotEqual(before.Decision.ScopeSha256, after.Decision.ScopeSha256);
        Assert.Contains("LegacyCampaignDispositionDrift", after.Findings);
        Assert.Equal(1, Assert.Single(after.CampaignDispositions).Robust);
        Assert.False(after.Decision.ExecutionAuthorized || after.Decision.CopyRestoreSafe);
    }

    [Theory]
    [InlineData("UPDATE research_campaigns SET definition_json='not-json'")]
    [InlineData("UPDATE research_campaigns SET results_json='[' || quote(hex(zeroblob(262144))) || ']'")]
    [InlineData("DROP TABLE research_campaigns")]
    public void MissingMalformedOrOversizedLegacyMetadataIsExplicitlyUnverified(string mutation)
    {
        using var f = new Fixture(); f.Execute(mutation);
        var r = f.Read();
        Assert.Contains("UnsupportedOrBoundExceeded:research_campaigns.definition_json+results_json", r.Unverified);
        Assert.DoesNotContain("research_campaigns.definition_json+results_json", r.CheckedRelations);
    }

    [Theory]
    [InlineData("INSERT INTO finance_schema_migrations VALUES(101,'future','fixture')")]
    [InlineData("DELETE FROM finance_schema_migrations WHERE version=99")]
    public void SharedSchemaGuardRejectsUnsupportedSchema(string mutation)
    {
        using var f = new Fixture(); f.Execute(mutation);
        Assert.Throws<InvalidDataException>(() => f.Read());
    }

    [Fact]
    public void CompatiblePilotIsReadWithoutMigrationAndUnknownRelationIsReported()
    {
        using var f = new Fixture(); FinanceSchemaCompatibilityTests.Install(f.Base);
        f.Execute("CREATE TABLE additional_references(revision_id TEXT); INSERT INTO additional_references VALUES('fixture')");
        var r = f.Read();
        Assert.Equal(100, r.SchemaVersion);
        Assert.Contains("UninspectedTable:additional_references", r.Unverified);
    }

    [Fact]
    public void ConcurrentCommitCannotChangeEstablishedReadSnapshot()
    {
        using var f = new Fixture();
        f.Execute("PRAGMA journal_mode=WAL");
        var r = Preview.Read(f.Path, Fixture.Workbook, Fixture.Csv, _ =>
            f.Execute("UPDATE dataset_candidates SET source='wrong-after-snapshot' WHERE candidate_id=$a", Preview.Workbook));
        Assert.Equal(Fixture.Workbook.Source, r.Sources[0].PersistedSource);
        Assert.Throws<InvalidDataException>(() => f.Read());
    }

    [Fact]
    public void StoreMustExistAndNoVerbCanStartHostOrExecuteRetirement()
    {
        var path = Path.Combine(Path.GetTempPath(), "missing-preview-" + Guid.NewGuid().ToString("N"), "finance.db");
        Assert.Throws<InvalidDataException>(() => Preview.Read(path, Fixture.Workbook, Fixture.Csv));
        Assert.False(Directory.Exists(Path.GetDirectoryName(path)));
        Assert.True(Preview.IsCommand(["finance-google-retirement-execute"]));
        using var output = new StringWriter();
        Assert.Equal(1, Preview.Run(["finance-google-retirement-execute", path], output));
        Assert.Equal(1, Preview.Run([Preview.Command], output));
    }

    internal sealed class Fixture : IDisposable
    {
        internal OverviewFixture Base { get; } = new();
        internal static readonly Preview.Identity Workbook = new("OWNER-DROP-UNKNOWN", "sha256:" + new string('a', 64));
        internal static readonly Preview.Identity Csv = new("GOOGLEFINANCE", "sha256:" + new string('b', 64));
        private static readonly string WorkbookHash = "sha256:" + new string('c', 64);
        internal string Path => Base.Options.DatabasePath;
        internal Fixture(bool fullCounts = false)
        {
            _ = new FinanceDatasetIntakeStore(Base.Options, new() { QuarantineDirectory = System.IO.Path.Combine(System.IO.Path.GetDirectoryName(Path)!, "quarantine") });
            foreach (var (id, identity, state) in new[] { (Preview.Workbook, Workbook, "ManualReviewRequired"), (Preview.Csv, Csv, "Rejected") })
            {
                Insert("dataset_candidates", new()
                {
                    ["candidate_id"] = id,
                    ["source"] = identity.Source,
                    ["artifact_sha256"] = identity.ArtifactSha256,
                    ["state"] = state,
                    ["canonical_revision_id"] = null,
                    ["hosting_platform"] = "Owner-controlled local drop"
                });
                Insert("dataset_candidate_files", new() { ["candidate_id"] = id, ["sha256"] = identity.ArtifactSha256, ["path"] = "private-fixture-path" });
            }
            Insert("dataset_candidate_files", new() { ["candidate_id"] = Preview.Workbook, ["sha256"] = WorkbookHash, ["path"] = "private-fixture-path-workbook" });
            var ids = Enumerable.Range(0, 18).Select(i => i == 0 ? Preview.LegacyRevision : "research-fixture-" + i).ToArray();
            for (var i = 0; i < ids.Length; i++)
            {
                var count = fullCounts && i == 0 ? 154_328 : 1;
                Insert("research_dataset_revisions", new()
                {
                    ["revision_id"] = ids[i],
                    ["candidate_id"] = Preview.Workbook,
                    ["source_claim"] = "Google Finance / GOOGLEFINANCE",
                    ["artifact_sha256"] = Workbook.ArtifactSha256,
                    ["workbook_sha256"] = WorkbookHash,
                    ["dataset_fingerprint"] = "sha256:" + new string('d', 64),
                    ["owner_decision_evidence"] = FinanceDatasetIntakeStore.OwnerWorkbookDecisionEvidence,
                    ["observation_count"] = count,
                    ["canonical_promoted"] = 0
                });
                Execute($"WITH RECURSIVE n(i) AS (VALUES(1) UNION ALL SELECT i+1 FROM n WHERE i<{count}) INSERT INTO research_dataset_observations(revision_id,session_date,close,source_row) SELECT $a,CAST(i AS TEXT),'PROTECTED_BODY',i FROM n", ids[i]);
            }
            Insert("backtest_runs", new()
            {
                ["run_id"] = Preview.LegacyRun,
                ["market_revisions_json"] = JsonSerializer.Serialize(new[] { Preview.LegacyRevision }),
                ["feature_revision_id"] = "research-no-features-v1",
                ["result_json"] = "PROTECTED_BODY"
            });
            foreach (var (table, key, body, count) in new[] { ("backtest_events", "sequence", "event_json", 6253), ("backtest_fills", "fill_id", "fill_json", 1), ("backtest_equity", "session_date", "point_json", 3126) })
                Execute($"WITH RECURSIVE n(i) AS (VALUES(1) UNION ALL SELECT i+1 FROM n WHERE i<{(fullCounts ? count : 1)}) INSERT INTO {table}(run_id,{key},{body}) SELECT $a,i,'PROTECTED_BODY' FROM n", Preview.LegacyRun);
            Insert("backtest_catalog_projection", new() { ["run_id"] = Preview.LegacyRun });
            Execute("DELETE FROM backtest_catalog_pending");
            Insert("research_campaigns", new()
            {
                ["campaign_id"] = Preview.LegacyCampaign,
                ["definition_json"] = JsonSerializer.Serialize(new { datasetRevisionIds = ids.Take(8) }),
                ["status"] = "Completed",
                ["results_json"] = JsonSerializer.Serialize(Enumerable.Range(0, 24).Select(i => new { datasetRevisionId = ids[i % 8], disposition = (int)ResearchCampaignDisposition.InconclusiveNotEvaluable }))
            });
            Insert("backtest_runs", new() { ["run_id"] = "unrelated-run", ["market_revisions_json"] = "[\"unrelated-revision\"]", ["result_json"] = "UNRELATED_PROTECTED_BODY" });
        }
        internal Preview.Report Read() => Preview.Read(Path, Workbook, Csv);
        internal string[] Args() => [Preview.Command, Path, Workbook.Source, Workbook.ArtifactSha256, Csv.Source, Csv.ArtifactSha256];
        internal void Execute(string sql, string? a = null)
        {
            using var c = Base.Open(); using var cmd = c.CreateCommand(); cmd.CommandText = sql;
            if (a is not null) cmd.Parameters.AddWithValue("$a", a);
            cmd.ExecuteNonQuery();
        }
        // Generated data on the native schema, never an actual provider artifact or copied store.
        internal void Insert(string table, Dictionary<string, object?> values)
        {
            using var c = Base.Open(); using var schema = c.CreateCommand(); schema.CommandText = "PRAGMA table_info(" + table + ")";
            using (var r = schema.ExecuteReader())
                while (r.Read())
                    if (!values.ContainsKey(r.GetString(1))) values.Add(r.GetString(1), r.GetString(2) == "INTEGER" ? 0 :
                        r.GetString(1).EndsWith("_json", StringComparison.Ordinal) ? "[]" : "fixture");
            using var cmd = c.CreateCommand();
            cmd.CommandText = $"INSERT INTO {table}({string.Join(',', values.Keys)}) VALUES({string.Join(',', values.Keys.Select(k => "$" + k))})";
            foreach (var (key, value) in values) cmd.Parameters.AddWithValue("$" + key, value ?? DBNull.Value);
            cmd.ExecuteNonQuery();
        }
        public void Dispose() => Base.Dispose();
    }
}
