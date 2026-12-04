// Mirrors backend/app/schemas/applicant.py and the parts of schemas/common.py the applicant side uses.
// TODO(Dev A): once Dev B's types/common.ts has the shared models, import them from there and
// delete the "shared models" section below.

// ---------------------------------------------------------------------------
// Shared models (temporary local copy of backend/app/schemas/common.py)
// ---------------------------------------------------------------------------

export type Importance = 'high' | 'medium' | 'low'

export interface CandidateSkill {
  name: string
  category: string
  years: number | null
  evidence: string
  verified: boolean
}

export interface CandidateProfile {
  name: string | null
  headline: string | null
  total_years_experience: number | null
  skills: CandidateSkill[]
  source: 'llm' | 'fallback'
}

export interface JobRequirement {
  name: string
  category: string
  importance: Importance
  required: boolean
  min_years: number | null
  related_skills: string[]
}

export interface JobProfile {
  role_title: string | null
  seniority: string | null
  domain: string | null
  requirements: JobRequirement[]
  source: 'llm' | 'fallback'
}

export interface SkillMatch {
  requirement: string
  skill: string
  evidence: string
  verified: boolean
  importance: Importance
  required: boolean
}

export interface PartialMatch {
  requirement: string
  via_skill: string
  note: string
  importance: Importance
  required: boolean
}

export interface MissingSkill {
  requirement: string
  category: string
  importance: Importance
  required: boolean
}

export interface MatchResult {
  match_score: number
  required_coverage: number
  nice_coverage: number
  have: SkillMatch[]
  partial: PartialMatch[]
  missing: MissingSkill[]
  extra_skills: string[]
}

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
