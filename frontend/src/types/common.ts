// Mirrors backend/app/schemas/common.py. Keep the two in sync.

export interface ResponseMeta {
  status: 'ok' | 'degraded'
  warnings: string[]
  llm_calls: number
}

export interface ApiResponse<T> {
  data: T
  meta: ResponseMeta
}
