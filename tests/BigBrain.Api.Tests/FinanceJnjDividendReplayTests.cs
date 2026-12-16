using System.Globalization;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Extensions.Configuration;

namespace BigBrain.Api.Tests;

// Generated prices and symbolic pinned metadata only; no actual issuer/provider artifact or store.
public sealed class FinanceJnjDividendReplayTests
{
    private static readonly DateTimeOffset Observed = new(2026, 12, 15, 12, 0, 0, TimeSpan.Zero);
    private static readonly DateOnly[] Sessions =
    [
        new(2025, 5, 22), new(2025, 5, 23), new(2025, 5, 27), new(2025, 5, 28), new(2025, 5, 29), new(2025, 5, 30),
        new(2025, 6, 2), new(2025, 6, 3), new(2025, 6, 4), new(2025, 6, 5), new(2025, 6, 6),
        new(2025, 6, 9), new(2025, 6, 10), new(2025, 6, 11)
    ];
    private static BacktestMarketBar Bar(DateOnly day) => new(new(FinanceJnjDividendReplay.Instrument),
        FinanceJnjDividendReplay.PriceRevision, day, 100m, 100m, new(day.ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero), 1000);
    private static BacktestMarketBar[] Bars() => Sessions.Select(Bar).ToArray();
    private static BacktestCashDividendLineage Lineage(BacktestMarketBar[] bars) => FinanceJnjDividendReplay.CreateLineage(bars, Observed);
    private static BacktestResult Evaluate(BacktestMarketBar[] bars) => FinanceJnjDividendReplay.Evaluate(Item(), bars, Lineage(bars));

    [Fact]
    public void NativeReplayBuysBeforeExDateAccruesExactCashAndPaysOnceWithoutReinvestment()
    {
        var result = Evaluate(Bars());
        Assert.Equal(Sessions, result.EquityCurve.Select(x => x.Session));
        Assert.False(UsMarketCalendar.IsSession(new(2025, 5, 26)));
        var fill = Assert.Single(result.Fills);
        Assert.Equal(new DateOnly(2025, 5, 23), fill.FillSession);
        Assert.Equal(999, fill.Quantity); Assert.Equal(100m, fill.ReferenceOpen);
        Assert.Equal(30.07m, fill.CashAfter);
        var entitlement = Assert.Single(result.Events, x => x.Type == "DIVIDEND_ENTITLEMENT");
        var payment = Assert.Single(result.Events, x => x.Type == "DIVIDEND_PAYMENT");
        Assert.Equal(new DateOnly(2025, 5, 27), entitlement.Session);
        Assert.Equal(new DateOnly(2025, 6, 10), payment.Session);
        Assert.Equal(999, entitlement.PositionQuantity); Assert.Equal(999, payment.PositionQuantity);
        Assert.Equal(UsMarketCalendar.Session(entitlement.Session)!.OpenUtc, entitlement.EventTimeUtc);
        Assert.Equal(UsMarketCalendar.Session(payment.Session)!.OpenUtc, payment.EventTimeUtc);
        Assert.True(entitlement.KnowledgeTimeUtc < entitlement.EventTimeUtc);
        Assert.All(result.EquityCurve.Where(x => x.Session < entitlement.Session), x => Assert.Equal(0m, x.DividendReceivable));
        Assert.All(result.EquityCurve.Where(x => x.Session >= entitlement.Session && x.Session < payment.Session), x =>
        {
            Assert.Equal(1298.70m, x.DividendReceivable);
            Assert.Equal(30.07m, x.Cash); Assert.Equal(101228.77m, x.TotalEquity);
        });
        Assert.All(result.EquityCurve.Where(x => x.Session >= payment.Session), x =>
        {
            Assert.Equal(0m, x.DividendReceivable);
            Assert.Equal(1328.77m, x.Cash); Assert.Equal(101228.77m, x.TotalEquity);
        });
        using var detail = JsonDocument.Parse(payment.Detail);
        Assert.Equal("2025-06-10", detail.RootElement.GetProperty("payableDate").GetString());
        Assert.Equal("2025-06-10", detail.RootElement.GetProperty("bookingSession").GetString());
        Assert.Equal("BEFORE_SESSION_OPEN_FILLS", detail.RootElement.GetProperty("timing").GetString());
        Assert.Equal(UsMarketCalendar.Version, detail.RootElement.GetProperty("calendarVersion").GetString());
        // Native gross accounting uses the executed whole-share quantity, removing execution friction.
        Assert.Equal(.012987m, result.Metrics.GrossReturn); Assert.Equal(.0122877m, result.Metrics.NetReturn);
        Assert.Equal(9.99m, result.Metrics.TotalCommissions);
        Assert.Equal("RESEARCH", result.Status);
        Assert.Contains(result.Limitations, x => x.Contains("retrospective", StringComparison.Ordinal));
    }

