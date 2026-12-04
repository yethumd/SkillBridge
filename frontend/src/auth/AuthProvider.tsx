import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import * as authApi from './authApi'
import { AuthContext, type AuthContextValue } from './authContext'
import { setupInterceptors } from './setupInterceptors'
import type { AuthStatus, RegisterInput, User } from './types'

/** Holds the session. On load it restores the session from the refresh cookie. */
export default function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [status, setStatus] = useState<AuthStatus>('loading')

  const signedOut = useCallback(() => {
    setUser(null)
    setStatus('signed_out')
  }, [])

  const signedIn = useCallback((u: User) => {
    setUser(u)
    setStatus('signed_in')
  }, [])

  useEffect(() => {
    setupInterceptors(signedOut)
    let cancelled = false
    authApi.refreshSession().then((u) => {
      if (cancelled) return
      if (u) signedIn(u)
      else signedOut()
    })
    return () => {
      cancelled = true
    }
  }, [signedIn, signedOut])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      status,
      login: async (email, password) => signedIn(await authApi.login(email, password)),
      register: async (input: RegisterInput) => signedIn(await authApi.register(input)),
      logout: async () => {
        try {
          await authApi.logout()
        } finally {
          signedOut()
        }
      },
    }),
    [user, status, signedIn, signedOut],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
