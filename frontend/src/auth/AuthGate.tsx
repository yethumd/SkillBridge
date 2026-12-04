import type { ReactNode } from 'react'
import Loader from '../components/Loader'
import { useAuth } from './authContext'
import LoginPage from './LoginPage'
import './auth.css'

/** Shows the login screen until the user is signed in, then its children (the app). */
export default function AuthGate({ children }: { children: ReactNode }) {
  const { status } = useAuth()
  if (status === 'loading') {
    return (
      <div className="au-loading">
        <Loader message="Restoring your session…" />
      </div>
    )
  }
  if (status === 'signed_out') return <LoginPage />
  return <>{children}</>
}
