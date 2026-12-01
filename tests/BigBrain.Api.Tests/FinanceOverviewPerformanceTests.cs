using System.Diagnostics;
using System.Globalization;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Tests;

public sealed class FinanceOverviewPerformanceTests(ITestOutputHelper output)
{
    [Fact]
    public void SyntheticScalePreservesCatalogAndCanonicalObservation()
    {
        using var fixture = new OverviewFixture();
        var memory = fixture.Memory;
        using var c = fixture.Open();
        using (var seed = c.CreateCommand())
        {
            // Eight instruments, 260 session keys, 120 immutable overlapping acquisitions.
            seed.CommandText = """
                WITH RECURSIVE d(n) AS (VALUES(0) UNION ALL SELECT n+1 FROM d WHERE n<259),
                  r(n) AS (VALUES(0) UNION ALL SELECT n+1 FROM r WHERE n<119)
                INSERT INTO observations SELECT 'EODHD','Free','synthetic',$instrument,$symbol,$symbol,'XNAS',
                  date('2025-01-02','+'||d.n||' days'),'100','102','99',CAST(100+r.n AS TEXT),'100',1000,
                  strftime('%Y-%m-%dT22:00:00+00:00','2026-01-01','+'||r.n||' days'),
                  'synthetic-'||r.n FROM d CROSS JOIN r;
                """;
            seed.Parameters.AddWithValue("$instrument", ""); seed.Parameters.AddWithValue("$symbol", "");
            foreach (var instrument in EodhdCatalog.Watchlist)
            {
                seed.Parameters["$instrument"].Value = instrument.InstrumentId;
                seed.Parameters["$symbol"].Value = instrument.Symbol;
                seed.ExecuteNonQuery();
            }
        }
        var dates = Enumerable.Range(0, 366).Select(i => new DateOnly(2025, 1, 1).AddDays(i)).Where(UsMarketCalendar.IsSession).Take(250).ToArray();
        var bars = EodhdCatalog.Watchlist.SelectMany(instrument => dates.Select((date, i) =>
            new BacktestMarketBar(new(instrument.InstrumentId), "synthetic-market", date, 100 + i % 30, 101 + i % 30,
                new DateTimeOffset(2024, 12, 31, 0, 0, 0, TimeSpan.Zero), 10000))).ToArray();
        var strategy = new BuyAndHoldResearchStrategy();
        const int runCount = 96;
        for (var i = 0; i < runCount; i++)
        {
            var config = new BacktestRunConfiguration(["synthetic-market"], "synthetic-feature", strategy.Identity,
                strategy.Parameters, DeterministicBacktestEngine.SimulationModel, BacktestCostModel.Conservative,
                100000, EodhdCatalog.Watchlist.Select(x => x.InstrumentId).ToArray(), dates[0], dates[^1],
                DeterministicBacktestEngine.SizingPolicy, i, FillModel: BacktestFillModel.NextSessionOpen);
            FinanceBacktestPersistence.PersistBacktest(c, DeterministicBacktestEngine.Run(config, strategy, bars, []));
        }
        using (var size = c.CreateCommand())
        {
            size.CommandText = "SELECT SUM(length(result_json)) FROM backtest_runs";
            output.WriteLine($"SCALE observations=249600 runs={runCount} result-json-bytes={size.ExecuteScalar()}");
        }
        using var reader = new EodhdFinanceBacktestReader(memory);
        var cold = Measure("catalog cold", reader.GetCatalog);
        var warm = Measure("catalog repeated", reader.GetCatalog);
        Assert.Equal(runCount, cold.Runs.Count);
        Assert.Equal(JsonSerializer.Serialize(cold.Runs), JsonSerializer.Serialize(warm.Runs));
        var observation = Measure("observation cold", () => memory.Snapshot(true, true, true));
        var repeated = Measure("observation repeated", () => memory.Snapshot(true, true, true));
        Assert.Equal(JsonSerializer.Serialize(observation.Watchlist), JsonSerializer.Serialize(repeated.Watchlist));
        Assert.Equal(8, observation.Watchlist.Count);
        Assert.Equal(2080, observation.HistoricalMemory.ObservationCount);

        // Every latest revision must still win; no limit may truncate the canonical history first.
        Assert.All(observation.Watchlist, x => Assert.Equal(219m, x.Price));
    }

