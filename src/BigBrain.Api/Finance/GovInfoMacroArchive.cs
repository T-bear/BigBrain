using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using BigBrain.Modules.Finance;
using Microsoft.Data.Sqlite;

namespace BigBrain.Api.Finance;

internal static class GovInfoMacroArchive
{
    internal const string Provider = "BLS-GOVINFO";
    internal const string NormalizedSha256 = "f051964fe9bce3af046bd7b879aef1223742bd88bf9c1d53cba0760abc531a03";
    internal const string DefaultPack = "2015-2016";
    internal const string PandemicPack = "2020";
    internal const string Early2014Pack = "2013-2014";
    internal const string Summer2014Pack = "summer-2014";
    internal const string Late2014Pack = "late-2014";
    internal const string Q12015Pack = "q1-2015";
    internal const string Mid2015Pack = "mid-2015";
    internal const string October2015Pack = "oct-2015";
    internal const string Continuity2016Pack = "2016-continuity";
    internal const string Wiki20152016Pack = "wiki-2015-2016";
    private const string Wiki20152016Sha256 = "90593749ec29b86558a718de7bcb64907ad5b2f5d095146cdeb371d2a7c48c5d";
    private const string Continuity2016Sha256 = "4550765521483bc138cc2fb62d083b5a4dad60edb98bf7792dc9b28e97b3e2f2";
    private const string October2015Sha256 = "16428ed0ee57df3e8d1f5595cedf84e30269e68dec1c58daf9cda3adac61a44a";
    private const string Mid2015Sha256 = "9f939e0ed732a80c33f4bbdf061a4252fcb38202683f5fca430385149ffba6fd";
    private const string Q12015Sha256 = "1aa58c3b87f73d32b33b5ce80ce2ab5d3cd8c82ba8f9e6b4c946bba86d32443e";
    private const string Late2014Sha256 = "d01a63cb890bb03e7a50bc92adce26c14b80c4d239a3fcf099afd18fc942acb3";
    private const string Summer2014Sha256 = "54c8b9ff451adf0be5f6656df304a67217a796f110423e30d2c6b14eb6f0e9bb";
    private const string Early2014Sha256 = "b0693277243eed2e97b3d3766c6e69b3d8525f46cf1a06468ed4232a1fcedba0";
    private const string PandemicSha256 = "c935b26febff2d5ea8460d7c277ee71e95e0c4e411027724ed8ff40e8b6bdabf";
    internal static string? PackDigest(string pack) => pack switch
    {
        DefaultPack => NormalizedSha256,
        PandemicPack => PandemicSha256,
        Early2014Pack => Early2014Sha256,
        Summer2014Pack => Summer2014Sha256,
        Late2014Pack => Late2014Sha256,
        Q12015Pack => Q12015Sha256,
        Mid2015Pack => Mid2015Sha256,
        October2015Pack => October2015Sha256,
        Continuity2016Pack => Continuity2016Sha256,
        Wiki20152016Pack => Wiki20152016Sha256,
        _ => null
    };

    internal static string? PackName(string digest) => digest switch
    {
        NormalizedSha256 => DefaultPack,
        PandemicSha256 => PandemicPack,
        Early2014Sha256 => Early2014Pack,
        Summer2014Sha256 => Summer2014Pack,
        Late2014Sha256 => Late2014Pack,
        Q12015Sha256 => Q12015Pack,
        Mid2015Sha256 => Mid2015Pack,
        October2015Sha256 => October2015Pack,
        Continuity2016Sha256 => Continuity2016Pack,
        Wiki20152016Sha256 => Wiki20152016Pack,
        _ => null
    };

    internal static string CandidateId(string digest) => "bls-govinfo-candidate-" + digest[..16];
    internal const string Limitation = "Dated published BLS table vintages only; no initial-release coverage. Knowledge starts at the next New York midnight after the documented GovInfo archive date, bounded by session close. Missing series and sessions beyond one month after the final archive boundary remain unknown; no strategy or training authority.";
    internal static bool UsesPerVintageFreshness(string? pack) => pack is Early2014Pack or Summer2014Pack or Late2014Pack or Q12015Pack or Mid2015Pack or October2015Pack or Continuity2016Pack or Wiki20152016Pack;
    internal static string AnalysisLimitation(string? pack) => UsesPerVintageFreshness(pack)
        ? Limitation.Replace("final archive boundary", "latest eligible archive boundary", StringComparison.Ordinal)
        : Limitation;

