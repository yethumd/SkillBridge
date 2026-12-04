import { useState } from 'react'
import { IconLogout } from '../components/icons'
import { useAuth } from './authContext'
import './auth.css'

const ROLE_LABEL = { applicant: 'Applicant', recruiter: 'Recruiter' } as const

function initials(name: string): string {
  const parts = name.trim().split(/\s+/)
  return ((parts[0]?.[0] ?? '') + (parts.length > 1 ? parts[parts.length - 1][0] : '')).toUpperCase() || '?'
}

/** The signed-in user's card at the bottom of the sidebar: avatar, name, role, Sign out. */
export default function UserMenu() {
  const { user, logout } = useAuth()
  const [busy, setBusy] = useState(false)
  if (!user) return null

  return (
    <div className="au-user">
      <span className={`au-avatar au-avatar-${user.role}`} aria-hidden="true">
        {initials(user.full_name)}
      </span>
      <div className="au-user-text" title={user.email}>
        <span className="au-user-name">{user.full_name}</span>
        <span className="au-user-meta">
          {ROLE_LABEL[user.role]}
          {user.company && ` · ${user.company}`}
        </span>
      </div>
      <button
        type="button"
        className="icon-btn au-signout"
        disabled={busy}
        aria-label="Sign out"
        title="Sign out"
        onClick={() => {
          setBusy(true)
          void logout().finally(() => setBusy(false))
        }}
      >
        <IconLogout />
      </button>
    </div>
  )
}