    [Fact]
    public void NativeIdentityRoundTripsAndEvidenceTimeBindsResultWithoutChangingEarlierBehaviorOrEligibility()
    {
        var bars = Bars(); var item = Item(); var before = JsonSerializer.Serialize(item);
        var lineage = Lineage(bars); var result = FinanceJnjDividendReplay.Evaluate(item, bars, lineage);
        Assert.Equal(BacktestCashDividendLineage.SessionSettlementVersion, result.Configuration.CashDividendLineage!.Version);
        Assert.Contains(FinanceJnjDividendReplay.CorroborationUrl, lineage.QualificationEvidence, StringComparison.Ordinal);
        var restored = JsonSerializer.Deserialize<BacktestResult>(JsonSerializer.Serialize(result))!;
        var replay = DeterministicBacktestEngine.Run(restored.Configuration, new BuyAndHoldResearchStrategy(), bars, []);
        Assert.Equal(JsonSerializer.Serialize(result), JsonSerializer.Serialize(replay));
        var changed = FinanceJnjDividendReplay.Evaluate(item, bars, lineage with { AcquiredAtUtc = Observed.AddSeconds(1) });
        Assert.NotEqual(result.RunId, changed.RunId); Assert.NotEqual(result.Checksum, changed.Checksum);
        Assert.Equal(result.EquityCurve, changed.EquityCurve);
        Assert.Equal(result.Events, changed.Events);
        var priceOnly = DeterministicBacktestEngine.Run(result.Configuration with { CashDividendLineage = null },
            new BuyAndHoldResearchStrategy(), bars, []);
        Assert.Equal(result.Fills, priceOnly.Fills);
        Assert.Equal(result.Events.Where(x => x.Type == "STRATEGY_INTENT" && x.Session < FinanceJnjDividendReplay.Dividend.ExDate),
            priceOnly.Events.Where(x => x.Type == "STRATEGY_INTENT" && x.Session < FinanceJnjDividendReplay.Dividend.ExDate));
        Assert.Equal(result.EquityCurve.Take(2).Select(x => (x.Cash, x.HoldingsValue, x.TotalEquity)),
            priceOnly.EquityCurve.Take(2).Select(x => (x.Cash, x.HoldingsValue, x.TotalEquity)));
        Assert.Equal(1298.70m, result.Metrics.FinalEquity - priceOnly.Metrics.FinalEquity);
        Assert.Equal(before, JsonSerializer.Serialize(item));
        Assert.All(item.Capabilities.Where(x => x.Purpose != ResearchDatasetPurpose.ExploratoryStatistics),
            x => Assert.Equal(ResearchEligibilityState.Ineligible, x.State));
    }

