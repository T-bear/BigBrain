import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import * as api from '../api'
import { FinanceLearning } from './FinanceLearning'
import type { FinanceLearningOverview } from './financeLearningTypes'

import { learningFixture } from './financeLearningFixture'

beforeEach(() => vi.spyOn(api, 'getFinanceLearning').mockResolvedValue(structuredClone(learningFixture)))
afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})
async function open(number = '1') {
  fireEvent.click(screen.getByRole('button', { name: 'Visa forskningsminne' }))
  fireEvent.change(await screen.findByLabelText('Forskningssession'), { target: { value: 'session-one' } })
  fireEvent.change(screen.getByLabelText('Forskningsförsök'), { target: { value: number } })
  return screen.getByRole('article')
}

test('reads only on request and keeps insufficient negative historical evidence and AI uncertainty explicit', async () => {
  render(<FinanceLearning />)
  expect(api.getFinanceLearning).not.toHaveBeenCalled()
  const attempt = await open()
  expect(screen.getByRole('heading', { name: 'Ändlig session · Senaste försök: Slutförd' })).toBeInTheDocument()
  expect(within(attempt).getByText('Otillräckligt underlag')).toBeInTheDocument()
  expect(within(attempt).getByText('-4.00 %')).toBeInTheDocument()
  expect(within(attempt).getByText('Too few sessions')).toBeInTheDocument()
  expect(within(attempt).getByText(/Ingen tidigare försökshistorik/)).toBeInTheDocument()
  expect(screen.getByText(/Verkligt lokalt modellanrop kan inte fastställas/)).toBeInTheDocument()
  expect(screen.getByText(/Äldre poster är inte auditverifierade/)).toBeInTheDocument()
  expect(within(attempt).getByText(/inte ett verkligt framtida utfall/)).toBeInTheDocument()
})

test('shows exact prior input history with response while declining causal learning or a fabricated second evaluation', async () => {
  render(<FinanceLearning />)
  const attempt = await open('2')
  expect(within(attempt).getByText('Inget användbart förslag')).toBeInTheDocument()
  expect(within(attempt).getByText(/Försök 1: Förslag antaget/)).toHaveTextContent('-4.00 %')
  expect(within(attempt).getByText(/kausal användning eller förbättring är inte belagd/)).toBeInTheDocument()
  expect(within(attempt).getByText('history-one')).toBeInTheDocument()
  expect(within(attempt).getByText('input-two')).toBeInTheDocument()
  expect(within(attempt).queryByText(/native-one/)).not.toBeInTheDocument()
  expect(within(attempt).getByText(/Ingen bevarad utvärdering/)).toBeInTheDocument()
})

test('a reserved input without response does not claim delivery to a model', async () => {
  const value = structuredClone(learningFixture)
  Object.assign(value.sessions[0].attempts[1], {
    state: 'Indeterminate',
    outcome: null,
    responseChecksum: null,
    availableAtUtc: null,
  })
  vi.mocked(api.getFinanceLearning).mockResolvedValue(value)
  render(<FinanceLearning />)
  const attempt = await open('2')
  expect(within(attempt).getByText(/Okänt utfall efter avbrott/)).toBeInTheDocument()
  expect(within(attempt).getByText(/bevisar inte att en modell tog emot/)).toBeInTheDocument()
})

test.each(['historical', 'recurring'] as const)(
  '%s retains the explicit fixture classification and source limits',
  async kind => {
    const value = structuredClone(learningFixture)
    Object.assign(value.sessions[0], {
      kind,
      reasonerEvidence: 'modelFreeFixture',
      limitations: ['Raw prices; no total return'],
    })
    vi.mocked(api.getFinanceLearning).mockResolvedValue(value)
    render(<FinanceLearning />)
    await open()
    expect(screen.getByText(/Syntetiskt testunderlag\. Modellfri testkörning/)).toBeInTheDocument()
    expect(screen.getByText('Raw prices; no total return')).toBeInTheDocument()
    expect(
      screen.getByText(kind === 'historical' ? /Tidigare exponering är okänd/ : /Prospektivt insamlat underlag/),
    ).toBeInTheDocument()
  },
)

