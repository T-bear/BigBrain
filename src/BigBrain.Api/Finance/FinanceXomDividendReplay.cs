using BigBrain.Modules.Finance;

namespace BigBrain.Api.Finance;

internal static class FinanceXomDividendReplay
{
    internal const string Command = "finance-xom-dividend-preview";
    internal const string ReplayCommand = "finance-xom-dividend-replay";

    private const string SourceUrl = "https://investor.exxonmobil.com/sec-filings/all-sec-filings/content/0000034088-25-000022/livef8k1q25991.htm";
    private const string ExchangeRuleUrl = "https://www.nyse.com/publicdocs/nyse/markets/nyse/rule-filings/sec-approvals/2024/%28SR-NYSE-2024-19%29_34-99871.pdf";
    private const string DateCrossCheckUrl = "https://chartexchange.com/symbol/nyse-xom/historical/dividends/";
    private const string Evidence = "Official Exxon Mobil 8-K Exhibit 99.1; NYSE Rule 235 T+1 normal distribution rule " +
        ExchangeRuleUrl + "; published XOM ex-date cross-check " + DateCrossCheckUrl +
        "; common-share USD 0.99, announced 2025-05-02, ex and record 2025-05-15, payable 2025-06-10; " +
        "exact local issuer file SHA-256 verified without retaining source bytes; evidence time is retrospective observation, not historical availability; " +
        "private candidate evaluation only; no complete corporate-action, total-return, prospective, adaptive or trading admission";

    internal static readonly FinanceIssuerDividendReplay AcceptedXom = new(
        "XOM", "Xom", Command, ReplayCommand, "xom-20250515-issuer-cash-dividend-research-v1", "US:XNYS:XOM",
        "dae84587a9c5e7486e0346d4f961e0d354a418a528ede04bb7566c682a40769a",
        "alpaca-sip-history-4de643e8dc23a978531c8d0383ce22d02076165bbbeb2669da91c55032a8195d",
        SourceUrl, Evidence, new(2025, 5, 12), new(2025, 6, 11),
        new BacktestCashDividend(new(2025, 5, 2), new(2025, 5, 15), new(2025, 5, 15), new(2025, 6, 10), 0.99m),
        new DateTimeOffset(2026, 12, 16, 7, 57, 2, TimeSpan.Zero).AddTicks(6_207_160));
}
