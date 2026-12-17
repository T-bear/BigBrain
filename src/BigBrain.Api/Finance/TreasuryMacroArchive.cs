using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

internal static class TreasuryMacroArchive
{
    internal const string Provider = "US-TREASURY";
    internal const string Sha256 = "258a594eb64e9d21d9e8574b0b8580b0a5230dce56bb284ec6aa49a9a260897f";
    internal const string FileName = "yield-curve-rates-1990-2024.csv";
    internal const string Source = "https://home.treasury.gov/system/files/276/yield-curve-rates-1990-2024.csv";
    internal const string Rights = "https://catalog.data.gov/dataset/interest-rate-statistics-daily-treasury-yield-curve-rates";
    internal const string CandidateId = "us-treasury-candidate-258a594eb64e9d21";
    internal const int ObservationCount = 17_514;
    internal const int MaximumArtifactBytes = 600_000;
    internal const string Limitation = "Treasury published daily par curve archive, retrospective revised-history analysis only. Publication timing at past decision cutoffs is unverified. Missing maturities and dates remain unavailable.";
    internal static readonly IReadOnlyList<MacroSeriesDefinition> Series =
    [
        new("DGS2", "Treasury 2-year par yield", "Percent", "Daily", "U.S. Department of the Treasury", "CC0", "Level"),
        new("DGS10", "Treasury 10-year par yield", "Percent", "Daily", "U.S. Department of the Treasury", "CC0", "Level")
    ];

    internal static MacroObservation[] Parse(byte[] bytes, DateTimeOffset acquired)
    {
        if (bytes.Length is 0 or > MaximumArtifactBytes || acquired.Offset != TimeSpan.Zero ||
            Convert.ToHexStringLower(SHA256.HashData(bytes)) != Sha256)
            throw new InvalidDataException("The exact pinned Treasury archive and UTC acquisition are required.");
        using var reader = new StringReader(Encoding.UTF8.GetString(bytes));
        var columns = reader.ReadLine()?.Split(',') ?? [];
        var two = Array.IndexOf(columns, "2 Yr");
        var ten = Array.IndexOf(columns, "10 Yr");
        if (columns.Length != 14 || columns[0] != "Date" || two < 0 || ten < 0)
            throw new InvalidDataException("Unexpected Treasury yield columns.");
        var rows = new List<MacroObservation>(ObservationCount);
        var dates = new HashSet<DateOnly>();
        var archiveDate = DateOnly.FromDateTime(acquired.UtcDateTime);
        while (reader.ReadLine() is { } line)
        {
            var fields = line.Split(',');
            // The archive uses a two-digit year in a range with one known century boundary.
            var date = fields[0];
            var split = date.LastIndexOf('/');
            var year = int.Parse(date[(split + 1)..], CultureInfo.InvariantCulture);
            var fullDate = date[..(split + 1)] + (year >= 90 ? 1900 + year : 2000 + year);
            if (fields.Length != columns.Length ||
                !DateOnly.TryParseExact(fullDate, "M/d/yyyy", CultureInfo.InvariantCulture, DateTimeStyles.None, out var day) ||
                day.Year is < 1990 or > 2024 || !dates.Add(day) || day > archiveDate)
                throw new InvalidDataException("Treasury archive date or shape changed.");
            Add(two, Series[0].SeriesId);
            Add(ten, Series[1].SeriesId);

            void Add(int column, string series)
            {
                var cell = fields[column];
                decimal? value = cell.Length == 0 ? null : decimal.Parse(cell, NumberStyles.Number, CultureInfo.InvariantCulture);
                rows.Add(new(series, day, value, acquired, acquired, archiveDate, DateOnly.MaxValue,
                    "sha256:" + Sha256, MacroEvidenceClass.RevisedHistoryExploratory, Provider, MacroRegion.Us, "Percent", "Daily"));
            }
        }
        if (dates.Count != 8757 || dates.Min() != new DateOnly(1990, 1, 2) ||
            dates.Max() != new DateOnly(2024, 12, 31) || rows.Count(x => x.Value is null) != 2)
            throw new InvalidDataException("Treasury archive coverage changed.");
        return rows.ToArray();
    }
}

