using System.Text.Json;
using Microsoft.Data.Sqlite;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;

namespace BigBrain.Api.Tests;

// Generated conservation fixture only: never a claim about actual retained AAPL prices.
public sealed class FinanceAaplCorporateActionsReplayTests
{
    private static BacktestMarketBar[] Bars() => Enumerable.Range(0,
            BacktestAaplCorporateActionsLineage.To.DayNumber - BacktestAaplCorporateActionsLineage.From.DayNumber + 1)
        .Select(BacktestAaplCorporateActionsLineage.From.AddDays).Where(UsMarketCalendar.IsSession)
        .Select(d =>
        {
            var price = d < new DateOnly(2020, 8, 7) ? 400m : d < new DateOnly(2020, 8, 31) ? 399.18m :
                d < new DateOnly(2020, 11, 6) ? 99.795m : 99.59m;
            return new BacktestMarketBar(new(BacktestAaplSplitLineage.Instrument), BacktestAaplSplitLineage.PriceRevision,
                d, price, price, new(d.ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero), 1000);
        }).ToArray();

    private static FinanceResearchDatasetItem Item() => new(
        BacktestAaplSplitLineage.PriceRevision, BacktestAaplSplitLineage.PriceRevision,
        AlpacaHistoricalResearchScope.Equity.Product + ":" + BacktestAaplSplitLineage.Instrument, "fixture",
        "Alpaca / " + AlpacaHistoricalResearchScope.Equity.Product, "Equity", "AAPL", "XNAS", "DailyOhlcv",
        BacktestAaplSplitLineage.PriceRevision[19..], "", BacktestAaplSplitLineage.PriceRevision[19..], 2170,
        "2016-12-20", "2025-08-08", 0, 0, 0, 0, 0, 0, 0, 0, "Pass", 0, 1, 1, "fixture", "ApprovedByOwner",
        AlpacaHistoricalResearchScope.Equity.OwnerEvidence, "Pass", "Raw", "PROVIDER_REQUEST_ADJUSTMENT_RAW", "Unverified", "fixture", [],
        Enum.GetValues<ResearchDatasetPurpose>().Select(p => new ResearchCapabilityDecision(p,
            p == ResearchDatasetPurpose.ExploratoryStatistics ? ResearchEligibilityState.EligibleWithLimitations : ResearchEligibilityState.Ineligible, [])).ToArray(), false);

    private static BacktestResult Evaluate(BacktestMarketBar[] bars) =>
        FinanceAaplCorporateActionsReplay.Evaluate(Item(), bars, FinanceAaplCorporateActionsReplay.CreateLineage(bars));
    private static BacktestResult Run(BacktestRunConfiguration config, BacktestMarketBar[] bars) =>
        DeterministicBacktestEngine.Run(config, new BuyAndHoldResearchStrategy(), bars, []);
    private static decimal Detail(BacktestEvent item, string key)
    {
        using var json = JsonDocument.Parse(item.Detail);
        return json.RootElement.GetProperty(key).GetDecimal();
    }

