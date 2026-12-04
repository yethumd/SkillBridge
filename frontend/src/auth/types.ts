// Mirrors backend/app/schemas/auth.py. Keep the two in sync.

export type Role = 'applicant' | 'recruiter'

export interface User {
  id: number
  full_name: string
  email: string
  role: Role
  company: string | null
}

export interface TokenResponse {
  access_token: string
  token_type: 'bearer'
  expires_in: number // seconds
  user: User
}

export interface RegisterInput {
  full_name: string
  email: string
  password: string
  role: Role
  company?: string
  invite_code?: string
}

export type AuthStatus = 'loading' | 'signed_in' | 'signed_out'