internal sealed partial class FinanceMacroMemory
{
    internal string StageAndPromoteTreasury(byte[] artifact, DateTimeOffset acquired)
    {
        var rows = TreasuryMacroArchive.Parse(artifact, acquired);
        var root = Path.Combine(_fred.QuarantineDirectory, TreasuryMacroArchive.CandidateId);
        Directory.CreateDirectory(root);
        using var importLock = new FileStream(Path.Combine(root, ".import-lock"), FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None);
        var path = Path.Combine(root, TreasuryMacroArchive.FileName);
        if (!File.Exists(path) || !File.ReadAllBytes(path).AsSpan().SequenceEqual(artifact))
            File.WriteAllBytes(path, artifact);

        using var db = new SqliteConnection(_connection);
        db.Open();
        using var existing = db.CreateCommand();
        existing.CommandText = "SELECT acquired_utc,canonical_revision_id FROM macro_candidates WHERE candidate_id=$id AND provider=$provider AND artifact_hash=$hash AND validation_result='PASS'";
        existing.Parameters.AddWithValue("$id", TreasuryMacroArchive.CandidateId);
        existing.Parameters.AddWithValue("$provider", TreasuryMacroArchive.Provider);
        existing.Parameters.AddWithValue("$hash", "sha256:" + TreasuryMacroArchive.Sha256);
        using (var read = existing.ExecuteReader())
        {
            if (read.Read())
            {
                if (!read.IsDBNull(1)) return read.GetString(1);
                var storedAcquisition = DateTimeOffset.Parse(read.GetString(0), CultureInfo.InvariantCulture);
                rows = TreasuryMacroArchive.Parse(artifact, storedAcquisition);
                acquired = storedAcquisition;
            }
        }

        Record("APPROVED", null);
        var revision = Promote(rows, TreasuryMacroArchive.Provider);
        Record("PROMOTED", revision);
        return revision;

        void Record(string status, string? revisionId) => RecordEuropeanCandidate(TreasuryMacroArchive.CandidateId,
            TreasuryMacroArchive.Provider, TreasuryMacroArchive.Source, TreasuryMacroArchive.Rights, path,
            "sha256:" + TreasuryMacroArchive.Sha256, acquired, "daily-par-yields-1990-2024",
            "CC0TreasuryPublishedSeries", "PASS", status, revisionId, ["DGS2", "DGS10"]);
    }

    private FinanceMacroSnapshot TreasuryAnalysisSnapshot(MacroEvidenceClass evidence)
    {
        if (evidence != MacroEvidenceClass.RevisedHistoryExploratory)
            throw new ArgumentException("US-TREASURY requires RevisedHistoryExploratory.", nameof(evidence));

        using var db = new SqliteConnection(_connection);
        db.Open();
        using var query = db.CreateCommand();
        query.CommandText = """
            SELECT r.revision_id
            FROM macro_candidates c JOIN macro_revisions r ON r.revision_id=c.canonical_revision_id
            WHERE c.candidate_id=$candidate AND c.artifact_hash=$hash AND c.provider='US-TREASURY'
              AND c.validation_result='PASS' AND c.promotion_decision='PROMOTED'
              AND r.provider='US-TREASURY' AND r.evidence_class='RevisedHistoryExploratory' AND r.quality_result='PASS'
            """;
        query.Parameters.AddWithValue("$candidate", TreasuryMacroArchive.CandidateId);
        query.Parameters.AddWithValue("$hash", "sha256:" + TreasuryMacroArchive.Sha256);
        var revision = query.ExecuteScalar() as string;
        var count = 0;
        if (revision is not null)
        {
            query.CommandText = "SELECT COUNT(*) FROM macro_observations WHERE revision_id=$revision";
            query.Parameters.AddWithValue("$revision", revision);
            count = Convert.ToInt32(query.ExecuteScalar(), CultureInfo.InvariantCulture);
            if (count != TreasuryMacroArchive.ObservationCount)
                throw new InvalidDataException("The selected Treasury revision has incomplete stored coverage.");
        }

        var status = new FinanceMacroStatus("RESEARCH", TreasuryMacroArchive.Provider,
            revision is null ? "BOOTSTRAPPING" : "AVAILABLE", revision is null ? "UNAVAILABLE" : evidence.ToString(),
            FredMacroPackV1.FeatureRevision, FredMacroPackV1.RegimePolicy, count == 0 ? 0 : 2, count, revision is null ? 0 : 1,
            "CC0 Treasury published par yields", TreasuryMacroArchive.Limitation, revision, false, false);
        return new(status, TreasuryMacroArchive.Series, [], null);
    }
}
