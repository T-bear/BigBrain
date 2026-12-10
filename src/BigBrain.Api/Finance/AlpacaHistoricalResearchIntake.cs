using System.Collections.Immutable;
using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using BigBrain.Modules.Finance;

namespace BigBrain.Api.Finance;

// Explicit one-off composition only: deliberately not registered with DI, workers or public endpoints.
// Credentials use the existing Finance transport configuration; its live Enabled flag grants nothing here.
internal sealed class AlpacaHistoricalResearchIntake : IDisposable
{
    internal const string Product = "Basic-SIP-Historical-ETF-Raw-1Day-asof-2026-12-03-v1";
    internal const string Version = "alpaca-historical-etf-v1";
    internal const string OwnerEvidence = "OWNER-DATA-FOUNDATION-2026-12-04";
    internal const int MaximumPageBytes = 2_000_000;
    internal const int MaximumPages = 8;
    internal static readonly DateOnly Earliest = new(2016, 1, 4), Latest = new(2025, 8, 8);
    internal static readonly MarketDataProvider Provider = new("Alpaca");
    internal static readonly ProviderDataset Dataset = new(Product);
    private static readonly TimeZoneInfo NewYork = TimeZoneInfo.FindSystemTimeZoneById("America/New_York");
    private readonly HttpClient _client;
    private readonly AlpacaDailyObservationOptions _credentials;
    private readonly TimeProvider _clock;
    private readonly bool _enabled, _fixture;

    internal AlpacaHistoricalResearchIntake(AlpacaDailyObservationOptions credentials, TimeProvider clock,
        bool enabled = false, HttpMessageHandler? fixtureTransport = null)
    {
        if (credentials.TimeoutSeconds is < 1 or > 30) throw new ArgumentOutOfRangeException(nameof(credentials));
        _credentials = new() { ApiKey = credentials.ApiKey, ApiSecret = credentials.ApiSecret, TimeoutSeconds = credentials.TimeoutSeconds };
        _clock = clock; _enabled = enabled; _fixture = fixtureTransport is not null;
        _client = new(fixtureTransport ?? new SocketsHttpHandler
        {
            AllowAutoRedirect = false,
            UseProxy = false,
            UseCookies = false,
            ConnectTimeout = TimeSpan.FromSeconds(10),
            MaxResponseHeadersLength = 16
        })
        { Timeout = Timeout.InfiniteTimeSpan };
    }

