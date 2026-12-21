using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;
using Fixture = BigBrain.Api.Tests.FinanceGoogleRetirementPreviewTests.Fixture;
using Preview = BigBrain.Api.Finance.FinanceGoogleRetirementPreview;

namespace BigBrain.Api.Tests;

// Closed rehearsal over a freshly generated fixture only. No path, SQL or retirement API is exposed.
public sealed class FinanceGoogleRetirementRehearsalTests
{
    private const string UnrelatedRevision = "unrelated-revision";
    private const string RetiredPageMarker = "GENERATED-RETIREMENT-ERASURE-SENTINEL";
    private const string UnrelatedCandidate = Preview.Workbook + "-not-selected";
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    [Theory]
    [InlineData(0)] // Commit.
    [InlineData(1)] // Roll back after removing run bodies and trigger-maintained projections/counts.
    [InlineData(2)] // Roll back after all selected rows are removed, just before commit.
    public void ExactSyntheticRetirementCommitsOrRollsBackWithoutChangingUnrelatedResearch(int failAt)
    {
        using var f = new Fixture(fullCounts: true);
        SeedSentinels(f);
        if (failAt == 0)
        {
            f.Execute("PRAGMA journal_mode=WAL");
            f.Execute($"UPDATE research_dataset_observations SET close=$a WHERE revision_id='{Preview.LegacyRevision}' AND session_date='1'",
                string.Concat(Enumerable.Repeat(RetiredPageMarker, 1024)));
            Checkpoint(f);
            Assert.True(ContainsMarker(f.Path));
        }
        using (var c = f.Base.Open())
        {
            AssertIntegrity(c);
            var qualified = FinanceDatasetIntakeStore.ReadResearchDatasets(c, UnrelatedRevision).Single();
            Assert.Equal(ResearchEligibilityState.Eligible,
                qualified.CurrentCapability(ResearchDatasetPurpose.BoundedHistoricalBacktest).State);
        }
        var before = Snapshot(f, preservedOnly: false);
        var unrelated = Snapshot(f, preservedOnly: true);
        Receipt? receipt = null;
        if (failAt != 0)
        {
            Assert.Throws<InjectedFailure>(() => receipt = Rehearse(f, failAt));
            Assert.Null(receipt); // A failed transaction cannot publish a success receipt.
            Assert.Equal(before, Snapshot(f, preservedOnly: false));
        }
        else
        {
            receipt = Rehearse(f, failAt);
            Assert.Equal(unrelated, Snapshot(f, preservedOnly: true));
            using var c = f.Base.Open();
            using var remaining = c.CreateCommand();
            remaining.CommandText = """
                SELECT
                  (SELECT COUNT(*) FROM research_dataset_revisions WHERE candidate_id=$workbook) +
                  (SELECT COUNT(*) FROM research_dataset_observations WHERE revision_id<>$unrelated) +
                  (SELECT COUNT(*) FROM dataset_candidates WHERE candidate_id IN ($workbook,$csv)) +
                  (SELECT COUNT(*) FROM dataset_candidate_files WHERE candidate_id IN ($workbook,$csv)) +
                  (SELECT COUNT(*) FROM dataset_corporate_actions WHERE candidate_id IN ($workbook,$csv)) +
                  (SELECT COUNT(*) FROM backtest_runs WHERE run_id=$run) +
                  (SELECT COUNT(*) FROM backtest_events WHERE run_id=$run) +
                  (SELECT COUNT(*) FROM backtest_fills WHERE run_id=$run) +
                  (SELECT COUNT(*) FROM backtest_equity WHERE run_id=$run) +
                  (SELECT COUNT(*) FROM backtest_catalog_projection WHERE run_id=$run) +
                  (SELECT COUNT(*) FROM backtest_catalog_pending WHERE run_id=$run) +
                  (SELECT COUNT(*) FROM research_campaigns WHERE campaign_id=$campaign)
                """;
            remaining.Parameters.AddWithValue("$workbook", Preview.Workbook);
            remaining.Parameters.AddWithValue("$csv", Preview.Csv);
            remaining.Parameters.AddWithValue("$unrelated", UnrelatedRevision);
            remaining.Parameters.AddWithValue("$run", Preview.LegacyRun);
            remaining.Parameters.AddWithValue("$campaign", Preview.LegacyCampaign);
            Assert.Equal(0L, remaining.ExecuteScalar());
            Assert.Equal(18, receipt.Datasets.Length);
            Assert.Equal(154_345, receipt.Datasets.Sum(d => d.StoredCount));
            Assert.Equal(2, receipt.Sources.Length);
            Assert.Equal("RetiredLegacyReplay", receipt.RunDisposition);
            Assert.Equal("RetiredCompletedCampaign", receipt.CampaignDisposition);
            Assert.Equal(24, receipt.InconclusiveAttempts);
            Assert.Equal(0, receipt.RobustCandidates);
            Assert.Contains(receipt.Dependencies, r => r.Table == "research_campaigns" &&
                r.Identity == Preview.LegacyCampaign && r.State == "Completed" && r.Count == 24 && r.References.Length == 8);
            Assert.Contains(receipt.Dependencies, r => r.Table == "backtest_runs" &&
                r.Identity == Preview.LegacyRun && r.References.Contains(Preview.LegacyRevision) && r.Checksum == "fixture");
            var json = JsonSerializer.Serialize(receipt, Json);
            Assert.DoesNotContain("PROTECTED_BODY", json, StringComparison.Ordinal);
            Assert.DoesNotContain("private-fixture-path", json, StringComparison.Ordinal);
            Assert.Contains(Fixture.Workbook.ArtifactSha256, json, StringComparison.Ordinal);
            Assert.Contains(Preview.LegacyRevision, json, StringComparison.Ordinal);
            Assert.Equal(json, JsonSerializer.Serialize(JsonSerializer.Deserialize<Receipt>(json, Json), Json));
        }
        if (failAt == 0)
        {
            Checkpoint(f);
            Assert.False(ContainsMarker(f.Path));
            Assert.False(ContainsMarker(f.Path + "-wal"));
        }
        // Reopened native store, including real FK constraints and retention triggers.
        using var reopened = f.Base.Open();
        AssertIntegrity(reopened);
    }

