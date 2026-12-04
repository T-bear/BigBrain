using System.Globalization;
using System.Net;
using System.Text;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Tests;

public sealed class FinanceEodhdCorporateActionTests
{
    private static readonly DateTimeOffset Now = new(2026, 12, 3, 1, 0, 0, TimeSpan.Zero);
    private static readonly DateOnly From = new(2025, 12, 3), To = new(2026, 12, 2);
    private const string Dividend = """
        [{"date":"2026-11-09","declarationDate":"2026-10-29","recordDate":"2026-11-09",
        "paymentDate":"2026-11-12","period":"Quarterly","value":0.25,"unadjustedValue":0.26,"currency":"USD"}]
        """;
    private const string Split = """[{"date":"2026-08-31","split":"4/1"}]""";
    private static byte[] Bytes(string value) => Encoding.UTF8.GetBytes(value);

    [Fact]
    public void DividendPreservesQualifiedDatesRawCurrencyAndDistinctReportedAmount()
    {
        var action = Assert.Single(EodhdAdapter.ParseActions(Bytes(Dividend), "div", From, To));
        Assert.Equal(CorporateActionType.CashDividend, action.Type);
        Assert.Equal(new DateOnly(2026, 11, 9), action.ExDate);
        Assert.Equal(new DateOnly(2026, 10, 29), action.DeclarationDate);
        Assert.Equal(new DateOnly(2026, 11, 9), action.RecordDate);
        Assert.Equal(new DateOnly(2026, 11, 12), action.PaymentDate);
        Assert.Equal("Quarterly", action.Period);
        Assert.Equal(0.25m, action.ReportedAdjustedValue); Assert.Equal(0.26m, action.UnadjustedValue);
        Assert.Equal("USD", action.Currency); Assert.Null(action.SplitRatio);
    }

    [Theory]
    [InlineData("4/1", 4, 1)]
    [InlineData("1/10", 1, 10)]
    [InlineData("6/4", 3, 2)]
    [InlineData("1.5/1", 3, 2)]
    [InlineData("4.000000/1.000000", 4, 1)]
    [InlineData("2.000000/1.000000", 2, 1)]
    [InlineData("0.500000/1.000000", 1, 2)]
    public void SplitKeepsReportedNewOldRatioAndExactReducedRatio(string ratio, long numerator, long denominator)
    {
        var action = Assert.Single(EodhdAdapter.ParseActions(Bytes(Split.Replace("4/1", ratio, StringComparison.Ordinal)), "splits", From, To));
        Assert.Equal(CorporateActionType.StockSplit, action.Type); Assert.Equal(ratio, action.ReportedSplit);
        Assert.Equal(new ExactRatio(numerator, denominator), action.SplitRatio);
        Assert.Null(action.UnadjustedValue); Assert.Null(action.PaymentDate); Assert.Null(action.Currency);
    }

    [Theory]
    [InlineData("{}", "div")]
    [InlineData("[null]", "div")]
    [InlineData("[{\"date\":\"2026-11-09\",\"value\":1,\"currency\":\"USD\"}]", "div")]
    [InlineData("[{\"date\":\"2026-08-31\",\"split\":\"0/1\"}]", "splits")]
    [InlineData("[{\"date\":\"2026-08-31\",\"split\":\"4:1\"}]", "splits")]
    [InlineData("[{\"date\":\"2026-08-31\",\"split\":4}]", "splits")]
    [InlineData("[{\"date\":\"2026-08-31\",\"split\":\"4/1\",\"split\":\"3/1\"}]", "splits")]
    [InlineData("[{\"date\":\"2026-12-03\",\"split\":\"4/1\"}]", "splits")]
    [InlineData("[{\"date\":\"2025-12-02\",\"split\":\"4/1\"}]", "splits")]
    [InlineData("[{\"date\":\"2026-12-05\",\"split\":\"4/1\"}]", "splits")]
    [InlineData("[]", "unknown")]
    public void MalformedUnqualifiedAndUnsupportedEvidenceIsRejected(string json, string endpoint) =>
        Assert.Throws<InvalidDataException>(() => EodhdAdapter.ParseActions(Bytes(json), endpoint, From, To));