    internal static readonly IReadOnlyList<MacroSeriesDefinition> Series =
    [
        new("CPIAUCSL", "CPI-U All Items, seasonally adjusted", "Index 1982-1984=100", "Monthly", "BLS via U.S. Government Publishing Office", "PublicDomainGovernmentTables", "year-over-year percent change"),
        new("UNRATE", "Civilian unemployment rate, seasonally adjusted", "Percent", "Monthly", "BLS via U.S. Government Publishing Office", "PublicDomainGovernmentTables", "level and 3-month change")
    ];

    internal static IReadOnlyList<MacroObservation> Parse(byte[] artifact, DateTimeOffset acquired)
    {
        // Exact bytes bind casing, values, release order, metadata and the exact verified rows.
        if (artifact.Length is 0 or > 32_768 || acquired.Offset != TimeSpan.Zero ||
            PackName(Convert.ToHexStringLower(SHA256.HashData(artifact))) is null)
            throw new InvalidDataException("GovInfo requires the exact pinned normalized UTF8 artifact and UTC acquisition time.");
        using var document = JsonDocument.Parse(artifact);
        var releases = document.RootElement.GetProperty("releases").EnumerateArray().ToArray();
        var rows = new List<MacroObservation>();
        for (var i = 0; i < releases.Length; i++)
        {
            var release = releases[i];
            var known = DateTimeOffset.Parse(release.GetProperty("conservativeAsOfBoundaryUtc").GetString()!, CultureInfo.InvariantCulture);
            if (acquired < known) throw new InvalidDataException("Acquisition precedes the verified GovInfo archive boundary.");
            var start = DateOnly.FromDateTime(known.UtcDateTime);
            var end = i + 1 == releases.Length ? DateOnly.MaxValue : DateOnly.ParseExact(
                releases[i + 1].GetProperty("archiveRecordedDate").GetString()!, "yyyy-MM-dd", CultureInfo.InvariantCulture);
            var hash = "sha256:" + release.GetProperty("artifactSha256").GetString();
            Add("cpiAllItemsSeasonallyAdjusted", Series[0]);
            Add("unemploymentRateSeasonallyAdjusted", Series[1]);

            void Add(string property, MacroSeriesDefinition series)
            {
                foreach (var item in release.GetProperty(property).EnumerateObject())
                    rows.Add(new(series.SeriesId, DateOnly.ParseExact(item.Name, "yyyy-MM-dd", CultureInfo.InvariantCulture),
                        decimal.Parse(item.Value.GetString()!, CultureInfo.InvariantCulture), known, acquired, start, end,
                        hash, MacroEvidenceClass.PointInTimeCausal, Provider, MacroRegion.Us, series.Units, series.Frequency));
            }
        }
        return rows;
    }
}

internal sealed partial class FinanceMacroMemory
{
    internal string StageAndPromoteGovInfo(byte[] artifact, DateTimeOffset acquired) =>
        StageAndPromoteGovInfo(artifact, acquired, out _);