    private static void Checkpoint(Fixture fixture)
    {
        using var c = fixture.Base.Open();
        using var command = c.CreateCommand();
        command.CommandText = "PRAGMA wal_checkpoint(TRUNCATE)";
        using var reader = command.ExecuteReader();
        Assert.True(reader.Read());
        Assert.Equal(0L, reader.GetInt64(0));
    }

    private static bool ContainsMarker(string file) => File.Exists(file) &&
        File.ReadAllBytes(file).AsSpan().IndexOf(Encoding.UTF8.GetBytes(RetiredPageMarker)) >= 0;

    private sealed record Receipt(Preview.Source[] Sources, Preview.Dataset[] Datasets,
        Preview.Relation[] Dependencies, string RunDisposition, string CampaignDisposition,
        long InconclusiveAttempts, long RobustCandidates);
    private sealed class InjectedFailure : Exception;

    private static Receipt Rehearse(Fixture f, int failAt)
    {
        var report = f.Read();
        Assert.Empty(report.Findings);
        Assert.Equal(FinanceSchemaMigrator.LatestVersion, report.SchemaVersion);
        // PartialExactRelationsOnly is NOT a production deletion preflight. This closed fixture's
        // generated contents are known; no unverified persisted relation is assumed absent in reality.
        Assert.Equal("PartialExactRelationsOnly", report.Coverage);
        using var c = f.Base.Open();
        AssertIntegrity(c); // Enables FK enforcement before BEGIN.
        using (var secureDeletion = c.CreateCommand())
        {
            secureDeletion.CommandText = "PRAGMA secure_delete=ON";
            Assert.Equal(1L, secureDeletion.ExecuteScalar());
        }
        using var transaction = c.BeginTransaction();
        using var command = c.CreateCommand();
        command.Transaction = transaction;
        command.Parameters.AddWithValue("$run", Preview.LegacyRun);
        command.Parameters.AddWithValue("$campaign", Preview.LegacyCampaign);
        // Project counts only; never retain the definition/result/scorecard JSON wholesale.
        command.CommandText = """
            SELECT SUM(json_extract(value,'$.disposition')='InconclusiveNotEvaluable'),
                   SUM(json_extract(value,'$.disposition')='RobustCandidate')
            FROM research_campaigns,json_each(results_json) WHERE campaign_id=$campaign
            """;
        long inconclusive, robust;
        using (var reader = command.ExecuteReader())
        {
            Assert.True(reader.Read());
            inconclusive = reader.GetInt64(0); robust = reader.GetInt64(1);
        }
        Assert.Equal(24, inconclusive); Assert.Equal(0, robust);
        var receipt = new Receipt(report.Sources, report.Datasets,
            report.Relations.Where(r => r.Identity == Preview.LegacyRun || r.Identity == Preview.LegacyCampaign).ToArray(),
            "RetiredLegacyReplay", "RetiredCompletedCampaign", inconclusive, robust);
        command.CommandText = """
            DELETE FROM backtest_events WHERE run_id=$run;
            DELETE FROM backtest_fills WHERE run_id=$run;
            DELETE FROM backtest_equity WHERE run_id=$run;
            DELETE FROM backtest_runs WHERE run_id=$run;
            DELETE FROM research_campaigns WHERE campaign_id=$campaign;
            """;
        command.ExecuteNonQuery(); // Native delete trigger removes this run's projection/pending entry.
        if (failAt == 1) throw new InjectedFailure();
        command.Parameters.AddWithValue("$revision", "");
        command.Parameters.AddWithValue("$candidate", Preview.Workbook);
        command.Parameters.AddWithValue("$hash", Fixture.Workbook.ArtifactSha256);
        foreach (var dataset in report.Datasets)
        {
            command.Parameters["$revision"].Value = dataset.RevisionId;
            command.CommandText = """
                DELETE FROM research_dataset_observations WHERE revision_id=$revision AND EXISTS(
                  SELECT 1 FROM research_dataset_revisions WHERE revision_id=$revision AND candidate_id=$candidate AND artifact_sha256=$hash);
                """;
            Assert.Equal(dataset.StoredCount, (long)command.ExecuteNonQuery());
            command.CommandText = "DELETE FROM research_dataset_revisions WHERE revision_id=$revision AND candidate_id=$candidate AND artifact_sha256=$hash";
            Assert.Equal(1, command.ExecuteNonQuery());
        }
        foreach (var source in report.Sources)
        {
            command.Parameters["$candidate"].Value = source.CandidateId;
            command.Parameters["$hash"].Value = source.ArtifactSha256;
            // Preview.FileReferences counts only entries matching the candidate artifact hash;
            // this fixture also has a separately hashed extracted-workbook reference.
            command.CommandText = "SELECT COUNT(*) FROM dataset_candidate_files WHERE candidate_id=$candidate";
            var fileReferences = (long)command.ExecuteScalar()!;
            command.CommandText = """
                DELETE FROM dataset_corporate_actions WHERE candidate_id=$candidate;
                DELETE FROM dataset_candidate_files WHERE candidate_id=$candidate;
                DELETE FROM dataset_candidates WHERE candidate_id=$candidate AND artifact_sha256=$hash;
                """;
            Assert.Equal(1 + source.CorporateActionRows + fileReferences, (long)command.ExecuteNonQuery());
        }
        if (failAt == 2) throw new InjectedFailure();
        transaction.Commit();
        return receipt; // Test-local metadata value, not a new persisted audit schema or runtime API.
    }