    [Theory]
    [InlineData("\"USD\"", "null")]
    [InlineData("\"USD\"", "\"EUR\"")]
    [InlineData("0.26", "0")]
    [InlineData("0.26", "\"0.26\"")]
    [InlineData("2026-10-29", "0000-00-00")]
    [InlineData("2026-10-29", "2026-10-29T00:00:00Z")]
    public void DividendDoesNotInferMissingOrInvalidSemantics(string oldValue, string newValue) =>
        Assert.Throws<InvalidDataException>(() => EodhdAdapter.ParseActions(Bytes(Dividend.Replace(oldValue, newValue, StringComparison.Ordinal)), "div", From, To));

    [Fact]
    public void UnknownAdditionalFieldsAreRetainedInPayloadNotInterpretedAndOptionalDatesStayUnknown()
    {
        var json = Dividend.Replace("\"2026-10-29\"", "null", StringComparison.Ordinal)
            .Replace("\"Quarterly\"", "\"UnknownProviderPeriod\",\"futureField\":123", StringComparison.Ordinal);
        var action = Assert.Single(EodhdAdapter.ParseActions(Bytes(json), "div", From, To));
        Assert.Null(action.DeclarationDate); Assert.Equal("UnknownProviderPeriod", action.Period);
        Assert.Empty(EodhdAdapter.ParseActions(Bytes("[]"), "splits", From, To));
        Assert.ThrowsAny<JsonException>(() => EodhdAdapter.ParseActions(Bytes("["), "div", From, To));
        Assert.Single(EodhdAdapter.ParseActions(Bytes("[" + Dividend.Trim()[1..^1] + "," + Dividend.Trim()[1..^1] + "]"), "div", From, To));
        var conflict = "[" + Dividend.Trim()[1..^1] + "," + Dividend.Trim()[1..^1].Replace("0.26", "0.27", StringComparison.Ordinal) + "]";
        Assert.Throws<InvalidDataException>(() => EodhdAdapter.ParseActions(Bytes(conflict), "div", From, To));
    }

    [Fact]
    public void PersistenceDeduplicatesOnRestartAppendsCorrectionsAndPreservesOriginalAvailability()
    {
        using var f = new OverviewFixture();
        var first = Store(f, f.Memory, Now, "div", Dividend);
        var reopened = new EodhdMarketMemory(f.Options);
        Store(f, reopened, Now.AddDays(8), "div", Dividend);
        var corrected = Store(f, reopened, Now.AddDays(16), "div", Dividend.Replace("0.26", "0.27", StringComparison.Ordinal));
        Store(f, reopened, Now.AddDays(24), "div", Dividend); // A -> B -> A is another revision, not resurrection of old availability.
        Store(f, reopened, Now.AddDays(32), "div", "[]"); // Missing events are not evidence of cancellation.
        Assert.Equal(5, reopened.RuntimeEvidence().ActionRevisions);
        Assert.Equal(3, reopened.RuntimeEvidence().ActionEventVersions);
        using var c = f.Open(); using var q = c.CreateCommand();
        q.CommandText = "SELECT revision_id FROM eodhd_action_revisions WHERE acquisition_id=$id";
        var id = q.Parameters.AddWithValue("$id", first);
        var firstRevision = Assert.IsType<string>(q.ExecuteScalar());
        Assert.StartsWith("eodhd-actions-sha256:", firstRevision, StringComparison.Ordinal);
        id.Value = corrected;
        var correctedRevision = Assert.IsType<string>(q.ExecuteScalar());
        Assert.NotEqual(firstRevision, correctedRevision);
        q.Parameters.Clear();
        q.CommandText = "SELECT revision_id,previous_revision_id,available_utc,normalized_json FROM eodhd_action_events ORDER BY rowid";
        using (var r = q.ExecuteReader())
        {
            Assert.True(r.Read()); Assert.Equal(firstRevision, r.GetString(0)); Assert.True(r.IsDBNull(1));
            Assert.Equal(Now, DateTimeOffset.Parse(r.GetString(2), CultureInfo.InvariantCulture));
            Assert.Equal(0.26m, JsonSerializer.Deserialize<EodhdCorporateAction>(r.GetString(3))!.UnadjustedValue);
            Assert.True(r.Read()); Assert.Equal(firstRevision, r.GetString(1));
            Assert.True(r.Read()); Assert.Equal(correctedRevision, r.GetString(1)); Assert.False(r.Read());
        }
        q.CommandText = "SELECT provider,product,instrument_id,provider_symbol,mic,adapter_version,payload,policy_json FROM eodhd_action_revisions ORDER BY rowid LIMIT 1";
        using (var r = q.ExecuteReader())
        {
            Assert.True(r.Read()); Assert.Equal("EODHD", r.GetString(0)); Assert.Equal("Free", r.GetString(1));
            Assert.Equal("US:XNAS:AAPL", r.GetString(2)); Assert.Equal("AAPL.US", r.GetString(3)); Assert.Equal("XNAS", r.GetString(4));
            Assert.Equal(EodhdAdapter.ActionsVersion, r.GetString(5)); Assert.Equal(Bytes(Dividend), (byte[])r[6]);
            Assert.Contains(EodhdMarketMemory.Policy, r.GetString(7), StringComparison.Ordinal);
        }
        q.CommandText = "UPDATE eodhd_action_events SET available_utc='2000-01-01'";
        Assert.Throws<SqliteException>(() => q.ExecuteNonQuery());
        q.CommandText = "UPDATE eodhd_action_revisions SET checksum='changed'";
        Assert.Throws<SqliteException>(() => q.ExecuteNonQuery());
        Assert.Equal(0, reopened.RuntimeEvidence().Observations); Assert.Equal(0, reopened.RuntimeEvidence().Revisions);
        Assert.Throws<InvalidDataException>(() => reopened.StoreActions(first, "div", From, To, Bytes(Dividend), Now));
    }

