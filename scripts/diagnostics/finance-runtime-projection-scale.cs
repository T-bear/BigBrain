// Manual synthetic-only acceptance probe. AssemblyName BigBrain.Api.Tests, reference the
// exact reconstructed candidate API. Never starts the host, provider, scheduler or a model.
using System.Diagnostics;
using System.Globalization;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.AspNetCore.Http;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.DependencyInjection;

var root = Path.GetFullPath(args[0]); Directory.CreateDirectory(root);
var path = Path.Combine(root, "synthetic.db");
var options = new EodhdFinanceOptions { DatabasePath = path, PayloadDirectory = Path.Combine(root, "payload") };
var jsonOptions = new JsonSerializerOptions(JsonSerializerDefaults.Web);
if (args.Length > 1 && args[1] == "read")
{
    var reopened = Measure("restart-process-startup", () => new EodhdMarketMemory(options));
    await Readers(reopened, "fresh-process");
    return;
}
if (File.Exists(path) && !(args.Length > 1 && args[1] == "initialize")) throw new InvalidOperationException("Use an empty synthetic directory.");
using var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = path, Pooling = false }.ToString()); c.Open();
if (args.Length > 1 && args[1] == "initialize") { await InitializeAndRead(); return; }
_ = new EodhdMarketMemory(options);
// Seed a legacy database: remove ONLY derived structures from this disposable fixture.
using (var q = c.CreateCommand())
{
    q.CommandText = "SELECT name FROM sqlite_master WHERE type='trigger' AND (name LIKE 'retention_%' OR name LIKE 'backtest_catalog_%')";
    var names = new List<string>(); using (var r = q.ExecuteReader()) while (r.Read()) names.Add(r.GetString(0));
    foreach (var name in names) Exec("DROP TRIGGER " + name);
}
Exec("DROP TABLE finance_retention_counts; DROP TABLE backtest_catalog_projection; DROP TABLE backtest_catalog_pending; DROP INDEX ix_observations_canonical_read;");
var strategy = new BuyAndHoldResearchStrategy();
var dates = new[] { new DateOnly(2025, 1, 2), new DateOnly(2025, 1, 3), new DateOnly(2025, 1, 6) };
var config = new BacktestRunConfiguration(["synthetic-market"], "synthetic-feature", strategy.Identity,
    strategy.Parameters, DeterministicBacktestEngine.SimulationModel, BacktestCostModel.Conservative,
    100000, ["US:XNAS:TEST"], dates[0], dates[^1], DeterministicBacktestEngine.SizingPolicy, 0,
    FillModel: BacktestFillModel.NextSessionOpen);
var result = DeterministicBacktestEngine.Run(config, strategy, dates.Select((day, i) =>
    new BacktestMarketBar(new("US:XNAS:TEST"), "synthetic-market", day, 100+i, 101+i,
        new DateTimeOffset(2024, 12, 31, 0, 0, 0, TimeSpan.Zero), 10000)).ToArray(), []);