    internal async Task<AlpacaHistoricalResearchReceipt> AcquireOnceAsync(InstrumentMappingCatalog mappings,
        ProviderInstrumentMapping mapping, DateOnly from, DateOnly to, MarketDataEntitlementPolicy policy,
        CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();
        if (!_enabled || !AlpacaDailyMarketObservations.ValidCredential(_credentials.ApiKey) ||
            !AlpacaDailyMarketObservations.ValidCredential(_credentials.ApiSecret))
            throw new InvalidOperationException("Historical Alpaca intake is disabled or not configured.");
        if (from < Earliest || to > Latest || from > to || mapping.Provider != Provider || mapping.ProviderDataset != Dataset ||
            mapping.ProviderReference is not ("SPY" or "QQQ" or "IWM") ||
            mapping.Mic != (mapping.ProviderReference == "QQQ" ? "XNAS" : "ARCX"))
            throw new InvalidDataException("Historical Alpaca scope rejected.");
        // Resolve every requested session before transport, including gaps in effective-dated identity.
        for (var day = from; day <= to; day = day.AddDays(1))
        {
            if (!UsMarketCalendar.IsSession(day)) continue;
            var resolved = mappings.Resolve(Provider, Dataset, mapping.ProviderReference, mapping.Mic, day);
            if (resolved.Mapping != mapping || resolved.Instrument.Id != mapping.InstrumentId ||
                resolved.Instrument.Type != InstrumentType.Etf || resolved.Instrument.Currency.Code != "USD" ||
                resolved.Instrument.Mic != mapping.Mic || resolved.Instrument.Venue != mapping.Venue ||
                day < resolved.Instrument.ValidFrom || resolved.Instrument.ValidTo is { } end && day > end)
                throw new InvalidDataException("Historical Alpaca ETF identity rejected.");
        }
        var started = Now();
        if (started < new DateTimeOffset(2026, 12, 4, 0, 0, 0, TimeSpan.Zero))
            throw new InvalidDataException("Historical Alpaca authorization clock rejected.");
        RequirePolicy(policy, started);
        var pages = new List<AlpacaHistoricalPage>();
        var rows = new List<AlpacaHistoricalRow>();
        var cursors = new HashSet<string>(StringComparer.Ordinal);
        string? cursor = null;
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        deadline.CancelAfter(TimeSpan.FromSeconds(_credentials.TimeoutSeconds));
        try
        {
            do
            {
                if (pages.Count == MaximumPages) throw new InvalidDataException("Historical Alpaca pagination limit exceeded.");
                var url = "https://data.alpaca.markets/v2/stocks/" + mapping.ProviderReference +
                    "/bars?timeframe=1Day&feed=sip&adjustment=raw&asof=2026-12-03&sort=asc&limit=10000&start=" +
                    Uri.EscapeDataString(from.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture) + "T00:00:00Z") +
                    "&end=" + Uri.EscapeDataString((to == Latest ? new DateOnly(2025, 8, 11) : to.AddDays(1)).ToString("yyyy-MM-dd", CultureInfo.InvariantCulture) + "T00:00:00Z") +
                    (cursor is null ? "" : "&page_token=" + Uri.EscapeDataString(cursor));
                using var request = new HttpRequestMessage(HttpMethod.Get, url);
                request.Headers.Add("APCA-API-KEY-ID", _credentials.ApiKey);
                request.Headers.Add("APCA-API-SECRET-KEY", _credentials.ApiSecret);
                request.Headers.Accept.ParseAdd("application/json");
                using var response = await _client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, deadline.Token).ConfigureAwait(false);
                if (!response.IsSuccessStatusCode || response.Content.Headers.ContentLength is > MaximumPageBytes ||
                    response.Content.Headers.ContentType?.MediaType != "application/json" || response.Content.Headers.ContentEncoding.Count != 0)
                    throw new InvalidDataException("Historical Alpaca response framing rejected.");
                await using var stream = await response.Content.ReadAsStreamAsync(deadline.Token).ConfigureAwait(false);
                var buffer = new byte[MaximumPageBytes + 1]; var count = 0;
                while (count < buffer.Length)
                {
                    var n = await stream.ReadAsync(buffer.AsMemory(count), deadline.Token).ConfigureAwait(false);
                    if (n == 0) break;
                    count += n;
                }
                if (count > MaximumPageBytes || response.Content.Headers.ContentLength is { } length && length != count)
                    throw new InvalidDataException("Historical Alpaca response size rejected.");
                var payload = buffer.AsSpan(0, count).ToArray();
                using var json = JsonDocument.Parse(payload, new JsonDocumentOptions { MaxDepth = 8 });
                Unique(json.RootElement);
                var root = json.RootElement;
                if (root.ValueKind != JsonValueKind.Object || root.TryGetProperty("code", out _) ||
                    !root.TryGetProperty("symbol", out var symbol) || symbol.GetString() != mapping.ProviderReference ||
                    !root.TryGetProperty("bars", out var bars) || bars.ValueKind != JsonValueKind.Array || bars.GetArrayLength() > 10000 ||
                    !root.TryGetProperty("next_page_token", out var next))
                    throw new InvalidDataException("Historical Alpaca response scope rejected.");
                var nextCursor = next.ValueKind == JsonValueKind.Null ? null : next.GetString();
                if (nextCursor is not null && (nextCursor.Length is < 1 or > 2048 || nextCursor.Any(char.IsControl) || !cursors.Add(nextCursor)))
                    throw new InvalidDataException("Historical Alpaca cursor rejected.");
                foreach (var bar in bars.EnumerateArray())
                {
                    if (!bar.TryGetProperty("t", out var stamp) || !stamp.TryGetDateTimeOffset(out var timestamp) || timestamp.Offset != TimeSpan.Zero)
                        throw new InvalidDataException("Historical Alpaca source timestamp rejected.");
                    var local = TimeZoneInfo.ConvertTime(timestamp, NewYork);
                    var day = DateOnly.FromDateTime(local.DateTime);
                    if (local.TimeOfDay != TimeSpan.Zero || day < from || day > to || !UsMarketCalendar.IsSession(day) ||
                        rows.Count > 0 && day <= rows[^1].Date || rows.Count >= 3000)
                        throw new InvalidDataException("Historical Alpaca session, ordering or duplicate rejected.");
                    var o = Number(bar, "o"); var h = Number(bar, "h"); var l = Number(bar, "l"); var c = Number(bar, "c"); var v = Number(bar, "v");
                    if (o <= 0 || l <= 0 || c <= 0 || h < Math.Max(o, c) || l > Math.Min(o, c) || l > h ||
                        v < 0 || v > long.MaxValue || decimal.Truncate(v) != v)
                        throw new InvalidDataException("Historical Alpaca OHLCV rejected.");
                    rows.Add(new(day, timestamp, o, h, l, c, (long)v));
                }
                var received = Now();
                if (received < (pages.Count == 0 ? started : pages[^1].ReceivedAtUtc))
                    throw new InvalidDataException("Historical Alpaca retrieval clock regressed.");
                pages.Add(new(url, cursor, nextCursor, received, Convert.ToBase64String(payload), Hash(payload)));
                cursor = nextCursor;
            } while (cursor is not null);
        }
        catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
        { throw new TimeoutException("Historical Alpaca deadline exceeded."); }
        catch (HttpRequestException) { throw new IOException("Historical Alpaca transport failed."); }
        catch (IOException) { throw new IOException("Historical Alpaca receive failed."); }
        catch (Exception e) when (e is JsonException or FormatException or InvalidOperationException or ArgumentException)
        { throw new InvalidDataException("Historical Alpaca payload rejected."); }
        cancellationToken.ThrowIfCancellationRequested();
        if (rows.Count == 0) throw new InvalidDataException("Historical Alpaca empty result rejected.");
        var completed = Now();
        if (completed < pages[^1].ReceivedAtUtc) throw new InvalidDataException("Historical Alpaca clock regressed.");
        RequirePolicy(policy, completed);
        // The sealed artifact retains original responses, exact URLs, mapping and retrieval clocks.
        // Transport doubles are visibly fixture evidence, even though normalization uses the provider contract.
        var artifact = JsonSerializer.SerializeToUtf8Bytes(new
        {
            Provider = "Alpaca",
            Product,
            Version,
            Origin = _fixture ? "DeterministicFixture" : "AcquiredProviderHistory",
            OwnerEvidence,
            Policy = policy,
            Mapping = mapping,
            Instrument = mappings.Resolve(Provider, Dataset, mapping.ProviderReference, mapping.Mic, rows[0].Date).Instrument,
            From = from,
            To = to,
            StartedAtUtc = started,
            RetrievedAtUtc = completed,
            Pages = pages
        });
        var hash = Hash(artifact); var id = "alpaca-sip-history-" + hash;
        var revision = new DatasetRevision(new(id), new(Product + ":" + mapping.InstrumentId.Value), null, Provider, Dataset,
            new(Version), new("alpaca-bars-v2"), new("sha256:" + hash), completed, completed, DatasetRevisionStatus.Quarantined);
        var acquisition = new HistoricalDataAcquisitionRequest(new(id), AcquisitionSourceKind.ExternalProvider, Provider, Dataset,
            mapping.InstrumentId, mapping.ProviderReference, mapping.Mic, from, to, MarketDataInterval.Daily, PriceAdjustment.Raw,
            completed, NewYork.Id, policy.Reference, revision);
        var raw = rows.Select(row => new AcquiredRawBar(new(id + ":" + row.Date.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture)), completed,
            new(Provider, Dataset, mapping.ProviderReference, mapping.Mic, row.Date, row.Open, row.High, row.Low, row.Close, row.Volume,
                new("USD"), PriceAdjustment.Raw, "raw; no corporate actions or total return", row.SourceTimestampUtc, completed,
                revision.Id, policy.Reference, new(Version), new("alpaca-bars-v2")))).ToArray();
        var batch = new HistoricalDataAcquisitionBatch(new(id), acquisition.Id, Provider, Dataset, completed,
            AcquisitionCompleteness.Complete, new("sha256:" + hash), raw, [], [], []);
        var normalized = new HistoricalDataIngestionPipeline(mappings).Prepare(acquisition, policy, new BufferedAdapter(batch));
        if (normalized.Journal.Outcome != AcquisitionOutcome.Accepted || normalized.Journal.QualityFindings.Length != 0)
            throw new InvalidDataException("Historical Alpaca normalization rejected.");
        return new(acquisition, normalized, mapping, rows.ToImmutableArray(), artifact.ToImmutableArray(), hash, pages.Count, _fixture);
    }

    private static void RequirePolicy(MarketDataEntitlementPolicy policy, DateTimeOffset now)
    {
        if (policy.MonetaryCostSek != 0 || policy.Retention != RetentionClassification.LongTerm ||
            policy.Deletion != DeletionRequirement.None || policy.PostSubscriptionRetention != EntitlementDecision.Allowed)
            throw new InvalidDataException("Historical Alpaca private retention scope rejected.");
        foreach (var use in new[] { MarketDataUse.HistoricalAnalysis, MarketDataUse.Backtest, MarketDataUse.DerivedMetrics, MarketDataUse.LongTermStorage })
            if (!MarketDataEntitlementEvaluator.Evaluate(policy, use, new(now, true, true, MarketDataClassification.Raw, Provider, Dataset)).IsAllowed)
                throw new InvalidDataException("Historical Alpaca exact-product entitlement rejected.");
    }
    private DateTimeOffset Now() { var now = _clock.GetUtcNow(); FinanceTime.RequireUtc(now, nameof(now)); return now; }
    internal static string Hash(byte[] bytes) => Convert.ToHexStringLower(SHA256.HashData(bytes));
    private static decimal Number(JsonElement bar, string name) => bar.TryGetProperty(name, out var value) &&
        value.ValueKind == JsonValueKind.Number && value.TryGetDecimal(out var number) ? number : throw new InvalidDataException("Historical Alpaca numeric value rejected.");
    private static void Unique(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Object)
        {
            var names = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in element.EnumerateObject())
            { if (!names.Add(property.Name)) throw new InvalidDataException("Historical Alpaca duplicate JSON property rejected."); Unique(property.Value); }
        }
        else if (element.ValueKind == JsonValueKind.Array) foreach (var item in element.EnumerateArray()) Unique(item);
    }
    public void Dispose() => _client.Dispose();
    private sealed class BufferedAdapter(HistoricalDataAcquisitionBatch batch) : IHistoricalDataAcquisitionAdapter
    {
        public AcquisitionSourceKind SourceKind => AcquisitionSourceKind.ExternalProvider;
        public IReadOnlyList<HistoricalDataAcquisitionBatch> Acquire(HistoricalDataAcquisitionRequest request) => [batch];
    }
}

internal sealed record AlpacaHistoricalPage(string Url, string? RequestCursor, string? NextCursor,
    DateTimeOffset ReceivedAtUtc, string PayloadBase64, string Sha256);
internal sealed record AlpacaHistoricalRow(DateOnly Date, DateTimeOffset SourceTimestampUtc,
    decimal Open, decimal High, decimal Low, decimal Close, long Volume);
internal sealed record AlpacaHistoricalResearchReceipt(HistoricalDataAcquisitionRequest Request,
    HistoricalDataIngestionResult Normalized, ProviderInstrumentMapping Mapping, ImmutableArray<AlpacaHistoricalRow> Rows,
    ImmutableArray<byte> Artifact, string ArtifactSha256, int RequestCount, bool IsFixture);
