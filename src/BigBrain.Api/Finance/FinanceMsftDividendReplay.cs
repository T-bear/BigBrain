using System.Collections.Immutable;
using System.Globalization;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text.Json;
using System.Xml;
using BigBrain.Modules.Finance;
using ClosedXML.Excel;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

internal static class FinanceMsftDividendReplay
{
    internal const string Command = "finance-msft-dividend-replay";
    internal const string Contract = "msft-issuer-cash-dividend-pilot-v1";
    internal const string Instrument = "US:XNAS:MSFT";
    internal const string WorkbookHash = "b2aae1dc29d7fc2b69c39ce84bb37e78e250461eabfa5af699540ac6074c4eaf";
    internal const string PriceRevision = "alpaca-sip-history-ab5741a9816b1012b7972baa834c60777a003764f8f99b777e03b8e29420901c";
    internal const string SourceUrl = "https://cdn-dynmedia-1.microsoft.com/is/content/microsoftcorp/Microsofts-Dividend-History";
    internal const string IssuerPage = "https://www.microsoft.com/en-us/investor/dividends-and-stock-history";
    internal const string Evidence = "OWNER-DATA-FOUNDATION-2026-12-11; Microsoft IR explicitly offers its own dividend workbook; " +
        "https://www.microsoft.com/en-us/investor/faq lists nine splits, last effective 2003-02-18; " +
        "Work observed Basic SIP adjustment=split,spin-off asof=2026-12-03: HTTP200, 2170 identical dates and O/H/L/C/volume, no continuation; " +
        "provider-observed continuity for this exact interval only, not independent proof of all events; retrospective, private research; no grants";
    internal static readonly DateOnly From = new(2016, 12, 20), To = new(2025, 8, 8);
    internal static string Hash(byte[] bytes) => Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();

    internal static int Run(string[] args, IConfiguration configuration, TimeProvider clock, TextWriter output)
    {
        try
        {
            if (args.Length != 4 || args[0] != Command || args[2] != "--acquired-utc" ||
                !DateTimeOffset.TryParseExact(args[3], "O", CultureInfo.InvariantCulture, DateTimeStyles.None, out var acquired) ||
                acquired.Offset != TimeSpan.Zero || acquired > clock.GetUtcNow() || acquired < new DateTimeOffset(2026, 12, 11, 0, 0, 0, TimeSpan.Zero))
                throw new InvalidDataException("Explicit issuer acquisition UTC required.");
            var market = configuration.GetSection(EodhdFinanceOptions.Section).Get<EodhdFinanceOptions>() ?? new();
            var options = configuration.GetSection(FinanceDatasetOptions.Section).Get<FinanceDatasetOptions>() ?? new();
            var store = FinanceDatasetIntakeStore.OpenInitializedForHistoricalImport(market, options);
            var result = store.RunMsftDividendReplay(args[1], acquired);
            output.WriteLine(JsonSerializer.Serialize(new { result.RunId, result.Checksum, Events = result.Configuration.CashDividendLineage!.Events.Length }));
            return 0;
        }
        catch (Exception)
        {
            output.WriteLine("MsftDividendReplayRejected; inspect existing custody and native result; no automatic recovery.");
            return 1;
        }
    }

    internal static void RequireApprovedWorkbook(byte[] bytes)
    {
        if (bytes.Length != 19_977 || Hash(bytes) != WorkbookHash)
            throw new InvalidDataException("Exact approved Microsoft workbook required.");
    }

