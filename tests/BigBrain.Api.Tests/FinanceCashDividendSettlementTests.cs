using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Tests;

// Generated daily prices and events only. No issuer artifact or provider access.
public sealed class FinanceCashDividendSettlementTests
{
    private static readonly DateOnly First = new(2024, 3, 4);
    private static readonly DateOnly Ex = new(2024, 3, 6);
    private static readonly DateOnly Payable = new(2024, 3, 9);
    private static readonly DateOnly Booking = new(2024, 3, 11);

    private static BacktestMarketBar[] Bars(DateOnly from, DateOnly to) =>
        Enumerable.Range(0, to.DayNumber - from.DayNumber + 1).Select(from.AddDays).Where(UsMarketCalendar.IsSession)
            .Select(day => new BacktestMarketBar(new("US:XNAS:MSFT"), "synthetic-raw-v2", day, 100m, 100m,
                UsMarketCalendar.Session(day)!.CloseUtc, 1000)).ToArray();

    private static BacktestRunConfiguration Config(IResearchBacktestStrategy strategy, DateOnly? from = null,
        DateOnly? to = null, DateOnly? ex = null, DateOnly? pay = null, decimal amount = 2m) => new(
        ["synthetic-raw-v2"], "none", strategy.Identity, strategy.Parameters, DeterministicBacktestEngine.SimulationModel,
        BacktestCostModel.Zero, 1000m, ["US:XNAS:MSFT"], from ?? First, to ?? Booking.AddDays(1),
        DeterministicBacktestEngine.SizingPolicy, 0, FillModel: BacktestFillModel.NextSessionOpen)
        {
            CashDividendLineage = new(BacktestCashDividendLineage.SessionSettlementVersion, "US:XNAS:MSFT", "synthetic-raw-v2",
            "fixture:no-network", new string('a', 64), new(2026, 12, 12, 0, 0, 0, TimeSpan.Zero), new string('b', 64),
            "synthetic retrospective fixture", [new((ex ?? Ex).AddDays(-10), ex ?? Ex, ex ?? Ex, pay ?? Payable, amount)])
        };

    private static BacktestResult Run(BacktestRunConfiguration config, IResearchBacktestStrategy strategy,
        BacktestMarketBar[]? bars = null) => DeterministicBacktestEngine.Run(config, strategy, bars ?? Bars(config.From, config.To), []);

    [Theory]
    [InlineData(2021, 1, 31, 2021, 2, 1)] // Sunday, the supplied JPM calendar example.
    [InlineData(2022, 4, 30, 2022, 5, 2)] // Saturday, the supplied JPM calendar example.
    [InlineData(2024, 3, 29, 2024, 4, 1)] // Good Friday followed by a weekend.
    [InlineData(2024, 7, 4, 2024, 7, 5)] // Independence Day.
    [InlineData(2024, 5, 25, 2024, 5, 28)] // Weekend followed by Memorial Day.
    [InlineData(2024, 3, 11, 2024, 3, 11)] // Already a scheduled session.
    public void BooksOnceAtExactScheduledOpenAndRetainsPayableDate(int py, int pm, int pd, int by, int bm, int bd)
    {
        var payable = new DateOnly(py, pm, pd); var booking = new DateOnly(by, bm, bd);
        var bars = Bars(payable.AddDays(-14), booking.AddDays(1));
        var strategy = new BuyAndHoldResearchStrategy();
        const decimal amount = 0.123456789m;
        var config = Config(strategy, bars[0].SessionDate, bars[^1].SessionDate, bars[2].SessionDate, payable, amount);
        var result = Run(config, strategy, bars);
        var payment = Assert.Single(result.Events, x => x.Type == "DIVIDEND_PAYMENT");
        Assert.Equal(booking, payment.Session);
        Assert.Equal(UsMarketCalendar.Session(booking)!.OpenUtc, payment.EventTimeUtc);
        Assert.Equal(10 * amount, payment.Cash);
        using var detail = JsonDocument.Parse(payment.Detail);
        Assert.Equal(payable, detail.RootElement.GetProperty("payableDate").Deserialize<DateOnly>());
        Assert.Equal(booking, detail.RootElement.GetProperty("bookingSession").Deserialize<DateOnly>());
        Assert.Equal(payment.EventTimeUtc, detail.RootElement.GetProperty("bookingTimeUtc").GetDateTimeOffset());
        Assert.Equal("BEFORE_SESSION_OPEN_FILLS", detail.RootElement.GetProperty("timing").GetString());
        Assert.Equal(UsMarketCalendar.Version, detail.RootElement.GetProperty("calendarVersion").GetString());
        Assert.Equal(amount, detail.RootElement.GetProperty("amountPerShare").GetDecimal());
        Assert.Equal(0m, detail.RootElement.GetProperty("receivable").GetDecimal());
        Assert.All(result.EquityCurve.Where(x => x.Session >= bars[2].SessionDate && x.Session < booking), x =>
        {
            Assert.Equal(0m, x.Cash);
            Assert.Equal(1.23m, x.DividendReceivable);
            Assert.Equal(1001.23m, x.TotalEquity);
        });
        Assert.All(result.EquityCurve.Where(x => x.Session >= booking), x =>
        {
            Assert.Equal(0m, x.DividendReceivable);
            Assert.Equal(1.23m, x.Cash);
            Assert.Equal(1001.23m, x.TotalEquity);
        });
        var entitlement = Assert.Single(result.Events, x => x.Type == "DIVIDEND_ENTITLEMENT");
        using var entitlementDetail = JsonDocument.Parse(entitlement.Detail);
        Assert.Equal(JsonValueKind.Null, entitlementDetail.RootElement.GetProperty("bookingSession").ValueKind);
        Assert.All(result.Events.Where(x => x.Type.StartsWith("DIVIDEND_", StringComparison.Ordinal)), x =>
            Assert.True(x.KnowledgeTimeUtc < x.EventTimeUtc));
        Assert.Single(result.Fills); // Settlement does not reinvest automatically.
    }

