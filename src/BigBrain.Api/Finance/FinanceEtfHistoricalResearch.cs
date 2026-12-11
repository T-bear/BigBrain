using System.Collections.Immutable;
using System.Globalization;
using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

internal sealed record FinanceEtfRevision(string Symbol, string RevisionId);

internal sealed record FinanceEtfRevisionSet(ImmutableArray<FinanceEtfRevision> Items, bool IsFixture = false)
{
    private static readonly string[] Symbols = ["SPY", "QQQ", "IWM"];
    internal static readonly FinanceEtfRevisionSet Production = new([
        new("SPY", "alpaca-sip-history-e03ea45598e18c12e8c972129961e6b3e321229f8a8cc158c6c1629d5759f46c"),
        new("QQQ", "alpaca-sip-history-a0c089a77f79e88744f3db233089d7b3bb6130e16dbb055706ebf5eb56d3b33f"),
        new("IWM", "alpaca-sip-history-db4f6dec31b284eb44676a195dcd358c0821280c931f04e83034158dc4dc426d")]);
    internal string Checksum => LearningIdentity.Hash(new[] { EtfHistoricalReplayCalendar.Contract }
        .Concat(Items.Select(x => x.Symbol + ":" + x.RevisionId)));
    internal void Validate()
    {
        if (!Items.Select(x => x.Symbol).SequenceEqual(Symbols) ||
            Items.Any(x => x.RevisionId.Length != 83 || !x.RevisionId.StartsWith("alpaca-sip-history-", StringComparison.Ordinal) ||
                x.RevisionId[19..].Any(c => !char.IsAsciiHexDigitLower(c))) ||
            (!IsFixture && !Items.SequenceEqual(Production.Items)))
            throw new InvalidDataException("Only the pinned ETF revision set is admitted.");
    }
}

public sealed record FinanceEtfResearchOptions
{
    public bool Enabled { get; set; }
    public DateTimeOffset AsOfUtc { get; set; }
    public string RevisionSetChecksum { get; set; } = "";
    // Test-only injection is internal and cannot be bound from configuration. Fixture artifacts stay labelled.
    internal FinanceEtfRevisionSet Revisions { get; init; } = FinanceEtfRevisionSet.Production;
    internal const string Version = "alpaca-etf-model-free-scheduler-v1";
    internal string OpportunityId => Version + ":" + RevisionSetChecksum;
    internal void Validate()
    {
        if (!Enabled) return;
        Revisions.Validate();
        if (AsOfUtc == default || AsOfUtc.Offset != TimeSpan.Zero || RevisionSetChecksum != Revisions.Checksum)
            throw new InvalidOperationException("ETF scheduling requires explicit UTC as-of and the fixed revision-set checksum.");
    }
}

internal sealed record FinanceEtfSource(FinanceResearchDatasetItem Dataset, ImmutableArray<AlpacaHistoricalRow> Rows,
    DateTimeOffset AcquiredAtUtc, string SourceUrl, string Provenance);

internal sealed partial class EodhdMarketMemory
{
    private static readonly JsonSerializerOptions EtfJson = new(JsonSerializerDefaults.Web);
    private static readonly string[] EtfSourceLimitations = ["HistoricalRetrievalNotProspectiveOrPointInTime",
        "RawPricesNoCorporateActionsOrTotalReturn", "PrivatePersonalResearchOnlyNoRedistribution",
        "RestrictedProviderTaggedRetention", "NoExecutionEligibility", "NasdaqConditionsApply",
        "FixedEtfSelectionNotPointInTimeUniverse", "ExactAsOf2026-12-03",
        "CalendarUsEquitiesNyV1ExceptionalClosureCompletenessLimited", "MissingSessionsNotFilled"];
    private static readonly string[] EtfReplayLimitations = [
        "historical.priceOnlyRetrospectiveReplay", "historical.priorExposureUnknown",
        "historical.noHoldoutOrRobustnessClaim", "historical.noLearningAdmission", "historical.notProspective",
        "historical.noCashActionInferenceOrTotalReturn", "historical.featuresRecomputedFromPinnedSource",
        "calendar.documentedClosure2025-01-09NoGapFill", "PrivatePersonalResearchOnlyNoRedistribution"
    ];

