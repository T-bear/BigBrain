using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;

namespace BigBrain.Api.Tests;

public sealed class FinanceDailyOverviewEvidenceTests
{
    [Fact]
    public void EmptyStoredOverviewDoesNotClaimCurrentEod()
    {
        using var fixture = new OverviewFixture();
        var overview = fixture.Memory.Overview(fixture.Options, new FinanceCadenceOptions(), true);
        Assert.Equal("UNAVAILABLE", overview.Freshness);
    }

    [Fact]
    public void OldStoredObservationIsNotIndefinitelyDelayed()
    {
        using var fixture = new OverviewFixture();
        var day = new DateOnly(2001, 1, 3);
        var at = new DateTimeOffset(2001, 1, 4, 0, 0, 0, TimeSpan.Zero);
        fixture.Memory.Store(EodhdCatalog.Watchlist[0], [new(day, 100, 102, 99, 101, 101, 1000)],
            [1], day, day, at, at, 0);
        var snapshot = fixture.Memory.Snapshot(true, true, true);
        Assert.Equal(ObservationFreshnessState.Stale, snapshot.Watchlist[0].Freshness);
    }

    private static readonly DateTimeOffset Now = new(2026, 8, 11, 23, 0, 0, TimeSpan.Zero);
    private static string Store(OverviewFixture fixture, int instrument, DateOnly day, byte payload,
        DateTimeOffset? acquired = null, decimal close = 101) =>
        fixture.Memory.Store(EodhdCatalog.Watchlist[instrument], [new(day, 100, 103, 99, close, close, 1000)],
            [payload], day, day, acquired ?? Now.AddMinutes(-1), acquired ?? Now.AddMinutes(-1), 0);

    [Fact]
    public void PartialStoredUniverseAndUnknownClockNeverClaimCurrentEod()
    {
        using var fixture = new OverviewFixture();
        Store(fixture, 0, new(2026, 8, 11), 1);
        var snapshot = fixture.Memory.Snapshot(true, true, true, Now);
        Assert.Equal(ObservationFreshnessState.Current, snapshot.Watchlist[0].Freshness);
        Assert.All(snapshot.Watchlist.Skip(1), item => Assert.Equal(ObservationFreshnessState.Unavailable, item.Freshness));
        Assert.Equal("PARTIAL", fixture.Memory.Overview(fixture.Options, new(), true, Now).Freshness);
        Assert.Equal("UNKNOWN", fixture.Memory.Overview(fixture.Options, new(), false, Now).Freshness);
        var evidence = snapshot.Watchlist[0].StoredEvidence!;
        Assert.Equal("UNKNOWN", evidence.SessionCoverage);
        Assert.Null(evidence.GapCount); Assert.Null(evidence.CorrectionCount);
        Assert.False(snapshot.HistoricalMemory.GapCountVerified);
        Assert.False(snapshot.HistoricalMemory.CorrectionCountVerified);
    }

    [Fact]
    public void CompletePriceUniverseIsCurrentOnlyForTheConfiguredDueEodSession()
    {
        using var fixture = new OverviewFixture();
        for (var i = 0; i < EodhdCatalog.Watchlist.Length; i++) Store(fixture, i, new(2026, 8, 7), (byte)(i + 1), Now.AddDays(-4));
        var beforeWindow = new DateTimeOffset(2026, 8, 10, 21, 0, 0, TimeSpan.Zero);
        Assert.Equal("CURRENT EOD", fixture.Memory.Overview(fixture.Options, new(), true, beforeWindow).Freshness);
        Assert.Equal("STALE", fixture.Memory.Overview(fixture.Options, new(), true, beforeWindow.AddHours(1)).Freshness);
        Assert.Equal("CURRENT EOD", fixture.Memory.Overview(fixture.Options, new() { ProviderWindowStartUtcHour = 23 }, true, beforeWindow.AddHours(1)).Freshness);
        var weekend = new DateTimeOffset(2026, 8, 8, 23, 0, 0, TimeSpan.Zero);
        Assert.Equal("CURRENT EOD", fixture.Memory.Overview(fixture.Options, new(), true, weekend).Freshness);
        Assert.Equal("STALE", fixture.Memory.Overview(fixture.Options, new(), true, Now).Freshness);
    }

    [Fact]
    public void FutureAcquisitionAndNonSessionRowsDoNotCertifyCurrentEvidence()
    {
        using var fixture = new OverviewFixture();
        Store(fixture, 0, new(2026, 8, 11), 1, Now.AddDays(1));
        Store(fixture, 1, new(2026, 8, 8), 2);
        var snapshot = fixture.Memory.Snapshot(true, true, true, Now);
        Assert.All(snapshot.Watchlist.Take(2), item => Assert.Equal(ObservationFreshnessState.Unavailable, item.Freshness));
        Assert.Equal("PARTIAL", fixture.Memory.Overview(fixture.Options, new(), true, Now).Freshness);
    }

