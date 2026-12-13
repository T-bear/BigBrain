using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;

namespace BigBrain.Api.Tests;

// Generated prices in a disposable temporary database. No source artifact, network, model or operational grant.
public sealed class FinanceBoundedHistoricalResearchTests
{
    private static readonly DateTimeOffset AsOf = new(2026, 10, 16, 12, 0, 0, TimeSpan.Zero);
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    [Fact]
    public void FixedHypothesisReplaysThroughNativeStorageWithOriginalSourceAndTruthfulClocks()
    {
        using var db = new FinanceMarketObservationTests.Database();
        var source = Seed(db);
        var memory = db.Memory();
        var preview = EodhdMarketMemory.PreviewBoundedWikiResearch(db.Path, AsOf, source.Commitment);
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM backtest_runs"));
        var results = memory.BuildBoundedWikiResearch(AsOf, source.Commitment);
        Assert.Equal("sha256:8d763c74dc3651809b14dc04b11b28a01e55fa9768a3e73981e81c4d3185e81a|sha256:8d5ad60e251fe2d0f3dc93ba14b68c9dfe657929a34f2ef35e38586e70591b28", string.Join("|", results.Select(x => x.Checksum)));
        Assert.Equal(preview.Select(x => x.Checksum), results.Select(x => x.Checksum));
        Assert.Equal(2, results.Length);
        Assert.Equal("buy-and-hold", results[0].Configuration.Strategy.Id);
        Assert.Equal("momentum", results[1].Configuration.Strategy.Id);
        Assert.Equal(2, memory.BacktestCatalog().Runs.Count);
        foreach (var result in results)
        {
            var config = result.Configuration;
            var lineage = Assert.IsType<BoundedHistoricalBacktestLineage>(config.HistoricalLineage);
            Assert.Equal(HistoricalResearchAdmission.Revision, Assert.Single(config.MarketRevisionIds));
            Assert.Equal("US:XNAS:AAPL", Assert.Single(config.Universe));
            Assert.Equal("v1", config.Strategy.Version);
            Assert.Equal(BacktestCostModel.Conservative, config.CostModel);
            Assert.Equal(BacktestFillModel.NextSessionOpen, config.FillModel);
            Assert.Equal(new DateOnly(2014, 6, 10), config.From);
            Assert.Equal(new DateOnly(2015, 12, 24), config.To);
            Assert.Equal(source.Commitment, lineage.SnapshotChecksum);
            Assert.Equal(HistoricalResearchAdmission.Artifact, lineage.ArtifactChecksum);
            Assert.Equal("NASDAQ-WIKI", lineage.Source);
            Assert.Equal("fixture:no-network", lineage.SourceUrl);
            Assert.Equal(AsOf, lineage.AsOfUtc);
            Assert.Equal(AsOf.AddDays(-1), lineage.FirstAcquiredUtc);
            Assert.Equal(AsOf.AddDays(-1), lineage.LastAcquiredUtc);
            Assert.Equal(748, lineage.CommittedSessions);
            Assert.Equal(391, lineage.EvaluatedSessions);
            Assert.Equal(CoreDailyFeatureSet.EngineVersion, lineage.FeatureEngineVersion);
            Assert.Equal(CoreDailyFeatureSet.Fingerprint, lineage.FeatureSetFingerprint);
            Assert.Equal($"feature-{lineage.FeatureChecksum[7..23]}", config.FeatureRevisionId);
            Assert.Contains("fixture-only.neverRealMarketEvidence", result.Limitations);
            Assert.All(HistoricalResearchAdmission.RequiredLimitations, x => Assert.Contains(x, result.Limitations));
            Assert.Contains("historical.noLearningAdmission", result.Limitations);
            Assert.Contains("historical.noHoldoutOrRobustnessClaim", result.Limitations);
            Assert.NotEmpty(result.Fills);
            Assert.True(result.Metrics.TotalCommissions > 0);
            Assert.True(result.Metrics.TotalEstimatedSlippage > 0);
            Assert.All(result.Fills, fill => Assert.True(fill.FillSession > fill.IntentSession));
            Assert.All(result.Events.Where(x => x.Type == "STRATEGY_INTENT"), e =>
            {
                Assert.Equal(HistoricalResearchAdmission.Revision, e.MarketRevisionId);
                Assert.True(e.KnowledgeTimeUtc < lineage.FirstAcquiredUtc); // explicitly simulated, never acquisition time
            });
            Assert.Equal(JsonSerializer.Serialize(result, Json), JsonSerializer.Serialize(memory.BacktestResult(result.RunId), Json));
        }
        Assert.Equal(20m, results[1].Configuration.StrategyParameters["period"]);
        Assert.Equal(results[0].Metrics.NetReturn, results[1].Metrics.BenchmarkReturn);
        var replay = db.Memory().BuildBoundedWikiResearch(AsOf, source.Commitment);
        Assert.Equal(results.Select(x => x.Checksum), replay.Select(x => x.Checksum));
        Assert.Equal(2L, db.Scalar("SELECT COUNT(*) FROM backtest_runs"));
        Assert.Equal(source.Commitment, EodhdMarketMemory.InspectHistoricalResearchSource(db.Path, AsOf).Commitment);
        AssertUntouchedResearch(db);
    }