    private static void SeedSentinels(Fixture f)
    {
        // Same source display label, different exact candidate/hash; prefix similarity is not selection.
        f.Insert("dataset_candidates", new() { ["candidate_id"] = UnrelatedCandidate, ["source"] = Fixture.Workbook.Source, ["artifact_sha256"] = "sha256:" + new string('e', 64) });
        f.Insert("dataset_candidate_files", new() { ["candidate_id"] = UnrelatedCandidate });
        foreach (var id in new[] { Preview.Workbook, Preview.Csv, UnrelatedCandidate })
            f.Insert("dataset_corporate_actions", new() { ["candidate_id"] = id, ["ex_dividend"] = "PROTECTED_BODY" });
        f.Execute("UPDATE dataset_candidates SET manifest_json='PROTECTED_BODY',validation_json='PROTECTED_BODY' WHERE candidate_id=$a", Preview.Workbook);
        f.Execute("UPDATE research_campaigns SET results_json=$a,scorecard_json='PROTECTED_BODY' WHERE campaign_id='" + Preview.LegacyCampaign + "'",
            JsonSerializer.Serialize(Enumerable.Range(0, 24).Select(i => new
            {
                datasetRevisionId = i % 8 == 0 ? Preview.LegacyRevision : "research-fixture-" + i % 8,
                disposition = "InconclusiveNotEvaluable",
                resultBody = "PROTECTED_BODY"
            })));
        var facts = ResearchLearningFixture.Facts;
        f.Insert("research_dataset_revisions", new()
        {
            ["revision_id"] = UnrelatedRevision,
            ["candidate_id"] = UnrelatedCandidate,
            ["source_claim"] = "SYNTHETIC-QUALIFIED",
            ["observation_count"] = 1,
            ["external_rights"] = facts.ExternalRights.ToString(),
            ["owner_rights_decision"] = facts.OwnerDecision.ToString(),
            ["owner_decision_evidence"] = facts.OwnerDecisionEvidence,
            ["capabilities_json"] = JsonSerializer.Serialize(ResearchDatasetEligibilityPolicyV1.Evaluate(facts).Capabilities, Json)
        });
        f.Insert("research_dataset_observations", new() { ["revision_id"] = UnrelatedRevision, ["close"] = "101" });
        f.Insert("revisions", new() { ["revision_id"] = "unrelated-canonical" });
        f.Insert("observations", new() { ["revision_id"] = "unrelated-canonical", ["close"] = "102" });
        // The native insert trigger already seeded the unrelated pending projection.
        foreach (var table in new[] { "backtest_events", "backtest_fills", "backtest_equity" })
            f.Insert(table, new() { ["run_id"] = "unrelated-run" });
        f.Insert("research_campaigns", new() { ["campaign_id"] = Preview.LegacyCampaign + "-not-selected", ["checksum"] = "unrelated-campaign", ["definition_json"] = "{\"datasetRevisionIds\":[\"unrelated-revision\"]}" });
        f.Insert("feature_revisions", new() { ["revision_id"] = "unrelated-feature", ["source_revisions_json"] = "[\"unrelated-revision\"]" });
        f.Insert("feature_values", new() { ["revision_id"] = "unrelated-feature", ["source_revision_id"] = UnrelatedRevision });
        f.Insert("robustness_evaluations", new()
        {
            ["evaluation_id"] = "unrelated-evaluation",
            ["feature_revision_id"] = "unrelated-feature",
            ["market_revisions_json"] = "[\"unrelated-revision\"]",
            ["result_json"] = """
                {"evaluationId":"unrelated-evaluation","checksum":"fixture",
                 "plan":{"marketRevisionIds":["unrelated-revision"],"featureRevisionId":"unrelated-feature"},
                 "underlyingRunIds":["unrelated-run"],"score":{"total":73}}
                """
        });
        foreach (var table in new[] { "robustness_windows", "robustness_parameter_sensitivity", "robustness_cost_sensitivity", "robustness_run_references" })
        {
            var values = new Dictionary<string, object?> { ["evaluation_id"] = "unrelated-evaluation" };
            if (table == "robustness_run_references") values["run_id"] = "unrelated-run";
            f.Insert(table, values);
        }
        f.Insert("shadow_predictions", new() { ["prediction_id"] = "unrelated-prediction", ["source_revision_id"] = UnrelatedRevision, ["feature_revision_id"] = "unrelated-feature" });
        f.Insert("shadow_outcomes", new() { ["outcome_id"] = "unrelated-outcome", ["prediction_id"] = "unrelated-prediction", ["source_revision_id"] = UnrelatedRevision });
    }

