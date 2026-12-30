using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Tests;

public sealed class FinanceRegimeSourceHoldTests
{
    [Theory]
    [InlineData(true, GovInfoMacroArchive.DefaultPack, "govinfo-bls-2015-2016.json")]
    [InlineData(false, GovInfoMacroArchive.DefaultPack, "govinfo-bls-2015-2016.json")]
    [InlineData(true, GovInfoMacroArchive.Wiki20152016Pack, "govinfo-bls-wiki-2015-2016.json")]
    [InlineData(false, GovInfoMacroArchive.Wiki20152016Pack, "govinfo-bls-wiki-2015-2016.json")]
    public void RegimeAnalysisSkipsHeldReplayAndPreservesSavedResults(bool saveHeldSourceInRun, string pack, string artifact)
    {
        using var fixture = new FinanceResearchDatasetTests.Fixture();
        const string heldSource = " Google Finance / GOOGLEFINANCE ";
        fixture.WriteReadyPackage("held.zip", provider: heldSource);
        _ = fixture.Scanner.ScanOnce();
        var heldRevision = Assert.Single(fixture.Store.ResearchCatalog().Datasets, x => x.Symbol == "GOOG");
        Assert.True(heldRevision.CurrentSourceUseBlocked);

        var market = new EodhdMarketMemory(fixture.Market);
        var macro = new FinanceMacroMemory(fixture.Market, new FinanceFredOptions
        {
            QuarantineDirectory = Path.Combine(fixture.Options.QuarantineDirectory, "macro")
        });
        var macroArtifact = File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Fixtures", artifact));
        macro.StageAndPromoteGovInfo(macroArtifact, new DateTimeOffset(2026, 12, 27, 0, 0, 0, TimeSpan.Zero));

        var held = CreateReplay(saveHeldSourceInRun ? "generated-held-by-claim" : heldRevision.RevisionId,
            saveHeldSourceInRun ? heldSource : null);
        var wiki = CreateReplay("generated-wiki-control", "NASDAQ-WIKI / " + WikiGoogResearchIntake.Version);
        using var connection = new SqliteConnection(new SqliteConnectionStringBuilder
        { DataSource = fixture.Market.DatabasePath, Pooling = false }.ToString());
        connection.Open();
        Assert.True(FinanceBacktestPersistence.PersistBacktest(connection, held));
        Assert.True(FinanceBacktestPersistence.PersistBacktest(connection, wiki));

        var directHeld = Analyze(held.RunId);
        var directWiki = Analyze(wiki.RunId);
        var catalog = Analyze();
        Assert.Empty(directHeld.Runs);
        Assert.Equal(wiki.RunId, Assert.Single(directWiki.Runs).RunId);
        Assert.Single(directWiki.Runs[0].Regimes);
        Assert.Equal(wiki.RunId, Assert.Single(catalog.Runs).RunId);

        Assert.Contains(market.BacktestCatalog().Runs, x => x.RunId == held.RunId);
        var retained = Assert.IsType<BacktestResult>(market.BacktestResult(held.RunId));
        Assert.Equal(held.Checksum, retained.Checksum);
        Assert.Equal(held.Configuration.ResearchDatasetLineage?.SourceClaim, retained.Configuration.ResearchDatasetLineage?.SourceClaim);
        Assert.Equal(wiki.Checksum, market.BacktestResult(wiki.RunId)?.Checksum);

        FinanceRegimeAnalysis Analyze(string? runId = null) =>
            macro.Analyze(market, MacroEvidenceClass.PointInTimeCausal, runId,
                GovInfoMacroArchive.Provider, pack);
    }

    private static BacktestResult CreateReplay(string revision, string? source)
    {
        var from = new DateOnly(2015, 12, 14);
        var to = from.AddDays(1);
        var instrument = new InstrumentId("fixture:generated");
        var strategy = new BuyAndHoldResearchStrategy();
        var lineage = source is null ? null : new ResearchDatasetLineage(
            revision, "generated-fixture-candidate", "generated", "generated", source, "generated",
            "fixture-only", DatasetEvidenceResult.Unknown, ResearchDatasetPurpose.BoundedHistoricalBacktest,
            ResearchEligibilityState.EligibleWithLimitations, []);
        var configuration = new BacktestRunConfiguration(
            [revision], "generated-fixture-feature", strategy.Identity, strategy.Parameters,
            DeterministicBacktestEngine.SimulationModel, BacktestCostModel.Zero, 100_000m, [instrument.Value], from, to,
            DeterministicBacktestEngine.SizingPolicy, 0, FillModel: BacktestFillModel.NextSessionOpen, ResearchDatasetLineage: lineage);
        return DeterministicBacktestEngine.Run(configuration, strategy,
            [new(instrument, revision, from, 100, 101, new DateTimeOffset(2015, 12, 14, 21, 0, 0, TimeSpan.Zero)),
             new(instrument, revision, to, 101, 102, new DateTimeOffset(2015, 12, 15, 21, 0, 0, TimeSpan.Zero))], []);
    }
}
