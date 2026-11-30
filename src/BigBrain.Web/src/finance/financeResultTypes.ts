import type { FinanceAutonomousResearch, FinanceRobustnessEvaluation } from '../types'

// Projections of existing Finance GET contracts; no new evidence or identities.
export type FinanceResearchExperiment = NonNullable<FinanceAutonomousResearch['latestRun']>['experiments'][number] & {
  hypothesisId: string
  state: string
  robustnessEvaluationId: string
  createdAtUtc: string
}

export interface FinanceExperimentCatalog {
  generatedAtUtc: string
  offset: number
  limit: number
  total: number
  experiments: FinanceResearchExperiment[]
}

export interface FinanceResearchRun {
  runId: string
  state: string
  failureReason: string | null
  recoveryStatus: string
  experiments: FinanceResearchExperiment[]
}

export type FinanceResearchEvaluation = FinanceRobustnessEvaluation & {
  plan: {
    id: string
    version: string
    strategy: { id: string; version: string }
    marketRevisionIds: string[]
    featureRevisionId: string
    from: string
    to: string
    benchmark: string
    thresholds: { minimumTrainSessions: number; minimumTestSessions: number; minimumWalkForwardWindows: number }
  }
  selectionGovernance: null | {
    outcome: string
    finalHoldoutState: string
    selectedHoldoutNetReturn: number | null
    selectedHoldoutExcessReturn: number | null
    reasons: string[]
  }
}