    [Fact]
    public void IsolatedNativePersistenceIsIdempotentAndPreservesResult()
    {
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        var result = Evaluate(Bars());
        Assert.True(FinanceBacktestPersistence.PersistInitializedReplay(fixture.Market.DatabasePath, result));
        Assert.False(FinanceBacktestPersistence.PersistInitializedReplay(fixture.Market.DatabasePath, result));
        var stored = new EodhdMarketMemory(fixture.Market).BacktestResult(result.RunId)!;
        Assert.Equal(result.Checksum, stored.Checksum);
        Assert.Equal(JsonSerializer.Serialize(result, JsonSerializerOptions.Web),
            JsonSerializer.Serialize(stored, JsonSerializerOptions.Web));
    }

    [Theory]
    [InlineData("version")]
    [InlineData("instrument")]
    [InlineData("revision")]
    [InlineData("source")]
    [InlineData("source-hash")]
    [InlineData("corroboration")]
    [InlineData("snapshot")]
    [InlineData("announcement")]
    [InlineData("ex")]
    [InlineData("record")]
    [InlineData("payable")]
    [InlineData("amount")]
    [InlineData("extra-event")]
    [InlineData("empty-events")]
    [InlineData("non-utc")]
    [InlineData("historical-time")]
    public void AlteredIssuerEvidenceFailsClosed(string failure)
    {
        var bars = Bars(); var lineage = Lineage(bars); var dividend = FinanceJnjDividendReplay.Dividend;
        lineage = failure switch
        {
            "version" => lineage with { Version = BacktestCashDividendLineage.CurrentVersion },
            "instrument" => lineage with { InstrumentId = "US:XNAS:JNJ" },
            "revision" => lineage with { MarketRevisionId = "other" },
            "source" => lineage with { SourceUrl = FinanceJnjDividendReplay.CorroborationUrl },
            "source-hash" => lineage with { SourceArtifactSha256 = new('a', 64) },
            "corroboration" => lineage with { QualificationEvidence = "unverified" },
            "snapshot" => lineage with { PriceSnapshotSha256 = new('b', 64) },
            "announcement" => lineage with { Events = [dividend with { AnnouncementDate = new(2025, 4, 16) }] },
            "ex" => lineage with { Events = [dividend with { ExDate = new(2025, 5, 28) }] },
            "record" => lineage with { Events = [dividend with { RecordDate = new(2025, 5, 28) }] },
            "payable" => lineage with { Events = [dividend with { PayableDate = new(2025, 6, 11) }] },
            "amount" => lineage with { Events = [dividend with { AmountPerShare = 1.24m }] },
            "extra-event" => lineage with { Events = [dividend, dividend] },
            "empty-events" => lineage with { Events = [] },
            "non-utc" => lineage with { AcquiredAtUtc = Observed.ToOffset(TimeSpan.FromHours(1)) },
            "historical-time" => lineage with { AcquiredAtUtc = new(2025, 6, 11, 23, 0, 0, TimeSpan.Zero) },
            _ => throw new InvalidOperationException()
        };
        Assert.Throws<InvalidDataException>(() => FinanceJnjDividendReplay.Evaluate(Item(), bars, lineage));
    }

    [Fact]
    public void EveryExpectedSessionIsRequiredIncludingBothWindowEdges()
    {
        foreach (var missing in Sessions)
        {
            var bars = Bars().Where(x => x.SessionDate != missing).ToArray();
            Assert.Throws<InvalidDataException>(() => Evaluate(bars));
        }
    }

