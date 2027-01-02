using BigBrain.Api.Finance;
using Microsoft.Extensions.Logging.Abstractions;

namespace BigBrain.Api.Tests;

public sealed class FinancePausedSchedulerGuardTests
{
    [Fact]
    public async Task AllThreeDisabledModesExitBeforeRecoveryAndDatabaseAccess()
    {
        var options = new FinanceResearchSchedulerOptions
        {
            Enabled = false,
            WikiHistorical = new() { Enabled = false },
            EtfHistorical = new() { Enabled = false }
        };
        // Null sentinels must remain untouched: the actual worker's disabled
        // guard must return before recovery, orchestration or storage is used.
        using var worker = new FinanceResearchSchedulerWorker(options, null!, null!,
            TimeProvider.System, NullLogger<FinanceResearchSchedulerWorker>.Instance);
        await worker.StartAsync(TestContext.Current.CancellationToken);
        var execution = worker.ExecuteTask ?? throw new InvalidOperationException("Worker task missing.");
        await execution.WaitAsync(TimeSpan.FromSeconds(5), TestContext.Current.CancellationToken);
        Assert.True(execution.IsCompletedSuccessfully);
    }
}