var template = result.Events.MinBy(e => JsonSerializer.Serialize(e, jsonOptions).Length)! with { Detail = "", InstrumentId = "S" };
const int runs = 1038, totalEvents = 8390282, totalFeatures = 1937187, totalFills = 52850, totalEquity = 189159;
const long totalBytes = 3534664119;
var sizes = Enumerable.Range(0, runs).Select(i => i == 0 ? 11525764L : new long[] { 1100000, 2300000, 3600000, 6600000 }[i % 4]).ToArray();
var adjustment = totalBytes - sizes.Sum();
for (var i = 1; i < runs; i++) sizes[i] += adjustment / (runs-1) + (i <= Math.Abs(adjustment % (runs-1)) ? Math.Sign(adjustment) : 0);
long seededBytes = 0; var seededEvents = 0; var seededFills = 0; var seededEquity = 0;
var timer = Stopwatch.StartNew();
for (var i = 0; i < runs; i++)
{
    var eventCount = i == runs-1 ? totalEvents-seededEvents : (int)(sizes[i] * totalEvents / totalBytes);
    var fillCount = totalFills / runs + (i < totalFills % runs ? 1 : 0);
    var equityCount = totalEquity / runs + (i < totalEquity % runs ? 1 : 0);
    var events = Enumerable.Range(0, eventCount).Select(n => template with { Sequence = n }).ToArray();
    var value = result with { RunId = "synthetic-"+i.ToString("D4", CultureInfo.InvariantCulture), Events = events,
        Fills = Enumerable.Range(0, fillCount).Select(n => result.Fills[0] with { FillId = "fill-"+n }).ToArray(),
        EquityCurve = Enumerable.Range(0, equityCount).Select(n => result.EquityCurve[0] with { Session = dates[0].AddDays(n) }).ToArray() };
    var json = JsonSerializer.Serialize(value, jsonOptions);
    var padding = checked((int)(sizes[i] - json.Length));
    if (padding < 0) throw new InvalidOperationException("Synthetic event shape exceeds target JSON bytes.");
    for (var n = 0; n < eventCount; n++) events[n] = events[n] with { Detail = new string('s', padding/eventCount + (n < padding%eventCount ? 1 : 0)) };
    json = JsonSerializer.Serialize(value, jsonOptions);
    if (json.Length != sizes[i]) throw new InvalidOperationException("Synthetic byte distribution mismatch.");
    using var transaction = c.BeginTransaction();
    using var insert = c.CreateCommand(); insert.Transaction = transaction;
    insert.CommandText = """
        INSERT INTO backtest_runs VALUES($id,$checksum,'buy-and-hold','v1','conservative-v1','synthetic-feature',
          '["synthetic-market"]','2025-01-02','2025-01-06',$json,'2026-12-02T00:00:00Z');
        INSERT INTO backtest_events SELECT $id,json_extract(value,'$.sequence'),value FROM json_each($json,'$.events');
        INSERT INTO backtest_fills SELECT $id,json_extract(value,'$.fillId'),value FROM json_each($json,'$.fills');
        INSERT INTO backtest_equity SELECT $id,json_extract(value,'$.session'),value FROM json_each($json,'$.equityCurve');
        """;
    insert.Parameters.AddWithValue("$id", value.RunId); insert.Parameters.AddWithValue("$checksum", value.Checksum); insert.Parameters.AddWithValue("$json", json);
    insert.ExecuteNonQuery(); transaction.Commit();
    seededBytes += json.Length; seededEvents += eventCount; seededFills += fillCount; seededEquity += equityCount;
    if ((i+1)%200 == 0) Console.WriteLine(JsonSerializer.Serialize(new { phase="seed-progress", runs=i+1, ms=timer.Elapsed.TotalMilliseconds }));
}
Measure("seed-features", () => Exec($"""
    WITH RECURSIVE n(i) AS (VALUES(0) UNION ALL SELECT i+1 FROM n WHERE i+1<{totalFeatures})
    INSERT INTO feature_values SELECT 'synthetic-feature','instrument-'||(i%8),'definition-'||(i/2080),'v1','synthetic',
      date('2025-01-02','+'||((i/8)%260)||' days'),'1','synthetic-market','2025-01-02','2025-12-31',
      '2026-01-01T00:00:00Z','Available','Good','v1' FROM n;
    """));
Measure("seed-observations", () => Exec("""
    WITH RECURSIVE n(i) AS (VALUES(0) UNION ALL SELECT i+1 FROM n WHERE i<80273)
    INSERT INTO observations SELECT 'EODHD','Free','synthetic','instrument-'||(i%8),'S'||(i%8),'S'||(i%8),'XNAS',
      date('2025-01-02','+'||((i/8)%260)||' days'),'100','102','99','101','101',1000,
      strftime('%Y-%m-%dT22:00:00+00:00','2026-01-01','+'||(i/2080)||' days'),'revision-'||(i/2080) FROM n;
    """));
