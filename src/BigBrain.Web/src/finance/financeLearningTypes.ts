export type FinanceLearningSource = {
  planId: string
  planVersion: string
  marketRevisionIds: string[]
  featureRevisionId: string
  strategy: { id: string; version: string }
  universe: string[]
  from: string
  to: string
}
export type FinanceLearningEvaluation = {
  evaluationId: string
  checksum: string
  verdict: string
  selection: string | null
  referenceValidationExcessReturn: number | null
  trainSessions: number
  testSessions: number
  reasons: string[]
  limitations: string[]
}
export type FinanceLearningAttempt = {
  number: number
  state: string
  outcome: string | null
  failure: string | null
  cutoffUtc: string
  availableAtUtc: string | null
  inputChecksum: string
  historyChecksum: string
  responseChecksum: string | null
  question: string | null
  rationale: string | null
  inputVersion: string
  projectionVersion: string
  source: FinanceLearningSource
  priorEvidence: {
    iteration: number
    outcome: string
    availableAtUtc: string
    referenceValidationExcessReturn: number | null
  }[]
  evaluation: FinanceLearningEvaluation | null
}
export type FinanceLearningOverview = {
  generatedAtUtc: string
  ledger: {
    state: string
    source: FinanceLearningSource | null
    exposure: string
    proposalId: string | null
    question: string | null
    rationale: string | null
    evaluation: FinanceLearningEvaluation | null
    events: {
      atUtc: string
      outcome: string
      reason: string | null
      failure: string | null
      proposalId: string | null
    }[]
  }
  sessions: {
    id: string
    kind: 'finite' | 'recurring' | 'historical'
    dataClass: 'synthetic' | 'realMarketData'
    reasonerEvidence: 'unknown' | 'modelFreeFixture'
    state: string
    stopReason: string | null
    limitations: string[]
    attempts: FinanceLearningAttempt[]
  }[]
}
