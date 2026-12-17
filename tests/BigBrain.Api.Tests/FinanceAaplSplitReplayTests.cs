using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;

namespace BigBrain.Api.Tests;

// Generated prices and symbolic revision metadata only; never retained provider data.
public sealed class FinanceAaplSplitReplayTests
{
    private static BacktestMarketBar[] Bars() => new[] { new DateOnly(2020, 8, 27), new(2020, 8, 28), new(2020, 8, 31), new(2020, 9, 1) }
        .Select(d => new BacktestMarketBar(new(BacktestAaplSplitLineage.Instrument), BacktestAaplSplitLineage.PriceRevision,
            d, d < BacktestAaplSplitLineage.EffectiveSession ? 400m : 100m,
            d < BacktestAaplSplitLineage.EffectiveSession ? 400m : 100m,
            new(d.ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero), 1000)).ToArray();
    private static BacktestAaplSplitLineage Lineage(BacktestMarketBar[] bars) => new(
        BacktestAaplSplitLineage.CurrentVersion, BacktestAaplSplitLineage.Instrument, BacktestAaplSplitLineage.PriceRevision,
        BacktestAaplSplitLineage.IssuerUrl, BacktestAaplSplitLineage.ReuseUrl,
        new(2026, 12, 13, 0, 0, 0, TimeSpan.Zero), BacktestAaplSplitLineage.SnapshotHash(bars),
        new(2020, 7, 30), new(2020, 8, 24), new(2020, 8, 31), 4, 1);
    private static BacktestRunConfiguration Config(BacktestMarketBar[] bars)
    {
        var strategy = new BuyAndHoldResearchStrategy();
        return new([BacktestAaplSplitLineage.PriceRevision], "research-no-features-v1", strategy.Identity, strategy.Parameters,
            DeterministicBacktestEngine.SimulationModel, BacktestCostModel.Conservative, 100_000m,
            [BacktestAaplSplitLineage.Instrument], bars[0].SessionDate, bars[^1].SessionDate,
            DeterministicBacktestEngine.SizingPolicy, 0, BacktestAaplSplitLineage.CurrentVersion, BacktestFillModel.NextSessionOpen)
        { AaplSplitLineage = Lineage(bars) };
    }
    private static BacktestResult Run(BacktestRunConfiguration config, BacktestMarketBar[] bars) =>
        DeterministicBacktestEngine.Run(config, new BuyAndHoldResearchStrategy(), bars, []);

    [Fact]
    public void StandaloneSplitIdentityRemainsByteIdentical()
    {
        // Captured from the unmodified a9aabec Release assembly before the combined replay change.
        var bars = Bars(); var result = Run(Config(bars), bars);
        Assert.Equal("sha256:ae9a971711579ba229cfe80b0aa3a15102e5995ac433db1f1d7189de869078c0", result.Checksum);
        Assert.Equal("fa897f9c5efefa3faf41d1b388052ece4988b7ba165efdf76166c8dc4d9af78b", BacktestAaplSplitLineage.SnapshotHash(result));
    }

