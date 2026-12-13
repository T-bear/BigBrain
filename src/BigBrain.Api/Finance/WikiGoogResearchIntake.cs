using System.Collections.Immutable;
using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using BigBrain.Modules.Finance;

namespace BigBrain.Api.Finance;

// Retained bytes only. No path discovery, transport, command, scheduler or canonical promotion.
internal static class WikiGoogResearchIntake
{
    internal const string SourceSha256 = "dd5127aae478d270150904fcbad6e96a42e461e13c3d48a1587edb9b89cea43e";
    internal const string Version = "wiki-goog-class-c-pre-successor-v1";
    internal const string OwnerEvidence = "OWNER-WIKI-GOOG-REPLACEMENT-2026-12-12";
    internal const string ListingEvidence = "https://abc.xyz/assets/investor/static/pdf/2014_google_annual_report.pdf";
    internal const string SuccessorEvidence = "https://abc.xyz/assets/d4/4f/a48b94d548d0b2fdc029a95e8c63/2022-alphabet-annual-report.pdf";
    internal static readonly DateOnly Listed = new(2014, 4, 3), Successor = new(2015, 10, 2), SourceEnd = new(2016, 12, 19);
    internal static readonly InstrumentId Instrument = new("research:google-inc-class-c:20140403-20151001");
    internal static readonly MarketDataProvider Provider = new("NASDAQ-WIKI");
    internal static readonly ProviderDataset Product = new("PRICES");
    private static readonly string[] Header = ["ticker", "date", "open", "high", "low", "close", "volume", "exdividend", "splitratio", "adjopen", "adjhigh", "adjlow", "adjclose", "adjvolume"];

    internal static WikiGoogResearchReceipt PrepareRetained(Stream source, DateTimeOffset inspectedAtUtc) => Prepare(source, inspectedAtUtc, false);
    internal static WikiGoogResearchReceipt PrepareFixture(Stream source, DateTimeOffset inspectedAtUtc) => Prepare(source, inspectedAtUtc, true);

