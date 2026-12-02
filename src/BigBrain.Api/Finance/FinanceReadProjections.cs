using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

internal sealed class FinanceReadProjectionPendingException() : Exception("Finance read projections are initializing.");

// Additive, rebuildable derived data. Original results and all child history remain untouched.
internal sealed partial class EodhdMarketMemory
{
    internal static readonly string[] RetentionTables = [
        "observations", "revisions", "payloads", "feature_values", "feature_revisions",
        "backtest_runs", "backtest_events", "backtest_fills", "backtest_equity",
        "robustness_evaluations", "robustness_windows", "robustness_parameter_sensitivity",
        "robustness_cost_sensitivity", "robustness_run_references"];

    private static void InitializeReadProjectionStorage(SqliteConnection connection)
    {
        using var transaction = connection.BeginTransaction();
        Execute(connection, transaction, """
            CREATE TABLE IF NOT EXISTS finance_retention_counts(table_name TEXT PRIMARY KEY, row_count INTEGER CHECK(row_count>=0), delta INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS backtest_catalog_projection(
              run_id TEXT PRIMARY KEY, checksum TEXT NOT NULL, strategy_id TEXT NOT NULL, cost_model TEXT NOT NULL,
              summary_json TEXT, error TEXT);
            CREATE INDEX IF NOT EXISTS ix_backtest_catalog_order ON backtest_catalog_projection(strategy_id,cost_model,run_id);
            CREATE TABLE IF NOT EXISTS backtest_catalog_pending(run_id TEXT PRIMARY KEY);
            CREATE TRIGGER IF NOT EXISTS backtest_catalog_insert AFTER INSERT ON backtest_runs BEGIN
              DELETE FROM backtest_catalog_projection WHERE run_id=NEW.run_id;
              INSERT OR IGNORE INTO backtest_catalog_pending VALUES(NEW.run_id);
            END;
            CREATE TRIGGER IF NOT EXISTS backtest_catalog_update AFTER UPDATE ON backtest_runs BEGIN
              DELETE FROM backtest_catalog_projection WHERE run_id IN (OLD.run_id,NEW.run_id);
              DELETE FROM backtest_catalog_pending WHERE run_id=OLD.run_id;
              INSERT OR IGNORE INTO backtest_catalog_pending VALUES(NEW.run_id);
            END;
            CREATE TRIGGER IF NOT EXISTS backtest_catalog_delete AFTER DELETE ON backtest_runs BEGIN
              DELETE FROM backtest_catalog_projection WHERE run_id=OLD.run_id;
              DELETE FROM backtest_catalog_pending WHERE run_id=OLD.run_id;
            END;
            INSERT OR IGNORE INTO backtest_catalog_pending
              SELECT run_id FROM backtest_runs WHERE run_id NOT IN (SELECT run_id FROM backtest_catalog_projection);
            """);
        foreach (var table in RetentionTables)
        {
            // Empty databases are immediately ready. EXISTS never traverses a large table.
            // NULL is unknown, never an invented zero. Trigger updates preserve NULL until counted.
            Execute(connection, transaction, $"""
                INSERT OR IGNORE INTO finance_retention_counts VALUES('{table}',
                  CASE WHEN EXISTS(SELECT 1 FROM {table}) THEN NULL ELSE 0 END,0);
                CREATE TRIGGER IF NOT EXISTS retention_{table}_insert AFTER INSERT ON {table} BEGIN
                  UPDATE finance_retention_counts SET row_count=row_count+1, delta=CASE WHEN row_count IS NULL THEN delta+1 ELSE 0 END WHERE table_name='{table}';
                END;
                CREATE TRIGGER IF NOT EXISTS retention_{table}_delete AFTER DELETE ON {table} BEGIN
                  UPDATE finance_retention_counts SET row_count=row_count-1, delta=CASE WHEN row_count IS NULL THEN delta-1 ELSE 0 END WHERE table_name='{table}';
                END;
                """);
        }
        transaction.Commit();
    }

    // Called by the background owner, never from GET. Each transaction is restartable.
    // SQLite's progress callback cancels long COUNT scans, not just the gap between tables.
    internal Action<string>? ReadProjectionCountTestHook { get; set; }

