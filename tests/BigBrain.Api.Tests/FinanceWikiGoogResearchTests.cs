using System.Globalization;
using System.Text;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Tests;

// Generated prices only; neither the retained WIKI artifact nor production storage is opened.
public sealed class FinanceWikiGoogResearchTests
{
    private static readonly DateTimeOffset Inspected = new(2026, 12, 12, 12, 0, 0, TimeSpan.Zero);
    private const string Header = "ticker,date,open,high,low,close,volume,ex-dividend,split_ratio,adj. open,adj. high,adj. low,adj. close,adj. volume\n";
    private static string Row(string symbol, DateOnly date) =>
        $"{symbol},{date:yyyy-MM-dd},100.1250,103.7500,99.2500,102.5000,1000.0000,0.0,1.0,1,2,1,2,9999";
    private static string Source()
    {
        var lines = new List<string>();
        for (var i = 0; i < 5; i++) lines.Add(Row("GOOG", new DateOnly(2014, 3, 24).AddDays(i)));
        var dates = Enumerable.Range(0, WikiGoogResearchIntake.SourceEnd.DayNumber - WikiGoogResearchIntake.Listed.DayNumber)
            .Select(i => WikiGoogResearchIntake.Listed.AddDays(i)).Where(UsMarketCalendar.IsSession).Take(684).ToList();
        dates.Add(WikiGoogResearchIntake.SourceEnd);
        Assert.Equal(685, dates.Count);
        lines.AddRange(dates.Select(date => Row("GOOG", date)));
        for (var i = 0; i < 748; i++) lines.Add(Row("GOOGL", new DateOnly(2014, 1, 2).AddDays(i)));
        lines.Add(Row("AAPL", new(2014, 4, 3)));
        return Header + string.Join('\n', lines) + "\n";
    }
    private static WikiGoogResearchReceipt Prepare(string? source = null)
    {
        using var stream = new MemoryStream(Encoding.UTF8.GetBytes(source ?? Source()));
        return WikiGoogResearchIntake.PrepareFixture(stream, Inspected);
    }

    [Fact]
    public void SelectionPreservesRawNumbersAndSourceRowsAndStopsBeforeSuccessor()
    {
        var source = Source();
        var receipt = Prepare(source);
        Assert.Equal(5, receipt.PreListingExcluded);
        Assert.Equal(685, receipt.Rows.Length + receipt.SuccessorRowsDeferred);
        Assert.Equal(WikiGoogResearchIntake.Listed, receipt.Rows[0].Date);
        Assert.Equal(new DateOnly(2015, 10, 1), receipt.Rows[^1].Date);
        Assert.Equal(7, receipt.Rows[0].SourceRow);
        Assert.All(receipt.Rows, row =>
        {
            Assert.Equal(source.Split('\n')[row.SourceRow - 1], row.SourceText);
            Assert.Equal(100.1250m, row.Open);
            Assert.Equal(102.5000m, row.Close);
            Assert.Equal(1000, row.Volume);
            Assert.True(row.Date < WikiGoogResearchIntake.Successor);
        });
        Assert.Equal(receipt.Rows.Length, receipt.Normalized.Bars.Length);
        Assert.All(receipt.Normalized.Bars, bar =>
        {
            Assert.Equal(PriceAdjustment.Raw, bar.Adjustment);
            Assert.Equal(Inspected, bar.Provenance.RetrievedAtUtc);
            Assert.Equal(100.1250m, bar.Open.Value);
            Assert.Equal(WikiGoogResearchIntake.Provider, bar.Provenance.Provider);
        });
        Assert.Empty(receipt.Normalized.CorporateActions);
        using var json = JsonDocument.Parse(receipt.Artifact.ToArray());
        Assert.Equal(685, json.RootElement.GetProperty("AcceptedShapeRows").GetInt32());
        Assert.Equal(748, json.RootElement.GetProperty("SourceGooglRows").GetInt32());
        Assert.Equal("DeterministicFixture", json.RootElement.GetProperty("Origin").GetString());
        Assert.DoesNotContain("GOOGL,", Encoding.UTF8.GetString(receipt.Artifact.AsSpan()));
        Assert.DoesNotContain("GOOG,2015-10-02", Encoding.UTF8.GetString(receipt.Artifact.AsSpan()));
        Assert.DoesNotContain("GOOG,2014-03-24", Encoding.UTF8.GetString(receipt.Artifact.AsSpan()));
        Assert.Equal(receipt.ArtifactSha256, Prepare(source).ArtifactSha256);
    }

