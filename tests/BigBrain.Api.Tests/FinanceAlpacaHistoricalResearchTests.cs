using System.Net;
using System.Text;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;

namespace BigBrain.Api.Tests;

public sealed class FinanceAlpacaHistoricalResearchTests
{
    private static readonly DateTimeOffset Retrieved = new(2026, 12, 4, 12, 0, 0, TimeSpan.Zero);
    private static readonly DateOnly From = new(2024, 3, 8), To = new(2024, 3, 11);
    private static readonly MarketVenue Venue = new("ARCX", "NYSE Arca");
    private static ProviderInstrumentMapping Mapping(string symbol = "SPY", string product = AlpacaHistoricalResearchIntake.Product) =>
        new(new("US:ARCX:" + symbol), new("Alpaca"), new(product), symbol, Venue, "ARCX", new(2016, 1, 4), new(2025, 8, 8), new("fixture:ETF-mapping"));
    private static InstrumentMappingCatalog Catalog(ProviderInstrumentMapping mapping, InstrumentType type = InstrumentType.Etf) =>
        new([new(mapping.InstrumentId, type, "Fixture ETF", new("USD"), mapping.Venue, mapping.Mic,
            InstrumentLifecycle.Active, mapping.ValidFrom, mapping.ValidTo)], [mapping]);
    private static MarketDataEntitlementPolicy Policy(string product = AlpacaHistoricalResearchIntake.Product) =>
        new(new("alpaca-private-historical"), new("1"), new("Alpaca"), new(product), new("fixture:owner-data-foundation"),
            Retrieved.AddHours(-1), Retrieved.AddHours(-1), Retrieved.AddDays(1),
            new Dictionary<MarketDataUse, EntitlementDecision>
            {
                [MarketDataUse.HistoricalAnalysis] = EntitlementDecision.Allowed,
                [MarketDataUse.Backtest] = EntitlementDecision.Allowed,
                [MarketDataUse.DerivedMetrics] = EntitlementDecision.Allowed,
                [MarketDataUse.LongTermStorage] = EntitlementDecision.Allowed
            }, EntitlementDecision.Allowed, EntitlementDecision.Allowed, RetentionClassification.LongTerm, DeletionRequirement.None);
    private static string Bar(string time = "2024-03-08T05:00:00Z", decimal close = 101) =>
        JsonSerializer.Serialize(new { t = time, o = 100, h = 102, l = 99, c = close, v = 1000 });
    private static string Page(string bars, string? next = null) =>
        "{\"symbol\":\"SPY\",\"bars\":[" + bars + "],\"next_page_token\":" + JsonSerializer.Serialize(next) + "}";
    private static AlpacaHistoricalResearchIntake Source(Transport transport, bool enabled = true, TimeProvider? clock = null) =>
        new(new() { ApiKey = "fixtureKey", ApiSecret = "fixtureSecret" }, clock ?? new Clock(), enabled, transport);

    [Theory]
    [InlineData("SPY", "defd2082043e522beebdc59511bcfbab1cba8a81b01fae0cb9241b962ec4db26")]
    [InlineData("QQQ", "e749be65d308fe60a3c8cdc397e1d5e37bb78b8092ea3e7be585cf48cce79ce0")]
    [InlineData("IWM", "f31f43d5f0f20864bac104845d6b6db85390f30b7c682ffcece9fa8bcf530088")]
    public async Task AcceptedEtfArtifactIdentityIsStable(string symbol, string expectedHash)
    {
        var (catalog, mapping) = FinanceAlpacaHistoricalResearchCommand.Identity(symbol);
        using var transport = new Transport(Page(Bar()).Replace("SPY", symbol, StringComparison.Ordinal));
        using var source = Source(transport);
        var receipt = await source.AcquireOnceAsync(catalog, mapping, AlpacaHistoricalResearchIntake.Earliest,
            AlpacaHistoricalResearchIntake.Latest, FinanceAlpacaHistoricalResearchCommand.Policy(), TestContext.Current.CancellationToken);
        Assert.Equal(expectedHash, receipt.ArtifactSha256);
        Assert.Equal("alpaca-sip-history-" + expectedHash, receipt.Request.DestinationRevision.Id.Value);
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        var stored = fixture.Store.StoreAlpacaHistoricalResearch(receipt);
        Assert.Equal("ETF", stored.InstrumentType);
        Assert.Equal(AlpacaHistoricalResearchIntake.OwnerEvidence, stored.OwnerDecisionEvidence);
        Assert.All(stored.Capabilities, decision => Assert.Equal(
            decision.Purpose == ResearchDatasetPurpose.LongHorizonPerformance
                ? ResearchEligibilityState.Ineligible : ResearchEligibilityState.EligibleWithLimitations, decision.State));
        Assert.Equal(ResearchEligibilityState.EligibleWithLimitations,
            fixture.Store.EnsureExistingCandidateResearchEligibility(stored.CandidateId).State);
    }

