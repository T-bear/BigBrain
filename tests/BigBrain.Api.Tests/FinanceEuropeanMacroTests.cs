using System.Text;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Tests;

public sealed class FinanceEuropeanMacroTests : IDisposable
{
    private readonly string _root = Path.Combine(Path.GetTempPath(), "bb-091", Guid.NewGuid().ToString("N"));
    private EodhdFinanceOptions Options => new() { DatabasePath = Path.Combine(_root, "finance.db"), PayloadDirectory = Path.Combine(_root, "payloads") };
    private FinanceMacroMemory Memory() => new(Options, new FinanceFredOptions { QuarantineDirectory = Path.Combine(_root, "quarantine") });
    private static readonly DateTimeOffset Acquired = new(2026, 8, 17, 18, 0, 0, TimeSpan.Zero);

    [Theory]
    [InlineData("SECBREPOEFF", 1.75, "Percent", null, null)]
    [InlineData("SEKEURPMI", 10.999, "SEK per EUR", "EUR", "SEK")]
    [InlineData("SEKUSDPMI", 9.508, "SEK per USD", "USD", "SEK")]
    [InlineData("SEKGBPPMI", 13.25, "SEK per GBP", "GBP", "SEK")]
    public void RiksbankPackPromotesExplicitSemanticsIdempotently(string series, decimal value, string unit, string? @base, string? quote)
    {
        var artifact = Encoding.UTF8.GetBytes($"[{{\"date\":\"2026-08-14\",\"value\":{value.ToString(System.Globalization.CultureInfo.InvariantCulture)}}}]"); var memory = Memory(); var first = memory.StageAndPromoteRiksbank(series, artifact, Acquired); var second = memory.StageAndPromoteRiksbank(series, artifact, Acquired); Assert.Equal(first, second); var row = memory.AsOf(MacroRegion.Sweden, Acquired, MacroEvidenceClass.RevisedHistoryExploratory).Single(); Assert.Equal("RIKSBANK", row.Provider); Assert.Equal(unit, row.Unit); Assert.Equal(@base, row.BaseCurrency); Assert.Equal(quote, row.QuoteCurrency); Assert.Equal(Acquired, row.KnowledgeTimeUtc);
    }

    [Fact]
    public void RiksbankCatalogIncludesDailyGbpSekWithExistingSourceAndRights()
    {
        Assert.Equal(["SECBREPOEFF", "SEKEURPMI", "SEKUSDPMI", "SEKGBPPMI"],
            EuropeanMacroPackV1.Riksbank.Select(x => x.SeriesId));
        var series = Assert.Single(EuropeanMacroPackV1.Riksbank, x => x.SeriesId == "SEKGBPPMI");
        Assert.Equal("GBP/SEK", series.Title);
        Assert.Equal("SEK per GBP", series.Units);
        Assert.Equal("Daily", series.Frequency);
        Assert.Equal("Sveriges Riksbank", series.Source);
        Assert.Equal("LocalResearchAttributionRequired", series.RightsClass);
        Assert.Equal("source observation", series.Transformation);
    }