    [Fact]
    public void CarriedPositionAndGrossHoldingsConvertExactlyWithCashAndValuePreserved()
    {
        var bars = Bars(); var config = Config(bars); var result = Run(config, bars);
        var fill = Assert.Single(result.Fills); Assert.Equal(249, fill.Quantity); Assert.Equal(400m, fill.ReferenceOpen);
        var split = Assert.Single(result.Events, x => x.Type == "STOCK_SPLIT");
        Assert.Equal(996, split.PositionQuantity); Assert.Equal(fill.CashAfter, split.Cash);
        Assert.Equal(100m, split.MarkPrice); Assert.Equal(result.EquityCurve[1].TotalEquity, split.Equity);
        using var detail = JsonDocument.Parse(split.Detail); var d = detail.RootElement;
        Assert.Equal(996, d.GetProperty("grossPositionAfter").GetInt32());
        Assert.Equal(d.GetProperty("averageCostBefore").GetDecimal() / 4m, d.GetProperty("averageCostAfter").GetDecimal());
        Assert.Equal(0m, result.Metrics.GrossReturn); Assert.True(result.Metrics.NetReturn < 0);
        Assert.Equal(result.EquityCurve[1].TotalEquity, result.EquityCurve[^1].TotalEquity);
        Assert.True(split.KnowledgeTimeUtc < split.EventTimeUtc);
        Assert.Equal(UsMarketCalendar.Session(split.Session)!.OpenUtc, split.EventTimeUtc);
        var legacy = Run(config with { AaplSplitLineage = null }, bars);
        Assert.Equal(legacy.Events.Where(x => x.Session < split.Session), result.Events.Where(x => x.Session < split.Session));
        Assert.True(legacy.Metrics.GrossReturn < -.7m); Assert.NotEqual(legacy.RunId, result.RunId);
        Assert.DoesNotContain("aaplSplitLineage", JsonSerializer.Serialize(legacy, JsonSerializerOptions.Web));
        Assert.DoesNotContain("dividendReceivable", JsonSerializer.Serialize(result, JsonSerializerOptions.Web));
    }

    [Fact]
    public void FirstPostSplitOpenPurchaseIsNotMultipliedAndUsesRawPrice()
    {
        var bars = Bars()[1..]; var result = Run(Config(bars), bars);
        var split = Assert.Single(result.Events, x => x.Type == "STOCK_SPLIT");
        var fill = Assert.Single(result.Fills);
        Assert.Equal(0, split.PositionQuantity); Assert.Equal(100m, fill.ReferenceOpen);
        Assert.Equal(999, fill.Quantity); Assert.Equal(99900m, result.EquityCurve[^1].HoldingsValue);
        Assert.True(split.Sequence < result.Events.Single(x => x.Type == "SIMULATED_FILL").Sequence);
        Assert.Equal(0m, result.Metrics.GrossReturn);
    }

    [Theory]
    [InlineData("version")]
    [InlineData("ratio")]
    [InlineData("record")]
    [InlineData("announcement")]
    [InlineData("effective")]
    [InlineData("source")]
    [InlineData("rights")]
    [InlineData("revision")]
    [InlineData("instrument")]
    [InlineData("snapshot")]
    [InlineData("acquisition")]
    [InlineData("capital")]
    [InlineData("cost")]
    [InlineData("feature-id")]
    [InlineData("interval")]
    [InlineData("missing-prior")]
    [InlineData("missing-effective")]
    [InlineData("duplicate")]
    [InlineData("quantity-bound")]
    [InlineData("price-bound")]
    [InlineData("volume")]
    [InlineData("knowledge")]
    [InlineData("cash")]
    public void InvalidContextFailsClosed(string failure)
    {
        var bars = Bars(); var config = Config(bars); var lineage = config.AaplSplitLineage!;
        lineage = failure switch
        {
            "version" => lineage with { Version = "other" },
            "ratio" => lineage with { NewShares = 3 },
            "record" => lineage with { RecordDate = new(2020, 8, 25) },
            "announcement" => lineage with { AnnouncementDate = new(2020, 8, 31) },
            "effective" => lineage with { FirstAdjustedSession = new(2020, 9, 1) },
            "source" => lineage with { SourceUrl = "https://example.com" },
            "rights" => lineage with { RightsUrl = "unverified" },
            "revision" => lineage with { MarketRevisionId = "other" },
            "instrument" => lineage with { InstrumentId = "US:XNAS:MSFT" },
            "snapshot" => lineage with { PriceSnapshotSha256 = new('a', 64) },
            "acquisition" => lineage with { EvidenceObservedAtUtc = new(2020, 8, 30, 0, 0, 0, TimeSpan.Zero) },
            _ => lineage
        };
        config = config with { AaplSplitLineage = lineage };
        config = failure switch
        {
            "capital" => config with { InitialCapital = decimal.MaxValue },
            "cost" => config with { CostModel = BacktestCostModel.Zero },
            "feature-id" => config with { FeatureRevisionId = "features" },
            "interval" => config with { From = new(2020, 8, 21) },
            "cash" => config with { CashDividendLineage = new("v1", "", "", "", "", default, "", "", []) },
            _ => config
        };
        if (failure == "missing-prior") bars = bars.Where(x => x.SessionDate != new DateOnly(2020, 8, 28)).ToArray();
        if (failure == "missing-effective") bars = bars.Where(x => x.SessionDate != new DateOnly(2020, 8, 31)).ToArray();
        if (failure == "duplicate") bars = [.. bars, bars[0]];
        if (failure == "price-bound") bars[0] = bars[0] with { Open = .001m };
        if (failure == "quantity-bound") bars[0] = bars[0] with { Open = .01m };
        if (failure == "volume") bars[0] = bars[0] with { Volume = null };
        if (failure == "knowledge") bars[0] = bars[0] with { KnowledgeTimeUtc = default };
        if (failure is "missing-prior" or "missing-effective" or "duplicate" or "price-bound" or "quantity-bound" or "volume" or "knowledge")
            config = config with { AaplSplitLineage = lineage with { PriceSnapshotSha256 = BacktestAaplSplitLineage.SnapshotHash(bars) } };
        Assert.Throws<ArgumentException>(() => Run(config, bars));
    }

