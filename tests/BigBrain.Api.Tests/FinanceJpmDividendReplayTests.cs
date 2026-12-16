using System.Globalization;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Extensions.Configuration;

namespace BigBrain.Api.Tests;

// Generated prices and symbolic catalog metadata only; no issuer bytes or actual retained catalog.
public sealed class FinanceJpmDividendReplayTests
{
    private static readonly FinanceIssuerDividendReplay Jpm = FinanceJpmDividendReplay.AcceptedJpm;
    private static readonly FinanceIssuerDividendReplay Jnj = FinanceJnjDividendReplay.AcceptedJnj;
    private static readonly DateTimeOffset Observed = DateTimeOffset.ParseExact(
        "2026-12-16T07:47:50.5276070+00:00", "O", CultureInfo.InvariantCulture);
    private static readonly DateOnly[] Sessions =
    [
        new(2025, 6, 30), new(2025, 7, 1), new(2025, 7, 2), new(2025, 7, 3),
        new(2025, 7, 7), new(2025, 7, 8), new(2025, 7, 9), new(2025, 7, 10), new(2025, 7, 11),
        new(2025, 7, 14), new(2025, 7, 15), new(2025, 7, 16), new(2025, 7, 17), new(2025, 7, 18),
        new(2025, 7, 21), new(2025, 7, 22), new(2025, 7, 23), new(2025, 7, 24), new(2025, 7, 25),
        new(2025, 7, 28), new(2025, 7, 29), new(2025, 7, 30), new(2025, 7, 31), new(2025, 8, 1)
    ];

    [Fact]
    public void ExactCommonShareEventAndRetrospectiveEvidenceArePinned()
    {
        Assert.Equal("US:XNYS:JPM", Jpm.Instrument);
        Assert.Equal("ed45b541beba02b2bd51ef04afa697f5797d70af6aa2ce680433235560dd768e", Jpm.SourceHash);
        Assert.Equal("alpaca-sip-history-c4fe78856371f83ef34b1c12266f756174086daf5f0f76c8da9716d34d8dbf18", Jpm.PriceRevision);
        Assert.Equal("https://www.jpmorganchase.com/ir/news/2025/jpmc-declares-common-stock-dividend-5-19", Jpm.SourceUrl);
        Assert.Contains("https://jpmorganchaseco.gcs-web.com/ir/shareholder-information/dividend-history?mobile=1", Jpm.Evidence);
        Assert.Equal(new BacktestCashDividend(new(2025, 5, 19), new(2025, 7, 3), new(2025, 7, 3), new(2025, 7, 31), 1.40m), Jpm.Dividend);
        Assert.Equal(Sessions[0], Jpm.From); Assert.Equal(Sessions[^1], Jpm.To);
        Assert.Equal(Observed, Jpm.EvidenceObserved);
    }

