import { useCallback, useState, type ReactNode } from 'react'
import {
  getFinanceAutonomousResearch,
  getFinanceBacktest,
  getFinanceBacktests,
  getFinanceHypothesisExperiments,
  getFinanceResearchEvaluation,
  getFinanceResearchRun,
  getFinanceRobustness,
  getFinanceShadow,
} from '../api'
import { BBButton, BBLoadingIndicator, BBSelect } from '../components'
import type { FinanceBacktestRunSummary, FinanceRobustnessCatalog } from '../types'
import type { FinanceResearchExperiment } from './financeResultTypes'
import { useFinanceResultRead } from './useFinanceResultRead'

export { Field, ReadStatus, Limitations, percent, time, stateLabel }

const percent = (value: number | null | undefined) =>
  typeof value === 'number' && Number.isFinite(value) ? `${(value * 100).toFixed(2)} %` : 'Saknas'
const time = (value: string) => new Date(value).toLocaleString('sv-SE')
const states: Record<string, string> = {
  pending: 'Väntar på utfall',
  evaluated: 'Utvärderad',
  invalidated: 'Ogiltigförklarad',
  insufficientData: 'Otillräckligt underlag',
  missedProspectiveWindow: 'Förhandsfönstret missades',
  completed: 'Slutförd',
  failed: 'Misslyckad',
  rejected: 'Avvisad',
  inconclusive: 'Ingen säker slutsats',
  notEvaluable: 'Kan inte utvärderas',
  promising: 'Lovande, kräver mer evidens',
  challenger: 'Utmanare, kräver mer evidens',
  fragile: 'Känsligt resultat',
  mixed: 'Blandat resultat',
  moreRobust: 'Mer robust i detta test',
  pass: 'Godkända kontroller',
  fail: 'Underkända kontroller',
}
const stateLabel = (value: string) => states[value] ?? value
const sameIds = (a: string[], b: string[]) =>
  a.length === b.length && [...a].sort().every((id, i) => id === [...b].sort()[i])

function Field({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{children}</dd>
    </div>
  )
}
function ReadStatus({
  read,
  name,
}: {
  read: { loading: boolean; failed: boolean; stale: boolean; retry: () => void }
  name: string
}) {
  return (
    <div aria-busy={read.loading}>
      {read.loading && <BBLoadingIndicator compact label={`Hämtar ${name}`} />}
      {read.failed && <p role="alert">Kunde inte läsa {name}. Ingen ny slutsats kan visas.</p>}
      {read.stale && <p role="status">Visar senast hämtade {name}; aktualiteten är inte bekräftad.</p>}
      <BBButton variant="tertiary" disabled={read.loading} onClick={read.retry}>
        {read.failed ? `Försök igen: ${name}` : `Uppdatera ${name}`}
      </BBButton>
    </div>
  )
}
function EvidenceBoundary() {
  return (
    <p className="finance-safety-copy">
      Dataklass (syntetiskt test eller verklig marknadsdata) anges inte i detta resultatkontrakt. Klassningen kan inte
      hämtas från dagens bevakningslista. Resultatet är historisk simulering, inte ett verkligt utfall.
    </p>
  )
}
function Limitations({ values }: { values: string[] }) {
  return (
    <div className="finance-limitations">
      <strong>Begränsningar</strong>
      {values.length ? (
        <ul>
          {values.map((value, i) => (
            <li key={i}>{value}</li>
          ))}
        </ul>
      ) : (
        <p>Inga begränsningar angivna; det bevisar inte att underlaget är tillräckligt.</p>
      )}
    </div>
  )
}