    [Fact]
    public void FullChronologicalReplayConservesHoldingsReceivablesAndCashExactlyOnce()
    {
        var bars = Bars(); var result = Evaluate(bars);
        Assert.Equal(74, bars.Length);
        var fill = Assert.Single(result.Fills);
        Assert.Equal(new DateOnly(2020, 8, 3), fill.IntentSession);
        Assert.Equal(new DateOnly(2020, 8, 4), fill.FillSession);
        Assert.Equal(400m, fill.ReferenceOpen);
        Assert.Equal(249, fill.Quantity);
        var split = Assert.Single(result.Events, x => x.Type == "STOCK_SPLIT");
        Assert.Equal(996, split.PositionQuantity);
        Assert.Equal(996, Detail(split, "grossPositionAfter"));
        Assert.Equal(Detail(split, "averageCostBefore") / 4m, Detail(split, "averageCostAfter"));
        Assert.Equal(99.795m, split.MarkPrice);
        var entitlements = result.Events.Where(x => x.Type == "DIVIDEND_ENTITLEMENT").ToArray();
        var payments = result.Events.Where(x => x.Type == "DIVIDEND_PAYMENT").ToArray();
        Assert.Equal(2, entitlements.Length); Assert.Equal(2, payments.Length);
        Assert.Equal([249, 996], entitlements.Select(x => x.PositionQuantity));
        Assert.Equal(.82m, .205m * 4);
        Assert.All(entitlements.Concat(payments), e => Assert.Equal(204.18m, Detail(e, "entitlement")));
        Assert.Equal(new[] { new DateOnly(2020, 8, 7), new(2020, 11, 6) }, entitlements.Select(x => x.Session));
        Assert.Equal(new[] { new DateOnly(2020, 8, 13), new(2020, 11, 12) }, payments.Select(x => x.Session));
        Assert.Equal(fill.CashAfter + 204.18m, split.Cash);
        Assert.Equal(fill.CashAfter + 408.36m, result.EquityCurve[^1].Cash);
        Assert.Equal(0m, result.Metrics.GrossReturn);
        Assert.Equal(99_937.75m, result.Metrics.FinalEquity);
        Assert.All(result.EquityCurve.Skip(1), p => Assert.Equal(result.Metrics.FinalEquity, p.TotalEquity));
        foreach (var payment in payments)
        {
            var prior = result.EquityCurve.Last(x => x.Session < payment.Session);
            var point = result.EquityCurve.Single(x => x.Session == payment.Session);
            Assert.Equal(204.18m, prior.DividendReceivable);
            Assert.Equal(0m, point.DividendReceivable);
            Assert.Equal(prior.Cash + prior.DividendReceivable, point.Cash);
            Assert.Equal(prior.TotalEquity, payment.Equity);
            Assert.Equal(UsMarketCalendar.Session(payment.Session)!.OpenUtc, payment.EventTimeUtc);
        }
        Assert.All(entitlements.Concat(payments).Append(split), e => Assert.True(e.KnowledgeTimeUtc < e.EventTimeUtc));
        Assert.All(result.Events.Where(x => x.Session < new DateOnly(2020, 10, 29)),
            e => Assert.True(e.KnowledgeTimeUtc < new DateTimeOffset(2020, 10, 29, 0, 0, 0, TimeSpan.Zero)));
        Assert.All(result.Events.Where(x => x.Type == "STRATEGY_INTENT" && x.Session >= split.Session), e => Assert.Equal(996, e.PositionQuantity));
        Assert.DoesNotContain(result.Limitations, x => x.Contains("no dividends") || x.Contains("no automatic reinvestment or split accounting"));
    }

    [Fact]
    public void OneNativePersistedIdentityReopensAndReplaysWithoutRightsPromotion()
    {
        var bars = Bars(); var item = Item(); var before = JsonSerializer.Serialize(item);
        var result = FinanceAaplCorporateActionsReplay.Evaluate(item, bars, FinanceAaplCorporateActionsReplay.CreateLineage(bars));
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        Assert.True(FinanceAaplCorporateActionsReplay.Persist(fixture.Market.DatabasePath, result));
        Assert.False(FinanceAaplCorporateActionsReplay.Persist(fixture.Market.DatabasePath, result));
        var stored = new EodhdMarketMemory(fixture.Market).BacktestResult(result.RunId)!;
        Assert.Equal(result.Checksum, Run(stored.Configuration, bars).Checksum);
        Assert.Equal(JsonSerializer.Serialize(result, JsonSerializerOptions.Web), JsonSerializer.Serialize(stored, JsonSerializerOptions.Web));
        Assert.Equal(before, JsonSerializer.Serialize(item));
        Assert.DoesNotContain("sourceArtifactSha256", JsonSerializer.Serialize(stored, JsonSerializerOptions.Web));
        var lineage = stored.Configuration.AaplCorporateActionsLineage!;
        Assert.Equal(new DateOnly(2026, 12, 16), lineage.EvidenceRetrievedOn);
        Assert.Equal(BacktestAaplCorporateActionsLineage.SplitEvidenceTime, lineage.Split.EvidenceObservedAtUtc);
        Assert.NotEqual(lineage.EventChecksum, (lineage with { JulySourceUrl = "changed" }).EventChecksum);
    }

