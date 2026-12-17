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
        var scope = AlpacaHistoricalResearchScope.ForSymbol(symbol);
        var evidence = symbol switch
        {
            "GOOG" => "https://www.sec.gov/Archives/edgar/data/1652044/000165204426000018/goog-20251231.htm | https://www.sec.gov/Archives/edgar/data/1652044/000165204422000071/R18.htm; Alphabet Inc. Class C capital stock, CUSIP 02079K107",
            "DIA" => "https://www.ssga.com/se/en_gb/institutional/etfs/state-street-spdr-dow-jones-industrial-average-etf-trust-dia; ISIN US78467X1090; DJIA fund proxy",
            "ONEQ" => "https://www.sec.gov/Archives/edgar/data/205323/000020532326000016/filing10681.htm | https://www.sec.gov/Archives/edgar/data/205323/000003540226000574/xslFormN-CEN_X01/primary_doc.xml; Nasdaq Composite fund proxy",
            "SPY" => "https://www.sec.gov/Archives/edgar/data/884394/000095012309003326/y01192be485bpos.htm | https://www.ssga.com/us/en/institutional/capabilities/spdr-core-equity-etfs/spy-sp-500",
            "QQQ" => "https://www.sec.gov/Archives/edgar/data/1067839/000110465912078569/a12-27371_2497.htm | https://www.invesco.com/content/dam/invesco/hk/en/pdf/annual-report/Invesco_QQQ_AnnualReport.pdf",
            "IWM" => "https://www.sec.gov/Archives/edgar/data/1100663/000119312515292010/R163.htm | https://www.ishares.com/us/literature/summary-prospectus/sp-ishares-russell-2000-etf-3-31.pdf",
            "AAPL" => "https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm",
            "MSFT" => "https://www.sec.gov/Archives/edgar/data/789019/000095017025100235/msft-20250630.htm",
            "JPM" => "https://www.sec.gov/Archives/edgar/data/19617/000162828026008131/jpm-20251231.htm",
            "JNJ" => "https://www.sec.gov/Archives/edgar/data/200406/000020040626000016/jnj-20251228.htm",
            "XOM" => "https://www.sec.gov/Archives/edgar/data/34088/000003408826000045/xom-20251231.htm",
            _ => throw new InvalidDataException("Historical Alpaca symbol rejected.")
        };
        var entry = scope.IsIndexProxy || scope.IsAlphabetClassC ? null : EodhdCatalog.Watchlist.Single(x => x.Symbol == symbol);
        var mic = AlpacaHistoricalResearchScope.PinnedMic(symbol);
        if (entry is not null && (entry.Mic != mic || entry.InstrumentId != "US:" + mic + ":" + symbol))
            throw new InvalidDataException("Historical Alpaca catalog identity changed.");
        // Existing canonical identity, issuer listing evidence and owner-supplied exact-asof response.
        // MIC identifies the primary listing; SIP bars consolidate trades across venues.
        var venue = new MarketVenue(mic, scope.Type == InstrumentType.Etf
            ? symbol is "QQQ" or "ONEQ" ? "Nasdaq Global Market" : "NYSE Arca"
            : mic == "XNAS" ? "Nasdaq Global Select Market" : "New York Stock Exchange");
        var instrument = new CanonicalInstrument(new(entry?.InstrumentId ?? "US:" + mic + ":" + symbol), scope.Type,
            entry?.Name ?? (symbol switch
            {
                "GOOG" => "Alphabet Inc. Class C capital stock",
                "DIA" => "SPDR Dow Jones Industrial Average ETF Trust",
                "ONEQ" => "Fidelity Nasdaq Composite Index ETF",
                _ => throw new InvalidDataException("Historical Alpaca identity rejected.")
            }),
            new("USD"), venue, mic, InstrumentLifecycle.Active,
            scope.Earliest, scope.Latest);
        var mapping = new ProviderInstrumentMapping(instrument.Id, AlpacaHistoricalResearchIntake.Provider,
            scope.Dataset, symbol, venue, mic, instrument.ValidFrom, instrument.ValidTo,
            new(scope.OwnerEvidence + "; issuer listing evidence: " + evidence +
                (scope.IsIndexProxy
                    ? "; owner-supplied verified 2026-12-16 Basic SIP/raw 1Day probe: 2753 same unique sessions per symbol, 2016-01-04 through 2026-12-14; asof=2026-12-03; fund prices, not index levels"
                    : scope.IsAlphabetClassC
                    ? "; verified 2026-12-17 Basic SIP raw 1Day response asof=2026-12-03: 2511 matched sessions 2016-12-20 through 2026-12-16, separate from WIKI Class C"
                    : scope.Type == InstrumentType.Etf
                    ? "; owner-supplied Alpaca asof=2026-12-03 response: 2414 unique dates per exact symbol; bounded ETF identity, not trade venue"
                    : "; existing WIKI/EODHD canonical identity; owner-supplied 2026-12-10 Alpaca asof=2026-12-03 response: 2170 unique dates per exact symbol, 2016-12-20 through 2025-08-08; bounded equity identity, not trade venue")));
        return (new([instrument], [mapping]), mapping);
    }

    internal static MarketDataEntitlementPolicy Policy(string symbol = "SPY")
    {
        var scope = AlpacaHistoricalResearchScope.ForSymbol(symbol);
        var reviewed = scope.AuthorizedAtUtc;
        return new(new(scope.PolicyId), new("1"), AlpacaHistoricalResearchIntake.Provider,
            scope.Dataset, new(scope.OwnerEvidence), reviewed, reviewed, null,
            new Dictionary<MarketDataUse, EntitlementDecision>
            {
                [MarketDataUse.HistoricalAnalysis] = EntitlementDecision.Allowed,
                [MarketDataUse.Backtest] = EntitlementDecision.Allowed,
                [MarketDataUse.DerivedMetrics] = EntitlementDecision.Allowed,
                [MarketDataUse.LongTermStorage] = EntitlementDecision.Allowed
            }, EntitlementDecision.Allowed, EntitlementDecision.Allowed, RetentionClassification.LongTerm, DeletionRequirement.None,
            evidenceClass: EntitlementEvidenceClass.OwnerAcceptedPersonalResearch,
            ownerAcceptanceVersion: scope.OwnerEvidence,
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
            var scope = AlpacaHistoricalResearchScope.ForMapping(mapping);
            var policy = Policy(args[1]);
            var credentials = AlpacaDailyObservationOptions.FromConfiguration(configuration);
            if (!AlpacaDailyMarketObservations.ValidCredential(credentials.ApiKey) ||
                !AlpacaDailyMarketObservations.ValidCredential(credentials.ApiSecret) ||
                clock.GetUtcNow() < policy.ValidFromUtc) throw new InvalidOperationException();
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
            claim.Write(JsonSerializer.SerializeToUtf8Bytes(new { scope.Product, mapping.ProviderReference }));
            claim.Flush(true);
            var receipt = await source.AcquireOnceAsync(catalog, mapping, scope.Earliest,
                scope.Latest, policy, token).ConfigureAwait(false);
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
