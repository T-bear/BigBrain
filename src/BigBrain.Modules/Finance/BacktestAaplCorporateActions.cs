using System.Collections.Immutable;

namespace BigBrain.Modules.Finance;

// One closed historical combination. These are attributed normalized facts, not retained HTML bytes.
public sealed record BacktestAaplCorporateActionsLineage(string Version, BacktestAaplSplitLineage Split,
    DateOnly EvidenceRetrievedOn, string EvidenceBasis, string JulySourceUrl, string OctoberSourceUrl,
    string CorroborationUrl, string CashExDateMethodUrl, string CashExDateMethod, string AmountBasis,
    string Currency, ImmutableArray<BacktestCashDividend> Events)
{
    public const string CurrentVersion = "aapl-2020-split-two-cash-dividends-research-v1";
    public const string JulyIssuerUrl = "https://www.sec.gov/Archives/edgar/data/320193/000032019320000060/a8-kexhibit991q3202062.htm";
    public const string OctoberIssuerUrl = "https://www.sec.gov/Archives/edgar/data/320193/000032019320000094/a8-kex991q420209262020.htm";
    public const string HistoryUrl = "https://investor.apple.com/dividend-history/";
    public const string MethodUrl = "https://www.finra.org/sites/default/files/2023-11/SR-FINRA-2023-017.pdf";
    public const string Method = "HistoricalTPlus2SmallCashFirstBusinessDayPrecedingRecord";
    public const string DeclaredBasis = "AsDeclaredPerAsTradedShareNotSplitAdjusted";
    public const string SuppliedEvidence = "VerifiedIssuerFactsNoRetainedHtml";
    public static readonly DateOnly From = new(2020, 8, 3), To = new(2020, 11, 13);
    // Capture of the verified issuer source evidence in this checkpoint, not a new HTTP retrieval.
    public static readonly DateOnly EvidenceDate = new(2026, 12, 16);
    public static readonly DateTimeOffset SplitEvidenceTime = new(2026, 12, 13, 12, 15, 0, TimeSpan.Zero);
    public static ImmutableArray<BacktestCashDividend> QualifiedEvents =>
    [
        new(new(2020, 7, 30), new(2020, 8, 7), new(2020, 8, 10), new(2020, 8, 13), .82m),
        new(new(2020, 10, 29), new(2020, 11, 6), new(2020, 11, 9), new(2020, 11, 12), .205m)
    ];

    public string EventChecksum => BacktestAaplSplitLineage.SnapshotHash(new
    {
        Version,
        Split.EventChecksum,
        Split.RightsUrl,
        JulySourceUrl,
        OctoberSourceUrl,
        CorroborationUrl,
        CashExDateMethodUrl,
        CashExDateMethod,
        AmountBasis,
        Currency,
        Events
    });

    internal void Validate(BacktestRunConfiguration c, IResearchBacktestStrategy strategy,
        IReadOnlyList<BacktestMarketBar> bars, bool hasFeatures, decimal? benchmark)
    {
        var sessions = Enumerable.Range(0, To.DayNumber - From.DayNumber + 1).Select(From.AddDays).Where(UsMarketCalendar.IsSession);
        if (Version != CurrentVersion || Split is null || !Split.HasExactFacts ||
            Split.EvidenceObservedAtUtc != SplitEvidenceTime || Split.EvidenceObservedAtUtc.Offset != TimeSpan.Zero ||
            EvidenceRetrievedOn != EvidenceDate || EvidenceBasis != SuppliedEvidence ||
            JulySourceUrl != JulyIssuerUrl || OctoberSourceUrl != OctoberIssuerUrl || CorroborationUrl != HistoryUrl ||
            CashExDateMethodUrl != MethodUrl || CashExDateMethod != Method || AmountBasis != DeclaredBasis || Currency != "USD" ||
            Events.IsDefaultOrEmpty || !Events.SequenceEqual(QualifiedEvents) ||
            c.AaplSplitLineage is not null || c.CashDividendLineage is not null || c.HistoricalLineage is not null ||
            c.ResearchDatasetLineage is not null || c.SessionCalendar is not null ||
            c.Universe.Count != 1 || c.Universe[0] != BacktestAaplSplitLineage.Instrument ||
            c.MarketRevisionIds.Count != 1 || c.MarketRevisionIds[0] != BacktestAaplSplitLineage.PriceRevision ||
            c.From != From || c.To != To || c.EvaluationContext != CurrentVersion || c.Seed != 0 ||
            c.InitialCapital != 100_000m || c.CostModel != BacktestCostModel.Conservative ||
            strategy is not BuyAndHoldResearchStrategy || c.FeatureRevisionId != "research-no-features-v1" || hasFeatures || benchmark is not null ||
            !bars.Select(x => x.SessionDate).SequenceEqual(sessions) ||
            bars.Any(x => x.InstrumentId.Value != BacktestAaplSplitLineage.Instrument || x.MarketRevisionId != BacktestAaplSplitLineage.PriceRevision ||
                x.Open is < 1m or > 1_000_000m || x.Close is < 1m or > 1_000_000m || x.Volume is null or < 0 ||
                x.KnowledgeTimeUtc != new DateTimeOffset(x.SessionDate.ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero)) ||
            Split.PriceSnapshotSha256 != BacktestAaplSplitLineage.SnapshotHash(bars))
            throw new ArgumentException("Invalid bounded AAPL combined corporate-action context.");
    }
}
