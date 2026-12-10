using System.Globalization;
using System.Text;
using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

public sealed record FinanceWikiResearchOptions
{
    public bool Enabled { get; set; }
    public DateTimeOffset AsOfUtc { get; set; }
    public string SnapshotChecksum { get; set; } = "";
    internal const string Version = "wiki-model-free-scheduler-v1";
    internal string OpportunityId => Version + ":" + SnapshotChecksum;
    internal void Validate()
    {
        if (!Enabled) return;
        if (AsOfUtc == default || AsOfUtc.Offset != TimeSpan.Zero || SnapshotChecksum.Length != 71 ||
            !SnapshotChecksum.StartsWith("sha256:", StringComparison.Ordinal) ||
            SnapshotChecksum[7..].Any(c => !char.IsAsciiHexDigitLower(c)))
            throw new InvalidOperationException("WIKI scheduling requires an explicit UTC as-of and snapshot SHA-256.");
    }
}

// A deterministic historical evidence lane in the same store/read model, never a model learning session.
internal sealed record FinanceHistoricalEvidenceView(string Kind, string Exposure,
    FinanceResearchOpportunity Opportunity, string SnapshotChecksum, DateTimeOffset AsOfUtc,
    IReadOnlyList<FinanceHistoricalRunView> Runs);
internal sealed record FinanceHistoricalRunView(string RunId, string Checksum, string Strategy,
    decimal NetReturn, decimal? ExcessReturn, string FeatureRevisionId, BoundedHistoricalBacktestLineage Lineage);

internal sealed partial class EodhdMarketMemory
{
    internal FinanceResearchOpportunity RegisterWikiOpportunity(FinanceWikiResearchOptions options, DateTimeOffset now)
    {
        options.Validate();
        using var c = new SqliteConnection(ConnectionString); c.Open();
        using var tx = c.BeginTransaction(deferred: false);
        var existing = WikiOpportunity(c);
        if (existing is not null)
        {
            if (existing.OpportunityId != options.OpportunityId || existing.DueAtUtc != options.AsOfUtc)
                throw new InvalidOperationException("The bounded WIKI job is already pinned; configuration cannot renew its budget.");
            return existing;
        }
        Execute(c, tx, """
            INSERT INTO research_schedule_opportunities(opportunity_id,scheduler_version,research_date,due_utc,created_utc,state)
            VALUES($id,$version,'2015-12-24',$asof,$now,'Pending')
            """, ("$id", options.OpportunityId), ("$version", FinanceWikiResearchOptions.Version),
            ("$asof", options.AsOfUtc.ToString("O", CultureInfo.InvariantCulture)), ("$now", now.ToString("O", CultureInfo.InvariantCulture)));
        tx.Commit();
        return ReadResearchOpportunity(c, options.OpportunityId)!;
    }

    // A slow concurrent gate must never move a claimed or terminal job back to Deferred.
    internal FinanceResearchOpportunity RecordWikiGate(string id, string? reason,
        DateTimeOffset? next, FinanceResearchResourceDecision? resource = null)
    {
        using var c = new SqliteConnection(ConnectionString); c.Open();
        Execute(c, null, """
            UPDATE research_schedule_opportunities SET
              state=CASE WHEN $reason IS NULL THEN state ELSE 'Deferred' END,
              reason=$reason,next_eligibility_utc=$next,
              resource_decision_json=COALESCE($resource,resource_decision_json)
            WHERE opportunity_id=$id AND state IN ('Pending','Deferred')
            """, ("$id", id), ("$reason", reason ?? (object)DBNull.Value),
            ("$next", next?.ToString("O", CultureInfo.InvariantCulture) ?? (object)DBNull.Value),
            ("$resource", resource is null ? DBNull.Value : JsonSerializer.Serialize(resource)));
        return ReadResearchOpportunity(c, id)!;
    }

    private static FinanceResearchOpportunity? WikiOpportunity(SqliteConnection c)
    {
        using var command = c.CreateCommand();
        command.CommandText = "SELECT opportunity_id FROM research_schedule_opportunities WHERE scheduler_version=$version LIMIT 2";
        command.Parameters.AddWithValue("$version", FinanceWikiResearchOptions.Version);
        using var reader = command.ExecuteReader();
        if (!reader.Read()) return null;
        var id = reader.GetString(0);
        if (reader.Read()) throw new InvalidDataException("Multiple bounded WIKI jobs.");
        reader.Close();
        return ReadResearchOpportunity(c, id);
    }

    internal FinanceHistoricalEvidenceView? WikiEvidence()
    {
        using var c = new SqliteConnection(ConnectionString); c.Open();
        using var tx = c.BeginTransaction(deferred: true);
        return ReadWikiEvidence(c);
    }