    private static void AssertIntegrity(SqliteConnection c)
    {
        using var command = c.CreateCommand();
        command.CommandText = "PRAGMA foreign_keys=ON"; command.ExecuteNonQuery();
        command.CommandText = "PRAGMA foreign_keys"; Assert.Equal(1L, command.ExecuteScalar());
        command.CommandText = "PRAGMA foreign_key_check";
        using (var reader = command.ExecuteReader()) Assert.False(reader.Read());
        command.CommandText = "PRAGMA integrity_check"; Assert.Equal("ok", command.ExecuteScalar());
        // These native relationships have no declared FK. Check them explicitly as well.
        command.CommandText = """
            SELECT
              (SELECT COUNT(*) FROM research_dataset_observations o LEFT JOIN research_dataset_revisions r USING(revision_id) WHERE r.revision_id IS NULL) +
              (SELECT COUNT(*) FROM research_dataset_revisions r LEFT JOIN dataset_candidates c USING(candidate_id) WHERE c.candidate_id IS NULL) +
              (SELECT COUNT(*) FROM dataset_candidate_files f LEFT JOIN dataset_candidates c USING(candidate_id) WHERE c.candidate_id IS NULL) +
              (SELECT COUNT(*) FROM dataset_corporate_actions a LEFT JOIN dataset_candidates c USING(candidate_id) WHERE c.candidate_id IS NULL) +
              (SELECT COUNT(*) FROM backtest_events e LEFT JOIN backtest_runs r USING(run_id) WHERE r.run_id IS NULL) +
              (SELECT COUNT(*) FROM backtest_fills f LEFT JOIN backtest_runs r USING(run_id) WHERE r.run_id IS NULL) +
              (SELECT COUNT(*) FROM backtest_equity e LEFT JOIN backtest_runs r USING(run_id) WHERE r.run_id IS NULL) +
              (SELECT COUNT(*) FROM backtest_catalog_projection p LEFT JOIN backtest_runs r USING(run_id) WHERE r.run_id IS NULL) +
              (SELECT COUNT(*) FROM backtest_catalog_pending p LEFT JOIN backtest_runs r USING(run_id) WHERE r.run_id IS NULL) +
              (SELECT COUNT(*) FROM robustness_run_references f LEFT JOIN backtest_runs r USING(run_id) WHERE r.run_id IS NULL)
            """;
        Assert.Equal(0L, command.ExecuteScalar());
        foreach (var table in EodhdMarketMemory.RetentionTables)
        {
            command.CommandText = $"SELECT row_count=(SELECT COUNT(*) FROM {table}) AND delta=0 FROM finance_retention_counts WHERE table_name=$table";
            command.Parameters.Clear(); command.Parameters.AddWithValue("$table", table);
            Assert.Equal(1L, command.ExecuteScalar());
        }
    }

