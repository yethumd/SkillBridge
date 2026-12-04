// Mirrors backend/app/schemas/applicant.py. Shared models come from types/common.ts (Dev B).

import type { CandidateProfile, Importance, JobProfile, MatchResult } from './common'

export type {
  CandidateProfile,
  CandidateSkill,
  Importance,
  JobProfile,
  JobRequirement,
  MatchResult,
  MissingSkill,
  PartialMatch,
  SkillMatch,
} from './common'

// ---------------------------------------------------------------------------
// Applicant models (backend/app/schemas/applicant.py)
// ---------------------------------------------------------------------------

export interface Readiness {
  level: 'apply_now' | 'apply_with_prep' | 'upskill_first'
  label: string
  reason: string
}

export interface GapAnalysis {
  candidate: CandidateProfile
  job: JobProfile
  match: MatchResult
  readiness: Readiness
  summary: string
}

export interface RoadmapRequest {
  job: JobProfile
  match: MatchResult
  timeframe_weeks: number
  hours_per_week: number
}

export interface RoadmapWeek {
  week: number
  focus: string[]
  goals: string[]
  resources: string[]
  milestone: string
}

export interface RoadmapPhase {
  title: string
  skills: string[]
  weeks: number[]
  proof_project: string
  cv_bullet: string
  projected_score: number
  is_capstone: boolean
}

export interface Roadmap {
  target_role: string
  timeframe_weeks: number
  hours_per_week: number
  current_score: number
  target_score: number
  phases: RoadmapPhase[]
  weeks: RoadmapWeek[]
  deferred_skills: string[]
  feasibility_note: string
}

// ---------------------------------------------------------------------------
// Scoring weights: MUST match backend/app/services/matching.py
// (IMPORTANCE_WEIGHT, NICE_TO_HAVE_FACTOR, PARTIAL_CREDIT). Used by the what-if simulator.
// ---------------------------------------------------------------------------

export const IMPORTANCE_WEIGHT: Record<Importance, number> = { high: 3, medium: 2, low: 1 }
export const NICE_TO_HAVE_FACTOR = 0.5
export const PARTIAL_CREDIT = 0.5
