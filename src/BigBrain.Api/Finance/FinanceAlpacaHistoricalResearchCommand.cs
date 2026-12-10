using System.Text.Json;
using BigBrain.Modules.Finance;

namespace BigBrain.Api.Finance;

// Explicit maintenance composition; never registered as a worker or HTTP capability.
internal static class FinanceAlpacaHistoricalResearchCommand
{
    internal const string Name = "finance-alpaca-historical-import";
    internal const string EnableKey = "Finance:AlpacaHistoricalResearch:Enabled";
    internal static bool IsCommand(string[] args) => args.Length > 0 && args[0].StartsWith("finance-alpaca-historical-", StringComparison.Ordinal);

    internal static (InstrumentMappingCatalog Catalog, ProviderInstrumentMapping Mapping) Identity(string symbol)
    {
        var evidence = symbol switch
        {
            "SPY" => "https://www.sec.gov/Archives/edgar/data/884394/000095012309003326/y01192be485bpos.htm | https://www.ssga.com/us/en/institutional/capabilities/spdr-core-equity-etfs/spy-sp-500",
            "QQQ" => "https://www.sec.gov/Archives/edgar/data/1067839/000110465912078569/a12-27371_2497.htm | https://www.invesco.com/content/dam/invesco/hk/en/pdf/annual-report/Invesco_QQQ_AnnualReport.pdf",
            "IWM" => "https://www.sec.gov/Archives/edgar/data/1100663/000119312515292010/R163.htm | https://www.ishares.com/us/literature/summary-prospectus/sp-ishares-russell-2000-etf-3-31.pdf",
            _ => throw new InvalidDataException("Historical Alpaca symbol rejected.")
        };
        var entry = EodhdCatalog.Watchlist.Single(x => x.Symbol == symbol);
        var mic = symbol == "QQQ" ? "XNAS" : "ARCX";
        if (entry.Mic != mic || entry.InstrumentId != "US:" + mic + ":" + symbol)
            throw new InvalidDataException("Historical Alpaca catalog identity changed.");
        // Issuer-filed listing history plus owner-supplied successful exact-asof provider response.
        // MIC identifies the primary listing; SIP bars consolidate trades across venues.
        var venue = new MarketVenue(mic, symbol == "QQQ" ? "Nasdaq Global Market" : "NYSE Arca");
        var instrument = new CanonicalInstrument(new(entry.InstrumentId), InstrumentType.Etf, entry.Name,
            new("USD"), venue, mic, InstrumentLifecycle.Active,
            AlpacaHistoricalResearchIntake.Earliest, AlpacaHistoricalResearchIntake.Latest);
        var mapping = new ProviderInstrumentMapping(instrument.Id, AlpacaHistoricalResearchIntake.Provider,
            AlpacaHistoricalResearchIntake.Dataset, symbol, venue, mic, instrument.ValidFrom, instrument.ValidTo,
            new("OWNER-DATA-FOUNDATION-2026-12-04; issuer listing evidence: " + evidence +
                "; owner-supplied Alpaca asof=2026-12-03 response: 2414 unique dates per exact symbol; bounded ETF identity, not trade venue"));
        return (new([instrument], [mapping]), mapping);
    }

    internal static MarketDataEntitlementPolicy Policy()
    {
        var reviewed = new DateTimeOffset(2026, 12, 4, 0, 0, 0, TimeSpan.Zero);
        return new(new("alpaca-private-historical-etf"), new("1"), AlpacaHistoricalResearchIntake.Provider,
            AlpacaHistoricalResearchIntake.Dataset, new(AlpacaHistoricalResearchIntake.OwnerEvidence), reviewed, reviewed, null,
            new Dictionary<MarketDataUse, EntitlementDecision>
            {
                [MarketDataUse.HistoricalAnalysis] = EntitlementDecision.Allowed,
                [MarketDataUse.Backtest] = EntitlementDecision.Allowed,
                [MarketDataUse.DerivedMetrics] = EntitlementDecision.Allowed,
                [MarketDataUse.LongTermStorage] = EntitlementDecision.Allowed
            }, EntitlementDecision.Allowed, EntitlementDecision.Allowed, RetentionClassification.LongTerm, DeletionRequirement.None,
            evidenceClass: EntitlementEvidenceClass.OwnerAcceptedPersonalResearch,
            ownerAcceptanceVersion: AlpacaHistoricalResearchIntake.OwnerEvidence,
            rationale: "Owner-supplied signed-in Work support findings: 2026-09-06 historical SIP same as IEX; 2026-09-09 private processing and retention. Private personal Basic SIP, zero cost, Nasdaq conditions, no redistribution or commercial use.");
    }

    internal static async Task<int> RunAsync(string[] args, IConfiguration configuration, TimeProvider clock,
        TextWriter output, CancellationToken token, HttpMessageHandler? fixtureTransport = null)
    {
        try
        {
            token.ThrowIfCancellationRequested();
            if (args.Length != 3 || args[0] != Name || args[2] != "--acquire" || !configuration.GetValue<bool>(EnableKey))
                throw new InvalidOperationException();
            var (catalog, mapping) = Identity(args[1]);
            var credentials = AlpacaDailyObservationOptions.FromConfiguration(configuration);
            if (!AlpacaDailyMarketObservations.ValidCredential(credentials.ApiKey) ||
                !AlpacaDailyMarketObservations.ValidCredential(credentials.ApiSecret) ||
                clock.GetUtcNow() < Policy().ValidFromUtc) throw new InvalidOperationException();
            using var source = new AlpacaHistoricalResearchIntake(credentials, clock, true, fixtureTransport);
            var market = configuration.GetSection(EodhdFinanceOptions.Section).Get<EodhdFinanceOptions>() ?? new();
            var options = configuration.GetSection(FinanceDatasetOptions.Section).Get<FinanceDatasetOptions>() ?? new();
            var store = FinanceDatasetIntakeStore.OpenInitializedForHistoricalImport(market, options);
            // Fixed scope, one permanent claim per symbol beside the existing Finance DB. CreateNew is
            // exclusive across processes. Even an empty/interrupted claim prohibits reacquisition.
            // Never delete or renew it automatically, including after a failed provider request.
            var database = Path.GetFullPath(market.DatabasePath);
            using var claim = new FileStream(database + ".alpaca-history-v1-" + mapping.ProviderReference + ".claim",
                FileMode.CreateNew, FileAccess.Write, FileShare.None);
            claim.Write(JsonSerializer.SerializeToUtf8Bytes(new { AlpacaHistoricalResearchIntake.Product, mapping.ProviderReference }));
            claim.Flush(true);
            var receipt = await source.AcquireOnceAsync(catalog, mapping, AlpacaHistoricalResearchIntake.Earliest,
                AlpacaHistoricalResearchIntake.Latest, Policy(), token).ConfigureAwait(false);
            var stored = store.StoreAlpacaHistoricalResearch(receipt);
            output.WriteLine(JsonSerializer.Serialize(new { stored.ObservationCount, stored.MissingSessions, stored.ArtifactSha256 }));
            return 0;
        }
        catch (Exception)
        {
            output.WriteLine("AlpacaHistoricalImportRejectedOrUncertain; no automatic retry; inspect retained research receipt and claim.");
            return 1;
        }
    }
}