    [Fact]
    public void StoreIsAtomicRequiresReservationAndDeletionInventoryIncludesActions()
    {
        using var f = new OverviewFixture();
        Assert.Throws<InvalidDataException>(() => f.Memory.StoreActions(1, "div", From, To, Bytes(Dividend), Now));
        var id = Reserve(f, f.Memory, Now, "div");
        Assert.Throws<InvalidDataException>(() => f.Memory.StoreActions(id, "div", From, To, Bytes(Dividend.Replace("USD", "UNKNOWN", StringComparison.Ordinal)), Now));
        Assert.Equal(0, f.Memory.RuntimeEvidence().ActionRevisions);
        f.Memory.StoreActions(id, "div", From, To, Bytes(Dividend), Now);
        var preview = f.Memory.PreviewDeletion(); Assert.Equal(1, preview.ActionRevisions); Assert.Equal(1, preview.ActionEventVersions);
        Store(f, f.Memory, Now.AddSeconds(4), "splits", Split);
        Assert.Throws<InvalidOperationException>(() => f.Memory.ExecuteDeletion(preview, $"DELETE {preview.PreviewId}", Now));
        preview = f.Memory.PreviewDeletion();
        f.Memory.ExecuteDeletion(preview, $"DELETE {preview.PreviewId}", Now.AddMinutes(1));
        Assert.Equal(0, f.Memory.RuntimeEvidence().ActionRevisions); Assert.Equal(0, f.Memory.RuntimeEvidence().ActionEventVersions);
        // Explicit deletion never replenishes provider budget or makes a same-week request eligible.
        Assert.Null(f.Memory.TryReserveActionAcquisition("div", From, To, To, Now.AddMinutes(2)));
    }

    [Fact]
    public async Task DefaultOffAndOptInUseExistingPriceFirstCadenceAndDurableWeeklyChecks()
    {
        using var f = new OverviewFixture(); var clock = new Clock(Now); var options = Active(f);
        var source = new Source(f, clock);
        Assert.False(options.CorporateActionsEnabled);
        Assert.Equal("new-canonical-session", await Cycle(options, f.Memory, clock).RunAsync(TestContext.Current.CancellationToken, source, clock.Delay));
        Assert.Equal(8, source.Paths.Count); Assert.All(source.Paths, x => Assert.StartsWith("/api/eod/", x, StringComparison.Ordinal));
        options.CorporateActionsEnabled = true;
        await Cycle(options, f.Memory, clock).RunAsync(TestContext.Current.CancellationToken, source, clock.Delay);
        Assert.Equal(10, source.Paths.Count); Assert.EndsWith("/div/AAPL.US", source.Paths[8], StringComparison.Ordinal);
        Assert.EndsWith("/splits/AAPL.US", source.Paths[9], StringComparison.Ordinal);
        Assert.Equal(2, f.Memory.RuntimeEvidence().ActionEventVersions);
        var reopened = new EodhdMarketMemory(options);
        await Cycle(options, reopened, clock).RunAsync(TestContext.Current.CancellationToken, source, clock.Delay);
        Assert.Equal(10, source.Paths.Count);
        clock.Now = Now.AddDays(1);
        await Cycle(options, reopened, clock).RunAsync(TestContext.Current.CancellationToken, source, clock.Delay);
        Assert.Equal(18, source.Paths.Count); // Actions cannot suppress AAPL's next price acquisition.
        clock.Now = Now.AddDays(8);
        await Cycle(options, reopened, clock).RunAsync(TestContext.Current.CancellationToken, source, clock.Delay);
        Assert.Equal(28, source.Paths.Count); Assert.Equal(4, reopened.RuntimeEvidence().ActionRevisions);
        Assert.Equal(2, reopened.RuntimeEvidence().ActionEventVersions);
    }

