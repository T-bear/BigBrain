import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'
import * as api from '../api'
import type {
  FinanceAutonomousResearch,
  FinanceBacktestCatalog,
  FinanceBacktestResult,
  FinanceRobustnessCatalog,
  FinanceShadowCatalog,
} from '../types'
import type {
  FinanceExperimentCatalog,
  FinanceResearchEvaluation,
  FinanceResearchExperiment,
} from './financeResultTypes'
import { FinanceAnalysisResults } from './FinanceAnalysisResults'

const date = '2026-11-30T10:00:00Z'
const backtests: FinanceBacktestCatalog = {
  generatedAtUtc: date,
  operatingMode: 'RESEARCH',
  strategies: [],
  runs: ['one', 'two'].map(id => ({
    runId: id,
    checksum: `hash-${id}`,
    strategyId: 'momentum',
    strategyVersion: 'v1',
    parameters: {},
    costModel: 'synthetic-cost-v1',
    from: '2020-01-01',
    to: '2020-03-01',
    initialEquity: 100,
    finalEquity: 90,
    grossReturn: -0.08,
    netReturn: -0.1,
    maxDrawdown: 0.12,
    trades: 2,
    costImpact: 0.02,
    benchmarkReturn: 0,
    excessReturn: -0.1,
    marketRevisionIds: ['synthetic-market'],
    featureRevisionId: 'synthetic-features',
    simulationModel: 'daily-next-session-open-v2',
    sizingPolicy: 'whole-shares',
    status: 'complete',
    limitations: ['Synthetic short history'],
  })),
}
const backtest: FinanceBacktestResult = {
  runId: 'one',
  checksum: 'hash-one',
  equityCurve: [],
  fills: [],
  events: [],
  metrics: {},
}
const hypotheses: FinanceAutonomousResearch = {
  generatedAtUtc: date,
  operatingMode: 'RESEARCH',
  budgetSek: 0,
  engineVersion: 'v1',
  featureLibraryVersion: 'v1',
  totalExperiments: 1,
  rejectedCount: 1,
  inconclusiveCount: 0,
  notEvaluableCount: 0,
  promisingCount: 0,
  challengerCount: 0,
  status: 'CONTINUE_RESEARCH',
  executionAuthority: 'NONE',
  features: [],
  latestRun: null,
  hypotheses: ['h-one', 'h-two'].map(id => ({
    hypothesisId: id,
    version: 'v2',
    explanation: `Synthetic hypothesis ${id}`,
    featureIds: [],
    target: 'next-session expectancy',
    horizonSessions: 1,
    familyId: 'same-family',
  })),
}
const experiment: FinanceResearchExperiment = {
  experimentId: 'e-one',
  hypothesisId: 'h-one',
  familyId: 'same-family',
  familyAttemptCount: 6,
  attemptCount: null,
  runId: null,
  runIds: ['research-one'],
  state: 'completed',
  verdict: 'rejected',
  rejectionReason: 'sample.insufficient',
  outOfSampleNetReturn: -0.1,
  costModel: 'synthetic-cost-v1',
  featureRevisionId: 'synthetic-features',
  marketRevisionIds: ['synthetic-market'],
  knowledgeCutoffUtc: date,
  complexity: { score: 1 },
  integrity: { state: 'notEvaluable', checks: [] },
  robustnessEvaluationId: 'evaluation-one',
  createdAtUtc: date,
}
const history: FinanceExperimentCatalog = {
  generatedAtUtc: date,
  offset: 0,
  limit: 25,
  total: 1,
  experiments: [experiment],
}
const robustness: FinanceRobustnessCatalog = {
  generatedAtUtc: date,
  operatingMode: 'RESEARCH',
  plans: [],
  evaluations: [
    {
      evaluationId: 'evaluation-one',
      checksum: 'eval-hash',
      planId: 'plan',
      planVersion: 'v1',
      strategyId: 'momentum',
      strategyVersion: 'v1',
      verdict: 'insufficientData',
      score: 0,
      evidenceLabel: 'weakEvidence',
      trainSessions: 12,
      testSessions: 4,
      embargoSessions: 2,
      walkForwardWindows: 0,
      parameterVariants: 3,
      costVariants: 2,
      featureRevisionId: 'synthetic-features',
      marketRevisionIds: ['synthetic-market'],
      limitations: ['Short history'],
    },
  ],
}
const evaluation: FinanceResearchEvaluation = {
  evaluationId: 'evaluation-one',
  checksum: 'eval-hash',
  verdict: 'insufficientData',
  verdictReasons: ['sample.insufficient'],
  trainSessions: 12,
  testSessions: 4,
  plan: {
    id: 'plan',
    version: 'v1',
    strategy: { id: 'momentum', version: 'v1' },
    marketRevisionIds: ['synthetic-market'],
    featureRevisionId: 'synthetic-features',
    from: '2020-01-01',
    to: '2020-03-01',
    benchmark: 'buy-and-hold/v1',
    thresholds: { minimumTrainSessions: 126, minimumTestSessions: 40, minimumWalkForwardWindows: 3 },
  },
  primarySplit: {
    train: {},
    test: { netReturn: -0.1, benchmarkReturn: 0, excessReturn: -0.1, maxDrawdown: 0.12 },
    netReturnDegradation: 0,
    drawdownDegradation: 0,
    sharpeDegradation: null,
    benchmarkRelativeDegradation: null,
  },
  parameterSensitivity: {
    variantsEvaluated: 3,
    medianNetReturn: 0,
    minimumNetReturn: 0,
    maximumNetReturn: 0,
    returnStandardDeviation: 0,
    medianDrawdown: 0,
    worstDrawdown: 0,
    percentBeatingBenchmark: 0,
    percentPositive: 0,
    verdict: 'fragileIsolatedPeak',
    points: [],
  },
  costSensitivity: { points: [], estimatedBreakEvenSlippageBps: null, rankingStable: false },
  walkForwardWindows: [],
  walkForwardPositivePercent: 0,
  score: { total: 0, label: 'weakEvidence', components: [] },
  limitations: ['Synthetic short history'],
  selectionGovernance: null,
}
const shadow: FinanceShadowCatalog = {
  generatedAtUtc: date,
  operatingMode: 'RESEARCH',
  observationClass: 'CURRENT EOD / PROSPECTIVE EOD',
  predictions: ['pending', 'evaluated', 'invalidated', 'insufficientData', 'missedProspectiveWindow'].map(
    (state, i) => ({
      predictionId: `shadow-${i}`,
      instrumentId: 'synthetic-id',
      symbol: 'TEST',
      sessionDate: '2026-11-27',
      provider: 'synthetic-provider',
      sourceRevisionId: 'synthetic-source',
      observationKnowledgeUtc: date,
      knowledgeCutoffUtc: date,
      featureRevisionId: 'synthetic-features',
      strategyId: 'momentum',
      strategyVersion: 'v1',
      parameterFingerprint: 'synthetic-params',
      signal: 'TargetLong',
      horizon: 'next-session',
      createdAtUtc: date,
      state: state as FinanceShadowCatalog['predictions'][number]['state'],
      operatingMode: 'RESEARCH',
      reasonCodes: ['Synthetic boundary case'],
    }),
  ),
  total: 80,
  pending: 1,
  evaluated: 1,
  insufficient: 1,
  missed: 1,
  evidenceMaturity: 'EARLY',
}
const choose = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })
async function selectExperiment() {
  choose('Typ av resultat', 'hypothesis')
  await screen.findByLabelText('Hypotes')
  choose('Hypotes', 'h-one')
  await screen.findByLabelText('Bevarat experiment')
  choose('Bevarat experiment', 'e-one')
}
beforeEach(() => {
  vi.spyOn(api, 'getFinanceBacktests').mockResolvedValue(backtests)
  vi.spyOn(api, 'getFinanceBacktest').mockResolvedValue(backtest)
  vi.spyOn(api, 'getFinanceAutonomousResearch').mockResolvedValue(hypotheses)
  vi.spyOn(api, 'getFinanceHypothesisExperiments').mockResolvedValue(history)
  vi.spyOn(api, 'getFinanceRobustness').mockResolvedValue(robustness)
  vi.spyOn(api, 'getFinanceResearchEvaluation').mockResolvedValue(evaluation)
  vi.spyOn(api, 'getFinanceResearchRun').mockResolvedValue({
    runId: 'research-one',
    state: 'failed',
    failureReason: 'research.run.interruptedBeforeCompletion',
    recoveryStatus: 'RECOVERED_AFTER_RESTART',
    experiments: [experiment],
  })
  vi.spyOn(api, 'getFinanceShadow').mockResolvedValue(shadow)
})
afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('bounded analysis journey', () => {
  test('is visible but reads nothing before selection; selecting a strategy lazily reads its exact native result', async () => {
    render(<FinanceAnalysisResults observationStale={false} />)
    expect(screen.getByRole('heading', { name: 'Analysresultat' })).toBeVisible()
    expect(api.getFinanceBacktests).not.toHaveBeenCalled()
    expect(api.getFinanceAutonomousResearch).not.toHaveBeenCalled()
    expect(api.getFinanceShadow).not.toHaveBeenCalled()
    choose('Typ av resultat', 'historical')
    await screen.findByLabelText('Strategikörning')
    expect(api.getFinanceBacktest).not.toHaveBeenCalled()
    choose('Strategikörning', 'one')
    const result = await screen.findByRole('article', { name: 'Valt historiskt resultat' })
    expect(result).toHaveTextContent('-10.00 %')
    expect(result).toHaveTextContent('0.00 %')
    expect(result).toHaveTextContent('momentum · v1')
    expect(result).toHaveTextContent('Stickprovets tillräcklighet bedöms inte')
    expect(result).toHaveTextContent('Dataklass (syntetiskt test eller verklig marknadsdata) anges inte')
    expect(result).toHaveTextContent('Synthetic short history')
    expect(api.getFinanceBacktest).toHaveBeenCalledWith('one', expect.any(AbortSignal))
  })
  test.each(['runId', 'checksum'] as const)('rejects a backtest %s mismatch', async key => {
    vi.mocked(api.getFinanceBacktest).mockResolvedValue({ ...backtest, [key]: 'other' })
    render(<FinanceAnalysisResults observationStale={false} />)
    choose('Typ av resultat', 'historical')
    await screen.findByLabelText('Strategikörning')
    choose('Strategikörning', 'one')
    await screen.findByText(/Kunde inte läsa strategiresultat/)
    expect(screen.queryByRole('article')).not.toBeInTheDocument()
  })
  test('distinguishes failed catalog from empty and retries without losing the coverage stale warning', async () => {
    vi.mocked(api.getFinanceBacktests)
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValue({ ...backtests, runs: [] })
    render(<FinanceAnalysisResults observationStale />)
    choose('Typ av resultat', 'historical')
    await screen.findByText(/Kunde inte läsa strategikatalog/)
    expect(screen.queryByText('Inga historiska strategiresultat finns.')).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Försök igen: strategikatalog' }))
    await screen.findByText('Inga historiska strategiresultat finns.')
    expect(screen.getByText(/Marknadsöversikten visar äldre data/)).toBeVisible()
  })
  test('retains an explicitly stale result on failed refresh and clears the warning after retry', async () => {
    vi.mocked(api.getFinanceBacktest)
      .mockResolvedValueOnce(backtest)
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValue(backtest)
    render(<FinanceAnalysisResults observationStale={false} />)
    choose('Typ av resultat', 'historical')
    await screen.findByLabelText('Strategikörning')
    choose('Strategikörning', 'one')
    await screen.findByRole('article')
    fireEvent.click(screen.getByRole('button', { name: 'Uppdatera strategiresultat' }))
    await screen.findByText(/Kunde inte läsa strategiresultat/)
    expect(screen.getByText(/Visar senast hämtade strategiresultat/)).toBeVisible()
    expect(screen.getByRole('article')).toHaveTextContent('-10.00 %')
    fireEvent.click(screen.getByRole('button', { name: 'Försök igen: strategiresultat' }))
    await waitFor(() => expect(screen.queryByText(/Visar senast hämtade strategiresultat/)).not.toBeInTheDocument())
  })
  test('selection change cancels a slow result and cannot show the previous strategy evidence', async () => {
    let resolve!: (value: FinanceBacktestResult) => void
    vi.mocked(api.getFinanceBacktest)
      .mockImplementationOnce(
        () =>
          new Promise(done => {
            resolve = done
          }),
      )
      .mockRejectedValueOnce(new Error('missing'))
    render(<FinanceAnalysisResults observationStale={false} />)
    choose('Typ av resultat', 'historical')
    await screen.findByLabelText('Strategikörning')
    choose('Strategikörning', 'one')
    await waitFor(() => expect(api.getFinanceBacktest).toHaveBeenCalledTimes(1))
    const signal = vi.mocked(api.getFinanceBacktest).mock.calls[0][1]
    choose('Strategikörning', 'two')
    await screen.findByText(/Kunde inte läsa strategiresultat/)
    await act(async () => resolve(backtest))
    expect(signal?.aborted).toBe(true)
    expect(screen.queryByRole('article')).not.toBeInTheDocument()
  })
  test('follows exact hypothesis, retained rejected experiment, evaluation and failed run evidence', async () => {
    render(<FinanceAnalysisResults observationStale={false} />)
    await selectExperiment()
    await screen.findByText('Otillräckligt underlag · 2020-01-01 – 2020-03-01')
    const article = screen.getByRole('article', { name: 'Valt hypotesresultat' })
    expect(article).toHaveTextContent('Avvisad')
    expect(article).toHaveTextContent('buy-and-hold/v1: 0.00 %')
    expect(article).toHaveTextContent('12 / 4')
    expect(article).toHaveTextContent('126 / 40 sessioner')
    expect(article).toHaveTextContent('Saknas för äldre post')
    expect(article).toHaveTextContent('Detta bevisar inte att en modell har lärt sig')
    expect(api.getFinanceHypothesisExperiments).toHaveBeenCalledWith('h-one', 0, expect.any(AbortSignal))
    expect(api.getFinanceResearchEvaluation).toHaveBeenCalledWith('evaluation-one', expect.any(AbortSignal))
    expect(api.getFinanceBacktest).not.toHaveBeenCalled()
    expect(api.getFinanceResearchRun).not.toHaveBeenCalled()
    fireEvent.click(screen.getByText('Bevarade forskningskörningar'))
    choose('Forskningskörning', 'research-one')
    await screen.findByText('research.run.interruptedBeforeCompletion')
    expect(screen.getByText('Misslyckad')).toBeVisible()
  })
  test('does not join a different hypothesis with the same family or strategy', async () => {
    vi.mocked(api.getFinanceHypothesisExperiments).mockResolvedValue({
      ...history,
      experiments: [{ ...experiment, hypothesisId: 'h-two' }],
    })
    render(<FinanceAnalysisResults observationStale={false} />)
    choose('Typ av resultat', 'hypothesis')
    await screen.findByLabelText('Hypotes')
    choose('Hypotes', 'h-one')
    await screen.findByText(/Kunde inte läsa hypoteshistorik/)
    expect(screen.queryByLabelText('Bevarat experiment')).not.toBeInTheDocument()
    expect(api.getFinanceResearchEvaluation).not.toHaveBeenCalled()
  })
  test('does not substitute another evaluation with the same strategy for a missing exact ID', async () => {
    vi.mocked(api.getFinanceRobustness).mockResolvedValue({
      ...robustness,
      evaluations: [{ ...robustness.evaluations[0], evaluationId: 'other' }],
    })
    render(<FinanceAnalysisResults observationStale={false} />)
    await selectExperiment()
    await screen.findByText(/Den refererade utvärderingen saknas/)
    expect(api.getFinanceResearchEvaluation).not.toHaveBeenCalled()
    expect(screen.queryByText('Testdel efter modellkostnader')).not.toBeInTheDocument()
  })
  test.each(['checksum', 'marketRevisionIds', 'strategyVersion'])(
    'hides mismatched native evaluation %s',
    async key => {
      const changed = structuredClone(evaluation)
      if (key === 'checksum') changed.checksum = 'other'
      if (key === 'marketRevisionIds') changed.plan.marketRevisionIds = ['other']
      if (key === 'strategyVersion') changed.plan.strategy.version = 'other'
      vi.mocked(api.getFinanceResearchEvaluation).mockResolvedValue(changed)
      render(<FinanceAnalysisResults observationStale={false} />)
      await selectExperiment()
      await screen.findByText(/Kunde inte läsa hypotesutvärdering/)
      expect(screen.queryByText('Testdel efter modellkostnader')).not.toBeInTheDocument()
    },
  )
  test('retained run must contain the selected experiment', async () => {
    vi.mocked(api.getFinanceResearchRun).mockResolvedValue({
      runId: 'research-one',
      state: 'completed',
      failureReason: null,
      recoveryStatus: 'NONE',
      experiments: [],
    })
    render(<FinanceAnalysisResults observationStale={false} />)
    await selectExperiment()
    fireEvent.click(screen.getByText('Bevarade forskningskörningar'))
    choose('Forskningskörning', 'research-one')
    await screen.findByText(/Kunde inte läsa forskningskörning/)
    expect(screen.queryByText('Körningsstatus')).not.toBeInTheDocument()
  })
  test('empty hypotheses and history remain no-result states', async () => {
    vi.mocked(api.getFinanceAutonomousResearch)
      .mockResolvedValueOnce({ ...hypotheses, hypotheses: [] })
      .mockResolvedValue(hypotheses)
    vi.mocked(api.getFinanceHypothesisExperiments).mockResolvedValue({ ...history, total: 0, experiments: [] })
    render(<FinanceAnalysisResults observationStale={false} />)
    choose('Typ av resultat', 'hypothesis')
    await screen.findByText('Inga bevarade hypoteser finns.')
    fireEvent.click(screen.getByRole('button', { name: 'Uppdatera hypoteser' }))
    await screen.findByLabelText('Hypotes')
    choose('Hypotes', 'h-one')
    await screen.findByText('Inget bevarat resultat för den valda hypotesen.')
    expect(api.getFinanceResearchEvaluation).not.toHaveBeenCalled()
  })
  test('pages retained attempts explicitly without treating one page as all history', async () => {
    vi.mocked(api.getFinanceHypothesisExperiments)
      .mockResolvedValueOnce({ ...history, total: 26 })
      .mockResolvedValueOnce({ ...history, offset: 25, total: 26, experiments: [] })
    render(<FinanceAnalysisResults observationStale={false} />)
    await selectExperiment()
    fireEvent.click(screen.getByRole('button', { name: 'Äldre experiment' }))
    await screen.findByText(/26 bevarade experiment. Visar 0 från position 26/)
    expect(api.getFinanceHypothesisExperiments).toHaveBeenLastCalledWith('h-one', 25, expect.any(AbortSignal))
    expect(screen.queryByRole('article')).not.toBeInTheDocument()
  })
  test.each([
    ['shadow-0', 'Väntar på utfall', 'Väntar på framtida underlag'],
    ['shadow-1', 'Utvärderad', 'postens nettoresultat, kostnader och benchmark exponeras inte'],
    ['shadow-2', 'Ogiltigförklarad', 'inget användbart utvärderat resultat'],
    ['shadow-3', 'Otillräckligt underlag', 'inget användbart utvärderat resultat'],
    ['shadow-4', 'Förhandsfönstret missades', 'inget användbart utvärderat resultat'],
  ])('keeps prospective %s distinct from simulation and audited evidence', async (id, status, explanation) => {
    render(<FinanceAnalysisResults observationStale={false} />)
    choose('Typ av resultat', 'prospective')
    await screen.findByLabelText('Prospektiv post')
    choose('Prospektiv post', id)
    const article = screen.getByRole('article')
    expect(within(article).getByRole('heading')).toHaveTextContent(status)
    expect(article).toHaveTextContent(explanation)
    expect(article).toHaveTextContent('dataklass (test eller verklig data) kan inte fastställas')
    expect(screen.getByText(/Äldre poster är inte auditverifierade/)).toBeVisible()
    expect(screen.getByText(/Visar 5 av 80 poster/)).toBeVisible()
    expect(api.getFinanceBacktest).not.toHaveBeenCalled()
  })
  test('empty prospective catalog does not imply evaluated outcomes', async () => {
    vi.mocked(api.getFinanceShadow).mockResolvedValue({ ...shadow, predictions: [], total: 0 })
    render(<FinanceAnalysisResults observationStale={false} />)
    choose('Typ av resultat', 'prospective')
    await screen.findByText('Inga prospektiva poster finns i denna vy.')
    expect(screen.queryByRole('article')).not.toBeInTheDocument()
  })
  test('new API wrappers use encoded read-only paths, existing access headers and no-store', async () => {
    vi.restoreAllMocks()
    const fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => ({}) })
    vi.stubGlobal('fetch', fetch)
    await api.getFinanceHypothesisExperiments('h/a', 25)
    await api.getFinanceResearchRun('run/a')
    await api.getFinanceResearchEvaluation('eval/a')
    expect(fetch.mock.calls.map(call => call[0])).toEqual([
      '/api/v1/modules/finance/research/autonomous/experiments?hypothesis=h%2Fa&offset=25&limit=25',
      '/api/v1/modules/finance/research/autonomous/runs/run%2Fa',
      '/api/v1/modules/finance/robustness/eval%2Fa',
    ])
    fetch.mock.calls.forEach(call => {
      expect(call[1].cache).toBe('no-store')
      expect(call[1].method).toBeUndefined()
    })
  })
})
