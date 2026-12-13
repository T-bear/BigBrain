using System.Collections.Immutable;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Tests;

public sealed class FinanceCashDividendBacktestTests
{
    private static readonly DateOnly First = new(2024, 3, 4);
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    private static BacktestCashDividend Dividend(int ex = 2, int pay = 4) => new(First.AddDays(-10), First.AddDays(ex), First.AddDays(ex), First.AddDays(pay), 2m);
    private static BacktestMarketBar[] Bars() => Enumerable.Range(0, 5).Select(i => new BacktestMarketBar(new("US:XNAS:MSFT"), "raw-v1",
        First.AddDays(i), 100m, 100m, new(First.AddDays(i).ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero), 1000)).ToArray();
    private static BacktestRunConfiguration Config(IResearchBacktestStrategy strategy, params BacktestCashDividend[] events) => new(
        ["raw-v1"], "none", strategy.Identity, strategy.Parameters, DeterministicBacktestEngine.SimulationModel,
        BacktestCostModel.Zero, 1000m, ["US:XNAS:MSFT"], First, First.AddDays(4), DeterministicBacktestEngine.SizingPolicy, 0,
        FillModel: BacktestFillModel.NextSessionOpen)
    {
        CashDividendLineage = new(BacktestCashDividendLineage.CurrentVersion, "US:XNAS:MSFT", "raw-v1", "fixture:no-network",
            new string('a', 64), new(2026, 12, 11, 0, 0, 0, TimeSpan.Zero), new string('b', 64), "synthetic retrospective fixture", events.ToImmutableArray())
    };
    private static BacktestResult Run(BacktestRunConfiguration config, IResearchBacktestStrategy strategy, BacktestMarketBar[]? bars = null) =>
        DeterministicBacktestEngine.Run(config, strategy, bars ?? Bars(), []);

    [Fact]
    public void ExDateOpenPurchaseHasNoEntitlementAndNoReinvestment()
    {
        var strategy = new BuyAndHoldResearchStrategy();
        var result = Run(Config(strategy, Dividend(ex: 1)), strategy);
        Assert.Single(result.Fills); Assert.Equal(10, result.Fills[0].Quantity);
        Assert.All(result.EquityCurve, x => { Assert.Equal(1000, x.TotalEquity); Assert.Equal(0m, x.DividendReceivable); });
        var entitlement = Assert.Single(result.Events, x => x.Type == "DIVIDEND_ENTITLEMENT");
        Assert.Equal(0, entitlement.PositionQuantity);
        Assert.True(entitlement.Sequence < result.Events.Single(x => x.Type == "SIMULATED_FILL").Sequence);
        Assert.Equal(0, result.Metrics.GrossReturn); Assert.Equal(0, result.Metrics.NetReturn);
    }

    [Fact]
    public void CarriedSharesAccrueThenPayWithoutDoubleCountingAndSurviveExDateSale()
    {
        var strategy = new ScriptedStrategy(sell: true);
        var result = Run(Config(strategy, Dividend()), strategy);
        Assert.Equal(2, result.Fills.Count); Assert.Equal(First.AddDays(2), result.Fills[1].FillSession);
        var ex = result.EquityCurve[2]; var beforePay = result.EquityCurve[3]; var paid = result.EquityCurve[4];
        Assert.Equal(20m, ex.DividendReceivable); Assert.Equal(1000, ex.Cash); Assert.Equal(1020, ex.TotalEquity);
        Assert.Equal(20m, beforePay.DividendReceivable); Assert.Equal(1000, beforePay.Cash);
        Assert.Equal(0m, paid.DividendReceivable); Assert.Equal(1020, paid.Cash); Assert.Equal(1020, paid.TotalEquity);
        Assert.Equal(.02m, result.Metrics.NetReturn); Assert.Equal(.02m, result.Metrics.GrossReturn);
        Assert.Equal(10, Assert.Single(result.Events, x => x.Type == "DIVIDEND_ENTITLEMENT").PositionQuantity);
        Assert.Equal(0, Assert.Single(result.Events, x => x.Type == "DIVIDEND_PAYMENT").PositionQuantity);
    }

    [Fact]
    public void ReceivableCannotFundPurchaseAndCostsRemainExplicit()
    {
        var strategy = new ScriptedStrategy(sell: true, rebuy: true);
        var config = Config(strategy, Dividend()) with { CostModel = new("fixture", "v1", 0, 0, 0, FixedCommissionPerFill: 1) };
        var result = Run(config, strategy);
        var buy = result.Fills[^1]; Assert.Equal(First.AddDays(3), buy.FillSession);
        Assert.Equal(9, buy.Quantity); Assert.Equal(998, buy.CashBefore); Assert.Equal(97, buy.CashAfter);
        Assert.Equal(18m, result.EquityCurve[3].DividendReceivable);
        Assert.Equal(1015, result.Metrics.FinalEquity); Assert.Equal(.018m, result.Metrics.GrossReturn);
        Assert.Equal(.015m, result.Metrics.NetReturn); Assert.Equal(3m, result.Metrics.TotalCommissions);
    }