    internal static void RequirePriceIdentity(FinanceResearchDatasetItem item)
    {
        if (item.RevisionId != PriceRevision || item.CandidateId != PriceRevision || item.Symbol != "MSFT" ||
            item.VenueClaim != "XNAS" || item.InstrumentType != "Equity" || item.CanonicalPromoted ||
            item.SchemaClass != "DailyOhlcv" || item.PriceBasisClaim != "Raw" || item.PriceBasisEvidence != "PROVIDER_REQUEST_ADJUSTMENT_RAW" ||
            item.SourceClaim != "Alpaca / " + AlpacaHistoricalResearchScope.Equity.Product || item.TechnicalQuality != "Pass" ||
            item.ArtifactSha256 != PriceRevision[19..] || item.DatasetFingerprint != item.ArtifactSha256 ||
            item.DatasetId != AlpacaHistoricalResearchScope.Equity.Product + ":" + Instrument ||
            item.ExternalRights != "Pass" || item.OwnerDecisionEvidence != AlpacaHistoricalResearchScope.Equity.OwnerEvidence ||
            item.ObservationCount != 2170 || item.CoverageFrom != "2016-12-20" || item.CoverageTo != "2025-08-08" ||
            item.Capabilities.Count != Enum.GetValues<ResearchDatasetPurpose>().Length ||
            item.Capabilities.Select(x => x.Purpose).Distinct().Count() != item.Capabilities.Count ||
            item.Capabilities.Any(x => x.State != (x.Purpose == ResearchDatasetPurpose.ExploratoryStatistics
                ? ResearchEligibilityState.EligibleWithLimitations : ResearchEligibilityState.Ineligible)))
            throw new InvalidDataException("Exact immutable exploratory MSFT raw source required.");
    }
}

internal sealed partial class FinanceDatasetIntakeStore
{
    // Invoked only by the explicit command. No constructors that initialize or recover storage.
    internal BacktestResult RunMsftDividendReplay(string workbookPath, DateTimeOffset acquired)
    {
        using var db = new SqliteConnection(new SqliteConnectionStringBuilder
        { DataSource = _market.DatabasePath, Mode = SqliteOpenMode.ReadWrite, Pooling = false }.ToString());
        db.Open();
        // Preflight every native result table before writing any custody metadata. No schema100 dependency.
        using (var preflight = db.CreateCommand())
        {
            preflight.CommandText = """
                SELECT result_json FROM backtest_runs LIMIT 0;
                SELECT event_json FROM backtest_events LIMIT 0;
                SELECT fill_json FROM backtest_fills LIMIT 0;
                SELECT point_json FROM backtest_equity LIMIT 0;
                SELECT summary_json FROM backtest_catalog_projection LIMIT 0;
                SELECT run_id FROM backtest_catalog_pending LIMIT 0;
                """;
            using var reader = preflight.ExecuteReader(); while (reader.NextResult()) { }
        }
        var item = ResearchCatalog().Datasets.Single(x => x.RevisionId == FinanceMsftDividendReplay.PriceRevision);
        FinanceMsftDividendReplay.RequirePriceIdentity(item);
        var bars = ReadMsftPinnedPrices(db, item, out var snapshot);
        var info = new FileInfo(workbookPath);
        if (info.Length != 19_977 || info.LinkTarget is not null) throw new InvalidDataException("Issuer artifact framing rejected.");
        var bytes = File.ReadAllBytes(workbookPath);
        FinanceMsftDividendReplay.RequireApprovedWorkbook(bytes);
        var events = ParseMsftDividendWorkbook(bytes);
        var lineage = new BacktestCashDividendLineage(BacktestCashDividendLineage.CurrentVersion,
            FinanceMsftDividendReplay.Instrument, item.RevisionId, FinanceMsftDividendReplay.SourceUrl,
            FinanceMsftDividendReplay.WorkbookHash, acquired, snapshot, FinanceMsftDividendReplay.Evidence, events);
        var result = EvaluateMsftDividendReplay(item, bars, lineage);
        using var lease = FinanceScientificLease.Enter(ConnectionString);
        RetainMsftDividendArtifact(bytes, lineage);
        FinanceBacktestPersistence.PersistBacktest(db, result);
        return result;
    }

