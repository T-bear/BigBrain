using System.Globalization;
using System.Net;
using System.Text;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;

namespace BigBrain.Api.Tests;

public sealed class FinanceEodhdAcquisitionCycleTests
{
    private static readonly DateTimeOffset Morning = new(2026, 8, 18, 1, 0, 0, TimeSpan.Zero);

    [Theory]
    [InlineData("2026-08-17T21:59:00Z", "2026-08-14")]
    [InlineData("2026-08-17T22:00:00Z", "2026-08-17")]
    [InlineData("2026-08-18T01:00:00Z", "2026-08-17")]
    [InlineData("2026-08-16T23:00:00Z", "2026-08-14")]
    [InlineData("2026-12-26T01:00:00Z", "2026-12-24")]
    [InlineData("2026-03-09T21:00:00Z", "2026-03-06")]
    public void TargetUsesCompletedSessionAndRecoversMissedWindow(string now, string expected) =>
        Assert.Equal(DateOnly.Parse(expected, CultureInfo.InvariantCulture), FinanceEodhdAcquisitionCycle.TargetSession(DateTimeOffset.Parse(now, CultureInfo.InvariantCulture), 22));

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task AcquisitionFeaturesAndExistingDeterministicSchedulerProduceRetainedResultsOnce(bool pilot)
    {
        using var fixture = new OverviewFixture(); var clock = new Clock(Morning);
        if (pilot) FinanceSchemaCompatibilityTests.Install(fixture);
        var options = Active(fixture); var handler = new Source();
        var cycle = Cycle(options, fixture.Memory, clock);
        Assert.Equal("new-canonical-session", await cycle.RunAsync(TestContext.Current.CancellationToken, handler, clock.Delay));
        Assert.Equal(8, handler.Calls);
        Assert.Equal("already-checked-today", await cycle.RunAsync(TestContext.Current.CancellationToken, handler, clock.Delay));
        var reopened = new EodhdMarketMemory(options);
        Assert.Equal("already-checked-today", await Cycle(options, reopened, clock).RunAsync(TestContext.Current.CancellationToken, handler, clock.Delay));
        Assert.Equal(8, handler.Calls);
        Assert.Equal(new DateOnly(2026, 8, 17), reopened.LatestEodhdSession());
        reopened.BuildFeatures();
        Assert.True(reopened.ResearchDataReadiness(new(2026, 8, 17)).IsReady);
        var scheduler = new FinanceResearchOrchestrator(new() { Enabled = true }, reopened, new AllowGovernor());
        var due = Morning.AddHours(2);
        var first = scheduler.CheckAndRun(due, true, TestContext.Current.CancellationToken);
        Assert.True(first!.State == FinanceResearchOpportunityState.Completed, first.Reason + ": " + reopened.ResearchRun(first.ResearchRunId!)?.FailureReason);
        Assert.Equal(first.ResearchRunId, scheduler.CheckAndRun(due.AddHours(1), true, TestContext.Current.CancellationToken)!.ResearchRunId);
        Assert.Equal(2, reopened.AutonomousResearchSnapshot().TotalExperiments);
        Assert.NotEmpty(reopened.BacktestCatalog().Runs);
        Assert.False(reopened.Snapshot(true, true, true).Safety.LiveTradingEnabled);
    }

    [Theory]
    [InlineData("disabled")]
    [InlineData("expired")]
    [InlineData("account")]
    [InlineData("credential")]
    [InlineData("recovery")]
    public async Task ExistingGatesPreventAnyProviderRequest(string gate)
    {
        using var fixture = new OverviewFixture(); var clock = new Clock(Morning); var options = Active(fixture);
        if (gate == "disabled") options.Enabled = false;
        if (gate == "expired") options.EntitlementEndsAtUtc = Morning;
        if (gate == "account") options.AccountActive = false;
        if (gate == "credential") options.ApiToken = "";
        var source = new Source();
        var cycle = new FinanceEodhdAcquisitionCycle(options, new(), fixture.Memory, () => gate != "recovery", clock);
        Assert.Equal("no-provider-check", await cycle.RunAsync(TestContext.Current.CancellationToken, source, clock.Delay));
        Assert.Equal(0, source.Calls);
        Assert.Equal(0, fixture.Memory.RuntimeEvidence().AcquisitionAttempts);
    }

    [Theory]
    [InlineData("rate-limit")]
    [InlineData("empty")]
    [InlineData("future")]
    [InlineData("holiday")]
    public async Task FailedResponseBacksOffDurablyWithoutRetryOrInventingReadiness(string failure)
    {
        using var fixture = new OverviewFixture(); var clock = new Clock(Morning); var options = Active(fixture);
        var source = new Source { Failure = failure };
        Assert.Equal("failure", await Cycle(options, fixture.Memory, clock).RunAsync(TestContext.Current.CancellationToken, source, clock.Delay));
        var reopened = new EodhdMarketMemory(options);
        Assert.Equal("already-checked-today", await Cycle(options, reopened, clock).RunAsync(TestContext.Current.CancellationToken, source, clock.Delay));
        Assert.Equal(8, source.Calls); Assert.Equal(0, reopened.RuntimeEvidence().Observations);
        clock.Now = Morning.AddDays(1);
        var recovered = new Source();
        Assert.Equal("new-canonical-session", await Cycle(options, reopened, clock).RunAsync(TestContext.Current.CancellationToken, recovered, clock.Delay));
        Assert.Equal(8, recovered.Calls);
    }

