using System.Globalization;
using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

internal sealed record FinanceEtfHistoricalEvidenceView(string Kind, string Exposure, string DataClass,
    FinanceResearchOpportunity Opportunity, string RevisionSetChecksum, DateTimeOffset AsOfUtc,
    IReadOnlyList<FinanceHistoricalRunView> Runs);

internal sealed partial class EodhdMarketMemory
{
    internal FinanceResearchOpportunity RegisterEtfOpportunity(FinanceEtfResearchOptions options, DateTimeOffset now)
    {
        options.Validate();
        using var c = new SqliteConnection(ConnectionString); c.Open();
        using var tx = c.BeginTransaction(deferred: false);
        var existing = EtfOpportunity(c);
        if (existing is not null)
        {
            if (existing.OpportunityId != options.OpportunityId || existing.DueAtUtc != options.AsOfUtc)
                throw new InvalidOperationException("The bounded ETF job is already pinned; configuration cannot renew its budget.");
            return existing;
        }
        Execute(c, tx, """
            INSERT INTO research_schedule_opportunities(opportunity_id,scheduler_version,research_date,due_utc,created_utc,state)
            VALUES($id,$version,'2025-08-08',$asof,$now,'Pending')
            """, ("$id", options.OpportunityId), ("$version", FinanceEtfResearchOptions.Version),
            ("$asof", options.AsOfUtc.ToString("O", CultureInfo.InvariantCulture)), ("$now", now.ToString("O", CultureInfo.InvariantCulture)));
        tx.Commit();
        return ReadResearchOpportunity(c, options.OpportunityId)!;
    }

    private static FinanceResearchOpportunity? EtfOpportunity(SqliteConnection c)
    {
        using var command = c.CreateCommand();
        command.CommandText = "SELECT opportunity_id FROM research_schedule_opportunities WHERE scheduler_version=$version LIMIT 2";
        command.Parameters.AddWithValue("$version", FinanceEtfResearchOptions.Version);
        using var reader = command.ExecuteReader();
        if (!reader.Read()) return null;
        var id = reader.GetString(0);
        if (reader.Read()) throw new InvalidDataException("Multiple bounded ETF jobs.");
        reader.Close();
        return ReadResearchOpportunity(c, id);
    }

    internal FinanceEtfHistoricalEvidenceView? EtfEvidence(FinanceEtfRevisionSet? revisions = null)
    {
        using var c = new SqliteConnection(ConnectionString); c.Open();
        using var tx = c.BeginTransaction(deferred: true);
        return ReadEtfEvidence(c, revisions);
    }