    internal static BacktestResult EvaluateMsftDividendReplay(FinanceResearchDatasetItem item,
        IReadOnlyList<BacktestMarketBar> bars, BacktestCashDividendLineage lineage)
    {
        FinanceMsftDividendReplay.RequirePriceIdentity(item);
        if (lineage.Version != BacktestCashDividendLineage.CurrentVersion ||
            lineage.SourceUrl != FinanceMsftDividendReplay.SourceUrl || lineage.SourceArtifactSha256 != FinanceMsftDividendReplay.WorkbookHash ||
            lineage.QualificationEvidence != FinanceMsftDividendReplay.Evidence || lineage.Events.Length != 34 ||
            lineage.PriceSnapshotSha256 != FinanceMsftDividendReplay.Hash(JsonSerializer.SerializeToUtf8Bytes(bars)) ||
            bars.Count != 2170 || bars[0].SessionDate != FinanceMsftDividendReplay.From || bars[^1].SessionDate != FinanceMsftDividendReplay.To ||
            bars.Any(x => x.InstrumentId.Value != FinanceMsftDividendReplay.Instrument || x.MarketRevisionId != item.RevisionId ||
                x.Open <= 0 || x.Close <= 0 || x.Volume is null or < 0))
            throw new InvalidDataException("Bounded combined source context rejected.");
        RequireMsftEventInterval(lineage.Events);
        var dates = bars.Select(x => x.SessionDate).ToHashSet();
        for (var day = FinanceMsftDividendReplay.From; day <= FinanceMsftDividendReplay.To; day = day.AddDays(1))
            if (UsMarketCalendar.IsSession(day) && day != new DateOnly(2025, 1, 9) && !dates.Contains(day))
                throw new InvalidDataException("Required historical session unavailable; no fill-forward.");
        var strategy = new BuyAndHoldResearchStrategy();
        var config = new BacktestRunConfiguration([item.RevisionId], "research-no-features-v1", strategy.Identity,
            strategy.Parameters, DeterministicBacktestEngine.SimulationModel, BacktestCostModel.Conservative,
            100_000m, [FinanceMsftDividendReplay.Instrument], FinanceMsftDividendReplay.From, FinanceMsftDividendReplay.To,
            DeterministicBacktestEngine.SizingPolicy, 0, FinanceMsftDividendReplay.Contract, BacktestFillModel.NextSessionOpen)
        { CashDividendLineage = lineage };
        return DeterministicBacktestEngine.Run(config, strategy, bars, []);
    }

    // Reuses the existing hostile-OOXML validation and reads cached cells only. No formula evaluation.
    internal static ImmutableArray<BacktestCashDividend> ParseMsftDividendWorkbook(byte[] bytes)
    {
        using var stream = new MemoryStream(bytes, writable: false);
        // Only the exact issuer artifact may contain its three inert printer-settings parts.
        var pinnedArtifact = bytes.Length == 19_977 && FinanceMsftDividendReplay.Hash(bytes) == FinanceMsftDividendReplay.WorkbookHash;
        ValidateWorkbookPackage(stream, pinnedIssuerPrinterSettings: pinnedArtifact);
        using (var archive = new ZipArchive(stream, ZipArchiveMode.Read, leaveOpen: true))
            foreach (var entry in archive.Entries.Where(x => x.FullName.EndsWith(".xml", StringComparison.OrdinalIgnoreCase)))
            {
                using var xml = XmlReader.Create(entry.Open(), SafeXmlSettings());
                while (xml.Read())
                    if (xml.NodeType == XmlNodeType.Element && xml.LocalName == "f")
                        throw new InvalidDataException("Formulas are outside this issuer pilot.");
            }
        stream.Position = 0;
        using var workbook = new XLWorkbook(stream);
        if (workbook.Worksheets.Count != 3 || workbook.Worksheets.Any(x => x.CellsUsed().Any(c => c.HasFormula)))
            throw new InvalidDataException("Issuer workbook sheet shape rejected.");
        var sheet = workbook.Worksheet(1);
        var rows = sheet.RowsUsed().ToArray();
        string[] headers = ["Dividend Period", "Amount", "Announcement Date", "Ex-Dividend Date", "Record Date", "Payable Date"];
        if (rows.Length != 92 || rows.Any(x => x.LastCellUsed()!.Address.ColumnNumber != 6) ||
            !Enumerable.Range(1, 6).Select(i => rows[0].Cell(i).CachedValue.ToString(CultureInfo.InvariantCulture).Trim()).SequenceEqual(headers))
            throw new InvalidDataException("Issuer quarterly table shape rejected.");
        var events = rows.Skip(1).Select(row => new BacktestCashDividend(Date(row.Cell(3)), Date(row.Cell(4)),
            Date(row.Cell(5)), Date(row.Cell(6)), Amount(row.Cell(2)))).ToArray();
        if (events.Any(x => x.AmountPerShare <= 0 || x.AnnouncementDate > x.ExDate || x.ExDate > x.RecordDate || x.RecordDate > x.PayableDate) ||
            events.Select(x => x.ExDate).Distinct().Count() != events.Length)
            throw new InvalidDataException("Invalid or duplicated issuer cash event.");
        var selected = events.Where(x => x.ExDate >= FinanceMsftDividendReplay.From && x.ExDate <= FinanceMsftDividendReplay.To)
            .OrderBy(x => x.ExDate).ToImmutableArray();
        RequireMsftEventInterval(selected);
        return selected;

        static decimal Amount(IXLCell cell) => decimal.Parse(cell.CachedValue.ToString(CultureInfo.InvariantCulture), NumberStyles.Currency, CultureInfo.GetCultureInfo("en-US"));
        static DateOnly Date(IXLCell cell)
        {
            var value = cell.CachedValue;
            var date = value.IsDateTime ? value.GetDateTime() : value.IsNumber ? DateTime.FromOADate(value.GetNumber()) :
                DateTime.Parse(value.ToString(CultureInfo.InvariantCulture), CultureInfo.GetCultureInfo("en-US"));
            if (date.TimeOfDay != TimeSpan.Zero) throw new InvalidDataException("Issuer date must not contain a time.");
            return DateOnly.FromDateTime(date);
        }
    }

