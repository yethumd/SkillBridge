import { api } from '../../api/client'
import type { ApiResponse } from '../../types/common'
import type { GapAnalysis, Roadmap, RoadmapRequest } from '../../types/applicant'

export async function analyze(cvText: string, jdText: string): Promise<ApiResponse<GapAnalysis>> {
  const res = await api.post<ApiResponse<GapAnalysis>>('/applicant/analyze', { cv_text: cvText, jd_text: jdText })
  return res.data
}

export async function generateRoadmap(req: RoadmapRequest): Promise<ApiResponse<Roadmap>> {
  const res = await api.post<ApiResponse<Roadmap>>('/applicant/roadmap', req)
  return res.data
}
