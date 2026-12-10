using System.Collections.Immutable;
using System.Globalization;
using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

internal sealed partial class EodhdMarketMemory
{
    internal ImmutableArray<BacktestResult> BuildBoundedWikiResearch(DateTimeOffset asOfUtc, string expectedSnapshotChecksum)
    {
        using var lease = FinanceScientificLease.Enter(ConnectionString);
        using var connection = new SqliteConnection(ConnectionString);
        connection.Open();
        var results = EvaluateBoundedWikiResearch(connection, asOfUtc, expectedSnapshotChecksum);
        foreach (var result in results)
            FinanceBacktestPersistence.PersistBacktest(connection, result);
        return results;
    }

    internal static ImmutableArray<BacktestResult> PreviewBoundedWikiResearch(string databasePath,
        DateTimeOffset asOfUtc, string expectedSnapshotChecksum)
    {
        using var connection = new SqliteConnection(new SqliteConnectionStringBuilder
        {
            DataSource = databasePath,
            Mode = SqliteOpenMode.ReadOnly
        }.ToString());
        connection.Open();
        return EvaluateBoundedWikiResearch(connection, asOfUtc, expectedSnapshotChecksum);
    }

    private static readonly DateOnly BoundedWikiFrom = new(2014, 6, 10);
    private static readonly DateOnly BoundedWikiTo = new(2015, 12, 24);