    internal ImmutableArray<BacktestResult> BuildBoundedEtfResearch(FinanceEtfResearchOptions options,
        FinanceDatasetOptions datasets, CancellationToken token)
    {
        options.Validate();
        using var lease = FinanceScientificLease.Enter(ConnectionString);
        using var c = new SqliteConnection(ConnectionString); c.Open();
        FinanceEtfSource[] sources;
        using (var snapshot = c.BeginTransaction(deferred: true))
        {
            // Validate every member before deriving or persisting any result. Only these research rows are read.
            sources = options.Revisions.Items.Select(pin => ReadEtfSource(c, datasets, pin, options)).ToArray();
        }
        var results = ImmutableArray.CreateBuilder<BacktestResult>();
        foreach (var source in sources)
        {
            token.ThrowIfCancellationRequested();
            var item = source.Dataset;
            var instrument = new InstrumentId("US:" + item.VenueClaim + ":" + item.Symbol);
            static DateTimeOffset Simulated(DateOnly day) => new(day.ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero);
            var build = DeterministicDailyFeatureEngine.Build(source.Rows.Select(row => new DailyFeatureObservation(
                instrument, row.Date, row.Open, row.High, row.Low, row.Close, row.Volume, Simulated(row.Date), new(item.RevisionId))));
            var feature = "feature-" + build.DeterministicChecksum[7..23];
            var bars = source.Rows.Select(row => new BacktestMarketBar(instrument, item.RevisionId,
                row.Date, row.Open, row.Close, Simulated(row.Date), row.Volume)).ToArray();
            var values = build.Values.Select(value => new BacktestFeatureValue(instrument, value.SessionDate,
                value.DefinitionId, value.Value, value.KnowledgeTimeUtc, feature)).ToArray();
            var limitations = item.Limitations.Concat(EtfReplayLimitations).Distinct(StringComparer.Ordinal).ToImmutableArray();
            var lineage = new BoundedHistoricalBacktestLineage(EtfHistoricalReplayCalendar.Contract,
                item.CandidateId, item.RevisionId, "Alpaca", AlpacaHistoricalResearchIntake.Product,
                source.SourceUrl, source.Provenance, "sha256:" + item.ArtifactSha256, options.RevisionSetChecksum,
                options.AsOfUtc, source.AcquiredAtUtc, source.AcquiredAtUtc, instrument.Value, item.Symbol,
                item.VenueClaim, AlpacaHistoricalResearchScope.Etf.PolicyId, AlpacaHistoricalResearchIntake.Earliest,
                AlpacaHistoricalResearchIntake.Latest, 2414, 2414, "retrospective-end-of-source-day-v1",
                build.FeatureSetId, build.FeatureSetFingerprint, build.EngineVersion, build.DeterministicChecksum, limitations);
            var research = new ResearchDatasetLineage(item.RevisionId, item.CandidateId, item.ArtifactSha256,
                item.DatasetFingerprint, item.SourceClaim, item.SheetName, item.OwnerDecisionEvidence,
                DatasetEvidenceResult.Pass, ResearchDatasetPurpose.BoundedHistoricalBacktest,
                ResearchEligibilityState.EligibleWithLimitations, limitations);
            var benchmark = Run(new BuyAndHoldResearchStrategy(), null);
            results.Add(benchmark);
            results.Add(Run(new MomentumResearchStrategy(20), benchmark.Metrics.NetReturn));

            BacktestResult Run(IResearchBacktestStrategy strategy, decimal? benchmarkReturn) => DeterministicBacktestEngine.Run(
                new BacktestRunConfiguration([item.RevisionId], feature, strategy.Identity, strategy.Parameters,
                    DeterministicBacktestEngine.SimulationModel, BacktestCostModel.Conservative, 100_000m, [instrument.Value],
                    AlpacaHistoricalResearchIntake.Earliest, AlpacaHistoricalResearchIntake.Latest,
                    DeterministicBacktestEngine.SizingPolicy, 0, lineage.Contract, BacktestFillModel.NextSessionOpen, research)
                { HistoricalLineage = lineage, SessionCalendar = EtfHistoricalReplayCalendar.Version }, strategy, bars, values, benchmarkReturn);
        }
        foreach (var result in results)
        {
            token.ThrowIfCancellationRequested();
            FinanceBacktestPersistence.PersistBacktest(c, result);
        }
        return results.ToImmutable();
    }