    private static void RequireMsftEventInterval(ImmutableArray<BacktestCashDividend> events)
    {
        if (events.Length != 34 || events[0].ExDate != new DateOnly(2017, 2, 14) || events[^1].ExDate != new DateOnly(2025, 5, 15) ||
            events.Min(x => x.PayableDate) != new DateOnly(2017, 3, 9) || events.Max(x => x.PayableDate) != new DateOnly(2025, 6, 12))
            throw new InvalidDataException("Exact 34-event interval required.");
    }

    internal List<BacktestMarketBar> ReadMsftPinnedPrices(SqliteConnection db, FinanceResearchDatasetItem item, out string snapshot)
    {
        var bars = ReadPinnedAlpacaPrices(db, item, _options.QuarantineDirectory, FinanceMsftDividendReplay.Instrument);
        snapshot = FinanceMsftDividendReplay.Hash(JsonSerializer.SerializeToUtf8Bytes(bars));
        return bars;
    }

    internal static List<BacktestMarketBar> ReadPinnedAlpacaPrices(SqliteConnection db, FinanceResearchDatasetItem item,
        string quarantineDirectory, string instrument)
    {
        var path = Path.Combine(quarantineDirectory, item.CandidateId, "artifact", "historical-receipt.json");
        var info = new FileInfo(path);
        if (info.LinkTarget is not null || info.Length is <= 0 or > 16_000_000)
            throw new InvalidDataException("Raw price custody unavailable.");
        var bytes = File.ReadAllBytes(path);
        if (FinanceMsftDividendReplay.Hash(bytes) != item.ArtifactSha256)
            throw new InvalidDataException("Pinned raw price receipt checksum mismatch.");
        using var artifact = JsonDocument.Parse(bytes);
        var root = artifact.RootElement;
        if (root.GetProperty("Provider").GetString() != "Alpaca" || root.GetProperty("Origin").GetString() != "AcquiredProviderHistory" ||
            root.GetProperty("Product").GetString() != AlpacaHistoricalResearchScope.Equity.Product ||
            root.GetProperty("Mapping").GetProperty("InstrumentId").GetProperty("Value").GetString() != instrument)
            throw new InvalidDataException("Raw source identity mismatch.");
        var source = new Dictionary<DateOnly, (decimal Open, decimal High, decimal Low, decimal Close, long Volume)>();
        var zone = TimeZoneInfo.FindSystemTimeZoneById("America/New_York");
        foreach (var page in root.GetProperty("Pages").EnumerateArray())
        {
            var payload = Convert.FromBase64String(page.GetProperty("PayloadBase64").GetString()!);
            using var json = JsonDocument.Parse(payload);
            if (json.RootElement.GetProperty("symbol").GetString() != item.Symbol) throw new InvalidDataException("Raw price symbol mismatch.");
            foreach (var bar in json.RootElement.GetProperty("bars").EnumerateArray())
            {
                var date = DateOnly.FromDateTime(TimeZoneInfo.ConvertTime(bar.GetProperty("t").GetDateTimeOffset(), zone).DateTime);
                source.Add(date, (bar.GetProperty("o").GetDecimal(), bar.GetProperty("h").GetDecimal(),
                    bar.GetProperty("l").GetDecimal(), bar.GetProperty("c").GetDecimal(), bar.GetProperty("v").GetInt64()));
            }
        }
        using var command = db.CreateCommand();
        command.CommandText = "SELECT session_date,open,high,low,close,volume FROM research_dataset_observations WHERE revision_id=$id ORDER BY session_date";
        command.Parameters.AddWithValue("$id", item.RevisionId);
        using var reader = command.ExecuteReader();
        var bars = new List<BacktestMarketBar>();
        while (reader.Read())
        {
            var date = DateOnly.ParseExact(reader.GetString(0), "yyyy-MM-dd", CultureInfo.InvariantCulture);
            var values = (decimal.Parse(reader.GetString(1), CultureInfo.InvariantCulture), decimal.Parse(reader.GetString(2), CultureInfo.InvariantCulture),
                decimal.Parse(reader.GetString(3), CultureInfo.InvariantCulture), decimal.Parse(reader.GetString(4), CultureInfo.InvariantCulture), reader.GetInt64(5));
            if (!source.Remove(date, out var raw) || values != raw) throw new InvalidDataException("Stored OHLCV differs from pinned receipt.");
            bars.Add(new(new(instrument), item.RevisionId, date, raw.Open, raw.Close,
                new(date.ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero), raw.Volume));
        }
        if (source.Count != 0) throw new InvalidDataException("Stored prices omit pinned receipt rows.");
        return bars;
    }