    [Fact]
    public void StoredSourceEvidenceKeepsCorrectionsOutsideTheChartAndDoesNotInventCounts()
    {
        using var fixture = new OverviewFixture();
        var instrument = EodhdCatalog.Watchlist[0];
        var dates = Enumerable.Range(0, 500).Select(i => new DateOnly(2024, 1, 2).AddDays(i))
            .Where(UsMarketCalendar.IsSession).Take(300).ToArray();
        var bars = dates.Select((day, i) => new EodhdDailyBar(day, 100 + i, 102 + i, 99 + i, 101 + i, 101 + i, 1000)).ToArray();
        var original = fixture.Memory.Store(instrument, bars, [1], dates[0], dates[^1], Now.AddDays(-2), Now.AddDays(-2), 0);
        var correction = fixture.Memory.Store(instrument, [bars[0] with { Close = 102 }], [2], dates[0], dates[0], Now.AddDays(-1), Now.AddDays(-1), 0);
        var snapshot = fixture.Memory.Snapshot(true, true, true, Now);
        var item = snapshot.Watchlist[0]; var evidence = item.StoredEvidence!;
        Assert.Equal(300, evidence.ObservationCount); Assert.Equal(260, item.History.Count);
        Assert.Equal(dates[0], evidence.CoverageFrom); Assert.Equal(dates[^1], evidence.CoverageTo);
        Assert.Equal(original, evidence.LatestPriceRevisionId);
        Assert.Equal(Now.AddDays(-1), evidence.LastAcquiredAtUtc);
        Assert.Equal(new[] { original, correction }.Order(StringComparer.Ordinal), evidence.Sources.Select(x => x.RevisionId).Order(StringComparer.Ordinal));
        Assert.Equal(300, evidence.Sources.Sum(x => x.ObservationCount));
        Assert.Null(evidence.CorrectionCount); Assert.Null(evidence.GapCount);
        Assert.Null(snapshot.HistoricalMemory.ActiveRevisionId);
        Assert.Equal(new[] { original, correction }.Order(StringComparer.Ordinal), snapshot.HistoricalMemory.SourceRevisionIds);
        Assert.Equal(dates[40], DateOnly.FromDateTime(item.History[0].ObservedAtUtc.UtcDateTime));
        Assert.Empty(snapshot.Watchlist[1].StoredEvidence!.Sources);
        Assert.Null(snapshot.Watchlist[1].StoredEvidence!.CoverageFrom);
    }

    [Fact]
    public void ActualCanonicalSourceMetadataDoesNotRelabelOtherProvidersAsEodhd()
    {
        using var fixture = new OverviewFixture();
        Store(fixture, 0, new(2026, 8, 11), 1);
        var originalRevision = Store(fixture, 1, new(2026, 8, 10), 2);
        using var connection = fixture.Open(); using var command = connection.CreateCommand();
        command.CommandText = """
            UPDATE revisions SET revision_id='fixture-wiki-revision' WHERE revision_id=$revision;
            UPDATE acquisitions SET revision_id='fixture-wiki-revision' WHERE revision_id=$revision;
            UPDATE observations SET provider='WIKI',product='qualified archive',policy='fixture-policy',
              revision_id='fixture-wiki-revision' WHERE instrument_id=$instrument;
            """;
        command.Parameters.AddWithValue("$revision", originalRevision);
        command.Parameters.AddWithValue("$instrument", EodhdCatalog.Watchlist[1].InstrumentId); command.ExecuteNonQuery();
        var snapshot = fixture.Memory.Snapshot(true, true, true, Now);
        Assert.Equal("EODHD", Assert.Single(snapshot.Watchlist[0].StoredEvidence!.Sources).Provider);
        var wiki = Assert.Single(snapshot.Watchlist[1].StoredEvidence!.Sources);
        Assert.Equal("WIKI", wiki.Provider); Assert.Equal("fixture-wiki-revision", wiki.RevisionId);
        Assert.Equal("Mixed", snapshot.HistoricalMemory.Provider);
        Assert.Equal("Mixed", snapshot.HistoricalMemory.Product);
        Assert.Equal("EODHD Free", snapshot.Provider.DisplayName);
        Assert.False(snapshot.Safety.LiveTradingEnabled); Assert.False(snapshot.Safety.PaperTradingEnabled);
        Assert.False(snapshot.Safety.BrokerConnected);
    }

    [Fact]
    public void InternalMissingDatesDoNotBecomeVerifiedZeroGapsOrCompleteHistory()
    {
        using var fixture = new OverviewFixture();
        Store(fixture, 0, new(2026, 8, 7), 1);
        Store(fixture, 0, new(2026, 8, 11), 2);
        var item = fixture.Memory.Snapshot(true, true, true, Now).Watchlist[0];
        Assert.Equal(ObservationFreshnessState.Current, item.Freshness);
        Assert.Equal(2, item.StoredEvidence!.ObservationCount);
        Assert.Equal("UNKNOWN", item.StoredEvidence.SessionCoverage);
        Assert.Null(item.StoredEvidence.GapCount);
        Assert.Equal(new DateOnly(2026, 8, 7), item.StoredEvidence.CoverageFrom);
        Assert.Equal(new DateOnly(2026, 8, 11), item.StoredEvidence.CoverageTo);
    }
}