    [Theory]
    [InlineData(1, 10)] // Sell at the ex-date open; keep carried entitlement.
    [InlineData(2, 10)] // Sell after ex-date; entitlement remains unchanged.
    public void SaleDuringReplayRetainsEntitlementAndSettlementPrecedesOpenFill(int sellIntentOffset, int entitled)
    {
        var strategy = new ScriptedStrategy(First, First.AddDays(sellIntentOffset), new(2024, 3, 8));
        var result = Run(Config(strategy), strategy);
        Assert.Equal(3, result.Fills.Count);
        var payment = Assert.Single(result.Events, x => x.Type == "DIVIDEND_PAYMENT");
        var rebuy = result.Fills[^1];
        Assert.Equal(Booking, rebuy.FillSession);
        Assert.Equal(1020m, rebuy.CashBefore);
        Assert.Equal(entitled, Assert.Single(result.Events, x => x.Type == "DIVIDEND_ENTITLEMENT").PositionQuantity);
        Assert.Equal(0, payment.PositionQuantity);
        Assert.True(payment.Sequence < result.Events.Single(x => x.Type == "SIMULATED_FILL" && x.Session == Booking).Sequence);
        Assert.Equal(20m, result.EquityCurve.Single(x => x.Session == new DateOnly(2024, 3, 8)).DividendReceivable);
        Assert.Equal(1020m, result.Metrics.FinalEquity);
    }

    [Theory]
    [InlineData(1)] // Purchase at ex-date open.
    [InlineData(2)] // Purchase after ex-date.
    public void PurchasesOnOrAfterExDateReceiveNoEntitlement(int buyIntentOffset)
    {
        var strategy = new ScriptedStrategy(First.AddDays(buyIntentOffset));
        var result = Run(Config(strategy), strategy);
        Assert.Single(result.Fills);
        Assert.Equal(0, Assert.Single(result.Events, x => x.Type == "DIVIDEND_ENTITLEMENT").PositionQuantity);
        Assert.Equal(1000m, result.Metrics.FinalEquity);
        Assert.All(result.EquityCurve, x => Assert.Equal(0m, x.DividendReceivable));
    }

    [Fact]
    public void ReceivableCannotFundPurchaseBeforeBooking()
    {
        var strategy = new ScriptedStrategy(First, First.AddDays(1), First.AddDays(2));
        var config = Config(strategy) with { CostModel = new("fixture", "v1", 0, 0, 0, FixedCommissionPerFill: 1) };
        var result = Run(config, strategy);
        var rebuy = result.Fills[^1];
        Assert.Equal(new DateOnly(2024, 3, 7), rebuy.FillSession);
        Assert.Equal(998m, rebuy.CashBefore); Assert.Equal(9, rebuy.Quantity);
        Assert.Equal(18m, result.EquityCurve.Single(x => x.Session == rebuy.FillSession).DividendReceivable);
        Assert.Equal(1015m, result.Metrics.FinalEquity);
    }