    [Fact]
    public void RealEntryRejectsSyntheticBytesEvenWithExactRowCounts()
    {
        using var stream = new MemoryStream(Encoding.UTF8.GetBytes(Source()));
        Assert.Throws<InvalidDataException>(() => WikiGoogResearchIntake.PrepareRetained(stream, Inspected));
    }

    [Theory]
    [InlineData("duplicate")]
    [InlineData("invalidPrice")]
    [InlineData("nonPositive")]
    [InlineData("zeroVolume")]
    [InlineData("fractionalVolume")]
    [InlineData("dividend")]
    [InlineData("split")]
    [InlineData("missingGoogl")]
    [InlineData("missingPreListing")]
    [InlineData("outOfRange")]
    [InlineData("schema")]
    [InlineData("successorInvalidPrice")]
    public void UncertainSourceFailsClosed(string kind)
    {
        var source = Source(); var first = Row("GOOG", WikiGoogResearchIntake.Listed);
        source = kind switch
        {
            "duplicate" => source + first + "\n",
            "invalidPrice" => source.Replace(first, first.Replace("103.7500", "98"), StringComparison.Ordinal),
            "nonPositive" => source.Replace(first, first.Replace("99.2500", "0"), StringComparison.Ordinal),
            "zeroVolume" => source.Replace(first, first.Replace("1000.0000", "0"), StringComparison.Ordinal),
            "fractionalVolume" => source.Replace(first, first.Replace("1000.0000", "1.5"), StringComparison.Ordinal),
            "dividend" => source.Replace(first, first.Replace(",0.0,1.0,", ",2.0,1.0,"), StringComparison.Ordinal),
            "split" => source.Replace(first, first.Replace(",0.0,1.0,", ",0.0,2.0,"), StringComparison.Ordinal),
            "missingGoogl" => source.Replace(Row("GOOGL", new(2014, 1, 2)) + "\n", "", StringComparison.Ordinal),
            "missingPreListing" => source.Replace(Row("GOOG", new(2014, 3, 24)) + "\n", "", StringComparison.Ordinal),
            "outOfRange" => source.Replace("GOOG,2016-12-19", "GOOG,2016-12-20", StringComparison.Ordinal),
            "schema" => source.Replace("split_ratio", "unknown", StringComparison.Ordinal),
            "successorInvalidPrice" => source.Replace(Row("GOOG", WikiGoogResearchIntake.Successor), Row("GOOG", WikiGoogResearchIntake.Successor).Replace("103.7500", "98"), StringComparison.Ordinal),
            _ => throw new InvalidOperationException()
        };
        Assert.ThrowsAny<Exception>(() => Prepare(source));
    }

