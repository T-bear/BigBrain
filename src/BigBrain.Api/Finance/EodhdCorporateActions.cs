using System.Globalization;
using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

// Source evidence only: no inferred effective timestamp, source publication time or adjustment.
internal sealed record EodhdCorporateAction(CorporateActionType Type, DateOnly ExDate,
    DateOnly? DeclarationDate, DateOnly? RecordDate, DateOnly? PaymentDate, string? Period,
    decimal? ReportedAdjustedValue, decimal? UnadjustedValue, string? Currency,
    string? ReportedSplit, ExactRatio? SplitRatio);

internal sealed partial class EodhdAdapter
{
    internal const string ActionsVersion = "eodhd-actions-v1";
    internal static readonly EodhdInstrument ActionInstrument = EodhdCatalog.Watchlist.Single(x => x.ProviderSymbol == "AAPL.US");
    internal static bool IsActionEndpoint(string endpoint) => endpoint is "div" or "splits";

    internal async Task<byte[]> FetchActionsAsync(string endpoint, DateOnly from, DateOnly to, CancellationToken token)
    {
        if (!IsActionEndpoint(endpoint)) throw new ArgumentException("Unsupported action endpoint.", nameof(endpoint));
        if (string.IsNullOrWhiteSpace(_options.ApiToken)) throw new InvalidOperationException("EODHD API token is not configured.");
        var path = $"{endpoint}/AAPL.US?api_token={Uri.EscapeDataString(_options.ApiToken)}&fmt=json&from={from:yyyy-MM-dd}&to={to:yyyy-MM-dd}";
        using var response = await _client.GetAsync(path, HttpCompletionOption.ResponseHeadersRead, token);
        if (!response.IsSuccessStatusCode)
            throw new HttpRequestException($"EODHD action request failed with HTTP {(int)response.StatusCode}.", null, response.StatusCode);
        // Bounded one-year pilot response. No retry can spend an unreserved call.
        await response.Content.LoadIntoBufferAsync(1024 * 1024, token);
        return await response.Content.ReadAsByteArrayAsync(token);
    }

    internal static IReadOnlyList<EodhdCorporateAction> ParseActions(byte[] payload, string endpoint, DateOnly from, DateOnly to)
    {
        if (!IsActionEndpoint(endpoint)) throw new InvalidDataException("Unsupported action endpoint.");
        using var document = JsonDocument.Parse(payload);
        if (document.RootElement.ValueKind != JsonValueKind.Array || document.RootElement.GetArrayLength() > 512)
            throw new InvalidDataException("Action response must be a bounded array.");
        var events = new Dictionary<DateOnly, EodhdCorporateAction>();
        foreach (var item in document.RootElement.EnumerateArray())
        {
            if (item.ValueKind != JsonValueKind.Object) throw new InvalidDataException("Action must be an object.");
            // Duplicate JSON properties are ambiguous, including unrecognized source fields.
            if (item.EnumerateObject().Select(x => x.Name).Distinct(StringComparer.Ordinal).Count() != item.EnumerateObject().Count())
                throw new InvalidDataException("Duplicate action fields.");
            var date = ActionDate(item, "date", required: true)!.Value;
            if (date < from || date > to || !UsMarketCalendar.IsSession(date))
                throw new InvalidDataException("Action ex-date is outside the completed session scope.");
            EodhdCorporateAction action;
            if (endpoint == "div")
            {
                var currency = ActionText(item, "currency");
                // The pilot's existing canonical AAPL identity is USD. Unknown currency is not inferred.
                if (currency != "USD" || item.TryGetProperty("split", out _)) throw new InvalidDataException("Unqualified dividend currency or type.");
                action = new(CorporateActionType.CashDividend, date, ActionDate(item, "declarationDate"),
                    ActionDate(item, "recordDate"), ActionDate(item, "paymentDate"), ActionText(item, "period"),
                    ActionAmount(item, "value"), ActionAmount(item, "unadjustedValue"), currency, null, null);
            }
            else
            {
                var split = ActionText(item, "split");
                if (item.TryGetProperty("value", out _) || item.TryGetProperty("unadjustedValue", out _))
                    throw new InvalidDataException("Split response contains dividend fields.");
                action = new(CorporateActionType.StockSplit, date, null, null, null, null, null, null, null,
                    split, ActionSplitRatio(split));
            }
            if (events.TryGetValue(date, out var previous) && previous != action)
                throw new InvalidDataException("Conflicting same-date actions cannot be assigned a qualified identity.");
            events[date] = action; // Identical duplicate rows are one event, never two entitlements.
        }
        return events.Values.OrderBy(x => x.ExDate).ToArray();
    }