    [Theory]
    [InlineData("disabled")]
    [InlineData("account")]
    [InlineData("expired")]
    [InlineData("key")]
    [InlineData("recovery")]
    public async Task ExistingGatesAlsoDenyOptInActions(string gate)
    {
        using var f = new OverviewFixture(); var clock = new Clock(Now); var options = Active(f) with { CorporateActionsEnabled = true };
        if (gate == "disabled") options.Enabled = false;
        if (gate == "account") options.AccountActive = false;
        if (gate == "expired") options.EntitlementEndsAtUtc = Now;
        if (gate == "key") options.ApiToken = "";
        var source = new Source(f, clock);
        var cycle = new FinanceEodhdAcquisitionCycle(options, new(), f.Memory, () => gate != "recovery", clock);
        await cycle.RunAsync(TestContext.Current.CancellationToken, source, clock.Delay);
        Assert.Empty(source.Paths); Assert.Equal(0, f.Memory.RuntimeEvidence().AcquisitionAttempts);
    }

    [Theory]
    [InlineData("429")]
    [InlineData("malformed")]
    [InlineData("cancel")]
    [InlineData("revoke")]
    public async Task FailedInterruptedOrRevokedActionHasNoEvidenceNoRetryAndNoRestartBypass(string failure)
    {
        using var f = new OverviewFixture(); var clock = new Clock(Now); var options = Active(f) with { CorporateActionsEnabled = true };
        using var cancel = new CancellationTokenSource();
        var source = new Source(f, clock) { Failure = failure, Cancel = cancel, Options = options };
        var work = Cycle(options, f.Memory, clock).RunAsync(cancel.Token, source, clock.Delay);
        if (failure == "cancel") await Assert.ThrowsAnyAsync<OperationCanceledException>(() => work); else await work;
        Assert.Equal(0, f.Memory.RuntimeEvidence().ActionRevisions);
        using (var c = f.Open())
        using (var q = c.CreateCommand())
        {
            q.CommandText = "SELECT DISTINCT outcome FROM acquisitions WHERE endpoint<>'eod'";
            Assert.Equal(failure is "cancel" or "revoke" ? "interrupted" : "failure", q.ExecuteScalar());
            q.CommandText = "SELECT COUNT(*) FROM acquisitions WHERE endpoint<>'eod' AND outcome='started'";
            Assert.Equal(0L, q.ExecuteScalar());
        }
        var actionCalls = source.Paths.Count(x => !x.Contains("/eod/", StringComparison.Ordinal));
        Assert.Equal(failure is "cancel" or "revoke" ? 1 : 2, actionCalls);
        options.AccountActive = true;
        var reopened = new EodhdMarketMemory(options); var retry = new Source(f, clock) { Failure = "429" };
        clock.Now += TimeSpan.FromMinutes(1);
        await Cycle(options, reopened, clock).RunAsync(TestContext.Current.CancellationToken, retry, clock.Delay);
        Assert.DoesNotContain("/api/div/AAPL.US", retry.Paths);
        Assert.Equal(0, reopened.RuntimeEvidence().ActionRevisions);
    }