    [Fact]
    public void FeatureInputsCustomStrategiesAndBenchmarkAreRejected()
    {
        var bars = Bars(); var config = Config(bars);
        Assert.Throws<ArgumentException>(() => DeterministicBacktestEngine.Run(config, new BuyAndHoldResearchStrategy(), bars,
            [new(new(BacktestAaplSplitLineage.Instrument), bars[0].SessionDate, "sma.10", 1, default, "other")]));
        Assert.Throws<ArgumentException>(() => DeterministicBacktestEngine.Run(config, new BuyAndHoldResearchStrategy(), bars, [], .1m));
        var strategy = new SmaCrossoverResearchStrategy();
        Assert.Throws<ArgumentException>(() => DeterministicBacktestEngine.Run(config with { Strategy = strategy.Identity, StrategyParameters = strategy.Parameters }, strategy, bars, []));
    }

    [Theory]
    [InlineData("none")]
    [InlineData(BacktestCashDividendLineage.CurrentVersion)]
    [InlineData(BacktestCashDividendLineage.SessionSettlementVersion)]
    public void OriginalNoSplitAndCashDividendIdentitiesStayByteIdentical(string version)
    {
        var bars = Bars(); var config = Config(bars) with { AaplSplitLineage = null };
        if (version != "none") config = config with
        {
            CashDividendLineage = new(version,
            BacktestAaplSplitLineage.Instrument, BacktestAaplSplitLineage.PriceRevision, "fixture:no-network",
            new string('a', 64), new(2026, 12, 13, 0, 0, 0, TimeSpan.Zero), new string('b', 64), "generated",
            [new(new(2020, 7, 30), new(2020, 8, 31), new(2020, 8, 31), new(2020, 9, 1), 1m)])
        };
        var result = Run(config, bars);
        // Captured against the original engine at aaca9df; full JSON compared before pinning.
        var expected = version switch
        {
            "none" => "backtest-4bb45890025b4ca6|sha256:0626ef4a6d604a190182af9ff670e7a74df7454f8e736725c41cd20a0f08a2ce|8bf9da9a35b7fbf3bd623daa7d758269978a551af87eb86ca6e7bfa2be89d58b",
            "single-instrument-cash-dividends-v1" => "backtest-97f125b47bfbad1e|sha256:9e10e483ad784dc22ea05a055c6a6903cc28b19152a22247992dc0ddf94a9076|2cd2055acf4ed6cdbb8bad39019ee717b0a01915561fb1a4162d849c95977cab",
            "single-instrument-cash-dividends-v2" => "backtest-7d87a14f73e17acf|sha256:e9a784d93ff93384e3993b9b1f50b03e2569b2de152591e3556f9ead06d37763|cf2368ff21574c8a0254660f3ae5dc118a391ab8f81a0bc7c9d8fc7ca4acb605",
            _ => throw new InvalidOperationException()
        };
        Assert.Equal(expected, result.RunId + "|" + result.Checksum + "|" + BacktestAaplSplitLineage.SnapshotHash(result));
    }

