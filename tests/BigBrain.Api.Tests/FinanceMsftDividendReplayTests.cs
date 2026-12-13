using System.Collections.Immutable;
using System.IO.Compression;
using System.Net;
using System.Text;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using ClosedXML.Excel;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Configuration;

namespace BigBrain.Api.Tests;

// All prices, workbook cells and timestamps are generated; no issuer artifact or production reads.
public sealed class FinanceMsftDividendReplayTests
{
    private static readonly DateTimeOffset Acquired = new(2026, 12, 11, 12, 0, 0, TimeSpan.Zero);
    private static DateOnly Session(DateOnly day) { while (!UsMarketCalendar.IsSession(day)) day = day.AddDays(1); return day; }
    private static ImmutableArray<BacktestCashDividend> Events() => Enumerable.Range(0, 34).Select(i =>
    {
        var ex = Session(new DateOnly(2017, 2, 14).AddMonths(i * 3));
        if (i == 33) ex = new(2025, 5, 15);
        return new BacktestCashDividend(ex.AddDays(-30), ex, ex, i == 0 ? new(2017, 3, 9) : i == 33 ? new(2025, 6, 12) : Session(ex.AddDays(23)), 0.5m);
    }).ToImmutableArray();
    private static byte[] Workbook(Action<XLWorkbook>? modify = null)
    {
        using var workbook = new XLWorkbook(); var sheet = workbook.AddWorksheet("Quarterly");
        string[] headers = ["Dividend Period", "Amount", "Announcement Date", "Ex-Dividend Date", "Record Date", "Payable Date"];
        for (var c = 0; c < headers.Length; c++) sheet.Cell(1, c + 1).Value = headers[c];
        var older = Enumerable.Range(0, 57).Select(i => new DateOnly(2002, 2, 14).AddMonths(i * 3))
            .Select(x => new BacktestCashDividend(x.AddDays(-30), x, x, x.AddDays(23), .25m));
        var row = 2;
        foreach (var e in older.Concat(Events()).Reverse())
        {
            sheet.Cell(row, 1).Value = "fixture-quarter"; sheet.Cell(row, 2).Value = e.AmountPerShare;
            sheet.Cell(row, 3).Value = e.AnnouncementDate.ToDateTime(TimeOnly.MinValue); sheet.Cell(row, 4).Value = e.ExDate.ToDateTime(TimeOnly.MinValue);
            sheet.Cell(row, 5).Value = e.RecordDate.ToDateTime(TimeOnly.MinValue); sheet.Cell(row++, 6).Value = e.PayableDate.ToDateTime(TimeOnly.MinValue);
        }
        workbook.AddWorksheet("Ancient annual").Cell(1, 1).Value = "fixture only";
        workbook.AddWorksheet("Ancient special").Cell(1, 1).Value = "fixture only";
        modify?.Invoke(workbook);
        using var output = new MemoryStream(); workbook.SaveAs(output); return output.ToArray();
    }

    [Fact]
    public void CachedValuesRetainExact34EventsAndProductionHashNeverAcceptsFixtures()
    {
        var bytes = Workbook();
        Assert.Equal(Events(), FinanceDatasetIntakeStore.ParseMsftDividendWorkbook(bytes));
        Assert.Throws<InvalidDataException>(() => FinanceMsftDividendReplay.RequireApprovedWorkbook(bytes));
        Assert.Throws<InvalidDataException>(() => FinanceMsftDividendReplay.RequireApprovedWorkbook(new byte[19_977]));
    }

