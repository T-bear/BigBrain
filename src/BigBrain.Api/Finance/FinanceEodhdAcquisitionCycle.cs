using System.Globalization;
using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

// The existing cadence worker is the sole polling owner. No scheduler/model/trading dependency.
internal sealed class FinanceEodhdAcquisitionCycle(EodhdFinanceOptions options, FinanceCadenceOptions cadence,
    EodhdMarketMemory memory, Func<bool> recoveryReady, TimeProvider clock)
{
    internal static DateOnly TargetSession(DateTimeOffset now, int startHour)
    {
        if (now.Offset != TimeSpan.Zero || startHour is < 0 or > 23) throw new ArgumentException("EOD cadence requires UTC and a valid window hour.");
        var date = DateOnly.FromDateTime(now.UtcDateTime);
        if (!FinanceCadenceSchedule.IsProviderWindow(now, startHour)) date = date.AddDays(-1);
        while (!UsMarketCalendar.IsSession(date)) date = date.AddDays(-1);
        return date;
    }

    internal async Task<string> RunAsync(CancellationToken token, HttpMessageHandler? handler = null,
        Func<TimeSpan, CancellationToken, Task>? delay = null)
    {
        delay ??= Task.Delay;
        token.ThrowIfCancellationRequested();
        if (!Allowed()) return "no-provider-check";
        var now = clock.GetUtcNow(); var target = TargetSession(now, cadence.ProviderWindowStartUtcHour);
        var requested = 0; var succeeded = 0;
        var before = memory.LatestEodhdSession();
        using var adapter = new EodhdAdapter(options with { MaximumRetries = 0 }, handler);
        foreach (var instrument in EodhdCatalog.Watchlist)
        {
            token.ThrowIfCancellationRequested();
            if (!Allowed()) break;
            var started = clock.GetUtcNow();
            // Recompute across UTC midnight: Free history is bounded by request time.
            var from = DateOnly.FromDateTime(started.UtcDateTime).AddYears(-1);
            var id = memory.TryReserveEodAcquisition(instrument, from, target, started);
            if (id is null) continue;
            requested++;
            try
            {
                var result = await adapter.FetchAsync(instrument.ProviderSymbol, from, target, token);
                token.ThrowIfCancellationRequested();
                // No partial/future/non-session response may falsely satisfy the readiness gate.
                if (result.Bars.Count == 0 || result.Bars.Max(x => x.Date) != target ||
                    result.Bars.Any(x => x.Date < from || x.Date > target || !UsMarketCalendar.IsSession(x.Date)))
                    throw new InvalidDataException("EOD response does not cover the requested completed session.");
                if (!Allowed()) { memory.InterruptEodAcquisition(id.Value, clock.GetUtcNow()); break; }
                memory.Store(instrument, result.Bars, result.Payload, from, target, started, clock.GetUtcNow(), 0, id);
                succeeded++;
            }
            catch (OperationCanceledException) when (token.IsCancellationRequested)
            { memory.InterruptEodAcquisition(id.Value, clock.GetUtcNow()); throw; }
            catch (Exception exception) when (exception is HttpRequestException or JsonException or InvalidDataException or OperationCanceledException)
            { memory.RecordFailure(instrument, from, target, started, exception.GetType().Name, id); }
            // No hidden retries, including 429. Durable reservation backs off until the next UTC day.
            // 3.1 seconds between starts stays below the documented free 20 requests/minute.
            await delay(TimeSpan.FromMilliseconds(3100), token);
        }
        if (requested == 0) return "already-checked-today";
        if (succeeded == 0) return "failure";
        if (succeeded < requested) return "partial-provider-failure";
        return memory.LatestEodhdSession() > before || before is null ? "new-canonical-session" : "provider-check-no-new-session";
    }

    private bool Allowed() => recoveryReady() && !string.IsNullOrWhiteSpace(options.ApiToken) &&
        EodhdEntitlement.AllowsAcquisition(options, clock.GetUtcNow());
}

internal sealed partial class EodhdMarketMemory
{
    internal long? TryReserveEodAcquisition(EodhdInstrument instrument, DateOnly from, DateOnly target, DateTimeOffset now)
    {
        using var c = new SqliteConnection(ConnectionString); c.Open();
        using var transaction = c.BeginTransaction(); // Immediate writer lock makes check + reservation atomic.
        var today = now.UtcDateTime.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
        using var check = c.CreateCommand(); check.Transaction = transaction;
        check.CommandText = $"""
            SELECT CASE WHEN
              EXISTS(SELECT 1 FROM observations WHERE instrument_id=$instrument AND session_date=$target)
              OR EXISTS(SELECT 1 FROM acquisitions WHERE {FinanceSchemaCompatibility.PricePredicate(c)} AND provider_symbol=$symbol AND substr(started_utc,1,10)>=$today)
              OR (SELECT COALESCE(SUM(1+retries),0) FROM acquisitions WHERE substr(started_utc,1,10)>=$today)>=20
              OR EXISTS(SELECT 1 FROM acquisitions WHERE started_utc>$spacing)
              THEN 0 ELSE 1 END
            """;
        check.Parameters.AddWithValue("$instrument", instrument.InstrumentId);
        check.Parameters.AddWithValue("$target", Date(target)); check.Parameters.AddWithValue("$symbol", instrument.ProviderSymbol);
        check.Parameters.AddWithValue("$today", today); check.Parameters.AddWithValue("$spacing", now.AddSeconds(-3.1).ToString("O"));
        if (Convert.ToInt32(check.ExecuteScalar(), CultureInfo.InvariantCulture) != 1) return null;
        Execute(c, transaction, """
            INSERT INTO acquisitions(provider_symbol,requested_from,requested_to,started_utc,completed_utc,outcome,rows,retries,reason)
            VALUES($symbol,$from,$to,$now,$now,'started',0,0,'marketData.acquisition.requestStarted')
            """, ("$symbol", instrument.ProviderSymbol), ("$from", Date(from)), ("$to", Date(target)), ("$now", now.ToString("O")));
        using var identity = c.CreateCommand(); identity.Transaction = transaction; identity.CommandText = "SELECT last_insert_rowid()";
        var id = (long)identity.ExecuteScalar()!; transaction.Commit(); return id;
    }

    internal void InterruptEodAcquisition(long id, DateTimeOffset now)
    {
        using var c = new SqliteConnection(ConnectionString); c.Open();
        Execute(c, null, $"UPDATE acquisitions SET outcome='interrupted',completed_utc=$at,reason='marketData.acquisition.interruptedBeforeCommit' WHERE id=$id AND outcome='started' AND {FinanceSchemaCompatibility.PricePredicate(c)}",
            ("$at", now.ToString("O")), ("$id", id));
    }
}
