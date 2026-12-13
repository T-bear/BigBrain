using System.Security.Cryptography;
using BigBrain.Modules.Finance;

namespace BigBrain.Api.Finance;

internal sealed partial class FinanceDatasetIntakeStore
{
    // Uses the same research persistence and purpose policy as other historical intake.
    // The full WIKI source and the Google Finance source are never copied here.
    internal FinanceResearchDatasetItem StoreWikiGoogResearch(WikiGoogResearchReceipt receipt)
    {
        var successor = receipt.Request.InstrumentId == WikiGoogResearchIntake.SuccessorInstrument;
        var version = successor ? WikiGoogResearchIntake.SuccessorVersion : WikiGoogResearchIntake.Version;
        using var scienceLease = FinanceScientificLease.Enter(ConnectionString);
        var bytes = receipt.Artifact.ToArray();
        var id = receipt.Request.DestinationRevision.Id.Value;
        if (Convert.ToHexStringLower(SHA256.HashData(bytes)) != receipt.ArtifactSha256 ||
            id != "wiki-goog-research-" + receipt.ArtifactSha256 || receipt.Rows.IsEmpty ||
            receipt.Normalized.Journal.Outcome != AcquisitionOutcome.Accepted ||
            receipt.Rows.Any(x => successor
                ? x.Date < WikiGoogResearchIntake.FirstSuccessorSession || x.Date > WikiGoogResearchIntake.SourceEnd
                : x.Date < WikiGoogResearchIntake.Listed || x.Date >= WikiGoogResearchIntake.Successor))
            throw new InvalidDataException("WIKI GOOG sealed receipt rejected.");
        var existing = ResearchCatalog().Datasets.SingleOrDefault(x => x.RevisionId == id);
        if (existing is not null)
        {
            if (existing.ArtifactSha256 != receipt.ArtifactSha256) throw new InvalidDataException("WIKI GOOG immutable identity conflict.");
            return existing;
        }
        var candidate = new ExternalDatasetCandidate(id, "NASDAQ-WIKI", "https://github.com/kmfranz/trading_pairs", "Retained WIKI artifact",
            "wiki-goog-research-receipt.json", new(DatasetLicenseClass.PublicDomain, "Public domain",
                "https://docs.data.nasdaq.com/v1.0/docs/in-depth-usage", new(2026, 12, 12),
                "Retained first-party Nasdaq WIKI public-domain evidence; owner-supplied Work artifact verification.",
                DatasetEvidenceResult.Pass, true, "Nasdaq Data Link WIKI EOD"),
            (successor ? "Bounded Alphabet Class C subset; source SHA-256 " : "Qualified pre-successor GOOG Class C subset; source SHA-256 ") + receipt.SourceSha256,
            DatasetPriceBasis.Raw, DatasetSurvivorshipBias.SurvivorshipUnknown,
            OwnerRightsDecision: DatasetOwnerRightsDecision.ApprovedByOwner, OwnerRightsEvidence: WikiGoogResearchIntake.OwnerEvidence,
            OwnerDeclaredPriceBasis: "Raw", CanonicalProduct: "PRICES");
        Discover(candidate, receipt.IsFixture ? "deterministic-fixture" : "retained-artifact-qualified-subset");
        _quarantine.EnsureDownloadSpace(bytes.Length);
        var path = _quarantine.PrepareDownloadPath(id, candidate.OriginalFilename);
        if (File.Exists(path))
        {
            if (ArtifactHashFromFile(path) != receipt.ArtifactSha256) throw new InvalidDataException("WIKI GOOG receipt conflict.");
        }
        else
        {
            using var file = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None);
            file.Write(bytes); file.Flush(true);
        }
        EnsureArtifactRecorded(id, path);
        var dates = receipt.Rows.Select(x => x.Date).ToHashSet();
        var missing = 0;
        for (var day = receipt.Request.FromDate; day <= receipt.Request.ToDate; day = day.AddDays(1))
            if (UsMarketCalendar.IsSession(day) && !dates.Contains(day)) missing++;
        var limitations = new List<string>
        {
            "HistoricalSimulationNotProspectiveOrPointInTime", "RawPricesNoTotalReturn",
            "ZeroSourceActionsNotCompleteCorporateActionEvidence", "PreListingRowsExcluded:5",
            "SuccessorCutoffExclusive:2015-10-02", "SuccessorIdentityUnresolvedLaterRowsNotRetained",
            "NoGoogleFinanceEquivalenceOrSourceStitching", "NoLaterSplitAdjustment",
            "FixedSecuritySelectionNotPointInTimeUniverse", "NoAdaptiveLearningOrExecutionAuthority",
            "RetrospectiveEndOfSourceDayClockNotOriginalPublicationTime",
            "SourceArtifactSha256:" + receipt.SourceSha256
        };
        if (successor)
        {
            limitations.Remove("SuccessorCutoffExclusive:2015-10-02");
            limitations.Remove("SuccessorIdentityUnresolvedLaterRowsNotRetained");
            limitations.Add("AlphabetClassCOnly:02079K107:2015-10-05:2016-12-19");
            limitations.Add("October2TransitionAndClassAExcluded");
        }
        if (missing > 0) limitations.Add("MissingSessionsNotFilled");
        if (receipt.IsFixture) limitations.Add("DeterministicFixtureNotAcquiredMarketEvidence");
        var eligibility = ResearchDatasetEligibilityPolicyV1.Evaluate(new(ResearchDatasetClass.DailyOhlcv,
            DatasetOwnerRightsDecision.ApprovedByOwner, WikiGoogResearchIntake.OwnerEvidence,
            DatasetEvidenceResult.Pass, DatasetEvidenceResult.Pass, DatasetEvidenceResult.Pass,
            DatasetEvidenceResult.Pass, DatasetEvidenceResult.Unknown, limitations));
        eligibility = eligibility with
        {
            Capabilities = eligibility.Capabilities.Select(x => x.Purpose is ResearchDatasetPurpose.ExploratoryStatistics or ResearchDatasetPurpose.BoundedHistoricalBacktest
                ? x : new ResearchCapabilityDecision(x.Purpose, ResearchEligibilityState.Ineligible, [successor ? "scope.wikiGoogPriceOnlySuccessor" : "scope.wikiGoogPriceOnlyPreSuccessor"])).ToArray()
        };
        var rows = receipt.Rows.Select(x => new ResearchObservation(x.Date, x.Open, x.High, x.Low, x.Close, x.Volume, x.SourceRow)).ToList();
        var dataset = new ParsedResearchDataset(id, version, "GOOG", "NASDAQ-WIKI / " + version,
            "Equity", "GOOG", "XNAS", ResearchDatasetClass.DailyOhlcv, receipt.ArtifactSha256, "", receipt.ArtifactSha256,
            rows, rows.Count, 0, 0, 0, 0, 0, 0, 0, 0, missing, 0, 0, DatasetEvidenceResult.Pass,
            DatasetOwnerRightsDecision.ApprovedByOwner, DatasetEvidenceResult.Pass, "Raw", eligibility, limitations);
        PersistResearchDatasets(candidate, new("", [dataset]), "", wiki: receipt);
        return ResearchCatalog().Datasets.Single(x => x.RevisionId == id);
    }
}