    [Theory]
    [InlineData("holiday")]
    [InlineData("outside")]
    [InlineData("duplicate")]
    [InlineData("reordered")]
    [InlineData("instrument")]
    [InlineData("revision")]
    [InlineData("zero-open")]
    [InlineData("sizing-bound")]
    [InlineData("close-bound")]
    [InlineData("volume")]
    [InlineData("negative-volume")]
    [InlineData("knowledge")]
    public void InvalidBarsFailClosedEvenWithMatchingTypedSnapshotHash(string failure)
    {
        var bars = Bars();
        bars[0] = failure switch
        {
            "instrument" => bars[0] with { InstrumentId = new("US:XNAS:MSFT") },
            "revision" => bars[0] with { MarketRevisionId = "other" },
            "zero-open" => bars[0] with { Open = 0 },
            "sizing-bound" => bars[0] with { Open = .01m },
            "close-bound" => bars[0] with { Close = decimal.MaxValue },
            "volume" => bars[0] with { Volume = null },
            "negative-volume" => bars[0] with { Volume = -1 },
            "knowledge" => bars[0] with { KnowledgeTimeUtc = default },
            _ => bars[0]
        };
        if (failure == "holiday") bars = [.. bars, Bar(new(2025, 5, 26))];
        if (failure == "outside") bars = [.. bars, Bar(new(2025, 6, 12))];
        if (failure == "duplicate") bars = [.. bars, bars[0]];
        if (failure == "reordered") Array.Reverse(bars);
        Assert.Throws<InvalidDataException>(() => Evaluate(bars));
    }

    [Theory]
    [InlineData("revision")]
    [InlineData("candidate")]
    [InlineData("venue")]
    [InlineData("symbol")]
    [InlineData("basis")]
    [InlineData("basis-evidence")]
    [InlineData("rights")]
    [InlineData("owner")]
    [InlineData("owner-evidence")]
    [InlineData("hash")]
    [InlineData("fingerprint")]
    [InlineData("source")]
    [InlineData("dataset")]
    [InlineData("count")]
    [InlineData("coverage")]
    [InlineData("quality")]
    [InlineData("capability")]
    [InlineData("duplicate-capability")]
    [InlineData("promotion")]
    public void PriceIdentityAndRightsCannotBeSubstituted(string failure)
    {
        var item = Item();
        item = failure switch
        {
            "revision" => item with { RevisionId = "other" },
            "candidate" => item with { CandidateId = "other" },
            "venue" => item with { VenueClaim = "XNAS" },
            "symbol" => item with { Symbol = "MSFT" },
            "basis" => item with { PriceBasisClaim = "Adjusted" },
            "basis-evidence" => item with { PriceBasisEvidence = "unknown" },
            "rights" => item with { ExternalRights = "Unknown" },
            "owner" => item with { OwnerRightsDecision = "NotProvided" },
            "owner-evidence" => item with { OwnerDecisionEvidence = "other" },
            "hash" => item with { ArtifactSha256 = new('a', 64) },
            "fingerprint" => item with { DatasetFingerprint = new('b', 64) },
            "source" => item with { SourceClaim = "other" },
            "dataset" => item with { DatasetId = "other" },
            "count" => item with { ObservationCount = 2169 },
            "coverage" => item with { CoverageTo = "2025-08-07" },
            "quality" => item with { TechnicalQuality = "Unknown" },
            "capability" => item with { Capabilities = item.Capabilities.Select(x => x with { State = ResearchEligibilityState.EligibleWithLimitations }).ToArray() },
            "duplicate-capability" => item with { Capabilities = item.Capabilities.Select(_ => item.Capabilities[0]).ToArray() },
            "promotion" => item with { CanonicalPromoted = true },
            _ => throw new InvalidOperationException()
        };
        var bars = Bars();
        Assert.Throws<InvalidDataException>(() => FinanceJnjDividendReplay.Evaluate(item, bars, Lineage(bars)));
    }

    [Fact]
    public void ChangedTypedSnapshotIsRejectedWithoutRehashing()
    {
        var bars = Bars(); var lineage = Lineage(bars);
        bars[0] = bars[0] with { Close = 101m };
        Assert.Throws<InvalidDataException>(() => FinanceJnjDividendReplay.Evaluate(Item(), bars, lineage));
    }

