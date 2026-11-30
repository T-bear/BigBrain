using System.Net;
using System.Text.Json;
using System.Text.Json.Nodes;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace BigBrain.Api.Tests;

public sealed class FinanceLearningOverviewTests
{
    private static readonly DateTimeOffset Now = new(2026, 11, 30, 12, 0, 0, TimeSpan.Zero);

    [Fact]
    public void EmptyReadDoesNotEnrollMigrateOrWrite()
    {
        using var db = new FinanceMarketObservationTests.Database(); var memory = db.Memory();
        var before = File.ReadAllBytes(db.Path);
        var value = memory.LearningOverview(Now);
        Assert.Equal("Uninitialized", value.Ledger.State);
        Assert.Empty(value.Ledger.Events); Assert.Empty(value.Sessions); Assert.Null(value.Ledger.Evaluation);
        Assert.Equal(before, File.ReadAllBytes(db.Path));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM learning_finite_session"));
        Assert.Equal(0L, db.Scalar("SELECT COUNT(*) FROM recurring_research_program"));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void FailuresAndUncertaintyAreRetainedWithoutInventedResults(bool indeterminate)
    {
        using var db = new FinanceMarketObservationTests.Database(); var memory = db.Memory();
        memory.EnrollSyntheticLearning(ResearchLearningFixture.Scope(), LearningExposure.Unexposed);
        memory.ReserveLearningInvocation();
        if (indeterminate) memory.MarkLearningIndeterminate();
        else memory.FailLearningIteration(LearningFailure.ReasonerTimeout);
        var value = db.Memory().LearningOverview(Now);
        Assert.Equal(indeterminate ? "Indeterminate" : "Failed", value.Ledger.State);
        Assert.Null(value.Ledger.Evaluation);
        Assert.Equal(indeterminate ? null : "ReasonerTimeout", value.Ledger.Events[^1].Failure);
        Assert.Empty(value.Sessions);
    }

    [Fact]
    public void DuplicateReservationIsNotACompletedEvaluation()
    {
        using var db = new FinanceMarketObservationTests.Database(); var memory = db.Memory();
        var scope = ResearchLearningFixture.Scope();
        memory.EnrollSyntheticLearning(scope, LearningExposure.Unexposed); memory.ReserveLearningInvocation();
        memory.ReserveLearningProposal(ResearchLearningFixture.Proposal(scope), scope);
        memory.ReserveLearningProposal(ResearchLearningFixture.Proposal(scope), scope);
        var view = memory.LearningOverview(Now);
        Assert.Equal("Duplicate", view.Ledger.Events[^1].Outcome);
        Assert.Null(view.Ledger.Evaluation);
        Assert.Equal(view.Ledger.ProposalId, view.Ledger.Events[^1].ProposalId);
    }

    [Theory]
    [InlineData("UPDATE learning_governance SET checksum='bad'")]
    [InlineData("DROP TABLE learning_finite_session")]
    [InlineData("INSERT INTO recurring_research_program VALUES(1,'bad','{}')")]
    public async Task ApiFailsClosedWithSanitizedProblemWhenNativeEvidenceCannotBeRead(string mutation)
    {
        using var db = new FinanceMarketObservationTests.Database(); var memory = db.Memory();
        db.Execute(mutation);
        using var factory = Factory(memory); using var client = factory.CreateClient();
        using var response = await client.GetAsync("/api/v1/modules/finance/research/learning", TestContext.Current.CancellationToken);
        Assert.Equal(HttpStatusCode.ServiceUnavailable, response.StatusCode);
        var raw = await response.Content.ReadAsStringAsync(TestContext.Current.CancellationToken);
        Assert.Contains("finance.learning.evidenceUnavailable", raw);
        Assert.DoesNotContain(db.Path, raw); Assert.DoesNotContain("snapshot_json", raw);
    }

    [Fact]
    public async Task ApiUsesExistingGuardAndNoStoreAndExposesOnlyReadProjection()
    {
        using var db = new FinanceMarketObservationTests.Database();
        using var factory = Factory(db.Memory(), true); using var client = factory.CreateClient();
        const string path = "/api/v1/modules/finance/research/learning";
        using var denied = await client.GetAsync(path, TestContext.Current.CancellationToken);
        Assert.Equal(HttpStatusCode.Unauthorized, denied.StatusCode);
        client.DefaultRequestHeaders.Authorization = new("Bearer", new string('a', 64));
        using var response = await client.GetAsync(path, TestContext.Current.CancellationToken);
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.Equal("no-store", response.Headers.CacheControl?.ToString());
        var raw = await response.Content.ReadAsStringAsync(TestContext.Current.CancellationToken);
        using var json = JsonDocument.Parse(raw);
        Assert.Equal("Uninitialized", json.RootElement.GetProperty("ledger").GetProperty("state").GetString());
        Assert.DoesNotContain("authorization", raw, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("bars", raw, StringComparison.OrdinalIgnoreCase);
        using var post = await client.PostAsync(path, null, TestContext.Current.CancellationToken);
        Assert.Equal(HttpStatusCode.MethodNotAllowed, post.StatusCode);
    }

    [Fact]
    public async Task SyntheticSourceToEvaluationReopenAndCombinedReadRoutesRetainExactEvidence()
    {
        using var db = new FinanceMarketObservationTests.Database();
        var memory = db.Memory(); var scope = ResearchLearningFixture.Scope();
        var clock = new FinanceMarketObservationTests.Clock(Now);
        var session = memory.CreateFiniteResearchSession(scope, clock);
        LearningDevelopmentInput? received = null;
        var calls = 0;
        Task<LearningReasonerReply> Reason(LearningDevelopmentInput input, CancellationToken token)
        {
            token.ThrowIfCancellationRequested(); received = input; calls++;
            var wire = JsonNode.Parse(calls == 1 ? ResearchLearningFixture.Proposal(scope) : ResearchLearningFixture.NoUseful(scope))!;
            wire["inputChecksum"] = input.InputChecksum;
            return Task.FromResult(LearningReplyParser.Parse(wire.ToJsonString(), input).Reply!);
        }
        await memory.RunFiniteResearchIterationAsync(session.SessionId, 1, scope.Input.InputChecksum,
            clock.Now, clock, Reason, TestContext.Current.CancellationToken);
        var native = memory.ReadLearningLedger().Result!;
        clock.Now = clock.Now.AddMinutes(1);
        var nextInput = db.Memory().PreviewFiniteResearchInput(session.SessionId, 2, clock.Now);
        await db.Memory().RunFiniteResearchIterationAsync(session.SessionId, 2, nextInput.InputChecksum,
            clock.Now, clock, Reason, TestContext.Current.CancellationToken);
        Assert.Equal(2, calls);
        Assert.Equal(nextInput, received); // The fake delegate actually received the frozen history.
        var retained = db.Memory().LearningOverview(Now);
        var before = File.ReadAllBytes(db.Path);
        using var factory = Factory(db.Memory(), true); using var client = factory.CreateClient();
        client.DefaultRequestHeaders.Authorization = new("Bearer", new string('a', 64));
        var raw = await Get("research/learning");
        using var overview = JsonDocument.Parse(raw);
        var attempts = overview.RootElement.GetProperty("sessions")[0].GetProperty("attempts");
        Assert.Equal(native.EvaluationId, attempts[0].GetProperty("evaluation").GetProperty("evaluationId").GetString());
        Assert.Equal(JsonValueKind.Null, attempts[1].GetProperty("evaluation").ValueKind);
        Assert.Equal(nextInput.InputChecksum, attempts[1].GetProperty("inputChecksum").GetString());
        Assert.Equal(nextInput.FiniteHistory!.ReferenceValidationExcessReturn,
            attempts[1].GetProperty("priorEvidence")[0].GetProperty("referenceValidationExcessReturn").GetDecimal());
        Assert.Equal(scope.Plan.MarketRevisionIds[0], attempts[0].GetProperty("source").GetProperty("marketRevisionIds")[0].GetString());
        Assert.Equal(scope.Plan.FeatureRevisionId, retained.Sessions[0].Attempts[0].Source.FeatureRevisionId);
        Assert.Equal(scope.Plan.Strategy, retained.Sessions[0].Attempts[0].Source.Strategy);
        foreach (var field in new[] { "authorization", "ownerDecision", "reasonerIdentity", "runtimeAudit", "scopeHandle", "bars", "features", "receiptIds", "apiToken", "databasePath" })
            Assert.DoesNotContain($"\"{field}\":", raw, StringComparison.OrdinalIgnoreCase);
        using var evaluation = JsonDocument.Parse(await Get("robustness/" + native.EvaluationId));
        Assert.Equal(native.Checksum, evaluation.RootElement.GetProperty("checksum").GetString());
        foreach (var run in native.Runs)
        {
            using var detail = JsonDocument.Parse(await Get("backtests/" + run.RunId));
            Assert.Equal(run.Checksum, detail.RootElement.GetProperty("checksum").GetString());
        }
        using var observation = JsonDocument.Parse(await Get("observation"));
        Assert.Equal(0, observation.RootElement.GetProperty("historicalMemory").GetProperty("observationCount").GetInt32());
        using var research = JsonDocument.Parse(await Get("research/autonomous"));
        Assert.Equal(0, research.RootElement.GetProperty("totalExperiments").GetInt32());
        // The learning plan is not silently joined to today's coverage or autonomous hypotheses.
        Assert.Equal(before, File.ReadAllBytes(db.Path));
        Assert.Equal(2, calls); // All HTTP requests are read-only, with no reasoner invocation.
        db.Execute("UPDATE robustness_evaluations SET result_json='{}'");
        using var corrupt = await client.GetAsync("/api/v1/modules/finance/research/learning", TestContext.Current.CancellationToken);
        Assert.Equal(HttpStatusCode.ServiceUnavailable, corrupt.StatusCode);
        Assert.DoesNotContain(db.Path, await corrupt.Content.ReadAsStringAsync(TestContext.Current.CancellationToken));

        async Task<string> Get(string suffix)
        {
            using var response = await client.GetAsync("/api/v1/modules/finance/" + suffix, TestContext.Current.CancellationToken);
            Assert.Equal(HttpStatusCode.OK, response.StatusCode);
            Assert.Equal("no-store", response.Headers.CacheControl?.ToString());
            return await response.Content.ReadAsStringAsync(TestContext.Current.CancellationToken);
        }
    }

    private static WebApplicationFactory<Program> Factory(EodhdMarketMemory memory, bool guarded = false) =>
        new WebApplicationFactory<Program>().WithWebHostBuilder(web =>
        {
            web.ConfigureAppConfiguration((_, config) => config.AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Security:FinanceAccessRequired"] = guarded.ToString(),
                ["Security:FinanceAccessToken"] = new string('a', 64)
            }));
            web.ConfigureServices(services => services.AddSingleton(memory));
        });
}
