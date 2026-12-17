using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

// Internal bounded replay seam. No endpoint, collection, scheduling or runtime activation.
internal static class FinanceAaplCorporateActionsReplay
{
    private const string PreviewCommand = "finance-aapl-corporate-actions-preview";
    private const string ReplayCommand = "finance-aapl-corporate-actions-replay";

    internal static bool IsCommand(string[] args) => args.Length > 0 && args[0] is PreviewCommand or ReplayCommand;

    internal static int Run(string[] args, IConfiguration configuration, TimeProvider clock, TextWriter output)
    {
        if (args.Length != 1 || DateOnly.FromDateTime(clock.GetUtcNow().UtcDateTime) < BacktestAaplCorporateActionsLineage.EvidenceDate)
        {
            output.WriteLine("AaplCorporateActionsReplayRejected");
            return 1;
        }

        var persist = args[0] == ReplayCommand;
        try
        {
            var market = configuration.GetSection(EodhdFinanceOptions.Section).Get<EodhdFinanceOptions>() ?? new();
            var options = configuration.GetSection(FinanceDatasetOptions.Section).Get<FinanceDatasetOptions>() ?? new();
            var result = EvaluateRetainedPrices(market, options);
            if (persist) Persist(market.DatabasePath, result);
            output.WriteLine(JsonSerializer.Serialize(new
            {
                result.RunId,
                result.Checksum,
                Sessions = result.EquityCurve.Count,
                SplitEvents = result.Events.Count(x => x.Type == "STOCK_SPLIT"),
                DividendEntitlements = result.Events.Count(x => x.Type == "DIVIDEND_ENTITLEMENT"),
                DividendPayments = result.Events.Count(x => x.Type == "DIVIDEND_PAYMENT"),
                PriceBasis = "Raw",
                EvidenceClass = "HistoricalSimulation"
            }));
            return 0;
        }
        catch (Exception error) when (error is IOException or InvalidOperationException or ArgumentException or
                                      InvalidDataException or SqliteException or JsonException or KeyNotFoundException or FormatException or OverflowException)
        {
            output.WriteLine(persist ? "AaplCorporateActionsReplayRejectedOrUncertain; inspect native result before retry." : "AaplCorporateActionsPreviewRejected");
            return 1;
        }
    }

    internal static BacktestAaplCorporateActionsLineage CreateLineage(IReadOnlyList<BacktestMarketBar> bars) => new(
        BacktestAaplCorporateActionsLineage.CurrentVersion,
        new(BacktestAaplSplitLineage.CurrentVersion, BacktestAaplSplitLineage.Instrument, BacktestAaplSplitLineage.PriceRevision,
            BacktestAaplSplitLineage.IssuerUrl, BacktestAaplSplitLineage.ReuseUrl,
            BacktestAaplCorporateActionsLineage.SplitEvidenceTime, BacktestAaplSplitLineage.SnapshotHash(bars),
            new(2020, 7, 30), new(2020, 8, 24), BacktestAaplSplitLineage.EffectiveSession, 4, 1),
        BacktestAaplCorporateActionsLineage.EvidenceDate, BacktestAaplCorporateActionsLineage.SuppliedEvidence,
        BacktestAaplCorporateActionsLineage.JulyIssuerUrl, BacktestAaplCorporateActionsLineage.OctoberIssuerUrl,
        BacktestAaplCorporateActionsLineage.HistoryUrl, BacktestAaplCorporateActionsLineage.MethodUrl,
        BacktestAaplCorporateActionsLineage.Method, BacktestAaplCorporateActionsLineage.DeclaredBasis,
        "USD", BacktestAaplCorporateActionsLineage.QualifiedEvents);

    internal static BacktestResult Evaluate(FinanceResearchDatasetItem item, IReadOnlyList<BacktestMarketBar> bars,
        BacktestAaplCorporateActionsLineage lineage)
    {
        ArgumentNullException.ThrowIfNull(lineage);
        RequirePriceIdentity(item);
        var strategy = new BuyAndHoldResearchStrategy();
        var configuration = new BacktestRunConfiguration([item.RevisionId], "research-no-features-v1",
            strategy.Identity, strategy.Parameters, DeterministicBacktestEngine.SimulationModel,
            BacktestCostModel.Conservative, 100_000m, [BacktestAaplSplitLineage.Instrument],
            BacktestAaplCorporateActionsLineage.From, BacktestAaplCorporateActionsLineage.To,
            DeterministicBacktestEngine.SizingPolicy, 0, BacktestAaplCorporateActionsLineage.CurrentVersion,
            BacktestFillModel.NextSessionOpen)
        { AaplCorporateActionsLineage = lineage };
        return DeterministicBacktestEngine.Run(configuration, strategy, bars, []);
    }

    // Supplied isolated source only. The existing receipt reader verifies exact bytes/identity and all OHLCV rows.
    internal static BacktestResult EvaluateRetainedPrices(EodhdFinanceOptions market, FinanceDatasetOptions options)
    {
        using var db = new SqliteConnection(new SqliteConnectionStringBuilder
        { DataSource = market.DatabasePath, Mode = SqliteOpenMode.ReadOnly, Pooling = false }.ToString());
        db.Open();
        using var snapshot = db.BeginTransaction(deferred: true);
        _ = FinanceSchemaCompatibility.Version(db);
        var item = FinanceDatasetIntakeStore.ReadResearchDatasets(db, BacktestAaplSplitLineage.PriceRevision).Single();
        RequirePriceIdentity(item);
        var source = FinanceDatasetIntakeStore.ReadPinnedAlpacaPrices(db, item, options.QuarantineDirectory,
            BacktestAaplSplitLineage.Instrument, requireValidOhlcv: true);
        if (source.Count != 2170 || source[0].SessionDate != new DateOnly(2016, 12, 20) || source[^1].SessionDate != new DateOnly(2025, 8, 8))
            throw new InvalidDataException("Pinned AAPL price coverage changed.");
        var bars = source.Where(x => x.SessionDate >= BacktestAaplCorporateActionsLineage.From &&
            x.SessionDate <= BacktestAaplCorporateActionsLineage.To).ToArray();
        return Evaluate(item, bars, CreateLineage(bars));
    }

    internal static bool Persist(string databasePath, BacktestResult result) =>
        FinanceBacktestPersistence.PersistInitializedReplay(databasePath, result);

    private static void RequirePriceIdentity(FinanceResearchDatasetItem item)
    {
        FinanceAaplSplitReplay.RequirePriceIdentity(item);
        if (item.OwnerRightsDecision != nameof(DatasetOwnerRightsDecision.ApprovedByOwner))
            throw new InvalidDataException("Existing approved owner rights are required for the combined AAPL replay.");
    }
}