    private static string Snapshot(Fixture f, bool preservedOnly)
    {
        using var c = f.Base.Open();
        using var command = c.CreateCommand();
        command.CommandText = "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name";
        var tables = new List<string>();
        using (var reader = command.ExecuteReader()) while (reader.Read()) tables.Add(reader.GetString(0));
        var hashes = new List<string>();
        foreach (var table in tables)
        {
            var filter = preservedOnly ? table switch
            {
                "dataset_candidates" or "dataset_candidate_files" or "dataset_corporate_actions" => "candidate_id NOT IN ($workbook,$csv)",
                "research_dataset_revisions" or "research_dataset_observations" => "revision_id=$unrelated",
                "backtest_runs" or "backtest_events" or "backtest_fills" or "backtest_equity" or "backtest_catalog_projection" or "backtest_catalog_pending" => "run_id<>$run",
                "research_campaigns" => "campaign_id<>$campaign",
                "finance_retention_counts" => "table_name NOT IN ('backtest_runs','backtest_events','backtest_fills','backtest_equity')",
                _ => "1=1"
            } : "1=1";
            command.CommandText = $"SELECT * FROM \"{table}\" WHERE {filter}";
            command.Parameters.Clear();
            command.Parameters.AddWithValue("$workbook", Preview.Workbook); command.Parameters.AddWithValue("$csv", Preview.Csv);
            command.Parameters.AddWithValue("$unrelated", UnrelatedRevision); command.Parameters.AddWithValue("$run", Preview.LegacyRun);
            command.Parameters.AddWithValue("$campaign", Preview.LegacyCampaign);
            var rows = new List<string>();
            using (var reader = command.ExecuteReader())
                while (reader.Read())
                {
                    var values = new object[reader.FieldCount]; reader.GetValues(values);
                    rows.Add(JsonSerializer.Serialize(values));
                }
            rows.Sort(StringComparer.Ordinal);
            hashes.Add(table + ":" + Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(string.Join('\n', rows)))));
        }
        return string.Join('\n', hashes);
    }
}