    [Fact]
    public async Task NativeEtfBacktestChecksumRemainsStable()
    {
        using var transport = new Transport(Page(Bar(), "a+/="), Page(Bar("2024-03-11T04:00:00Z")));
        using var source = Source(transport);
        var mapping = Mapping();
        var receipt = await source.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy(), TestContext.Current.CancellationToken);
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        var item = fixture.Store.StoreAlpacaHistoricalResearch(receipt);
        var result = fixture.Store.RunBoundedResearchBacktest(item.RevisionId);
        Assert.Equal("sha256:ab980276e545f148bd151bdd178053ea44ae8c57343f4a4a549421b79c09ecfb", result.Checksum);
    }

    [Fact]
    public async Task PaginationPreservesRawSourceInstantsAndHistoricalKnowledgeAndPersistsResearchOnly()
    {
        using var transport = new Transport(Page(Bar(), "a+/="), Page(Bar("2024-03-11T04:00:00Z")));
        using var source = Source(transport);
        var mapping = Mapping();
        var receipt = await source.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy(), TestContext.Current.CancellationToken);
        Assert.Equal(2, transport.Calls);
        Assert.Contains("feed=sip&adjustment=raw&asof=2026-12-03", transport.Urls[0]);
        Assert.Contains("page_token=a%2B%2F%3D", transport.Urls[1]);
        Assert.All(transport.Urls, url => Assert.DoesNotContain("fixtureKey", url));
        Assert.Equal(2, receipt.Normalized.Bars.Length);
        Assert.All(receipt.Normalized.Bars, bar =>
        {
            Assert.Equal(PriceAdjustment.Raw, bar.Adjustment);
            Assert.Equal(Retrieved, bar.Provenance.RetrievedAtUtc);
            Assert.Equal(AlpacaHistoricalResearchIntake.Dataset, bar.Provenance.ProviderDataset);
        });
        Assert.Equal(5, receipt.Rows[0].SourceTimestampUtc.Hour);
        Assert.Equal(4, receipt.Rows[1].SourceTimestampUtc.Hour);
        Assert.Empty(receipt.Normalized.CorporateActions);
        using var artifact = JsonDocument.Parse(receipt.Artifact.ToArray());
        Assert.Equal("DeterministicFixture", artifact.RootElement.GetProperty("Origin").GetString());
        Assert.DoesNotContain("fixtureSecret", Encoding.UTF8.GetString(receipt.Artifact.ToArray()));
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        var stored = fixture.Store.StoreAlpacaHistoricalResearch(receipt);
        Assert.False(stored.CanonicalPromoted);
        Assert.Equal("Raw", stored.PriceBasisClaim);
        Assert.Equal(AlpacaHistoricalResearchIntake.OwnerEvidence, stored.OwnerDecisionEvidence);
        Assert.Equal("PROVIDER_REQUEST_ADJUSTMENT_RAW", stored.PriceBasisEvidence);
        Assert.Equal(ResearchEligibilityState.Ineligible, stored.Capabilities.Single(x => x.Purpose == ResearchDatasetPurpose.LongHorizonPerformance).State);
        Assert.Contains("HistoricalRetrievalNotProspectiveOrPointInTime", stored.Limitations);
        var reopened = new FinanceDatasetIntakeStore(fixture.Market, fixture.Options);
        Assert.Equal(stored.RevisionId, reopened.StoreAlpacaHistoricalResearch(receipt).RevisionId);
        Assert.Single(reopened.ResearchCatalog().Datasets);
        Assert.Null(Assert.Single(reopened.Catalog().Datasets).CanonicalRevisionId);
    }

    [Fact]
    public async Task ChangedPayloadCreatesSeparateRevisionAndMissingSessionsAreNeverFilled()
    {
        var mapping = Mapping();
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        var revisions = new List<string>();
        foreach (var close in new[] { 100m, 101m })
        {
            using var transport = new Transport(Page(Bar(close: close)));
            using var source = Source(transport);
            var receipt = await source.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy(), TestContext.Current.CancellationToken);
            Assert.All(receipt.Normalized.Revision!.Members, member => Assert.Equal(Retrieved, member.AvailableAtUtc));
            var stored = fixture.Store.StoreAlpacaHistoricalResearch(receipt);
            Assert.Equal(1, stored.ObservationCount);
            Assert.Equal(1, stored.MissingSessions);
            Assert.Contains("MissingSessionsNotFilled", stored.Limitations);
            revisions.Add(stored.RevisionId);
        }
        Assert.NotEqual(revisions[0], revisions[1]);
        Assert.Equal(2, fixture.Store.ResearchCatalog().Datasets.Count);
    }

    [Theory]
    [InlineData("QQQ", "XNAS")]
    [InlineData("IWM", "ARCX")]
    public async Task OtherAuthorizedEtfsRemainSeparateProviderMappings(string symbol, string mic)
    {
        var venue = new MarketVenue(mic, mic);
        var mapping = new ProviderInstrumentMapping(new("US:" + mic + ":" + symbol), new("Alpaca"),
            AlpacaHistoricalResearchIntake.Dataset, symbol, venue, mic, From, To, new("fixture:ETF-mapping"));
        using var transport = new Transport(Page(Bar()).Replace("SPY", symbol, StringComparison.Ordinal));
        using var source = Source(transport);
        var receipt = await source.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy(), TestContext.Current.CancellationToken);
        Assert.Equal(mapping.InstrumentId, Assert.Single(receipt.Normalized.Bars).InstrumentId);
        Assert.Contains("/" + symbol + "/bars?", Assert.Single(transport.Urls));
    }

    [Fact]
    public async Task DisabledInvalidIdentityRangeAndWrongProductRightsFailBeforeTransport()
    {
        using var transport = new Transport(Page(Bar()));
        var mapping = Mapping();
        using (var disabled = Source(transport, false))
            await Assert.ThrowsAsync<InvalidOperationException>(() => disabled.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy(), TestContext.Current.CancellationToken));
        using var source = Source(transport);
        await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(Catalog(mapping, InstrumentType.Equity), mapping, From, To, Policy(), TestContext.Current.CancellationToken));
        await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(Catalog(mapping), mapping, From, new(2025, 8, 11), Policy(), TestContext.Current.CancellationToken));
        await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy("IEX"), TestContext.Current.CancellationToken));
        var other = Mapping("AAPL");
        await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(Catalog(other), other, From, To, Policy(), TestContext.Current.CancellationToken));
        Assert.Equal(0, transport.Calls);
    }

    [Theory]
    [InlineData("2024-03-09T05:00:00Z", 101)] // weekend
    [InlineData("2024-03-11T05:00:00Z", 101)] // wrong DST midnight
    [InlineData("2024-03-08T00:00:00Z", 101)] // UTC midnight is not a daily source instant
    [InlineData("2024-03-07T05:00:00Z", 101)] // outside requested range
    [InlineData("2024-03-08T05:00:00Z", 103)] // OHLC violation
    public async Task InvalidSourceBarsFailClosed(string time, int close)
    {
        using var transport = new Transport(Page(Bar(time, close)));
        using var source = Source(transport); var mapping = Mapping();
        await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy(), TestContext.Current.CancellationToken));
    }

    [Fact]
    public async Task DuplicateAcrossPagesAndRepeatedCursorNeverReturnPartialReceipt()
    {
        foreach (var duplicate in new[] { true, false })
        {
            using var transport = new Transport(Page(Bar(), "same"), Page(duplicate ? Bar() : Bar("2024-03-11T04:00:00Z"), duplicate ? null : "same"));
            using var source = Source(transport); var mapping = Mapping();
            await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy(), TestContext.Current.CancellationToken));
            Assert.Equal(2, transport.Calls);
        }
    }

    [Theory]
    [InlineData("{\"symbol\":\"QQQ\",\"bars\":[],\"next_page_token\":null}")]
    [InlineData("{\"symbol\":\"SPY\",\"symbol\":\"SPY\",\"bars\":[],\"next_page_token\":null}")]
    [InlineData("{\"symbol\":\"SPY\",\"bars\":[]}")]
    [InlineData("{\"symbol\":\"SPY\",\"bars\":[],\"next_page_token\":null}")]
    public async Task MalformedOrEmptyResponseRejected(string payload)
    {
        using var transport = new Transport(payload); using var source = Source(transport); var mapping = Mapping();
        await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy(), TestContext.Current.CancellationToken));
    }

    [Fact]
    public async Task RequestFailureHasNoRetryAndDoesNotLeakTransportDetails()
    {
        using var transport = new Transport(Page(Bar())) { Status = HttpStatusCode.TooManyRequests };
        using var source = Source(transport); var mapping = Mapping();
        var error = await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy(), TestContext.Current.CancellationToken));
        Assert.Equal(1, transport.Calls);
        Assert.DoesNotContain("fixtureSecret", error.ToString());
    }

    [Fact]
    public async Task PageLimitSizeLimitCancellationAndRegressingClockReject()
    {
        var mapping = Mapping();
        using (var transport = new Transport(Enumerable.Range(0, 8).Select(i => Page("", "p" + i)).ToArray()))
        using (var source = Source(transport))
        {
            await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy(), TestContext.Current.CancellationToken));
            Assert.Equal(8, transport.Calls);
        }
        using (var transport = new Transport(new string(' ', AlpacaHistoricalResearchIntake.MaximumPageBytes + 1)))
        using (var source = Source(transport))
            await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy(), TestContext.Current.CancellationToken));
        using (var transport = new Transport(Page(Bar())))
        using (var source = Source(transport, clock: new RegressingClock()))
            await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy(), TestContext.Current.CancellationToken));
        using (var transport = new Transport(Page(Bar())))
        using (var source = Source(transport))
        {
            await Assert.ThrowsAnyAsync<OperationCanceledException>(() => source.AcquireOnceAsync(Catalog(mapping), mapping, From, To, Policy(), new(true)));
            Assert.Equal(0, transport.Calls);
        }
    }

    [Theory]
    [InlineData("AAPL", "XNAS", "aapl-20250927.htm")]
    [InlineData("MSFT", "XNAS", "msft-20250630.htm")]
    [InlineData("JPM", "XNYS", "jpm-20251231.htm")]
    [InlineData("JNJ", "XNYS", "jnj-20251228.htm")]
    [InlineData("XOM", "XNYS", "xom-20251231.htm")]
    public async Task EquitiesPreserveIdentityRawPricesAndRestrictedPurposeDecisions(string symbol, string mic, string issuer)
    {
        var scope = AlpacaHistoricalResearchScope.Equity;
        var (catalog, mapping) = FinanceAlpacaHistoricalResearchCommand.Identity(symbol);
        var instrument = catalog.Resolve(mapping.Provider, mapping.ProviderDataset, symbol, mic, scope.Earliest).Instrument;
        Assert.Equal(EodhdCatalog.Watchlist.Single(x => x.Symbol == symbol).InstrumentId, instrument.Id.Value);
        Assert.Equal("US:" + mic + ":" + symbol, instrument.Id.Value);
        Assert.Equal(InstrumentType.Equity, instrument.Type);
        Assert.Equal(scope.Earliest, instrument.ValidFrom); Assert.Equal(scope.Latest, instrument.ValidTo);
        Assert.Contains(issuer, mapping.Evidence.Value);
        // A synthetic split-like discontinuity must remain raw, not be repaired or admitted to returns research.
        var payload = Page(Bar("2016-12-20T05:00:00Z") + "," +
            "{\"t\":\"2020-08-28T04:00:00Z\",\"o\":500,\"h\":504,\"l\":498,\"c\":502,\"v\":1000}," +
            "{\"t\":\"2020-08-31T04:00:00Z\",\"o\":125,\"h\":126,\"l\":124,\"c\":125.5,\"v\":4000}," +
            Bar("2025-08-08T04:00:00Z")).Replace("SPY", symbol, StringComparison.Ordinal);
        using var transport = new Transport(payload); using var source = Source(transport, clock: new EquityClock());
        var receipt = await source.AcquireOnceAsync(catalog, mapping, scope.Earliest, scope.Latest,
            FinanceAlpacaHistoricalResearchCommand.Policy(symbol), TestContext.Current.CancellationToken);
        var url = Assert.Single(transport.Urls);
        Assert.Contains("start=2016-12-20T00%3A00%3A00Z", url);
        Assert.Contains("end=2025-08-11T00%3A00%3A00Z", url);
        Assert.Equal(502m, receipt.Rows[1].Close); Assert.Equal(125.5m, receipt.Rows[2].Close);
        Assert.Equal(1000, receipt.Rows[1].Volume); Assert.Equal(4000, receipt.Rows[2].Volume);
        Assert.All(receipt.Normalized.Bars, bar =>
        {
            Assert.Equal(PriceAdjustment.Raw, bar.Adjustment);
            Assert.Equal(scope.Dataset, bar.Provenance.ProviderDataset);
            Assert.Equal(instrument.Id, bar.InstrumentId);
            Assert.Equal(new EquityClock().GetUtcNow(), bar.Provenance.RetrievedAtUtc);
        });
        Assert.Empty(receipt.Normalized.CorporateActions);
        using var artifact = JsonDocument.Parse(receipt.Artifact.ToArray());
        Assert.Equal(scope.Product, artifact.RootElement.GetProperty("Product").GetString());
        Assert.Equal(scope.Version, artifact.RootElement.GetProperty("Version").GetString());
        Assert.Equal(scope.OwnerEvidence, artifact.RootElement.GetProperty("OwnerEvidence").GetString());
        Assert.Equal(payload, Encoding.UTF8.GetString(Convert.FromBase64String(artifact.RootElement.GetProperty("Pages")[0].GetProperty("PayloadBase64").GetString()!)));
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        var stored = fixture.Store.StoreAlpacaHistoricalResearch(receipt);
        Assert.Equal("Equity", stored.InstrumentType); Assert.Equal(mic, stored.VenueClaim);
        Assert.Equal(scope.Product + ":" + instrument.Id.Value, stored.DatasetId);
        Assert.Equal(scope.OwnerEvidence, stored.OwnerDecisionEvidence);
        Assert.Equal("Raw", stored.PriceBasisClaim); Assert.Equal("UNKNOWN", stored.CorporateActionEvidence);
        Assert.Equal(1, fixture.Count("research_dataset_observations", "session_date='2020-08-28' AND open='500' AND high='504' AND low='498' AND close='502' AND volume=1000"));
        Assert.Equal(1, fixture.Count("research_dataset_observations", "session_date='2020-08-31' AND open='125' AND high='126' AND low='124' AND close='125.5' AND volume=4000"));
        Assert.Equal("2016-12-20", stored.CoverageFrom); Assert.Equal("2025-08-08", stored.CoverageTo);
        Assert.Contains("ExploratoryRawPriceVolumeQualityOnly", stored.Limitations);
        Assert.Contains("NoAdaptiveLedgerAdmission", stored.Limitations);
        Assert.False(stored.CanonicalPromoted);
        Assert.Equal(Enum.GetValues<ResearchDatasetPurpose>().Length, stored.Capabilities.Count);
        Assert.All(stored.Capabilities, decision => Assert.Equal(
            decision.Purpose == ResearchDatasetPurpose.ExploratoryStatistics
                ? ResearchEligibilityState.EligibleWithLimitations : ResearchEligibilityState.Ineligible, decision.State));
        Assert.All(stored.Capabilities.Where(x => x.State == ResearchEligibilityState.Ineligible),
            decision => Assert.Contains("corporateActions.incompleteSplitsAndSpinoffs", decision.ReasonCodes));
        var reopened = FinanceDatasetIntakeStore.OpenInitializedForHistoricalImport(fixture.Market, fixture.Options);
        Assert.Equal(stored.RevisionId, reopened.StoreAlpacaHistoricalResearch(receipt).RevisionId);
        Assert.Equal(JsonSerializer.Serialize(stored.Capabilities), JsonSerializer.Serialize(Assert.Single(reopened.ResearchCatalog().Datasets).Capabilities));
        Assert.Equal(ResearchEligibilityState.Ineligible, reopened.EnsureExistingCandidateResearchEligibility(stored.CandidateId).State);
        Assert.Throws<InvalidOperationException>(() => reopened.RunBoundedResearchBacktest(stored.RevisionId));
        Assert.Equal(0, fixture.Count("backtest_runs")); Assert.Equal(0, fixture.Count("observations"));
        Assert.All(reopened.RunResearchCampaign(new EquityClock().GetUtcNow()).Results,
            result => Assert.Contains("DATASET_INELIGIBLE", result.ReasonCodes));
        // The existing adaptive admission also rejects these facts, without any generic policy change.
        var synthetic = ResearchLearningFixture.Scope();
        var facts = ResearchLearningFixture.Facts with
        { OwnerDecisionEvidence = stored.OwnerDecisionEvidence, CorporateActions = DatasetEvidenceResult.Unknown, Limitations = stored.Limitations };
        var rejected = SyntheticLearningScope.Create(synthetic.Plan, synthetic.Bars, synthetic.Features,
            facts, ResearchDatasetPurpose.TrainValidationHoldout, LearningIdentity.Hash(Array.Empty<string>()));
        Assert.Equal(LearningAdmissionReason.IneligibleDataset, rejected.ValidationReason);
        var memory = new EodhdMarketMemory(fixture.Market);
        Assert.Throws<InvalidOperationException>(() => memory.EnrollSyntheticLearning(rejected, LearningExposure.Unexposed));
    }

    [Theory]
    [InlineData("product")]
    [InlineData("mic")]
    [InlineData("identity")]
    [InlineData("type")]
    [InlineData("currency")]
    [InlineData("before")]
    [InlineData("after")]
    [InlineData("rights")]
    [InlineData("clock")]
    public async Task EquityScopeRejectsBeforeTransport(string kind)
    {
        var scope = AlpacaHistoricalResearchScope.Equity;
        var (_, original) = FinanceAlpacaHistoricalResearchCommand.Identity("AAPL");
        var mapping = new ProviderInstrumentMapping(kind == "identity" ? new("US:XNAS:MSFT") : original.InstrumentId,
            original.Provider, kind == "product" ? AlpacaHistoricalResearchIntake.Dataset : scope.Dataset,
            original.ProviderReference, original.Venue, kind == "mic" ? "XNYS" : "XNAS",
            original.ValidFrom, original.ValidTo, original.Evidence);
        var instrument = new CanonicalInstrument(mapping.InstrumentId, kind == "type" ? InstrumentType.Etf : InstrumentType.Equity,
            "Apple", new(kind == "currency" ? "SEK" : "USD"), mapping.Venue, mapping.Mic,
            InstrumentLifecycle.Active, mapping.ValidFrom, mapping.ValidTo);
        var catalog = new InstrumentMappingCatalog([instrument], [mapping]);
        using var transport = new Transport();
        using var source = Source(transport, clock: kind == "clock" ? new Clock() : new EquityClock());
        await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(catalog, mapping,
            kind == "before" ? new(2016, 12, 19) : scope.Earliest,
            kind == "after" ? new(2025, 8, 11) : scope.Latest,
            FinanceAlpacaHistoricalResearchCommand.Policy(kind == "rights" ? "SPY" : "AAPL"), TestContext.Current.CancellationToken));
        Assert.Equal(0, transport.Calls);
    }

    [Fact]
    public async Task EquityReplayIsDeterministicAndCorrectionRemainsSeparate()
    {
        var scope = AlpacaHistoricalResearchScope.Equity;
        var (catalog, mapping) = FinanceAlpacaHistoricalResearchCommand.Identity("AAPL");
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        var receipts = new List<AlpacaHistoricalResearchReceipt>();
        foreach (var close in new[] { 100m, 100m, 101m })
        {
            using var transport = new Transport(Page(Bar(close: close)).Replace("SPY", "AAPL", StringComparison.Ordinal));
            using var source = Source(transport, clock: new EquityClock());
            var receipt = await source.AcquireOnceAsync(catalog, mapping, From, To,
                FinanceAlpacaHistoricalResearchCommand.Policy("AAPL"), TestContext.Current.CancellationToken);
            receipts.Add(receipt);
            var stored = fixture.Store.StoreAlpacaHistoricalResearch(receipt);
            Assert.Equal(1, stored.ObservationCount); Assert.Equal(1, stored.MissingSessions);
        }
        Assert.Equal(receipts[0].ArtifactSha256, receipts[1].ArtifactSha256);
        Assert.NotEqual(receipts[0].ArtifactSha256, receipts[2].ArtifactSha256);
        Assert.Equal(2, fixture.Store.ResearchCatalog().Datasets.Count);
        Assert.All(fixture.Store.ResearchCatalog().Datasets, x => Assert.StartsWith(scope.Product, x.DatasetId));
    }

    [Theory]
    [InlineData("DIA", "ARCX")]
    [InlineData("ONEQ", "XNAS")]
    [InlineData("GOOG", "XNAS")]
    public async Task ExtendedRawHistoryKeepsItsExactWindowAndDeniesReturnsAfterReload(string symbol, string mic)
    {
        var scope = AlpacaHistoricalResearchScope.ForSymbol(symbol);
        var (catalog, mapping) = FinanceAlpacaHistoricalResearchCommand.Identity(symbol);
        Assert.Equal("US:" + mic + ":" + symbol, mapping.InstrumentId.Value);
        Assert.DoesNotContain(EodhdCatalog.Watchlist, x => x.Symbol == symbol);
        Assert.Equal(8, EodhdCatalog.Watchlist.Length);
        var clock = scope.IsAlphabetClassC ? (TimeProvider)new AlphabetClock() : new ProxyClock();
        // Keep a raw discontinuity and coverage boundaries through the native source envelope.
        var payload = scope.IsAlphabetClassC
            ? Page(Bar("2016-12-20T05:00:00Z") + "," +
                "{\"t\":\"2022-07-15T04:00:00Z\",\"o\":1000,\"h\":1020,\"l\":990,\"c\":1010,\"v\":100}," +
                Bar("2022-07-18T04:00:00Z") + "," + Bar("2026-12-16T05:00:00Z"))
            : Page(Bar("2016-01-04T05:00:00Z") + "," +
                "{\"t\":\"2021-04-07T04:00:00Z\",\"o\":1000,\"h\":1020,\"l\":990,\"c\":1010,\"v\":100}," +
                Bar("2021-04-08T04:00:00Z") + "," + Bar("2026-12-14T05:00:00Z"));
        using var transport = new Transport(payload.Replace("SPY", symbol, StringComparison.Ordinal));
        using var source = Source(transport, clock: clock);
        var policy = FinanceAlpacaHistoricalResearchCommand.Policy(symbol);
        await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(catalog, mapping,
            scope.Earliest.AddDays(-1), scope.Latest, policy, TestContext.Current.CancellationToken));
        await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(catalog, mapping,
            scope.Earliest, scope.Latest.AddDays(1), policy, TestContext.Current.CancellationToken));
        await Assert.ThrowsAsync<InvalidDataException>(() => source.AcquireOnceAsync(catalog, mapping,
            scope.Earliest, scope.Latest, FinanceAlpacaHistoricalResearchCommand.Policy(), TestContext.Current.CancellationToken));
        Assert.Equal(0, transport.Calls);
        var receipt = await source.AcquireOnceAsync(catalog, mapping, scope.Earliest, scope.Latest,
            policy, TestContext.Current.CancellationToken);
        Assert.Contains(scope.IsAlphabetClassC ? "start=2016-12-20T00%3A00%3A00Z" : "start=2016-01-04T00%3A00%3A00Z", Assert.Single(transport.Urls));
        Assert.Contains(scope.IsAlphabetClassC ? "end=2026-12-17T00%3A00%3A00Z" : "end=2026-12-15T00%3A00%3A00Z", transport.Urls[0]);
        Assert.Equal(1010m, receipt.Rows[1].Close); Assert.Equal(101m, receipt.Rows[2].Close);
        Assert.Empty(receipt.Normalized.CorporateActions);
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        var item = fixture.Store.StoreAlpacaHistoricalResearch(receipt);
        Assert.Equal(scope.IsAlphabetClassC ? 2507 : 2749, item.MissingSessions);
        Assert.Equal(scope.Product + ":" + mapping.InstrumentId.Value, item.DatasetId);
        Assert.False(item.CanonicalPromoted);
        // Persisted optimistic/stale capabilities must not reopen return-dependent use.
        using (var db = new Microsoft.Data.Sqlite.SqliteConnection(
            new Microsoft.Data.Sqlite.SqliteConnectionStringBuilder { DataSource = fixture.Market.DatabasePath }.ToString()))
        {
            db.Open(); using var command = db.CreateCommand();
            command.CommandText = "UPDATE research_dataset_revisions SET capabilities_json=$caps";
            command.Parameters.AddWithValue("$caps", JsonSerializer.Serialize(Enum.GetValues<ResearchDatasetPurpose>()
                .Select(p => new ResearchCapabilityDecision(p, ResearchEligibilityState.Eligible, [])),
                JsonSerializerOptions.Web));
            command.ExecuteNonQuery();
        }
        var reopened = FinanceDatasetIntakeStore.OpenInitializedForHistoricalImport(fixture.Market, fixture.Options);
        var loaded = Assert.Single(reopened.ResearchCatalog().Datasets);
        Assert.All(loaded.Capabilities.Where(x => x.Purpose != ResearchDatasetPurpose.ExploratoryStatistics),
            x => Assert.Equal(ResearchEligibilityState.Ineligible, x.State));
        Assert.Equal(ResearchEligibilityState.Ineligible, reopened.EnsureExistingCandidateResearchEligibility(item.CandidateId).State);
        Assert.Throws<InvalidOperationException>(() => reopened.RunBoundedResearchBacktest(item.RevisionId));
        Assert.All(reopened.RunResearchCampaign(clock.GetUtcNow()).Results,
            result => Assert.Contains("DATASET_INELIGIBLE", result.ReasonCodes));
        Assert.Equal(0, fixture.Count("backtest_runs")); Assert.Equal(0, fixture.Count("observations"));
        var synthetic = ResearchLearningFixture.Scope();
        var facts = ResearchLearningFixture.Facts with
        { OwnerDecisionEvidence = item.OwnerDecisionEvidence, CorporateActions = DatasetEvidenceResult.Unknown, Limitations = item.Limitations };
        var rejected = SyntheticLearningScope.Create(synthetic.Plan, synthetic.Bars, synthetic.Features,
            facts, ResearchDatasetPurpose.TrainValidationHoldout, LearningIdentity.Hash(Array.Empty<string>()));
        Assert.Equal(LearningAdmissionReason.IneligibleDataset, rejected.ValidationReason);
        Assert.Throws<InvalidOperationException>(() => new EodhdMarketMemory(fixture.Market)
            .EnrollSyntheticLearning(rejected, LearningExposure.Unexposed));
    }

    [Fact]
    public void ProxyCalendarAndLegacyWindowRemainBounded()
    {
        Assert.False(AlpacaHistoricalResearchScope.IndexProxy.IsSession(new(2025, 1, 9)));
        Assert.False(AlpacaHistoricalResearchScope.IndexProxy.IsSession(new(2018, 12, 5)));
        Assert.False(AlpacaHistoricalResearchScope.IndexProxy.IsSession(new(2012, 10, 29)));
        Assert.True(AlpacaHistoricalResearchScope.IndexProxy.IsSession(new(2026, 12, 14)));
        Assert.Equal(new DateOnly(2024, 3, 12), AlpacaHistoricalResearchScope.IndexProxy.RequestEnd(new(2024, 3, 11)));
        Assert.Throws<InvalidDataException>(() => AlpacaHistoricalResearchScope.ForSymbol("GOOGL"));
        Assert.Equal(new DateOnly(2026, 12, 17), AlpacaHistoricalResearchScope.AlphabetClassC.RequestEnd(new(2026, 12, 16)));
        Assert.Equal(new DateOnly(2025, 8, 11), AlpacaHistoricalResearchScope.Etf.RequestEnd(AlpacaHistoricalResearchScope.Etf.Latest));
        Assert.Equal(new DateOnly(2025, 8, 11), AlpacaHistoricalResearchScope.Equity.RequestEnd(AlpacaHistoricalResearchScope.Equity.Latest));
    }

    private sealed class AlphabetClock : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => new(2026, 12, 17, 18, 0, 0, TimeSpan.Zero);
    }

    private sealed class ProxyClock : TimeProvider
    { public override DateTimeOffset GetUtcNow() => new(2026, 12, 16, 12, 0, 0, TimeSpan.Zero); }
    private sealed class EquityClock : TimeProvider
    { public override DateTimeOffset GetUtcNow() => new(2026, 12, 10, 12, 0, 0, TimeSpan.Zero); }
    private sealed class Clock : TimeProvider { public override DateTimeOffset GetUtcNow() => Retrieved; }
    private sealed class RegressingClock : TimeProvider
    {
        private int _calls;
        public override DateTimeOffset GetUtcNow() => Retrieved.AddSeconds(-_calls++);
    }
    private sealed class Transport(params string[] payloads) : HttpMessageHandler
    {
        internal int Calls { get; private set; }
        internal List<string> Urls { get; } = [];
        internal HttpStatusCode Status { get; init; } = HttpStatusCode.OK;
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Assert.Equal(HttpMethod.Get, request.Method);
            Assert.Equal("data.alpaca.markets", request.RequestUri!.Host);
            Assert.Equal("fixtureKey", Assert.Single(request.Headers.GetValues("APCA-API-KEY-ID")));
            Urls.Add(request.RequestUri.AbsoluteUri);
            return Task.FromResult(new HttpResponseMessage(Status) { Content = new StringContent(payloads[Calls++], Encoding.UTF8, "application/json") });
        }
    }
}