    private static WikiGoogResearchReceipt Prepare(Stream source, DateTimeOffset inspectedAtUtc, bool fixture)
    {
        FinanceTime.RequireUtc(inspectedAtUtc, nameof(inspectedAtUtc));
        if (inspectedAtUtc < new DateTimeOffset(2026, 12, 12, 0, 0, 0, TimeSpan.Zero) ||
            !source.CanRead || !source.CanSeek || source.Position != 0 || source.Length is <= 0 or > 500_000_000)
            throw new InvalidDataException("WIKI retained source boundary rejected.");
        using var hash = SHA256.Create();
        using var hashing = new CryptoStream(source, hash, CryptoStreamMode.Read, leaveOpen: true);
        using var reader = new StreamReader(hashing, new UTF8Encoding(false, true), true, 65536, leaveOpen: true);
        var header = reader.ReadLine() ?? throw new InvalidDataException("WIKI header missing.");
        if (header.Length > 4096 || !FinanceDatasetCsvTokenizer.Tokenize(header)
                .Select(x => new string(x.Where(char.IsLetterOrDigit).Select(char.ToLowerInvariant).ToArray())).SequenceEqual(Header))
            throw new InvalidDataException("WIKI schema rejected.");
        var selected = new List<WikiGoogRow>();
        var dates = new HashSet<DateOnly>();
        var goog = 0; var googl = 0; var excluded = 0; var deferred = 0; var ordinal = 1;
        string? line;
        while ((line = reader.ReadLine()) is not null)
        {
            ordinal++;
            if (line.Length > 65536) throw new InvalidDataException("WIKI row exceeds limit.");
            var fields = FinanceDatasetCsvTokenizer.Tokenize(line);
            if (fields.Count != Header.Length) throw new InvalidDataException("WIKI row shape rejected.");
            if (fields[0] == "GOOGL") { googl++; continue; }
            if (fields[0] != "GOOG") continue;
            if (++goog > 690 || !DateOnly.TryParseExact(fields[1], "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var date) || date > SourceEnd)
                throw new InvalidDataException("WIKI GOOG coverage rejected.");
            if (date < Listed) { excluded++; continue; }
            if (!dates.Add(date)) throw new InvalidDataException("WIKI GOOG duplicate date rejected.");
            var open = Number(fields[2]); var high = Number(fields[3]); var low = Number(fields[4]);
            var close = Number(fields[5]); var volume = Number(fields[6]);
            SyntheticMarketDataNormalizer.ValidateOhlcv(open, high, low, close, volume);
            if (volume <= 0 || volume > long.MaxValue || decimal.Truncate(volume) != volume ||
                Number(fields[7]) != 0 || Number(fields[8]) != 1)
                throw new InvalidDataException("WIKI GOOG positive volume or no-action scope rejected.");
            // Later issuer identity is unresolved here: count/validate shape, never retain those values.
            if (date >= Successor) { deferred++; continue; }
            selected.Add(new(date, open, high, low, close, (long)volume, ordinal, line));
        }
        var sourceHash = Convert.ToHexStringLower(hash.Hash ?? throw new InvalidDataException("WIKI hash incomplete."));
        if ((!fixture && sourceHash != SourceSha256) || goog != 690 || googl != 748 || excluded != 5 ||
            dates.Count != 685 || dates.Min() != Listed || dates.Max() != SourceEnd || selected.Count < 2 || deferred == 0)
            throw new InvalidDataException("WIKI pinned artifact or GOOG qualification counts rejected.");
        var rows = selected.OrderBy(x => x.Date).ToImmutableArray();
        var venue = new MarketVenue("XNAS", "Nasdaq Global Select Market");
        // Local research identity only; deliberately not US:XNAS:GOOG or an EODHD watchlist entry.
        var instrument = new CanonicalInstrument(Instrument, InstrumentType.Equity,
            "Google Inc. Class C (bounded WIKI research)", new("USD"), venue, "XNAS", InstrumentLifecycle.Active, Listed, Successor.AddDays(-1));
        var mapping = new ProviderInstrumentMapping(instrument.Id, Provider, Product, "GOOG", venue, "XNAS", Listed, Successor.AddDays(-1),
            new(ListingEvidence + "; Class C exchange listing 2014-04-03; old Class A renamed GOOGL; exclude successor from 2015-10-02: " + SuccessorEvidence));
        var policy = Policy();
        var artifact = JsonSerializer.SerializeToUtf8Bytes(new
        {
            Version,
            Origin = fixture ? "DeterministicFixture" : "RetainedPublicDomainArtifact",
            SourceArtifact = "WIKI_PRICES.csv",
            SourceSha256 = sourceHash,
            OwnerEvidence,
            ListingEvidence,
            SuccessorEvidence,
            Listed,
            Successor,
            SourceEnd,
            SourceGoogRows = goog,
            SourceGooglRows = googl,
            PreListingExcluded = excluded,
            AcceptedShapeRows = dates.Count,
            SuccessorRowsDeferred = deferred,
            Basis = "Raw",
            Policy = policy,
            Mapping = mapping,
            InspectedAtUtc = inspectedAtUtc,
            Header = header,
            Rows = rows
        });
        var artifactHash = Convert.ToHexStringLower(SHA256.HashData(artifact));
        var id = "wiki-goog-research-" + artifactHash;
        var revision = new DatasetRevision(new(id), new(Version), null, Provider, Product,
            new(Version), new("wiki-prices-csv-v1"), new("sha256:" + artifactHash), inspectedAtUtc, inspectedAtUtc, DatasetRevisionStatus.Quarantined);
        var request = new HistoricalDataAcquisitionRequest(new(id), AcquisitionSourceKind.ExternalProvider, Provider, Product,
            instrument.Id, "GOOG", "XNAS", rows[0].Date, rows[^1].Date, MarketDataInterval.Daily, PriceAdjustment.Raw,
            inspectedAtUtc, "America/New_York", policy.Reference, revision);
        var bars = rows.Select(row => new AcquiredRawBar(new(id + ":source-row:" + row.SourceRow.ToString(CultureInfo.InvariantCulture)), inspectedAtUtc,
            new(Provider, Product, "GOOG", "XNAS", row.Date, row.Open, row.High, row.Low, row.Close, row.Volume,
                new("USD"), PriceAdjustment.Raw, "WIKI raw fields; no total return or successor continuity",
                new DateTimeOffset(row.Date.ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero), inspectedAtUtc,
                revision.Id, policy.Reference, new(Version), new("wiki-prices-csv-v1")))).ToArray();
        var batch = new HistoricalDataAcquisitionBatch(new(id), request.Id, Provider, Product, inspectedAtUtc,
            AcquisitionCompleteness.Complete, new("sha256:" + artifactHash), bars, [], [], []);
        var normalized = new HistoricalDataIngestionPipeline(new([instrument], [mapping])).Prepare(request, policy, new BufferedAdapter(batch));
        if (normalized.Journal.Outcome != AcquisitionOutcome.Accepted || normalized.Journal.QualityFindings.Length != 0)
            throw new InvalidDataException("WIKI historical normalization rejected.");
        return new(request, normalized, mapping, rows, artifact.ToImmutableArray(), artifactHash, sourceHash, excluded, deferred, fixture);
    }

    private static decimal Number(string value) => decimal.TryParse(value, NumberStyles.Float, CultureInfo.InvariantCulture, out var number)
        ? number : throw new InvalidDataException("WIKI numeric value rejected.");

    private static MarketDataEntitlementPolicy Policy()
    {
        var reviewed = new DateTimeOffset(2026, 12, 12, 0, 0, 0, TimeSpan.Zero);
        return new(new(Version), new("1"), Provider, Product,
            new("https://docs.data.nasdaq.com/v1.0/docs/in-depth-usage; retained WIKI public-domain evidence; " + OwnerEvidence),
            reviewed, reviewed, null, new Dictionary<MarketDataUse, EntitlementDecision>
            {
                [MarketDataUse.HistoricalAnalysis] = EntitlementDecision.Allowed,
                [MarketDataUse.Backtest] = EntitlementDecision.Allowed,
                [MarketDataUse.DerivedMetrics] = EntitlementDecision.Allowed,
                [MarketDataUse.LongTermStorage] = EntitlementDecision.Allowed
            }, EntitlementDecision.Allowed, EntitlementDecision.Allowed, RetentionClassification.LongTerm, DeletionRequirement.None);
    }

    private sealed class BufferedAdapter(HistoricalDataAcquisitionBatch batch) : IHistoricalDataAcquisitionAdapter
    {
        public AcquisitionSourceKind SourceKind => AcquisitionSourceKind.ExternalProvider;
        public IReadOnlyList<HistoricalDataAcquisitionBatch> Acquire(HistoricalDataAcquisitionRequest request) => [batch];
    }
}

internal sealed record WikiGoogRow(DateOnly Date, decimal Open, decimal High, decimal Low, decimal Close,
    long Volume, int SourceRow, string SourceText);
internal sealed record WikiGoogResearchReceipt(HistoricalDataAcquisitionRequest Request, HistoricalDataIngestionResult Normalized,
    ProviderInstrumentMapping Mapping, ImmutableArray<WikiGoogRow> Rows, ImmutableArray<byte> Artifact,
    string ArtifactSha256, string SourceSha256, int PreListingExcluded, int SuccessorRowsDeferred, bool IsFixture);
