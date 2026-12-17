using BigBrain.Modules.Finance;

namespace BigBrain.Api.Finance;

// Fixed lineage scopes only. No caller-defined universe.
internal sealed record AlpacaHistoricalResearchScope(string Product, string Version, string OwnerEvidence,
    string PolicyId, InstrumentType Type, DateOnly Earliest, DateOnly Latest, DateOnly ReviewedOn)
{
    internal static readonly AlpacaHistoricalResearchScope Etf = new(
        AlpacaHistoricalResearchIntake.Product, AlpacaHistoricalResearchIntake.Version,
        AlpacaHistoricalResearchIntake.OwnerEvidence, "alpaca-private-historical-etf", InstrumentType.Etf,
        AlpacaHistoricalResearchIntake.Earliest, AlpacaHistoricalResearchIntake.Latest, new(2026, 12, 4));
    internal static readonly AlpacaHistoricalResearchScope Equity = new(
        "Basic-SIP-Historical-Equity-Raw-1Day-asof-2026-12-03-v1", "alpaca-historical-equity-v1",
        "OWNER-DATA-FOUNDATION-2026-12-10", "alpaca-private-historical-equity", InstrumentType.Equity,
        new(2016, 12, 20), new(2025, 8, 8), new(2026, 12, 10));

    internal static readonly AlpacaHistoricalResearchScope IndexProxy = new(
        "Basic-SIP-Historical-IndexProxy-Raw-1Day-asof-2026-12-03-v1", "alpaca-historical-index-proxy-v1",
        "DATA-FOUNDATION-2026-12-03-ALPACA-INDEX-PROXIES", "alpaca-private-historical-index-proxy", InstrumentType.Etf,
        new(2016, 1, 4), new(2026, 12, 14), new(2026, 12, 16));

    internal static readonly AlpacaHistoricalResearchScope AlphabetClassC = new(
        "Basic-SIP-Historical-Alphabet-Class-C-Raw-1Day-asof-2026-12-03-v1", "alpaca-historical-alphabet-class-c-v1",
        "DATA-FOUNDATION-2026-12-17-ALPHABET-CLASS-C", "alpaca-private-historical-alphabet-class-c", InstrumentType.Equity,
        new(2016, 12, 20), new(2026, 12, 16), new(2026, 12, 17));

    internal bool IsIndexProxy => this == IndexProxy;
    internal bool IsAlphabetClassC => this == AlphabetClassC;
    private bool UsesExtendedSessionCalendar => IsIndexProxy || IsAlphabetClassC;
    internal bool IsSession(DateOnly day) => UsesExtendedSessionCalendar
        ? EtfHistoricalReplayCalendar.IsSession(day) : UsMarketCalendar.IsSession(day);
    internal DateOnly RequestEnd(DateOnly to) => to == Latest && !UsesExtendedSessionCalendar
        ? new(2025, 8, 11) : to.AddDays(1);
    internal ProviderDataset Dataset => new(Product);
    internal DateTimeOffset AuthorizedAtUtc => new(ReviewedOn.ToDateTime(TimeOnly.MinValue), TimeSpan.Zero);
    internal static AlpacaHistoricalResearchScope ForSymbol(string symbol) => symbol switch
    {
        "SPY" or "QQQ" or "IWM" => Etf,
        "DIA" or "ONEQ" => IndexProxy,
        "GOOG" => AlphabetClassC,
        "AAPL" or "MSFT" or "JPM" or "JNJ" or "XOM" => Equity,
        _ => throw new InvalidDataException("Historical Alpaca symbol rejected.")
    };
    internal static string PinnedMic(string symbol) => symbol switch
    {
        "SPY" or "IWM" or "DIA" => "ARCX",
        "QQQ" or "AAPL" or "MSFT" or "ONEQ" or "GOOG" => "XNAS",
        "JPM" or "JNJ" or "XOM" => "XNYS",
        _ => throw new InvalidDataException("Historical Alpaca symbol rejected.")
    };

    internal static AlpacaHistoricalResearchScope ForMapping(ProviderInstrumentMapping mapping)
    {
        var scope = ForSymbol(mapping.ProviderReference);
        if (mapping.Provider != AlpacaHistoricalResearchIntake.Provider || mapping.ProviderDataset != scope.Dataset ||
            mapping.Mic != PinnedMic(mapping.ProviderReference) ||
            mapping.InstrumentId.Value != "US:" + mapping.Mic + ":" + mapping.ProviderReference)
            throw new InvalidDataException("Historical Alpaca scope rejected.");
        return scope;
    }

    internal IReadOnlyList<string> RawResearchRestrictions => IsIndexProxy
        ? ["corporateActions.unadjustedProxySplitsAndDistributions", "scope.rawPriceVolumeReferenceOnly"]
        : ["corporateActions.incompleteSplitsAndSpinoffs", "scope.rawPriceVolumeQualityOnly"];

    // Narrow this intake's per-purpose decisions; the generic policy and ETF decisions stay intact.
    internal ResearchDatasetEligibility RestrictEligibility(ResearchDatasetEligibility eligibility) => Type != InstrumentType.Equity && !IsIndexProxy
        ? eligibility
        : eligibility with
        {
            Capabilities = eligibility.Capabilities.Select(decision => decision.Purpose == ResearchDatasetPurpose.ExploratoryStatistics
                ? decision
                : new ResearchCapabilityDecision(decision.Purpose, ResearchEligibilityState.Ineligible,
                    RawResearchRestrictions)).ToArray()
        };
}