    private static FinanceHistoricalEvidenceView? ReadWikiEvidence(SqliteConnection c)
    {
        var opportunity = WikiOpportunity(c);
        if (opportunity is null) return null;
        var checksum = opportunity.OpportunityId[(FinanceWikiResearchOptions.Version.Length + 1)..];
        var scope = new FinanceWikiResearchOptions { Enabled = true, SnapshotChecksum = checksum, AsOfUtc = opportunity.DueAtUtc };
        scope.Validate();
        using var command = c.CreateCommand();
        command.CommandText = """
            SELECT run_id,checksum,result_json FROM backtest_runs
            WHERE strategy_id IN ('buy-and-hold','momentum') AND from_date=$from AND to_date=$to AND cost_model=$cost
              AND json_extract(result_json,'$.configuration.historicalLineage.snapshotChecksum')=$snapshot
              AND json_extract(result_json,'$.configuration.historicalLineage.asOfUtc')=$asof
            ORDER BY strategy_id,run_id LIMIT 3
            """;
        var cost = BacktestCostModel.Conservative;
        command.Parameters.AddWithValue("$from", BoundedWikiFrom.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
        command.Parameters.AddWithValue("$to", BoundedWikiTo.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
        command.Parameters.AddWithValue("$cost", $"{cost.Id}-{cost.Version}");
        command.Parameters.AddWithValue("$snapshot", checksum);
        command.Parameters.AddWithValue("$asof", JsonSerializer.Serialize(scope.AsOfUtc, BacktestJson).Trim('"'));
        using var reader = command.ExecuteReader();
        var runs = new List<FinanceHistoricalRunView>();
        while (reader.Read())
        {
            var run = JsonSerializer.Deserialize<BacktestResult>(reader.GetString(2), BacktestJson)
                ?? throw new InvalidDataException("Missing historical result.");
            var lineage = run.Configuration.HistoricalLineage;
            if (run.RunId != reader.GetString(0) || run.Checksum != reader.GetString(1) ||
                run.Checksum != LearningIdentity.HashBytes(Encoding.UTF8.GetBytes(JsonSerializer.Serialize(run with { Checksum = "" }, BacktestJson))) ||
                lineage is null || lineage.Contract != "wiki-model-free-backtest-v1" ||
                lineage.MarketRevisionId != HistoricalResearchAdmission.Revision || lineage.ArtifactChecksum != HistoricalResearchAdmission.Artifact ||
                run.Configuration.Strategy.Id is not ("buy-and-hold" or "momentum"))
                throw new InvalidDataException("Historical result integrity mismatch.");
            runs.Add(new(run.RunId, run.Checksum, run.Configuration.Strategy.Id, run.Metrics.NetReturn,
                run.Metrics.ExcessReturn, run.Configuration.FeatureRevisionId, lineage));
        }
        if (runs.Count > 2 || runs.Select(x => x.Strategy).Distinct(StringComparer.Ordinal).Count() != runs.Count ||
            (opportunity.State == FinanceResearchOpportunityState.Completed && runs.Count != 2))
            throw new InvalidDataException("Incomplete or ambiguous historical evidence.");
        return new("deterministicHistoricalSimulation", "PreviouslyExposed", opportunity, checksum, scope.AsOfUtc, runs);
    }
}

internal sealed partial class FinanceResearchOrchestrator
{
    private async Task<FinanceResearchOpportunity?> CheckWikiAsync(DateTimeOffset now, bool recoveryReady, CancellationToken token)
    {
        var wiki = options.WikiHistorical;
        if (!wiki.Enabled) return null;
        FinanceTime.RequireUtc(now, nameof(now));
        token.ThrowIfCancellationRequested();
        if (now < wiki.AsOfUtc) return null;
        var opportunity = memory.RegisterWikiOpportunity(wiki, now);
        var id = opportunity.OpportunityId;
        if (opportunity.State is FinanceResearchOpportunityState.Completed or FinanceResearchOpportunityState.Failed)
        {
            _ = memory.WikiEvidence(); // Validate durable references; never rerun terminal work.
            return opportunity;
        }
        if (opportunity.State == FinanceResearchOpportunityState.Started)
        {
            // A crash cannot refund work. Two committed results can reconcile; partial evidence stays visible.
            if (memory.WikiEvidence()!.Runs.Count == 2)
                return memory.UpdateResearchOpportunity(id, FinanceResearchOpportunityState.Completed, now, null,
                    "finance.research.wiki.completed", null);
            return opportunity; // Indeterminate/in-flight; no automatic retry or lease release.
        }
        if (opportunity.NextEligibilityUtc > now) return opportunity;
        FinanceResearchOpportunity Defer(string reason) => memory.RecordWikiGate(id, reason, now.AddMinutes(options.CheckIntervalMinutes));
        if (!recoveryReady) return Defer("finance.research.scheduler.recoveryNotReady");
        if (operations!.MaintenancePaused) return Defer("finance.research.scheduler.maintenancePaused");
        var resource = await governor.EvaluateAsync(now, token);
        if (resource.Decision != FinanceResearchResourceDecisionKind.Allow)
            return memory.RecordWikiGate(id, resource.ReasonCodes[0], now.AddMinutes(options.CheckIntervalMinutes), resource);
        memory.RecordWikiGate(id, null, null, resource);
        token.ThrowIfCancellationRequested();
        if (!memory.TryClaimResearchOpportunity(id, now)) return memory.ResearchOpportunity(id);
        try
        {
            memory.BuildBoundedWikiResearch(wiki.AsOfUtc, wiki.SnapshotChecksum);
            if (memory.WikiEvidence()!.Runs.Count != 2) throw new InvalidDataException("Incomplete historical results.");
            return memory.UpdateResearchOpportunity(id, FinanceResearchOpportunityState.Completed, now, null,
                "finance.research.wiki.completed", null);
        }
        catch (Exception exception) when (exception is InvalidDataException or InvalidOperationException or SqliteException)
        {
            return memory.UpdateResearchOpportunity(id, FinanceResearchOpportunityState.Failed, now, null,
                "finance.research.wiki.failed." + exception.GetType().Name, null);
        }
    }
}
