using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

// One retrospective issuer event. Source bytes are verified without provider access or catalog promotion.
internal static class FinanceJnjDividendReplay
{
    internal const string Command = "finance-jnj-dividend-preview";
    internal const string ReplayCommand = "finance-jnj-dividend-replay";

    // Capture of the verified issuer newsroom response on BigBrain, to microsecond precision.
    private static readonly DateTimeOffset EvidenceObserved =
        new DateTimeOffset(2026, 12, 15, 21, 52, 21, TimeSpan.Zero).AddTicks(5_824_780);

    internal static bool IsCommand(string[] args) =>
        args.Length > 0 && args[0] is Command or ReplayCommand;
    internal const string Contract = "jnj-20250527-issuer-cash-dividend-research-v1";
    internal const string Instrument = "US:XNYS:JNJ";
    internal const string SourceHash = "2afb6c7d5cfc84c0e6d539fc154355daec32d31dc47fa6df96d5988fcfea7c5c";
    internal const string PriceRevision = "alpaca-sip-history-0ba07c70150efe2350e9bcc9cab8f10211608bc0e13c3ef498fddd74c24049e2";
    internal const string SourceUrl = "https://www.jnj.com/media-center/press-releases/johnson-johnson-announces-63rd-consecutive-year-of-dividend-increase-raises-quarterly-dividend-by-4-8";
    internal const string CorroborationUrl = "https://www.sec.gov/Archives/edgar/data/200406/000020040625000110/a2025q1exhibit993.htm";
    internal const string Evidence = "Official JNJ newsroom release and independent SEC Exhibit 99.3 corroboration: " +
        CorroborationUrl + "; regular USD 1.30, declared 2025-04-15, ex and record 2025-05-27, payable 2025-06-10; " +
        "exact local issuer file SHA-256 verified without retaining source bytes; evidence time is retrospective observation, not historical availability; " +
        "private candidate evaluation only; no complete corporate-action, total-return, prospective, adaptive or trading admission";
    internal static readonly DateOnly From = new(2025, 5, 22), To = new(2025, 6, 11);
    internal static readonly BacktestCashDividend Dividend = new(new(2025, 4, 15), new(2025, 5, 27),
        new(2025, 5, 27), new(2025, 6, 10), 1.30m);

    internal static int Run(string[] args, IConfiguration configuration, TimeProvider clock, TextWriter output)
    {
        var persist = args.Length > 0 && args[0] == ReplayCommand;
        try
        {
            if (args.Length != 4 || !IsCommand(args) || string.IsNullOrWhiteSpace(args[1]) || args[2] != "--evidence-utc" ||
                !DateTimeOffset.TryParseExact(args[3], "O", CultureInfo.InvariantCulture, DateTimeStyles.None, out var observed) ||
                observed.Offset != TimeSpan.Zero || DateOnly.FromDateTime(observed.UtcDateTime) <= To || observed > clock.GetUtcNow() ||
                (persist && observed != EvidenceObserved))
                throw new InvalidDataException("Explicit retrospective evidence UTC required.");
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
                ? "JnjDividendReplayRejectedOrUncertain"
                : "JnjDividendPreviewRejected");
            return 1;
        }
    }

    internal static void RequireApprovedSource(string path)
    {
        var info = new FileInfo(path);
        if (info.LinkTarget is not null || info.Length is <= 0 or > 16_000_000)
            throw new InvalidDataException("Issuer source framing rejected.");
        using var source = File.OpenRead(path);
        if (Convert.ToHexStringLower(SHA256.HashData(source)) != SourceHash)
            throw new InvalidDataException("Exact approved JNJ source required.");
    }

    private static BacktestResult EvaluateRetainedPrices(EodhdFinanceOptions market, FinanceDatasetOptions options,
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
            throw new InvalidDataException("Pinned JNJ price coverage changed.");
        var bars = source.Where(x => x.SessionDate >= From && x.SessionDate <= To).ToArray();
        return Evaluate(item, bars, CreateLineage(bars, observed));
    }

    internal static BacktestCashDividendLineage CreateLineage(IReadOnlyList<BacktestMarketBar> bars, DateTimeOffset observed) =>
        new(BacktestCashDividendLineage.SessionSettlementVersion, Instrument, PriceRevision, SourceUrl, SourceHash,
            observed, BacktestAaplSplitLineage.SnapshotHash(bars), Evidence, [Dividend]);

    internal static BacktestResult Evaluate(FinanceResearchDatasetItem item,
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
            throw new InvalidDataException("Exact bounded JNJ source context required.");
        var strategy = new BuyAndHoldResearchStrategy();
        var config = new BacktestRunConfiguration([PriceRevision], "research-no-features-v1", strategy.Identity,
            strategy.Parameters, DeterministicBacktestEngine.SimulationModel, BacktestCostModel.Conservative,
            100_000m, [Instrument], From, To, DeterministicBacktestEngine.SizingPolicy, 0, Contract, BacktestFillModel.NextSessionOpen)
        { CashDividendLineage = lineage };
        return DeterministicBacktestEngine.Run(config, strategy, bars, []);
    }

    internal static void RequirePriceIdentity(FinanceResearchDatasetItem item)
    {
        if (item.RevisionId != PriceRevision || item.CandidateId != PriceRevision || item.Symbol != "JNJ" ||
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
            throw new InvalidDataException("Exact immutable exploratory JNJ raw source required.");
    }
}
