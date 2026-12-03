namespace BigBrain.Modules.Finance;

// Reproducibility metadata for retrospective native backtests, never a learning/model grant.
public sealed record BoundedHistoricalBacktestLineage(
    string Contract, string CandidateId, string MarketRevisionId, string Source, string Product,
    string SourceUrl, string SourceProvenance, string ArtifactChecksum, string SnapshotChecksum,
    DateTimeOffset AsOfUtc, DateTimeOffset FirstAcquiredUtc, DateTimeOffset LastAcquiredUtc,
    string CanonicalInstrumentId, string ProviderSymbol, string Mic, string SourcePolicy,
    DateOnly CommittedFrom, DateOnly CommittedTo, int CommittedSessions, int EvaluatedSessions,
    string SimulationClock, string FeatureSetId, string FeatureSetFingerprint,
    string FeatureEngineVersion, string FeatureChecksum, IReadOnlyList<string> Limitations);
