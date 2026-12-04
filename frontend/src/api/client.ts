import axios, { AxiosError } from 'axios'
import type { ApiResponse, Health, ParsedFile } from '../types/common'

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

/** The backend's health, or null when the API itself can't be reached. */
export async function checkHealth(): Promise<Health | null> {
  try {
    const res = await api.get<Health>('/health', { timeout: 8_000 })
    return res.data?.status === 'ok' ? res.data : null
  } catch {
    return null
  }
}

/** Upload one PDF, DOCX or TXT file and get its text back. */
export async function parseFile(file: File): Promise<ApiResponse<ParsedFile>> {
  const form = new FormData()
  form.append('file', file)
  const res = await api.post<ApiResponse<ParsedFile>>('/files/parse', form, { timeout: 60_000 })
  return res.data
}