    [Fact]
    public void GbpSekSeparateSourceIntervalsAndSelectiveRevisionsPreserveKnowledgeTime()
    {
        var memory = Memory();
        var nasdaq = Encoding.UTF8.GetBytes("""
            [{"date":"2003-12-01","value":13.00},{"date":"2023-11-24","value":13.10}]
            """);
        var ecbDerived = Encoding.UTF8.GetBytes("""
            [{"date":"2023-11-27","value":13.20},{"date":"2023-11-28","value":13.30}]
            """);
        var correction = Encoding.UTF8.GetBytes("""
            [{"date":"2023-11-27","value":13.25}]
            """);
        var nasdaqRevision = memory.StageAndPromoteRiksbank("SEKGBPPMI", nasdaq, Acquired);
        var ecbRevision = memory.StageAndPromoteRiksbank("SEKGBPPMI", ecbDerived, Acquired);
        var later = Acquired.AddDays(1);
        var correctionRevision = memory.StageAndPromoteRiksbank("SEKGBPPMI", correction, later);
        Assert.Equal(3, new[] { nasdaqRevision, ecbRevision, correctionRevision }.Distinct().Count());
        Assert.Equal(nasdaqRevision, memory.StageAndPromoteRiksbank("SEKGBPPMI", nasdaq, later));
        Assert.Equal(ecbRevision, memory.StageAndPromoteRiksbank("SEKGBPPMI", ecbDerived, later));

        // Reopen the synthetic store: only the revised date changes at its acquisition time.
        var reopened = Memory();
        var original = reopened.AsOf(MacroRegion.Sweden, later.AddTicks(-1), MacroEvidenceClass.RevisedHistoryExploratory);
        var revised = reopened.AsOf(MacroRegion.Sweden, later, MacroEvidenceClass.RevisedHistoryExploratory);
        Assert.Equal(new decimal?[] { 13.00m, 13.10m, 13.20m, 13.30m }, original.Select(x => x.Value));
        Assert.Equal(new decimal?[] { 13.00m, 13.10m, 13.25m, 13.30m }, revised.Select(x => x.Value));
        var changedDate = new DateOnly(2023, 11, 27);
        Assert.Equal(original.Where(x => x.ReferencePeriod != changedDate), revised.Where(x => x.ReferencePeriod != changedDate));
        Assert.NotEqual(original[2].ArtifactHash, revised[2].ArtifactHash);
        Assert.NotEqual(original[1].ArtifactHash, original[2].ArtifactHash);
        Assert.All(original, x => Assert.Equal(Acquired, x.KnowledgeTimeUtc));
        Assert.All(revised, x =>
        {
            var known = x.ReferencePeriod == changedDate ? later : Acquired;
            Assert.Equal(known, x.KnowledgeTimeUtc);
            Assert.Equal(known, x.AcquiredAtUtc);
            Assert.Equal(DateOnly.FromDateTime(known.UtcDateTime), x.RealtimeStart);
            Assert.Equal(MacroEvidenceClass.RevisedHistoryExploratory, x.EvidenceClass);
            Assert.Equal("SEKGBPPMI", x.SeriesId);
            Assert.Equal("RIKSBANK", x.Provider);
            Assert.Equal(MacroRegion.Sweden, x.Region);
            Assert.Equal("Daily", x.Frequency);
            Assert.Equal("GBP", x.BaseCurrency);
            Assert.Equal("SEK", x.QuoteCurrency);
        });
        Assert.Empty(reopened.AsOf(MacroRegion.Sweden, Acquired.AddTicks(-1), MacroEvidenceClass.RevisedHistoryExploratory));
        Assert.Empty(reopened.AsOf(MacroRegion.Sweden, Acquired.AddYears(-1), MacroEvidenceClass.PointInTimeCausal));
        Assert.Empty(reopened.AsOf(MacroRegion.Sweden, later, MacroEvidenceClass.PointInTimeCausal));
        Assert.Empty(reopened.AsOf(MacroRegion.EuroArea, later, MacroEvidenceClass.RevisedHistoryExploratory));

        using var connection = new SqliteConnection($"Data Source={Options.DatabasePath}");
        connection.Open();
        using var query = connection.CreateCommand();
        query.CommandText = """
            SELECT revision_id, MIN(reference_period), MAX(reference_period), COUNT(*)
            FROM macro_observations GROUP BY revision_id ORDER BY MIN(reference_period), COUNT(*) DESC
            """;
        using var reader = query.ExecuteReader();
        Assert.True(reader.Read());
        Assert.Equal(nasdaqRevision, reader.GetString(0));
        Assert.Equal("2003-12-01", reader.GetString(1));
        Assert.Equal("2023-11-24", reader.GetString(2));
        Assert.Equal(2, reader.GetInt32(3));
        Assert.True(reader.Read());
        Assert.Equal(ecbRevision, reader.GetString(0));
        Assert.Equal("2023-11-27", reader.GetString(1));
        Assert.Equal("2023-11-28", reader.GetString(2));
        Assert.Equal(2, reader.GetInt32(3));
        Assert.True(reader.Read());
        Assert.Equal(correctionRevision, reader.GetString(0));
        Assert.Equal("2023-11-27", reader.GetString(1));
        Assert.Equal("2023-11-27", reader.GetString(2));
        Assert.Equal(1, reader.GetInt32(3));
        Assert.False(reader.Read());
    }