    [Theory]
    [InlineData("formula")]
    [InlineData("ancient-formula")]
    [InlineData("missing-row")]
    [InlineData("duplicate-event")]
    [InlineData("negative-amount")]
    [InlineData("invalid-date")]
    [InlineData("wrong-header")]
    [InlineData("missing-sheet")]
    [InlineData("missing-event")]
    public void InvalidWorkbookFailsClosed(string kind)
    {
        var bytes = Workbook(w =>
        {
            var s = w.Worksheet(1);
            switch (kind)
            {
                case "formula": s.Cell(2, 2).FormulaA1 = "1+1"; break;
                case "ancient-formula": w.Worksheet(3).Cell(1, 1).FormulaA1 = "1+1"; break;
                case "missing-row": s.Row(91).Delete(); break;
                case "duplicate-event": for (var c = 2; c <= 6; c++) s.Cell(3, c).Value = s.Cell(2, c).Value; break;
                case "negative-amount": s.Cell(2, 2).Value = -1; break;
                case "invalid-date": s.Cell(2, 3).Value = new DateTime(2030, 1, 1); break;
                case "wrong-header": s.Cell(1, 2).Value = "Close"; break;
                case "missing-sheet": w.Worksheet(3).Delete(); break;
                case "missing-event": for (var c = 3; c <= 6; c++) s.Cell(2, c).Value = new DateTime(2026, 1, 1); break;
            }
        });
        Assert.Throws<InvalidDataException>(() => FinanceDatasetIntakeStore.ParseMsftDividendWorkbook(bytes));
    }

    [Theory]
    [InlineData("xl/vbaProject.bin", "macro")]
    [InlineData("xl/printerSettings/printerSettings1.bin", "unqualified printer settings")]
    [InlineData("xl/externalLinks/externalLink1.xml", "<externalLink/>")]
    [InlineData("../outside.xml", "<outside/>")]
    [InlineData("xl/_rels/evil.rels", "<Relationships><Relationship TargetMode='External' Target='https://invalid.example'/></Relationships>")]
    public void UnsafePackageRejectedBeforeClosedXml(string name, string content)
    {
        using var stream = new MemoryStream(); stream.Write(Workbook());
        using (var zip = new ZipArchive(stream, ZipArchiveMode.Update, true))
        { using var writer = new StreamWriter(zip.CreateEntry(name).Open()); writer.Write(content); }
        Assert.Throws<InvalidDataException>(() => FinanceDatasetIntakeStore.ParseMsftDividendWorkbook(stream.ToArray()));
    }

    private static BacktestMarketBar[] Bars()
    {
        var result = new List<BacktestMarketBar>();
        for (var d = FinanceMsftDividendReplay.From; d <= FinanceMsftDividendReplay.To; d = d.AddDays(1))
            if (UsMarketCalendar.IsSession(d) && d != new DateOnly(2025, 1, 9))
                result.Add(new(new(FinanceMsftDividendReplay.Instrument), FinanceMsftDividendReplay.PriceRevision, d, 100, 100,
                    new(d.ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero), 1000));
        return result.ToArray();
    }

    private static BacktestCashDividendLineage Lineage(BacktestMarketBar[] bars) => new(BacktestCashDividendLineage.CurrentVersion,
        FinanceMsftDividendReplay.Instrument, FinanceMsftDividendReplay.PriceRevision, FinanceMsftDividendReplay.SourceUrl,
        FinanceMsftDividendReplay.WorkbookHash, Acquired, FinanceMsftDividendReplay.Hash(JsonSerializer.SerializeToUtf8Bytes(bars)),
        FinanceMsftDividendReplay.Evidence, Events());

