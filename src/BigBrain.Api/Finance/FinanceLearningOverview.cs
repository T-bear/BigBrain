using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

// Owner-facing evidence only. Never a reasoner input, grant or execution capability.
internal sealed record FinanceLearningOverview(DateTimeOffset GeneratedAtUtc,
    FinanceLearningLedgerView Ledger, IReadOnlyList<FinanceLearningSessionView> Sessions)
{
    public FinanceHistoricalEvidenceView? HistoricalEvidence { get; init; }
    public FinanceEtfHistoricalEvidenceView? EtfHistoricalEvidence { get; init; }
}
internal sealed record FinanceLearningLedgerView(string State, string Exposure,
    string? ProposalId, string? Question, string? Rationale, FinanceLearningEvaluationView? Evaluation,
    IReadOnlyList<FinanceLearningEventView> Events, FinanceLearningSourceView? Source);
internal sealed record FinanceLearningSourceView(string PlanId, string PlanVersion,
    IReadOnlyList<string> MarketRevisionIds, string FeatureRevisionId, StrategyIdentity Strategy,
    IReadOnlyList<string> Universe, DateOnly From, DateOnly To);
internal sealed record FinanceLearningEventView(DateTimeOffset AtUtc, string Outcome, string? Reason,
    string? Failure, string? ProposalId);
internal sealed record FinanceLearningSessionView(string Id, string Kind, string DataClass, string ReasonerEvidence,
    string State, string? StopReason, IReadOnlyList<string> Limitations, IReadOnlyList<FinanceLearningAttemptView> Attempts);
internal sealed record FinanceLearningAttemptView(int Number, string State, string? Outcome, string? Failure,
    DateTimeOffset CutoffUtc, DateTimeOffset? AvailableAtUtc, string InputChecksum, string HistoryChecksum,
    string? ResponseChecksum, string? Question, string? Rationale,
    IReadOnlyList<FinanceLearningPriorView> PriorEvidence, FinanceLearningEvaluationView? Evaluation,
    string InputVersion, string ProjectionVersion, FinanceLearningSourceView Source);
internal sealed record FinanceLearningPriorView(int Iteration, string Outcome, DateTimeOffset AvailableAtUtc,
    decimal? ReferenceValidationExcessReturn);
internal sealed record FinanceLearningEvaluationView(string EvaluationId, string Checksum, string Verdict,
    string? Selection, decimal? ReferenceValidationExcessReturn, int TrainSessions, int TestSessions,
    IReadOnlyList<string> Reasons, IReadOnlyList<string> Limitations);

internal sealed partial class EodhdMarketMemory
{
    internal FinanceLearningOverview LearningOverview(DateTimeOffset now, FinanceEtfRevisionSet? etfRevisions = null)
    {
        // One consistent snapshot; no constructor, migration, recovery, grants or preview of future input.
        using var c = new SqliteConnection(new SqliteConnectionStringBuilder(ConnectionString)
        { Mode = SqliteOpenMode.ReadOnly }.ToString());
        c.Open(); using var transaction = c.BeginTransaction(deferred: true);
        var ledger = ReadLearningState(c);
        var finite = ReadFiniteState(c);
        var recurring = ReadRecurring(c);
        var result = ledger.Result is { } reference ? Evaluation(reference.EvaluationId, reference.Checksum) : null;
        var sessions = new List<FinanceLearningSessionView>();
        if (finite is not null)
            sessions.Add(new(finite.SessionId, "finite", "synthetic", "unknown",
                finite.Iterations.LastOrDefault()?.State.ToString() ?? "Ready", null, [],
                finite.Iterations.Select(step => new FinanceLearningAttemptView(step.Number, step.State.ToString(),
                    step.Outcome?.ToString(), step.Failure?.ToString(),
                    step.Input.FiniteHistory?.KnowledgeCutoffUtc ?? step.Input.KnowledgeCutoffUtc,
                    step.AvailableAtUtc, step.Input.InputChecksum, step.Input.HistoryChecksum, step.ResponseChecksum,
                    step.Outcome == LearningAdmissionReason.Admitted ? ledger.Commitment?.Draft.Question : null,
                    step.Outcome == LearningAdmissionReason.Admitted ? ledger.Commitment?.Draft.Rationale : null,
                    step.Input.FiniteHistory is { } history
                        ? [new(history.PreviousIteration, history.PreviousOutcome.ToString(), history.AvailableAtUtc,
                            history.ReferenceValidationExcessReturn)] : [],
                    step.Outcome == LearningAdmissionReason.Admitted ? result : null,
                    step.Input.Version, step.Input.ProjectionVersion, Source(ledger.Scope!.Plan))).ToArray()));
        if (recurring is not null)
            sessions.Add(new(recurring.Id, recurring.Authorization.Historical is null ? "recurring" : "historical",
                recurring.ModelFreeFixture ? "synthetic" : "realMarketData",
                recurring.ModelFreeFixture ? "modelFreeFixture" : "unknown",
                recurring.State.ToString(), recurring.StopReason, recurring.Authorization.Facts.Limitations,
                recurring.Attempts.Select(step => new FinanceLearningAttemptView(step.Number, step.Outcome,
                    step.Outcome, null, step.CutoffUtc, step.AvailableAtUtc, step.Scope.Input.InputChecksum,
                    step.Scope.Input.HistoryChecksum, step.ResponseChecksum, step.Proposal?.Question, step.Proposal?.Rationale,
                    step.Scope.Input.RecurringHistory?.Entries.Select(prior => new FinanceLearningPriorView(
                        prior.Iteration, prior.Outcome, prior.AvailableAtUtc, prior.ReferenceValidationExcessReturn)).ToArray() ?? [],
                    step.EvaluationId is { } id ? Evaluation(id, step.EvaluationChecksum!) : null,
                    step.Scope.Input.Version, step.Scope.Input.ProjectionVersion, Source(step.Scope.Plan))).ToArray()));
        return new(now, new(ledger.Lifecycle.ToString(), ledger.Exposure.ToString(), ledger.Commitment?.ProposalId,
            ledger.Commitment?.Draft.Question, ledger.Commitment?.Draft.Rationale, result,
            ledger.History.Select(item => new FinanceLearningEventView(item.RecordedAtUtc, item.Outcome.ToString(),
                item.Reason?.ToString(), item.Failure?.ToString(), item.ProposalId)).ToArray(),
            ledger.Scope is { } scope ? Source(scope.Plan) : null), sessions)
        { HistoricalEvidence = ReadWikiEvidence(c), EtfHistoricalEvidence = ReadEtfEvidence(c, etfRevisions) };

        static FinanceLearningSourceView Source(EvaluationPlan plan) => new(plan.Id, plan.Version,
            plan.MarketRevisionIds, plan.FeatureRevisionId, plan.Strategy, plan.Universe, plan.From, plan.To);

        FinanceLearningEvaluationView Evaluation(string id, string checksum)
        {
            // Native readers above validate the exact result, plan, checksum and underlying runs.
            var value = JsonSerializer.Deserialize<RobustnessEvaluationResult>(EvaluationScalar(c,
                "SELECT result_json FROM robustness_evaluations WHERE evaluation_id=$id", ("$id", id)), EvaluationJson)!;
            if (value.EvaluationId != id || value.Checksum != checksum)
                throw new InvalidDataException("Learning result identity mismatch.");
            return new(id, checksum, value.Verdict.ToString(), value.SelectionGovernance?.Outcome.ToString(),
                value.PrimarySplit.Test.ExcessReturn, value.TrainSessions, value.TestSessions,
                value.VerdictReasons, value.Limitations);
        }
    }
}
