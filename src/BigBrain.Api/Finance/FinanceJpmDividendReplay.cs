using BigBrain.Modules.Finance;

namespace BigBrain.Api.Finance;

// One retrospective issuer event. Source bytes are verified without provider access or catalog promotion.
internal static class FinanceJpmDividendReplay
{
    internal const string Command = "finance-jpm-dividend-preview";
    internal const string ReplayCommand = "finance-jpm-dividend-replay";

    // Owner-supplied retrospective capture of the exact official board release.
    private static readonly DateTimeOffset EvidenceObserved =
        new DateTimeOffset(2026, 12, 16, 7, 47, 50, TimeSpan.Zero).AddTicks(5_276_070);

    internal static bool IsCommand(string[] args) =>
        args.Length > 0 && args[0] is Command or ReplayCommand;
    internal const string Contract = "jpm-20250703-issuer-cash-dividend-research-v1";
    internal const string Instrument = "US:XNYS:JPM";
    internal const string SourceHash = "ed45b541beba02b2bd51ef04afa697f5797d70af6aa2ce680433235560dd768e";
    internal const string PriceRevision = "alpaca-sip-history-c4fe78856371f83ef34b1c12266f756174086daf5f0f76c8da9716d34d8dbf18";
    internal const string SourceUrl = "https://www.jpmorganchase.com/ir/news/2025/jpmc-declares-common-stock-dividend-5-19";
    internal const string CorroborationUrl = "https://jpmorganchaseco.gcs-web.com/ir/shareholder-information/dividend-history?mobile=1";
    internal const string Evidence = "Official JPM board release and official IR dividend history corroborating explicit ex-date: " +
        CorroborationUrl + "; common-share USD 1.40, declared 2025-05-19, ex and record 2025-07-03, payable 2025-07-31; " +
        "exact local issuer file SHA-256 verified without retaining source bytes; evidence time is retrospective observation, not historical availability; " +
        "private candidate evaluation only; no complete corporate-action, total-return, prospective, adaptive or trading admission";
    internal static readonly DateOnly From = new(2025, 6, 30), To = new(2025, 8, 1);
    internal static readonly BacktestCashDividend Dividend = new(new(2025, 5, 19), new(2025, 7, 3),
        new(2025, 7, 3), new(2025, 7, 31), 1.40m);

    internal static readonly FinanceIssuerDividendReplay AcceptedJpm = new(
        "JPM", "Jpm", Command, ReplayCommand, Contract, Instrument, SourceHash, PriceRevision,
        SourceUrl, Evidence, From, To, Dividend, EvidenceObserved);

    internal static int Run(string[] args, IConfiguration configuration, TimeProvider clock, TextWriter output) =>
        AcceptedJpm.Run(args, configuration, clock, output);

    internal static void RequireApprovedSource(string path) => AcceptedJpm.RequireApprovedSource(path);

    internal static BacktestCashDividendLineage CreateLineage(IReadOnlyList<BacktestMarketBar> bars, DateTimeOffset observed) =>
        AcceptedJpm.CreateLineage(bars, observed);

    internal static BacktestResult Evaluate(FinanceResearchDatasetItem item,
        IReadOnlyList<BacktestMarketBar> bars, BacktestCashDividendLineage lineage) => AcceptedJpm.Evaluate(item, bars, lineage);

    internal static void RequirePriceIdentity(FinanceResearchDatasetItem item) => AcceptedJpm.RequirePriceIdentity(item);
}
