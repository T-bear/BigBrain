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