    [Fact]
    public void FutureEventChangesCannotAlterEarlierDecisionsOrCash()
    {
        var strategy = new BuyAndHoldResearchStrategy(); var config = Config(strategy);
        var original = Run(config, strategy);
        var changed = Run(Config(strategy, pay: Booking.AddDays(1), amount: 900m), strategy);
        Assert.Equal(original.Events.Where(x => x.Session < Ex), changed.Events.Where(x => x.Session < Ex));
        Assert.Equal(original.EquityCurve.Where(x => x.Session < Ex), changed.EquityCurve.Where(x => x.Session < Ex));
        Assert.Equal(0m, changed.EquityCurve.Single(x => x.Session == Booking).Cash);
        Assert.Equal(9000m, changed.EquityCurve.Single(x => x.Session == Booking).DividendReceivable);
        Assert.NotEqual(original.RunId, changed.RunId); Assert.NotEqual(original.Checksum, changed.Checksum);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void MissingExactSettlementBarCannotSkipToLaterAvailableBar(bool payableIsSession)
    {
        var strategy = new BuyAndHoldResearchStrategy(); var config = Config(strategy, pay: payableIsSession ? Booking : Payable);
        var bars = Bars(config.From, config.To).Where(x => x.SessionDate != Booking).ToArray();
        Assert.Contains(bars, x => x.SessionDate > Booking);
        Assert.Throws<ArgumentException>(() => Run(config, strategy, bars));
    }

    [Theory]
    [InlineData(8)] // Payable outside interval.
    [InlineData(9)] // Payable included, settlement outside interval.
    [InlineData(10)] // Interval ends on Sunday before settlement.
    public void IncompleteSettlementIntervalFailsClosed(int endDay)
    {
        var strategy = new BuyAndHoldResearchStrategy();
        var config = Config(strategy, to: new(2024, 3, endDay));
        Assert.Throws<ArgumentException>(() => Run(config, strategy));
    }

    [Fact]
    public void ClosureUnknownToPinnedCalendarIsAMissingExpectedBar()
    {
        var strategy = new BuyAndHoldResearchStrategy();
        var expected = new DateOnly(2025, 1, 9);
        var config = Config(strategy, from: new(2025, 1, 2), to: new(2025, 1, 10), ex: new(2025, 1, 6), pay: expected);
        var bars = Bars(config.From, config.To).Where(x => x.SessionDate != expected).ToArray();
        Assert.True(UsMarketCalendar.IsSession(expected)); // Preserve v1 calendar's known limitation.
        Assert.Throws<ArgumentException>(() => Run(config, strategy, bars));
    }

    [Fact]
    public void MultipleEntitlementsCanBookTogetherIncludingExDateWithoutDuplicates()
    {
        var strategy = new BuyAndHoldResearchStrategy(); var config = Config(strategy);
        config = config with
        {
            CashDividendLineage = config.CashDividendLineage! with
            {
                Events = [config.CashDividendLineage.Events[0], new(First.AddDays(-10), Booking, Booking, Booking, 3m)]
            }
        };
        var result = Run(config, strategy);
        Assert.Equal(2, result.Events.Count(x => x.Type == "DIVIDEND_ENTITLEMENT"));
        var payments = result.Events.Where(x => x.Type == "DIVIDEND_PAYMENT").ToArray();
        Assert.Equal(2, payments.Length);
        Assert.All(payments, x => Assert.Equal(Booking, x.Session));
        Assert.Equal(50m, payments[^1].Cash);
        Assert.Equal(0m, result.EquityCurve[^1].DividendReceivable);
        Assert.Equal(1050m, result.Metrics.FinalEquity);
        Assert.Equal(result.Checksum, Run(config, strategy).Checksum);
    }

    [Fact]
    public void SettlementAtIntervalEndPersistsAndReplaysExactly()
    {
        var strategy = new BuyAndHoldResearchStrategy(); var config = Config(strategy, to: Booking);
        var result = Run(config, strategy);
        Assert.Equal(0m, result.EquityCurve[^1].DividendReceivable);
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        using var db = new SqliteConnection($"Data Source={fixture.Market.DatabasePath}"); db.Open();
        Assert.True(FinanceBacktestPersistence.PersistBacktest(db, result));
        Assert.False(FinanceBacktestPersistence.PersistBacktest(db, Run(config, strategy)));
        var stored = new EodhdMarketMemory(fixture.Market).BacktestResult(result.RunId)!;
        Assert.Equal(JsonSerializer.Serialize(result, JsonSerializerOptions.Web), JsonSerializer.Serialize(stored, JsonSerializerOptions.Web));
        Assert.Equal(result.Checksum, Run(stored.Configuration, strategy).Checksum);
    }

    [Fact]
    public void V1RejectsNonSessionPayableAndHasDistinctIdentityForSessionPayable()
    {
        var strategy = new BuyAndHoldResearchStrategy(); var config = Config(strategy);
        Assert.Throws<ArgumentException>(() => Run(config with
        {
            CashDividendLineage = config.CashDividendLineage! with { Version = BacktestCashDividendLineage.CurrentVersion }
        }, strategy));
        config = Config(strategy, pay: Booking);
        var v2 = Run(config, strategy);
        var v1 = Run(config with { CashDividendLineage = config.CashDividendLineage! with { Version = BacktestCashDividendLineage.CurrentVersion } }, strategy);
        Assert.Equal(v1.Metrics, v2.Metrics); Assert.Equal(v1.EquityCurve, v2.EquityCurve);
        Assert.NotEqual(v1.RunId, v2.RunId); Assert.NotEqual(v1.Checksum, v2.Checksum);
        Assert.DoesNotContain("bookingSession", JsonSerializer.Serialize(v1, JsonSerializerOptions.Web));
    }

    private sealed class ScriptedStrategy(DateOnly buy, DateOnly? sell = null, DateOnly? rebuy = null) : IResearchBacktestStrategy
    {
        public StrategyIdentity Identity => new("fixture-settlement", "v1");
        public IReadOnlyDictionary<string, decimal> Parameters { get; } = new Dictionary<string, decimal>();
        public ResearchStrategyIntent Evaluate(ResearchStrategyContext context) => new(
            context.SessionDate == buy || context.SessionDate == rebuy ? ResearchIntentKind.TargetLong :
            context.SessionDate == sell ? ResearchIntentKind.TargetFlat : ResearchIntentKind.NoAction, []);
    }
}