    internal void RetainMsftDividendArtifact(byte[] bytes, BacktestCashDividendLineage lineage)
    {
        FinanceMsftDividendReplay.RequireApprovedWorkbook(bytes);
        var id = FinanceMsftDividendReplay.Contract + "-" + FinanceMsftDividendReplay.WorkbookHash;
        var provenance = JsonSerializer.Serialize(lineage, ResearchJson);
        var candidate = new ExternalDatasetCandidate(id, "Microsoft Investor Relations", FinanceMsftDividendReplay.SourceUrl,
            "Microsoft", "Microsofts-Dividend-History.xlsx",
            new(DatasetLicenseClass.CompatibleOther, "Issuer-published dividend download; bounded private research",
                FinanceMsftDividendReplay.IssuerPage, new(2026, 12, 11), FinanceMsftDividendReplay.Evidence,
                DatasetEvidenceResult.Pass, true, "Microsoft Investor Relations"),
            provenance, DatasetPriceBasis.Raw, DatasetSurvivorshipBias.CurrentConstituentsOnly,
            OwnerRightsDecision: DatasetOwnerRightsDecision.ApprovedByOwner,
            OwnerRightsEvidence: "OWNER-DATA-FOUNDATION-2026-12-11", CanonicalProduct: FinanceMsftDividendReplay.Contract);
        using var db = new SqliteConnection(ConnectionString); db.Open();
        var existing = Scalar(db, "SELECT provenance FROM dataset_candidates WHERE candidate_id=$id", ("$id", id));
        if (existing is not null && existing != provenance) throw new InvalidDataException("Issuer custody lineage conflict.");
        Discover(candidate, "explicit-local-issuer-dividend-pilot");
        var target = _quarantine.RetainVerifiedPayload(id, candidate.OriginalFilename, bytes, FinanceMsftDividendReplay.WorkbookHash);
        EnsureArtifactRecorded(id, target);
        Exec(db, """
            UPDATE dataset_candidates SET state='ManualReviewRequired',mime_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
              compression='xlsx',downloaded_utc=$at,promotion_result='boundedCashDividendReplayOnly',
              manifest_json=$manifest WHERE candidate_id=$id AND state='Discovered'
            """, ("$at", lineage.AcquiredAtUtc.ToString("O", CultureInfo.InvariantCulture)),
            ("$manifest", provenance), ("$id", id));
    }
}