    [Theory]
    [InlineData(0)]
    [InlineData(-1)]
    [InlineData(10000)]
    public void GbpSekInvalidFxCannotReplacePromotedHistory(decimal value)
    {
        var memory = Memory();
        var valid = Encoding.UTF8.GetBytes("[{\"date\":\"2023-11-27\",\"value\":13.25}]");
        var revision = memory.StageAndPromoteRiksbank("SEKGBPPMI", valid, Acquired);
        var invalid = Encoding.UTF8.GetBytes($"[{{\"date\":\"2023-11-27\",\"value\":{value.ToString(System.Globalization.CultureInfo.InvariantCulture)}}}]");
        Assert.Throws<InvalidDataException>(() => memory.StageAndPromoteRiksbank("SEKGBPPMI", invalid, Acquired.AddDays(1)));
        Assert.Equal(revision, memory.StageAndPromoteRiksbank("SEKGBPPMI", valid, Acquired));
        var row = Assert.Single(memory.AsOf(MacroRegion.Sweden, Acquired.AddDays(1), MacroEvidenceClass.RevisedHistoryExploratory));
        Assert.Equal(13.25m, row.Value);
        Assert.Equal(Acquired, row.KnowledgeTimeUtc);
        using var connection = new SqliteConnection($"Data Source={Options.DatabasePath}");
        connection.Open();
        using var query = connection.CreateCommand();
        query.CommandText = "SELECT COUNT(*) FROM macro_candidates WHERE validation_result='FAIL' AND promotion_decision='REJECTED' AND canonical_revision_id IS NULL";
        Assert.Equal(1L, query.ExecuteScalar());
    }

    [Theory]
    [InlineData("EXR.D.USD.EUR.SP00.A", "USD", "EUR", 1.1567)]
    [InlineData("EXR.D.SEK.EUR.SP00.A", "SEK", "EUR", 10.999)]
    public void EcbFxPromotesWithDenominatorAsCanonicalBase(string series, string currency, string denom, decimal expected)
    {
        var csv = $"KEY,FREQ,CURRENCY,CURRENCY_DENOM,TIME_PERIOD,OBS_VALUE,UNIT\n{series},D,{currency},{denom},2026-08-14,{expected.ToString(System.Globalization.CultureInfo.InvariantCulture)},{currency}\n"; var memory = Memory(); var id = memory.StageAndPromoteEcb(series, Encoding.UTF8.GetBytes(csv), Acquired); Assert.StartsWith("ecb-", id); var row = memory.AsOf(MacroRegion.EuroArea, Acquired, MacroEvidenceClass.RevisedHistoryExploratory).Single(); Assert.Equal(denom, row.BaseCurrency); Assert.Equal(currency, row.QuoteCurrency); Assert.Equal(expected, row.Value);
    }

    [Fact]
    public void EcbPublishedMissingObservationRemainsMissing()
    {
        const string series = "EXR.D.USD.EUR.SP00.A"; var csv = $"KEY,FREQ,CURRENCY,CURRENCY_DENOM,TIME_PERIOD,OBS_VALUE\n{series},D,USD,EUR,2006-12-25,\n{series},D,USD,EUR,2006-12-27,1.31\n"; var memory = Memory(); memory.StageAndPromoteEcb(series, Encoding.UTF8.GetBytes(csv), Acquired); var rows = memory.AsOf(MacroRegion.EuroArea, Acquired, MacroEvidenceClass.RevisedHistoryExploratory); Assert.Null(rows.Single(x => x.ReferencePeriod == new DateOnly(2006, 12, 25)).Value); Assert.Equal(1.31m, rows.Single(x => x.ReferencePeriod == new DateOnly(2006, 12, 27)).Value);
    }