// Use real watchlist identities so HTTP serialization includes all eight 260-point charts.
for (var i=0; i<8; i++)
{
    using var q=c.CreateCommand(); q.CommandText="UPDATE observations SET instrument_id=$instrument,symbol=$symbol WHERE instrument_id=$old";
    q.Parameters.AddWithValue("$instrument",EodhdCatalog.Watchlist[i].InstrumentId); q.Parameters.AddWithValue("$symbol",EodhdCatalog.Watchlist[i].Symbol);
    q.Parameters.AddWithValue("$old","instrument-"+i); q.ExecuteNonQuery();
}
Exec("PRAGMA wal_checkpoint(TRUNCATE)");
Console.WriteLine(JsonSerializer.Serialize(new { phase="seed-complete", runs, seededBytes, maxJsonBytes=sizes.Max(), seededEvents, seededFills, seededEquity, totalFeatures, observations=80274, databaseBytes=new FileInfo(path).Length, ms=timer.Elapsed.TotalMilliseconds }));
await InitializeAndRead();

async Task InitializeAndRead()
{
var memory = Measure("legacy-startup-schema-and-index", () => new EodhdMarketMemory(options));
await Readers(memory, "pending");
// Exercise cancellation during the actual large-table COUNT, then resume normally.
using (var cancellation = new CancellationTokenSource())
{
    cancellation.CancelAfter(TimeSpan.FromMilliseconds(20));
    var watch = Stopwatch.StartNew();
    try { memory.RefreshReadProjections(cancellation.Token); throw new InvalidOperationException("Expected initialization cancellation."); }
    catch (OperationCanceledException) { Console.WriteLine(JsonSerializer.Serialize(new { phase="initialization-cancelled", ms=watch.Elapsed.TotalMilliseconds })); }
}
Measure("background-initialization", () => { memory.RefreshReadProjections(); return true; });
await Readers(memory, "initialized");
// A real unrelated commit must not reread 3.53 GB of results.
Exec("UPDATE finance_cadence SET updated_utc='2026-12-02T01:00:00Z' WHERE singleton=1");
await Readers(memory, "after-unrelated-commit");
Measure("ready-restart", () => new EodhdMarketMemory(options));
using (var q=c.CreateCommand())
{
    q.CommandText="SELECT table_name,row_count FROM finance_retention_counts ORDER BY table_name";
    using var r=q.ExecuteReader(); while(r.Read()) Console.WriteLine(JsonSerializer.Serialize(new { phase="exact-count", table=r.GetString(0), rows=r.GetInt64(1) }));
}
Measure("full-result-retrieval-largest", () => memory.BacktestResult("synthetic-0000")!.Events.Count);
Exec("PRAGMA wal_checkpoint(TRUNCATE)");
Console.WriteLine(JsonSerializer.Serialize(new { phase="final-storage", databaseBytes=new FileInfo(path).Length }));

}

int Exec(string sql) { using var q=c.CreateCommand(); q.CommandText=sql; return q.ExecuteNonQuery(); }
T Measure<T>(string phase, Func<T> action)
{
    var before=GC.GetTotalAllocatedBytes(true); var watch=Stopwatch.StartNew(); var value=action(); watch.Stop();
    Console.WriteLine(JsonSerializer.Serialize(new { phase, ms=watch.Elapsed.TotalMilliseconds, allocatedBytes=GC.GetTotalAllocatedBytes(true)-before })); return value;
}
async Task Readers(EodhdMarketMemory store, string label)
{
    using var services = new ServiceCollection().AddLogging().AddOptions().BuildServiceProvider();
    using var reader = new EodhdFinanceBacktestReader(store);
    foreach (var phase in new[] { "catalog-cold", "catalog-repeat", "observation-cold", "observation-repeat" })
    {
        var before=GC.GetTotalAllocatedBytes(true); var watch=Stopwatch.StartNew();
        var context = new DefaultHttpContext { RequestServices=services }; context.Response.Body=Stream.Null;
        var response=phase.StartsWith("catalog", StringComparison.Ordinal)
            ? FinanceEndpoints.ReadProjectionResult(reader.GetCatalog)
            : FinanceEndpoints.ReadProjectionResult(() => store.Snapshot(false,false,false));
        await response.ExecuteAsync(context);
        watch.Stop(); Console.WriteLine(JsonSerializer.Serialize(new { phase=label+"-"+phase, status=context.Response.StatusCode,
            ms=watch.Elapsed.TotalMilliseconds, allocatedBytes=GC.GetTotalAllocatedBytes(true)-before }));
    }
}