    [Fact]
    public void CanonicalProjectionRetainsFullCoverageAndCorrectionPrecedenceBeyondChartLimit()
    {
        using var fixture = new OverviewFixture();
        var instrument = EodhdCatalog.Watchlist[0];
        var dates = Enumerable.Range(0, 500).Select(i => new DateOnly(2024, 1, 2).AddDays(i))
            .Where(UsMarketCalendar.IsSession).Take(300).ToArray();
        var bars = dates.Select((date, i) => new EodhdDailyBar(date, 100 + i, 102 + i, 99 + i, 101 + i, 101 + i, 1000)).ToArray();
        var acquired = new DateTimeOffset(2026, 8, 1, 0, 0, 0, TimeSpan.Zero);
        fixture.Memory.Store(instrument, bars, [1], dates[0], dates[^1], acquired, acquired, 0);
        // A later acquisition changes an OLD date, and must affect canonical lineage/update time
        // without truncating full coverage or entering the 260-point chart.
        fixture.Memory.Store(instrument, [bars[0] with { Close = 102 }], [2], dates[0], dates[0], acquired.AddDays(1), acquired.AddDays(1), 0);
        var snapshot = fixture.Memory.Snapshot(true, true, true);
        Assert.Equal(300, snapshot.HistoricalMemory.ObservationCount);
        Assert.Equal(dates[0], snapshot.HistoricalMemory.CoverageFrom);
        Assert.Equal(dates[^1], snapshot.HistoricalMemory.CoverageTo);
        Assert.Equal(acquired.AddDays(1), snapshot.LatestMarketDataUpdateUtc);
        var selected = snapshot.Watchlist.Single(x => x.InstrumentId == instrument.InstrumentId);
        Assert.Equal(400m, selected.Price);
        Assert.Equal(260, selected.History.Count);
        Assert.Equal(dates[40], DateOnly.FromDateTime(selected.History[0].ObservedAtUtc.UtcDateTime));
        // Same acquisition timestamp resolves by revision ID, exactly as the previous window query.
        var left = fixture.Memory.Store(instrument, [bars[^1] with { Close = 401 }], [3], dates[^1], dates[^1], acquired.AddDays(2), acquired.AddDays(2), 0);
        var right = fixture.Memory.Store(instrument, [bars[^1] with { Close = 402 }], [4], dates[^1], dates[^1], acquired.AddDays(2), acquired.AddDays(2), 0);
        var corrected = fixture.Memory.Snapshot(true, true, true);
        Assert.Equal(string.CompareOrdinal(left, right) > 0 ? 401m : 402m, corrected.Watchlist[0].Price);
        Assert.Equal(300, corrected.HistoricalMemory.ObservationCount);
    }

    private T Measure<T>(string label, Func<T> read)
    {
        var bytes = GC.GetTotalAllocatedBytes(true); var timer = Stopwatch.StartNew();
        var value = read(); timer.Stop();
        output.WriteLine($"{label}: {timer.Elapsed.TotalMilliseconds:F1} ms; allocated={GC.GetTotalAllocatedBytes(true) - bytes}");
        return value;
    }
}

internal sealed class OverviewFixture : IDisposable
{
    private readonly string root = Path.Combine(Path.GetTempPath(), "finance-overview-synthetic-" + Guid.NewGuid().ToString("N"));
    internal EodhdFinanceOptions Options { get; }
    internal EodhdMarketMemory Memory { get; }
    internal OverviewFixture()
    {
        Options = new() { DatabasePath = Path.Combine(root, "finance.db"), PayloadDirectory = Path.Combine(root, "payload") };
        Memory = new(Options);
    }
    internal SqliteConnection Open()
    {
        var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = Options.DatabasePath, Pooling = false }.ToString());
        c.Open(); return c;
    }
    public void Dispose() => Directory.Delete(root, true);
}
