import { useState } from 'react'
import { getFinanceLearning } from '../api'
import { BBButton, BBSelect } from '../components'
import { Field, ReadStatus, Limitations, percent, time, stateLabel } from './FinanceAnalysisResults'
import type { FinanceLearningAttempt, FinanceLearningEvaluation, FinanceLearningSource } from './financeLearningTypes'
import { useFinanceResultRead } from './useFinanceResultRead'

const labels: Record<string, string> = {
  Uninitialized: 'Ingen registrerad forskning',
  Ready: 'Redo, inget nytt resultat',
  Reserved: 'Reserverad, inget bekräftat svar',
  ReservedInference: 'Reserverad, inget bekräftat svar',
  ReservedEvaluation: 'Utvärdering reserverad',
  AwaitingProposal: 'Väntar på förslag',
  Running: 'Pågår',
  Completed: 'Slutförd',
  Failed: 'Misslyckad',
  Stopped: 'Stoppad',
  Indeterminate: 'Okänt utfall efter avbrott',
  Evaluated: 'Historiskt utvärderad',
  Admitted: 'Förslag antaget för utvärdering',
  Rejected: 'Avvisad',
  NoUsefulProposal: 'Inget användbart förslag',
  BudgetExceeded: 'Forskningsbudgeten förbrukad',
  Duplicate: 'Samma förslag återkom',
  Enrolled: 'Registrerad',
  InvocationReserved: 'Anrop reserverat',
  Started: 'Utvärdering startad',
  ExposureUnknown: 'Tidigare exponering okänd',
  ExposureConsumed: 'Underlaget redan använt',
}
const label = (value: string) => labels[value] ?? stateLabel(value.charAt(0).toLowerCase() + value.slice(1))
const kinds = { finite: 'Ändlig session', recurring: 'Återkommande forskning', historical: 'Historisk forskning' }

function Evaluation({ value }: { value: FinanceLearningEvaluation | null }) {
  if (!value) return <p>Ingen bevarad utvärdering är kopplad till detta försök. Nyttan kan inte avgöras.</p>
  return (
    <div>
      <h4>{label(value.verdict)}</h4>
      <p>Bevarad deterministisk historisk utvärdering. Detta är inte ett verkligt framtida utfall.</p>
      <dl className="finance-details">
        <Field name="Fast referens: validering minus benchmark">{percent(value.referenceValidationExcessReturn)}</Field>
        <Field name="Tränings- / testsessioner">
          {value.trainSessions} / {value.testSessions}
        </Field>
        <Field name="Urvalsbedömning">{value.selection ? label(value.selection) : 'Saknas'}</Field>
      </dl>
      <p>
        Referensmåttet gäller utvecklingsunderlaget, inte vald vinnare eller slutlig holdout. Ett positivt värde bevisar
        inte en användbar strategi.
      </p>
      <Limitations values={[...value.reasons, ...value.limitations]} />
      <details>
        <summary>Utvärderingens identitet</summary>
        <p>
          {value.evaluationId} · {value.checksum}
        </p>
      </details>
    </div>
  )
}

function Source({ value }: { value: FinanceLearningSource }) {
  return (
    <details>
      <summary>Plan och källidentiteter</summary>
      <dl className="finance-details">
        <Field name="Plan">
          {value.planId} · {value.planVersion}
        </Field>
        <Field name="Strategi">
          {value.strategy.id} · {value.strategy.version}
        </Field>
        <Field name="Marknadsreferenser i planen">{value.marketRevisionIds.join(', ')}</Field>
        <Field name="Feature-referens i planen">{value.featureRevisionId}</Field>
        <Field name="Instrument">{value.universe.join(', ')}</Field>
        <Field name="Planens period">
          {value.from} – {value.to}
        </Field>
      </dl>
      <p>
        Referenserna gäller denna sparade plan och kan vara kontrollsummor för härlett underlag. De kopplas inte till
        översiktens aktuella datatäckning eller en hypotes via strateginamn.
      </p>
    </details>
  )
}

