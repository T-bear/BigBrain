using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

// Fixed internal issuer specifications; no public eligibility or caller-selected replay interval.
internal sealed record FinanceIssuerDividendReplay(
    string Symbol, string ErrorName, string Command, string ReplayCommand,
    string Contract, string Instrument, string SourceHash, string PriceRevision,
    string SourceUrl, string Evidence, DateOnly From, DateOnly To,
    BacktestCashDividend Dividend, DateTimeOffset EvidenceObserved)
{
    internal int Run(string[] args, IConfiguration configuration, TimeProvider clock, TextWriter output)
    {
        var persist = args.Length > 0 && args[0] == ReplayCommand;
        try
        {
            var observed = RequireEvidenceTime(args, clock);
            RequireApprovedSource(args[1]);
            var market = configuration.GetSection(EodhdFinanceOptions.Section).Get<EodhdFinanceOptions>() ?? new();
            var options = configuration.GetSection(FinanceDatasetOptions.Section).Get<FinanceDatasetOptions>() ?? new();
            var result = EvaluateRetainedPrices(market, options, observed);
            if (persist) FinanceBacktestPersistence.PersistInitializedReplay(market.DatabasePath, result);
            output.WriteLine(JsonSerializer.Serialize(new
            {
                result.RunId,
                result.Checksum,
                Sessions = result.EquityCurve.Count,
                From,
                To,
                Entitlements = result.Events.Count(x => x.Type == "DIVIDEND_ENTITLEMENT"),
                Payments = result.Events.Count(x => x.Type == "DIVIDEND_PAYMENT"),
                PriceBasis = "Raw",
                Currency = "USD",
                EvidenceClass = "HistoricalSimulation",
                Calendar = UsMarketCalendar.Version,
                result.Configuration.CashDividendLineage,
                result.Metrics
            }));
            return 0;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or InvalidOperationException or ArgumentException or
                                  InvalidDataException or SqliteException or JsonException or KeyNotFoundException or FormatException or OverflowException)
        {
            output.WriteLine(persist
                ? $"{ErrorName}DividendReplayRejectedOrUncertain"
                : $"{ErrorName}DividendPreviewRejected");
            return 1;
        }
    }

    internal DateTimeOffset RequireEvidenceTime(string[] args, TimeProvider clock)
    {
        if (args.Length != 4 || !IsCommand(args) || string.IsNullOrWhiteSpace(args[1]) || args[2] != "--evidence-utc" ||
            !DateTimeOffset.TryParseExact(args[3], "O", CultureInfo.InvariantCulture, DateTimeStyles.None, out var observed) ||
            observed.Offset != TimeSpan.Zero || DateOnly.FromDateTime(observed.UtcDateTime) <= To || observed > clock.GetUtcNow() ||
            (args[0] == ReplayCommand && observed != EvidenceObserved))
            throw new InvalidDataException("Explicit retrospective evidence UTC required.");
        return observed;
    }

    internal bool IsCommand(string[] args) =>
        args.Length > 0 && (args[0] == Command || args[0] == ReplayCommand);

    internal void RequireApprovedSource(string path)
    {
        var info = new FileInfo(path);
        if (info.LinkTarget is not null || info.Length is <= 0 or > 16_000_000)
            throw new InvalidDataException("Issuer source framing rejected.");
        using var source = File.OpenRead(path);
        if (Convert.ToHexStringLower(SHA256.HashData(source)) != SourceHash)
            throw new InvalidDataException($"Exact approved {Symbol} source required.");
    }

    private BacktestResult EvaluateRetainedPrices(EodhdFinanceOptions market, FinanceDatasetOptions options,
        DateTimeOffset observed)
    {
        using var db = new SqliteConnection(new SqliteConnectionStringBuilder
        { DataSource = market.DatabasePath, Mode = SqliteOpenMode.ReadOnly, Pooling = false }.ToString());
        db.Open();
        using var snapshot = db.BeginTransaction(deferred: true);
        _ = FinanceSchemaCompatibility.Version(db);
        var item = FinanceDatasetIntakeStore.ReadResearchDatasets(db, PriceRevision).Single();
        RequirePriceIdentity(item);
        var source = FinanceDatasetIntakeStore.ReadPinnedAlpacaPrices(db, item, options.QuarantineDirectory, Instrument);
        if (source.Count != 2170 || source[0].SessionDate != new DateOnly(2016, 12, 20) || source[^1].SessionDate != new DateOnly(2025, 8, 8))
            throw new InvalidDataException($"Pinned {Symbol} price coverage changed.");
        var bars = source.Where(x => x.SessionDate >= From && x.SessionDate <= To).ToArray();
        return Evaluate(item, bars, CreateLineage(bars, observed));
    }

    internal BacktestCashDividendLineage CreateLineage(IReadOnlyList<BacktestMarketBar> bars, DateTimeOffset observed) =>
        new(BacktestCashDividendLineage.SessionSettlementVersion, Instrument, PriceRevision, SourceUrl, SourceHash,
            observed, BacktestAaplSplitLineage.SnapshotHash(bars), Evidence, [Dividend]);

    internal BacktestResult Evaluate(FinanceResearchDatasetItem item,
        IReadOnlyList<BacktestMarketBar> bars, BacktestCashDividendLineage lineage)
    {
        RequirePriceIdentity(item);
        var sessions = Enumerable.Range(0, To.DayNumber - From.DayNumber + 1).Select(From.AddDays).Where(UsMarketCalendar.IsSession);
        if (lineage.Version != BacktestCashDividendLineage.SessionSettlementVersion || lineage.InstrumentId != Instrument ||
            lineage.MarketRevisionId != PriceRevision || lineage.SourceUrl != SourceUrl || lineage.SourceArtifactSha256 != SourceHash ||
            lineage.QualificationEvidence != Evidence || lineage.Events.IsDefaultOrEmpty || !lineage.Events.SequenceEqual([Dividend]) ||
            lineage.AcquiredAtUtc.Offset != TimeSpan.Zero || DateOnly.FromDateTime(lineage.AcquiredAtUtc.UtcDateTime) <= To ||
            lineage.PriceSnapshotSha256 != BacktestAaplSplitLineage.SnapshotHash(bars) ||
            !bars.Select(x => x.SessionDate).SequenceEqual(sessions) ||
            // Bound whole-share sizing and the existing fee-affordability loop to at most 100,000 shares.
            bars.Any(x => x.InstrumentId.Value != Instrument || x.MarketRevisionId != PriceRevision ||
                x.Open is < 1m or > 1_000_000m || x.Close is < 1m or > 1_000_000m || x.Volume is null or < 0 ||
                x.KnowledgeTimeUtc != new DateTimeOffset(x.SessionDate.ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero)))
            throw new InvalidDataException($"Exact bounded {Symbol} source context required.");
        var strategy = new BuyAndHoldResearchStrategy();
        var config = new BacktestRunConfiguration([PriceRevision], "research-no-features-v1", strategy.Identity,
            strategy.Parameters, DeterministicBacktestEngine.SimulationModel, BacktestCostModel.Conservative,
            100_000m, [Instrument], From, To, DeterministicBacktestEngine.SizingPolicy, 0, Contract, BacktestFillModel.NextSessionOpen)
        { CashDividendLineage = lineage };
        return DeterministicBacktestEngine.Run(config, strategy, bars, []);
    }

    internal void RequirePriceIdentity(FinanceResearchDatasetItem item)
    {
        if (item.RevisionId != PriceRevision || item.CandidateId != PriceRevision || item.Symbol != Symbol ||
            item.VenueClaim != "XNYS" || item.InstrumentType != "Equity" || item.CanonicalPromoted ||
            item.SchemaClass != "DailyOhlcv" || item.PriceBasisClaim != "Raw" || item.PriceBasisEvidence != "PROVIDER_REQUEST_ADJUSTMENT_RAW" ||
            item.SourceClaim != "Alpaca / " + AlpacaHistoricalResearchScope.Equity.Product || item.TechnicalQuality != "Pass" ||
            item.ArtifactSha256 != PriceRevision[19..] || item.DatasetFingerprint != item.ArtifactSha256 ||
            item.DatasetId != AlpacaHistoricalResearchScope.Equity.Product + ":" + Instrument ||
            item.ExternalRights != "Pass" || item.OwnerRightsDecision != nameof(DatasetOwnerRightsDecision.ApprovedByOwner) ||
            item.OwnerDecisionEvidence != AlpacaHistoricalResearchScope.Equity.OwnerEvidence ||
            item.ObservationCount != 2170 || item.CoverageFrom != "2016-12-20" || item.CoverageTo != "2025-08-08" ||
            item.Capabilities.Count != Enum.GetValues<ResearchDatasetPurpose>().Length ||
            item.Capabilities.Select(x => x.Purpose).Distinct().Count() != item.Capabilities.Count ||
            item.Capabilities.Any(x => x.State != (x.Purpose == ResearchDatasetPurpose.ExploratoryStatistics
                ? ResearchEligibilityState.EligibleWithLimitations : ResearchEligibilityState.Ineligible)))
            throw new InvalidDataException($"Exact immutable exploratory {Symbol} raw source required.");
    }
}