    private static ExactRatio ActionSplitRatio(string? split)
    {
        var parts = split?.Split('/');
        if (parts is not { Length: 2 } || parts[0].Length > 20 || parts[1].Length > 20 ||
            !decimal.TryParse(parts[0], NumberStyles.AllowDecimalPoint, CultureInfo.InvariantCulture, out var left) || left <= 0 ||
            !decimal.TryParse(parts[1], NumberStyles.AllowDecimalPoint, CultureInfo.InvariantCulture, out var right) || right <= 0)
            throw new InvalidDataException("Split must be an explicit positive new/old ratio.");

        // EODHD emits fixed-point strings such as 2.000000/1.000000. Convert both
        // terms at the same scale before using the existing exact ratio type.
        while (left != decimal.Truncate(left) || right != decimal.Truncate(right))
        {
            if (left > long.MaxValue / 10m || right > long.MaxValue / 10m)
                throw new InvalidDataException("Split ratio exceeds the exact supported range.");
            left *= 10m;
            right *= 10m;
        }
        if (left > long.MaxValue || right > long.MaxValue)
            throw new InvalidDataException("Split ratio exceeds the exact supported range.");
        return new ExactRatio((long)left, (long)right);
    }

    private static string? ActionText(JsonElement item, string name)
    {
        if (!item.TryGetProperty(name, out var value) || value.ValueKind == JsonValueKind.Null) return null;
        if (value.ValueKind != JsonValueKind.String) throw new InvalidDataException("Action text field has an invalid type.");
        var text = value.GetString();
        if (text?.Length > 80) throw new InvalidDataException("Action text field exceeds the pilot bound.");
        return text;
    }

    private static DateOnly? ActionDate(JsonElement item, string name, bool required = false)
    {
        var text = ActionText(item, name);
        if (!required && string.IsNullOrEmpty(text)) return null;
        if (!DateOnly.TryParseExact(text, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var date))
            throw new InvalidDataException("Unqualified action date.");
        return date;
    }

    private static decimal ActionAmount(JsonElement item, string name)
    {
        if (!item.TryGetProperty(name, out var value) || value.ValueKind != JsonValueKind.Number ||
            !value.TryGetDecimal(out var amount) || amount <= 0)
            throw new InvalidDataException("Dividend requires explicit positive reported and unadjusted amounts.");
        return amount;
    }
}

