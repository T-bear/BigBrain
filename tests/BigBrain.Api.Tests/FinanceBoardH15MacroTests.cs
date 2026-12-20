using System.Globalization;
using BigBrain.Api.Finance;
using BigBrain.Modules.Finance;

namespace BigBrain.Api.Tests;

public sealed class FinanceBoardH15MacroTests
{
    [Fact]
    public void H15RejectsAnUnpinnedSeries()
    {
        Assert.Throws<InvalidDataException>(() =>
            BoardH15MacroArchive.Parse("<Series SERIES_NAME=\"RIFSPFF_N.D\" />"u8.ToArray()));
    }

    [Fact]
    public void InvariantMacroHashPreservesThePinnedDateAndDecimalRepresentation()
    {
        var date = new DateOnly(1954, 7, 1);
        var acquired = new DateTimeOffset(2026, 12, 20, 19, 36, 29, TimeSpan.Zero);
        MacroObservation[] rows =
        [
            new("DFF", date, 1.13m, acquired, acquired, new DateOnly(2026, 12, 20), DateOnly.MaxValue,
                BoardH15MacroArchive.ArtifactHash, MacroEvidenceClass.RevisedHistoryExploratory,
                BoardH15MacroArchive.Provider, MacroRegion.Us, "Percent", "Daily")
        ];

        var priorCulture = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo("en-US");
            var first = MacroFeatureEngine.HashWithFormat(rows, CultureInfo.InvariantCulture);
            CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo("sv-SE");
            Assert.Equal(first, MacroFeatureEngine.HashWithFormat(rows, CultureInfo.InvariantCulture));
            Assert.NotEqual(first, MacroFeatureEngine.Hash(rows));
        }
        finally
        {
            CultureInfo.CurrentCulture = priorCulture;
        }
    }
}
