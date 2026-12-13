namespace BigBrain.Modules.Finance;

// Scoped replay amendment. Never rewrite the calendar used by existing result identities.
public static class EtfHistoricalReplayCalendar
{
    public const string Contract = "alpaca-etf-model-free-backtest-v1";
    public const string Version = "us-equities-ny-v1-etf-20250109-closure-v1";
    public static bool IsSession(DateOnly day) =>
        day != new DateOnly(2025, 1, 9) && UsMarketCalendar.IsSession(day);
}
