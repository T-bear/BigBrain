using System.Globalization;
using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

// Explicit read-only replay over the independently qualified issuer event and retained raw prices.
internal static class FinanceAaplSplitReplay
{
    internal const string PreviewCommand = "finance-aapl-split-preview";
    internal const string ReplayCommand = "finance-aapl-split-replay";

    internal static bool IsCommand(string[] args) =>
        args.Length > 0 && args[0] is PreviewCommand or ReplayCommand;

    // The recorded boundary proof completed at 12:14:51 UTC. Round up to bind one replay identity.
    private static readonly DateTimeOffset EvidenceObserved = new(2026, 12, 13, 12, 15, 0, TimeSpan.Zero);

    internal static int Run(string[] args, IConfiguration configuration, TimeProvider clock, TextWriter output)
    {
        var persist = args[0] == ReplayCommand;
        if (args.Length != 2 || !DateTimeOffset.TryParseExact(args[1], "O", CultureInfo.InvariantCulture,
                DateTimeStyles.None, out var observed) || observed.Offset != TimeSpan.Zero ||
            observed != EvidenceObserved || observed > clock.GetUtcNow())
        {
            output.WriteLine("AaplSplitReplayRejected");
            return 1;
        }
        try
        {
            var market = configuration.GetSection(EodhdFinanceOptions.Section).Get<EodhdFinanceOptions>() ?? new();
            var options = configuration.GetSection(FinanceDatasetOptions.Section).Get<FinanceDatasetOptions>() ?? new();
            var result = EvaluateRetainedPrices(market, options, observed);
            if (persist) Persist(market.DatabasePath, result);
            output.WriteLine(JsonSerializer.Serialize(new
            {
                result.RunId,
                result.Checksum,
                Sessions = result.EquityCurve.Count,
                From,
                To,
                SplitEvents = result.Events.Count(x => x.Type == "STOCK_SPLIT"),
                PriceBasis = "Raw",
                EvidenceClass = "HistoricalSimulation"
            }));
            return 0;
        }
        catch (Exception e) when (e is IOException or InvalidOperationException or ArgumentException or
                                  InvalidDataException or SqliteException or JsonException or KeyNotFoundException or FormatException or OverflowException)
        {
            output.WriteLine(persist ? "AaplSplitReplayRejectedOrUncertain; inspect native result before retry." : "AaplSplitPreviewRejected");
            return 1;
        }
    }

    private static BacktestResult EvaluateRetainedPrices(EodhdFinanceOptions market, FinanceDatasetOptions options,
        DateTimeOffset observed)
    {
        using var db = new SqliteConnection(new SqliteConnectionStringBuilder
        { DataSource = market.DatabasePath, Mode = SqliteOpenMode.ReadOnly, Pooling = false }.ToString());
        db.Open();
        using var snapshot = db.BeginTransaction(deferred: true);
        _ = FinanceSchemaCompatibility.Version(db);
        var item = FinanceDatasetIntakeStore.ReadResearchDatasets(db, BacktestAaplSplitLineage.PriceRevision).Single();
        RequirePriceIdentity(item);
        var source = FinanceDatasetIntakeStore.ReadPinnedAlpacaPrices(db, item, options.QuarantineDirectory,
            BacktestAaplSplitLineage.Instrument);
        if (source.Count != 2170) throw new InvalidDataException("Pinned AAPL price coverage changed.");
        var bars = source.Where(x => x.SessionDate >= From && x.SessionDate <= To).ToArray();
        var lineage = new BacktestAaplSplitLineage(BacktestAaplSplitLineage.CurrentVersion,
            BacktestAaplSplitLineage.Instrument, item.RevisionId, BacktestAaplSplitLineage.IssuerUrl,
            BacktestAaplSplitLineage.ReuseUrl, observed, BacktestAaplSplitLineage.SnapshotHash(bars),
            new(2020, 7, 30), new(2020, 8, 24), BacktestAaplSplitLineage.EffectiveSession, 4, 1);
        return Evaluate(item, bars, lineage);
    }

