using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Tests;

public sealed class FinanceGovInfoMacroTests : IDisposable
{
    private readonly string _root = Path.Combine(Path.GetTempPath(), "govinfo-fixture-" + Guid.NewGuid().ToString("N"));
    private static readonly DateTimeOffset Acquired = new(2026, 12, 16, 12, 34, 56, TimeSpan.Zero);
    private EodhdFinanceOptions Options => new() { DatabasePath = Path.Combine(_root, "finance.db"), PayloadDirectory = Path.Combine(_root, "payloads") };
    private FinanceMacroMemory Memory() => new(Options, new FinanceFredOptions { QuarantineDirectory = Path.Combine(_root, "quarantine") });
    private static byte[] Artifact() => File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Fixtures", "govinfo-bls-2015-2016.json"));
    private object? Scalar(string sql)
    {
        using var c = new SqliteConnection($"Data Source={Options.DatabasePath}");
        c.Open();
        using var q = c.CreateCommand(); q.CommandText = sql; return q.ExecuteScalar();
    }

    [Fact]
    public void ExactArchivePromotesOneProviderRevisionAndPreservesAcquisitionOnRetry()
    {
        Assert.Equal(GovInfoMacroArchive.NormalizedSha256, Convert.ToHexString(SHA256.HashData(Artifact())).ToLowerInvariant());
        var revision = Memory().StageAndPromoteGovInfo(Artifact(), Acquired);
        Assert.StartsWith("bls-govinfo-", revision);
        Assert.Equal(revision, Memory().StageAndPromoteGovInfo(Artifact(), Acquired.AddDays(1)));
        var snapshot = Memory().SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider);
        Assert.Equal(revision, snapshot.Status.LatestRevision);
        Assert.Equal(78, snapshot.Observations.Count);
        Assert.Equal(2, snapshot.Series.Count);
        Assert.All(snapshot.Series, x => Assert.DoesNotContain("FRED", x.Source));
        Assert.All(snapshot.Observations, x =>
        {
            Assert.Equal(Acquired, x.AcquiredAtUtc);
            Assert.Equal(GovInfoMacroArchive.Provider, x.Provider);
            Assert.Equal(MacroRegion.Us, x.Region);
            Assert.Equal("Monthly", x.Frequency);
            Assert.Equal(MacroEvidenceClass.PointInTimeCausal, x.EvidenceClass);
        });
        Assert.Equal(3, snapshot.Observations.Select(x => x.ArtifactHash).Distinct().Count());
        Assert.Equal(1L, Scalar("SELECT COUNT(*) FROM macro_revisions"));
        Assert.Equal("BLS-GOVINFO|PASS|PROMOTED|[\"CPIAUCSL\",\"UNRATE\"]", Scalar("SELECT provider||'|'||validation_result||'|'||promotion_decision||'|'||series_json FROM macro_candidates"));
        Assert.Equal(Acquired.ToString("O", CultureInfo.InvariantCulture), Scalar("SELECT acquired_utc FROM macro_candidates"));
        Assert.Empty(Memory().Snapshot().Observations);
        Assert.Throws<InvalidDataException>(() => Memory().StageAndPromoteGovInfo(Artifact(), Acquired.AddYears(-20)));
        Assert.Equal("PROMOTED", Scalar("SELECT promotion_decision FROM macro_candidates"));
    }

    [Theory]
    [InlineData("2015-12-10T05:00:00+00:00", "2015-10-01", "2015-11-01", 238.042, 5.0, 0)]
    [InlineData("2016-01-15T05:00:00+00:00", "2015-11-01", "2015-12-01", 238.111, 5.0, 26)]
    [InlineData("2016-02-17T05:00:00+00:00", "2015-12-01", "2016-01-01", 237.847, 4.9, 28)]
    public void ArchiveBoundaryNeverLeaksAndChronologicalVintagesFeedExistingFeatures(
        string boundaryText, string cpiText, string laborText, decimal cpi, decimal labor, int beforeCount)
    {
        var memory = Memory();
        var revision = memory.StageAndPromoteGovInfo(Artifact(), Acquired);
        var boundary = DateTimeOffset.Parse(boundaryText, CultureInfo.InvariantCulture);
        var before = memory.AsOf(MacroRegion.Us, boundary.AddTicks(-1), MacroEvidenceClass.PointInTimeCausal);
        Assert.Equal(beforeCount, before.Count);
        var selected = memory.AsOf(MacroRegion.Us, boundary, MacroEvidenceClass.PointInTimeCausal);
        Assert.Equal(26, selected.Count(x => x.KnowledgeTimeUtc == boundary));
        var latestCpi = selected.Where(x => x.SeriesId == "CPIAUCSL").MaxBy(x => x.ReferencePeriod)!;
        var latestLabor = selected.Where(x => x.SeriesId == "UNRATE").MaxBy(x => x.ReferencePeriod)!;
        Assert.Equal(DateOnly.Parse(cpiText, CultureInfo.InvariantCulture), latestCpi.ReferencePeriod);
        Assert.Equal(DateOnly.Parse(laborText, CultureInfo.InvariantCulture), latestLabor.ReferencePeriod);
        Assert.Equal(cpi, latestCpi.Value); Assert.Equal(labor, latestLabor.Value);
        var all = memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider).Observations;
        var session = DateOnly.FromDateTime(boundary.UtcDateTime);
        Assert.NotNull(UsMarketCalendar.Session(session));
        var precedingSession = session.AddDays(-1);
        while (UsMarketCalendar.Session(precedingSession) is null)
            precedingSession = precedingSession.AddDays(-1);
        var features = MacroFeatureEngine.At(session, boundary, all, revision, MacroEvidenceClass.PointInTimeCausal);
        Assert.Equal(labor, features.Single(x => x.Id == "labor.unemployment").Value);
        Assert.NotNull(features.Single(x => x.Id == "inflation.cpi-yoy").Value);
        Assert.Null(features.Single(x => x.Id == "policy-rate.level").Value);
        var beforeArchive = FinanceMacroMemory.RegimeForHistoricalSession(precedingSession, all.Max(x => x.KnowledgeTimeUtc), all, revision, MacroEvidenceClass.PointInTimeCausal);
        Assert.True(beforeArchive.CausalCutoffUtc < boundary);
        if (beforeCount == 0) { Assert.Equal("UNKNOWN", beforeArchive.Inflation); Assert.Equal("UNKNOWN", beforeArchive.Labor); }
        else Assert.Equal(before.Max(x => x.KnowledgeTimeUtc), MacroFeatureEngine.At(precedingSession, beforeArchive.CausalCutoffUtc, all, revision, MacroEvidenceClass.PointInTimeCausal).Single(x => x.Id == "labor.unemployment").KnowledgeTimeUtc);
        var stale = FinanceMacroMemory.RegimeForHistoricalSession(new DateOnly(2016, 3, 18), all.Max(x => x.KnowledgeTimeUtc),
            all, revision, MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider);
        Assert.Equal("UNKNOWN", stale.Inflation);
        Assert.Equal("UNKNOWN", stale.Labor);
    }

    [Theory]
    [InlineData("casing")]
    [InlineData("value")]
    [InlineData("watermark")]
    [InlineData("hash")]
    [InlineData("order")]
    [InlineData("truncated")]
    [InlineData("empty")]
    public void ChangedOrMalformedArtifactIsQuarantinedAndCannotPromote(string change)
    {
        var json = Encoding.UTF8.GetString(Artifact());
        var invalid = change switch
        {
            "casing" => json.Replace("publisher", "Publisher", StringComparison.Ordinal),
            "value" => json.Replace("237.753", "999.999", StringComparison.Ordinal),
            "watermark" => json.Replace("2015-12-10T05:00:00", "2015-12-04T00:00:00", StringComparison.Ordinal),
            "hash" => json.Replace("0241f800", "1241f800", StringComparison.Ordinal),
            "order" => json.Replace("ECONI-2015-11", "ECONI-2015-12", StringComparison.Ordinal),
            "truncated" => json[..100],
            _ => ""
        };
        Assert.Throws<InvalidDataException>(() => Memory().StageAndPromoteGovInfo(Encoding.UTF8.GetBytes(invalid), Acquired));
        Assert.Equal(0L, Scalar("SELECT COUNT(*) FROM macro_revisions"));
        Assert.Equal("BLS-GOVINFO|FAIL|REJECTED", Scalar("SELECT provider||'|'||validation_result||'|'||promotion_decision FROM macro_candidates"));
        Assert.Single(Directory.GetFiles(Path.Combine(_root, "quarantine"), "*.json", SearchOption.AllDirectories));
    }

    [Fact]
    public void SelectorPreservesLegacyFredAndRejectsFallbackOrProviderMixing()
    {
        var memory = new FinanceMacroMemory(Options, new FinanceFredOptions { Enabled = true });
        // Pre-existing FRED fixture records only: no FRED importer, client or acquisition is run.
        Scalar("""
            INSERT INTO macro_revisions VALUES('fred-fixture','FRED','sha256:fixture','2026-12-16T00:00:00+00:00','RevisedHistoryExploratory','PASS');
            INSERT INTO macro_observations(revision_id,series_id,reference_period,value,knowledge_time_utc,acquired_utc,realtime_start,realtime_end,artifact_hash,evidence_class)
            VALUES('fred-fixture','UNRATE','2015-11-01','99','2026-12-16T00:00:00.0000000+00:00','2026-12-16T00:00:00.0000000+00:00','2026-12-16','9999-12-31','sha256:fixture','RevisedHistoryExploratory');
            """);
        var original = memory.Snapshot();
        Assert.Null(memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider).Status.LatestRevision);
        var id = memory.StageAndPromoteGovInfo(Artifact(), Acquired);
        Assert.Equal(original.Status, memory.Snapshot().Status);
        Assert.Equal(original.Observations, memory.Snapshot().Observations);
        Assert.Equal("fred-fixture", memory.SelectAnalysisSnapshot(MacroEvidenceClass.RevisedHistoryExploratory).Status.LatestRevision);
        Assert.Equal("fred-fixture", memory.SelectAnalysisSnapshot(MacroEvidenceClass.RevisedHistoryExploratory, "FRED").Status.LatestRevision);
        Assert.Null(memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal).Status.LatestRevision);
        var selected = memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider);
        Assert.Equal(id, selected.Status.LatestRevision);
        Assert.DoesNotContain(selected.Observations, x => x.Provider != GovInfoMacroArchive.Provider || x.Value == 99);
        Assert.Throws<ArgumentException>(() => memory.SelectAnalysisSnapshot(MacroEvidenceClass.RevisedHistoryExploratory, GovInfoMacroArchive.Provider));
        Assert.Throws<ArgumentException>(() => memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, "bls-govinfo"));
        var market = new EodhdMarketMemory(Options);
        var analysis = memory.Analyze(market, MacroEvidenceClass.PointInTimeCausal, "missing-fixture-run", GovInfoMacroArchive.Provider);
        Assert.Equal("PointInTimeCausal", analysis.Classification);
        Assert.Contains("no initial-release coverage", analysis.Limitation);
        Assert.Equal("RevisedHistoryExploratory", memory.Analyze(market, runId: "missing-fixture-run").Classification);
    }

    [Fact]
    public void Early2014VintageKeepsPublicationBoundariesAndExistingPackSelection()
    {
        var memory = Memory();
        var artifact = File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Fixtures", "govinfo-bls-2013-2014.json"));
        var revision = memory.StageAndPromoteGovInfo(artifact, Acquired, out var count);
        Assert.Equal(130, count);
        Assert.Equal(revision, Memory().StageAndPromoteGovInfo(artifact, Acquired.AddDays(1), out var retryCount));
        Assert.Equal(count, retryCount);
        Assert.Null(memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider).Status.LatestRevision);
        var defaultRevision = memory.StageAndPromoteGovInfo(Artifact(), Acquired);
        Assert.NotEqual(revision, defaultRevision);
        Assert.Equal(defaultRevision, memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider).Status.LatestRevision);

        var snapshot = memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal,
            GovInfoMacroArchive.Provider, GovInfoMacroArchive.Early2014Pack);
        Assert.Equal(revision, snapshot.Status.LatestRevision);
        Assert.Equal(130, snapshot.Observations.Count);
        Assert.All(snapshot.Observations, row => Assert.Equal(Acquired, row.AcquiredAtUtc));

        var firstBoundary = new DateTimeOffset(2014, 1, 16, 5, 0, 0, TimeSpan.Zero);
        var lastBoundary = new DateTimeOffset(2014, 2, 14, 5, 0, 0, TimeSpan.Zero);
        Assert.Equal(26, snapshot.Observations.Count(x => x.KnowledgeTimeUtc == firstBoundary));
        Assert.Equal(26, snapshot.Observations.Count(x => x.KnowledgeTimeUtc == lastBoundary));
        var lastVintages = snapshot.Observations.Where(x => x.KnowledgeTimeUtc == lastBoundary).ToArray();
        Assert.Equal(234.582m, lastVintages.Where(x => x.SeriesId == "CPIAUCSL").MaxBy(x => x.ReferencePeriod)!.Value);
        Assert.Equal(6.6m, lastVintages.Where(x => x.SeriesId == "UNRATE").MaxBy(x => x.ReferencePeriod)!.Value);
        var preceding = FinanceMacroMemory.RegimeForHistoricalSession(new(2014, 1, 15), lastBoundary,
            snapshot.Observations, revision, MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, GovInfoMacroArchive.Early2014Pack);
        Assert.Equal("UNKNOWN", preceding.Inflation);
        Assert.Equal("UNKNOWN", preceding.Labor);
        var springBoundary = new DateTimeOffset(2014, 4, 10, 4, 0, 0, TimeSpan.Zero);
        var cutoff = new DateTimeOffset(2014, 6, 11, 4, 0, 0, TimeSpan.Zero);
        Assert.Equal(26, snapshot.Observations.Count(x => x.KnowledgeTimeUtc == springBoundary));
        Assert.Equal(cutoff, snapshot.Observations.Max(x => x.KnowledgeTimeUtc));
        var marchVintage = snapshot.Observations.Where(x => x.KnowledgeTimeUtc == springBoundary).ToArray();
        Assert.Equal(235.169m, marchVintage.Where(x => x.SeriesId == "CPIAUCSL").MaxBy(x => x.ReferencePeriod)!.Value);
        Assert.Equal(6.7m, marchVintage.Where(x => x.SeriesId == "UNRATE").MaxBy(x => x.ReferencePeriod)!.Value);

        MarketRegime Classify(DateOnly session) => FinanceMacroMemory.RegimeForHistoricalSession(session, cutoff,
            snapshot.Observations, revision, MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, GovInfoMacroArchive.Early2014Pack);
        Assert.Equal("UNKNOWN", Classify(new(2014, 3, 17)).Inflation);
        Assert.Equal("UNKNOWN", Classify(new(2014, 4, 9)).Labor);
        Assert.NotEqual("UNKNOWN", Classify(new(2014, 4, 10)).Inflation);
        Assert.NotEqual("UNKNOWN", Classify(new(2014, 4, 10)).Labor);
        Assert.Equal("UNKNOWN", Classify(new(2014, 6, 9)).Labor);
        Assert.NotEqual("UNKNOWN", Classify(new(2014, 6, 11)).Labor);
        Assert.Equal("UNKNOWN", Classify(new(2014, 7, 14)).Labor);
        Assert.Empty(memory.Snapshot().Observations);
    }

    [Fact]
    public void Summer2014VintageKeepsPublicationGapsAndSourceLineage()
    {
        var memory = Memory();
        var artifact = File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Fixtures", "govinfo-bls-summer-2014.json"));
        var revision = memory.StageAndPromoteGovInfo(artifact, Acquired, out var count);
        Assert.Equal(104, count);
        Assert.Equal(revision, memory.StageAndPromoteGovInfo(artifact, Acquired.AddDays(1)));
        Assert.Null(memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider).Status.LatestRevision);
        var pack = GovInfoMacroArchive.Summer2014Pack;
        var selected = memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);
        Assert.Equal(revision, selected.Status.LatestRevision);
        Assert.Equal(104, selected.Observations.Count);
        Assert.All(selected.Observations, row => Assert.Equal(Acquired, row.AcquiredAtUtc));
        string[] expectedBoundaries =
        [
            "2014-07-11T04:00:00.0000000+00:00", "2014-08-09T04:00:00.0000000+00:00",
            "2014-09-12T04:00:00.0000000+00:00", "2014-10-10T04:00:00.0000000+00:00"
        ];
        Assert.Equal(expectedBoundaries, selected.Observations.Select(row => row.KnowledgeTimeUtc).Distinct().Order().Select(at => at.ToString("O", CultureInfo.InvariantCulture)));
        var source = Assert.IsType<string>(Scalar("SELECT source_url FROM macro_candidates WHERE canonical_revision_id IS NOT NULL"));
        const string archive = "https://www.govinfo.gov/app/details/ECONI-2014-";
        Assert.Equal(archive + "06;" + archive + "07;" + archive + "08;" + archive + "09", source);

        MarketRegime Classify(int month, int day) =>
            FinanceMacroMemory.RegimeForHistoricalSession(new(2014, month, day), Acquired,
                selected.Observations, revision, MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);

        Assert.Equal("UNKNOWN", Classify(7, 10).Labor);
        Assert.NotEqual("UNKNOWN", Classify(7, 11).Labor);
        Assert.Equal("UNKNOWN", Classify(9, 10).Inflation);
        Assert.NotEqual("UNKNOWN", Classify(9, 12).Inflation);
        Assert.Equal("UNKNOWN", Classify(11, 12).Labor);
        Assert.Empty(memory.Snapshot().Observations);
        Assert.Throws<ArgumentException>(() => memory.SelectAnalysisSnapshot(MacroEvidenceClass.RevisedHistoryExploratory, GovInfoMacroArchive.Provider, pack));
    }

    [Fact]
    public void Late2014VintageKeepsDecemberRevisionsBehindTheirJanuaryBoundary()
    {
        var memory = Memory();
        var artifact = File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Fixtures", "govinfo-bls-late-2014.json"));
        var revision = memory.StageAndPromoteGovInfo(artifact, Acquired, out var count);
        Assert.Equal(78, count);
        Assert.Equal(revision, memory.StageAndPromoteGovInfo(artifact, Acquired.AddDays(1)));
        var pack = GovInfoMacroArchive.Late2014Pack;
        var selected = memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);
        Assert.Equal(revision, selected.Status.LatestRevision);
        Assert.Equal(78, selected.Observations.Count);
        Assert.All(selected.Observations, row => Assert.Equal(Acquired, row.AcquiredAtUtc));
        Assert.Null(memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider).Status.LatestRevision);

        var cutoffs = new DateTimeOffset[]
        {
            new(2014, 11, 15, 5, 0, 0, TimeSpan.Zero),
            new(2014, 12, 11, 5, 0, 0, TimeSpan.Zero),
            new(2015, 1, 15, 5, 0, 0, TimeSpan.Zero)
        };
        Assert.Equal(cutoffs, selected.Observations.Select(row => row.KnowledgeTimeUtc).Distinct().Order());
        var octoberLaborVintages = selected.Observations.Where(row => row.SeriesId == "UNRATE" && row.ReferencePeriod == new DateOnly(2014, 10, 1))
            .OrderBy(row => row.KnowledgeTimeUtc);
        Assert.Equal(new decimal?[] { 5.8m, 5.8m, 5.7m }, octoberLaborVintages.Select(row => row.Value));

        MarketRegime Classify(DateOnly session) =>
            FinanceMacroMemory.RegimeForHistoricalSession(session, Acquired, selected.Observations,
                revision, MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);

        Assert.Equal("UNKNOWN", Classify(new(2014, 11, 14)).Labor);
        Assert.NotEqual("UNKNOWN", Classify(new(2014, 11, 17)).Labor);
        Assert.Equal("UNKNOWN", Classify(new(2015, 1, 14)).Inflation);
        Assert.NotEqual("UNKNOWN", Classify(new(2015, 1, 15)).Inflation);
        Assert.Equal("UNKNOWN", Classify(new(2015, 2, 17)).Labor);
    }

    [Fact]
    public void FirstQuarter2015UsesVerifiedArchiveBoundariesAcrossDaylightSaving()
    {
        var memory = Memory();
        var artifact = File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Fixtures", "govinfo-bls-q1-2015.json"));
        var revision = memory.StageAndPromoteGovInfo(artifact, Acquired, out var count);
        Assert.Equal(78, count);
        Assert.Equal(revision, memory.StageAndPromoteGovInfo(artifact, Acquired.AddDays(1)));
        var pack = GovInfoMacroArchive.Q12015Pack;
        var selected = memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);
        Assert.Equal(revision, selected.Status.LatestRevision);
        Assert.Equal(78, selected.Observations.Count);
        Assert.All(selected.Observations, row => Assert.Equal(Acquired, row.AcquiredAtUtc));
        Assert.Null(memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider).Status.LatestRevision);
        var cutoffs = new DateTimeOffset[]
        {
            new(2015, 2, 14, 5, 0, 0, TimeSpan.Zero),
            new(2015, 3, 12, 4, 0, 0, TimeSpan.Zero),
            new(2015, 4, 10, 4, 0, 0, TimeSpan.Zero)
        };
        Assert.Equal(cutoffs, selected.Observations.Select(row => row.KnowledgeTimeUtc).Distinct().Order());

        MarketRegime Classify(DateOnly session) =>
            FinanceMacroMemory.RegimeForHistoricalSession(session, Acquired, selected.Observations,
                revision, MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);

        Assert.Equal("UNKNOWN", Classify(new(2015, 2, 13)).Labor);
        Assert.NotEqual("UNKNOWN", Classify(new(2015, 2, 17)).Labor);
        Assert.NotEqual("UNKNOWN", Classify(new(2015, 4, 10)).Inflation);
        Assert.Equal("UNKNOWN", Classify(new(2015, 5, 11)).Inflation);
    }

    [Fact]
    public void Mid2015VintagePreservesSummerPublicationGaps()
    {
        var memory = Memory();
        var artifact = File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Fixtures", "govinfo-bls-mid-2015.json"));
        var revision = memory.StageAndPromoteGovInfo(artifact, Acquired, out var count);
        Assert.Equal(156, count);
        Assert.Equal(revision, memory.StageAndPromoteGovInfo(artifact, Acquired.AddDays(1)));
        var pack = GovInfoMacroArchive.Mid2015Pack;
        var selected = memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);
        Assert.Equal(revision, selected.Status.LatestRevision);
        Assert.Equal(156, selected.Observations.Count);
        Assert.All(selected.Observations, row => Assert.Equal(Acquired, row.AcquiredAtUtc));
        Assert.Null(memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider).Status.LatestRevision);

        DateTimeOffset Boundary(int month, int day) => new(2015, month, day, 4, 0, 0, TimeSpan.Zero);
        DateTimeOffset[] cutoffs = [Boundary(5, 14), Boundary(6, 12), Boundary(7, 10), Boundary(8, 14), Boundary(9, 15), Boundary(10, 9)];
        Assert.Equal(cutoffs, selected.Observations.Select(row => row.KnowledgeTimeUtc).Distinct().Order());

        MarketRegime Classify(int month, int day) =>
            FinanceMacroMemory.RegimeForHistoricalSession(new(2015, month, day), Acquired, selected.Observations,
                revision, MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);

        Assert.Equal("UNKNOWN", Classify(5, 13).Labor);
        Assert.NotEqual("UNKNOWN", Classify(5, 14).Labor);
        Assert.Equal("UNKNOWN", Classify(8, 12).Inflation);
        Assert.NotEqual("UNKNOWN", Classify(8, 14).Inflation);
        Assert.NotEqual("UNKNOWN", Classify(9, 15).Labor);
    }

    [Fact]
    public void October2015VintageIsCausalAndIndependentOfTheDefaultPack()
    {
        var memory = Memory();
        var artifact = File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Fixtures", "govinfo-bls-oct-2015.json"));
        var revision = memory.StageAndPromoteGovInfo(artifact, Acquired, out var count);
        Assert.Equal(26, count);
        Assert.Equal(revision, memory.StageAndPromoteGovInfo(artifact, Acquired.AddDays(1)));
        var pack = GovInfoMacroArchive.October2015Pack;
        var selected = memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);
        Assert.Equal(revision, selected.Status.LatestRevision);
        Assert.Equal(26, selected.Observations.Count);
        var cutoff = new DateTimeOffset(2015, 11, 13, 5, 0, 0, TimeSpan.Zero);
        Assert.All(selected.Observations, row =>
        {
            Assert.Equal(Acquired, row.AcquiredAtUtc);
            Assert.Equal(cutoff, row.KnowledgeTimeUtc);
        });
        Assert.Null(memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider).Status.LatestRevision);

        MarketRegime Classify(DateOnly session) =>
            FinanceMacroMemory.RegimeForHistoricalSession(session, Acquired, selected.Observations,
                revision, MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);

        Assert.Equal("UNKNOWN", Classify(new(2015, 11, 12)).Labor);
        Assert.NotEqual("UNKNOWN", Classify(new(2015, 11, 13)).Labor);
        Assert.Equal("UNKNOWN", Classify(new(2015, 12, 14)).Labor);
    }

    [Fact]
    public void Continuity2016VintageKeepsActualPublicationAndFreshnessBoundaries()
    {
        var memory = Memory();
        var artifact = File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Fixtures", "govinfo-bls-2016-continuity.json"));
        var revision = memory.StageAndPromoteGovInfo(artifact, Acquired, out var count);
        Assert.Equal(260, count);
        Assert.Equal(revision, memory.StageAndPromoteGovInfo(artifact, Acquired.AddDays(1)));
        var pack = GovInfoMacroArchive.Continuity2016Pack;
        var selected = memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);
        Assert.Equal(revision, selected.Status.LatestRevision);
        Assert.Equal(260, selected.Observations.Count);
        Assert.All(selected.Observations, row => Assert.Equal(Acquired, row.AcquiredAtUtc));
        Assert.Null(memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider).Status.LatestRevision);

        DateTimeOffset Boundary(int month, int day, int hour = 4) => new(2016, month, day, hour, 0, 0, TimeSpan.Zero);
        DateTimeOffset[] cutoffs =
        [
            Boundary(3, 11, 5), Boundary(4, 8), Boundary(5, 12), Boundary(6, 9), Boundary(7, 14),
            Boundary(8, 12), Boundary(9, 13), Boundary(10, 15), Boundary(11, 10, 5), Boundary(12, 13, 5)
        ];
        Assert.Equal(cutoffs, selected.Observations.Select(row => row.KnowledgeTimeUtc).Distinct().Order());

        MarketRegime Classify(int month, int day) =>
            FinanceMacroMemory.RegimeForHistoricalSession(new(2016, month, day), Acquired, selected.Observations,
                revision, MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);

        Assert.Equal("UNKNOWN", Classify(3, 10).Labor);
        Assert.NotEqual("UNKNOWN", Classify(3, 11).Labor);
        Assert.Equal("UNKNOWN", Classify(7, 11).Inflation);
        Assert.NotEqual("UNKNOWN", Classify(7, 14).Inflation);
        Assert.Equal("UNKNOWN", Classify(12, 12).Labor);
        Assert.NotEqual("UNKNOWN", Classify(12, 13).Labor);
    }

    [Fact]
    public void Wiki20152016PackKeepsOriginalIssueBoundariesAndNeverFillsGapsWithLaterVintages()
    {
        var memory = Memory();
        var originalRevision = memory.StageAndPromoteGovInfo(Artifact(), Acquired);
        var pack = GovInfoMacroArchive.Wiki20152016Pack;
        var artifact = File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Fixtures", "govinfo-bls-wiki-2015-2016.json"));
        var revision = memory.StageAndPromoteGovInfo(artifact, Acquired, out var count);
        Assert.Equal(416, count);
        Assert.NotEqual(originalRevision, revision);
        Assert.Equal(revision, memory.StageAndPromoteGovInfo(artifact, Acquired.AddDays(1)));
        Assert.Equal(originalRevision, memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider).Status.LatestRevision);

        var snapshot = memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);
        Assert.Equal(revision, snapshot.Status.LatestRevision);
        Assert.Equal(416, snapshot.Observations.Count);
        Assert.Equal(16, snapshot.Observations.Select(row => row.ArtifactHash).Distinct().Count());
        Assert.All(snapshot.Observations, row => Assert.Equal(Acquired, row.AcquiredAtUtc));

        MarketRegime Classify(DateOnly session) =>
            FinanceMacroMemory.RegimeForHistoricalSession(session, Acquired, snapshot.Observations,
                revision, MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, pack);

        Assert.NotEqual("UNKNOWN", Classify(new(2015, 10, 8)).Inflation);
        Assert.Equal("UNKNOWN", Classify(new(2015, 9, 14)).Inflation);
        Assert.NotEqual("UNKNOWN", Classify(new(2015, 10, 9)).Inflation);
        Assert.Equal("UNKNOWN", Classify(new(2015, 11, 12)).Labor);
        Assert.NotEqual("UNKNOWN", Classify(new(2015, 11, 13)).Labor);
        Assert.Equal("UNKNOWN", Classify(new(2016, 7, 13)).Inflation);
        Assert.NotEqual("UNKNOWN", Classify(new(2016, 7, 14)).Inflation);
        Assert.Equal("UNKNOWN", Classify(new(2016, 12, 12)).Labor);
        Assert.NotEqual("UNKNOWN", Classify(new(2016, 12, 13)).Labor);
    }

    [Fact]
    public void PandemicPackIsAnIndependentVintageWithNoDefaultFallback()
    {
        var memory = Memory();
        var pandemic = File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Fixtures", "govinfo-bls-2020.json"));
        var revision = memory.StageAndPromoteGovInfo(pandemic, Acquired);
        Assert.Equal(revision, memory.StageAndPromoteGovInfo(pandemic, Acquired.AddDays(1)));
        Assert.Null(memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider).Status.LatestRevision);
        var original = memory.StageAndPromoteGovInfo(Artifact(), Acquired);
        Assert.NotEqual(original, revision);
        Assert.Equal(original, memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider).Status.LatestRevision);

        var snapshot = memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, "2020");
        Assert.Equal(revision, snapshot.Status.LatestRevision);
        Assert.Equal(78, snapshot.Observations.Count);
        Assert.All(snapshot.Observations, row => Assert.True(row.ReferencePeriod.Year >= 2019));
        Assert.Throws<ArgumentException>(() => memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, GovInfoMacroArchive.Provider, "missing"));
        Assert.Throws<ArgumentException>(() => memory.SelectAnalysisSnapshot(MacroEvidenceClass.PointInTimeCausal, "FRED", "2020"));

        var finalBoundary = snapshot.Observations.Max(row => row.KnowledgeTimeUtc);
        foreach (var dayInGap in new[] { 11, 12, 13 })
        {
            var classified = FinanceMacroMemory.RegimeForHistoricalSession(new(2020, 5, dayInGap),
                finalBoundary, snapshot.Observations, revision, MacroEvidenceClass.PointInTimeCausal,
                GovInfoMacroArchive.Provider, GovInfoMacroArchive.PandemicPack);
            Assert.NotEqual("UNKNOWN", classified.Inflation);
            Assert.NotEqual("UNKNOWN", classified.Labor);
        }

        const string featureId = "labor.unemployment";
        var boundary = DateTimeOffset.Parse("2020-05-14T04:00:00+00:00", CultureInfo.InvariantCulture);
        var day = new DateOnly(2020, 5, 14);
        var before = MacroFeatureEngine.At(day, boundary.AddTicks(-1), snapshot.Observations, revision, MacroEvidenceClass.PointInTimeCausal);
        var after = MacroFeatureEngine.At(day, boundary, snapshot.Observations, revision, MacroEvidenceClass.PointInTimeCausal);
        Assert.Equal(4.4m, before.Single(x => x.Id == featureId).Value);
        Assert.Equal(14.7m, after.Single(x => x.Id == featureId).Value);
        var juneBoundary = DateTimeOffset.Parse("2020-06-10T04:00:00+00:00", CultureInfo.InvariantCulture);
        var june = MacroFeatureEngine.At(new DateOnly(2020, 6, 10), juneBoundary, snapshot.Observations, revision, MacroEvidenceClass.PointInTimeCausal);
        Assert.Equal(13.3m, june.Single(x => x.Id == featureId).Value);
    }

    [Fact]
    public void NonUtcAndPrematureAcquisitionFailClosed()
    {
        Assert.Throws<InvalidDataException>(() => Memory().StageAndPromoteGovInfo(Artifact(), Acquired.ToOffset(TimeSpan.FromHours(1))));
        Assert.Throws<InvalidDataException>(() => Memory().StageAndPromoteGovInfo(Artifact(), new(2016, 2, 17, 4, 59, 59, TimeSpan.Zero)));
        Assert.Equal(0L, Scalar("SELECT COUNT(*) FROM macro_revisions"));
    }

    public void Dispose() { if (Directory.Exists(_root)) Directory.Delete(_root, true); GC.SuppressFinalize(this); }
}