    [Theory]
    [InlineData("version")]
    [InlineData("source-july")]
    [InlineData("source-october")]
    [InlineData("corroboration")]
    [InlineData("method-url")]
    [InlineData("method")]
    [InlineData("basis")]
    [InlineData("currency")]
    [InlineData("evidence-date")]
    [InlineData("evidence-basis")]
    [InlineData("split-source")]
    [InlineData("split-rights")]
    [InlineData("split-ratio")]
    [InlineData("split-date")]
    [InlineData("split-evidence")]
    [InlineData("snapshot")]
    [InlineData("pre-amount")]
    [InlineData("post-amount")]
    [InlineData("ex")]
    [InlineData("record")]
    [InlineData("payment")]
    [InlineData("announcement")]
    [InlineData("overlap")]
    [InlineData("extra")]
    [InlineData("missing")]
    [InlineData("reversed")]
    public void UnqualifiedOrOverlappingFactsFailClosed(string failure)
    {
        var bars = Bars(); var l = FinanceAaplCorporateActionsReplay.CreateLineage(bars);
        l = failure switch
        {
            "version" => l with { Version = "other" },
            "source-july" => l with { JulySourceUrl = "other" },
            "source-october" => l with { OctoberSourceUrl = l.JulySourceUrl },
            "corroboration" => l with { CorroborationUrl = "other" },
            "method-url" => l with { CashExDateMethodUrl = "other" },
            "method" => l with { CashExDateMethod = "SplitExDateMethod" },
            "basis" => l with { AmountBasis = "SplitAdjusted" },
            "currency" => l with { Currency = "SEK" },
            "evidence-date" => l with { EvidenceRetrievedOn = new(2020, 7, 30) },
            "evidence-basis" => l with { EvidenceBasis = "RetainedHtmlBytes" },
            "split-source" => l with { Split = l.Split with { SourceUrl = l.JulySourceUrl } },
            "split-rights" => l with { Split = l.Split with { RightsUrl = "Unknown" } },
            "split-ratio" => l with { Split = l.Split with { NewShares = 3 } },
            "split-date" => l with { Split = l.Split with { FirstAdjustedSession = new(2020, 9, 1) } },
            "split-evidence" => l with { Split = l.Split with { EvidenceObservedAtUtc = default } },
            "snapshot" => l with { Split = l.Split with { PriceSnapshotSha256 = new('a', 64) } },
            "pre-amount" => l with { Events = l.Events.SetItem(0, l.Events[0] with { AmountPerShare = .205m }) },
            "post-amount" => l with { Events = l.Events.SetItem(1, l.Events[1] with { AmountPerShare = .82m }) },
            "ex" => l with { Events = l.Events.SetItem(0, l.Events[0] with { ExDate = new(2020, 8, 10) }) },
            "record" => l with { Events = l.Events.SetItem(0, l.Events[0] with { RecordDate = new(2020, 8, 11) }) },
            "payment" => l with { Events = l.Events.SetItem(1, l.Events[1] with { PayableDate = new(2020, 11, 13) }) },
            "announcement" => l with { Events = l.Events.SetItem(1, l.Events[1] with { AnnouncementDate = new(2020, 11, 6) }) },
            "overlap" => l with { Events = l.Events.SetItem(1, l.Events[1] with { ExDate = l.Split.FirstAdjustedSession }) },
            "extra" => l with { Events = l.Events.Add(l.Events[0]) },
            "missing" => l with { Events = l.Events.RemoveAt(0) },
            "reversed" => l with { Events = [.. l.Events.Reverse()] },
            _ => throw new InvalidOperationException()
        };
        Assert.Throws<ArgumentException>(() => FinanceAaplCorporateActionsReplay.Evaluate(Item(), bars, l));
    }