    [Theory]
    [InlineData("UPDATE observations SET instrument_id='unmapped:AAPL'")]
    [InlineData("UPDATE observations SET provider='EODHD'")]
    [InlineData("UPDATE observations SET mic='XNYS'")]
    [InlineData("UPDATE observations SET acquired_utc='2026-10-17T12:00:00.0000000+00:00'")]
    [InlineData("DELETE FROM observations WHERE session_date='2014-01-02'")]
    [InlineData("UPDATE observations SET close='101' WHERE session_date='2014-01-02'")]
    [InlineData("UPDATE dataset_candidates SET artifact_sha256='wrong-artifact'")]
    [InlineData("UPDATE dataset_candidates SET license_class='Unknown'")]
    [InlineData("UPDATE dataset_candidates SET updated_utc='2026-10-17T12:00:00.0000000+00:00'")]
    [InlineData("UPDATE dataset_candidates SET validation_json='{}'")]
    [InlineData("INSERT INTO dataset_corporate_actions SELECT candidate_id,'AAPL','2015-03-02','0','2',1 FROM dataset_candidates")]
    [InlineData("UPDATE revision_price_capabilities SET raw_capability='UNKNOWN'")]
    public void ChangedOrUnqualifiedSourceCannotAppendEvidence(string change)
    {
        using var db = new FinanceMarketObservationTests.Database();
        var source = Seed(db);
        db.Execute(change);
        Assert.Throws<InvalidDataException>(() => db.Memory().BuildBoundedWikiResearch(AsOf, source.Commitment));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM backtest_runs"));
        AssertUntouchedResearch(db);
    }

    [Fact]
    public void AsOfIsRealAcquisitionBoundaryAndPartOfImmutableRunIdentity()
    {
        using var db = new FinanceMarketObservationTests.Database();
        var source = Seed(db);
        var memory = db.Memory();
        Assert.Throws<InvalidDataException>(() => memory.BuildBoundedWikiResearch(AsOf.AddDays(-2), source.Commitment));
        Assert.Throws<InvalidDataException>(() => memory.BuildBoundedWikiResearch(AsOf, "uninspected"));
        var first = memory.BuildBoundedWikiResearch(AsOf, source.Commitment);
        var later = memory.BuildBoundedWikiResearch(AsOf.AddMinutes(1), source.Commitment);
        Assert.NotEqual(first[1].RunId, later[1].RunId);
        Assert.Equal(first[1].Metrics, later[1].Metrics);
        Assert.Equal(first[1].Checksum, memory.BacktestResult(first[1].RunId)!.Checksum);
    }

    [Fact]
    public void ExplicitRecurringAuthorityStillExcludesThisScientificStart()
    {
        using var db = new FinanceMarketObservationTests.Database();
        var grant = FinanceHistoricalResearchTests.Seed(db);
        var memory = db.Memory();
        memory.CreateRecurringResearchProgram(grant, new FinanceMarketObservationTests.Clock(AsOf), true);
        Assert.Throws<InvalidOperationException>(() => memory.BuildBoundedWikiResearch(AsOf, grant.Historical!.SnapshotChecksum));
        Assert.Throws<InvalidOperationException>(() => EodhdMarketMemory.PreviewBoundedWikiResearch(db.Path, AsOf, grant.Historical!.SnapshotChecksum));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM backtest_runs"));
    }

    private static HistoricalResearchSource Seed(FinanceMarketObservationTests.Database db)
    {
        _ = FinanceHistoricalResearchTests.Seed(db); // only seeds source fixtures; never enrolls the returned grant
        db.Execute("""UPDATE dataset_candidates SET validation_json='{"limitations":["fixture-only.neverRealMarketEvidence"]}'""");
        return EodhdMarketMemory.InspectHistoricalResearchSource(db.Path, AsOf);
    }

    private static void AssertUntouchedResearch(FinanceMarketObservationTests.Database db)
    {
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM feature_revisions")); // do not change latest-feature scheduler input
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM recurring_research_program"));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM robustness_evaluations"));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM research_runs"));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM finance_scientific_lease"));
    }
}