    [Fact]
    public void FutureCashEventCannotAlterEarlierPortfolioOrDecisions()
    {
        var strategy = new BuyAndHoldResearchStrategy(); var config = Config(strategy, Dividend());
        var first = Run(config, strategy);
        var changed = Run(config with { CashDividendLineage = config.CashDividendLineage! with { Events = [Dividend() with { AmountPerShare = 900 }] } }, strategy);
        Assert.Equal(first.Events.Where(x => x.Session < First.AddDays(2)), changed.Events.Where(x => x.Session < First.AddDays(2)));
        Assert.Equal(first.EquityCurve.Take(2), changed.EquityCurve.Take(2));
        Assert.NotEqual(first.RunId, changed.RunId); Assert.NotEqual(first.Checksum, changed.Checksum);
        Assert.All(first.Events.Where(x => x.Type.StartsWith("DIVIDEND_", StringComparison.Ordinal)), x => Assert.True(x.KnowledgeTimeUtc < x.EventTimeUtc));
    }

    [Theory]
    [InlineData("duplicate")]
    [InlineData("zero")]
    [InlineData("negative")]
    [InlineData("announcement")]
    [InlineData("same-day-announcement")]
    [InlineData("record")]
    [InlineData("pay")]
    [InlineData("outside-start")]
    [InlineData("outside-end")]
    [InlineData("unsorted")]
    [InlineData("missing-ex")]
    [InlineData("missing-pay")]
    [InlineData("missing-prior")]
    [InlineData("duplicate-bar")]
    [InlineData("source")]
    [InlineData("instrument")]
    [InlineData("revision")]
    [InlineData("version")]
    [InlineData("empty")]
    public void InvalidOrUnavailableActionEvidenceFailsClosed(string failure)
    {
        var strategy = new BuyAndHoldResearchStrategy(); var config = Config(strategy, Dividend());
        var lineage = config.CashDividendLineage!; var e = Dividend(); var bars = Bars();
        lineage = failure switch
        {
            "duplicate" => lineage with { Events = [e, e] },
            "zero" => lineage with { Events = [e with { AmountPerShare = 0 }] },
            "negative" => lineage with { Events = [e with { AmountPerShare = -1 }] },
            "announcement" => lineage with { Events = [e with { AnnouncementDate = e.ExDate.AddDays(1) }] },
            "same-day-announcement" => lineage with { Events = [e with { AnnouncementDate = e.ExDate }] },
            "record" => lineage with { Events = [e with { RecordDate = e.ExDate.AddDays(-1) }] },
            "pay" => lineage with { Events = [e with { PayableDate = e.RecordDate.AddDays(-1) }] },
            "outside-start" => lineage with { Events = [e with { ExDate = First.AddDays(-1) }] },
            "outside-end" => lineage with { Events = [e with { PayableDate = First.AddDays(7) }] },
            "unsorted" => lineage with { Events = [e, e with { ExDate = e.ExDate.AddDays(-1) }] },
            "source" => lineage with { SourceArtifactSha256 = "" },
            "instrument" => lineage with { InstrumentId = "US:XNAS:AAPL" },
            "revision" => lineage with { MarketRevisionId = "wrong" },
            "version" => lineage with { Version = "wrong" },
            "empty" => lineage with { Events = [] },
            _ => lineage
        };
        if (failure.StartsWith("missing-", StringComparison.Ordinal))
            bars = bars.Where(x => x.SessionDate != First.AddDays(failure == "missing-ex" ? 2 : failure == "missing-pay" ? 4 : 1)).ToArray();
        if (failure == "duplicate-bar") bars = bars.Concat([bars[0]]).ToArray();
        Assert.Throws<ArgumentException>(() => Run(config with { CashDividendLineage = lineage }, strategy, bars));
        if (failure != "version")
            Assert.Throws<ArgumentException>(() => Run(config with
            {
                CashDividendLineage = lineage with { Version = BacktestCashDividendLineage.SessionSettlementVersion }
            }, strategy, bars));
    }

    [Fact]
    public void NativePersistenceReplaysExactEventsAndIsIdempotentWithoutChangingLegacyJson()
    {
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        using var db = new SqliteConnection($"Data Source={fixture.Market.DatabasePath}"); db.Open();
        var strategy = new BuyAndHoldResearchStrategy(); var config = Config(strategy, Dividend());
        var result = Run(config, strategy);
        Assert.True(FinanceBacktestPersistence.PersistBacktest(db, result));
        Assert.False(FinanceBacktestPersistence.PersistBacktest(db, Run(config, strategy)));
        var memory = new EodhdMarketMemory(fixture.Market);
        var stored = memory.BacktestResult(result.RunId)!;
        Assert.Equal(result.Checksum, stored.Checksum);
        Assert.Equal(result.Checksum, Run(stored.Configuration, strategy).Checksum);
        Assert.Single(memory.BacktestCatalog().Runs);
        var legacy = Run(config with { CashDividendLineage = null }, strategy);
        var json = JsonSerializer.Serialize(legacy, Json);
        Assert.DoesNotContain("cashDividendLineage", json); Assert.DoesNotContain("dividendReceivable", json);
        Assert.Throws<InvalidOperationException>(() => FinanceBacktestPersistence.PersistBacktest(db, result with { Checksum = "wrong" }));
    }

    private sealed class ScriptedStrategy(bool sell, bool rebuy = false) : IResearchBacktestStrategy
    {
        public StrategyIdentity Identity => new("fixture", "v1");
        public IReadOnlyDictionary<string, decimal> Parameters => new Dictionary<string, decimal>();
        public ResearchStrategyIntent Evaluate(ResearchStrategyContext context) => new(
            context.SessionDate == First || rebuy && context.SessionDate == First.AddDays(2) ? ResearchIntentKind.TargetLong :
            sell && context.SessionDate == First.AddDays(1) ? ResearchIntentKind.TargetFlat : ResearchIntentKind.NoAction, []);
    }
}
