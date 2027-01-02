using System.Collections.Immutable;
using System.Globalization;
using System.Net;
using System.Text;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Tests;

// Generated prices and in-memory transport only. No provider data, network, keys or operational grants.
public sealed class FinanceEtfResearchSchedulerTests
{
    private static readonly DateTimeOffset Now = new(2026, 12, 11, 12, 0, 0, TimeSpan.Zero);
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    [Fact]
    public async Task LegacyReferenceChecksumsStayPinned()
    {
        using var f = await Fixture.Create();
        var spy = f.Store.Store.RunBoundedResearchBacktest(f.Options.EtfHistorical.Revisions.Items[0].RevisionId);
        _ = FinanceHistoricalResearchTests.Seed(f.Store.Market.DatabasePath);
        f.Execute("""UPDATE dataset_candidates SET validation_json='{"limitations":["fixture-only.neverRealMarketEvidence"]}' WHERE source='NASDAQ-WIKI'""");
        var wikiAsOf = new DateTimeOffset(2026, 10, 16, 12, 0, 0, TimeSpan.Zero);
        var source = EodhdMarketMemory.InspectHistoricalResearchSource(f.Store.Market.DatabasePath, wikiAsOf);
        var wiki = f.Memory.BuildBoundedWikiResearch(wikiAsOf, source.Commitment);
        foreach (var run in new[] { spy }.Concat(wiki))
            TestContext.Current.TestOutputHelper!.WriteLine(run.RunId + " " + run.Checksum);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task SyntheticSchedulerFeaturePersistenceOverviewRetainsBothReturnSignsAndLegacyEvidence(bool falling)
    {
        using var f = await Fixture.Create(falling);
        var prior = f.Store.Store.RunBoundedResearchBacktest(f.Options.EtfHistorical.Revisions.Items[0].RevisionId);
        var priorJson = JsonSerializer.Serialize(prior, Json);
        var ledger = JsonSerializer.Serialize(f.Memory.ReadLearningLedger(), Json);
        var rowsBefore = f.SourceCommitment();
        var schemaBefore = f.Scalar("SELECT MAX(version) FROM finance_schema_migrations");
        var governor = new Governor();
        var result = f.Runner(governor).CheckAndRun(Now, true, CancellationToken.None);
        Assert.Equal(FinanceResearchOpportunityState.Completed, result!.State);
        var overview = f.Overview(); var evidence = overview.EtfHistoricalEvidence!;
        Assert.Null(overview.HistoricalEvidence);
        Assert.Equal("Unknown", evidence.Exposure); Assert.Equal("synthetic", evidence.DataClass);
        Assert.Equal(6, evidence.Runs.Count);
        Assert.Equal(3, evidence.Runs.Select(x => x.FeatureRevisionId).Distinct().Count());
        Assert.Equal(falling, evidence.Runs.Single(x => x.Strategy == "buy-and-hold" && x.Lineage.ProviderSymbol == "SPY").NetReturn < 0);
        foreach (var run in evidence.Runs)
        {
            var native = f.Memory.BacktestResult(run.RunId)!;
            Assert.Equal(native.Checksum, run.Checksum);
            Assert.Equal(2414, native.EquityCurve.Count);
            Assert.Equal(2414, run.Lineage.CommittedSessions);
            Assert.Equal(CoreDailyFeatureSet.EngineVersion, run.Lineage.FeatureEngineVersion);
            Assert.Equal(f.Options.EtfHistorical.RevisionSetChecksum, run.Lineage.SnapshotChecksum);
            Assert.Equal(Now, run.Lineage.AsOfUtc);
            Assert.Equal(Now.AddDays(-1), run.Lineage.LastAcquiredUtc);
            Assert.Equal(EtfHistoricalReplayCalendar.Version, native.Configuration.SessionCalendar);
            Assert.Equal(BacktestCostModel.Conservative, native.Configuration.CostModel);
            Assert.Equal(BacktestFillModel.NextSessionOpen, native.Configuration.FillModel);
            Assert.Contains("historical.noCashActionInferenceOrTotalReturn", native.Limitations);
            Assert.Contains("historical.priorExposureUnknown", native.Limitations);
            Assert.All(native.Fills, fill => Assert.True(fill.FillSession > fill.IntentSession));
            Assert.DoesNotContain(native.ExecutionAttempts!, x => x.Reason == "MISSING_NEXT_SESSION_BAR");
            Assert.DoesNotContain(native.EquityCurve, x => x.Session == new DateOnly(2025, 1, 9));
            if (run.Strategy == "momentum")
                Assert.Equal(evidence.Runs.Single(x => x.Strategy == "buy-and-hold" && x.Lineage.ProviderSymbol == run.Lineage.ProviderSymbol).NetReturn,
                    native.Metrics.BenchmarkReturn);
        }
        if (!falling)
        {
            var momentum = f.Memory.BacktestResult(evidence.Runs.Single(x => x.Strategy == "momentum" && x.Lineage.ProviderSymbol == "SPY").RunId)!;
            Assert.Contains(momentum.Fills, x => x.IntentSession == new DateOnly(2025, 1, 8) && x.FillSession == new DateOnly(2025, 1, 10));
        }
        var retained = JsonSerializer.Serialize(evidence, Json);
        f.Reopen();
        f.Runner(governor).CheckAndRun(Now.AddDays(1), true, CancellationToken.None);
        Assert.Equal(retained, JsonSerializer.Serialize(f.Overview().EtfHistoricalEvidence, Json));
        Assert.Equal(priorJson, JsonSerializer.Serialize(f.Memory.BacktestResult(prior.RunId), Json));
        Assert.Equal(ledger, JsonSerializer.Serialize(f.Memory.ReadLearningLedger(), Json));
        Assert.Equal(rowsBefore, f.SourceCommitment());
        Assert.Empty(f.Overview().Sessions); Assert.Null(f.Memory.LatestResearchOpportunity());
        Assert.Equal(1, governor.Calls); Assert.Equal(7, f.Count("backtest_runs"));
        foreach (var table in new[] { "feature_revisions", "observations", "research_runs", "robustness_evaluations",
            "shadow_predictions", "recurring_research_program", "finance_scientific_lease" }) Assert.Equal(0, f.Count(table));
        Assert.Equal(schemaBefore, f.Scalar("SELECT MAX(version) FROM finance_schema_migrations"));
    }

    [Fact]
    public async Task ExistingWikiEvidenceAndChecksumsRemainUnchangedAlongsideEtfJob()
    {
        using var f = await Fixture.Create();
        _ = FinanceHistoricalResearchTests.Seed(f.Store.Market.DatabasePath);
        f.Execute("""UPDATE dataset_candidates SET validation_json='{"limitations":["fixture-only.neverRealMarketEvidence"]}' WHERE source='NASDAQ-WIKI'""");
        var wikiAsOf = new DateTimeOffset(2026, 10, 16, 12, 0, 0, TimeSpan.Zero);
        var source = EodhdMarketMemory.InspectHistoricalResearchSource(f.Store.Market.DatabasePath, wikiAsOf);
        f.Options.WikiHistorical = new() { Enabled = true, AsOfUtc = wikiAsOf, SnapshotChecksum = source.Commitment };
        f.Options.EtfHistorical.Enabled = false;
        Assert.Equal(FinanceResearchOpportunityState.Completed, f.Runner().CheckAndRun(wikiAsOf, true, CancellationToken.None)!.State);
        var before = f.Overview().HistoricalEvidence!;
        var retained = JsonSerializer.Serialize(before, Json);
        var native = before.Runs.Select(x => JsonSerializer.Serialize(f.Memory.BacktestResult(x.RunId), Json)).ToArray();
        Assert.All(before.Runs, x => Assert.DoesNotContain("sessionCalendar", JsonSerializer.Serialize(f.Memory.BacktestResult(x.RunId), Json)));
        f.Options.EtfHistorical.Enabled = true;
        f.Runner().CheckAndRun(Now, true, CancellationToken.None);
        f.Reopen();
        var overview = f.Overview();
        Assert.Equal(retained, JsonSerializer.Serialize(overview.HistoricalEvidence, Json));
        Assert.Equal(native, before.Runs.Select(x => JsonSerializer.Serialize(f.Memory.BacktestResult(x.RunId), Json)));
        Assert.Equal(source.Commitment, EodhdMarketMemory.InspectHistoricalResearchSource(f.Store.Market.DatabasePath, wikiAsOf).Commitment);
        Assert.Equal(FinanceResearchOpportunityState.Completed, overview.EtfHistoricalEvidence!.Opportunity.State);
        Assert.Equal(6, overview.EtfHistoricalEvidence.Runs.Count);
        Assert.Equal(8, f.Count("backtest_runs"));
        Assert.Empty(overview.Sessions);
        Assert.Null(f.Memory.LatestResearchOpportunity());
    }

    [Theory]
    [InlineData("UPDATE research_dataset_revisions SET external_rights='Unknown'")]
    [InlineData("UPDATE research_dataset_revisions SET owner_decision_evidence='other'")]
    [InlineData("UPDATE research_dataset_revisions SET instrument_type='Equity'")]
    [InlineData("UPDATE research_dataset_revisions SET venue_claim='XNYS'")]
    [InlineData("UPDATE research_dataset_revisions SET dataset_fingerprint='changed'")]
    [InlineData("UPDATE research_dataset_revisions SET canonical_promoted=1")]
    [InlineData("UPDATE research_dataset_revisions SET capabilities_json='[]'")]
    [InlineData("UPDATE research_dataset_revisions SET price_basis_claim='Adjusted'")]
    [InlineData("UPDATE research_dataset_revisions SET corporate_action_evidence='PASS'")]
    [InlineData("UPDATE research_dataset_revisions SET created_utc='2026-12-12T00:00:00+00:00'")]
    [InlineData("UPDATE dataset_candidates SET artifact_sha256='changed'")]
    [InlineData("UPDATE dataset_candidates SET license_class='Unknown'")]
    [InlineData("UPDATE dataset_candidates SET license_evidence_url='other'")]
    [InlineData("UPDATE dataset_candidates SET cleanup_state='PayloadDeleted'")]
    [InlineData("UPDATE dataset_candidates SET updated_utc='2026-12-12T00:00:00+00:00'")]
    [InlineData("UPDATE dataset_candidates SET manifest_json=json_set(manifest_json,'$.historicalReceipt.request.adjustment',2)")]
    [InlineData("UPDATE dataset_candidates SET manifest_json=json_set(manifest_json,'$.historicalReceipt.artifactSha256','changed')")]
    [InlineData("UPDATE research_dataset_observations SET close='101.5' WHERE session_date='2016-01-04'")]
    [InlineData("UPDATE research_dataset_observations SET high='100000' WHERE session_date='2016-01-04'")]
    [InlineData("UPDATE research_dataset_observations SET volume=1 WHERE session_date='2016-01-04'")]
    [InlineData("UPDATE research_dataset_observations SET source_row=2 WHERE session_date='2016-01-04'")]
    [InlineData("DELETE FROM research_dataset_observations WHERE session_date='2025-01-10'")]
    [InlineData("UPDATE research_dataset_observations SET session_date='2025-01-09' WHERE session_date='2025-01-10'")]
    public async Task SourceTamperingFailsAllBeforePersistenceAndIsNotRetried(string sql)
    {
        using var f = await Fixture.Create(); f.Execute(sql);
        var governor = new Governor();
        var first = f.Runner(governor).CheckAndRun(Now, true, CancellationToken.None);
        Assert.Equal(FinanceResearchOpportunityState.Failed, first!.State);
        Assert.Empty(f.Overview().EtfHistoricalEvidence!.Runs);
        f.Reopen();
        Assert.Equal(JsonSerializer.Serialize(first, Json),
            JsonSerializer.Serialize(f.Runner(governor).CheckAndRun(Now.AddDays(1), true, CancellationToken.None), Json));
        Assert.Equal(0, f.Count("backtest_runs")); Assert.Equal(1, governor.Calls);
    }

    [Fact]
    public async Task ArtifactHashIsVerifiedAndProductionPinCannotAdmitSyntheticRevisions()
    {
        using var f = await Fixture.Create();
        var pin = f.Options.EtfHistorical.Revisions.Items[0];
        var path = Path.Combine(f.Store.Options.QuarantineDirectory, pin.RevisionId, "artifact", "historical-receipt.json");
        var artifact = File.ReadAllBytes(path); artifact[^2] ^= 1; File.WriteAllBytes(path, artifact);
        Assert.Equal(FinanceResearchOpportunityState.Failed, f.Runner().CheckAndRun(Now, true, CancellationToken.None)!.State);
        Assert.Equal(0, f.Count("backtest_runs"));
        using var empty = new FinanceResearchDatasetTests.Fixture();
        var production = new FinanceResearchSchedulerOptions
        {
            EtfHistorical = new()
            {
                Enabled = true,
                AsOfUtc = Now,
                RevisionSetChecksum = FinanceEtfRevisionSet.Production.Checksum
            }
        };
        Assert.Equal(FinanceResearchOpportunityState.Failed,
            new FinanceResearchOrchestrator(production, new(empty.Market), new Governor(), datasets: empty.Options)
                .CheckAndRun(Now, true, CancellationToken.None)!.State);
        Assert.Throws<InvalidOperationException>(() => new FinanceEtfResearchOptions
        {
            Enabled = true,
            AsOfUtc = Now,
            RevisionSetChecksum = f.Options.EtfHistorical.RevisionSetChecksum
        }.Validate());
    }

    [Fact]
    public async Task RecoveryMaintenanceResourceAndCurrentDailyPathRemainIndependent()
    {
        using var f = await Fixture.Create();
        f.Options.Enabled = true;
        var operations = new FinanceResearchOperationsOptions();
        var governor = new Governor { Decision = FinanceResearchResourceDecisionKind.Block };
        var runner = f.Runner(governor, operations);
        runner.CheckAndRun(Now, false, CancellationToken.None);
        Assert.Equal("finance.research.scheduler.recoveryNotReady", f.Overview().EtfHistoricalEvidence!.Opportunity.Reason);
        operations.MaintenancePaused = true;
        runner.CheckAndRun(Now.AddHours(1), true, CancellationToken.None);
        Assert.Equal("finance.research.scheduler.maintenancePaused", f.Overview().EtfHistoricalEvidence!.Opportunity.Reason);
        operations.MaintenancePaused = false;
        runner.CheckAndRun(Now.AddHours(2), true, CancellationToken.None);
        Assert.Equal(FinanceResearchResourceDecisionKind.Block, f.Overview().EtfHistoricalEvidence!.Opportunity.ResourceDecision!.Decision);
        governor.Decision = FinanceResearchResourceDecisionKind.Allow;
        runner.CheckAndRun(Now.AddDays(3), true, CancellationToken.None);
        Assert.Equal(FinanceResearchOpportunityState.Completed, f.Overview().EtfHistoricalEvidence!.Opportunity.State);
        Assert.Equal(FinanceResearchSchedulerOptions.CurrentVersion, runner.Status(Now.AddDays(3)).LastOpportunity!.SchedulerVersion);
        Assert.Equal(2, governor.Calls);
    }

    [Fact]
    public async Task DisabledFutureCancellationAndConfigurationChangesDoNotStartOrRenew()
    {
        using var f = await Fixture.Create(); var governor = new Governor();
        f.Options.EtfHistorical.Enabled = false;
        Assert.Null(f.Runner(governor).CheckAndRun(Now, true, CancellationToken.None));
        f.Options.EtfHistorical.Enabled = true;
        Assert.Null(f.Runner(governor).CheckAndRun(Now.AddSeconds(-1), true, CancellationToken.None));
        Assert.Throws<OperationCanceledException>(() => f.Runner(governor).CheckAndRun(Now, true, new(true)));
        Assert.Equal(0, f.Count("research_schedule_opportunities"));
        f.Memory.RegisterEtfOpportunity(f.Options.EtfHistorical, Now);
        f.Options.EtfHistorical.AsOfUtc = Now.AddMinutes(1);
        Assert.Throws<InvalidOperationException>(() => f.Runner(governor).CheckAndRun(Now.AddDays(1), true, CancellationToken.None));
        f.Options.EtfHistorical.AsOfUtc = Now.ToOffset(TimeSpan.FromHours(1));
        Assert.Throws<InvalidOperationException>(() => f.Options.Validate());
        Assert.Equal(0, governor.Calls);
        Assert.False(new FinanceResearchSchedulerOptions().EtfHistorical.Enabled);
    }

    [Theory]
    [InlineData(0)]
    [InlineData(1)]
    [InlineData(5)]
    [InlineData(6)]
    public async Task InterruptedClaimNeverRetriesAndOnlyCompleteEvidenceReconciles(int count)
    {
        using var f = await Fixture.Create();
        var opportunity = f.Memory.RegisterEtfOpportunity(f.Options.EtfHistorical, Now);
        Assert.True(f.Memory.TryClaimResearchOpportunity(opportunity.OpportunityId, Now));
        if (count > 0)
        {
            f.Memory.BuildBoundedEtfResearch(f.Options.EtfHistorical, f.Store.Options, CancellationToken.None);
            f.Execute($"DELETE FROM backtest_runs WHERE run_id NOT IN (SELECT run_id FROM backtest_runs ORDER BY run_id LIMIT {count})");
        }
        f.Reopen(); var governor = new Governor();
        f.Memory.ReconcileResearchOperations(Now.AddHours(1));
        Assert.Equal(FinanceResearchOpportunityState.Started, f.Memory.ResearchOpportunity(opportunity.OpportunityId)!.State);
        var result = f.Runner(governor).CheckAndRun(Now.AddHours(1), true, CancellationToken.None);
        Assert.Equal(count == 6 ? FinanceResearchOpportunityState.Completed : FinanceResearchOpportunityState.Started, result!.State);
        Assert.Equal(count, f.Overview().EtfHistoricalEvidence!.Runs.Count);
        Assert.Equal(count, f.Count("backtest_runs")); Assert.Equal(0, governor.Calls);
        f.Memory.RecordWikiGate(opportunity.OpportunityId, "lateGate", Now.AddDays(1));
        Assert.Equal(result.State, f.Memory.ResearchOpportunity(opportunity.OpportunityId)!.State);
    }

    [Fact]
    public async Task ConcurrentTicksHaveOneClaimAndOneSetOfNativeResults()
    {
        using var f = await Fixture.Create();
        var gate = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var arrived = 0;
        var governor = new Governor { BeforeAllow = async () => { if (Interlocked.Increment(ref arrived) == 2) gate.SetResult(); await gate.Task; } };
        var results = await Task.WhenAll(Task.Run(() => f.Runner(governor).CheckAndRunAsync(Now, true, CancellationToken.None)),
            Task.Run(() => f.Runner(governor).CheckAndRunAsync(Now, true, CancellationToken.None)));
        Assert.Contains(results, x => x!.State == FinanceResearchOpportunityState.Completed);
        Assert.Equal(6, f.Count("backtest_runs")); Assert.Equal(1, f.Count("research_schedule_opportunities"));
        Assert.Equal(FinanceResearchOpportunityState.Completed, f.Overview().EtfHistoricalEvidence!.Opportunity.State);
    }

    [Theory]
    [InlineData("DELETE FROM backtest_runs WHERE strategy_id='momentum'")]
    [InlineData("UPDATE backtest_runs SET checksum='changed'")]
    [InlineData("UPDATE backtest_runs SET result_json=json_set(result_json,'$.metrics.netReturn',999)")]
    public async Task OverviewAndTerminalTickFailClosedOnCorruptedEvidence(string sql)
    {
        using var f = await Fixture.Create();
        Assert.Equal(FinanceResearchOpportunityState.Completed, f.Runner().CheckAndRun(Now, true, CancellationToken.None)!.State);
        f.Execute(sql);
        Assert.Throws<InvalidDataException>(() => f.Overview());
        Assert.Throws<InvalidDataException>(() => f.Runner().CheckAndRun(Now.AddDays(1), true, CancellationToken.None));
    }

    [Fact]
    public void ClosureIsAnExplicitVersionedAmendmentAndLegacyIdentityOmitsIt()
    {
        var day = new DateOnly(2025, 1, 9);
        Assert.True(UsMarketCalendar.IsSession(day)); Assert.False(EtfHistoricalReplayCalendar.IsSession(day));
        Assert.Equal("sha256:63d5408ef48722e42ca89f0fa3b4c2b1952ebce3d2facada46b638db1b8241ff", FinanceEtfRevisionSet.Production.Checksum);
    }

    private sealed class Fixture : IDisposable
    {
        internal FinanceResearchDatasetTests.Fixture Store { get; } = new();
        internal EodhdMarketMemory Memory { get; private set; }
        internal FinanceResearchSchedulerOptions Options { get; private set; } = new();
        private Fixture() => Memory = new(Store.Market);
        internal static async Task<Fixture> Create(bool falling = false)
        {
            var f = new Fixture(); var pins = ImmutableArray.CreateBuilder<FinanceEtfRevision>();
            foreach (var symbol in new[] { "SPY", "QQQ", "IWM" })
            {
                var (catalog, mapping) = FinanceAlpacaHistoricalResearchCommand.Identity(symbol);
                using var transport = new Transport(Payload(symbol, falling));
                using var intake = new AlpacaHistoricalResearchIntake(new() { ApiKey = "fixtureKey", ApiSecret = "fixtureSecret" },
                    new FinanceMarketObservationTests.Clock(Now.AddDays(-1)), true, transport);
                var receipt = await intake.AcquireOnceAsync(catalog, mapping, AlpacaHistoricalResearchIntake.Earliest,
                    AlpacaHistoricalResearchIntake.Latest, FinanceAlpacaHistoricalResearchCommand.Policy(symbol), TestContext.Current.CancellationToken);
                var item = f.Store.Store.StoreAlpacaHistoricalResearch(receipt);
                pins.Add(new(symbol, item.RevisionId));
            }
            var revisions = new FinanceEtfRevisionSet(pins.ToImmutable(), true);
            f.Options = new()
            {
                EtfHistorical = new()
                {
                    Enabled = true,
                    AsOfUtc = Now,
                    RevisionSetChecksum = revisions.Checksum,
                    Revisions = revisions
                }
            };
            return f;
        }
        internal void Reopen() => Memory = new(Store.Market);
        internal FinanceResearchOrchestrator Runner(Governor? governor = null, FinanceResearchOperationsOptions? operations = null) =>
            new(Options, Memory, governor ?? new(), operations, datasets: Store.Options);
        internal FinanceLearningOverview Overview() => Memory.LearningOverview(Now, Options.EtfHistorical.Revisions);
        internal int Count(string table) => Convert.ToInt32(Scalar("SELECT COUNT(*) FROM " + table), CultureInfo.InvariantCulture);
        internal object Scalar(string sql)
        { using var c = new SqliteConnection("Data Source=" + Store.Market.DatabasePath); c.Open(); using var cmd = c.CreateCommand(); cmd.CommandText = sql; return cmd.ExecuteScalar()!; }
        internal void Execute(string sql)
        { using var c = new SqliteConnection("Data Source=" + Store.Market.DatabasePath); c.Open(); using var cmd = c.CreateCommand(); cmd.CommandText = sql; cmd.ExecuteNonQuery(); }
        internal string SourceCommitment() => (string)Scalar("SELECT group_concat(revision_id||session_date||open||high||low||close||volume||source_row) FROM (SELECT * FROM research_dataset_observations ORDER BY revision_id,session_date)");
        public void Dispose() => Store.Dispose();
    }

    private static string Payload(string symbol, bool falling)
    {
        var rows = new List<object>(); var ny = TimeZoneInfo.FindSystemTimeZoneById("America/New_York"); var index = 0;
        for (var day = AlpacaHistoricalResearchIntake.Earliest; day <= AlpacaHistoricalResearchIntake.Latest; day = day.AddDays(1))
        {
            if (!EtfHistoricalReplayCalendar.IsSession(day)) continue;
            var price = falling ? 1000m - index / 4m : 100m + index / 10m;
            if (!falling && day == new DateOnly(2025, 1, 8)) price = 100m;
            var timestamp = TimeZoneInfo.ConvertTimeToUtc(day.ToDateTime(TimeOnly.MinValue), ny);
            rows.Add(new { t = timestamp.ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", CultureInfo.InvariantCulture), o = price, h = price + 2, l = price - 2, c = price + 1, v = 100000 + index++ });
        }
        return JsonSerializer.Serialize(new { symbol, bars = rows, next_page_token = (string?)null });
    }

    private sealed class Transport(string payload) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken) =>
            Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = new StringContent(payload, Encoding.UTF8, "application/json") });
    }
    private sealed class Governor : IFinanceResearchResourceGovernor
    {
        internal int Calls;
        internal FinanceResearchResourceDecisionKind Decision { get; set; } = FinanceResearchResourceDecisionKind.Allow;
        internal Func<Task>? BeforeAllow { get; init; }
        public async Task<FinanceResearchResourceDecision> EvaluateAsync(DateTimeOffset nowUtc, CancellationToken cancellationToken)
        {
            Interlocked.Increment(ref Calls);
            if (BeforeAllow is not null) await BeforeAllow();
            return new(Decision, nowUtc, FinanceResearchResourceGovernorOptions.CurrentVersion, ["fixture.resource." + Decision],
                new(10, 10, 8L * 1024 * 1024 * 1024, 100L * 1024 * 1024 * 1024, 1, null, false, "Healthy", nowUtc), "RESEARCH", 0m, "NONE");
        }
    }
}
