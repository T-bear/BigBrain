using System.Globalization;
using System.Security.Cryptography;
using System.Xml;
using System.Xml.Linq;
using BigBrain.Modules.Finance;

namespace BigBrain.Api.Finance;

internal static class BoardH15MacroArchive
{
    internal const string Provider = "FED-BOARD-H15";
    internal const string Source = "https://www.federalreserve.gov/datadownload/Output.aspx?filetype=zip&rel=H15";
    internal const string Rights = "https://www.federalreserve.gov/disclaimer.htm";
    internal const string Sha256 = "40bf8c192db289b180927a791cc2509894c5a151f9d9522fb6e1fca4302d700f";
    internal const string ArtifactHash = "sha256:" + Sha256;
    internal const string CandidateId = "fed-board-h15-candidate-40bf8c192db289b1";
    internal const string FileName = "series.xml";
    internal const int MaximumArtifactBytes = 8_000_000;
    internal const int ObservationCount = 26_468;
    private static readonly DateTimeOffset Acquired = DateTimeOffset.Parse(
        "2026-12-20T19:36:29.009694Z", CultureInfo.InvariantCulture);
    private static readonly DateOnly First = new(1954, 7, 1);
    private static readonly DateOnly Last = new(2026, 12, 17);

    internal static MacroObservation[] Parse(byte[] artifact)
    {
        if (artifact.Length is 0 or > MaximumArtifactBytes ||
            Convert.ToHexStringLower(SHA256.HashData(artifact)) != Sha256)
            throw new InvalidDataException("The exact checked Federal Reserve Board H.15 series is required.");

        using var buffer = new MemoryStream(artifact, writable: false);
        using var reader = XmlReader.Create(buffer, new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            MaxCharactersInDocument = MaximumArtifactBytes
        });
        var series = XElement.Load(reader);
        XNamespace board = "http://www.federalreserve.gov/structure/compact/H15_H15";
        if (series.Name != board + "Series" || (string?)series.Attribute("SERIES_NAME") != "RIFSPFF_N.D" ||
            (string?)series.Attribute("FREQ") != "8" || (string?)series.Attribute("UNIT") != "Percent:_Per_Year" ||
            (string?)series.Attribute("UNIT_MULT") != "1")
            throw new InvalidDataException("Unexpected H.15 effective federal funds rate series identity.");

        var acquisitionDate = DateOnly.FromDateTime(Acquired.UtcDateTime);
        XNamespace common = "http://www.federalreserve.gov/structure/compact/common";
        var rows = new List<MacroObservation>(ObservationCount);
        foreach (var observation in series.Elements(common + "Obs"))
        {
            if (rows.Count == ObservationCount ||
                (string?)observation.Attribute("OBS_STATUS") != "A" ||
                !DateOnly.TryParseExact((string?)observation.Attribute("TIME_PERIOD"), "yyyy-MM-dd",
                    CultureInfo.InvariantCulture, DateTimeStyles.None, out var day) ||
                day != First.AddDays(rows.Count) ||
                !decimal.TryParse((string?)observation.Attribute("OBS_VALUE"), NumberStyles.Number,
                    CultureInfo.InvariantCulture, out var value))
                throw new InvalidDataException("The H.15 observation series has an unexpected date, status, or value.");

            rows.Add(new("DFF", day, value, Acquired, Acquired, acquisitionDate, DateOnly.MaxValue,
                ArtifactHash, MacroEvidenceClass.RevisedHistoryExploratory, Provider, MacroRegion.Us, "Percent", "Daily"));
        }

        if (rows.Count != ObservationCount || rows[^1].ReferencePeriod != Last)
            throw new InvalidDataException("H.15 archive coverage differs from the checked source.");

        return rows.ToArray();
    }
}

internal sealed partial class FinanceMacroMemory
{
    internal string StageAndPromoteBoardH15(byte[] artifact)
    {
        var rows = BoardH15MacroArchive.Parse(artifact);
        var root = Path.Combine(_fred.QuarantineDirectory, BoardH15MacroArchive.CandidateId);
        Directory.CreateDirectory(root);
        using var importLock = new FileStream(Path.Combine(root, ".import-lock"),
            FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None);
        var path = Path.Combine(root, BoardH15MacroArchive.FileName);
        if (File.Exists(path))
        {
            if (!File.ReadAllBytes(path).AsSpan().SequenceEqual(artifact))
                throw new InvalidDataException("The existing H.15 custody artifact differs from its pinned source.");
        }
        else
        {
            var staged = path + ".staged";
            File.WriteAllBytes(staged, artifact);
            File.Move(staged, path);
        }

        var revision = PromoteWithFormat(rows, BoardH15MacroArchive.Provider, CultureInfo.InvariantCulture);
        RecordEuropeanCandidate(BoardH15MacroArchive.CandidateId, BoardH15MacroArchive.Provider,
            BoardH15MacroArchive.Source, BoardH15MacroArchive.Rights, path, BoardH15MacroArchive.ArtifactHash,
            rows[0].AcquiredAtUtc, "board-h15-effr-daily", "PublicDomainBoardPublishedSeries",
            "PASS", "PROMOTED", revision, ["DFF"]);
        return revision;
    }
}