test('real market classification does not establish real model invocation or strategy success', async () => {
  const value = structuredClone(learningFixture)
  Object.assign(value.sessions[0], { kind: 'historical', dataClass: 'realMarketData' })
  value.sessions[0].attempts[0].evaluation!.referenceValidationExcessReturn = 0
  vi.mocked(api.getFinanceLearning).mockResolvedValue(value)
  render(<FinanceLearning />)
  const attempt = await open()
  expect(screen.getByText(/Marknadsdata enligt det validerade forskningskontraktet/)).toHaveTextContent(
    'kan inte fastställas',
  )
  expect(within(attempt).getByText('0.00 %')).toBeInTheDocument()
  expect(within(attempt).getByText(/bevisar inte en användbar strategi/)).toBeInTheDocument()
})

test('empty ledger and missing sessions are explicit', async () => {
  vi.mocked(api.getFinanceLearning).mockResolvedValue({ ...learningFixture, sessions: [] })
  render(<FinanceLearning />)
  fireEvent.click(screen.getByRole('button', { name: 'Visa forskningsminne' }))
  expect(await screen.findByText(/Inga ändliga, historiska/)).toBeInTheDocument()
  expect(screen.getByText(/Inga händelser har bevarats/)).toBeInTheDocument()
})

test('failed read retries and failed refresh preserves only explicitly stale evidence', async () => {
  vi.mocked(api.getFinanceLearning).mockRejectedValueOnce(new Error('unavailable'))
  render(<FinanceLearning />)
  fireEvent.click(screen.getByRole('button', { name: 'Visa forskningsminne' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Kunde inte läsa forskningsminne')
  fireEvent.click(screen.getByRole('button', { name: 'Försök igen: forskningsminne' }))
  await screen.findByLabelText('Forskningssession')
  vi.mocked(api.getFinanceLearning).mockRejectedValueOnce(new Error('corrupt'))
  fireEvent.click(screen.getByRole('button', { name: 'Uppdatera forskningsminne' }))
  expect(await screen.findByRole('alert')).toBeInTheDocument()
  expect(screen.getByRole('status')).toHaveTextContent('aktualiteten är inte bekräftad')
})

test('selection changes cannot carry a previous attempt or evaluation into another session', async () => {
  const value = structuredClone(learningFixture)
  value.sessions.push({ ...value.sessions[0], id: 'empty-session', attempts: [] })
  vi.mocked(api.getFinanceLearning).mockResolvedValue(value)
  render(<FinanceLearning />)
  await open()
  fireEvent.change(screen.getByLabelText('Forskningssession'), { target: { value: 'empty-session' } })
  expect(screen.queryByRole('article')).not.toBeInTheDocument()
  expect(screen.getByText(/Inga forskningsförsök är registrerade/)).toBeInTheDocument()
})

test('unmount aborts the pending read', async () => {
  let finish!: (value: FinanceLearningOverview) => void
  vi.mocked(api.getFinanceLearning).mockReturnValue(
    new Promise(resolve => {
      finish = resolve
    }),
  )
  const view = render(<FinanceLearning />)
  fireEvent.click(screen.getByRole('button', { name: 'Visa forskningsminne' }))
  const signal = vi.mocked(api.getFinanceLearning).mock.calls[0][0]
  view.unmount()
  expect(signal?.aborted).toBe(true)
  await act(async () => finish(learningFixture))
})

test('source identities and untrusted rationale are displayed as text without joining current coverage', async () => {
  const value = structuredClone(learningFixture)
  value.sessions[0].attempts[0].rationale = '<img src=x onerror=alert(1)>'
  vi.mocked(api.getFinanceLearning).mockResolvedValue(value)
  render(<FinanceLearning />)
  const attempt = await open()
  expect(within(attempt).getByText('market-one')).toBeInTheDocument()
  expect(within(attempt).getByText('feature-one')).toBeInTheDocument()
  expect(within(attempt).getByText('plan-one · v1')).toBeInTheDocument()
  expect(within(attempt).getByText('momentum · v1')).toBeInTheDocument()
  expect(within(attempt).getByText(/<img src=x onerror=alert\(1\)>/)).toBeInTheDocument()
  expect(within(attempt).queryByRole('img')).not.toBeInTheDocument()
})

test('learning transport uses the versioned GET, no-store and cancellation', async () => {
  vi.restoreAllMocks()
  const fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => learningFixture })
  vi.stubGlobal('fetch', fetch)
  const controller = new AbortController()
  await api.getFinanceLearning(controller.signal)
  expect(fetch).toHaveBeenCalledWith(
    '/api/v1/modules/finance/research/learning',
    expect.objectContaining({ cache: 'no-store', signal: controller.signal }),
  )
  expect(fetch.mock.calls[0][1].method).toBeUndefined()
})