function Attempt({ value }: { value: FinanceLearningAttempt }) {
  return (
    <article aria-label={`Forskningsförsök ${value.number}`}>
      <h4>
        Försök {value.number}: {label(value.state)}
      </h4>
      <p>
        {value.outcome ? label(value.outcome) : 'Ingen slutsats registrerad'}
        {value.failure ? ` · ${label(value.failure)}` : ''}
      </p>
      {value.question && <p>Föreslagen fråga: {value.question}</p>}
      {value.rationale && <p>Förslagets motivering (inte verifierad slutsats): {value.rationale}</p>}
      <Evaluation value={value.evaluation} />
      <Source value={value.source} />
      <h4>Tidigare evidens i detta försöks indata</h4>
      {value.priorEvidence.length === 0 ? (
        <p>
          Ingen tidigare försökshistorik ingick i de sparade indata. Tidigare körningar i sig bevisar inte
          återanvändning.
        </p>
      ) : (
        <>
          <p>Den sparade, identitetsbundna indatan innehåller följande tidigare evidens från samma session/program.</p>
          <ul>
            {value.priorEvidence.map(prior => (
              <li key={prior.iteration}>
                Försök {prior.iteration}: {label(prior.outcome)}. Tillgängligt för nästa försök:{' '}
                {time(prior.availableAtUtc)}. Fast referens minus benchmark:{' '}
                {percent(prior.referenceValidationExcessReturn)}.
              </li>
            ))}
          </ul>
          <p>
            {value.responseChecksum
              ? 'Ett svar finns registrerat för detta försök. Sambandet visar vilken historik som fanns i indatan; kausal användning eller förbättring är inte belagd.'
              : 'Inget svar är bekräftat. Sparad indata bevisar inte att en modell tog emot eller använde historiken.'}
          </p>
        </>
      )}
      <details>
        <summary>Tider och exakt indata</summary>
        <dl className="finance-details">
          <Field name="Kunskapens cutoff">{time(value.cutoffUtc)}</Field>
          <Field name="Registrerad tillgänglighet">
            {value.availableAtUtc ? time(value.availableAtUtc) : 'Ingen tid registrerad'}
          </Field>
          <Field name="Indatakontrakt">
            {value.inputVersion} · {value.projectionVersion}
          </Field>
          <Field name="Indatans kontrollsumma">{value.inputChecksum}</Field>
          <Field name="Historiens kontrollsumma">{value.historyChecksum}</Field>
          <Field name="Svarets kontrollsumma">{value.responseChecksum ?? 'Saknas'}</Field>
        </dl>
      </details>
    </article>
  )
}

