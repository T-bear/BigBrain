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
    // Keep the existing source-qualified MSFT pilot pinned to v1.
    public const string CurrentVersion = "single-instrument-cash-dividends-v1";
    public const string SessionSettlementVersion = "single-instrument-cash-dividends-v2";
    public string EventChecksum => Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(Events))).ToLowerInvariant();

    internal IReadOnlyDictionary<DateOnly, DateOnly> Validate(BacktestRunConfiguration configuration, IReadOnlyList<BacktestMarketBar> bars)
    {
        if (Version is not CurrentVersion and not SessionSettlementVersion || configuration.Universe.Count != 1 || configuration.Universe[0] != InstrumentId ||
            configuration.MarketRevisionIds.Count != 1 || configuration.MarketRevisionIds[0] != MarketRevisionId ||
            string.IsNullOrWhiteSpace(SourceUrl) || !IsHash(SourceArtifactSha256) || !IsHash(PriceSnapshotSha256) ||
            string.IsNullOrWhiteSpace(QualificationEvidence) || AcquiredAtUtc.Offset != TimeSpan.Zero ||
            DateOnly.FromDateTime(AcquiredAtUtc.UtcDateTime) <= configuration.To || Events.IsDefaultOrEmpty ||
            Events.Length > 100 || !Events.SequenceEqual(Events.OrderBy(x => x.ExDate)) ||
            Events.Select(x => x.ExDate).Distinct().Count() != Events.Length ||
            bars.Select(x => x.SessionDate).Distinct().Count() != bars.Count)
            throw new ArgumentException("Invalid versioned cash-dividend lineage.");
        var dates = bars.Select(x => x.SessionDate).ToHashSet();
        var settlements = new Dictionary<DateOnly, DateOnly>();
        foreach (var item in Events)
        {
            // Date-only announcements cannot establish knowledge before an ex-date open on that same day.
            if (item.AmountPerShare <= 0 || item.AnnouncementDate == default || item.AnnouncementDate >= item.ExDate ||
                item.ExDate > item.RecordDate || item.RecordDate > item.PayableDate ||
                item.ExDate < configuration.From || item.PayableDate > configuration.To ||
                !dates.Contains(item.ExDate))
                throw new ArgumentException("Cash-dividend chronology, amount or required session unavailable.");
            var settlement = item.PayableDate;
            if (Version == SessionSettlementVersion)
            {
                // Cross only calendar-known closures, never search for the next available bar.
                while (!DeterministicBacktestEngine.IsSession(settlement, configuration.SessionCalendar))
                {
                    if (settlement >= configuration.To)
                        throw new ArgumentException("Cash-dividend settlement exceeds the replay interval.");
                    settlement = settlement.AddDays(1);
                }
            }
            if (!dates.Contains(settlement))
                throw new ArgumentException("Exact cash-dividend settlement session unavailable.");
            settlements.Add(item.ExDate, settlement);
            var prior = item.ExDate.AddDays(-1);
            while (!(Version == SessionSettlementVersion
                ? DeterministicBacktestEngine.IsSession(prior, configuration.SessionCalendar)
                : UsMarketCalendar.IsSession(prior))) prior = prior.AddDays(-1);
            if (item.ExDate != configuration.From && !dates.Contains(prior))
                throw new ArgumentException("Pre-ex-date position session unavailable.");
        }
        return settlements;
    }

    private static bool IsHash(string value) => value.Length == 64 && value.All(x => x is >= '0' and <= '9' or >= 'a' and <= 'f');
}
