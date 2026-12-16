using System.Net;
using System.Text;
using System.Text.Json;
using BigBrain.Api.Finance;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Configuration;

namespace BigBrain.Api.Tests;

public sealed class FinanceAlpacaHistoricalResearchCommandTests
{
    private static readonly string[] Args = [FinanceAlpacaHistoricalResearchCommand.Name, "SPY", "--acquire"];
    private sealed class Clock : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => new(2026, 12, 16, 12, 0, 0, TimeSpan.Zero);
    }
    private static IConfiguration Config(FinanceResearchDatasetTests.Fixture fixture, string? database = null, bool enabled = true) =>
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            [FinanceAlpacaHistoricalResearchCommand.EnableKey] = enabled.ToString(),
            [EodhdFinanceOptions.Section + ":DatabasePath"] = database ?? fixture.Market.DatabasePath,
            [FinanceDatasetOptions.Section + ":QuarantineDirectory"] = fixture.Options.QuarantineDirectory,
            [FinanceDatasetOptions.Section + ":MinimumFreeBytesAfterDownload"] = "0",
            [AlpacaDailyObservationOptions.Section + ":ApiKey"] = "fixtureKey",
            [AlpacaDailyObservationOptions.Section + ":ApiSecret"] = "fixtureSecret"
        }).Build();
    private sealed class Transport(string symbol = "SPY", bool fail = false, bool cancel = false) : HttpMessageHandler
    {
        internal int Calls { get; private set; }
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Calls++;
            Assert.Equal("data.alpaca.markets", request.RequestUri!.Host);
            Assert.Contains("/" + symbol + "/bars?", request.RequestUri.AbsoluteUri);
            Assert.Contains("feed=sip&adjustment=raw&asof=2026-12-03", request.RequestUri.Query);
            var from = symbol is "SPY" or "QQQ" or "IWM" or "DIA" or "ONEQ" ? "2016-01-04" : "2016-12-20";
            Assert.Contains("start=" + from + "T00%3A00%3A00Z", request.RequestUri.Query);
            Assert.Contains("end=" + (symbol is "DIA" or "ONEQ" ? "2026-12-15" : "2025-08-11") + "T00%3A00%3A00Z", request.RequestUri.Query);
            if (cancel) throw new OperationCanceledException("fixtureSecret /private/fixture");
            if (fail) throw new HttpRequestException("fixtureSecret /private/fixture");
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent("{\"symbol\":\"" + symbol + "\",\"bars\":[{\"t\":\"2024-03-08T05:00:00Z\",\"o\":100,\"h\":102,\"l\":99,\"c\":101,\"v\":1000}],\"next_page_token\":null}", Encoding.UTF8, "application/json")
            });
        }
    }
    private static Task<int> Run(string[] args, IConfiguration config, Transport transport, StringWriter output, CancellationToken token) =>
        FinanceAlpacaHistoricalResearchCommand.RunAsync(args, config, new Clock(), output, token, transport);
    private static string Claim(FinanceResearchDatasetTests.Fixture fixture, string symbol = "SPY") => fixture.Market.DatabasePath + ".alpaca-history-v1-" + symbol + ".claim";
    private static void Sql(FinanceResearchDatasetTests.Fixture fixture, string sql)
    {
        using var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = fixture.Market.DatabasePath }.ToString());
        c.Open(); using var cmd = c.CreateCommand(); cmd.CommandText = sql; cmd.ExecuteNonQuery();
    }
    private static string Snapshot(FinanceResearchDatasetTests.Fixture fixture)
    {
        using var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = fixture.Market.DatabasePath, Mode = SqliteOpenMode.ReadOnly }.ToString());
        c.Open(); using var cmd = c.CreateCommand();
        cmd.CommandText = "SELECT name FROM sqlite_master WHERE type='table' AND name NOT IN ('dataset_candidates','dataset_candidate_files','research_dataset_revisions','research_dataset_observations') ORDER BY name";
        var names = new List<string>(); using (var r = cmd.ExecuteReader()) while (r.Read()) names.Add(r.GetString(0));
        var snapshot = new StringBuilder();
        foreach (var name in names)
        {
            cmd.CommandText = "SELECT * FROM \"" + name.Replace("\"", "\"\"", StringComparison.Ordinal) + "\" ORDER BY rowid";
            using var r = cmd.ExecuteReader(); snapshot.Append(name);
            while (r.Read()) for (var i = 0; i < r.FieldCount; i++) snapshot.Append(JsonSerializer.Serialize(r.GetValue(i)));
        }
        cmd.CommandText = "SELECT * FROM dataset_candidates WHERE candidate_id='unrelated'";
        using (var r = cmd.ExecuteReader()) while (r.Read()) for (var i = 0; i < r.FieldCount; i++) snapshot.Append(JsonSerializer.Serialize(r.GetValue(i)));
        return snapshot.ToString();
    }

    [Theory]
    [InlineData("SPY")]
    [InlineData("QQQ")]
    [InlineData("IWM")]
    [InlineData("AAPL")]
    [InlineData("DIA")]
    [InlineData("ONEQ")]
    [InlineData("MSFT")]
    [InlineData("JPM")]
    [InlineData("JNJ")]
    [InlineData("XOM")]
    public async Task SuccessfulCommandIsResearchOnlyAndDurablyRejectsRepeat(string symbol)
    {
        using var f = new FinanceResearchDatasetTests.Fixture();
        var before = Snapshot(f);
        using var transport = new Transport(symbol); using var output = new StringWriter();
        Assert.Equal(0, await Run([Args[0], symbol, Args[2]], Config(f), transport, output, TestContext.Current.CancellationToken));
        Assert.Equal(before, Snapshot(f));
        var item = Assert.Single(f.Store.ResearchCatalog().Datasets);
        Assert.Equal(symbol, item.Symbol); Assert.False(item.CanonicalPromoted);
        Assert.Contains("DeterministicFixtureNotAcquiredMarketEvidence", item.Limitations);
        using var result = JsonDocument.Parse(output.ToString());
        Assert.Equal(3, result.RootElement.EnumerateObject().Count());
        Assert.Equal(1, result.RootElement.GetProperty("ObservationCount").GetInt32());
        var claim = File.ReadAllBytes(Claim(f, symbol));
        Assert.Equal("{\"Product\":\"" + AlpacaHistoricalResearchScope.ForSymbol(symbol).Product +
            "\",\"ProviderReference\":\"" + symbol + "\"}", Encoding.UTF8.GetString(claim));
        using var retry = new Transport(symbol); using var rejected = new StringWriter();
        Assert.Equal(1, await Run([Args[0], symbol, Args[2]], Config(f), retry, rejected, TestContext.Current.CancellationToken));
        Assert.Equal(0, retry.Calls); Assert.Equal(claim, File.ReadAllBytes(Claim(f, symbol)));
        Assert.Single(FinanceDatasetIntakeStore.OpenInitializedForHistoricalImport(f.Market, f.Options).ResearchCatalog().Datasets);
        Assert.DoesNotContain("fixtureSecret", output.ToString() + rejected);
        Assert.DoesNotContain(f.Market.DatabasePath, output.ToString() + rejected);
    }

    [Fact]
    public async Task InFlightUnrelatedWorkIsUntouchedAndDefaultConstructorStillRecovers()
    {
        using var f = new FinanceResearchDatasetTests.Fixture();
        Sql(f, """
            INSERT INTO acquisitions(provider_symbol,requested_from,requested_to,started_utc,completed_utc,outcome,rows,retries,reason)
            VALUES('fixture','2024-01-01','2024-01-02','fixture','', 'started',0,0,'fixture');
            INSERT INTO research_schedule_opportunities(opportunity_id,scheduler_version,research_date,due_utc,created_utc,state)
            VALUES('fixture','finance-research-scheduler-v1','2024-01-01','fixture','fixture','Started');
            INSERT INTO dataset_candidates(candidate_id,source,source_url,hosting_platform,filename,state,license_class,declared_license,license_evidence_url,license_retrieved_on,provenance,provenance_result,downloader_version,acquisition_method,updated_utc,cleanup_state)
            VALUES('unrelated','fixture','fixture','fixture','fixture.json','Downloading','Unknown','fixture','fixture','2024-01-01','fixture','Unknown','fixture','fixture','fixture','CleanupPending');
            """);
        var before = Snapshot(f);
        using var transport = new Transport(); using var output = new StringWriter();
        Assert.Equal(0, await Run(Args, Config(f), transport, output, TestContext.Current.CancellationToken));
        Assert.Equal(before, Snapshot(f));
        Assert.Throws<ArgumentException>(() => FinanceDatasetMaintenanceCommand.TryRun(["finance-research-backtest", "missing-revision"], Config(f)));
        Assert.Equal(before, Snapshot(f));
        _ = new FinanceDatasetIntakeStore(f.Market, f.Options);
        using var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = f.Market.DatabasePath }.ToString());
        c.Open(); using var cmd = c.CreateCommand(); cmd.CommandText = "SELECT state || ':' || cleanup_state FROM dataset_candidates WHERE candidate_id='unrelated'";
        Assert.Equal("Rejected:PayloadDeleted", cmd.ExecuteScalar());
    }

    [Theory]
    [InlineData("SPY", false)]
    [InlineData("SPY", true)]
    [InlineData("AAPL", false)]
    [InlineData("AAPL", true)]
    public async Task TransportFailureOrInterruptionRetainsClaimAndNeverRetries(string symbol, bool cancel)
    {
        using var f = new FinanceResearchDatasetTests.Fixture(); var before = Snapshot(f);
        string[] args = [Args[0], symbol, Args[2]];
        using var transport = new Transport(symbol, fail: !cancel, cancel: cancel); using var output = new StringWriter();
        Assert.Equal(1, await Run(args, Config(f), transport, output, TestContext.Current.CancellationToken)); Assert.Equal(1, transport.Calls);
        Assert.True(File.Exists(Claim(f, symbol))); Assert.Empty(f.Store.ResearchCatalog().Datasets);
        using var retry = new Transport(symbol);
        Assert.Equal(1, await Run(args, Config(f), retry, output, TestContext.Current.CancellationToken)); Assert.Equal(0, retry.Calls);
        Assert.Equal(before, Snapshot(f));
        Assert.DoesNotContain("fixtureSecret", output.ToString()); Assert.DoesNotContain("/private/fixture", output.ToString());
    }

    [Theory]
    [InlineData("SPY")]
    [InlineData("AAPL")]
    [InlineData("DIA")]
    [InlineData("ONEQ")]
    public async Task EmptyInterruptedClaimBlocksBeforeTransport(string symbol)
    {
        using var f = new FinanceResearchDatasetTests.Fixture(); File.WriteAllBytes(Claim(f, symbol), []);
        using var transport = new Transport(symbol); using var output = new StringWriter();
        Assert.Equal(1, await Run([Args[0], symbol, Args[2]], Config(f), transport, output, TestContext.Current.CancellationToken)); Assert.Equal(0, transport.Calls);
        Assert.Empty(File.ReadAllBytes(Claim(f, symbol))); Assert.Empty(f.Store.ResearchCatalog().Datasets);
    }

    [Fact]
    public async Task ClaimsAndRevisionsAreIndependentAcrossEtfAndFiveEquities()
    {
        using var f = new FinanceResearchDatasetTests.Fixture();
        var before = Snapshot(f);
        foreach (var symbol in new[] { "SPY", "AAPL", "MSFT", "JPM", "JNJ", "XOM" })
        {
            using var transport = new Transport(symbol); using var output = new StringWriter();
            Assert.Equal(0, await Run([Args[0], symbol, Args[2]], Config(f), transport, output, TestContext.Current.CancellationToken));
            Assert.Equal(1, transport.Calls); Assert.True(File.Exists(Claim(f, symbol)));
        }
        var items = f.Store.ResearchCatalog().Datasets;
        Assert.Equal(6, items.Count);
        Assert.Equal(6, items.Select(x => x.RevisionId).Distinct().Count());
        Assert.Equal(6, items.Select(x => x.DatasetId).Distinct().Count());
        Assert.Equal(before, Snapshot(f));
    }

    [Theory]
    [InlineData("missing")]
    [InlineData("table")]
    [InlineData("old")]
    [InlineData("future")]
    public async Task UninitializedDatabaseIsRejectedWithoutWritesOrClaim(string kind)
    {
        using var f = new FinanceResearchDatasetTests.Fixture();
        var database = kind == "missing" ? Path.Combine(Path.GetDirectoryName(f.Market.DatabasePath)!, "absent", "finance.db") : f.Market.DatabasePath;
        if (kind == "table") Sql(f, "DROP TABLE research_dataset_observations");
        if (kind == "old") Sql(f, $"DELETE FROM finance_schema_migrations WHERE version={FinanceSchemaMigrator.LatestVersion}");
        if (kind == "future") Sql(f, "INSERT INTO finance_schema_migrations VALUES(101,'unsupported','fixture')");
        var before = File.Exists(database) ? File.ReadAllBytes(database) : [];
        using var transport = new Transport(); using var output = new StringWriter();
        Assert.Equal(1, await Run(Args, Config(f, database), transport, output, TestContext.Current.CancellationToken)); Assert.Equal(0, transport.Calls);
        Assert.False(File.Exists(database + ".alpaca-history-v1-SPY.claim"));
        if (kind == "missing") Assert.False(Directory.Exists(Path.GetDirectoryName(database)));
        else Assert.Equal(before, File.ReadAllBytes(database));
    }

    [Theory]
    [InlineData("disabled")]
    [InlineData("symbol")]
    [InlineData("extra")]
    [InlineData("mode")]
    [InlineData("typo")]
    [InlineData("cancelled")]
    public async Task InvalidCommandScopeFailsBeforeSideEffects(string kind)
    {
        using var f = new FinanceResearchDatasetTests.Fixture();
        var args = kind switch
        {
            "symbol" => new[] { Args[0], "TSLA", Args[2] },
            "extra" => [.. Args, "--feed=iex"],
            "mode" => [Args[0], Args[1], "--preview"],
            "typo" => ["finance-alpaca-historical-typo", Args[1], Args[2]],
            _ => Args
        };
        Assert.True(FinanceAlpacaHistoricalResearchCommand.IsCommand(args));
        Assert.False(FinanceAlpacaHistoricalResearchCommand.IsCommand([]));
        Assert.False(FinanceAlpacaHistoricalResearchCommand.IsCommand(["finance-historical-run"]));
        using var transport = new Transport(); using var output = new StringWriter();
        Assert.Equal(1, await Run(args, Config(f, enabled: kind != "disabled"), transport, output, new(kind == "cancelled")));
        Assert.Equal(0, transport.Calls); Assert.False(File.Exists(Claim(f))); Assert.Empty(f.Store.ResearchCatalog().Datasets);
    }
}
