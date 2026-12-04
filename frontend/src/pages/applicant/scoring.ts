import {
  IMPORTANCE_WEIGHT,
  NICE_TO_HAVE_FACTOR,
  PARTIAL_CREDIT,
  type Importance,
  type MatchResult,
} from '../../types/applicant'

const weight = (importance: Importance, required: boolean) =>
  IMPORTANCE_WEIGHT[importance] * (required ? 1 : NICE_TO_HAVE_FACTOR)

/**
 * Match score if the given gap requirements were learned. Same formula as the backend
 * (services/matching.py): have = full credit, partial = half, missing = none.
 */
export function simulateScore(match: MatchResult, learned: ReadonlySet<string>): number {
  let earned = 0
  let total = 0
  for (const h of match.have) {
    const w = weight(h.importance, h.required)
    earned += w
    total += w
  }
  for (const p of match.partial) {
    const w = weight(p.importance, p.required)
    earned += learned.has(p.requirement) ? w : w * PARTIAL_CREDIT
    total += w
  }
  for (const m of match.missing) {
    const w = weight(m.importance, m.required)
    if (learned.has(m.requirement)) earned += w
    total += w
  }
  return total ? Math.min(100, Math.round((100 * earned) / total)) : 0
}

export function scoreTone(score: number): 'good' | 'ok' | 'low' {
  if (score >= 75) return 'good'
  if (score >= 50) return 'ok'
  return 'low'
}