function BacktestDetail({ run }: { run: FinanceBacktestRunSummary }) {
  const load = useCallback(
    async (signal: AbortSignal) => {
      const result = await getFinanceBacktest(run.runId, signal)
      if (result.runId !== run.runId || result.checksum !== run.checksum) throw new Error('Result identity mismatch')
      return result
    },
    [run.runId, run.checksum],
  )
  const read = useFinanceResultRead(`${run.runId}:${run.checksum}`, load)
  return (
    <>
      <ReadStatus read={read} name="strategiresultat" />
      {read.value && (
        <article aria-label="Valt historiskt resultat">
          <h4>
            {run.strategyId} · {run.strategyVersion}
          </h4>
          <p>
            {stateLabel(run.status)} · {run.from} – {run.to}
          </p>
          <dl className="finance-details">
            <Field name="Avkastning efter modellkostnader">{percent(run.netReturn)}</Field>
            <Field name="Benchmarkavkastning">{percent(run.benchmarkReturn)}</Field>
            <Field name="Skillnad mot benchmark">{percent(run.excessReturn)}</Field>
            <Field name="Största simulerade nedgång">{percent(run.maxDrawdown)}</Field>
            <Field name="Antal affärer">{run.trades}</Field>
            <Field name="Kostnadsmodell">{run.costModel}</Field>
          </dl>
          <p>
            Stickprovets tillräcklighet bedöms inte av detta backtest. Antal affärer och positiv avkastning räcker inte
            för en slutsats om framtiden. Benchmarkens identitet saknas i sammanfattningen.
          </p>
          <EvidenceBoundary />
          <Limitations values={run.limitations} />
          <details>
            <summary>Källa och resultatidentitet</summary>
            <dl className="finance-details">
              <Field name="Resultat">{run.runId}</Field>
              <Field name="Kontrollsumma">{run.checksum}</Field>
              <Field name="Källrevisioner">{run.marketRevisionIds.join(', ') || 'Saknas'}</Field>
              <Field name="Featureversion">{run.featureRevisionId}</Field>
              <Field name="Simulering / storleksmodell">
                {run.simulationModel} / {run.sizingPolicy}
              </Field>
              <Field name="Kostnadseffekt på avkastningen">{percent(run.costImpact)}</Field>
            </dl>
          </details>
        </article>
      )}
    </>
  )
}
function HistoricalResults() {
  const read = useFinanceResultRead('backtests', getFinanceBacktests)
  const [selected, setSelected] = useState('')
  const run = read.value?.runs.find(item => item.runId === selected)
  return (
    <>
      <p>Välj en befintlig strategikörning. Resultaten gäller dess egna datum och källrevisioner.</p>
      <ReadStatus read={read} name="strategikatalog" />
      {read.value && (
        <>
          <p className="muted">Katalog hämtad: {time(read.value.generatedAtUtc)}</p>
          {!read.value.runs.length ? (
            <p>Inga historiska strategiresultat finns.</p>
          ) : (
            <>
              <label htmlFor="analysis-backtest">Strategikörning</label>
              <BBSelect id="analysis-backtest" value={selected} onChange={event => setSelected(event.target.value)}>
                <option value="">Välj strategikörning</option>
                {read.value.runs.map(item => (
                  <option key={item.runId} value={item.runId}>
                    {item.strategyId} {item.strategyVersion} · {item.from} – {item.to} · {item.runId}
                  </option>
                ))}
              </BBSelect>
              {selected && !run && <p>Den valda körningen finns inte i den hämtade katalogen.</p>}
              {run && <BacktestDetail key={run.runId} run={run} />}
            </>
          )}
        </>
      )}
    </>
  )
}

