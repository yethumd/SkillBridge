import { api } from '../api/client'
import type { ApiResponse } from '../types/common'
import { setAccessToken } from './tokenStore'
import type { RegisterInput, TokenResponse, User } from './types'

// The refresh token travels only as the httpOnly `sb_refresh` cookie (same origin through
// the Vite proxy), so these calls never see it.

function signedIn(res: { data: ApiResponse<TokenResponse> }): User {
  setAccessToken(res.data.data.access_token)
  return res.data.data.user
}

export async function login(email: string, password: string): Promise<User> {
  return signedIn(await api.post<ApiResponse<TokenResponse>>('/auth/login', { email, password }))
}

export async function register(input: RegisterInput): Promise<User> {
  return signedIn(await api.post<ApiResponse<TokenResponse>>('/auth/register', input))
}

let inFlight: Promise<User | null> | null = null

/**
 * New access token from the refresh cookie, or null when the session is over.
 * Parallel callers share one request: the refresh token is single use, so two refreshes
 * with the same cookie would look like a stolen token and end the session.
 */
export function refreshSession(): Promise<User | null> {
  inFlight ??= api
    .post<ApiResponse<TokenResponse>>('/auth/refresh')
    .then(signedIn)
    .catch(() => {
      setAccessToken(null)
      return null
    })
    .finally(() => {
      inFlight = null
    })
  return inFlight
}

export async function logout(): Promise<void> {
  try {
    await api.post('/auth/logout')
  } finally {
    setAccessToken(null)
  }
}