    [Theory]
    [InlineData("from")]
    [InlineData("to")]
    [InlineData("strategy")]
    [InlineData("cost")]
    [InlineData("capital")]
    [InlineData("seed")]
    [InlineData("context")]
    [InlineData("feature-id")]
    [InlineData("split-mix")]
    [InlineData("cash-mix")]
    [InlineData("revision")]
    [InlineData("universe")]
    [InlineData("features")]
    [InlineData("benchmark")]
    [InlineData("missing-lineage")]
    public void EngineCannotBypassClosedConfiguration(string failure)
    {
        var bars = Bars(); var c = Evaluate(bars).Configuration;
        IResearchBacktestStrategy strategy = failure == "strategy" ? new MomentumResearchStrategy() : new BuyAndHoldResearchStrategy();
        c = failure switch
        {
            "from" => c with { From = c.From.AddDays(1) },
            "to" => c with { To = c.To.AddDays(-1) },
            "strategy" => c with { Strategy = strategy.Identity, StrategyParameters = strategy.Parameters },
            "cost" => c with { CostModel = BacktestCostModel.Zero },
            "capital" => c with { InitialCapital = 1_000_000m },
            "seed" => c with { Seed = 1 },
            "context" => c with { EvaluationContext = "other" },
            "feature-id" => c with { FeatureRevisionId = "other" },
            "split-mix" => c with { AaplSplitLineage = c.AaplCorporateActionsLineage!.Split },
            "cash-mix" => c with { CashDividendLineage = new("v1", "", "", "", "", default, "", "", []) },
            "revision" => c with { MarketRevisionIds = ["other"] },
            "missing-lineage" => c with { AaplCorporateActionsLineage = null },
            "universe" => c with { Universe = [BacktestAaplSplitLineage.Instrument, "US:XNAS:MSFT"] },
            _ => c
        };
        BacktestFeatureValue[] features = failure == "features" ? [new(new(BacktestAaplSplitLineage.Instrument), bars[0].SessionDate, "unused", 1, default, "unused")] : [];
        Assert.Throws<ArgumentException>(() => DeterministicBacktestEngine.Run(c, strategy, bars, features, failure == "benchmark" ? .1m : null));
    }

    [Theory]
    [InlineData("missing-first")]
    [InlineData("missing-middle")]
    [InlineData("missing-split")]
    [InlineData("missing-payment")]
    [InlineData("duplicate")]
    [InlineData("reverse")]
    [InlineData("extra")]
    [InlineData("weekend")]
    [InlineData("revision")]
    [InlineData("instrument")]
    [InlineData("zero")]
    [InlineData("large")]
    [InlineData("quantity")]
    [InlineData("close")]
    [InlineData("volume")]
    [InlineData("knowledge")]
    public void EvenRehashedInvalidPriceWindowsFailClosed(string failure)
    {
        var bars = Bars();
        bars = failure switch
        {
            "missing-first" => bars[1..],
            "missing-middle" => bars.Where(x => x.SessionDate != new DateOnly(2020, 9, 15)).ToArray(),
            "missing-split" => bars.Where(x => x.SessionDate != new DateOnly(2020, 8, 31)).ToArray(),
            "missing-payment" => bars.Where(x => x.SessionDate != new DateOnly(2020, 11, 12)).ToArray(),
            "duplicate" => [.. bars, bars[0]],
            "reverse" => bars.Reverse().ToArray(),
            "extra" => [bars[0] with { SessionDate = new(2020, 7, 31) }, .. bars],
            "weekend" => [.. bars, bars[0] with { SessionDate = new(2020, 8, 8) }],
            _ => bars
        };
        bars[0] = failure switch
        {
            "revision" => bars[0] with { MarketRevisionId = "other" },
            "instrument" => bars[0] with { InstrumentId = new("US:XNAS:MSFT") },
            "zero" => bars[0] with { Open = 0 },
            "large" => bars[0] with { Open = 1_000_001m },
            "quantity" => bars[0] with { Open = .01m },
            "close" => bars[0] with { Close = -1 },
            "volume" => bars[0] with { Volume = null },
            "knowledge" => bars[0] with { KnowledgeTimeUtc = default },
            _ => bars[0]
        };
        Assert.Throws<ArgumentException>(() => Evaluate(bars));
    }

    [Theory]
    [InlineData("basis")]
    [InlineData("rights")]
    [InlineData("owner-evidence")]
    [InlineData("revision")]
    [InlineData("owner-decision")]
    [InlineData("symbol")]
    [InlineData("capability")]
    [InlineData("promotion")]
    [InlineData("source")]
    public void RawCatalogAndRightsRemainRequired(string failure)
    {
        var item = Item(); var bars = Bars();
        item = failure switch
        {
            "basis" => item with { PriceBasisClaim = "Adjusted" },
            "rights" => item with { ExternalRights = "Unknown" },
            "owner-evidence" => item with { OwnerDecisionEvidence = "Unknown" },
            "owner-decision" => item with { OwnerRightsDecision = "NotProvided" },
            "revision" => item with { RevisionId = "other" },
            "symbol" => item with { Symbol = "MSFT" },
            "capability" => item with { Capabilities = [] },
            "promotion" => item with { CanonicalPromoted = true },
            "source" => item with { SourceClaim = "other" },
            _ => item
        };
        Assert.Throws<InvalidDataException>(() => FinanceAaplCorporateActionsReplay.Evaluate(item, bars, FinanceAaplCorporateActionsReplay.CreateLineage(bars)));
    }