    private static FinanceEtfSource ReadEtfSource(SqliteConnection c, FinanceDatasetOptions datasets,
        FinanceEtfRevision pin, FinanceEtfResearchOptions options)
    {
        var item = FinanceDatasetIntakeStore.ReadResearchDatasets(c, pin.RevisionId).SingleOrDefault()
            ?? throw new InvalidDataException("Pinned ETF research revision missing.");
        var (_, mapping) = FinanceAlpacaHistoricalResearchCommand.Identity(pin.Symbol);
        var hash = pin.RevisionId[19..];
        var scope = AlpacaHistoricalResearchScope.Etf;
        if (item.CandidateId != pin.RevisionId || item.DatasetId != scope.Product + ":" + mapping.InstrumentId.Value ||
            item.ArtifactSha256 != hash || item.DatasetFingerprint != hash || item.WorkbookSha256 != "" ||
            item.Symbol != pin.Symbol || item.SheetName != pin.Symbol || item.VenueClaim != mapping.Mic || item.InstrumentType != "ETF" ||
            item.SourceClaim != "Alpaca / " + scope.Product || item.SchemaClass != "DailyOhlcv" || item.CanonicalPromoted ||
            item.OwnerRightsDecision != "ApprovedByOwner" || item.OwnerDecisionEvidence != scope.OwnerEvidence || item.ExternalRights != "Pass" ||
            item.TechnicalQuality != "Pass" || item.PriceBasisClaim != "Raw" || item.PriceBasisEvidence != "PROVIDER_REQUEST_ADJUSTMENT_RAW" ||
            item.CorporateActionEvidence != "UNKNOWN" || item.HistoricalIdentityEvidence != mapping.Evidence.Value ||
            item.ObservationCount != 2414 || item.CoverageFrom != "2016-01-04" || item.CoverageTo != "2025-08-08" || item.MissingSessions != 1 ||
            new[] { item.DuplicateKeys, item.ConflictingKeys, item.MissingValues, item.InvalidDates, item.NonPositivePrices,
                item.InconsistentOhlc, item.InvalidVolume, item.OutOfOrderRows }.Any(x => x != 0) ||
            item.Capabilities.Count(x => x.Purpose == ResearchDatasetPurpose.BoundedHistoricalBacktest) != 1 ||
            item.Capabilities.Count(x => x.Purpose == ResearchDatasetPurpose.BoundedHistoricalBacktest &&
                x.State == ResearchEligibilityState.EligibleWithLimitations) != 1 ||
            !EtfSourceLimitations.All(item.Limitations.Contains) ||
            item.Limitations.Contains("DeterministicFixtureNotAcquiredMarketEvidence") != options.Revisions.IsFixture)
            throw new InvalidDataException("Pinned ETF research scope, rights or eligibility mismatch.");
        var eligibility = ResearchDatasetEligibilityPolicyV1.Evaluate(new(ResearchDatasetClass.DailyOhlcv,
            DatasetOwnerRightsDecision.ApprovedByOwner, scope.OwnerEvidence, DatasetEvidenceResult.Pass,
            DatasetEvidenceResult.Pass, DatasetEvidenceResult.Pass, DatasetEvidenceResult.Pass, DatasetEvidenceResult.Unknown, item.Limitations));
        if (eligibility.For(ResearchDatasetPurpose.BoundedHistoricalBacktest).State != ResearchEligibilityState.EligibleWithLimitations)
            throw new InvalidDataException("ETF purpose is ineligible.");

        using var metadata = c.CreateCommand();
        metadata.CommandText = """
            SELECT source,source_url,provenance,artifact_sha256,artifact_bytes,filename,manifest_json,updated_utc,
                   canonical_revision_id,cleanup_state,provenance_result,state,
                   (SELECT created_utc FROM research_dataset_revisions WHERE revision_id=$id),
                   license_class,license_evidence_url,license_retrieved_on
            FROM dataset_candidates WHERE candidate_id=$id
            """;
        metadata.Parameters.AddWithValue("$id", pin.RevisionId);
        using var r = metadata.ExecuteReader();
        if (!r.Read() || r.GetString(0) != "Alpaca" || r.GetString(3) != "sha256:" + hash || r.GetString(5) != "historical-receipt.json" ||
            !r.IsDBNull(8) || r.GetString(9) != "Retained" || r.GetString(10) != "Pass" || r.GetString(11) != "ManualReviewRequired" ||
            r.GetString(13) != "CompatibleOther" || r.GetString(14) != scope.OwnerEvidence ||
            r.GetString(15) != scope.ReviewedOn.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture))
            throw new InvalidDataException("ETF candidate provenance rejected.");
        var url = r.GetString(1); var provenance = r.GetString(2); var bytes = r.GetInt64(4);
        var updated = Utc(r.GetString(7)); var created = Utc(r.GetString(12));
        using var manifest = JsonDocument.Parse(r.GetString(6));
        r.Close();
        if (updated > options.AsOfUtc || created > options.AsOfUtc || string.IsNullOrWhiteSpace(provenance) ||
            url != "https://data.alpaca.markets/v2/stocks/" + pin.Symbol + "/bars")
            throw new InvalidDataException("ETF provenance is unavailable at as-of.");
        // Fixed filename and validated hash-only candidate; never a caller-provided payload path.
        var path = Path.Combine(datasets.QuarantineDirectory, pin.RevisionId, "artifact", "historical-receipt.json");
        using var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
        if (bytes is <= 0 or > 24_000_000 || file.Length != bytes)
            throw new InvalidDataException("ETF receipt size rejected.");
        var artifact = new byte[(int)bytes]; file.ReadExactly(artifact);
        if (AlpacaHistoricalResearchIntake.Hash(artifact) != hash)
            throw new InvalidDataException("ETF receipt artifact hash mismatch.");
        using var document = JsonDocument.Parse(artifact);
        var root = document.RootElement;
        var acquired = Utc(root.GetProperty("RetrievedAtUtc").GetString()!);
        var started = Utc(root.GetProperty("StartedAtUtc").GetString()!);
        var policy = FinanceAlpacaHistoricalResearchCommand.Policy(pin.Symbol);
        if (root.GetProperty("Provider").GetString() != "Alpaca" || root.GetProperty("Product").GetString() != scope.Product ||
            root.GetProperty("Version").GetString() != scope.Version || root.GetProperty("OwnerEvidence").GetString() != scope.OwnerEvidence ||
            root.GetProperty("Origin").GetString() != (options.Revisions.IsFixture ? "DeterministicFixture" : "AcquiredProviderHistory") ||
            root.GetProperty("From").GetString() != item.CoverageFrom || root.GetProperty("To").GetString() != item.CoverageTo ||
            !JsonElement.DeepEquals(root.GetProperty("Mapping"), JsonSerializer.SerializeToElement(mapping)) ||
            !JsonElement.DeepEquals(root.GetProperty("Policy"), JsonSerializer.SerializeToElement(policy)) ||
            acquired > options.AsOfUtc || started < scope.AuthorizedAtUtc || acquired < started || created != acquired)
            throw new InvalidDataException("ETF immutable receipt scope rejected.");
        var revision = new DatasetRevision(new(pin.RevisionId), new(item.DatasetId), null, AlpacaHistoricalResearchIntake.Provider,
            scope.Dataset, new(scope.Version), new("alpaca-bars-v2"), new("sha256:" + hash), acquired, acquired, DatasetRevisionStatus.Quarantined);
        var request = new HistoricalDataAcquisitionRequest(new(pin.RevisionId), AcquisitionSourceKind.ExternalProvider,
            AlpacaHistoricalResearchIntake.Provider, scope.Dataset, mapping.InstrumentId, pin.Symbol, mapping.Mic,
            scope.Earliest, scope.Latest, MarketDataInterval.Daily, PriceAdjustment.Raw, acquired, "America/New_York", policy.Reference, revision);
        var receipt = manifest.RootElement.GetProperty("historicalReceipt");
        if (manifest.RootElement.GetProperty("researchPolicy").GetString() != ResearchDatasetEligibilityPolicyV1.Id ||
            receipt.GetProperty("artifactSha256").GetString() != hash || receipt.GetProperty("isFixture").GetBoolean() != options.Revisions.IsFixture ||
            !JsonElement.DeepEquals(receipt.GetProperty("request"), JsonSerializer.SerializeToElement(request, EtfJson)) ||
            !JsonElement.DeepEquals(receipt.GetProperty("mapping"), JsonSerializer.SerializeToElement(mapping, EtfJson)))
            throw new InvalidDataException("ETF research receipt binding rejected.");
        var journal = receipt.GetProperty("journal");
        if (journal.GetProperty("outcome").GetInt32() != (int)AcquisitionOutcome.Accepted ||
            journal.GetProperty("requestId").GetProperty("value").GetString() != pin.RevisionId ||
            journal.GetProperty("resultingRevisionId").GetProperty("value").GetString() != pin.RevisionId ||
            journal.GetProperty("acceptedObservationCount").GetInt32() != 2414 ||
            journal.GetProperty("rejectedObservationCount").GetInt32() != 0 || journal.GetProperty("duplicateObservationCount").GetInt32() != 0 ||
            journal.GetProperty("qualityFindings").GetArrayLength() != 0)
            throw new InvalidDataException("ETF normalization journal rejected.");
        var rows = ReadEtfReceiptRows(root, pin.Symbol, started, acquired);
        if (receipt.GetProperty("requestCount").GetInt32() != root.GetProperty("Pages").GetArrayLength())
            throw new InvalidDataException("ETF receipt page count mismatch.");
        using var command = c.CreateCommand();
        command.CommandText = "SELECT session_date,open,high,low,close,volume,source_row FROM research_dataset_observations WHERE revision_id=$id ORDER BY session_date";
        command.Parameters.AddWithValue("$id", pin.RevisionId);
        using var observed = command.ExecuteReader(); var index = 0;
        while (observed.Read())
        {
            if (index >= rows.Length) throw new InvalidDataException("Unexpected ETF observed row.");
            var row = rows[index++];
            if (observed.GetString(0) != row.Date.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture) ||
                Decimal(1) != row.Open || Decimal(2) != row.High || Decimal(3) != row.Low || Decimal(4) != row.Close ||
                observed.IsDBNull(5) || observed.GetInt64(5) != row.Volume || observed.GetInt32(6) != index)
                throw new InvalidDataException("ETF observation differs from its immutable source receipt.");
        }
        if (index != rows.Length) throw new InvalidDataException("Missing ETF observed rows.");
        return new(item, rows, acquired, url, provenance);
        decimal Decimal(int ordinal) => decimal.Parse(observed.GetString(ordinal), CultureInfo.InvariantCulture);
    }

    private static ImmutableArray<AlpacaHistoricalRow> ReadEtfReceiptRows(JsonElement artifact, string symbol,
        DateTimeOffset started, DateTimeOffset acquired)
    {
        var rows = ImmutableArray.CreateBuilder<AlpacaHistoricalRow>();
        var pages = artifact.GetProperty("Pages");
        if (pages.GetArrayLength() is < 1 or > AlpacaHistoricalResearchIntake.MaximumPages)
            throw new InvalidDataException("ETF receipt pagination rejected.");
        string? cursor = null; var previous = started; var seen = new HashSet<string>(StringComparer.Ordinal);
        var ny = TimeZoneInfo.FindSystemTimeZoneById("America/New_York");
        foreach (var element in pages.EnumerateArray())
        {
            var page = element.Deserialize<AlpacaHistoricalPage>() ?? throw new InvalidDataException("Missing ETF page.");
            var payload = Convert.FromBase64String(page.PayloadBase64);
            var expectedUrl = "https://data.alpaca.markets/v2/stocks/" + symbol +
                "/bars?timeframe=1Day&feed=sip&adjustment=raw&asof=2026-12-03&sort=asc&limit=10000&start=2016-01-04T00%3A00%3A00Z&end=2025-08-11T00%3A00%3A00Z" +
                (cursor is null ? "" : "&page_token=" + Uri.EscapeDataString(cursor));
            if (payload.Length > AlpacaHistoricalResearchIntake.MaximumPageBytes || AlpacaHistoricalResearchIntake.Hash(payload) != page.Sha256 ||
                page.Url != expectedUrl || page.RequestCursor != cursor || page.ReceivedAtUtc.Offset != TimeSpan.Zero ||
                page.ReceivedAtUtc < previous || page.ReceivedAtUtc > acquired ||
                page.NextCursor is { } next && (next.Length is < 1 or > 2048 || next.Any(char.IsControl) || !seen.Add(next)))
                throw new InvalidDataException("ETF source page binding rejected.");
            using var json = JsonDocument.Parse(payload); var root = json.RootElement;
            if (root.GetProperty("symbol").GetString() != symbol || root.GetProperty("next_page_token").GetString() != page.NextCursor)
                throw new InvalidDataException("ETF source page scope rejected.");
            foreach (var bar in root.GetProperty("bars").EnumerateArray())
            {
                var stamp = bar.GetProperty("t").GetDateTimeOffset();
                var local = TimeZoneInfo.ConvertTime(stamp, ny); var day = DateOnly.FromDateTime(local.DateTime);
                var row = new AlpacaHistoricalRow(day, stamp, bar.GetProperty("o").GetDecimal(), bar.GetProperty("h").GetDecimal(),
                    bar.GetProperty("l").GetDecimal(), bar.GetProperty("c").GetDecimal(), bar.GetProperty("v").GetInt64());
                if (stamp.Offset != TimeSpan.Zero || local.TimeOfDay != TimeSpan.Zero || rows.Count >= 2414 ||
                    row.Open <= 0 || row.Close <= 0 || row.Low <= 0 || row.High < Math.Max(row.Open, row.Close) ||
                    row.Low > Math.Min(row.Open, row.Close) || row.Volume < 0)
                    throw new InvalidDataException("ETF raw source row rejected.");
                rows.Add(row);
            }
            cursor = page.NextCursor; previous = page.ReceivedAtUtc;
            if (cursor is null && element.GetRawText() != pages[pages.GetArrayLength() - 1].GetRawText())
                throw new InvalidDataException("ETF pagination continued after terminal page.");
        }
        var expected = new List<DateOnly>();
        for (var day = AlpacaHistoricalResearchIntake.Earliest; day <= AlpacaHistoricalResearchIntake.Latest; day = day.AddDays(1))
            if (EtfHistoricalReplayCalendar.IsSession(day)) expected.Add(day);
        if (cursor is not null || rows.Count != 2414 || !rows.Select(x => x.Date).SequenceEqual(expected))
            throw new InvalidDataException("ETF coverage must match every session except the documented closure; no gap fill.");
        return rows.ToImmutable();
    }

    private static DateTimeOffset Utc(string text)
    {
        var value = DateTimeOffset.Parse(text, CultureInfo.InvariantCulture);
        FinanceTime.RequireUtc(value, "ETF receipt timestamp"); return value;
    }
}
