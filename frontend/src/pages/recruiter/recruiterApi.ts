import { api } from '../../api/client'
import type { ApiResponse } from '../../types/common'
import type { EvaluateRequest, RecruiterEvaluation } from '../../types/recruiter'

// Up to 6 extractions run in parallel and each may retry, so allow longer than the default timeout.
const EVALUATE_TIMEOUT_MS = 400_000

export async function evaluateCandidates(req: EvaluateRequest): Promise<ApiResponse<RecruiterEvaluation>> {
  const res = await api.post<ApiResponse<RecruiterEvaluation>>('/recruiter/evaluate', req, {
    timeout: EVALUATE_TIMEOUT_MS,
  })
  return res.data
}
