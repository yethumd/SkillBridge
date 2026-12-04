// Mirrors backend/app/schemas/common.py (and schemas/files.py). Keep the two in sync.

// ---------------------------------------------------------------------------
// API envelope
// ---------------------------------------------------------------------------

export interface ResponseMeta {
  status: 'ok' | 'degraded'
  warnings: string[]
  llm_calls: number
}

export interface ApiResponse<T> {
  data: T
  meta: ResponseMeta
}

/** GET /api/health (not wrapped in the envelope). */
export interface Health {
  status: 'ok'
  model: string
  llm_reachable: boolean
  chaos_mode: 'off' | 'bad_json' | 'timeout' | 'down'
}

// ---------------------------------------------------------------------------
// Profiles
// ---------------------------------------------------------------------------

export type Importance = 'high' | 'medium' | 'low'
export type Source = 'llm' | 'fallback'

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
  source: Source
}

export interface JobRequirement {
  name: string
  category: string
  importance: Importance
  required: boolean
  min_years: number | null
  alternatives: string[] // other options that fully satisfy it ("FastAPI or Django")
  related_skills: string[]
}

export interface JobProfile {
  role_title: string | null
  seniority: string | null
  domain: string | null
  requirements: JobRequirement[]
  source: Source
}

// ---------------------------------------------------------------------------
// Matching result (calculated in code on the backend)
// ---------------------------------------------------------------------------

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
  match_score: number // 0-100
  required_coverage: number // 0-100, % of must-haves covered
  nice_coverage: number // 0-100, % of nice-to-haves covered
  have: SkillMatch[]
  partial: PartialMatch[]
  missing: MissingSkill[]
  extra_skills: string[]
}

// ---------------------------------------------------------------------------
// Files
// ---------------------------------------------------------------------------

export interface ParsedFile {
  filename: string
  text: string
  char_count: number
}