    [Fact]
    public void JulyThirdEntitlementAndJulyThirtyFirstPaymentUseNativeSettlementOnce()
    {
        var bars = Bars(Jpm); var item = Item(Jpm); var before = JsonSerializer.Serialize(item);
        var result = Jpm.Evaluate(item, bars, Jpm.CreateLineage(bars, Observed));
        Assert.Equal(Sessions, result.EquityCurve.Select(x => x.Session));
        Assert.True(UsMarketCalendar.IsSession(new(2025, 7, 3)));
        Assert.False(UsMarketCalendar.IsSession(new(2025, 7, 4)));
        var fill = Assert.Single(result.Fills);
        Assert.Equal(new DateOnly(2025, 7, 1), fill.FillSession);
        Assert.Equal(999, fill.Quantity); Assert.Equal(30.07m, fill.CashAfter);
        var entitlement = Assert.Single(result.Events, x => x.Type == "DIVIDEND_ENTITLEMENT");
        var payment = Assert.Single(result.Events, x => x.Type == "DIVIDEND_PAYMENT");
        Assert.Equal(new DateOnly(2025, 7, 3), entitlement.Session);
        Assert.Equal(new DateOnly(2025, 7, 31), payment.Session);
        Assert.Equal(999, entitlement.PositionQuantity); Assert.Equal(999, payment.PositionQuantity);
        Assert.Equal(UsMarketCalendar.Session(entitlement.Session)!.OpenUtc, entitlement.EventTimeUtc);
        Assert.Equal(UsMarketCalendar.Session(payment.Session)!.OpenUtc, payment.EventTimeUtc);
        Assert.True(entitlement.KnowledgeTimeUtc < entitlement.EventTimeUtc);
        Assert.All(result.EquityCurve.Where(x => x.Session < entitlement.Session), x => Assert.Equal(0m, x.DividendReceivable));
        Assert.All(result.EquityCurve.Where(x => x.Session >= entitlement.Session && x.Session < payment.Session), x =>
        {
            Assert.Equal(1398.60m, x.DividendReceivable);
            Assert.Equal(30.07m, x.Cash); Assert.Equal(101328.67m, x.TotalEquity);
        });
        Assert.All(result.EquityCurve.Where(x => x.Session >= payment.Session), x =>
        {
            Assert.Equal(0m, x.DividendReceivable);
            Assert.Equal(1428.67m, x.Cash); Assert.Equal(101328.67m, x.TotalEquity);
        });
        using var detail = JsonDocument.Parse(payment.Detail);
        Assert.Equal("2025-07-31", detail.RootElement.GetProperty("payableDate").GetString());
        Assert.Equal("2025-07-31", detail.RootElement.GetProperty("bookingSession").GetString());
        Assert.Equal("BEFORE_SESSION_OPEN_FILLS", detail.RootElement.GetProperty("timing").GetString());
        Assert.Equal(UsMarketCalendar.Version, detail.RootElement.GetProperty("calendarVersion").GetString());
        Assert.Equal(.013986m, result.Metrics.GrossReturn); Assert.Equal(.0132867m, result.Metrics.NetReturn);
        Assert.Equal("RESEARCH", result.Status);
        Assert.Contains(result.Limitations, x => x.Contains("do not establish complete corporate actions, total return", StringComparison.Ordinal));
        Assert.Equal(before, JsonSerializer.Serialize(item));
        Assert.All(item.Capabilities.Where(x => x.Purpose != ResearchDatasetPurpose.ExploratoryStatistics),
            x => Assert.Equal(ResearchEligibilityState.Ineligible, x.State));
        var priceOnly = DeterministicBacktestEngine.Run(result.Configuration with { CashDividendLineage = null },
            new BuyAndHoldResearchStrategy(), bars, []);
        Assert.Equal(result.Fills, priceOnly.Fills);
        Assert.Equal(1398.60m, result.Metrics.FinalEquity - priceOnly.Metrics.FinalEquity);
    }

    [Fact]
    public void XomIssuerEvidenceSettlesOnlyTheAdmittedCashDividend()
    {
        var xom = FinanceXomDividendReplay.AcceptedXom;
        var bars = Bars(xom);
        var item = Item(xom);
        var lineage = xom.CreateLineage(bars, xom.EvidenceObserved);
        var result = xom.Evaluate(item, bars, lineage);

        Assert.Equal(22, result.EquityCurve.Count);
        Assert.Equal(new DateOnly(2025, 5, 13), Assert.Single(result.Fills).FillSession);
        Assert.Equal(new DateOnly(2025, 5, 15), Assert.Single(result.Events, x => x.Type == "DIVIDEND_ENTITLEMENT").Session);
        Assert.Equal(new DateOnly(2025, 6, 10), Assert.Single(result.Events, x => x.Type == "DIVIDEND_PAYMENT").Session);
        Assert.Equal(.99m * Assert.Single(result.Fills).Quantity,
            result.EquityCurve.Single(x => x.Session == new DateOnly(2025, 5, 15)).DividendReceivable);
        Assert.DoesNotContain(result.EquityCurve, x => x.Session == new DateOnly(2025, 5, 26));
        Assert.Throws<InvalidDataException>(() => xom.Evaluate(Item(Jpm), bars, lineage));
        Assert.Throws<InvalidDataException>(() => xom.Evaluate(item, bars, Jpm.CreateLineage(bars, Observed)));
        Assert.False(xom.IsCommand([Jnj.ReplayCommand]));
    }

    [Fact]
    public void NativeReplayRoundTripsAndWritesIdempotentlyWithoutReplacingConflictingEvidence()
    {
        var bars = Bars(Jpm); var lineage = Jpm.CreateLineage(bars, Observed);
        var result = Jpm.Evaluate(Item(Jpm), bars, lineage);
        var restored = JsonSerializer.Deserialize<BacktestResult>(JsonSerializer.Serialize(result))!;
        var replay = DeterministicBacktestEngine.Run(restored.Configuration, new BuyAndHoldResearchStrategy(), bars, []);
        Assert.Equal(JsonSerializer.Serialize(result), JsonSerializer.Serialize(replay));
        var changed = Jpm.Evaluate(Item(Jpm), bars, lineage with { AcquiredAtUtc = Observed.AddTicks(1) });
        Assert.NotEqual(result.RunId, changed.RunId); Assert.NotEqual(result.Checksum, changed.Checksum);
        Assert.Equal(result.EquityCurve, changed.EquityCurve);
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        Assert.True(FinanceBacktestPersistence.PersistInitializedReplay(fixture.Market.DatabasePath, result));
        Assert.False(FinanceBacktestPersistence.PersistInitializedReplay(fixture.Market.DatabasePath, replay));
        Assert.Throws<InvalidOperationException>(() => FinanceBacktestPersistence.PersistInitializedReplay(
            fixture.Market.DatabasePath, changed with { RunId = result.RunId }));
        var stored = new EodhdMarketMemory(fixture.Market).BacktestResult(result.RunId)!;
        Assert.Equal(JsonSerializer.Serialize(result, JsonSerializerOptions.Web), JsonSerializer.Serialize(stored, JsonSerializerOptions.Web));
        Assert.Equal(1, fixture.Count("backtest_runs")); Assert.Equal(24, fixture.Count("backtest_equity"));
        Assert.Equal(1, fixture.Count("backtest_catalog_projection"));
    }