    [Fact]
    public void NativeResearchIsImmutablePurposeLimitedAndDoesNotTouchCanonicalMemory()
    {
        using var db = new FinanceMarketObservationTests.Database();
        _ = FinanceHistoricalResearchTests.Seed(db);
        var options = new FinanceDatasetOptions { QuarantineDirectory = Path.Combine(Path.GetDirectoryName(db.Path)!, "goog-quarantine"), MinimumFreeBytesAfterDownload = 0 };
        var market = new EodhdFinanceOptions { DatabasePath = db.Path };
        var store = new FinanceDatasetIntakeStore(market, options);
        var canonicalBefore = Snapshot(db.Path, "observations", "revisions", "revision_price_capabilities");
        var originalBefore = Snapshot(db.Path, "dataset_candidates");
        var universe = JsonSerializer.Serialize(EodhdCatalog.Watchlist);
        var receipt = Prepare();
        var item = store.StoreWikiGoogResearch(receipt);
        Assert.False(item.CanonicalPromoted);
        Assert.Equal("Pass", item.ExternalRights);
        Assert.Equal("Raw", item.PriceBasisClaim);
        Assert.Equal(WikiGoogResearchIntake.OwnerEvidence, item.OwnerDecisionEvidence);
        Assert.Contains(WikiGoogResearchIntake.ListingEvidence, item.HistoricalIdentityEvidence);
        Assert.All(item.Capabilities, capability => Assert.Equal(
            capability.Purpose is ResearchDatasetPurpose.BoundedHistoricalBacktest or ResearchDatasetPurpose.ExploratoryStatistics
                ? ResearchEligibilityState.EligibleWithLimitations : ResearchEligibilityState.Ineligible, capability.State));
        var result = store.RunBoundedResearchBacktest(item.RevisionId);
        Assert.NotEmpty(result.Fills);
        Assert.Equal(BacktestCostModel.Conservative, result.Configuration.CostModel);
        Assert.Equal(BacktestFillModel.NextSessionOpen, result.Configuration.FillModel);
        Assert.All(result.Fills, fill => Assert.True(fill.FillSession > fill.IntentSession));
        Assert.Equal(receipt.Rows[0].Date, result.Configuration.From);
        Assert.Equal(receipt.Rows[^1].Date, result.Configuration.To);
        Assert.Equal("RESEARCH:GOOGLE-INC-CLASS-C:20140403-20151001", Assert.Single(result.Configuration.Universe));
        var sourceLimits = Assert.IsType<ResearchDatasetLineage>(result.Configuration.ResearchDatasetLineage).Limitations;
        Assert.Contains("DeterministicFixtureNotAcquiredMarketEvidence", sourceLimits);
        Assert.Contains("NoGoogleFinanceEquivalenceOrSourceStitching", sourceLimits);
        Assert.Contains("RawPricesNoTotalReturn", sourceLimits);
        Assert.Equal(result.Checksum, store.RunBoundedResearchBacktest(item.RevisionId).Checksum);
        var reopened = FinanceDatasetIntakeStore.OpenInitializedForHistoricalImport(market, options);
        Assert.Equal(item.RevisionId, reopened.StoreWikiGoogResearch(receipt).RevisionId);
        Assert.Equal(result.Checksum, reopened.RunBoundedResearchBacktest(item.RevisionId).Checksum);
        Assert.Equal(1L, db.Scalar("SELECT COUNT(*) FROM research_dataset_revisions"));
        Assert.Equal(1L, db.Scalar("SELECT COUNT(*) FROM backtest_runs"));
        Assert.Equal(canonicalBefore, Snapshot(db.Path, "observations", "revisions", "revision_price_capabilities"));
        Assert.Equal(originalBefore, Snapshot(db.Path, "dataset_candidates", excludeGoog: true));
        Assert.Equal(universe, JsonSerializer.Serialize(EodhdCatalog.Watchlist));
        var artifact = Assert.Single(Directory.GetFiles(options.QuarantineDirectory, "*", SearchOption.AllDirectories));
        Assert.Equal(receipt.Artifact.ToArray(), File.ReadAllBytes(artifact));
    }

    private static string Snapshot(string database, params string[] tables) => Snapshot(database, tables, false);
    private static string Snapshot(string database, string table, bool excludeGoog) => Snapshot(database, [table], excludeGoog);
    private static string Snapshot(string database, string[] tables, bool excludeGoog)
    {
        using var db = new SqliteConnection($"Data Source={database}"); db.Open();
        var result = new StringBuilder();
        foreach (var table in tables)
        {
            using var command = db.CreateCommand();
            command.CommandText = "SELECT * FROM " + table + (excludeGoog ? " WHERE candidate_id NOT LIKE 'wiki-goog-research-%'" : "") + " ORDER BY rowid";
            using var reader = command.ExecuteReader();
            while (reader.Read())
                for (var i = 0; i < reader.FieldCount; i++) result.Append(JsonSerializer.Serialize(reader.GetValue(i))).Append('|');
        }
        return result.ToString();
    }
}
