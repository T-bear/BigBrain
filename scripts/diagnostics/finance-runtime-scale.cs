// Manual synthetic probe. Compile against the reconstructed PR139 API, with assembly
// name BigBrain.Api.Tests for existing internal access. Never starts the API/host.
using System.Diagnostics;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

var root = Path.GetFullPath(args[0]);
Directory.CreateDirectory(root);
var path = Path.Combine(root, "synthetic.db");
if (File.Exists(path)) throw new InvalidOperationException("Use an empty synthetic directory.");
var memory = new EodhdMarketMemory(new() { DatabasePath = path, PayloadDirectory = Path.Combine(root, "payload") });
using var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = path, Pooling = false }.ToString());
c.Open();
var dates = Enumerable.Range(0, 366).Select(i => new DateOnly(2025, 1, 1).AddDays(i)).Where(UsMarketCalendar.IsSession).Take(250).ToArray();
var strategy = new BuyAndHoldResearchStrategy();
var bars = EodhdCatalog.Watchlist.SelectMany(instrument => dates.Select((date, i) =>
    new BacktestMarketBar(new(instrument.InstrumentId), "synthetic-market", date, 100 + i % 30, 101 + i % 30,
        new DateTimeOffset(2024, 12, 31, 0, 0, 0, TimeSpan.Zero), 10000))).ToArray();
var config = new BacktestRunConfiguration(["synthetic-market"], "synthetic-feature", strategy.Identity,
    strategy.Parameters, DeterministicBacktestEngine.SimulationModel, BacktestCostModel.Conservative,
    100000, EodhdCatalog.Watchlist.Select(x => x.InstrumentId).ToArray(), dates[0], dates[^1],
    DeterministicBacktestEngine.SizingPolicy, 0, FillModel: BacktestFillModel.NextSessionOpen);
var result = DeterministicBacktestEngine.Run(config, strategy, bars, []);
FinanceBacktestPersistence.PersistBacktest(c, result);

// Duplicate only synthetic engine-shaped data. SQL/JSON identities agree, but these
// are scale fixtures, not independently checksummed scientific results.
Exec("PRAGMA wal_checkpoint(TRUNCATE)");
foreach (var target in new[] { 512, 4096 })
{
    Measure("seed-runs-" + target, () => Exec($"""
        WITH RECURSIVE n(i) AS (SELECT (SELECT COUNT(*) FROM backtest_runs)
          UNION ALL SELECT i+1 FROM n WHERE i+1<{target})
        INSERT INTO backtest_runs
        SELECT 'synthetic-'||i,checksum,strategy_id,strategy_version,cost_model,feature_revision_id,
          market_revisions_json,from_date,to_date,json_set(result_json,'$.runId','synthetic-'||i),created_utc
        FROM backtest_runs CROSS JOIN n WHERE run_id=$id
        """, result.RunId));
    Exec("PRAGMA wal_checkpoint(TRUNCATE)");
    using var reader = new EodhdFinanceBacktestReader(memory);
    Measure("catalog-cold-" + target, () => reader.GetCatalog().Runs.Count);
    Measure("catalog-warm-" + target, () => reader.GetCatalog().Runs.Count);
    // At 512 this changes cadence and invalidates the observer; at 4096 it repeats
    // the same value, so SQLite can avoid a changed-page commit/cache invalidation.
    Exec("UPDATE finance_cadence SET updated_utc='2026-12-02T00:00:00Z' WHERE singleton=1");
    Measure("catalog-after-unrelated-" + (target == 512 ? "changed-update-" : "same-value-update-") + target,
        () => reader.GetCatalog().Runs.Count);
}
using (var seed = c.CreateCommand())
{
    seed.CommandText = """
        WITH RECURSIVE d(n) AS (VALUES(0) UNION ALL SELECT n+1 FROM d WHERE n<259),
          r(n) AS (VALUES(0) UNION ALL SELECT n+1 FROM r WHERE n<999)
        INSERT INTO observations SELECT 'EODHD','Free','synthetic',$instrument,$symbol,$symbol,'XNAS',
          date('2025-01-02','+'||d.n||' days'),'100','102','99',CAST(100+r.n AS TEXT),'100',1000,
          strftime('%Y-%m-%dT22:00:00+00:00','2023-01-01','+'||r.n||' days'),
          'synthetic-'||r.n FROM d CROSS JOIN r;
        """;
    seed.Parameters.AddWithValue("$instrument", ""); seed.Parameters.AddWithValue("$symbol", "");
    foreach (var instrument in EodhdCatalog.Watchlist)
    {
        seed.Parameters["$instrument"].Value = instrument.InstrumentId;
        seed.Parameters["$symbol"].Value = instrument.Symbol;
        Measure("seed-observation-instrument", seed.ExecuteNonQuery);
    }
}
// Include real child-table shape: observation GET counts these, even when charts are tiny.
Measure("seed-events", () => Exec("""
    INSERT INTO backtest_events SELECT r.run_id,e.sequence,e.event_json
    FROM backtest_runs r CROSS JOIN backtest_events e
    WHERE e.run_id=$id AND r.run_id<>$id
    """, result.RunId));
Exec("PRAGMA wal_checkpoint(TRUNCATE)");
Console.WriteLine(JsonSerializer.Serialize(new { databaseBytes = new FileInfo(path).Length }));
Measure("observation-first", () => memory.Snapshot(false, false, false).HistoricalMemory.ObservationCount);
Measure("observation-repeat", () => memory.Snapshot(false, false, false).HistoricalMemory.ObservationCount);
// Split SQL work without modifying the production reader. No payloads are printed.
foreach (var table in new[] { "observations", "backtest_runs", "backtest_events" })
    Measure("count-" + table, () => { using var q = c.CreateCommand(); q.CommandText = "SELECT COUNT(*) FROM " + table; return Convert.ToInt64(q.ExecuteScalar(), System.Globalization.CultureInfo.InvariantCulture); });
Measure("json-bytes", () => { using var q = c.CreateCommand(); q.CommandText = "SELECT SUM(length(CAST(result_json AS BLOB))) FROM backtest_runs"; return Convert.ToInt64(q.ExecuteScalar(), System.Globalization.CultureInfo.InvariantCulture); });

int Exec(string sql, string? id = null)
{
    using var q = c.CreateCommand(); q.CommandText = sql;
    if (id is not null) q.Parameters.AddWithValue("$id", id);
    return q.ExecuteNonQuery();
}
void Measure<T>(string phase, Func<T> read)
{
    var before = GC.GetTotalAllocatedBytes(true); var timer = Stopwatch.StartNew();
    var value = read(); timer.Stop();
    Console.WriteLine(JsonSerializer.Serialize(new { phase, ms = timer.Elapsed.TotalMilliseconds,
        allocatedBytes = GC.GetTotalAllocatedBytes(true) - before, value }));
}