    internal void RefreshReadProjections(CancellationToken token = default)
    {
        using var connection = new SqliteConnection(ConnectionString); connection.Open();
        SQLitePCL.raw.sqlite3_progress_handler(connection.Handle, 1000, _ => token.IsCancellationRequested ? 1 : 0, null);
        try
        {
            foreach (var table in RetentionTables)
            {
                token.ThrowIfCancellationRequested();
                if (Scalar(connection, $"SELECT COUNT(*) FROM finance_retention_counts WHERE table_name='{table}' AND row_count IS NULL") == 0) continue;
                long count, delta;
                using (var snapshot = connection.BeginTransaction(deferred: true))
                {
                    using var read = connection.CreateCommand(); read.Transaction = snapshot;
                    read.CommandText = $"SELECT delta FROM finance_retention_counts WHERE table_name='{table}'";
                    delta = (long)read.ExecuteScalar()!;
                    read.CommandText = $"SELECT COUNT(*) FROM {table}";
                    count = (long)read.ExecuteScalar()!;
                    snapshot.Commit();
                }
                // No writer lock during the full scan. Triggers preserve every committed change
                // since this read snapshot; the short publication transaction reconciles them.
                ReadProjectionCountTestHook?.Invoke(table);
                token.ThrowIfCancellationRequested();
                using var transaction = connection.BeginTransaction();
                Execute(connection, transaction, $"""
                    UPDATE finance_retention_counts SET row_count=$count+delta-$delta,delta=0
                    WHERE table_name='{table}' AND row_count IS NULL;
                    """, ("$count", count), ("$delta", delta));
                token.ThrowIfCancellationRequested();
                transaction.Commit();
            }
            while (true)
            {
                token.ThrowIfCancellationRequested();
                if (Scalar(connection, "SELECT EXISTS(SELECT 1 FROM backtest_catalog_pending)") == 0) break;
                using var transaction = connection.BeginTransaction();
                using var command = connection.CreateCommand(); command.Transaction = transaction;
                command.CommandText = """
                    SELECT r.result_json,r.run_id,r.checksum,r.strategy_id,r.cost_model
                    FROM backtest_catalog_pending p JOIN backtest_runs r ON r.run_id=p.run_id LIMIT 1
                    """;
                using var reader = command.ExecuteReader();
                if (!reader.Read()) break;
                var json = reader.GetString(0); var id = reader.GetString(1); var checksum = reader.GetString(2);
                var strategy = reader.GetString(3); var cost = reader.GetString(4);
                reader.Close();
                try
                {
                    var result = DeserializeBacktest(json, id, checksum);
                    StoreBacktestSummary(connection, transaction, result, strategy, cost);
                }
                catch (Exception error) when (error is JsonException or InvalidDataException or ArgumentException or NullReferenceException)
                {
                    // Preserve damaged evidence; report a fixed error, never silently skip it.
                    Execute(connection, transaction, "INSERT OR REPLACE INTO backtest_catalog_projection VALUES($id,$checksum,$strategy,$cost,NULL,$error)",
                        ("$id", id), ("$checksum", checksum), ("$strategy", strategy), ("$cost", cost),
                        ("$error", error is JsonException ? "json" : "identity"));
                }
                Execute(connection, transaction, "DELETE FROM backtest_catalog_pending WHERE run_id=$id", ("$id", id));
                token.ThrowIfCancellationRequested();
                transaction.Commit();
            }
        }
        catch (SqliteException) when (token.IsCancellationRequested) { throw new OperationCanceledException(token); }
        finally { SQLitePCL.raw.sqlite3_progress_handler(connection.Handle, 0, null, null); }
    }

    internal static BacktestResult DeserializeBacktest(string json, string id, string checksum)
    {
        var result = JsonSerializer.Deserialize<BacktestResult>(json, BacktestJson);
        if (result is null || result.RunId != id || result.Checksum != checksum)
            throw new InvalidDataException("Stored backtest identity does not match its catalog row.");
        return result;
    }

    internal static void StoreBacktestSummary(SqliteConnection connection, SqliteTransaction transaction, BacktestResult result,
        string? strategy = null, string? cost = null)
    {
        var summary = Summary(result);
        Execute(connection, transaction, "INSERT OR REPLACE INTO backtest_catalog_projection VALUES($id,$checksum,$strategy,$cost,$json,NULL)",
            ("$id", result.RunId), ("$checksum", result.Checksum), ("$strategy", strategy ?? summary.StrategyId),
            ("$cost", cost ?? summary.CostModel), ("$json", JsonSerializer.Serialize(summary, BacktestJson)));
        Execute(connection, transaction, "DELETE FROM backtest_catalog_pending WHERE run_id=$id", ("$id", result.RunId));
    }

    private static Dictionary<string, int> ReadRetentionCounts(SqliteConnection connection)
    {
        using var command = connection.CreateCommand();
        command.CommandText = "SELECT table_name,row_count FROM finance_retention_counts";
        using var reader = command.ExecuteReader(); var counts = new Dictionary<string, int>(StringComparer.Ordinal);
        while (reader.Read())
        {
            if (reader.IsDBNull(1)) throw new FinanceReadProjectionPendingException();
            counts.Add(reader.GetString(0), checked((int)reader.GetInt64(1)));
        }
        if (RetentionTables.Any(t => !counts.ContainsKey(t))) throw new FinanceReadProjectionPendingException();
        return counts;
    }
}

internal sealed partial class FinanceReadProjectionWorker(EodhdMarketMemory memory,
    BigBrain.Api.SystemRecovery.SystemRecoveryCoordinator recovery, ILogger<FinanceReadProjectionWorker> logger) : BackgroundService
{
    [LoggerMessage(Level = LogLevel.Warning, Message = "Finance read projection refresh deferred after a SQLite failure.")]
    private static partial void RefreshDeferred(ILogger logger);

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        await recovery.WaitUntilRecoveredAsync(stoppingToken);
        while (!stoppingToken.IsCancellationRequested)
        {
            try { memory.RefreshReadProjections(stoppingToken); }
            catch (SqliteException) { RefreshDeferred(logger); }
            await Task.Delay(TimeSpan.FromSeconds(5), stoppingToken);
        }
    }
}