    private static async Task<FinanceResearchDatasetItem> Item(FinanceResearchDatasetTests.Fixture fixture)
    {
        using var transport = new Transport(); using var intake = new AlpacaHistoricalResearchIntake(
            new() { ApiKey = "fixture", ApiSecret = "fixture" }, new Clock(), true, transport);
        var (catalog, mapping) = FinanceAlpacaHistoricalResearchCommand.Identity("MSFT");
        var receipt = await intake.AcquireOnceAsync(catalog, mapping, new(2024, 3, 8), new(2024, 3, 11),
            FinanceAlpacaHistoricalResearchCommand.Policy("MSFT"), TestContext.Current.CancellationToken);
        var item = fixture.Store.StoreAlpacaHistoricalResearch(receipt);
        // Symbolic pinned identities for pure admission tests; these bytes cannot pass production artifact validation.
        return item with
        {
            RevisionId = FinanceMsftDividendReplay.PriceRevision,
            CandidateId = FinanceMsftDividendReplay.PriceRevision,
            ArtifactSha256 = FinanceMsftDividendReplay.PriceRevision[19..],
            DatasetFingerprint = FinanceMsftDividendReplay.PriceRevision[19..],
            ObservationCount = 2170,
            CoverageFrom = "2016-12-20",
            CoverageTo = "2025-08-08"
        };
    }

    [Fact]
    public async Task OnlyCombinedContextRunsAndNativePersistenceIsIdempotentWhileRawRemainsIneligible()
    {
        using var f = new FinanceResearchDatasetTests.Fixture(); var item = await Item(f); var bars = Bars();
        Assert.Equal(2170, bars.Length);
        var before = JsonSerializer.Serialize(f.Store.ResearchCatalog().Datasets);
        var raw = Assert.Single(f.Store.ResearchCatalog().Datasets);
        Assert.Throws<InvalidOperationException>(() => f.Store.RunBoundedResearchBacktest(raw.RevisionId));
        var result = FinanceDatasetIntakeStore.EvaluateMsftDividendReplay(item, bars, Lineage(bars));
        // Captured on main 280dd390 using generated prices/events only, never the actual issuer artifact.
        var identity = result.RunId + "|" + result.Checksum + "|" +
            FinanceMsftDividendReplay.Hash(JsonSerializer.SerializeToUtf8Bytes(result, JsonSerializerOptions.Web));
        Assert.Equal("backtest-cb08e6650d45b633|sha256:9d71eba171529328ecf6189ca4aae7118788dc7f18fb9502319ee14c975ac90d|4febef39665d3257b93675611684ca2e6431e0dddae173cfd60d29b66982cf1a", identity);
        Assert.Single(result.Fills); Assert.Equal(34, result.Events.Count(x => x.Type == "DIVIDEND_PAYMENT"));
        using var db = new SqliteConnection($"Data Source={f.Market.DatabasePath}"); db.Open();
        Assert.True(FinanceBacktestPersistence.PersistBacktest(db, result));
        Assert.False(FinanceBacktestPersistence.PersistBacktest(db, result));
        Assert.Equal(before, JsonSerializer.Serialize(f.Store.ResearchCatalog().Datasets));
        var stored = new EodhdMarketMemory(f.Market).BacktestResult(result.RunId)!;
        Assert.Equal(result.Checksum, DeterministicBacktestEngine.Run(stored.Configuration, new BuyAndHoldResearchStrategy(), bars, []).Checksum);
    }

    [Theory]
    [InlineData("symbol")]
    [InlineData("revision")]
    [InlineData("rights")]
    [InlineData("venue")]
    [InlineData("count")]
    [InlineData("hash")]
    [InlineData("source-url")]
    [InlineData("snapshot")]
    [InlineData("missing-event")]
    [InlineData("missing-session")]
    [InlineData("settlement-v2")]
    public async Task ExactSourceAndContextRestrictionsFailClosed(string failure)
    {
        using var f = new FinanceResearchDatasetTests.Fixture(); var item = await Item(f); var bars = Bars(); var lineage = Lineage(bars);
        if (failure == "settlement-v2") lineage = lineage with { Version = BacktestCashDividendLineage.SessionSettlementVersion };
        item = failure switch
        {
            "symbol" => item with { Symbol = "AAPL" },
            "revision" => item with { RevisionId = "other" },
            "rights" => item with { ExternalRights = "Unknown" },
            "venue" => item with { VenueClaim = "XNYS" },
            "count" => item with { ObservationCount = 2169 },
            "hash" => item with { ArtifactSha256 = new string('a', 64) },
            _ => item
        };
        if (failure == "source-url") lineage = lineage with { SourceUrl = "fixture:other" };
        if (failure == "snapshot") lineage = lineage with { PriceSnapshotSha256 = new string('a', 64) };
        if (failure == "missing-event") lineage = lineage with { Events = lineage.Events.RemoveAt(2) };
        if (failure == "missing-session") bars = bars.Skip(1).ToArray();
        Assert.Throws<InvalidDataException>(() => FinanceDatasetIntakeStore.EvaluateMsftDividendReplay(item, bars, lineage));
    }

