using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;

namespace BigBrain.Api.Tests;

public sealed class FinanceTreasuryMacroTests
{
    [Fact]
    public void TreasurySelectionRequiresAnExplicitSavedRunAndRevisedHistory()
    {
        var root = Path.Combine(Path.GetTempPath(), "finance-treasury-test-" + Guid.NewGuid().ToString("N"));
        try
        {
            var options = new EodhdFinanceOptions { DatabasePath = Path.Combine(root, "store.db"), PayloadDirectory = Path.Combine(root, "payloads") };
            var memory = new FinanceMacroMemory(options, new FinanceFredOptions { QuarantineDirectory = Path.Combine(root, "macro") });
            var market = new EodhdMarketMemory(options);
            Assert.Throws<ArgumentException>(() => memory.Analyze(market, provider: TreasuryMacroArchive.Provider));
            Assert.Throws<ArgumentException>(() => memory.Analyze(market, MacroEvidenceClass.PointInTimeCausal,
                "saved-id", TreasuryMacroArchive.Provider));
            Assert.Throws<ArgumentException>(() => memory.Analyze(market, runId: "saved-id",
                provider: TreasuryMacroArchive.Provider, vintagePack: "2020"));

            Assert.Throws<InvalidDataException>(() => memory.StageAndPromoteTreasury("counterfeit"u8.ToArray(), DateTimeOffset.UtcNow));
            Assert.False(Directory.Exists(Path.Combine(root, "macro", TreasuryMacroArchive.CandidateId)));
            Assert.Equal("UNAVAILABLE", memory.Analyze(market, runId: "saved-id", provider: TreasuryMacroArchive.Provider).Classification);
        }
        finally
        {
            Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
            if (Directory.Exists(root)) Directory.Delete(root, recursive: true);
        }
    }
}
