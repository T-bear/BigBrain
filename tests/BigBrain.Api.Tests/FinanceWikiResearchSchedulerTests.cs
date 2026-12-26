using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Tests;

// Only generated source rows in disposable stores; no providers, operational grants or models.
public sealed class FinanceWikiResearchSchedulerTests
{
    private static readonly DateTimeOffset Now = new(2026, 10, 16, 12, 0, 0, TimeSpan.Zero);
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void SchedulerThroughFeaturesAndBacktestsToLedgerRetainsBothReturnSignsAcrossRestart(bool falling)
    {
        using var db = new FinanceMarketObservationTests.Database();
        var options = Seed(db, falling);
        var memory = db.Memory();
        var priorLedger = JsonSerializer.Serialize(memory.ReadLearningLedger(), Json);
        var governor = new Governor();
        var first = new FinanceResearchOrchestrator(options, memory, governor).CheckAndRun(Now, true, CancellationToken.None);
        Assert.Equal(FinanceResearchOpportunityState.Completed, first!.State);
        var evidence = Assert.IsType<FinanceHistoricalEvidenceView>(memory.LearningOverview(Now).HistoricalEvidence);
        Assert.Equal("deterministicHistoricalSimulation", evidence.Kind);
        Assert.Equal("PreviouslyExposed", evidence.Exposure);
        Assert.Equal(2, evidence.Runs.Count);
        var benchmark = Assert.Single(evidence.Runs, x => x.Strategy == "buy-and-hold");
        Assert.Equal(falling, benchmark.NetReturn < 0);
        foreach (var run in evidence.Runs)
        {
            var native = memory.BacktestResult(run.RunId)!;
            Assert.Equal(native.Checksum, run.Checksum);
            Assert.Equal(native.Metrics.NetReturn, run.NetReturn);
            Assert.Equal(options.WikiHistorical.SnapshotChecksum, run.Lineage.SnapshotChecksum);
            Assert.Equal(Now, run.Lineage.AsOfUtc);
            Assert.Equal(Now.AddDays(-1), run.Lineage.LastAcquiredUtc);
            Assert.Equal(HistoricalResearchAdmission.Artifact, run.Lineage.ArtifactChecksum);
            Assert.Equal(HistoricalResearchAdmission.Revision, run.Lineage.MarketRevisionId);
            Assert.Equal(391, run.Lineage.EvaluatedSessions);
            Assert.Equal($"feature-{run.Lineage.FeatureChecksum[7..23]}", run.FeatureRevisionId);
            Assert.Contains("historical.noLearningAdmission", native.Limitations);
            Assert.Contains("historical.noHoldoutOrRobustnessClaim", native.Limitations);
            Assert.All(native.Fills, fill => Assert.True(fill.FillSession > fill.IntentSession));
        }
        var serialized = JsonSerializer.Serialize(evidence, Json);
        for (var i = 1; i <= 2; i++)
        {
            var reopened = db.Memory();
            new FinanceResearchOrchestrator(options, reopened, governor).CheckAndRun(Now.AddDays(i), true, CancellationToken.None);
            Assert.Equal(serialized, JsonSerializer.Serialize(reopened.LearningOverview(Now).HistoricalEvidence, Json));
            Assert.Equal(priorLedger, JsonSerializer.Serialize(reopened.ReadLearningLedger(), Json));
            Assert.Empty(reopened.LearningOverview(Now).Sessions);
        }
        Assert.Equal(1, governor.Calls);
        Assert.Equal(2L, db.Scalar("SELECT COUNT(*) FROM backtest_runs"));
        Assert.Equal(1L, db.Scalar("SELECT COUNT(*) FROM research_schedule_opportunities"));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM feature_revisions")); // no latest-EODHD feature contamination
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM research_runs"));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM robustness_evaluations"));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM shadow_predictions"));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM recurring_research_program"));
        Assert.Equal((long)FinanceSchemaMigrator.LatestVersion, db.Scalar("SELECT MAX(version) FROM finance_schema_migrations"));
    }

    [Theory]
    [InlineData("UPDATE observations SET mic='XNYS'")]
    [InlineData("UPDATE dataset_candidates SET artifact_sha256='changed'")]
    [InlineData("UPDATE observations SET acquired_utc='2026-10-17T12:00:00.0000000+00:00'")]
    public void RejectedSourcesRemainDurableNegativeHistoryWithoutRetry(string mutation)
    {
        using var db = new FinanceMarketObservationTests.Database(); var options = Seed(db);
        db.Execute(mutation);
        var governor = new Governor();
        var first = new FinanceResearchOrchestrator(options, db.Memory(), governor).CheckAndRun(Now, true, CancellationToken.None);
        Assert.Equal(FinanceResearchOpportunityState.Failed, first!.State);
        var after = new FinanceResearchOrchestrator(options, db.Memory(), governor).CheckAndRun(Now.AddDays(1), true, CancellationToken.None);
        Assert.Equal(JsonSerializer.Serialize(first, Json), JsonSerializer.Serialize(after, Json));
        var evidence = db.Memory().LearningOverview(Now).HistoricalEvidence!;
        Assert.Equal(JsonSerializer.Serialize(first, Json), JsonSerializer.Serialize(evidence.Opportunity, Json));
        Assert.Empty(evidence.Runs);
        Assert.Equal(1, governor.Calls);
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM backtest_runs"));
    }

    [Fact]
    public void GatesDeferAndEodhdCurrentSessionFailureDoesNotBlockWikiOrSupersedeIt()
    {
        using var db = new FinanceMarketObservationTests.Database(); var options = Seed(db);
        options.Enabled = true;
        var governor = new Governor { Decision = FinanceResearchResourceDecisionKind.Block };
        var operations = new FinanceResearchOperationsOptions();
        var memory = db.Memory(); var runner = new FinanceResearchOrchestrator(options, memory, governor, operations);
        runner.CheckAndRun(Now, false, CancellationToken.None);
        Assert.Equal("finance.research.scheduler.recoveryNotReady", memory.WikiEvidence()!.Opportunity.Reason);
        operations.MaintenancePaused = true;
        runner.CheckAndRun(Now.AddHours(1), true, CancellationToken.None);
        Assert.Equal("finance.research.scheduler.maintenancePaused", memory.WikiEvidence()!.Opportunity.Reason);
        operations.MaintenancePaused = false;
        runner.CheckAndRun(Now.AddHours(2), true, CancellationToken.None);
        Assert.Equal(FinanceResearchResourceDecisionKind.Block, memory.WikiEvidence()!.Opportunity.ResourceDecision!.Decision);
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM backtest_runs"));
        governor.Decision = FinanceResearchResourceDecisionKind.Allow;
        runner.CheckAndRun(Now.AddDays(1), true, CancellationToken.None);
        Assert.Equal(FinanceResearchOpportunityState.Completed, memory.WikiEvidence()!.Opportunity.State);
        Assert.Equal("finance.research.scheduler.universeIncomplete", memory.LatestResearchOpportunity()!.Reason);
        Assert.Equal(2, governor.Calls);
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM research_runs"));
    }

    [Fact]
    public void DisabledFutureCancelledAndChangedConfigurationCannotStartOrRenewWork()
    {
        using var db = new FinanceMarketObservationTests.Database(); var options = Seed(db);
        var governor = new Governor(); var runner = new FinanceResearchOrchestrator(options, db.Memory(), governor);
        options.WikiHistorical.Enabled = false;
        Assert.Null(runner.CheckAndRun(Now, true, CancellationToken.None));
        options.WikiHistorical.Enabled = true;
        Assert.Null(runner.CheckAndRun(Now.AddSeconds(-1), true, CancellationToken.None));
        Assert.Throws<OperationCanceledException>(() => runner.CheckAndRun(Now, true, new CancellationToken(true)));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM research_schedule_opportunities"));
        runner.CheckAndRun(Now, true, CancellationToken.None);
        options.WikiHistorical.AsOfUtc = Now.AddMinutes(1);
        Assert.Throws<InvalidOperationException>(() => runner.CheckAndRun(Now.AddHours(1), true, CancellationToken.None));
        Assert.Equal(1, governor.Calls);
        Assert.Equal(2L, db.Scalar("SELECT COUNT(*) FROM backtest_runs"));
    }

    [Theory]
    [InlineData(0)]
    [InlineData(1)]
    [InlineData(2)]
    public void InterruptedClaimReconcilesOnlyCompleteResultsAndNeverReexecutes(int persisted)
    {
        using var db = new FinanceMarketObservationTests.Database(); var options = Seed(db); var memory = db.Memory();
        var opportunity = memory.RegisterWikiOpportunity(options.WikiHistorical, Now);
        Assert.True(memory.TryClaimResearchOpportunity(opportunity.OpportunityId, Now));
        var results = EodhdMarketMemory.PreviewBoundedWikiResearch(db.Path, Now, options.WikiHistorical.SnapshotChecksum);
        using (var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = db.Path }.ToString()))
        {
            c.Open();
            foreach (var result in results.Take(persisted)) FinanceBacktestPersistence.PersistBacktest(c, result);
        }
        var governor = new Governor(); var reopened = db.Memory();
        var after = new FinanceResearchOrchestrator(options, reopened, governor).CheckAndRun(Now.AddHours(1), true, CancellationToken.None);
        Assert.Equal(persisted == 2 ? FinanceResearchOpportunityState.Completed : FinanceResearchOpportunityState.Started, after!.State);
        Assert.Equal(persisted, reopened.LearningOverview(Now).HistoricalEvidence!.Runs.Count);
        Assert.Equal((long)persisted, db.Scalar("SELECT COUNT(*) FROM backtest_runs"));
        Assert.Equal(0, governor.Calls);
    }

    [Fact]
    public void ExplicitHistoricalModelProgramExcludesDeterministicStartAndKeepsItsAuthority()
    {
        using var db = new FinanceMarketObservationTests.Database();
        var grant = FinanceHistoricalResearchTests.Seed(db);
        db.Execute("""UPDATE dataset_candidates SET validation_json='{"limitations":["fixture-only.neverRealMarketEvidence"]}'""");
        var source = EodhdMarketMemory.InspectHistoricalResearchSource(db.Path, Now);
        grant = grant with { Historical = grant.Historical! with { SnapshotChecksum = source.Commitment } };
        var memory = db.Memory(); memory.CreateRecurringResearchProgram(grant, new FinanceMarketObservationTests.Clock(Now), true);
        var before = JsonSerializer.Serialize(memory.ReadRecurringResearchProgram(), Json);
        var options = Options(source.Commitment);
        var result = new FinanceResearchOrchestrator(options, memory, new Governor()).CheckAndRun(Now, true, CancellationToken.None);
        Assert.Equal(FinanceResearchOpportunityState.Failed, result!.State);
        Assert.Equal(before, JsonSerializer.Serialize(memory.ReadRecurringResearchProgram(), Json));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM backtest_runs"));
    }

    [Fact]
    public void LedgerFailsClosedOnChangedOrMissingCompletedResult()
    {
        using var db = new FinanceMarketObservationTests.Database(); var options = Seed(db); var memory = db.Memory();
        new FinanceResearchOrchestrator(options, memory, new Governor()).CheckAndRun(Now, true, CancellationToken.None);
        db.Execute("DELETE FROM backtest_runs WHERE strategy_id='momentum'");
        Assert.Throws<InvalidDataException>(() => memory.LearningOverview(Now));
        Assert.Throws<InvalidDataException>(() => new FinanceResearchOrchestrator(options, memory, new Governor()).CheckAndRun(Now, true, CancellationToken.None));
    }

    private static FinanceResearchSchedulerOptions Seed(FinanceMarketObservationTests.Database db, bool falling = false)
    {
        _ = FinanceHistoricalResearchTests.Seed(db);
        db.Execute("""UPDATE dataset_candidates SET validation_json='{"limitations":["fixture-only.neverRealMarketEvidence"]}'""");
        if (falling) db.Execute("UPDATE observations SET open=1000-CAST(open AS REAL),close=1000-CAST(close AS REAL),high=1000-CAST(low AS REAL),low=1000-CAST(high AS REAL)");
        return Options(EodhdMarketMemory.InspectHistoricalResearchSource(db.Path, Now).Commitment);
    }
    private static FinanceResearchSchedulerOptions Options(string checksum) => new()
    { WikiHistorical = new() { Enabled = true, SnapshotChecksum = checksum, AsOfUtc = Now } };

    private sealed class Governor : IFinanceResearchResourceGovernor
    {
        internal int Calls { get; private set; }
        internal FinanceResearchResourceDecisionKind Decision { get; set; } = FinanceResearchResourceDecisionKind.Allow;
        public Task<FinanceResearchResourceDecision> EvaluateAsync(DateTimeOffset nowUtc, CancellationToken cancellationToken)
        {
            Calls++;
            return Task.FromResult(new FinanceResearchResourceDecision(Decision, nowUtc,
                FinanceResearchResourceGovernorOptions.CurrentVersion, ["fixture.resource." + Decision],
                new(10, 10, 8L * 1024 * 1024 * 1024, 100L * 1024 * 1024 * 1024, 1, null, false, "Healthy", nowUtc),
                "RESEARCH", 0m, "NONE"));
        }
    }
}
