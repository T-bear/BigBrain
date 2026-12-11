using System.Collections.Immutable;
using System.Security.Cryptography;
using System.Text.Json;

namespace BigBrain.Modules.Finance;

// Exact source values live in result_json as well as the separately retained issuer workbook.
public sealed record BacktestCashDividend(DateOnly AnnouncementDate, DateOnly ExDate,
    DateOnly RecordDate, DateOnly PayableDate, decimal AmountPerShare);

public sealed record BacktestCashDividendLineage(string Version, string InstrumentId, string MarketRevisionId,
    string SourceUrl, string SourceArtifactSha256, DateTimeOffset AcquiredAtUtc,
    string PriceSnapshotSha256, string QualificationEvidence, ImmutableArray<BacktestCashDividend> Events)
{
    public const string CurrentVersion = "single-instrument-cash-dividends-v1";
    public string EventChecksum => Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(Events))).ToLowerInvariant();

    internal void Validate(BacktestRunConfiguration configuration, IReadOnlyList<BacktestMarketBar> bars)
    {
        if (Version != CurrentVersion || configuration.Universe.Count != 1 || configuration.Universe[0] != InstrumentId ||
            configuration.MarketRevisionIds.Count != 1 || configuration.MarketRevisionIds[0] != MarketRevisionId ||
            string.IsNullOrWhiteSpace(SourceUrl) || !IsHash(SourceArtifactSha256) || !IsHash(PriceSnapshotSha256) ||
            string.IsNullOrWhiteSpace(QualificationEvidence) || AcquiredAtUtc.Offset != TimeSpan.Zero ||
            DateOnly.FromDateTime(AcquiredAtUtc.UtcDateTime) <= configuration.To || Events.IsDefaultOrEmpty ||
            Events.Length > 100 || !Events.SequenceEqual(Events.OrderBy(x => x.ExDate)) ||
            Events.Select(x => x.ExDate).Distinct().Count() != Events.Length ||
            bars.Select(x => x.SessionDate).Distinct().Count() != bars.Count)
            throw new ArgumentException("Invalid versioned cash-dividend lineage.");
        var dates = bars.Select(x => x.SessionDate).ToHashSet();
        foreach (var item in Events)
        {
            // Date-only announcements cannot establish knowledge before an ex-date open on that same day.
            if (item.AmountPerShare <= 0 || item.AnnouncementDate == default || item.AnnouncementDate >= item.ExDate ||
                item.ExDate > item.RecordDate || item.RecordDate > item.PayableDate ||
                item.ExDate < configuration.From || item.PayableDate > configuration.To ||
                !dates.Contains(item.ExDate) || !dates.Contains(item.PayableDate))
                throw new ArgumentException("Cash-dividend chronology, amount or required session unavailable.");
            var prior = item.ExDate.AddDays(-1);
            while (!UsMarketCalendar.IsSession(prior)) prior = prior.AddDays(-1);
            if (item.ExDate != configuration.From && !dates.Contains(prior))
                throw new ArgumentException("Pre-ex-date position session unavailable.");
        }
    }

    private static bool IsHash(string value) => value.Length == 64 && value.All(x => x is >= '0' and <= '9' or >= 'a' and <= 'f');
}
