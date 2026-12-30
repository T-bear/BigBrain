import { describe, expect, test } from 'vitest'
import type { FinanceObservationSnapshot } from '../types'
import { FINANCE_SNAPSHOT_CACHE_KEY, readFinanceSnapshotCache, writeFinanceSnapshotCache } from './financeSnapshotCache'

const snapshot: FinanceObservationSnapshot = {
  generatedAtUtc: '2026-09-02T18:00:00Z',
  safety: {
    mode: 'research',
    liveTradingEnabled: false,
    paperTradingEnabled: false,
    brokerConnected: false,
    ingestionAllowed: false,
    realProviderStorageAllowed: false,
  },
  provider: {
    state: 'authorized',
    displayName: 'EODHD Free',
    entitlement: 'authorized',
    entitlementGate: 'policy',
    reason: 'read-only',
  },
  latestMarketDataUpdateUtc: '2026-09-01T00:00:00Z',
  dataKind: 'real',
  watchlist: [
    {
      instrumentId: 'US:XNAS:MSFT',
      symbol: 'MSFT',
      displayName: 'Microsoft',
      price: 100,
      currency: 'USD',
      dailyChangePercent: 1,
      observedAtUtc: '2026-09-01T00:00:00Z',
      freshness: 'delayed',
      session: 'closed',
      quality: 'good',
      dataKind: 'real',
      history: [],
    },
  ],
  historicalMemory: {
    observationCount: 1,
    activeRevisionId: 'revision',
    parentRevisionId: null,
    coverageFrom: '2026-09-01',
    coverageTo: '2026-09-01',
    lastAcquiredAtUtc: '2026-09-02T00:00:00Z',
    gapCount: 0,
    correctionCount: 0,
    persistence: 'durable',
    provider: 'EODHD',
    product: 'Free',
    policy: 'policy',
    provenance: 'verified',
  },
}

describe('Finance last-known-good cache', () => {
  test('ignores malformed and incompatible cache entries', () => {
    localStorage.setItem(FINANCE_SNAPSHOT_CACHE_KEY, '{bad')
    expect(readFinanceSnapshotCache()).toBeNull()
    localStorage.setItem(
      FINANCE_SNAPSHOT_CACHE_KEY,
      JSON.stringify({ version: 999, fetchedAtUtc: '2026-09-02T18:00:00Z', sections: ['observation'], snapshot }),
    )
    expect(readFinanceSnapshotCache()).toBeNull()
    localStorage.setItem(
      FINANCE_SNAPSHOT_CACHE_KEY,
      JSON.stringify({
        version: 1,
        fetchedAtUtc: '2026-09-02T18:00:00Z',
        sections: ['observation'],
        snapshot: { ...snapshot, watchlist: [{ ...snapshot.watchlist[0], price: 'not-a-number' }] },
      }),
    )
    expect(readFinanceSnapshotCache()).toBeNull()
  })

  test('persists only an explicit display-safe projection and never unexpected credential fields', () => {
    const unsafe = {
      ...snapshot,
      apiKey: 'must-not-persist',
      provider: { ...snapshot.provider, authorizationToken: 'must-not-persist' },
    } as FinanceObservationSnapshot
    expect(writeFinanceSnapshotCache(unsafe)).toBe(true)
    const raw = localStorage.getItem(FINANCE_SNAPSHOT_CACHE_KEY)!
    expect(raw).not.toContain('must-not-persist')
    expect(readFinanceSnapshotCache()?.snapshot).toEqual(snapshot)
  })

  test('rejects an unbounded watchlist instead of persisting an arbitrary response', () => {
    const oversized = {
      ...snapshot,
      watchlist: Array.from({ length: 17 }, (_, index) => ({
        ...snapshot.watchlist[0],
        instrumentId: `instrument-${index}`,
      })),
    }
    expect(writeFinanceSnapshotCache(oversized)).toBe(false)
    expect(localStorage.getItem(FINANCE_SNAPSHOT_CACHE_KEY)).toBeNull()
  })
  test('keeps bounded stored source evidence and never turns legacy counters into verified evidence', () => {
    const source = {
      provider: 'WIKI',
      product: 'archive',
      policy: 'fixture',
      revisionId: 'revision',
      observationCount: 300,
    }
    const evidence = {
      coverageFrom: '2025-01-02',
      coverageTo: '2026-09-01',
      observationCount: 300,
      lastAcquiredAtUtc: '2026-09-02T00:00:00Z',
      latestPriceRevisionId: 'revision',
      sources: [source],
      sessionCoverage: 'UNKNOWN',
      gapCount: null,
      correctionCount: null,
      expectedEodSession: '2026-09-01',
      calendarVersion: 'us-equities-ny-v1',
    }
    const current: FinanceObservationSnapshot = {
      ...snapshot,
      watchlist: [{ ...snapshot.watchlist[0], storedEvidence: evidence }],
      historicalMemory: {
        ...snapshot.historicalMemory,
        sourceRevisionIds: ['revision'],
        gapCountVerified: false,
        correctionCountVerified: false,
      },
    }
    expect(writeFinanceSnapshotCache(current)).toBe(true)
    expect(readFinanceSnapshotCache()?.snapshot).toEqual(current)
    const verified = {
      ...current,
      historicalMemory: {
        ...current.historicalMemory,
        gapCount: 2,
        correctionCount: 3,
        gapCountVerified: true,
        correctionCountVerified: true,
      },
    }
    expect(writeFinanceSnapshotCache(verified)).toBe(true)
    expect(readFinanceSnapshotCache()?.snapshot.historicalMemory).toEqual(verified.historicalMemory)
    expect(writeFinanceSnapshotCache(snapshot)).toBe(true)
    expect(readFinanceSnapshotCache()?.snapshot.historicalMemory.gapCountVerified).toBeUndefined()
    const unsafe = {
      ...current,
      watchlist: [
        {
          ...current.watchlist[0],
          storedEvidence: {
            ...evidence,
            apiToken: 'must-not-persist',
            sources: [{ ...source, password: 'must-not-persist' }],
          },
        },
      ],
    }
    expect(writeFinanceSnapshotCache(unsafe)).toBe(true)
    expect(localStorage.getItem(FINANCE_SNAPSHOT_CACHE_KEY)).not.toContain('must-not-persist')
    const malformed = {
      ...current,
      watchlist: [{ ...current.watchlist[0], storedEvidence: { ...evidence, sources: [null] } }],
    }
    expect(writeFinanceSnapshotCache(malformed as unknown as FinanceObservationSnapshot)).toBe(false)
  })
})