    private static FinanceEtfHistoricalEvidenceView? ReadEtfEvidence(SqliteConnection c, FinanceEtfRevisionSet? revisions = null)
    {
        var opportunity = EtfOpportunity(c);
        if (opportunity is null) return null;
        revisions ??= FinanceEtfRevisionSet.Production;
        revisions.Validate();
        var scope = new FinanceEtfResearchOptions
        {
            Enabled = true,
            Revisions = revisions,
            RevisionSetChecksum = revisions.Checksum,
            AsOfUtc = opportunity.DueAtUtc
        };
        scope.Validate();
        if (opportunity.OpportunityId != scope.OpportunityId || opportunity.ResearchDate != AlpacaHistoricalResearchIntake.Latest)
            throw new InvalidDataException("ETF opportunity scope mismatch.");
        using var command = c.CreateCommand();
        command.CommandText = """
            SELECT run_id,checksum,result_json FROM backtest_runs
            WHERE strategy_id IN ('buy-and-hold','momentum') AND from_date=$from AND to_date=$to AND cost_model=$cost
              AND json_extract(result_json,'$.configuration.historicalLineage.contract')=$contract
              AND json_extract(result_json,'$.configuration.historicalLineage.snapshotChecksum')=$snapshot
              AND json_extract(result_json,'$.configuration.historicalLineage.asOfUtc')=$asof
            ORDER BY run_id LIMIT 7
            """;
        var cost = BacktestCostModel.Conservative;
        command.Parameters.AddWithValue("$from", AlpacaHistoricalResearchIntake.Earliest.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
        command.Parameters.AddWithValue("$to", AlpacaHistoricalResearchIntake.Latest.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
        command.Parameters.AddWithValue("$cost", $"{cost.Id}-{cost.Version}");
        command.Parameters.AddWithValue("$contract", EtfHistoricalReplayCalendar.Contract);
        command.Parameters.AddWithValue("$snapshot", revisions.Checksum);
        command.Parameters.AddWithValue("$asof", JsonSerializer.Serialize(scope.AsOfUtc, EtfJson).Trim('"'));
        using var reader = command.ExecuteReader();
        var runs = new List<FinanceHistoricalRunView>();
        var pairs = new HashSet<(string Revision, string Strategy)>();
        while (reader.Read())
        {
            var run = JsonSerializer.Deserialize<BacktestResult>(reader.GetString(2), EtfJson)
                ?? throw new InvalidDataException("Missing ETF historical result.");
            var config = run.Configuration;
            var lineage = config.HistoricalLineage;
            var pin = revisions.Items.SingleOrDefault(x => x.RevisionId == lineage?.MarketRevisionId);
            IResearchBacktestStrategy? strategy = config.Strategy.Id switch
            { "buy-and-hold" => new BuyAndHoldResearchStrategy(), "momentum" => new MomentumResearchStrategy(20), _ => null };
            var canonical = config with
            {
                MarketRevisionIds = config.MarketRevisionIds.Order(StringComparer.Ordinal).ToArray(),
                Universe = config.Universe.Order(StringComparer.Ordinal).ToArray(),
                StrategyParameters = config.StrategyParameters.OrderBy(x => x.Key).ToDictionary()
            };
            if (run.RunId != reader.GetString(0) || run.Checksum != reader.GetString(1) ||
                run.RunId != "backtest-" + LearningIdentity.HashBytes(JsonSerializer.SerializeToUtf8Bytes(canonical, EtfJson))[7..23] ||
                run.Checksum != LearningIdentity.HashBytes(JsonSerializer.SerializeToUtf8Bytes(run with { Checksum = "" }, EtfJson)) ||
                pin is null || lineage is null || strategy is null || !pairs.Add((pin.RevisionId, strategy.Identity.Id)) ||
                config.Strategy != strategy.Identity || !config.StrategyParameters.OrderBy(x => x.Key).SequenceEqual(strategy.Parameters.OrderBy(x => x.Key)) ||
                config.From != AlpacaHistoricalResearchIntake.Earliest || config.To != AlpacaHistoricalResearchIntake.Latest ||
                config.CostModel != BacktestCostModel.Conservative || config.FillModel != BacktestFillModel.NextSessionOpen ||
                config.SimulationModel != DeterministicBacktestEngine.SimulationModel || config.SizingPolicy != DeterministicBacktestEngine.SizingPolicy ||
                config.InitialCapital != 100_000m || config.Seed != 0 || config.EvaluationContext != EtfHistoricalReplayCalendar.Contract ||
                config.SessionCalendar != EtfHistoricalReplayCalendar.Version ||
                !config.MarketRevisionIds.SequenceEqual(new[] { pin.RevisionId }) ||
                !config.Universe.SequenceEqual(new[] { "US:" + AlpacaHistoricalResearchScope.PinnedMic(pin.Symbol) + ":" + pin.Symbol }) ||
                config.FeatureRevisionId != "feature-" + lineage.FeatureChecksum[7..23] ||
                lineage.CandidateId != pin.RevisionId || lineage.ArtifactChecksum != "sha256:" + pin.RevisionId[19..] ||
                lineage.ProviderSymbol != pin.Symbol || lineage.CanonicalInstrumentId != config.Universe[0] ||
                lineage.Mic != AlpacaHistoricalResearchScope.PinnedMic(pin.Symbol) || lineage.Source != "Alpaca" ||
                lineage.Product != AlpacaHistoricalResearchIntake.Product || lineage.SourcePolicy != AlpacaHistoricalResearchScope.Etf.PolicyId ||
                lineage.CommittedFrom != config.From || lineage.CommittedTo != config.To || lineage.CommittedSessions != 2414 || lineage.EvaluatedSessions != 2414 ||
                lineage.FirstAcquiredUtc > lineage.LastAcquiredUtc || lineage.LastAcquiredUtc > scope.AsOfUtc ||
                lineage.FeatureSetId != CoreDailyFeatureSet.Id || lineage.FeatureSetFingerprint != CoreDailyFeatureSet.Fingerprint ||
                lineage.FeatureEngineVersion != CoreDailyFeatureSet.EngineVersion || lineage.SimulationClock != "retrospective-end-of-source-day-v1" ||
                !EtfReplayLimitations.All(lineage.Limitations.Contains) || !EtfReplayLimitations.All(run.Limitations.Contains) ||
                lineage.Limitations.Contains("DeterministicFixtureNotAcquiredMarketEvidence") != revisions.IsFixture || run.Status != "RESEARCH" ||
                config.ResearchDatasetLineage is not
                {
                    ExternalRights: DatasetEvidenceResult.Pass,
                    Purpose: ResearchDatasetPurpose.BoundedHistoricalBacktest, Eligibility: ResearchEligibilityState.EligibleWithLimitations
                } research ||
                research.DatasetRevisionId != pin.RevisionId || research.CandidateId != pin.RevisionId || research.ArtifactSha256 != pin.RevisionId[19..] ||
                research.OwnerDecisionEvidence != AlpacaHistoricalResearchIntake.OwnerEvidence)
                throw new InvalidDataException("ETF historical result integrity or scope mismatch.");
            runs.Add(new(run.RunId, run.Checksum, config.Strategy.Id, run.Metrics.NetReturn,
                run.Metrics.ExcessReturn, config.FeatureRevisionId, lineage));
        }
        if (runs.Count > 6 || (opportunity.State == FinanceResearchOpportunityState.Completed && runs.Count != 6))
            throw new InvalidDataException("Incomplete or ambiguous ETF historical evidence.");
        return new("deterministicHistoricalSimulation", "Unknown", revisions.IsFixture ? "synthetic" : "realMarketData",
            opportunity, revisions.Checksum, scope.AsOfUtc, runs);
    }
}

internal sealed partial class FinanceResearchOrchestrator
{
    private async Task<FinanceResearchOpportunity?> CheckEtfAsync(DateTimeOffset now, bool recoveryReady, CancellationToken token)
    {
        var etf = options.EtfHistorical;
        if (!etf.Enabled) return null;
        FinanceTime.RequireUtc(now, nameof(now));
        token.ThrowIfCancellationRequested();
        if (now < etf.AsOfUtc) return null;
        var opportunity = memory.RegisterEtfOpportunity(etf, now);
        var id = opportunity.OpportunityId;
        if (opportunity.State is FinanceResearchOpportunityState.Completed or FinanceResearchOpportunityState.Failed)
        {
            _ = memory.EtfEvidence(etf.Revisions);
            return opportunity;
        }
        if (opportunity.State == FinanceResearchOpportunityState.Started)
        {
            if (memory.EtfEvidence(etf.Revisions)!.Runs.Count == 6)
                return memory.UpdateResearchOpportunity(id, FinanceResearchOpportunityState.Completed, now, null,
                    "finance.research.etf.completed", null);
            return opportunity; // Partial/indeterminate work remains visible and is never automatically retried.
        }
        if (opportunity.NextEligibilityUtc > now) return opportunity;
        // Reuse the WIKI pattern's conditional gate: late gates cannot unclaim a started/terminal opportunity.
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
            memory.BuildBoundedEtfResearch(etf, datasets ?? new(), token);
            if (memory.EtfEvidence(etf.Revisions)!.Runs.Count != 6) throw new InvalidDataException("Incomplete ETF results.");
            return memory.UpdateResearchOpportunity(id, FinanceResearchOpportunityState.Completed, now, null,
                "finance.research.etf.completed", null);
        }
        catch (Exception exception) when (exception is InvalidDataException or InvalidOperationException or SqliteException or
            IOException or JsonException or FormatException or ArgumentException or KeyNotFoundException or UnauthorizedAccessException)
        {
            return memory.UpdateResearchOpportunity(id, FinanceResearchOpportunityState.Failed, now, null,
                "finance.research.etf.failed." + exception.GetType().Name, null);
        }
    }
}