    [Theory]
    [InlineData("valid-args-wrong-source")]
    [InlineData("missing-source")]
    [InlineData("empty-source")]
    [InlineData("symlink")]
    [InlineData("future-time")]
    [InlineData("non-utc")]
    [InlineData("historical-time")]
    [InlineData("bad-time")]
    [InlineData("missing-time")]
    [InlineData("write-command")]
    [InlineData("extra-arg")]
    public void CliRejectsInvalidInputWithoutCreatingStorageOrExposingPaths(string failure)
    {
        var root = Path.Combine(Path.GetTempPath(), "jnj-preview-test-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        try
        {
            var source = Path.Combine(root, "source.html"); var database = Path.Combine(root, "absent.db");
            File.WriteAllText(source, failure == "empty-source" ? "" : "generated issuer fixture, never official bytes");
            if (failure == "missing-source") source += ".absent";
            if (failure == "symlink") { File.CreateSymbolicLink(source + ".link", source); source += ".link"; }
            var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            {
                [EodhdFinanceOptions.Section + ":DatabasePath"] = database,
                [FinanceDatasetOptions.Section + ":QuarantineDirectory"] = Path.Combine(root, "quarantine")
            }).Build();
            var time = failure switch
            {
                "future-time" => Observed.AddSeconds(1).ToString("O", CultureInfo.InvariantCulture),
                "non-utc" => Observed.ToOffset(TimeSpan.FromHours(1)).ToString("O", CultureInfo.InvariantCulture),
                "historical-time" => "2025-06-11T00:00:00.0000000+00:00",
                "bad-time" => "2026-12-15",
                _ => Observed.ToString("O", CultureInfo.InvariantCulture)
            };
            string[] args = [FinanceJnjDividendReplay.Command, source, "--evidence-utc", time];
            if (failure == "missing-time") args = args[..2];
            if (failure == "write-command") args[0] = FinanceJnjDividendReplay.ReplayCommand;
            if (failure == "extra-arg") args = [.. args, "--write"];
            var files = Directory.GetFiles(root).Order().ToArray();
            using var output = new StringWriter(CultureInfo.InvariantCulture);
            Assert.Equal(1, FinanceJnjDividendReplay.Run(args, config, new Clock(), output));
            var expected = failure == "write-command"
                ? "JnjDividendReplayRejectedOrUncertain"
                : "JnjDividendPreviewRejected";
            Assert.Equal(expected + Environment.NewLine, output.ToString());
            Assert.Equal(files, Directory.GetFiles(root).Order());
            Assert.False(File.Exists(database)); Assert.Empty(Directory.GetDirectories(root));
        }
        finally { Directory.Delete(root, recursive: true); }
    }

    private sealed class Clock : TimeProvider { public override DateTimeOffset GetUtcNow() => Observed; }
    private static FinanceResearchDatasetItem Item() => new(
        FinanceJnjDividendReplay.PriceRevision, FinanceJnjDividendReplay.PriceRevision,
        AlpacaHistoricalResearchScope.Equity.Product + ":" + FinanceJnjDividendReplay.Instrument, "fixture",
        "Alpaca / " + AlpacaHistoricalResearchScope.Equity.Product, "Equity", "JNJ", "XNYS", "DailyOhlcv",
        FinanceJnjDividendReplay.PriceRevision[19..], "", FinanceJnjDividendReplay.PriceRevision[19..], 2170,
        "2016-12-20", "2025-08-08", 0, 0, 0, 0, 0, 0, 0, 0, "Pass", 0, 1, 1, "fixture", "ApprovedByOwner",
        AlpacaHistoricalResearchScope.Equity.OwnerEvidence, "Pass", "Raw", "PROVIDER_REQUEST_ADJUSTMENT_RAW", "Unverified", "fixture", [],
        Enum.GetValues<ResearchDatasetPurpose>().Select(p => new ResearchCapabilityDecision(p,
            p == ResearchDatasetPurpose.ExploratoryStatistics ? ResearchEligibilityState.EligibleWithLimitations : ResearchEligibilityState.Ineligible, [])).ToArray(), false);
}