    [Fact]
    public void JnjGeneratedFixtureRetainsBaselineRunIdAndChecksum()
    {
        var bars = Bars(Jnj); var lineage = Jnj.CreateLineage(bars, Jnj.EvidenceObserved);
        var result = FinanceJnjDividendReplay.Evaluate(Item(Jnj), bars, lineage);
        // Captured from the unchanged implementation at 5a21a7e8, using these generated bars.
        Assert.Equal("backtest-e5181951caff1991", result.RunId);
        Assert.Equal("sha256:0065b118b0e730b7ddd0197d69ad079838f63ca0d1430452087f980bf3ffa572", result.Checksum);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void AcceptedIssuersRejectEachOthersCatalogBarsLineageAndIndividualSourceFields(bool useJpm)
    {
        var accepted = useJpm ? Jpm : Jnj; var other = useJpm ? Jnj : Jpm;
        var bars = Bars(accepted); var lineage = accepted.CreateLineage(bars, Observed);
        Assert.Throws<InvalidDataException>(() => accepted.Evaluate(Item(other), bars, lineage));
        Assert.Throws<InvalidDataException>(() => accepted.Evaluate(Item(accepted), Bars(other), lineage));
        Assert.Throws<InvalidDataException>(() => accepted.Evaluate(Item(accepted), bars, other.CreateLineage(bars, Observed)));
        foreach (var substituted in new[]
        {
            lineage with { InstrumentId = other.Instrument }, lineage with { MarketRevisionId = other.PriceRevision },
            lineage with { SourceUrl = other.SourceUrl }, lineage with { SourceArtifactSha256 = other.SourceHash },
            lineage with { QualificationEvidence = other.Evidence }, lineage with { Events = [other.Dividend] }
        }) Assert.Throws<InvalidDataException>(() => accepted.Evaluate(Item(accepted), bars, substituted));
        Assert.False(accepted.IsCommand([other.Command])); Assert.False(accepted.IsCommand([other.ReplayCommand]));
    }

    [Fact]
    public void IncompleteExpandedOrAlteredJpmSnapshotsAndEventsFailClosed()
    {
        var bars = Bars(Jpm); var lineage = Jpm.CreateLineage(bars, Observed); var dividend = Jpm.Dividend;
        foreach (var missing in Sessions)
        {
            var incomplete = bars.Where(x => x.SessionDate != missing).ToArray();
            Assert.Throws<InvalidDataException>(() => Jpm.Evaluate(Item(Jpm), incomplete, Jpm.CreateLineage(incomplete, Observed)));
        }
        foreach (var extra in new DateOnly[] { new(2025, 7, 4), new(2025, 6, 27), new(2025, 8, 4), new(2016, 12, 20) })
        {
            var expanded = bars.Append(Bar(Jpm, extra)).OrderBy(x => x.SessionDate).ToArray();
            Assert.Throws<InvalidDataException>(() => Jpm.Evaluate(Item(Jpm), expanded, Jpm.CreateLineage(expanded, Observed)));
        }
        foreach (var altered in new[]
        {
            dividend with { AnnouncementDate = dividend.AnnouncementDate.AddDays(1) },
            dividend with { ExDate = dividend.ExDate.AddDays(-1) }, dividend with { RecordDate = dividend.RecordDate.AddDays(1) },
            dividend with { PayableDate = dividend.PayableDate.AddDays(1) }, dividend with { AmountPerShare = 1.30m }
        }) Assert.Throws<InvalidDataException>(() => Jpm.Evaluate(Item(Jpm), bars, lineage with { Events = [altered] }));
        Assert.Throws<InvalidDataException>(() => Jpm.Evaluate(Item(Jpm), bars, lineage with { Events = [dividend, dividend] }));
        bars[0] = bars[0] with { Close = 101m };
        Assert.Throws<InvalidDataException>(() => Jpm.Evaluate(Item(Jpm), bars, lineage));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void WriteRequiresExactAcceptedEvidenceTimeAndKnownCommand(bool useJpm)
    {
        var accepted = useJpm ? Jpm : Jnj; var clock = new Clock();
        string[] Args(DateTimeOffset time) => [accepted.ReplayCommand, "generated.html", "--evidence-utc", time.ToString("O", CultureInfo.InvariantCulture)];
        Assert.Equal(accepted.EvidenceObserved, accepted.RequireEvidenceTime(Args(accepted.EvidenceObserved), clock));
        foreach (var time in new[] { accepted.EvidenceObserved.AddTicks(-1), accepted.EvidenceObserved.AddTicks(1),
            accepted.EvidenceObserved.ToOffset(TimeSpan.FromHours(1)), clock.GetUtcNow().AddDays(1),
            new DateTimeOffset(accepted.To.ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero) })
            Assert.Throws<InvalidDataException>(() => accepted.RequireEvidenceTime(Args(time), clock));
        Assert.Throws<InvalidDataException>(() => accepted.RequireEvidenceTime([.. Args(accepted.EvidenceObserved), "--from", "2016-12-20"], clock));
        Assert.Throws<InvalidDataException>(() => accepted.RequireEvidenceTime(["finance-unknown-dividend-replay", .. Args(accepted.EvidenceObserved).Skip(1)], clock));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void GeneratedSourceCannotReachStorageOrExposeLocalPaths(bool persist)
    {
        var root = Path.Combine(Path.GetTempPath(), "jpm-replay-test-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        try
        {
            var source = Path.Combine(root, "source.html"); var database = Path.Combine(root, "absent.db");
            File.WriteAllText(source, "generated fixture, not official issuer bytes");
            var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            {
                [EodhdFinanceOptions.Section + ":DatabasePath"] = database,
                [FinanceDatasetOptions.Section + ":QuarantineDirectory"] = Path.Combine(root, "quarantine")
            }).Build();
            using var output = new StringWriter(CultureInfo.InvariantCulture);
            Assert.Equal(1, FinanceJpmDividendReplay.Run([persist ? Jpm.ReplayCommand : Jpm.Command, source,
                "--evidence-utc", Observed.ToString("O", CultureInfo.InvariantCulture)], config, new Clock(), output));
            Assert.Equal((persist ? "JpmDividendReplayRejectedOrUncertain" : "JpmDividendPreviewRejected") + Environment.NewLine, output.ToString());
            Assert.False(File.Exists(database)); Assert.Empty(Directory.GetDirectories(root)); Assert.Single(Directory.GetFiles(root));
        }
        finally { Directory.Delete(root, recursive: true); }
    }

    private sealed class Clock : TimeProvider { public override DateTimeOffset GetUtcNow() => Observed.AddDays(1); }
    private static BacktestMarketBar Bar(FinanceIssuerDividendReplay issuer, DateOnly day) => new(new(issuer.Instrument),
        issuer.PriceRevision, day, 100m, 100m, new(day.ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero), 1000);
    private static BacktestMarketBar[] Bars(FinanceIssuerDividendReplay issuer) =>
        Enumerable.Range(0, issuer.To.DayNumber - issuer.From.DayNumber + 1).Select(issuer.From.AddDays)
            .Where(UsMarketCalendar.IsSession).Select(day => Bar(issuer, day)).ToArray();
    private static FinanceResearchDatasetItem Item(FinanceIssuerDividendReplay issuer) => new(
        issuer.PriceRevision, issuer.PriceRevision, AlpacaHistoricalResearchScope.Equity.Product + ":" + issuer.Instrument, "fixture",
        "Alpaca / " + AlpacaHistoricalResearchScope.Equity.Product, "Equity", issuer.Symbol, "XNYS", "DailyOhlcv",
        issuer.PriceRevision[19..], "", issuer.PriceRevision[19..], 2170, "2016-12-20", "2025-08-08",
        0, 0, 0, 0, 0, 0, 0, 0, "Pass", 0, 1, 1, "fixture", "ApprovedByOwner", AlpacaHistoricalResearchScope.Equity.OwnerEvidence,
        "Pass", "Raw", "PROVIDER_REQUEST_ADJUSTMENT_RAW", "Unverified", "fixture", [],
        Enum.GetValues<ResearchDatasetPurpose>().Select(p => new ResearchCapabilityDecision(p,
            p == ResearchDatasetPurpose.ExploratoryStatistics ? ResearchEligibilityState.EligibleWithLimitations : ResearchEligibilityState.Ineligible, [])).ToArray(), false);
}
