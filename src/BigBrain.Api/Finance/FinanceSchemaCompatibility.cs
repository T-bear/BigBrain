using System.Globalization;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

// PR145 aaaf7d7 reference only. Never registered with the startup migrator.
internal static class FinanceSchemaCompatibility
{
    internal const string PilotShape = """
        CREATE TABLE IF NOT EXISTS acquisitions(
          id INTEGER PRIMARY KEY AUTOINCREMENT, provider_symbol TEXT NOT NULL, requested_from TEXT NOT NULL,
          requested_to TEXT NOT NULL, started_utc TEXT NOT NULL, completed_utc TEXT NOT NULL,
          outcome TEXT NOT NULL, rows INTEGER NOT NULL, retries INTEGER NOT NULL,
          checksum TEXT, revision_id TEXT, reason TEXT NOT NULL);
        ALTER TABLE acquisitions ADD COLUMN endpoint TEXT NOT NULL DEFAULT 'eod';
        CREATE TABLE eodhd_action_revisions(
          revision_id TEXT PRIMARY KEY, acquisition_id INTEGER NOT NULL UNIQUE, endpoint TEXT NOT NULL,
          provider TEXT NOT NULL, product TEXT NOT NULL, instrument_id TEXT NOT NULL, provider_symbol TEXT NOT NULL,
          mic TEXT NOT NULL, requested_from TEXT NOT NULL, requested_to TEXT NOT NULL,
          available_utc TEXT NOT NULL, policy_json TEXT NOT NULL, adapter_version TEXT NOT NULL,
          checksum TEXT NOT NULL, payload BLOB NOT NULL);
        CREATE TABLE eodhd_action_events(
          event_id TEXT NOT NULL, revision_id TEXT NOT NULL, previous_revision_id TEXT,
          ex_date TEXT NOT NULL, available_utc TEXT NOT NULL, content_hash TEXT NOT NULL, normalized_json TEXT NOT NULL,
          PRIMARY KEY(event_id,revision_id));
        CREATE INDEX ix_eodhd_action_latest ON eodhd_action_events(event_id,available_utc DESC);
        CREATE TRIGGER eodhd_action_revisions_no_update BEFORE UPDATE ON eodhd_action_revisions
          BEGIN SELECT RAISE(ABORT,'Action revisions are immutable'); END;
        CREATE TRIGGER eodhd_action_events_no_update BEFORE UPDATE ON eodhd_action_events
          BEGIN SELECT RAISE(ABORT,'Action events are immutable'); END;
        """;
    private static readonly Lazy<Dictionary<string, string>> Expected = new(() =>
    {
        using var c = new SqliteConnection("Data Source=:memory:"); c.Open();
        using var command = c.CreateCommand(); command.CommandText = PilotShape; command.ExecuteNonQuery();
        return Shapes(c);
    });

    internal static int Version(SqliteConnection connection)
    {
        using var command = connection.CreateCommand();
        command.CommandText = "SELECT COALESCE(MAX(version),0) FROM finance_schema_migrations";
        var version = Convert.ToInt32(command.ExecuteScalar(), CultureInfo.InvariantCulture);
        if (version > 99)
        {
            if (version != 100) throw new InvalidDataException("Unsupported Finance schema.");
            command.CommandText = "SELECT COUNT(*) FROM finance_schema_migrations WHERE version IN (1,90,91,92,93,94,95,96,97,98,99) OR (version=100 AND name='EODHD source-specific corporate action evidence')";
            if (Convert.ToInt32(command.ExecuteScalar(), CultureInfo.InvariantCulture) != 12)
                throw new InvalidDataException("Incomplete Finance pilot migration history.");
            var actual = Shapes(connection);
            if (actual.Count != Expected.Value.Count || Expected.Value.Any(x => !actual.TryGetValue(x.Key, out var value) || value != x.Value))
                throw new InvalidDataException("Unsupported Finance pilot schema shape.");
        }
        return version;
    }

    // Price-specific journal access; budgets deliberately query all endpoints.
    internal static string PricePredicate(SqliteConnection connection) => Version(connection) == 100 ? "endpoint='eod'" : "1=1";

    private static Dictionary<string, string> Shapes(SqliteConnection connection)
    {
        using var command = connection.CreateCommand();
        command.CommandText = "SELECT name,sql FROM sqlite_master WHERE tbl_name IN ('acquisitions','eodhd_action_revisions','eodhd_action_events') AND sql IS NOT NULL ORDER BY name";
        using var reader = command.ExecuteReader(); var result = new Dictionary<string, string>(StringComparer.Ordinal);
        while (reader.Read()) result.Add(reader.GetString(0), string.Join(" ", reader.GetString(1).Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries)));
        return result;
    }
}
