using BigBrain.Api.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Tests;

public sealed class FinanceSchemaCompatibilityTests
{
    // Independent fixture copied verbatim from PR145 aaaf7d7, not the compatibility implementation.
    private const string Pilot = """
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
    private static void Execute(SqliteConnection c, string sql)
    { using var command = c.CreateCommand(); command.CommandText = sql; command.ExecuteNonQuery(); }
    internal static void AssertPilotSchema(OverviewFixture fixture)
    {
        using var expected = new SqliteConnection("Data Source=:memory:"); expected.Open(); Execute(expected, Pilot);
        using var actual = fixture.Open();
        const string sql = "SELECT name,sql FROM sqlite_master WHERE tbl_name IN ('acquisitions','eodhd_action_revisions','eodhd_action_events') AND sql IS NOT NULL ORDER BY name";
        static string[] Shapes(SqliteConnection c)
        {
            using var command = c.CreateCommand(); command.CommandText = sql;
            using var reader = command.ExecuteReader(); var rows = new List<string>();
            while (reader.Read()) rows.Add(reader.GetString(0) + ":" + string.Join(" ", reader.GetString(1).Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries)));
            return rows.ToArray();
        }
        Assert.Equal(Shapes(expected), Shapes(actual));
        Assert.Equal(100, FinanceSchemaCompatibility.Version(actual));
    }

    [Fact]
    public void StartupInstallsExactPilotAndReopenPreservesLegacyPaths()
    {
        using var f = new OverviewFixture();
        Assert.Equal(100, FinanceSchemaMigrator.State(f.Options.DatabasePath).CurrentVersion);
        var preview = f.Memory.PreviewDeletion();
        AssertPilotSchema(f);
        var memory = new EodhdMarketMemory(f.Options);
        Assert.Equal(100, FinanceSchemaMigrator.State(f.Options.DatabasePath).CurrentVersion);
        Assert.NotNull(memory.ReadLearningLedger());
        Assert.Null(memory.ReadFiniteResearchSession());
        EodhdMarketMemory.RequireObservationMaintenanceEvidence(f.Options.DatabasePath, DateTimeOffset.UtcNow);
        Assert.Equal(preview, memory.PreviewDeletion());
        Assert.NotEmpty(memory.ExecuteDeletion(preview, $"DELETE {preview.PreviewId}", DateTimeOffset.UtcNow));
    }

    [Theory]
    [InlineData("INSERT INTO finance_schema_migrations VALUES(101,'future','synthetic')")]
    [InlineData("DROP TRIGGER eodhd_action_events_no_update")]
    [InlineData("ALTER TABLE eodhd_action_events ADD COLUMN unexpected TEXT")]
    [InlineData("DROP INDEX ix_eodhd_action_latest")]
    [InlineData("DELETE FROM finance_schema_migrations WHERE version=99")]
    [InlineData("UPDATE finance_schema_migrations SET name='unknown' WHERE version=100")]
    public void RejectsUnknownOrIncompletePilotBeforeReopen(string mutation)
    {
        using var f = new OverviewFixture(); AssertPilotSchema(f);
        using (var c = f.Open()) Execute(c, mutation);
        Assert.Throws<InvalidDataException>(() => new EodhdMarketMemory(f.Options));
        Assert.Throws<InvalidDataException>(() => f.Memory.ReadLearningLedger());
        Assert.Throws<InvalidDataException>(() => f.Memory.ReadFiniteResearchSession());
        Assert.Throws<InvalidDataException>(() => EodhdMarketMemory.RequireObservationMaintenanceEvidence(f.Options.DatabasePath, DateTimeOffset.UtcNow));
    }

    [Fact]
    public void ActionSpacingAndRecoveryPreserveJournalAndRejectPriceWrites()
    {
        using var f = new OverviewFixture(); AssertPilotSchema(f);
        using (var c = f.Open()) Execute(c, "INSERT INTO acquisitions(id,provider_symbol,requested_from,requested_to,started_utc,completed_utc,outcome,rows,retries,reason,endpoint) VALUES(1,'AAPL.US','2025-08-18','2026-08-17','2026-08-18T01:00:00.0000000+00:00','2026-08-18T01:00:00.0000000+00:00','started',0,0,'synthetic','splits')");
        var instrument = EodhdCatalog.Watchlist.Single(x => x.ProviderSymbol == "AAPL.US");
        Assert.Throws<InvalidOperationException>(() => f.Memory.Store(instrument, [], [], new(2025, 8, 18), new(2026, 8, 17),
            new(2026, 8, 18, 1, 0, 0, TimeSpan.Zero), new(2026, 8, 18, 1, 0, 1, TimeSpan.Zero), 0, 1));
        Assert.Equal(0, f.Memory.RuntimeEvidence().Payloads);
        var memory = new EodhdMarketMemory(f.Options);
        var now = new DateTimeOffset(2026, 8, 18, 1, 0, 1, TimeSpan.Zero);
        Assert.Null(memory.TryReserveEodAcquisition(instrument, new(2025, 8, 18), new(2026, 8, 17), now));
        memory.InterruptEodAcquisition(1, now);
        memory.RecordFailure(instrument, new(2025, 8, 18), new(2026, 8, 17), now, "synthetic", 1);
        Assert.Throws<InvalidOperationException>(() => memory.Store(instrument, [], [], new(2025, 8, 18), new(2026, 8, 17), now, now, 0, 1));
        using var c2 = f.Open(); using var command = c2.CreateCommand();
        command.CommandText = "SELECT outcome || ':' || reason FROM acquisitions WHERE id=1";
        Assert.Equal("interrupted:marketData.acquisition.interruptedBeforeCommit", command.ExecuteScalar());
        Assert.Empty(memory.RuntimeEvidence().SuccessfulSymbols);
    }

    [Theory]
    [InlineData(1, 0, true)]
    [InlineData(20, 0, false)]
    [InlineData(1, 19, false)]
    public void ActionsDoNotSatisfyPriceAcquisitionButSpendGlobalBudget(int attempts, int retries, bool allowed)
    {
        using var f = new OverviewFixture(); AssertPilotSchema(f);
        using (var c = f.Open())
            for (var i = 0; i < attempts; i++) Execute(c, $"INSERT INTO acquisitions(provider_symbol,requested_from,requested_to,started_utc,completed_utc,outcome,rows,retries,reason,endpoint) VALUES('AAPL.US','2025-08-18','2026-08-17','2026-08-18T00:00:00.0000000+00:00','2026-08-18T00:00:00.0000000+00:00','success',0,{retries},'synthetic','div')");
        var memory = new EodhdMarketMemory(f.Options);
        Assert.True(memory.ShouldAcquire("AAPL.US", new(2026, 8, 18)));
        var id = memory.TryReserveEodAcquisition(EodhdCatalog.Watchlist.Single(x => x.ProviderSymbol == "AAPL.US"),
            new(2025, 8, 18), new(2026, 8, 17), new(2026, 8, 18, 1, 0, 0, TimeSpan.Zero));
        Assert.Equal(allowed, id is not null);
        Assert.Equal(attempts * (1 + retries) + (allowed ? 1 : 0), memory.RuntimeEvidence().ExternalRequests);
    }
}