export function FinanceLearning() {
  const [enabled, setEnabled] = useState(false)
  const [selected, setSelected] = useState('')
  const [attemptNumber, setAttemptNumber] = useState('')
  const read = useFinanceResultRead(enabled ? 'learning-v1' : null, getFinanceLearning)
  const session = read.value?.sessions.find(item => item.id === selected)
  const attempt = session?.attempts.find(item => String(item.number) === attemptNumber)
  return (
    <section className="finance-panel finance-panel--wide finance-analysis" aria-labelledby="finance-learning-title">
      <header>
        <div>
          <p className="finance-eyebrow">Bevarad forskning</p>
          <h3 id="finance-learning-title">Lärande och utvärdering</h3>
        </div>
      </header>
      <p>Se sparade förslag, misslyckade försök och vilken tidigare evidens som faktiskt ingick i senare indata.</p>
      <p>
        Forskningsminne är inte träning av modellvikter. Strateginytta och kausal AI-inlärning är inte fastställda av
        antal försök eller sparade resultat.
      </p>
      <p>
        Prospektiva utfall visas separat under Analysresultat. Äldre poster är inte auditverifierade här; denna vy
        verifierar ingen framtida avkastning.
      </p>
      {!enabled ? (
        <BBButton variant="tertiary" onClick={() => setEnabled(true)}>
          Visa forskningsminne
        </BBButton>
      ) : (
        <ReadStatus read={read} name="forskningsminne" />
      )}
      {read.value && (
        <>
          <p className="muted">Hämtat: {time(read.value.generatedAtUtc)}</p>
          <details>
            <summary>Ursprunglig lärandelogg · {label(read.value.ledger.state)}</summary>
            <p>
              Syntetiskt underlag. Loggen bevisar inte om en verklig lokal modell anropades. En ändlig session nedan kan
              hänvisa till samma utvärdering; det är inte två oberoende resultat.
            </p>
            {read.value.ledger.question && <p>Föreslagen fråga: {read.value.ledger.question}</p>}
            {read.value.ledger.rationale && (
              <p>Förslagets motivering (inte verifierad slutsats): {read.value.ledger.rationale}</p>
            )}
            {read.value.ledger.proposalId && <p>Förslagsidentitet: {read.value.ledger.proposalId}</p>}
            <Evaluation value={read.value.ledger.evaluation} />
            {read.value.ledger.source && <Source value={read.value.ledger.source} />}
            {!read.value.ledger.events.length ? (
              <p>Inga händelser har bevarats i lärandeloggen.</p>
            ) : (
              <ul>
                {read.value.ledger.events.map((event, index) => (
                  <li key={index}>
                    {time(event.atUtc)} · {label(event.outcome)}
                    {event.reason ? ` · ${label(event.reason)}` : ''}
                    {event.failure ? ` · ${label(event.failure)}` : ''}
                  </li>
                ))}
              </ul>
            )}
            <p>
              Upprepade förslag är inte nya försök eller bevis på lärande. En dubblett kan avse en reservation utan
              färdigt resultat.
            </p>
          </details>
          {!read.value.sessions.length ? (
            <p>Inga ändliga, historiska eller återkommande forskningssessioner finns bevarade.</p>
          ) : (
            <>
              <label htmlFor="learning-session">Forskningssession</label>
              <BBSelect
                id="learning-session"
                value={selected}
                onChange={event => {
                  setSelected(event.target.value)
                  setAttemptNumber('')
                }}
              >
                <option value="">Välj forskningssession</option>
                {read.value.sessions.map(item => (
                  <option key={item.id} value={item.id}>
                    {kinds[item.kind]} · {item.kind === 'finite' ? 'Senaste försök: ' : ''}
                    {label(item.state)} · {item.id}
                  </option>
                ))}
              </BBSelect>
              {selected && !session && <p>Den valda sessionen saknas i det hämtade underlaget.</p>}
            </>
          )}
          {session && (
            <>
              <h4>
                {kinds[session.kind]} · {session.kind === 'finite' ? 'Senaste försök: ' : ''}
                {label(session.state)}
              </h4>
              <p>
                {session.dataClass === 'synthetic'
                  ? 'Syntetiskt testunderlag'
                  : session.dataClass === 'realMarketData'
                    ? 'Marknadsdata enligt det validerade forskningskontraktet'
                    : 'Dataklass okänd'}
                .{' '}
                {session.reasonerEvidence === 'modelFreeFixture'
                  ? 'Modellfri testkörning.'
                  : 'Verkligt lokalt modellanrop kan inte fastställas från detta läskontrakt.'}
              </p>
              {session.kind === 'historical' && (
                <p>Importerad historik. Tidigare exponering är okänd; detta är inte oberoende prospektiv evidens.</p>
              )}
              {session.kind === 'recurring' && (
                <p>
                  Prospektivt insamlat underlag gör inte den deterministiska utvärderingen till ett verkligt framtida
                  utfall.
                </p>
              )}
              {session.stopReason && <p>Stopporsak: {label(session.stopReason)}</p>}
              <Limitations values={session.limitations} />
              {!session.attempts.length ? (
                <p>Inga forskningsförsök är registrerade i sessionen.</p>
              ) : (
                <>
                  <label htmlFor="learning-attempt">Forskningsförsök</label>
                  <BBSelect
                    id="learning-attempt"
                    value={attemptNumber}
                    onChange={event => setAttemptNumber(event.target.value)}
                  >
                    <option value="">Välj försök</option>
                    {session.attempts.map(item => (
                      <option key={item.number} value={item.number}>
                        Försök {item.number} · {label(item.outcome ?? item.state)}
                      </option>
                    ))}
                  </BBSelect>
                  {attemptNumber && !attempt && <p>Det valda försöket saknas i det hämtade underlaget.</p>}
                </>
              )}
              {attempt && <Attempt key={`${session.id}:${attempt.number}`} value={attempt} />}
            </>
          )}
        </>
      )}
    </section>
  )
}