    internal string StageAndPromoteGovInfo(byte[] artifact, DateTimeOffset acquired, out int observationCount)
    {
        if (artifact.Length > 32_768 || acquired.Offset != TimeSpan.Zero)
            throw new InvalidDataException("GovInfo artifact size or UTC acquisition boundary failed.");
        var digest = Convert.ToHexStringLower(SHA256.HashData(artifact));
        var hash = "sha256:" + digest;
        var pack = GovInfoMacroArchive.PackName(digest);
        var candidate = GovInfoMacroArchive.CandidateId(digest);
        var root = Path.Combine(_fred.QuarantineDirectory, candidate);
        Directory.CreateDirectory(root);
        var path = Path.Combine(root, pack is null ? "govinfo-rejected.json" : $"govinfo-bls-{pack}.json");
        using var importLock = new FileStream(Path.Combine(root, ".import-lock"), FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None);
        if (!File.Exists(path) || !File.ReadAllBytes(path).AsSpan().SequenceEqual(artifact))
            File.WriteAllBytes(path, artifact);
        try
        {
            var rows = GovInfoMacroArchive.Parse(artifact, acquired);
            Validate(rows.ToArray());
            observationCount = rows.Count;
            using var connection = new SqliteConnection(_connection);
            connection.Open();
            using var existing = connection.CreateCommand();
            existing.CommandText = "SELECT canonical_revision_id FROM macro_candidates WHERE candidate_id=$id AND provider='BLS-GOVINFO' AND validation_result='PASS' AND promotion_decision='PROMOTED'";
            existing.Parameters.AddWithValue("$id", candidate);
            if (existing.ExecuteScalar() is string previous) return previous;
            Record("PASS", "APPROVED", null);
            var revision = Promote(rows, GovInfoMacroArchive.Provider);
            existing.CommandText = "SELECT acquired_utc FROM macro_observations WHERE revision_id=$id LIMIT 1";
            existing.Parameters["$id"].Value = revision;
            var storedAcquisition = (string)existing.ExecuteScalar()!;
            acquired = DateTimeOffset.Parse(storedAcquisition, CultureInfo.InvariantCulture);
            Record("PASS", "PROMOTED", revision);
            return revision;
        }
        catch (InvalidDataException)
        {
            // A rejected retry must not overwrite previously accepted acquisition/lineage.
            using var connection = new SqliteConnection(_connection);
            connection.Open();
            using var existing = connection.CreateCommand();
            existing.CommandText = "SELECT 1 FROM macro_candidates WHERE candidate_id=$id AND promotion_decision='PROMOTED'";
            existing.Parameters.AddWithValue("$id", candidate);
            if (existing.ExecuteScalar() is null) Record("FAIL", "REJECTED", null);
            throw;
        }

        void Record(string validation, string decision, string? revision)
        {
            var issues = pack switch
            {
                GovInfoMacroArchive.DefaultPack => new[] { "2015-11", "2015-12", "2016-01" },
                GovInfoMacroArchive.PandemicPack => new[] { "2020-03", "2020-04", "2020-05" },
                GovInfoMacroArchive.Early2014Pack => new[] { "2013-12", "2014-01", "2014-03", "2014-04", "2014-05" },
                GovInfoMacroArchive.Summer2014Pack => new[] { "2014-06", "2014-07", "2014-08", "2014-09" },
                GovInfoMacroArchive.Late2014Pack => new[] { "2014-10", "2014-11", "2014-12" },
                GovInfoMacroArchive.Q12015Pack => new[] { "2015-01", "2015-02", "2015-03" },
                GovInfoMacroArchive.Mid2015Pack => new[] { "2015-04", "2015-05", "2015-06", "2015-07", "2015-08", "2015-09" },
                GovInfoMacroArchive.October2015Pack => new[] { "2015-10" },
                GovInfoMacroArchive.Wiki20152016Pack => new[]
                {
                    "2015-08", "2015-09", "2015-10", "2015-11", "2015-12", "2016-01",
                    "2016-02", "2016-03", "2016-04", "2016-05", "2016-06",
                    "2016-07", "2016-08", "2016-09", "2016-10", "2016-11"
                },
                GovInfoMacroArchive.Continuity2016Pack => new[]
                {
                    "2016-02", "2016-03", "2016-04", "2016-05", "2016-06",
                    "2016-07", "2016-08", "2016-09", "2016-10", "2016-11"
                },
                _ => []
            };
            var providerUrl = issues.Length == 0 ? "https://www.govinfo.gov/" :
                string.Join(';', issues.Select(issue => "https://www.govinfo.gov/app/details/ECONI-" + issue));
            RecordEuropeanCandidate(candidate, GovInfoMacroArchive.Provider, providerUrl,
                "https://www.govinfo.gov/about/policies;https://www.bls.gov/bls/linksite.htm", path, hash, acquired,
                Path.GetFileNameWithoutExtension(path), "PublicDomainGovernmentTables", validation, decision, revision, ["CPIAUCSL", "UNRATE"]);
        }
    }