    private static ImmutableArray<BacktestResult> EvaluateBoundedWikiResearch(SqliteConnection connection,
        DateTimeOffset asOfUtc, string expectedSnapshotChecksum)
    {
        FinanceTime.RequireUtc(asOfUtc, nameof(asOfUtc));
        // Stay within the already bounded first-500-session interval, after the June 2014 split.
        // This is previously exposed history, not an untouched development/holdout claim.
        var from = BoundedWikiFrom;
        var to = BoundedWikiTo;
        HistoricalResearchSource source;
        string sourceUrl, provenance;
        string[] sourceLimitations;
        using (var snapshot = connection.BeginTransaction(deferred: true))
        {
            FinanceScientificLease.RequireLegacyAllowed(connection);
            source = ReadHistoricalResearchSource(connection, null, asOfUtc);
            if (source.Artifact != HistoricalResearchAdmission.Artifact || source.Commitment != expectedSnapshotChecksum)
                throw new InvalidDataException("Exact inspected WIKI artifact and source snapshot required.");
            using var metadata = connection.CreateCommand();
            metadata.CommandText = "SELECT source_url,provenance,validation_json,updated_utc FROM dataset_candidates WHERE candidate_id=$id";
            metadata.Parameters.AddWithValue("$id", HistoricalResearchAdmission.Candidate);
            using var reader = metadata.ExecuteReader();
            if (!reader.Read()) throw new InvalidDataException("Historical provenance unavailable.");
            sourceUrl = reader.GetString(0); provenance = reader.GetString(1);
            var updated = DateTimeOffset.Parse(reader.GetString(3), CultureInfo.InvariantCulture);
            FinanceTime.RequireUtc(updated, "historical metadata time");
            if (updated > asOfUtc || string.IsNullOrWhiteSpace(sourceUrl) || string.IsNullOrWhiteSpace(provenance))
                throw new InvalidDataException("Historical provenance unavailable at the requested as-of time.");
            using var validation = JsonDocument.Parse(reader.GetString(2));
            if (!validation.RootElement.TryGetProperty("limitations", out var limitations) || limitations.ValueKind != JsonValueKind.Array)
                throw new InvalidDataException("Historical source limitations unavailable.");
            sourceLimitations = limitations.EnumerateArray().Select(x => x.GetString()
                ?? throw new InvalidDataException("Invalid historical source limitation.")).ToArray();
            reader.Close();

            using var splits = connection.CreateCommand();
            splits.CommandText = """
                SELECT split_ratio FROM dataset_corporate_actions
                WHERE candidate_id=$id AND symbol='AAPL' AND session_date BETWEEN $from AND $to
                  AND split_ratio IS NOT NULL AND trim(split_ratio)<>''
                """;
            splits.Parameters.AddWithValue("$id", HistoricalResearchAdmission.Candidate);
            splits.Parameters.AddWithValue("$from", from.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
            splits.Parameters.AddWithValue("$to", to.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
            using var splitRows = splits.ExecuteReader();
            while (splitRows.Read())
                if (!decimal.TryParse(splitRows.GetString(0), NumberStyles.Number, CultureInfo.InvariantCulture,
                        out var ratio) || ratio != 1m)
                    throw new InvalidDataException("This raw-price replay does not account for splits in the evaluation interval.");
        }

        var rows = source.Rows.Where(x => x.Date >= from && x.Date <= to).ToArray();
        var first = rows[0];
        var instrument = new InstrumentId(first.Instrument); // validated canonical mapping; never infer one from ticker text
        static DateTimeOffset Simulated(DateOnly day) => new(day.ToDateTime(TimeOnly.MaxValue), TimeSpan.Zero);
        var build = DeterministicDailyFeatureEngine.Build(rows.Select(x => new DailyFeatureObservation(instrument,
            x.Date, x.Open, x.High, x.Low, x.Close, x.Volume, Simulated(x.Date), new(HistoricalResearchAdmission.Revision))));
        var featureRevision = $"feature-{build.DeterministicChecksum[7..23]}";
        var market = rows.Select(x => new BacktestMarketBar(instrument, HistoricalResearchAdmission.Revision,
            x.Date, x.Open, x.Close, Simulated(x.Date), x.Volume)).ToArray();
        var features = build.Values.Select(x => new BacktestFeatureValue(instrument, x.SessionDate,
            x.DefinitionId, x.Value, x.KnowledgeTimeUtc, featureRevision)).ToArray();
        var lineage = new BoundedHistoricalBacktestLineage("wiki-model-free-backtest-v1",
            HistoricalResearchAdmission.Candidate, HistoricalResearchAdmission.Revision, first.Provider, first.Product,
            sourceUrl, provenance, source.Artifact, source.Commitment, asOfUtc,
            source.Rows.Min(x => x.AcquiredUtc), source.Rows.Max(x => x.AcquiredUtc),
            first.Instrument, first.ProviderSymbol, first.Mic, first.Policy,
            source.Rows[0].Date, source.Rows[^1].Date, source.Rows.Length, rows.Length,
            "retrospective-end-of-source-day-v1", build.FeatureSetId, build.FeatureSetFingerprint,
            build.EngineVersion, build.DeterministicChecksum,
            sourceLimitations.Concat(HistoricalResearchAdmission.RequiredLimitations).Concat([
                "identity.existingCanonicalMappingOnly", "historical.noHoldoutOrRobustnessClaim",
                "historical.noLearningAdmission", "historical.featuresRecomputedFromPinnedSource"
            ]).Distinct(StringComparer.Ordinal).ToImmutableArray());

        // Exactly two predeclared runs, one cost model; no optimization or adaptive search.
        var benchmark = Run(new BuyAndHoldResearchStrategy(), null);
        var momentum = Run(new MomentumResearchStrategy(20), benchmark.Metrics.NetReturn);
        return [benchmark, momentum];

        BacktestResult Run(IResearchBacktestStrategy strategy, decimal? benchmarkReturn)
        {
            var configuration = new BacktestRunConfiguration([HistoricalResearchAdmission.Revision], featureRevision,
                strategy.Identity, strategy.Parameters, DeterministicBacktestEngine.SimulationModel,
                BacktestCostModel.Conservative, 100_000m, [first.Instrument], rows[0].Date, rows[^1].Date,
                DeterministicBacktestEngine.SizingPolicy, 0, lineage.Contract, BacktestFillModel.NextSessionOpen)
            { HistoricalLineage = lineage };
            return DeterministicBacktestEngine.Run(configuration, strategy, market, features, benchmarkReturn);
        }
    }
}