function RetainedRun({ runId, experimentId }: { runId: string; experimentId: string }) {
  const load = useCallback(
    async (signal: AbortSignal) => {
      const result = await getFinanceResearchRun(runId, signal)
      if (result.runId !== runId || !result.experiments.some(item => item.experimentId === experimentId))
        throw new Error('Run membership mismatch')
      return result
    },
    [runId, experimentId],
  )
  const read = useFinanceResultRead(`${runId}:${experimentId}`, load)
  return (
    <>
      <ReadStatus read={read} name="forskningskörning" />
      {read.value && (
        <dl className="finance-details">
          <Field name="Körning">{read.value.runId}</Field>
          <Field name="Körningsstatus">{stateLabel(read.value.state)}</Field>
          <Field name="Orsak vid körningsfel">{read.value.failureReason ?? 'Ingen angiven'}</Field>
          <Field name="Återhämtning">{read.value.recoveryStatus}</Field>
        </dl>
      )}
    </>
  )
}
function ExperimentEvaluation({
  experiment,
  catalog,
}: {
  experiment: FinanceResearchExperiment
  catalog: FinanceRobustnessCatalog | null
}) {
  const [runId, setRunId] = useState('')
  const summary = catalog?.evaluations.find(item => item.evaluationId === experiment.robustnessEvaluationId)
  const compatible =
    summary &&
    summary.featureRevisionId === experiment.featureRevisionId &&
    sameIds(summary.marketRevisionIds, experiment.marketRevisionIds)
  const checksum = compatible ? summary.checksum : null
  const load = useCallback(
    async (signal: AbortSignal) => {
      const result = await getFinanceResearchEvaluation(experiment.robustnessEvaluationId, signal)
      if (
        result.evaluationId !== experiment.robustnessEvaluationId ||
        result.checksum !== checksum ||
        result.plan.featureRevisionId !== experiment.featureRevisionId ||
        !sameIds(result.plan.marketRevisionIds, experiment.marketRevisionIds) ||
        result.plan.strategy.id !== summary?.strategyId ||
        result.plan.strategy.version !== summary?.strategyVersion
      )
        throw new Error('Evaluation lineage mismatch')
      return result
    },
    [experiment, checksum, summary],
  )
  const read = useFinanceResultRead(checksum ? `${experiment.experimentId}:${checksum}` : null, load)
  const result = read.value
  const runIds = [...new Set([...(experiment.runIds ?? []), ...(experiment.runId ? [experiment.runId] : [])])]
  return (
    <article aria-label="Valt hypotesresultat">
      <h4>{stateLabel(experiment.verdict)}</h4>
      <p>
        Experiment: {stateLabel(experiment.state)}. {experiment.rejectionReason ?? 'Ingen avvisningsorsak angiven.'}
      </p>
      <p>
        Bevarad historisk evidens: även avvisade och osäkra försök räknas. Detta bevisar inte att en modell har lärt sig
        eller att en strategi har godkänts.
      </p>
      <dl className="finance-details">
        <Field name="Försök i familjen">{experiment.familyAttemptCount}</Field>
        <Field name="Försök i detta experiment">{experiment.attemptCount ?? 'Saknas för äldre post'}</Field>
        <Field name="Vetenskapliga kontroller">{stateLabel(experiment.integrity.state)}</Field>
        <Field name="Evidensens cutoff">{time(experiment.knowledgeCutoffUtc)}</Field>
      </dl>
      {!compatible && (
        <p>
          Den refererade utvärderingen saknas eller har motstridig källidentitet. Inga andra strategiresultat ersätter
          den.
        </p>
      )}
      {compatible && <ReadStatus read={read} name="hypotesutvärdering" />}
      {result && (
        <>
          <h4>
            {result.plan.strategy.id} · {result.plan.strategy.version}
          </h4>
          <p>
            {stateLabel(result.verdict)} · {result.plan.from} – {result.plan.to}
          </p>
          <dl className="finance-details">
            <Field name="Testdel efter modellkostnader">{percent(result.primarySplit.test.netReturn)}</Field>
            <Field name="Benchmark i testdelen">
              {result.plan.benchmark}: {percent(result.primarySplit.test.benchmarkReturn)}
            </Field>
            <Field name="Skillnad mot benchmark i testdelen">{percent(result.primarySplit.test.excessReturn)}</Field>
            <Field name="Största nedgång i testdelen">{percent(result.primarySplit.test.maxDrawdown)}</Field>
            <Field name="Tränings- / testsessioner">
              {result.trainSessions} / {result.testSessions}
            </Field>
            <Field name="Minimikrav i planen">
              {result.plan.thresholds.minimumTrainSessions} / {result.plan.thresholds.minimumTestSessions} sessioner;{' '}
              {result.plan.thresholds.minimumWalkForwardWindows} rullande testfönster
            </Field>
            <Field name="Rullande testfönster">{result.walkForwardWindows.length}</Field>
            <Field name="Experimentets kostnadsmodell">{experiment.costModel}</Field>
          </dl>
          <p>Testdelen är historisk. Den är inte automatiskt en orörd slutlig holdout eller ett framtida utfall.</p>
          <Limitations values={[...result.verdictReasons, ...result.limitations]} />
          <details>
            <summary>Urval, kostnadskänslighet och källor</summary>
            <dl className="finance-details">
              <Field name="Hypotes / experiment">
                {experiment.hypothesisId} / {experiment.experimentId}
              </Field>
              <Field name="Utvärdering / kontrollsumma">
                {result.evaluationId} / {result.checksum}
              </Field>
              <Field name="Källrevisioner">{result.plan.marketRevisionIds.join(', ') || 'Saknas'}</Field>
              <Field name="Featureversion">{result.plan.featureRevisionId}</Field>
              <Field name="Urvalsbedömning">{result.selectionGovernance?.outcome ?? 'Saknas för denna post'}</Field>
              <Field name="Slutlig holdout">
                {result.selectionGovernance?.finalHoldoutState ?? 'Saknas för denna post'}
              </Field>
              <Field name="Holdout efter modellkostnader">
                {percent(result.selectionGovernance?.selectedHoldoutNetReturn)}
              </Field>
            </dl>
            {result.selectionGovernance && <Limitations values={result.selectionGovernance.reasons} />}
            <ul>
              {result.costSensitivity.points.map((point, i) => (
                <li key={i}>
                  {point.costModel}: {percent(point.netReturn)} efter modellkostnader
                </li>
              ))}
            </ul>
          </details>
        </>
      )}
      <EvidenceBoundary />
      <details>
        <summary>Bevarade forskningskörningar</summary>
        {!runIds.length ? (
          <p>Körningslänk saknas för denna äldre post.</p>
        ) : (
          <>
            <label htmlFor="analysis-research-run">Forskningskörning</label>
            <BBSelect id="analysis-research-run" value={runId} onChange={event => setRunId(event.target.value)}>
              <option value="">Välj bevarad körning</option>
              {runIds.map(id => (
                <option key={id} value={id}>
                  {id}
                </option>
              ))}
            </BBSelect>
            {runIds.includes(runId) && <RetainedRun key={runId} runId={runId} experimentId={experiment.experimentId} />}
          </>
        )}
      </details>
    </article>
  )
}
function HypothesisHistory({ hypothesisId }: { hypothesisId: string }) {
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState('')
  const load = useCallback(
    async (signal: AbortSignal) => {
      const value = await getFinanceHypothesisExperiments(hypothesisId, offset, signal)
      if (value.offset !== offset || value.experiments.some(item => item.hypothesisId !== hypothesisId))
        throw new Error('Hypothesis identity mismatch')
      return value
    },
    [hypothesisId, offset],
  )
  const read = useFinanceResultRead(`${hypothesisId}:${offset}`, load)
  const robustness = useFinanceResultRead('robustness', getFinanceRobustness)
  const experiment = read.value?.experiments.find(item => item.experimentId === selected)
  return (
    <>
      <ReadStatus read={read} name="hypoteshistorik" />
      {read.value && (
        <>
          <p>
            {read.value.total} bevarade experiment. Visar {read.value.experiments.length} från position {offset + 1}.
          </p>
          {!read.value.experiments.length ? (
            <p>Inget bevarat resultat för den valda hypotesen.</p>
          ) : (
            <>
              <label htmlFor="analysis-experiment">Bevarat experiment</label>
              <BBSelect id="analysis-experiment" value={selected} onChange={event => setSelected(event.target.value)}>
                <option value="">Välj experiment</option>
                {read.value.experiments.map(item => (
                  <option key={item.experimentId} value={item.experimentId}>
                    {stateLabel(item.verdict)} · {time(item.createdAtUtc)} · {item.experimentId}
                  </option>
                ))}
              </BBSelect>
            </>
          )}
          <div className="finance-analysis-actions">
            <BBButton
              variant="tertiary"
              disabled={offset === 0 || read.loading}
              onClick={() => {
                setSelected('')
                setOffset(value => Math.max(0, value - 25))
              }}
            >
              Nyare experiment
            </BBButton>
            <BBButton
              variant="tertiary"
              disabled={offset + 25 >= read.value.total || read.loading}
              onClick={() => {
                setSelected('')
                setOffset(value => value + 25)
              }}
            >
              Äldre experiment
            </BBButton>
          </div>
        </>
      )}
      <ReadStatus read={robustness} name="utvärderingskatalog" />
      {experiment && (
        <ExperimentEvaluation key={experiment.experimentId} experiment={experiment} catalog={robustness.value} />
      )}
    </>
  )
}
function HypothesisResults() {
  const read = useFinanceResultRead('hypotheses', getFinanceAutonomousResearch)
  const [selected, setSelected] = useState('')
  const hypothesis = read.value?.hypotheses.find(item => item.hypothesisId === selected)
  return (
    <>
      <p>Följ en sparad hypotes till dess egna experiment och historiska utvärdering.</p>
      <ReadStatus read={read} name="hypoteser" />
      {read.value &&
        (!read.value.hypotheses.length ? (
          <p>Inga bevarade hypoteser finns.</p>
        ) : (
          <>
            <label htmlFor="analysis-hypothesis">Hypotes</label>
            <BBSelect id="analysis-hypothesis" value={selected} onChange={event => setSelected(event.target.value)}>
              <option value="">Välj hypotes</option>
              {read.value.hypotheses.map(item => (
                <option key={item.hypothesisId} value={item.hypothesisId}>
                  {item.explanation} · {item.hypothesisId}
                </option>
              ))}
            </BBSelect>
            {hypothesis && (
              <>
                <p>{hypothesis.explanation}</p>
                <p>
                  Hypotesversion: {hypothesis.version ?? 'Saknas'} · horisont: {hypothesis.horizonSessions} sessioner ·
                  mål: {hypothesis.target}
                </p>
                <HypothesisHistory key={hypothesis.hypothesisId} hypothesisId={hypothesis.hypothesisId} />
              </>
            )}
          </>
        ))}
    </>
  )
}
function ProspectiveResults() {
  const read = useFinanceResultRead('prospective', getFinanceShadow)
  const [selected, setSelected] = useState('')
  const prediction = read.value?.predictions.find(item => item.predictionId === selected)
  return (
    <>
      <p>Prospektiv uppföljning (SHADOW) hålls separat från historisk simulering.</p>
      <p>
        Detta kontrakt saknar revisionsstatus per utfall. Äldre poster är inte auditverifierade här; statusen
        ”Utvärderad” betyder inte oberoende verifierad förhandsprognos.
      </p>
      <ReadStatus read={read} name="prospektiva poster" />
      {read.value && (
        <>
          <p>
            Visar {read.value.predictions.length} av {read.value.total} poster (högst 50). Underlagets mognad:{' '}
            {read.value.evidenceMaturity}; detta är inte ett mått på verifierad träffsäkerhet.
          </p>
          {!read.value.predictions.length ? (
            <p>Inga prospektiva poster finns i denna vy.</p>
          ) : (
            <>
              <label htmlFor="analysis-prediction">Prospektiv post</label>
              <BBSelect id="analysis-prediction" value={selected} onChange={event => setSelected(event.target.value)}>
                <option value="">Välj prospektiv post</option>
                {read.value.predictions.map(item => (
                  <option key={item.predictionId} value={item.predictionId}>
                    {item.symbol} · {item.strategyId} {item.strategyVersion} · {item.sessionDate} ·{' '}
                    {stateLabel(item.state)} · {item.predictionId}
                  </option>
                ))}
              </BBSelect>
            </>
          )}
        </>
      )}
      {prediction && (
        <article aria-label="Vald prospektiv post">
          <h4>
            {prediction.symbol} · {stateLabel(prediction.state)}
          </h4>
          <dl className="finance-details">
            <Field name="Strategi / version">
              {prediction.strategyId} / {prediction.strategyVersion}
            </Field>
            <Field name="Källa">{prediction.provider}</Field>
            <Field name="Signal / horisont">
              {prediction.signal} / {prediction.horizon}
            </Field>
            <Field name="Skapad">{time(prediction.createdAtUtc)}</Field>
            <Field name="Tillgänglig information fram till">{time(prediction.knowledgeCutoffUtc)}</Field>
          </dl>
          <p>
            {prediction.state === 'evaluated'
              ? 'Ett utfall har registrerats, men postens nettoresultat, kostnader och benchmark exponeras inte här.'
              : prediction.state === 'pending'
                ? 'Väntar på framtida underlag. Inget utvärderat resultat visas.'
                : 'Posten ger inget användbart utvärderat resultat i denna vy.'}
          </p>
          <p>
            Stickprovets tillräcklighet och dataklass (test eller verklig data) kan inte fastställas per post i detta
            kontrakt. Inga portföljvinster eller verifierade prospektiva resultat räknas fram.
          </p>
          <Limitations values={prediction.reasonCodes} />
          <details>
            <summary>Prospektiv källevidens</summary>
            <dl className="finance-details">
              <Field name="Prediktion">{prediction.predictionId}</Field>
              <Field name="Källrevision">{prediction.sourceRevisionId}</Field>
              <Field name="Featureversion">{prediction.featureRevisionId}</Field>
              <Field name="Parameteridentitet">{prediction.parameterFingerprint}</Field>
              <Field name="Observation känd">{time(prediction.observationKnowledgeUtc)}</Field>
            </dl>
          </details>
        </article>
      )}
    </>
  )
}