    private static FinanceResearchDatasetItem Item() => new(
        BacktestAaplSplitLineage.PriceRevision, BacktestAaplSplitLineage.PriceRevision,
        AlpacaHistoricalResearchScope.Equity.Product + ":" + BacktestAaplSplitLineage.Instrument, "fixture",
        "Alpaca / " + AlpacaHistoricalResearchScope.Equity.Product, "Equity", "AAPL", "XNAS", "DailyOhlcv",
        BacktestAaplSplitLineage.PriceRevision[19..], "", BacktestAaplSplitLineage.PriceRevision[19..], 2170,
        "2016-12-20", "2025-08-08", 0, 0, 0, 0, 0, 0, 0, 0, "Pass", 0, 1, 1, "fixture", "Allow",
        AlpacaHistoricalResearchScope.Equity.OwnerEvidence, "Pass", "Raw", "PROVIDER_REQUEST_ADJUSTMENT_RAW", "Unverified", "fixture", [],
        Enum.GetValues<ResearchDatasetPurpose>().Select(p => new ResearchCapabilityDecision(p,
            p == ResearchDatasetPurpose.ExploratoryStatistics ? ResearchEligibilityState.EligibleWithLimitations : ResearchEligibilityState.Ineligible, [])).ToArray(), false);

    [Fact]
    public void CombinedContextPersistsNativelyWithoutPromotingRawEligibility()
    {
        var bars = Bars(); var item = Item(); var before = JsonSerializer.Serialize(item);
        var result = FinanceAaplSplitReplay.Evaluate(item, bars, Lineage(bars));
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        Assert.True(FinanceAaplSplitReplay.Persist(fixture.Market.DatabasePath, result));
        Assert.False(FinanceAaplSplitReplay.Persist(fixture.Market.DatabasePath, result));
        var stored = new EodhdMarketMemory(fixture.Market).BacktestResult(result.RunId)!;
        Assert.Equal(result.Checksum, Run(stored.Configuration, bars).Checksum);
        Assert.Equal(JsonSerializer.Serialize(result, JsonSerializerOptions.Web), JsonSerializer.Serialize(stored, JsonSerializerOptions.Web));
        Assert.Equal(before, JsonSerializer.Serialize(item));
        Assert.All(item.Capabilities.Where(x => x.Purpose != ResearchDatasetPurpose.ExploratoryStatistics), x => Assert.Equal(ResearchEligibilityState.Ineligible, x.State));
        var changed = Lineage(bars) with { EvidenceObservedAtUtc = Lineage(bars).EvidenceObservedAtUtc.AddSeconds(1) };
        Assert.NotEqual(result.RunId, FinanceAaplSplitReplay.Evaluate(item, bars, changed).RunId);
    }

    [Theory]
    [InlineData("basis")]
    [InlineData("rights")]
    [InlineData("revision")]
    [InlineData("symbol")]
    [InlineData("capability")]
    [InlineData("source")]
    [InlineData("promotion")]
    [InlineData("bar")]
    public void RawIdentityCannotBeSubstituted(string failure)
    {
        var item = Item(); var bars = Bars();
        item = failure switch
        {
            "basis" => item with { PriceBasisClaim = "Adjusted" },
            "rights" => item with { ExternalRights = "Unknown" },
            "revision" => item with { RevisionId = "other" },
            "symbol" => item with { Symbol = "MSFT" },
            "capability" => item with { Capabilities = [] },
            "source" => item with { SourceClaim = "other" },
            "promotion" => item with { CanonicalPromoted = true },
            _ => item
        };
        if (failure == "bar") bars[0] = bars[0] with { MarketRevisionId = "other" };
        Assert.Throws<InvalidDataException>(() => FinanceAaplSplitReplay.Evaluate(item, bars, Lineage(bars)));
    }
}
