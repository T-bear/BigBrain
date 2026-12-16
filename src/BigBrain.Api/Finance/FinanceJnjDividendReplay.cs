using BigBrain.Modules.Finance;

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

    internal static readonly FinanceIssuerDividendReplay AcceptedJnj = new(
        "JNJ", "Jnj", Command, ReplayCommand, Contract, Instrument, SourceHash, PriceRevision,
        SourceUrl, Evidence, From, To, Dividend, EvidenceObserved);

    internal static int Run(string[] args, IConfiguration configuration, TimeProvider clock, TextWriter output) =>
        AcceptedJnj.Run(args, configuration, clock, output);

    internal static void RequireApprovedSource(string path) => AcceptedJnj.RequireApprovedSource(path);

    internal static BacktestCashDividendLineage CreateLineage(IReadOnlyList<BacktestMarketBar> bars, DateTimeOffset observed) =>
        AcceptedJnj.CreateLineage(bars, observed);

    internal static BacktestResult Evaluate(FinanceResearchDatasetItem item,
        IReadOnlyList<BacktestMarketBar> bars, BacktestCashDividendLineage lineage) => AcceptedJnj.Evaluate(item, bars, lineage);

    internal static void RequirePriceIdentity(FinanceResearchDatasetItem item) => AcceptedJnj.RequirePriceIdentity(item);
}
