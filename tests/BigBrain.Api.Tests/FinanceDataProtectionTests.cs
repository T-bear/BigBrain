using System.Globalization;
using System.Text;
using System.Text.Json;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Configuration;

namespace BigBrain.Api.Tests;

public sealed class FinanceDataProtectionTests
{
    [Fact]
    public void ReadCommandsNeverInitializeMissingStorageOrCleanStaging()
    {
        using var fixture = new ProtectionFixture();
        fixture.PromoteWiki();
        Assert.Empty(fixture.Protection.Inventory().Backups);
        Assert.False(Directory.Exists(fixture.BackupDirectory));
        var missingArchive = new FinanceDataProtectionStore(fixture.Market, fixture.ProtectionOptions with { ReadOnlyArchive = true });
        Assert.Throws<DirectoryNotFoundException>(() => missingArchive.Inventory());
        var manifest = fixture.Protection.CreatePublicDomainBackup(DateTimeOffset.UtcNow, "synthetic");
        var partial = Path.Combine(fixture.BackupDirectory, ".staging-partial");
        Directory.CreateDirectory(partial);
        File.WriteAllText(Path.Combine(partial, "keep"), "unfinished");
        var before = File.ReadAllBytes(fixture.Market.DatabasePath);
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Finance:Eodhd:DatabasePath"] = fixture.Market.DatabasePath,
            ["Finance:Eodhd:PayloadDirectory"] = Path.Combine(fixture.Root, "never-create-payloads"),
            ["Finance:DataProtection:BackupDirectory"] = fixture.BackupDirectory,
            ["Finance:DataProtection:RestoreStagingDirectory"] = fixture.ProtectionOptions.RestoreStagingDirectory
        }).Build();
        Assert.True(FinanceDataProtectionMaintenanceCommand.TryRun(["finance-backup-inventory"], configuration));
        Assert.True(FinanceDataProtectionMaintenanceCommand.TryRun(["finance-backup-verify", manifest.BackupId], configuration));
        Assert.True(File.Exists(Path.Combine(partial, "keep")));
        Assert.False(Directory.Exists(fixture.ProtectionOptions.RestoreStagingDirectory));
        Assert.False(Directory.Exists(Path.Combine(fixture.Root, "never-create-payloads")));
        Assert.Equal(before, File.ReadAllBytes(fixture.Market.DatabasePath));
        configuration["Finance:Eodhd:DatabasePath"] = Path.Combine(fixture.Root, "absent.db");
        Assert.Throws<SqliteException>(() => FinanceDataProtectionMaintenanceCommand.TryRun(["finance-backup-inventory"], configuration));
        Assert.False(File.Exists(configuration["Finance:Eodhd:DatabasePath"]));
        Assert.Throws<ArgumentException>(() => FinanceDataProtectionMaintenanceCommand.TryRun(["finance-backup-invalid"], configuration));
        Assert.True(FinanceDataProtectionMaintenanceCommand.TryRun(["finance-backup-verify", manifest.BackupId], configuration));
    }

    [Fact]
    public void ProtectedArchiveDeniesCreationAndCleanupButAllowsReadAndRestoreScratch()
    {
        using var fixture = new ProtectionFixture(); fixture.PromoteWiki();
        var manifest = fixture.Protection.CreatePublicDomainBackup(DateTimeOffset.UtcNow, "synthetic");
        var archivePartial = Path.Combine(fixture.BackupDirectory, ".staging-preserved");
        Directory.CreateDirectory(archivePartial);
        var manifestPath = Path.Combine(fixture.BackupDirectory, manifest.BackupId + ".manifest.json");
        var original = File.ReadAllBytes(manifestPath);
        var reader = new FinanceDataProtectionStore(fixture.Market, fixture.ProtectionOptions with { ReadOnlyArchive = true });
        Assert.Throws<InvalidOperationException>(() => reader.CreatePublicDomainBackup(DateTimeOffset.UtcNow, "denied"));
        reader.InitializeMaintenanceStorage(); reader.CleanupInterruptedStaging();
        Assert.True(Directory.Exists(archivePartial));
        Assert.Single(reader.Inventory().Backups); Assert.True(reader.Verify(manifest.BackupId));
        Assert.True(reader.DrillRestore(manifest.BackupId).RestoredIdentityMatches);
        Assert.True(reader.DrillCorruption(manifest.BackupId).ChecksumMismatchDetected);
        Assert.Equal(original, File.ReadAllBytes(manifestPath));
        Assert.Empty(Directory.EnumerateFileSystemEntries(fixture.ProtectionOptions.RestoreStagingDirectory));
        Assert.Throws<ArgumentException>(() => new FinanceDataProtectionStore(fixture.Market,
            fixture.ProtectionOptions with { RestoreStagingDirectory = fixture.BackupDirectory }));
    }

    public static bool IsLinux => OperatingSystem.IsLinux();

    [Fact(Skip = "Requires Linux file permissions", SkipUnless = nameof(IsLinux))]
    public void ProtectedArchiveCorruptionDrillPreservesReadOnlySourceAndRemovesScratch()
    {
        if (!OperatingSystem.IsLinux()) throw new PlatformNotSupportedException();
        using var fixture = new ProtectionFixture(); fixture.PromoteWiki();
        var manifest = fixture.Protection.CreatePublicDomainBackup(DateTimeOffset.UtcNow, "synthetic");
        var artifactPath = Path.Combine(fixture.BackupDirectory, manifest.Artifacts.Single().Path);
        var manifestPath = Path.Combine(fixture.BackupDirectory, manifest.BackupId + ".manifest.json");
        var originalArtifact = File.ReadAllBytes(artifactPath);
        var originalManifest = File.ReadAllBytes(manifestPath);
        File.SetUnixFileMode(artifactPath, UnixFileMode.UserRead);
        File.SetUnixFileMode(manifestPath, UnixFileMode.UserRead);
        Assert.Equal(UnixFileMode.UserRead, File.GetUnixFileMode(artifactPath));
        Assert.Equal(UnixFileMode.UserRead, File.GetUnixFileMode(manifestPath));
        var reader = new FinanceDataProtectionStore(fixture.Market, fixture.ProtectionOptions with { ReadOnlyArchive = true });
        Assert.True(reader.Verify(manifest.BackupId));

        var result = reader.DrillCorruption(manifest.BackupId);

        Assert.True(result.ChecksumMismatchDetected);
        Assert.True(result.RestoreRejected);
        Assert.Equal("CorruptedCopyRejectedThenRemoved", result.StagingState);
        Assert.Equal(originalArtifact, File.ReadAllBytes(artifactPath));
        Assert.Equal(originalManifest, File.ReadAllBytes(manifestPath));
        Assert.Equal(UnixFileMode.UserRead, File.GetUnixFileMode(artifactPath));
        Assert.Equal(UnixFileMode.UserRead, File.GetUnixFileMode(manifestPath));
        Assert.True(reader.Verify(manifest.BackupId));
        Assert.Empty(Directory.EnumerateFileSystemEntries(fixture.ProtectionOptions.RestoreStagingDirectory));
    }

    [Fact]
    public void ArtifactTraversalAndLinksCannotEscapeArchiveOrBeRestored()
    {
        using var fixture = new ProtectionFixture(); fixture.PromoteWiki();
        var manifest = fixture.Protection.CreatePublicDomainBackup(DateTimeOffset.UtcNow, "synthetic");
        var path = Path.Combine(fixture.BackupDirectory, manifest.BackupId + ".manifest.json");
        File.WriteAllText(path, JsonSerializer.Serialize(manifest with
        { Artifacts = [manifest.Artifacts[0] with { Path = "../outside.json" }] }));
        Assert.False(fixture.Protection.Verify(manifest.BackupId));
        Assert.Throws<InvalidDataException>(() => fixture.Protection.DrillRestore(manifest.BackupId));
        Assert.Throws<InvalidDataException>(() => fixture.Protection.CreatePublicDomainBackup(DateTimeOffset.UtcNow, "no-overwrite"));
        if (!OperatingSystem.IsWindows())
        {
            File.WriteAllText(path, JsonSerializer.Serialize(manifest));
            var artifact = Path.Combine(fixture.BackupDirectory, manifest.Artifacts[0].Path);
            var outside = Path.Combine(fixture.Root, "outside.json"); File.Move(artifact, outside);
            File.CreateSymbolicLink(artifact, outside);
            Assert.False(fixture.Protection.Verify(manifest.BackupId));
            Directory.CreateSymbolicLink(fixture.ProtectionOptions.RestoreStagingDirectory, fixture.BackupDirectory);
            Assert.Throws<IOException>(() => fixture.Protection.CleanupInterruptedStaging());
        }
    }

    [Fact]
    public void ProviderClassificationIsExplicitAndUnknownRightsFailClosed()
    {
        var wiki = FinanceBackupPolicyV1.Classify("NASDAQ-WIKI", "WIKI/PRICES", DatasetPromotionPolicyV1.Id, "PublicDomain", "Pass", "Promoted", null);
        var eodhd = FinanceBackupPolicyV1.Classify(EodhdMarketMemory.Provider, EodhdMarketMemory.Product, EodhdMarketMemory.Policy, null, null, null, new DateTimeOffset(2026, 8, 31, 0, 0, 0, TimeSpan.Zero));
        var unknown = FinanceBackupPolicyV1.Classify("Unknown", "Unknown", "unknown", null, null, null, null);
        Assert.Equal(FinanceBackupEligibility.Eligible, wiki.BackupEligibility); Assert.Equal("Indefinite", wiki.RetentionClass);
        Assert.Equal(FinanceBackupEligibility.Restricted, eodhd.BackupEligibility); Assert.Equal("LongTerm", eodhd.RetentionClass);
        Assert.Equal("None", eodhd.DeletionRequirement); Assert.Null(eodhd.DeletionDeadlineUtc);
        Assert.True(eodhd.RestoreEligible);
        Assert.Equal(FinanceBackupEligibility.Excluded, unknown.BackupEligibility); Assert.False(unknown.RestoreEligible);
    }

    [Fact]
    public void PublicDomainBackupIsDeterministicVerifiableAndRestoresExactIdentity()
    {
        using var fixture = new ProtectionFixture(); var promoted = fixture.PromoteWiki(); fixture.AddEodhd(); var operationalAt = new DateTimeOffset(2026, 8, 15, 17, 0, 0, TimeSpan.Zero); var opportunity = fixture.Memory.CreateOrReadResearchOpportunity("finance-research-scheduler-v1:2026-08-14", FinanceResearchSchedulerOptions.CurrentVersion, new(2026, 8, 14), operationalAt, operationalAt); var failed = fixture.Memory.UpdateResearchOpportunity(opportunity.OpportunityId, FinanceResearchOpportunityState.Failed, operationalAt, null, "finance.research.scheduler.unexpected.SqliteException", null); fixture.Memory.RecordResearchOperationsEvaluation(operationalAt, failed);
        var feature = fixture.Memory.BuildFeatures([promoted.CanonicalRevisionId!]);
        var first = fixture.Protection.CreatePublicDomainBackup(new DateTimeOffset(2026, 8, 15, 18, 0, 0, TimeSpan.Zero), "test");
        var repeated = fixture.Protection.CreatePublicDomainBackup(new DateTimeOffset(2026, 8, 16, 18, 0, 0, TimeSpan.Zero), "test");
        Assert.Equal(first.BackupId, repeated.BackupId); Assert.Single(first.Revisions); Assert.Equal(promoted.CanonicalRevisionId, first.Revisions[0].RevisionId);
        Assert.Equal(promoted.PromotedObservationCount, first.Revisions[0].ObservationCount); Assert.Contains(feature.RevisionId, first.FeatureRevisionIds);
        Assert.DoesNotContain(first.Sources, x => x.Provider == EodhdMarketMemory.Provider); Assert.True(fixture.Protection.Verify(first.BackupId));
        using var payload = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(fixture.BackupDirectory, first.Artifacts.Single().Path)));
        var tables = payload.RootElement.GetProperty("tables").EnumerateArray().ToDictionary(table => table.GetProperty("name").GetString()!);
        var revision = Assert.Single(tables["revisions"].GetProperty("rows").EnumerateArray());
        var capability = Assert.Single(tables["revision_price_capabilities"].GetProperty("rows").EnumerateArray());
        Assert.Equal(promoted.CanonicalRevisionId, revision.GetProperty("revision_id").GetString());
        Assert.Equal(first.Revisions[0].Checksum, revision.GetProperty("checksum").GetString());
        Assert.Equal(promoted.CanonicalRevisionId, capability.GetProperty("revision_id").GetString());
        var drill = fixture.Protection.DrillRestore(first.BackupId); Assert.True(drill.Verified); Assert.True(drill.RestoredIdentityMatches); Assert.Equal(first.Revisions[0].ObservationCount, drill.ObservationCount); Assert.Single(fixture.Memory.ResearchOperationalIncidents(0, 10).Incidents);
        var corruption = fixture.Protection.DrillCorruption(first.BackupId); Assert.True(corruption.ChecksumMismatchDetected); Assert.True(corruption.RestoreRejected);
        var inventory = fixture.Protection.Inventory(); Assert.Contains(inventory.SourcePolicies, x => x.Provider == EodhdMarketMemory.Provider && x.BackupEligibility == FinanceBackupEligibility.Restricted); Assert.Single(inventory.Backups);
    }

    [Fact]
    public void CorruptionAndIncompleteBackupsAreRejectedAndCleanupIsExplicit()
    {
        using var fixture = new ProtectionFixture(); fixture.PromoteWiki(); var manifest = fixture.Protection.CreatePublicDomainBackup(DateTimeOffset.UtcNow, "test");
        var artifact = Path.Combine(fixture.BackupDirectory, manifest.Artifacts.Single().Path); var original = File.ReadAllBytes(artifact); File.AppendAllText(artifact, "corruption");
        Assert.False(fixture.Protection.Verify(manifest.BackupId)); Assert.Throws<InvalidDataException>(() => fixture.Protection.DrillRestore(manifest.BackupId)); File.WriteAllBytes(artifact, original); Assert.True(fixture.Protection.Verify(manifest.BackupId));
        var crash = Path.Combine(fixture.BackupDirectory, ".staging-interrupted"); Directory.CreateDirectory(crash); File.WriteAllText(Path.Combine(crash, "partial"), "partial");
        var restarted = new FinanceDataProtectionStore(fixture.Market, fixture.ProtectionOptions); Assert.True(Directory.Exists(crash));
        restarted.Inventory(); restarted.Verify(manifest.BackupId); Assert.True(Directory.Exists(crash));
        restarted.CleanupInterruptedStaging(); Assert.False(Directory.Exists(crash));
        File.WriteAllText(Path.Combine(fixture.BackupDirectory, "incomplete.manifest.json"), JsonSerializer.Serialize(manifest with { BackupId = "incomplete", Status = "Staging" }));
        Assert.DoesNotContain(fixture.Protection.Inventory().Backups, x => x.BackupId == "incomplete");
    }

    [Fact]
    public void DiskGateFailsBeforeBackupPublication()
    {
        using var fixture = new ProtectionFixture(minimumFreeBytes: long.MaxValue); fixture.PromoteWiki();
        Assert.Throws<IOException>(() => fixture.Protection.CreatePublicDomainBackup(DateTimeOffset.UtcNow, "test")); Assert.False(Directory.Exists(fixture.BackupDirectory));
    }

    [Fact]
    public void RejectedCleanupRetainsManifestIsIdempotentAndProtectsManualAndCanonicalData()
    {
        using var fixture = new ProtectionFixture(); var promoted = fixture.PromoteWiki(); var rejected = fixture.RejectCandidate("rejected", DatasetLicenseClass.Incompatible, DatasetEvidenceResult.Fail); var manual = fixture.RejectCandidate("manual", DatasetLicenseClass.CcBy, DatasetEvidenceResult.Unknown);
        var rejectedPayload = fixture.CopyIntoQuarantine(rejected.CandidateId, "rejected.csv"); var manualPayload = fixture.CopyIntoQuarantine(manual.CandidateId, "manual.csv"); var observations = fixture.Count("observations");
        var first = fixture.Intake.CleanupRejected(DateTimeOffset.UtcNow.AddDays(1)); Assert.Equal(1, first.EligibleCandidates); Assert.Equal(1, first.PayloadsDeleted); Assert.True(first.ManifestsRetained > 0); Assert.False(File.Exists(rejectedPayload)); Assert.True(File.Exists(manualPayload)); Assert.Equal(observations, fixture.Count("observations")); Assert.True(fixture.RevisionExists(promoted.CanonicalRevisionId!));
        var second = fixture.Intake.CleanupRejected(DateTimeOffset.UtcNow.AddDays(1)); Assert.True(second.Idempotent); Assert.Equal(0, second.PayloadsDeleted);
        var catalog = fixture.Intake.Catalog(); Assert.Equal("PayloadDeleted", catalog.Datasets.Single(x => x.CandidateId == rejected.CandidateId).CleanupState); Assert.True(catalog.Datasets.Single(x => x.CandidateId == rejected.CandidateId).ManifestRetained); Assert.Equal("Retained", catalog.Datasets.Single(x => x.CandidateId == manual.CandidateId).CleanupState);
        var crash = fixture.RejectCandidate("crash", DatasetLicenseClass.Incompatible, DatasetEvidenceResult.Fail); var crashPayload = fixture.CopyIntoQuarantine(crash.CandidateId, "crash.csv"); fixture.Execute("UPDATE dataset_candidates SET cleanup_state='CleanupPending' WHERE candidate_id='crash'"); File.Delete(crashPayload);
        _ = new FinanceDatasetIntakeStore(fixture.Market, new() { QuarantineDirectory = Path.Combine(fixture.Root, "quarantine"), MinimumFreeBytesAfterDownload = 0 }); Assert.Equal("PayloadDeleted", fixture.Intake.Catalog().Datasets.Single(x => x.CandidateId == "crash").CleanupState);
    }

    [Fact]
    public void CleanupUsesBasenameRetainsExtractedFilesAndReconcilesPendingPayloadOnRestart()
    {
        using var fixture = new ProtectionFixture();
        var rejected = fixture.RejectCandidate("retained", DatasetLicenseClass.Incompatible, DatasetEvidenceResult.Fail);
        var payload = fixture.CopyIntoQuarantine(rejected.CandidateId, "retained.csv");
        var extracted = Path.Combine(fixture.Root, "quarantine", rejected.CandidateId, "extracted", "rows.csv");
        Directory.CreateDirectory(Path.GetDirectoryName(extracted)!);
        File.WriteAllText(extracted, "retained extracted fixture");
        fixture.Execute("UPDATE dataset_candidates SET filename='original/folder/retained.csv',cleanup_state='CleanupPending' WHERE candidate_id='retained'");
        var restarted = new FinanceDatasetIntakeStore(fixture.Market, new() { QuarantineDirectory = Path.Combine(fixture.Root, "quarantine"), MinimumFreeBytesAfterDownload = 0 });
        Assert.Equal("Retained", Assert.Single(restarted.Catalog().Datasets).CleanupState);
        Assert.Equal(0, restarted.CleanupRejected(DateTimeOffset.MinValue).EligibleCandidates);
        Assert.True(File.Exists(payload));
        var cleanup = restarted.CleanupRejected(DateTimeOffset.UtcNow.AddDays(1));
        Assert.Equal(1, cleanup.PayloadsDeleted);
        Assert.Equal(rejected.ArtifactBytes, cleanup.BytesReleased);
        Assert.False(File.Exists(payload));
        Assert.True(File.Exists(extracted));
        var after = Assert.Single(restarted.Catalog().Datasets);
        Assert.Equal(rejected.ArtifactSha256, after.ArtifactSha256);
        Assert.Equal(rejected.ArtifactBytes, after.ArtifactBytes);
        Assert.True(after.ManifestRetained);
        Assert.Equal("Rejected", after.Status);
        Assert.Equal("PayloadDeleted", after.CleanupState);
        Assert.True(restarted.CleanupRejected(DateTimeOffset.UtcNow.AddDays(1)).Idempotent);
    }

    [Fact]
    public void CleanupMissingPayloadCompletesWithoutClaimingReleasedBytes()
    {
        using var fixture = new ProtectionFixture();
        var rejected = fixture.RejectCandidate("absent", DatasetLicenseClass.Incompatible, DatasetEvidenceResult.Fail);
        var cleanup = fixture.Intake.CleanupRejected(DateTimeOffset.UtcNow.AddDays(1));
        Assert.Equal(1, cleanup.EligibleCandidates);
        Assert.Equal(0, cleanup.PayloadsDeleted);
        Assert.Equal(0, cleanup.BytesReleased);
        var after = Assert.Single(fixture.Intake.Catalog().Datasets);
        Assert.Equal("PayloadDeleted", after.CleanupState);
        Assert.Equal(rejected.ArtifactSha256, after.ArtifactSha256);
        Assert.True(after.ManifestRetained);
    }

    private sealed class ProtectionFixture : IDisposable
    {
        private readonly string _root = Path.Combine(Path.GetTempPath(), "bb-protection-tests", Guid.NewGuid().ToString("N"));
        internal ProtectionFixture(long minimumFreeBytes = 0)
        {
            Market = new() { DatabasePath = Path.Combine(_root, "finance.db"), PayloadDirectory = Path.Combine(_root, "payloads"), EntitlementEndsAtUtc = new DateTimeOffset(2026, 8, 31, 0, 0, 0, TimeSpan.Zero) };
            Memory = new(Market); Intake = new(Market, new() { QuarantineDirectory = Path.Combine(_root, "quarantine"), MinimumFreeBytesAfterDownload = 0 });
            BackupDirectory = Path.Combine(_root, "backups"); ProtectionOptions = new() { BackupDirectory = BackupDirectory, RestoreStagingDirectory = Path.Combine(_root, "restore"), MinimumFreeBytesAfterOperation = minimumFreeBytes }; Protection = new(Market, ProtectionOptions);
        }
        internal EodhdFinanceOptions Market { get; }
        internal EodhdMarketMemory Memory { get; }
        internal FinanceDatasetIntakeStore Intake { get; }
        internal FinanceDataProtectionStore Protection { get; }
        internal FinanceDataProtectionOptions ProtectionOptions { get; }
        internal string BackupDirectory { get; }
        internal string Root => _root;
        internal DatasetCatalogItem PromoteWiki()
        {
            var csv = new StringBuilder("ticker,date,open,high,low,close,volume,ex-dividend,split_ratio,adj_close\n"); for (var i = 0; i < 50; i++) { var date = new DateOnly(2016, 1, 1).AddDays(i); csv.Append(CultureInfo.InvariantCulture, $"AAPL,{date:yyyy-MM-dd},{100 + i},{102 + i},{99 + i},{101 + i},{1000 + i},0,1,{101 + i}\n"); }
            var path = Write("wiki.csv", csv.ToString()); return Intake.InspectValidatePromote(Candidate("wiki", "wiki.csv", DatasetLicenseClass.PublicDomain, DatasetEvidenceResult.Pass), path);
        }
        internal DatasetCatalogItem RejectCandidate(string id, DatasetLicenseClass license, DatasetEvidenceResult provenance)
        { var name = id + ".csv"; var path = Write(name, "ticker,date,open,high,low,close,volume,adj_close\nAAPL,2024-01-02,100,102,99,101,1000,101\n"); return Intake.InspectValidatePromote(Candidate(id, name, license, provenance), path); }
        internal void AddEodhd() { var now = new DateTimeOffset(2026, 8, 15, 12, 0, 0, TimeSpan.Zero); Memory.Store(EodhdCatalog.Watchlist[0], [new(new(2026, 8, 14), 10, 11, 9, 10, 10, 100)], Encoding.UTF8.GetBytes("fixture"), new(2026, 8, 14), new(2026, 8, 14), now, now, 0); }
        internal string CopyIntoQuarantine(string id, string name) { var path = Path.Combine(_root, "quarantine", id, "artifact", name); Directory.CreateDirectory(Path.GetDirectoryName(path)!); File.Copy(Path.Combine(_root, name), path); return path; }
        internal int Count(string table) { using var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = Market.DatabasePath }.ToString()); c.Open(); using var x = c.CreateCommand(); x.CommandText = $"SELECT COUNT(*) FROM {table}"; return Convert.ToInt32(x.ExecuteScalar(), CultureInfo.InvariantCulture); }
        internal bool RevisionExists(string id) { using var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = Market.DatabasePath }.ToString()); c.Open(); using var x = c.CreateCommand(); x.CommandText = "SELECT COUNT(*) FROM revisions WHERE revision_id=$id"; x.Parameters.AddWithValue("$id", id); return Convert.ToInt32(x.ExecuteScalar(), CultureInfo.InvariantCulture) == 1; }
        internal void Execute(string sql) { using var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = Market.DatabasePath }.ToString()); c.Open(); using var x = c.CreateCommand(); x.CommandText = sql; x.ExecuteNonQuery(); }
        private string Write(string name, string content) { Directory.CreateDirectory(_root); var path = Path.Combine(_root, name); File.WriteAllText(path, content); return path; }
        private static ExternalDatasetCandidate Candidate(string id, string name, DatasetLicenseClass license, DatasetEvidenceResult provenance) => new(id, "NASDAQ-WIKI", "https://example.invalid", "fixture", name, new(license, license.ToString(), "https://example.invalid", new(2026, 8, 15), "fixture", provenance, true, "fixture"), "fixture", DatasetPriceBasis.RawAndAdjusted, DatasetSurvivorshipBias.SurvivorshipUnknown, CanonicalProduct: "PRICES");
        public void Dispose() { if (Directory.Exists(_root)) Directory.Delete(_root, true); }
    }
}
