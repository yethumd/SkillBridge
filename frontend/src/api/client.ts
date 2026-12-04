import axios, { AxiosError } from 'axios'

// Requests go to /api, which Vite proxies to the FastAPI backend in development.
export const api = axios.create({
  baseURL: '/api',
  timeout: 180_000, // LLM calls can be slow; the backend has its own shorter per-call timeout.
})

/** Turn any request error into a short, user-friendly message. */
export function errorMessage(err: unknown): string {
  if (err instanceof AxiosError) {
    if (err.code === 'ECONNABORTED') return 'The request took too long. Please try again.'
    if (!err.response) return 'Cannot reach the server. Is the backend running?'
    const detail = (err.response.data as { detail?: unknown } | undefined)?.detail
    if (typeof detail === 'string') return detail
    return `Request failed (${err.response.status}).`
  }
  return 'Something went wrong. Please try again.'
}

export async function checkHealth(): Promise<boolean> {
  try {
    const res = await api.get('/health', { timeout: 5_000 })
    return res.data?.status === 'ok'
  } catch {
    return false
  }
}