    [Fact]
    public void ChangedPricesRequireANewConfigurationAndNativeIdentity()
    {
        var bars = Bars(); var original = Evaluate(bars);
        bars[^1] = bars[^1] with { Close = bars[^1].Close + 1m };
        Assert.Throws<ArgumentException>(() => Run(original.Configuration, bars));
        var changed = Evaluate(bars);
        Assert.NotEqual(original.RunId, changed.RunId);
        Assert.NotEqual(original.Checksum, changed.Checksum);
    }

    [Theory]
    [InlineData("valid")]
    [InlineData("high")]
    [InlineData("low")]
    [InlineData("volume")]
    [InlineData("changed-row")]
    [InlineData("changed-hash")]
    public void IsolatedReceiptReaderChecksExactRowsAndExistingOhlcvContract(string failure)
    {
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        var high = failure == "high" ? 90 : 102;
        var low = failure == "low" ? 110 : 99;
        var volume = failure == "volume" ? -1 : 1000;
        var payload = JsonSerializer.SerializeToUtf8Bytes(new
        {
            symbol = "AAPL",
            bars = new[]
        {
            new { t = "2020-08-03T04:00:00Z", o = 100, h = high, l = low, c = 101, v = volume }
        }
        });
        // Fabricated envelope for reader characterization; its hash cannot match the admitted real revision.
        var bytes = JsonSerializer.SerializeToUtf8Bytes(new
        {
            Provider = "Alpaca",
            Origin = "AcquiredProviderHistory",
            Product = AlpacaHistoricalResearchScope.Equity.Product,
            Mapping = new { InstrumentId = new { Value = BacktestAaplSplitLineage.Instrument } },
            Pages = new[] { new { PayloadBase64 = Convert.ToBase64String(payload) } }
        });
        var item = Item() with
        {
            CandidateId = "generated-reader-fixture",
            RevisionId = "generated-reader-fixture",
            ArtifactSha256 = FinanceMsftDividendReplay.Hash(bytes)
        };
        var path = Path.Combine(fixture.Options.QuarantineDirectory, item.CandidateId, "artifact", "historical-receipt.json");
        Directory.CreateDirectory(Path.GetDirectoryName(path)!); File.WriteAllBytes(path, bytes);
        using var db = new SqliteConnection("Data Source=:memory:"); db.Open();
        using var command = db.CreateCommand();
        command.CommandText = """
            CREATE TABLE research_dataset_observations(revision_id TEXT, session_date TEXT, open TEXT, high TEXT, low TEXT, close TEXT, volume INTEGER);
            INSERT INTO research_dataset_observations VALUES('generated-reader-fixture','2020-08-03','100',$high,$low,'101',$volume);
            """;
        command.Parameters.AddWithValue("$high", (failure == "changed-row" ? 999 : high).ToString(System.Globalization.CultureInfo.InvariantCulture));
        command.Parameters.AddWithValue("$low", low.ToString(System.Globalization.CultureInfo.InvariantCulture));
        command.Parameters.AddWithValue("$volume", volume); command.ExecuteNonQuery();
        if (failure == "changed-hash") item = item with { ArtifactSha256 = new('a', 64) };
        List<BacktestMarketBar> Read() => FinanceDatasetIntakeStore.ReadPinnedAlpacaPrices(db, item,
            fixture.Options.QuarantineDirectory, BacktestAaplSplitLineage.Instrument, requireValidOhlcv: true);
        if (failure == "valid")
        {
            var bar = Assert.Single(Read()); Assert.Equal(100m, bar.Open); Assert.Equal(101m, bar.Close);
            Assert.Throws<InvalidDataException>(() => FinanceAaplSplitReplay.RequirePriceIdentity(item));
        }
        else if (failure is "changed-row" or "changed-hash") Assert.Throws<InvalidDataException>(() => Read());
        else Assert.Throws<MarketDataNormalizationException>(() => Read());
    }

}