    [Theory]
    [InlineData("SEKEURPMI")]
    [InlineData("SEKGBPPMI")]
    public void RightsAndMalformedArtifactsFailClosedInQuarantine(string series)
    {
        var memory = Memory(); var valid = Encoding.UTF8.GetBytes("[{\"date\":\"2026-08-14\",\"value\":10.999}]"); Assert.Throws<InvalidDataException>(() => memory.StageAndPromoteRiksbank(series, valid, Acquired, false)); Assert.Throws<InvalidDataException>(() => memory.StageAndPromoteEcb("EXR.D.SEK.EUR.SP00.A", Encoding.UTF8.GetBytes("bad"), Acquired)); using var c = new SqliteConnection($"Data Source={Options.DatabasePath}"); c.Open(); using var x = c.CreateCommand(); x.CommandText = "SELECT COUNT(*) FROM macro_candidates WHERE promotion_decision='REJECTED' AND canonical_revision_id IS NULL"; Assert.Equal(2L, (long)x.ExecuteScalar()!); using var y = c.CreateCommand(); y.CommandText = "SELECT COUNT(*) FROM macro_revisions"; Assert.Equal(0L, (long)y.ExecuteScalar()!);
    }

    [Fact]
    public void CrossProviderComparisonHandlesToleranceMismatchAndMissingDays()
    {
        var day = new DateOnly(2026, 8, 14); MacroObservation Fx(string provider, decimal value, DateOnly? date = null) => new("fx", date ?? day, value, Acquired, Acquired, day, new(9999, 12, 31), "sha256:x", MacroEvidenceClass.RevisedHistoryExploratory, provider, provider == "ECB" ? MacroRegion.EuroArea : MacroRegion.Sweden, "SEK per EUR", "Daily", "EUR", "SEK");
        Assert.Equal("CONSISTENT", FxCrossProviderValidator.CompareEurSek([Fx("RIKSBANK", 10.999m), Fx("ECB", 10.99905m)]).Single().Classification);
        Assert.Equal("EXPECTED_METHODOLOGY_DIFFERENCE", FxCrossProviderValidator.CompareEurSek([Fx("RIKSBANK", 10.999m), Fx("ECB", 11.001m)]).Single().Classification);
        Assert.Equal("MISMATCH", FxCrossProviderValidator.CompareEurSek([Fx("RIKSBANK", 10.9m), Fx("ECB", 11.1m)]).Single().Classification);
        Assert.Contains(FxCrossProviderValidator.CompareEurSek([Fx("RIKSBANK", 10.9m), Fx("ECB", 10.9m, day.AddDays(1))]), x => x.Classification == "INSUFFICIENT_COMPARABILITY");
    }

    [Fact]
    public void MultiRegionAsOfNeverLeaksLaterOrRevisedEvidence()
    {
        var early = new DateTimeOffset(2026, 1, 2, 0, 0, 0, TimeSpan.Zero); var late = early.AddDays(1); MacroObservation Row(string id, string provider, MacroRegion region, DateTimeOffset known, MacroEvidenceClass evidence, decimal value) => new(id, new(2026, 1, 1), value, known, late, new(2026, 1, 1), new(9999, 12, 31), "sha256:x", evidence, provider, region);
        var rows = new[] { Row("DFF", "FRED", MacroRegion.Us, early, MacroEvidenceClass.PointInTimeCausal, 1), Row("SECBREPOEFF", "RIKSBANK", MacroRegion.Sweden, early, MacroEvidenceClass.PointInTimeCausal, 2), Row("ECB", "ECB", MacroRegion.EuroArea, early, MacroEvidenceClass.PointInTimeCausal, 3), Row("SECBREPOEFF", "RIKSBANK", MacroRegion.Sweden, late, MacroEvidenceClass.PointInTimeCausal, 4), Row("SECBREPOEFF", "RIKSBANK", MacroRegion.Sweden, early, MacroEvidenceClass.RevisedHistoryExploratory, 99) };
        Assert.Equal(1, MacroAsOf.Select(rows, MacroRegion.Us, early, MacroEvidenceClass.PointInTimeCausal).Single().Value); Assert.Equal(2, MacroAsOf.Select(rows, MacroRegion.Sweden, early, MacroEvidenceClass.PointInTimeCausal).Single().Value); Assert.Equal(3, MacroAsOf.Select(rows, MacroRegion.EuroArea, early, MacroEvidenceClass.PointInTimeCausal).Single().Value); Assert.DoesNotContain(MacroAsOf.Select(rows, MacroRegion.Sweden, early, MacroEvidenceClass.PointInTimeCausal), x => x.Value is 4 or 99);
    }

    public void Dispose() { if (Directory.Exists(_root)) Directory.Delete(_root, true); GC.SuppressFinalize(this); }
}
