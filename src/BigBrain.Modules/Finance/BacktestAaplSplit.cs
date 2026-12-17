using System.Security.Cryptography;
using System.Text.Json;

namespace BigBrain.Modules.Finance;

// One issuer event, not a provider action adapter or a generic split admission contract.
public sealed record BacktestAaplSplitLineage(string Version, string InstrumentId, string MarketRevisionId,
    string SourceUrl, string RightsUrl, DateTimeOffset EvidenceObservedAtUtc, string PriceSnapshotSha256,
    DateOnly AnnouncementDate, DateOnly RecordDate, DateOnly FirstAdjustedSession, int NewShares, int OldShares)
{
    public const string CurrentVersion = "aapl-20200831-forward-split-research-v1";
    public const string Instrument = "US:XNAS:AAPL";
    public const string PriceRevision = "alpaca-sip-history-2707f26a827df5b77e333f5c0634fe56838eb5ded59b32651f805468954d31aa";
    public const string IssuerUrl = "https://www.sec.gov/Archives/edgar/data/320193/000032019320000062/aapl-20200627.htm";
    public const string ReuseUrl = "https://www.sec.gov/about/webmaster-frequently-asked-questions";
    public static readonly DateOnly EffectiveSession = new(2020, 8, 31);

    // Hash of normalized, source-attributed facts; deliberately not a claim of retained HTML bytes.
    public string EventChecksum => SnapshotHash(new { SourceUrl, RightsUrl, AnnouncementDate, RecordDate, FirstAdjustedSession, NewShares, OldShares });
    public static string SnapshotHash<T>(T value) => Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(value))).ToLowerInvariant();

    internal bool HasExactFacts => Version == CurrentVersion && InstrumentId == Instrument && MarketRevisionId == PriceRevision &&
        SourceUrl == IssuerUrl && RightsUrl == ReuseUrl && AnnouncementDate == new DateOnly(2020, 7, 30) &&
        RecordDate == new DateOnly(2020, 8, 24) && FirstAdjustedSession == EffectiveSession && NewShares == 4 && OldShares == 1;

    internal void Validate(BacktestRunConfiguration c, IResearchBacktestStrategy strategy,
        IReadOnlyList<BacktestMarketBar> bars, bool hasFeatures, decimal? benchmark)
    {
        if (!HasExactFacts ||
            EvidenceObservedAtUtc.Offset != TimeSpan.Zero || DateOnly.FromDateTime(EvidenceObservedAtUtc.UtcDateTime) <= c.To ||
            c.Universe.Count != 1 || c.Universe[0] != Instrument || c.MarketRevisionIds.Count != 1 || c.MarketRevisionIds[0] != PriceRevision ||
            strategy is not BuyAndHoldResearchStrategy || c.FeatureRevisionId != "research-no-features-v1" || hasFeatures || benchmark is not null ||
            c.CashDividendLineage is not null || c.HistoricalLineage is not null || c.ResearchDatasetLineage is not null || c.SessionCalendar is not null ||
            c.CostModel != BacktestCostModel.Conservative || c.InitialCapital is <= 0 or > 1_000_000m ||
            c.EvaluationContext != CurrentVersion || c.Seed != 0 ||
            c.From < new DateOnly(2020, 8, 24) || c.From > new DateOnly(2020, 8, 28) ||
            c.To < EffectiveSession || c.To > new DateOnly(2020, 9, 4) ||
            bars.Count > 10 || bars.Select(x => x.SessionDate).Distinct().Count() != bars.Count ||
            bars.Any(x => x.Open is < 0.01m or > 1_000_000m || x.Close is < 0.01m or > 1_000_000m || x.Volume is null or < 0 ||
                c.InitialCapital / x.Open > 100_000m ||
                x.KnowledgeTimeUtc != new DateTimeOffset(x.SessionDate.ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero)) ||
            PriceSnapshotSha256 != SnapshotHash(bars))
            throw new ArgumentException("Invalid bounded AAPL split research context.");
        var dates = bars.Select(x => x.SessionDate).ToHashSet();
        for (var day = c.From; day <= c.To; day = day.AddDays(1))
            if (UsMarketCalendar.IsSession(day) && !dates.Contains(day))
                throw new ArgumentException("Required AAPL split replay session unavailable; no gap filling.");
    }
}