internal sealed partial class EodhdMarketMemory
{
    // Same database/migrator and provider acquisition journal. Inline payloads are bounded to 1 MiB
    // and commit atomically with source evidence; they never enter the price revision catalog.
    internal const string CorporateActionsMigration = """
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

    internal void StoreActions(long acquisitionId, string endpoint, DateOnly from, DateOnly to, byte[] payload, DateTimeOffset availableUtc)
    {
        if (payload.Length > 1024 * 1024 || availableUtc.Offset != TimeSpan.Zero ||
            from > to || to >= DateOnly.FromDateTime(availableUtc.UtcDateTime))
            throw new InvalidDataException("Action evidence exceeds the qualified completed-date scope.");
        var actions = EodhdAdapter.ParseActions(payload, endpoint, from, to);
        var instrument = EodhdAdapter.ActionInstrument;
        using var c = new SqliteConnection(ConnectionString); c.Open(); using var tx = c.BeginTransaction();
        using var reservation = c.CreateCommand(); reservation.Transaction = tx;
        reservation.CommandText = "SELECT started_utc FROM acquisitions WHERE id=$id AND endpoint=$endpoint AND provider_symbol='AAPL.US' AND requested_from=$from AND requested_to=$to AND outcome='started'";
        reservation.Parameters.AddWithValue("$id", acquisitionId); reservation.Parameters.AddWithValue("$endpoint", endpoint);
        reservation.Parameters.AddWithValue("$from", Date(from)); reservation.Parameters.AddWithValue("$to", Date(to));
        if (reservation.ExecuteScalar() is not string started || DateTimeOffset.Parse(started, CultureInfo.InvariantCulture) > availableUtc)
            throw new InvalidDataException("Action evidence requires its uncompleted durable reservation and a monotonic acquisition time.");
        // Free history is qualified at request time, including a response received across midnight.
        var requestDate = DateOnly.FromDateTime(DateTimeOffset.Parse(started, CultureInfo.InvariantCulture).UtcDateTime);
        if (from != requestDate.AddYears(-1) || to != requestDate.AddDays(-1))
            throw new InvalidDataException("Action reservation has an unqualified request scope.");
        var checksum = Sha(payload);
        var revisionFingerprint = Sha(System.Text.Encoding.UTF8.GetBytes(
            $"{Provider}|{Product}|{instrument.InstrumentId}|{endpoint}|{Date(from)}|{Date(to)}|{availableUtc:O}|{checksum}"));
        var revision = $"eodhd-actions-{revisionFingerprint}";
        Execute(c, tx, """
            INSERT INTO eodhd_action_revisions VALUES($revision,$id,$endpoint,$provider,$product,$instrument,$symbol,$mic,
              $from,$to,$at,$policy,$adapter,$checksum,$payload)
            """, ("$revision", revision), ("$id", acquisitionId), ("$endpoint", endpoint), ("$provider", Provider), ("$product", Product),
            ("$instrument", instrument.InstrumentId), ("$symbol", instrument.ProviderSymbol), ("$mic", instrument.Mic),
            ("$from", Date(from)), ("$to", Date(to)), ("$at", availableUtc.ToString("O")),
            ("$policy", JsonSerializer.Serialize(EodhdEntitlement.Create(_options))), ("$adapter", EodhdAdapter.ActionsVersion),
            ("$checksum", checksum), ("$payload", payload));
        foreach (var action in actions)
        {
            var eventId = $"{Provider}|{Product}|{instrument.InstrumentId}|{endpoint}|{Date(action.ExDate)}";
            var normalized = JsonSerializer.Serialize(action); var hash = Sha(System.Text.Encoding.UTF8.GetBytes(normalized));
            using var latest = c.CreateCommand(); latest.Transaction = tx;
            latest.CommandText = "SELECT revision_id,content_hash,available_utc FROM eodhd_action_events WHERE event_id=$id ORDER BY rowid DESC LIMIT 1";
            latest.Parameters.AddWithValue("$id", eventId);
            string? parent = null;
            using (var reader = latest.ExecuteReader())
            {
                if (reader.Read())
                {
                    parent = reader.GetString(0);
                    if (DateTimeOffset.Parse(reader.GetString(2), CultureInfo.InvariantCulture) > availableUtc)
                        throw new InvalidDataException("Action availability cannot move backwards.");
                    if (reader.GetString(1) == hash) continue;
                }
            }
            Execute(c, tx, "INSERT INTO eodhd_action_events VALUES($id,$revision,$parent,$date,$at,$hash,$json)",
                ("$id", eventId), ("$revision", revision), ("$parent", (object?)parent ?? DBNull.Value), ("$date", Date(action.ExDate)),
                ("$at", availableUtc.ToString("O")), ("$hash", hash), ("$json", normalized));
        }
        Execute(c, tx, "UPDATE acquisitions SET outcome='success',completed_utc=$at,rows=$rows,checksum=$hash,revision_id=$revision,reason='marketData.actions.sourceEvidenceOnly' WHERE id=$id",
            ("$at", availableUtc.ToString("O")), ("$rows", actions.Count), ("$hash", checksum), ("$revision", revision), ("$id", acquisitionId));
        tx.Commit();
    }
}