    [Fact]
    public async Task CancellationMarksReservationInterruptedAndStopsFurtherRequests()
    {
        using var fixture = new OverviewFixture(); var clock = new Clock(Morning); var options = Active(fixture);
        using var cancel = new CancellationTokenSource(); var source = new Source { Cancel = cancel };
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => Cycle(options, fixture.Memory, clock).RunAsync(cancel.Token, source, clock.Delay));
        Assert.Equal(1, source.Calls);
        using var c = fixture.Open(); using var q = c.CreateCommand(); q.CommandText = "SELECT outcome FROM acquisitions";
        Assert.Equal("interrupted", q.ExecuteScalar());
        Assert.DoesNotContain(fixture.Memory.Snapshot(true, true, true).Watchlist, x => x.Price is not null);
    }

    [Fact]
    public void ReservationEnforcesDailyBudgetSpacingAndRestartWithoutNewSchema()
    {
        using var fixture = new OverviewFixture(); var now = Morning;
        var instrument = EodhdCatalog.Watchlist[0]; var target = new DateOnly(2026, 8, 17);
        var id = fixture.Memory.TryReserveEodAcquisition(instrument, target.AddYears(-1), target, now);
        Assert.NotNull(id);
        Assert.Null(fixture.Memory.TryReserveEodAcquisition(instrument, target.AddYears(-1), target, now.AddMinutes(1)));
        Assert.Null(fixture.Memory.TryReserveEodAcquisition(EodhdCatalog.Watchlist[1], target.AddYears(-1), target, now.AddSeconds(1)));
        var reopened = new EodhdMarketMemory(fixture.Options);
        Assert.Null(reopened.TryReserveEodAcquisition(instrument, target.AddYears(-1), target, now.AddMinutes(1)));
        using var c = fixture.Open(); using var q = c.CreateCommand();
        q.CommandText = "UPDATE acquisitions SET retries=19"; q.ExecuteNonQuery();
        Assert.Null(reopened.TryReserveEodAcquisition(EodhdCatalog.Watchlist[1], target.AddYears(-1), target, now.AddMinutes(1)));
    }

    private static EodhdFinanceOptions Active(OverviewFixture fixture) => fixture.Options with
    { Enabled = true, AccountActive = true, ApiToken = "synthetic-only", BaseUrl = "https://synthetic.invalid/api" };
    private static FinanceEodhdAcquisitionCycle Cycle(EodhdFinanceOptions options, EodhdMarketMemory memory, Clock clock) =>
        new(options, new(), memory, () => true, clock);

    private sealed class Clock(DateTimeOffset now) : TimeProvider
    {
        internal DateTimeOffset Now { get; set; } = now;
        public override DateTimeOffset GetUtcNow() => Now;
        internal Task Delay(TimeSpan duration, CancellationToken token)
        { token.ThrowIfCancellationRequested(); Now += duration; return Task.CompletedTask; }
    }
    private sealed class Source : HttpMessageHandler
    {
        internal int Calls { get; private set; }
        internal string? Failure { get; init; }
        internal CancellationTokenSource? Cancel { get; init; }
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken token)
        {
            Calls++; Cancel?.Cancel(); token.ThrowIfCancellationRequested();
            if (Failure == "rate-limit") return Task.FromResult(new HttpResponseMessage(HttpStatusCode.TooManyRequests));
            var query = request.RequestUri!.Query.Split('&').Select(x => x.Split('=')).ToDictionary(x => x[0], x => x[1]);
            var target = DateOnly.Parse(query["to"], CultureInfo.InvariantCulture);
            Assert.Equal(new DateOnly(2025, 8, target.Day + 1), DateOnly.Parse(query["from"], CultureInfo.InvariantCulture));
            var dates = Enumerable.Range(0, 365).Select(i => target.AddDays(i - 364)).Where(UsMarketCalendar.IsSession).ToArray();
            if (Failure == "empty") dates = [];
            if (Failure == "future") dates = [target.AddDays(1)];
            if (Failure == "holiday") dates = [new(2026, 7, 3), target];
            // Distinct payload per symbol, while retaining deterministic synthetic prices.
            var symbolSeed = EodhdCatalog.Watchlist.Single(x => request.RequestUri.AbsolutePath.EndsWith(x.ProviderSymbol, StringComparison.Ordinal)).Symbol.Length;
            var payload = JsonSerializer.Serialize(dates.Select((date, i) => new
            {
                date = date.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture),
                open = 100 + i + symbolSeed,
                high = 102 + i + symbolSeed,
                low = 99 + i + symbolSeed,
                close = 101 + i + symbolSeed,
                adjusted_close = 101 + i + symbolSeed,
                volume = 1000 + i,
                symbol = request.RequestUri.AbsolutePath
            }));
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = new StringContent(payload, Encoding.UTF8, "application/json") });
        }
    }
    private sealed class AllowGovernor : IFinanceResearchResourceGovernor
    {
        public Task<FinanceResearchResourceDecision> EvaluateAsync(DateTimeOffset nowUtc, CancellationToken cancellationToken) =>
            Task.FromResult(new FinanceResearchResourceDecision(FinanceResearchResourceDecisionKind.Allow, nowUtc,
                FinanceResearchResourceGovernorOptions.CurrentVersion, ["synthetic-resource-ready"],
                new(1, 1, 8L * 1024 * 1024 * 1024, 100L * 1024 * 1024 * 1024, 1, null, false, "Healthy", nowUtc), "RESEARCH", 0, "NONE"));
    }
}