    [Fact]
    public void SharedBudgetSpacingPriorityUtcRolloverAndRestartAreEnforced()
    {
        using var f = new OverviewFixture();
        Assert.Null(f.Memory.TryReserveActionAcquisition("div", From, To, To, Now)); // All prices still need an opportunity.
        SeedPriceAttempts(f, Now.AddMinutes(-1));
        Assert.NotNull(f.Memory.TryReserveActionAcquisition("div", From, To, To, Now));
        Assert.Null(f.Memory.TryReserveActionAcquisition("splits", From, To, To, Now.AddSeconds(3)));
        var reopened = new EodhdMarketMemory(f.Options);
        Assert.Null(reopened.TryReserveActionAcquisition("div", From, To, To, Now.AddSeconds(4)));
        using var c = f.Open(); using var q = c.CreateCommand();
        q.CommandText = "UPDATE acquisitions SET retries=10 WHERE id=(SELECT MIN(id) FROM acquisitions)"; q.ExecuteNonQuery(); // 19 calls spent.
        Assert.NotNull(reopened.TryReserveActionAcquisition("splits", From, To, To, Now.AddSeconds(4))); // exactly 20
        Assert.Null(reopened.TryReserveEodAcquisition(new("fixture", "OTHER", "fixture", "OTHER.US", "XNAS"), From, To, Now.AddMinutes(1)));
        var tomorrow = Now.AddDays(1);
        Assert.NotNull(reopened.TryReserveEodAcquisition(EodhdAdapter.ActionInstrument, From.AddDays(1), To.AddDays(1), tomorrow));
        Assert.Null(reopened.TryReserveActionAcquisition("div", From.AddDays(1), To.AddDays(1), To.AddDays(1), tomorrow.AddMinutes(1)));
    }