    internal FinanceMacroSnapshot SelectAnalysisSnapshot(MacroEvidenceClass evidence, string? provider = null, string? vintagePack = null)
    {
        if (provider is null or "FRED")
        {
            if (vintagePack is not null) throw new ArgumentException("Only BLS-GOVINFO accepts a vintage pack.", nameof(vintagePack));
            return Snapshot(evidence);
        }
        if (provider == TreasuryMacroArchive.Provider)
        {
            if (vintagePack is not null) throw new ArgumentException("Only BLS-GOVINFO accepts a vintage pack.", nameof(vintagePack));
            return TreasuryAnalysisSnapshot(evidence);
        }
        if (provider != GovInfoMacroArchive.Provider)
            throw new ArgumentException("Macro provider must be FRED, BLS-GOVINFO or US-TREASURY.", nameof(provider));
        if (evidence != MacroEvidenceClass.PointInTimeCausal)
            throw new ArgumentException("BLS-GOVINFO requires PointInTimeCausal dated-vintage selection.", nameof(evidence));
        var digest = GovInfoMacroArchive.PackDigest(vintagePack ?? GovInfoMacroArchive.DefaultPack) ??
            throw new ArgumentException("Unknown BLS-GOVINFO vintage pack.", nameof(vintagePack));
        using var connection = new SqliteConnection(_connection);
        connection.Open();
        using var selection = connection.CreateCommand();
        selection.CommandText = """
            SELECT r.revision_id FROM macro_candidates c JOIN macro_revisions r ON r.revision_id=c.canonical_revision_id
            WHERE c.candidate_id=$candidate AND c.artifact_hash=$hash AND c.provider='BLS-GOVINFO'
              AND c.validation_result='PASS' AND c.promotion_decision='PROMOTED'
              AND r.provider='BLS-GOVINFO' AND r.evidence_class='PointInTimeCausal' AND r.quality_result='PASS'
            """;
        selection.Parameters.AddWithValue("$candidate", GovInfoMacroArchive.CandidateId(digest));
        selection.Parameters.AddWithValue("$hash", "sha256:" + digest);
        var revision = selection.ExecuteScalar() as string;
        var rows = new List<MacroObservation>();
        if (revision is not null)
        {
            using var query = connection.CreateCommand();
            query.CommandText = "SELECT series_id,reference_period,value,knowledge_time_utc,acquired_utc,realtime_start,realtime_end,artifact_hash,evidence_class,provider,region,unit,frequency,base_currency,quote_currency FROM macro_observations WHERE revision_id=$revision ORDER BY series_id,reference_period,knowledge_time_utc";
            query.Parameters.AddWithValue("$revision", revision);
            using var reader = query.ExecuteReader();
            while (reader.Read()) rows.Add(ReadProviderObservation(reader));
        }
        var status = new FinanceMacroStatus("RESEARCH", GovInfoMacroArchive.Provider, revision is null ? "BOOTSTRAPPING" : "AVAILABLE",
            revision is null ? "UNAVAILABLE" : evidence.ToString(), FredMacroPackV1.FeatureRevision, FredMacroPackV1.RegimePolicy,
            rows.Select(x => x.SeriesId).Distinct(StringComparer.Ordinal).Count(), rows.Count, revision is null ? 0 : 1,
            "Public-domain government-authored BLS statistical table rows only", GovInfoMacroArchive.AnalysisLimitation(vintagePack), revision, false, false);
        return new(status, GovInfoMacroArchive.Series, rows, null);
    }

    private static MacroObservation ReadProviderObservation(SqliteDataReader r) => new(r.GetString(0),
        DateOnly.Parse(r.GetString(1), CultureInfo.InvariantCulture), r.IsDBNull(2) ? null : decimal.Parse(r.GetString(2), CultureInfo.InvariantCulture),
        DateTimeOffset.Parse(r.GetString(3), CultureInfo.InvariantCulture), DateTimeOffset.Parse(r.GetString(4), CultureInfo.InvariantCulture),
        DateOnly.Parse(r.GetString(5), CultureInfo.InvariantCulture), DateOnly.Parse(r.GetString(6), CultureInfo.InvariantCulture),
        r.GetString(7), Enum.Parse<MacroEvidenceClass>(r.GetString(8)), r.GetString(9), Enum.Parse<MacroRegion>(r.GetString(10)),
        r.GetString(11), r.GetString(12), r.IsDBNull(13) ? null : r.GetString(13), r.IsDBNull(14) ? null : r.GetString(14));
}
