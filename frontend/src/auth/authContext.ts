import { createContext, useContext } from 'react'
import type { AuthStatus, RegisterInput, User } from './types'

export interface AuthContextValue {
  user: User | null
  status: AuthStatus
  login(email: string, password: string): Promise<void>
  register(input: RegisterInput): Promise<void>
  logout(): Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

/** The signed-in user and the auth actions. Use inside <AuthProvider>. */
export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside <AuthProvider>')
  return value
}