    [Fact]
    public void Migration100FailurePreservesLegacyAttemptsAndRetryIsAdditive()
    {
        using var db = new FinanceMarketObservationTests.Database(false);
        db.Execute("""
            CREATE TABLE IF NOT EXISTS acquisitions(
              id INTEGER PRIMARY KEY AUTOINCREMENT, provider_symbol TEXT NOT NULL, requested_from TEXT NOT NULL,
              requested_to TEXT NOT NULL, started_utc TEXT NOT NULL, completed_utc TEXT NOT NULL,
              outcome TEXT NOT NULL, rows INTEGER NOT NULL, retries INTEGER NOT NULL,
              checksum TEXT, revision_id TEXT, reason TEXT NOT NULL);
            INSERT INTO acquisitions VALUES(1,'AAPL.US','2025-12-03','2026-12-02','2026-12-03T00:00:00.0000000+00:00',
              '2026-12-03T00:00:00.0000000+00:00','failure',0,2,NULL,NULL,'fixture');
            CREATE TABLE retained_synthetic_evidence(payload BLOB NOT NULL,rights TEXT NOT NULL);
            INSERT INTO retained_synthetic_evidence VALUES(X'00FF800A00','Unknown');
            CREATE TABLE revisions(revision_id TEXT PRIMARY KEY,checksum TEXT NOT NULL,created_utc TEXT NOT NULL,
              observation_count INTEGER NOT NULL,payload_count INTEGER NOT NULL);
            INSERT INTO revisions VALUES('synthetic-source','synthetic-checksum','synthetic',0,0);
            """);
        Assert.Throws<IOException>(() => FinanceSchemaMigrator.Migrate(db.Path, v =>
        { if (v == 100) throw new IOException("fixture interruption before version record"); }));
        Assert.Equal(99, FinanceSchemaMigrator.State(db.Path).CurrentVersion);
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM pragma_table_info('acquisitions') WHERE name='endpoint'"));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM sqlite_master WHERE name LIKE 'eodhd_action_%'"));
        Assert.Equal(2L, db.Scalar("SELECT retries FROM acquisitions WHERE id=1"));
        Assert.Equal(new byte[] { 0, 255, 128, 10, 0 }, db.Scalar("SELECT payload FROM retained_synthetic_evidence"));
        // Exercise the real startup path from the transactionally retained v99 DB.
        _ = db.Memory();
        var migrated = FinanceSchemaMigrator.State(db.Path);
        Assert.Equal(100, migrated.CurrentVersion);
        Assert.Equal(migrated.AppliedVersions, FinanceSchemaMigrator.Migrate(db.Path).AppliedVersions);
        Assert.Equal("eod", db.Scalar("SELECT endpoint FROM acquisitions WHERE id=1"));
        Assert.Equal("fixture", db.Scalar("SELECT reason FROM acquisitions WHERE id=1"));
        // Legacy named-column inserts retain the default price endpoint; main's
        // compatibility API accepts this exact migration identity and shape.
        db.Execute("""
            INSERT INTO acquisitions(provider_symbol,requested_from,requested_to,started_utc,completed_utc,outcome,rows,retries,reason)
            VALUES('SPY.US','2025-12-03','2026-12-02','2026-12-03T00:01:00.0000000+00:00',
              '2026-12-03T00:01:00.0000000+00:00','failure',0,0,'legacy-insert');
            """);
        Assert.Equal("eod", db.Scalar("SELECT endpoint FROM acquisitions WHERE provider_symbol='SPY.US'"));
        Assert.NotEqual(99L, db.Scalar("SELECT MAX(version) FROM finance_schema_migrations"));
        _ = db.Memory(); // Second real initialization must preserve legacy evidence.
        Assert.Equal(new byte[] { 0, 255, 128, 10, 0 }, db.Scalar("SELECT payload FROM retained_synthetic_evidence"));
        Assert.Equal("Unknown", db.Scalar("SELECT rights FROM retained_synthetic_evidence"));
        Assert.Equal("synthetic-checksum", db.Scalar("SELECT checksum FROM revisions WHERE revision_id='synthetic-source'"));
        Assert.Equal(2L, db.Scalar("SELECT retries FROM acquisitions WHERE id=1"));
        Assert.Equal("failure", db.Scalar("SELECT outcome FROM acquisitions WHERE id=1"));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM eodhd_action_revisions"));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM eodhd_action_events"));
        // PR146's compatibility reader accepts the migration without a DB downgrade.
        // Query-only enforces that validation cannot mutate even SQLite metadata.
        using var c = new SqliteConnection(new SqliteConnectionStringBuilder
            { DataSource = db.Path, Mode = SqliteOpenMode.ReadOnly, Pooling = false }.ToString());
        c.Open(); using var query = c.CreateCommand();
        query.CommandText = "PRAGMA query_only=ON"; query.ExecuteNonQuery();
        Assert.Equal(100, FinanceSchemaCompatibility.Version(c));
        Assert.Equal("endpoint='eod'", FinanceSchemaCompatibility.PricePredicate(c));
        query.CommandText = "UPDATE retained_synthetic_evidence SET rights='PublicDomain'";
        Assert.Throws<SqliteException>(() => query.ExecuteNonQuery());
        Assert.Equal("Unknown", db.Scalar("SELECT rights FROM retained_synthetic_evidence"));
    }

    [Fact]
    public async Task ConcurrentActionReservationsSpendOnlyOneCallAndBlockPricesWithinSpacing()
    {
        using var f = new OverviewFixture(); SeedPriceAttempts(f, Now.AddMinutes(-1));
        var results = await Task.WhenAll(Enumerable.Range(0, 2).Select(_ => Task.Run(() =>
            f.Memory.TryReserveActionAcquisition("div", From, To, To, Now))));
        Assert.Single(results, x => x is not null);
        Assert.Null(f.Memory.TryReserveEodAcquisition(new("fixture", "OTHER", "fixture", "OTHER.US", "XNAS"), From, To, Now.AddSeconds(3)));
        Assert.NotNull(f.Memory.TryReserveEodAcquisition(new("fixture", "OTHER", "fixture", "OTHER.US", "XNAS"), From, To, Now.AddSeconds(3.1)));
    }

    [Fact]
    public void MidnightCompletionUsesReservedWindowAndFailedCommitLeavesNoPartialEvidence()
    {
        using var f = new OverviewFixture(); var started = Now.Date.AddHours(23).AddMinutes(59);
        var at = new DateTimeOffset(started, TimeSpan.Zero);
        var id = Reserve(f, f.Memory, at, "div");
        using var c = f.Open(); using var q = c.CreateCommand();
        q.CommandText = "CREATE TRIGGER fixture_fail BEFORE INSERT ON eodhd_action_events BEGIN SELECT RAISE(ABORT,'fixture failure'); END";
        q.ExecuteNonQuery();
        Assert.Throws<SqliteException>(() => f.Memory.StoreActions(id, "div", From, To, Bytes(Dividend), at.AddMinutes(2)));
        // Restore the exact supported schema before using compatibility-checked readers.
        q.CommandText = "DROP TRIGGER fixture_fail"; q.ExecuteNonQuery();
        Assert.Equal(0, f.Memory.RuntimeEvidence().ActionRevisions);
        Assert.Equal(0, f.Memory.RuntimeEvidence().ActionEventVersions);
        q.CommandText = "SELECT outcome FROM acquisitions WHERE endpoint='div'"; Assert.Equal("started", q.ExecuteScalar());
        f.Memory.StoreActions(id, "div", From, To, Bytes(Dividend), at.AddMinutes(2));
        Assert.Equal(1, f.Memory.RuntimeEvidence().ActionEventVersions);
    }

    private static EodhdFinanceOptions Active(OverviewFixture f) => f.Options with
    { Enabled = true, AccountActive = true, ApiToken = "synthetic-only", BaseUrl = "https://synthetic.invalid/api" };
    private static FinanceEodhdAcquisitionCycle Cycle(EodhdFinanceOptions options, EodhdMarketMemory memory, Clock clock) =>
        new(options, new(), memory, () => true, clock);
    private static void SeedPriceAttempts(OverviewFixture f, DateTimeOffset now)
    {
        foreach (var instrument in EodhdCatalog.Watchlist)
            f.Memory.RecordStarted(instrument, DateOnly.FromDateTime(now.UtcDateTime).AddYears(-1), DateOnly.FromDateTime(now.UtcDateTime).AddDays(-1), now);
    }
    private static long Reserve(OverviewFixture f, EodhdMarketMemory memory, DateTimeOffset now, string endpoint)
    {
        SeedPriceAttempts(f, now.AddMinutes(-1)); var today = DateOnly.FromDateTime(now.UtcDateTime);
        return memory.TryReserveActionAcquisition(endpoint, today.AddYears(-1), today.AddDays(-1), today.AddDays(-1), now)!.Value;
    }
    private static long Store(OverviewFixture f, EodhdMarketMemory memory, DateTimeOffset now, string endpoint, string json)
    {
        var id = Reserve(f, memory, now, endpoint); var today = DateOnly.FromDateTime(now.UtcDateTime);
        memory.StoreActions(id, endpoint, today.AddYears(-1), today.AddDays(-1), Bytes(json), now); return id;
    }
    private sealed class Clock(DateTimeOffset now) : TimeProvider
    {
        internal DateTimeOffset Now { get; set; } = now;
        public override DateTimeOffset GetUtcNow() => Now;
        internal Task Delay(TimeSpan duration, CancellationToken token)
        { token.ThrowIfCancellationRequested(); Now += duration; return Task.CompletedTask; }
    }
    private sealed class Source(OverviewFixture f, Clock clock) : HttpMessageHandler
    {
        internal List<string> Paths { get; } = [];
        internal string? Failure { get; init; }
        internal CancellationTokenSource? Cancel { get; init; }
        internal EodhdFinanceOptions? Options { get; init; }
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken token)
        {
            var path = request.RequestUri!.AbsolutePath; Paths.Add(path);
            var endpoint = path.Split('/')[2];
            var query = request.RequestUri.Query.TrimStart('?').Split('&').Select(x => x.Split('=')).ToDictionary(x => x[0], x => x[1]);
            var from = DateOnly.Parse(query["from"], CultureInfo.InvariantCulture); var to = DateOnly.Parse(query["to"], CultureInfo.InvariantCulture);
            Assert.Equal(DateOnly.FromDateTime(clock.Now.UtcDateTime).AddYears(-1), from);
            // Every actual GET must have its exact committed reservation already visible to another connection.
            using var c = f.Open(); using var q = c.CreateCommand();
            q.CommandText = "SELECT endpoint,outcome FROM acquisitions ORDER BY id DESC LIMIT 1";
            using (var r = q.ExecuteReader()) { Assert.True(r.Read()); Assert.Equal(endpoint, r.GetString(0)); Assert.Equal("started", r.GetString(1)); }
            string payload;
            if (endpoint == "eod")
                payload = JsonSerializer.Serialize(new[] { new { date = to.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture), open = 100, high = 102, low = 99, close = 101, adjusted_close = 100, volume = 1000, symbol = path } });
            else
            {
                Assert.EndsWith("/AAPL.US", path, StringComparison.Ordinal);
                Assert.Equal(DateOnly.FromDateTime(clock.Now.UtcDateTime).AddDays(-1), to);
                if (Failure == "429") return Task.FromResult(new HttpResponseMessage(HttpStatusCode.TooManyRequests));
                if (Failure == "cancel") { Cancel!.Cancel(); token.ThrowIfCancellationRequested(); }
                if (Failure == "revoke") Options!.AccountActive = false;
                payload = Failure == "malformed" ? "[{}]" : endpoint == "div" ? Dividend : Split;
            }
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content = new StringContent(payload, Encoding.UTF8, "application/json") });
        }
    }
}