    internal static bool Persist(string databasePath, BacktestResult result)
    {
        var connectionString = new SqliteConnectionStringBuilder
        { DataSource = databasePath, Mode = SqliteOpenMode.ReadWrite, Pooling = false }.ToString();
        using var db = new SqliteConnection(connectionString);
        db.Open();
        _ = FinanceSchemaCompatibility.Version(db);
        FinanceBacktestPersistence.RequireInitializedResultTables(db);
        using var lease = FinanceScientificLease.Enter(connectionString);
        return FinanceBacktestPersistence.PersistBacktest(db, result);
    }

    internal static readonly DateOnly From = new(2020, 8, 27), To = new(2020, 9, 1);

    internal static BacktestResult Evaluate(FinanceResearchDatasetItem item,
        IReadOnlyList<BacktestMarketBar> bars, BacktestAaplSplitLineage lineage)
    {
        RequirePriceIdentity(item);
        if (bars.Any(x => x.InstrumentId.Value != BacktestAaplSplitLineage.Instrument ||
            x.MarketRevisionId != item.RevisionId || x.SessionDate < From || x.SessionDate > To))
            throw new InvalidDataException("Exact bounded raw AAPL snapshot required.");
        var strategy = new BuyAndHoldResearchStrategy();
        var configuration = new BacktestRunConfiguration([item.RevisionId], "research-no-features-v1",
            strategy.Identity, strategy.Parameters, DeterministicBacktestEngine.SimulationModel,
            BacktestCostModel.Conservative, 100_000m, [BacktestAaplSplitLineage.Instrument], From, To,
            DeterministicBacktestEngine.SizingPolicy, 0, BacktestAaplSplitLineage.CurrentVersion,
            BacktestFillModel.NextSessionOpen)
        { AaplSplitLineage = lineage };
        return DeterministicBacktestEngine.Run(configuration, strategy, bars, []);
    }

    internal static void RequirePriceIdentity(FinanceResearchDatasetItem item)
    {
        if (item.RevisionId != BacktestAaplSplitLineage.PriceRevision || item.CandidateId != BacktestAaplSplitLineage.PriceRevision || item.Symbol != "AAPL" ||
            item.VenueClaim != "XNAS" || item.InstrumentType != "Equity" || item.CanonicalPromoted ||
            item.SchemaClass != "DailyOhlcv" || item.PriceBasisClaim != "Raw" || item.PriceBasisEvidence != "PROVIDER_REQUEST_ADJUSTMENT_RAW" ||
            item.SourceClaim != "Alpaca / " + AlpacaHistoricalResearchScope.Equity.Product || item.TechnicalQuality != "Pass" ||
            item.ArtifactSha256 != BacktestAaplSplitLineage.PriceRevision[19..] || item.DatasetFingerprint != item.ArtifactSha256 ||
            item.DatasetId != AlpacaHistoricalResearchScope.Equity.Product + ":" + BacktestAaplSplitLineage.Instrument ||
            item.ExternalRights != "Pass" || item.OwnerDecisionEvidence != AlpacaHistoricalResearchScope.Equity.OwnerEvidence ||
            item.ObservationCount != 2170 || item.CoverageFrom != "2016-12-20" || item.CoverageTo != "2025-08-08" ||
            item.Capabilities.Count != Enum.GetValues<ResearchDatasetPurpose>().Length ||
            item.Capabilities.Select(x => x.Purpose).Distinct().Count() != item.Capabilities.Count ||
            item.Capabilities.Any(x => x.State != (x.Purpose == ResearchDatasetPurpose.ExploratoryStatistics
                ? ResearchEligibilityState.EligibleWithLimitations : ResearchEligibilityState.Ineligible)))
            throw new InvalidDataException("Exact immutable exploratory AAPL raw source required.");
    }
}
