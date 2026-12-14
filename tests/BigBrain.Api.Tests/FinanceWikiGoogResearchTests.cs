using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Configuration;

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
    private static WikiGoogResearchReceipt Prepare(string? source = null, bool successor = false)
    {
        using var stream = new MemoryStream(Encoding.UTF8.GetBytes(source ?? Source()));
        return successor ? WikiGoogResearchIntake.PrepareSuccessorFixture(stream, Inspected) : WikiGoogResearchIntake.PrepareFixture(stream, Inspected);
    }

    [Fact]
    public void AcceptedPreSuccessorBytesAndBacktestRemainExact()
    {
        using var db = new FinanceMarketObservationTests.Database();
        var store = new FinanceDatasetIntakeStore(new() { DatabasePath = db.Path },
            new() { QuarantineDirectory = Path.Combine(Path.GetDirectoryName(db.Path)!, "regression"), MinimumFreeBytesAfterDownload = 0 });
        var receipt = Prepare();
        var item = store.StoreWikiGoogResearch(receipt);
        var result = store.RunBoundedResearchBacktest(item.RevisionId);
        Assert.Equal(378, receipt.Rows.Length);
        Assert.Equal(307, receipt.SuccessorRowsDeferred);
        Assert.Equal("beff377861eb526bb2284a3a3d79a678206f0b4510882968e31eace27a58154b", receipt.ArtifactSha256);
        Assert.Equal("d46916b8ccd4b3c00b11bb516089e43fcb655f5f660d9ac31c69e1e257b8e492",
            Convert.ToHexStringLower(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(receipt.Normalized))));
        Assert.Equal("wiki-goog-research-beff377861eb526bb2284a3a3d79a678206f0b4510882968e31eace27a58154b", item.RevisionId);
        Assert.Equal("backtest-2da0659034900e22", result.RunId);
        Assert.Equal("sha256:4295b96494a163d50cd4aa5539ce74bbbcfdc79ab2242001600bb88d913594e8", result.Checksum);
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
        stream.Position = 0;
        Assert.Throws<InvalidDataException>(() => WikiGoogResearchIntake.PrepareSuccessorRetained(stream, Inspected));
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
        Assert.ThrowsAny<Exception>(() => Prepare(source, successor: true));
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

    [Fact]
    public void SuccessorIsSeparateImmutablePublicDomainResearchWithOriginalUnchanged()
    {
        using var db = new FinanceMarketObservationTests.Database();
        _ = FinanceHistoricalResearchTests.Seed(db);
        var options = new FinanceDatasetOptions { QuarantineDirectory = Path.Combine(Path.GetDirectoryName(db.Path)!, "successor"), MinimumFreeBytesAfterDownload = 0 };
        var market = new EodhdFinanceOptions { DatabasePath = db.Path };
        var store = new FinanceDatasetIntakeStore(market, options);
        var canonicalBefore = Snapshot(db.Path, "observations", "revisions", "revision_price_capabilities");
        var original = Prepare();
        var prior = store.StoreWikiGoogResearch(original);
        var priorRun = store.RunBoundedResearchBacktest(prior.RevisionId);
        var receipt = Prepare(successor: true);
        Assert.Equal(306, receipt.Rows.Length);
        Assert.Equal(307, receipt.SuccessorRowsDeferred);
        Assert.Equal(WikiGoogResearchIntake.FirstSuccessorSession, receipt.Rows[0].Date);
        Assert.Equal(WikiGoogResearchIntake.SourceEnd, receipt.Rows[^1].Date);
        Assert.Equal(WikiGoogResearchIntake.SuccessorInstrument, receipt.Request.InstrumentId);
        Assert.Equal(WikiGoogResearchIntake.FirstSuccessorSession, receipt.Mapping.ValidFrom);
        Assert.NotEqual(original.ArtifactSha256, receipt.ArtifactSha256);
        Assert.Empty(receipt.Normalized.CorporateActions);
        var source = Source().Split('\n');
        Assert.All(receipt.Rows, row =>
        {
            Assert.Equal(source[row.SourceRow - 1], row.SourceText);
            Assert.True(row.Date >= WikiGoogResearchIntake.FirstSuccessorSession);
            Assert.Equal(100.1250m, row.Open);
            Assert.Equal(1000, row.Volume);
        });
        var artifactText = Encoding.UTF8.GetString(receipt.Artifact.AsSpan());
        Assert.DoesNotContain("GOOG,2015-10-02", artifactText);
        Assert.DoesNotContain("GOOGL,", artifactText);
        Assert.Contains(WikiGoogResearchIntake.ConversionEvidence, artifactText);
        Assert.Contains(WikiGoogResearchIntake.FirstTradingEvidence, artifactText);
        var item = store.StoreWikiGoogResearch(receipt);
        Assert.False(item.CanonicalPromoted);
        Assert.Equal("Pass", item.ExternalRights);
        Assert.Equal("Raw", item.PriceBasisClaim);
        Assert.All(item.Capabilities, capability => Assert.Equal(
            capability.Purpose is ResearchDatasetPurpose.BoundedHistoricalBacktest or ResearchDatasetPurpose.ExploratoryStatistics
                ? ResearchEligibilityState.EligibleWithLimitations : ResearchEligibilityState.Ineligible, capability.State));
        var run = store.RunBoundedResearchBacktest(item.RevisionId);
        Assert.Equal(WikiGoogResearchIntake.SuccessorInstrument.Value.ToUpperInvariant(), Assert.Single(run.Configuration.Universe));
        Assert.Equal(WikiGoogResearchIntake.FirstSuccessorSession, run.Configuration.From);
        Assert.Equal(WikiGoogResearchIntake.SourceEnd, run.Configuration.To);
        Assert.NotEmpty(run.Fills);
        Assert.All(run.Fills, fill => Assert.True(fill.FillSession > fill.IntentSession));
        Assert.Contains("ZeroSourceActionsNotCompleteCorporateActionEvidence", item.Limitations);
        Assert.Contains("NoGoogleFinanceEquivalenceOrSourceStitching", item.Limitations);
        var reopened = FinanceDatasetIntakeStore.OpenInitializedForHistoricalImport(market, options);
        Assert.Equal(item.RevisionId, reopened.StoreWikiGoogResearch(receipt).RevisionId);
        Assert.Equal(run.Checksum, reopened.RunBoundedResearchBacktest(item.RevisionId).Checksum);
        Assert.Equal(priorRun.Checksum, reopened.RunBoundedResearchBacktest(prior.RevisionId).Checksum);
        Assert.Equal(original.Artifact.ToArray(), Prepare().Artifact.ToArray());
        Assert.Equal(canonicalBefore, Snapshot(db.Path, "observations", "revisions", "revision_price_capabilities"));
        Assert.Equal(2L, db.Scalar("SELECT COUNT(*) FROM research_dataset_revisions"));
        Assert.Equal(2L, db.Scalar("SELECT COUNT(*) FROM dataset_candidates WHERE license_class='PublicDomain' AND candidate_id LIKE 'wiki-goog-research-%'"));
        Assert.Equal(2L, db.Scalar("SELECT COUNT(*) FROM backtest_runs"));
        Assert.Contains(Directory.GetFiles(options.QuarantineDirectory, "*", SearchOption.AllDirectories),
            path => File.ReadAllBytes(path).SequenceEqual(receipt.Artifact));
    }

    [Theory]
    [InlineData("finance-wiki-goog-research")]
    [InlineData("finance-wiki-goog-successor-research")]
    public void NormalCommandRejectsWrongSourceBeforeOpeningStorage(string command)
    {
        using var db = new FinanceMarketObservationTests.Database();
        var root = Path.Combine(Path.GetDirectoryName(db.Path)!, "command");
        var sourcePath = Path.Combine(root, "runtime-input", "WIKI_PRICES.csv");
        Directory.CreateDirectory(Path.GetDirectoryName(sourcePath)!);
        var bytes = Encoding.UTF8.GetBytes(Source());
        File.WriteAllBytes(sourcePath, bytes);
        var unusedDatabase = Path.Combine(root, "must-not-open.db");
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            [EodhdFinanceOptions.Section + ":DatabasePath"] = unusedDatabase,
            [FinanceDatasetOptions.Section + ":QuarantineDirectory"] = root
        }).Build();
        Assert.Throws<InvalidDataException>(() => FinanceDatasetMaintenanceCommand.TryRun(
            [command, Inspected.ToString("O", CultureInfo.InvariantCulture)], config));
        Assert.False(File.Exists(unusedDatabase));
        Assert.Equal(bytes, File.ReadAllBytes(sourcePath));
        Assert.Single(Directory.GetFiles(root, "*", SearchOption.AllDirectories));
    }

    [Theory]
    [InlineData("2015-10-05", "2015-10-03")]
    [InlineData("2016-12-19", "2016-12-18")]
    [InlineData("2015-10-06", "2015-10-10")]
    public void SuccessorRejectsMissingBoundariesAndNonSessions(string from, string to)
    {
        var source = Source().Replace("GOOG," + from, "GOOG," + to, StringComparison.Ordinal);
        Assert.Throws<InvalidDataException>(() => Prepare(source, successor: true));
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
