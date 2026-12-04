// Mirrors backend/app/schemas/recruiter.py. Keep the two in sync.
import type { Importance, JobProfile, MatchResult, Source } from './common'

export interface CandidateInput {
  id: string
  name: string
  cv_text: string
}

export interface EvaluateRequest {
  jd_text: string
  candidates: CandidateInput[] // 2-5
  blind_mode: boolean
}

export interface ScoreBreakdown {
  required_coverage: number // 0-100
  nice_coverage: number // 0-100
  experience_score: number // 0-100
}

export interface CandidateEvaluation {
  id: string
  name: string
  rank: number
  overall_score: number // 0-100
  breakdown: ScoreBreakdown
  years_experience: number | null
  missing_must_haves: string[]
  strengths: string[]
  gaps: string[]
  match: MatchResult
  source: Source
}

export interface Recommendation {
  candidate_id: string
  candidate_name: string
  headline: string
  reasoning: string
  interview_focus: string[]
  source: Source
}

export type GraphNodeType = 'job' | 'candidate' | 'skill' | 'domain'

export interface GraphNode {
  id: string
  label: string
  type: GraphNodeType
  is_requirement: boolean
  required: boolean
  importance: Importance | null
  covered_by: number
  uncovered: boolean
  score: number | null
  rank: number | null
}

export interface GraphEdge {
  source: string
  target: string
  relation: 'requires' | 'has' | 'partial' | 'in_domain'
}

export interface GraphInsights {
  uncovered_requirements: string[]
  most_common_skills: [string, number][]
  unique_strengths: Record<string, string[]>
}

export interface SkillGraph {
  nodes: GraphNode[]
  edges: GraphEdge[]
  insights: GraphInsights
}

export interface RecruiterEvaluation {
  job: JobProfile
  candidates: CandidateEvaluation[]
  recommendation: Recommendation
  graph: SkillGraph
}
