using System.Globalization;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

internal sealed partial class FinanceDatasetIntakeStore
{
    // Reuses the bounded research tables and eligibility policy. No canonical market/observation write.
    internal FinanceResearchDatasetItem StoreAlpacaHistoricalResearch(AlpacaHistoricalResearchReceipt receipt)
    {
        var scope = AlpacaHistoricalResearchScope.ForMapping(receipt.Mapping);
        var bytes = receipt.Artifact.ToArray();
        if (AlpacaHistoricalResearchIntake.Hash(bytes) != receipt.ArtifactSha256 || receipt.Rows.IsEmpty ||
            receipt.Request.ProviderDataset != scope.Dataset ||
            receipt.Normalized.Journal.Outcome != AcquisitionOutcome.Accepted)
            throw new InvalidDataException("Historical Alpaca sealed receipt rejected.");
        var id = receipt.Request.DestinationRevision.Id.Value;
        var existing = ResearchCatalog().Datasets.SingleOrDefault(x => x.RevisionId == id);
        if (existing is not null)
        {
            if (existing.ArtifactSha256 != receipt.ArtifactSha256) throw new InvalidDataException("Historical Alpaca immutable identity conflict.");
            return existing;
        }
        var candidate = new ExternalDatasetCandidate(id, "Alpaca", "https://data.alpaca.markets/v2/stocks/" + receipt.Mapping.ProviderReference + "/bars",
            "Alpaca", "historical-receipt.json",
            new(DatasetLicenseClass.CompatibleOther, "Private personal Basic SIP; restricted, not public domain",
                scope.OwnerEvidence, scope.ReviewedOn,
                "Owner-supplied Work inspection: private support 2026-09-06 historical SIP same as IEX; 2026-09-09 private processing and retention. Nasdaq conditions apply.",
                DatasetEvidenceResult.Pass, true, "Alpaca / underlying exchanges; no redistribution or commercial use"),
            "Provider REST history; exact asof 2026-12-03; raw; historical retrieval, not prospective evidence",
            DatasetPriceBasis.Raw, DatasetSurvivorshipBias.CurrentConstituentsOnly,
            OwnerRightsDecision: DatasetOwnerRightsDecision.ApprovedByOwner,
            OwnerRightsEvidence: scope.OwnerEvidence, OwnerDeclaredPriceBasis: "Raw",
            CanonicalProduct: scope.Product);
        Discover(candidate, receipt.IsFixture ? "deterministic-transport-fixture" : "explicit-one-off-provider-rest");
        _quarantine.EnsureDownloadSpace(bytes.Length);
        var path = _quarantine.PrepareDownloadPath(id, candidate.OriginalFilename);
        if (File.Exists(path))
        {
            if (AlpacaHistoricalResearchIntake.Hash(File.ReadAllBytes(path)) != receipt.ArtifactSha256)
                throw new InvalidDataException("Historical Alpaca quarantine artifact conflict.");
        }
        else
        {
            using var file = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None);
            file.Write(bytes); file.Flush(true);
        }
        EnsureArtifactRecorded(id, path);
        using (var db = new SqliteConnection(ConnectionString))
        {
            db.Open();
            Exec(db, "UPDATE dataset_candidates SET mime_type='application/json',compression='none',external_requests=$requests,downloaded_utc=$at WHERE candidate_id=$id",
                ("$requests", receipt.IsFixture ? 0 : receipt.RequestCount), ("$at", receipt.Request.AcquiredAtUtc.ToString("O")), ("$id", id));
        }
        var missing = 0;
        var dates = receipt.Rows.Select(x => x.Date).ToHashSet();
        for (var day = receipt.Request.FromDate; day <= receipt.Request.ToDate; day = day.AddDays(1))
            if (scope.IsSession(day) && !dates.Contains(day)) missing++;
        var limitations = new List<string>
        {
            "HistoricalRetrievalNotProspectiveOrPointInTime", "RawPricesNoCorporateActionsOrTotalReturn",
            "PrivatePersonalResearchOnlyNoRedistribution", "NasdaqConditionsApply", "RestrictedProviderTaggedRetention",
            scope.Type == InstrumentType.Etf ? "FixedEtfSelectionNotPointInTimeUniverse" : "FixedEquitySelectionNotPointInTimeUniverse",
            "ExactAsOf2026-12-03", "NoExecutionEligibility",
            "CalendarUsEquitiesNyV1ExceptionalClosureCompletenessLimited"
        };
        if (scope.Type == InstrumentType.Equity)
            limitations.AddRange(["IncompleteCorporateActionsIncludingSplitsAndSpinoffs",
                "ExploratoryRawPriceVolumeQualityOnly", "NoReturnDependentResearch", "NoAdaptiveLedgerAdmission"]);
        if (scope.IsIndexProxy)
            limitations.AddRange(["FundProxyNotExactIndexLevelsOrReturns", "UnadjustedSplitsAndDistributions",
                "ExploratoryRawPriceVolumeReferenceOnly", "NoReturnDependentResearch", "NoAdaptiveLedgerAdmission"]);
        if (scope.IsAlphabetClassC)
            limitations.AddRange(["AlphabetClassCSeparateFromWiki", "Alphabet20For1Split2022-07-18NoPriceRepair"]);
        if (scope.IsIndexProxy && receipt.Mapping.ProviderReference == "ONEQ")
            limitations.Add("ONEQ10For1Split2021-04-08NoPriceRepair");
        if (missing > 0) limitations.Add("MissingSessionsNotFilled");
        if (receipt.IsFixture) limitations.Add("DeterministicFixtureNotAcquiredMarketEvidence");
        var eligibility = ResearchDatasetEligibilityPolicyV1.Evaluate(new(ResearchDatasetClass.DailyOhlcv,
            DatasetOwnerRightsDecision.ApprovedByOwner, scope.OwnerEvidence,
            DatasetEvidenceResult.Pass, DatasetEvidenceResult.Pass, DatasetEvidenceResult.Pass,
            DatasetEvidenceResult.Pass, DatasetEvidenceResult.Unknown, limitations));
        eligibility = scope.RestrictEligibility(eligibility);
        var rows = receipt.Rows.Select((r, i) => new ResearchObservation(r.Date, r.Open, r.High, r.Low, r.Close, r.Volume, i + 1)).ToList();
        var dataset = new ParsedResearchDataset(id, receipt.Request.DestinationRevision.DatasetId.Value,
            receipt.Mapping.ProviderReference, "Alpaca / " + scope.Product, scope.Type == InstrumentType.Etf ? "ETF" : "Equity",
            receipt.Mapping.ProviderReference, receipt.Mapping.Mic, ResearchDatasetClass.DailyOhlcv,
            receipt.ArtifactSha256, "", receipt.ArtifactSha256, rows, rows.Count, 0, 0, 0, 0, 0, 0, 0, 0, missing, 0, 0,
            DatasetEvidenceResult.Pass, DatasetOwnerRightsDecision.ApprovedByOwner, DatasetEvidenceResult.Pass, "Raw", eligibility, limitations);
        PersistResearchDatasets(candidate, new("", [dataset]), "", receipt);
        return ResearchCatalog().Datasets.Single(x => x.RevisionId == id);
    }
}