    [Theory]
    [InlineData("missing-schema")]
    [InlineData("unsupported-schema")]
    [InlineData("missing-source")]
    public void MaintenanceRefusalDoesNotRecoverUnrelatedWorkOrCreateStorage(string failure)
    {
        using var f = new FinanceResearchDatasetTests.Fixture();
        using var db = new SqliteConnection($"Data Source={f.Market.DatabasePath}"); db.Open();
        using var sql = db.CreateCommand(); sql.CommandText = """
            INSERT INTO acquisitions(provider_symbol,requested_from,requested_to,started_utc,completed_utc,outcome,rows,retries,reason)
            VALUES('fixture','2024-01-01','2024-01-02','fixture','','started',0,0,'fixture');
            INSERT INTO dataset_candidates(candidate_id,source,source_url,hosting_platform,filename,state,license_class,declared_license,license_evidence_url,license_retrieved_on,provenance,provenance_result,downloader_version,acquisition_method,updated_utc,cleanup_state)
            VALUES('unrelated','fixture','fixture','fixture','fixture','Downloading','Unknown','fixture','fixture','2024-01-01','fixture','Unknown','fixture','fixture','fixture','CleanupPending');
            """; sql.ExecuteNonQuery();
        if (failure == "unsupported-schema") { sql.CommandText = "UPDATE finance_schema_migrations SET version=101 WHERE version=99"; sql.ExecuteNonQuery(); }
        var path = failure == "missing-schema" ? f.Market.DatabasePath + ".absent" : f.Market.DatabasePath;
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            [EodhdFinanceOptions.Section + ":DatabasePath"] = path,
            [FinanceDatasetOptions.Section + ":QuarantineDirectory"] = f.Options.QuarantineDirectory
        }).Build();
        using var output = new StringWriter();
        Assert.Equal(1, FinanceMsftDividendReplay.Run([FinanceMsftDividendReplay.Command, "fixture-not-read.xlsx", "--acquired-utc", Acquired.ToString("O")], config, new Clock(), output));
        sql.CommandText = "SELECT outcome FROM acquisitions WHERE provider_symbol='fixture'"; Assert.Equal("started", sql.ExecuteScalar());
        sql.CommandText = "SELECT state||':'||cleanup_state FROM dataset_candidates WHERE candidate_id='unrelated'"; Assert.Equal("Downloading:CleanupPending", sql.ExecuteScalar());
        sql.CommandText = "SELECT COUNT(*) FROM backtest_runs"; Assert.Equal(0L, sql.ExecuteScalar());
        if (failure == "missing-schema") Assert.False(File.Exists(path));
        Assert.DoesNotContain(path, output.ToString()); Assert.DoesNotContain("fixture-not-read", output.ToString());
    }

    [Fact]
    public void QuarantineCustodyIsChecksummedIdempotentAndNeverRepairsConflictingBytes()
    {
        using var f = new FinanceResearchDatasetTests.Fixture(); var bytes = Workbook();
        var hash = FinanceMsftDividendReplay.Hash(bytes); var custody = new FinanceDatasetQuarantine(f.Options);
        var path = custody.PrepareDownloadPath("synthetic-issuer", "fixture.xlsx");
        File.WriteAllBytes(path + ".partial", [1, 2, 3]);
        Assert.Equal(path, custody.RetainVerifiedPayload("synthetic-issuer", "fixture.xlsx", bytes, hash));
        Assert.False(File.Exists(path + ".partial"));
        Assert.Equal(bytes, File.ReadAllBytes(path)); var stamp = File.GetLastWriteTimeUtc(path);
        Assert.Equal(path, custody.RetainVerifiedPayload("synthetic-issuer", "fixture.xlsx", bytes, hash));
        Assert.Equal(stamp, File.GetLastWriteTimeUtc(path));
        Assert.Throws<InvalidDataException>(() => custody.RetainVerifiedPayload("synthetic-other", "fixture.xlsx", bytes, new string('a', 64)));
        File.WriteAllBytes(path, [1, 2, 3]);
        Assert.Throws<InvalidDataException>(() => custody.RetainVerifiedPayload("synthetic-issuer", "fixture.xlsx", bytes, hash));
        Assert.Equal(new byte[] { 1, 2, 3 }, File.ReadAllBytes(path));
        Assert.Single(Directory.GetFiles(f.Options.QuarantineDirectory, "*", SearchOption.AllDirectories));
    }

    [Theory]
    [InlineData("valid")]
    [InlineData("high-mismatch")]
    [InlineData("missing-row")]
    [InlineData("hash-mismatch")]
    [InlineData("fixture-origin")]
    public async Task RawReceiptComparisonChecksEveryStoredOhlcvFieldAndDate(string failure)
    {
        using var f = new FinanceResearchDatasetTests.Fixture(); _ = await Item(f);
        var item = Assert.Single(f.Store.ResearchCatalog().Datasets);
        var path = Path.Combine(f.Options.QuarantineDirectory, item.CandidateId, "artifact", "historical-receipt.json");
        // Fabricated envelope for reader characterization only; it cannot pass the production pinned hash/ID.
        var json = System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllBytes(path))!;
        if (failure != "fixture-origin") json["Origin"] = "AcquiredProviderHistory";
        var bytes = JsonSerializer.SerializeToUtf8Bytes(json); File.WriteAllBytes(path, bytes);
        item = item with { ArtifactSha256 = FinanceMsftDividendReplay.Hash(bytes) };
        if (failure == "hash-mismatch") item = item with { ArtifactSha256 = new string('a', 64) };
        using var db = new SqliteConnection($"Data Source={f.Market.DatabasePath}"); db.Open();
        if (failure is "high-mismatch" or "missing-row")
        {
            using var command = db.CreateCommand();
            command.CommandText = failure == "high-mismatch"
                ? "UPDATE research_dataset_observations SET high='999' WHERE session_date='2024-03-08'"
                : "DELETE FROM research_dataset_observations WHERE session_date='2024-03-08'";
            command.ExecuteNonQuery();
        }
        if (failure == "valid")
        {
            var bars = f.Store.ReadMsftPinnedPrices(db, item, out var checksum);
            Assert.Equal(2, bars.Count); Assert.Equal(64, checksum.Length);
            Assert.All(bars, x => Assert.Equal(100m, x.Open));
        }
        else Assert.Throws<InvalidDataException>(() => f.Store.ReadMsftPinnedPrices(db, item, out _));
    }

    private sealed class Clock : TimeProvider { public override DateTimeOffset GetUtcNow() => Acquired; }
    private sealed class Transport : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken token) => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
        {
            Content = new StringContent("{\"symbol\":\"MSFT\",\"bars\":[{\"t\":\"2024-03-08T05:00:00Z\",\"o\":100,\"h\":102,\"l\":99,\"c\":101,\"v\":1000},{\"t\":\"2024-03-11T04:00:00Z\",\"o\":100,\"h\":102,\"l\":99,\"c\":101,\"v\":1000}],\"next_page_token\":null}", Encoding.UTF8, "application/json")
        });
    }
}
