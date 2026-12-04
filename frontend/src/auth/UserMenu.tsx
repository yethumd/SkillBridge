import { useState } from 'react'
import { useAuth } from './authContext'
import './auth.css'

const ROLE_LABEL = { applicant: 'Applicant', recruiter: 'Recruiter' } as const

/** Name, role (and company), and Sign out. Placed in the app header. */
export default function UserMenu() {
  const { user, logout } = useAuth()
  const [busy, setBusy] = useState(false)
  if (!user) return null

  return (
    <div className="au-user" title={user.email}>
      <div className="au-user-text">
        <span className="au-user-name">{user.full_name}</span>
        <span className="au-user-meta">
          <span className={`au-badge au-badge-${user.role}`}>{ROLE_LABEL[user.role]}</span>
          {user.company && <span className="sb-hint">{user.company}</span>}
        </span>
      </div>
      <button
        type="button"
        className="sb-btn"
        disabled={busy}
        onClick={() => {
          setBusy(true)
          void logout().finally(() => setBusy(false))
        }}
      >
        Sign out
      </button>
    </div>
  )
}