export function FinanceAnalysisResults({ observationStale }: { observationStale: boolean }) {
  const [mode, setMode] = useState('')
  return (
    <section className="finance-panel finance-panel--wide finance-analysis" aria-labelledby="analysis-results-title">
      <header>
        <div>
          <p className="finance-eyebrow">Sparad forskning</p>
          <h3 id="analysis-results-title">Analysresultat</h3>
        </div>
      </header>
      <p>Välj en strategi eller hypotes och se resultat, osäkerhet och bevarad evidens.</p>
      {observationStale && (
        <p role="status">
          Marknadsöversikten visar äldre data. Resultaten nedan hämtas separat och behåller sina egna källor och datum.
        </p>
      )}
      <label htmlFor="analysis-kind">Typ av resultat</label>
      <BBSelect id="analysis-kind" value={mode} onChange={event => setMode(event.target.value)}>
        <option value="">Välj resultattyp</option>
        <option value="historical">Historiska strategier</option>
        <option value="hypothesis">Hypoteser och bevarad utvärdering</option>
        <option value="prospective">Prospektiv uppföljning</option>
      </BBSelect>
      {mode === 'historical' && <HistoricalResults />}
      {mode === 'hypothesis' && <HypothesisResults />}
      {mode === 'prospective' && <ProspectiveResults />}
    </section>
  )
}
