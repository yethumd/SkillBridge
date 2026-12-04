import { useState, type FormEvent } from 'react'
import { errorMessage } from '../api/client'
import { IconRoute, IconTarget, IconUsers, LogoMark } from '../components/icons'
import StatusBanner from '../components/StatusBanner'
import { useAuth } from './authContext'
import type { Role } from './types'
import './auth.css'

type Mode = 'sign_in' | 'register'

const ROLES: { role: Role; title: string; text: string }[] = [
  { role: 'applicant', title: "I'm looking for a job", text: 'See your skill gaps and get an upskilling roadmap.' },
  { role: 'recruiter', title: "I'm hiring", text: 'Rank candidates and explore the skill graph. Needs an invite code.' },
]

const FEATURES = [
  { icon: IconTarget, title: 'See your gaps', text: 'What you have, what is partial and what is missing.' },
  { icon: IconRoute, title: 'Plan the climb', text: 'A week-by-week roadmap sized to your time.' },
  { icon: IconUsers, title: 'Rank fairly', text: 'Evidence-based ranking with a blind mode.' },
]

/** The same rules as the backend (routers/auth.py), checked before sending. */
function registrationProblem(f: {
  role: Role
  fullName: string
  email: string
  password: string
  confirm: string
  company: string
  inviteCode: string
}): string | null {
  if (f.role === 'recruiter' && !f.inviteCode.trim()) return 'Enter the invite code from your company admin.'
  if (f.role === 'recruiter' && f.company.trim().length < 2) return 'Company name is required for recruiters.'
  if (f.fullName.trim().length < 2) return 'Please enter your full name.'
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(f.email.trim())) return 'Please enter a valid email address.'
  if (f.password.length < 8 || !/[A-Za-z]/.test(f.password) || !/\d/.test(f.password))
    return 'Password needs at least 8 characters, including a letter and a number.'
  if (f.password !== f.confirm) return "The passwords don't match."
  return null
}

export default function LoginPage() {
  const auth = useAuth()
  const [mode, setMode] = useState<Mode>('sign_in')
  const [role, setRole] = useState<Role>('applicant')
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [company, setCompany] = useState('')
  const [inviteCode, setInviteCode] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  function switchMode(next: Mode) {
    setMode(next)
    setError(null)
    setPassword('')
    setConfirm('')
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (busy) return
    setError(null)

    if (mode === 'register') {
      const problem = registrationProblem({ role, fullName, email, password, confirm, company, inviteCode })
      if (problem) {
        setError(problem)
        return
      }
    }

    setBusy(true)
    try {
      if (mode === 'sign_in') {
        await auth.login(email.trim(), password)
      } else {
        await auth.register({
          full_name: fullName.trim(),
          email: email.trim(),
          password,
          role,
          ...(role === 'recruiter' ? { company: company.trim(), invite_code: inviteCode.trim() } : {}),
        })
      }
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const registering = mode === 'register'

  return (
    <div className="au-page">
      <section className="au-aside" aria-label="About SkillBridge">
        <div className="au-logo">
          <LogoMark size={32} />
          <strong>SkillBridge</strong>
        </div>
        <div className="au-pitch">
          <h2>Close the gap between your skills and the job.</h2>
          <p>AI-powered gap analysis for applicants and explainable candidate ranking for recruiters.</p>
          <ul className="au-features">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <li key={title}>
                <span className="au-feature-icon">
                  <Icon />
                </span>
                <span>
                  <strong>{title}</strong>
                  <span>{text}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
        <p className="au-aside-foot">Scores are calculated in code. The AI only reads documents and writes explanations.</p>
      </section>

      <div className="au-main">
        <div className="au-card">
          <div className="au-brand">
            <div className="au-logo au-logo-compact">
              <LogoMark size={28} />
              <strong>SkillBridge</strong>
            </div>
            <h1>{registering ? 'Create your account' : 'Welcome back'}</h1>
            <p className="sb-hint">{registering ? 'Choose how you will use SkillBridge.' : 'Sign in to continue to your workspace.'}</p>
          </div>

          <div className="sb-tabs au-tabs" role="tablist" aria-label="Account">
            <button type="button" role="tab" aria-selected={!registering} className={!registering ? 'active' : ''} onClick={() => switchMode('sign_in')}>
              Sign in
            </button>
            <button type="button" role="tab" aria-selected={registering} className={registering ? 'active' : ''} onClick={() => switchMode('register')}>
              Create account
            </button>
          </div>

          <form className="au-form" onSubmit={onSubmit} noValidate>
            {registering && (
              <>
                <div className="au-roles" role="radiogroup" aria-label="Account type">
                  {ROLES.map((r) => (
                    <button
                      key={r.role}
                      type="button"
                      role="radio"
                      aria-checked={role === r.role}
                      aria-label={`${r.title}: ${r.text}`}
                      className={`au-role${role === r.role ? ' selected' : ''}`}
                      onClick={() => setRole(r.role)}
                    >
                      <span className="au-role-icon">{r.role === 'applicant' ? <IconTarget /> : <IconUsers />}</span>
                      <strong>{r.title}</strong>
                      <span className="sb-hint">{r.text}</span>
                    </button>
                  ))}
                </div>

                <label className="au-field">
                  <span className="sb-label">Full name</span>
                  <input className="sb-input" value={fullName} onChange={(e) => setFullName(e.target.value)} autoComplete="name" required />
                </label>
              </>
            )}

            <label className="au-field">
              <span className="sb-label">Email</span>
              <input className="sb-input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />
            </label>

            <label className="au-field">
              <span className="sb-label">Password</span>
              <input
                className="sb-input"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete={registering ? 'new-password' : 'current-password'}
                required
              />
              {registering && <span className="sb-hint">At least 8 characters, with a letter and a number.</span>}
            </label>

            {registering && (
              <label className="au-field">
                <span className="sb-label">Confirm password</span>
                <input className="sb-input" type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" required />
              </label>
            )}

            {registering && role === 'recruiter' && (
              <>
                <label className="au-field">
                  <span className="sb-label">Company name</span>
                  <input className="sb-input" value={company} onChange={(e) => setCompany(e.target.value)} autoComplete="organization" required />
                </label>
                <label className="au-field">
                  <span className="sb-label">Invite code</span>
                  <input className="sb-input" value={inviteCode} onChange={(e) => setInviteCode(e.target.value)} autoComplete="off" required />
                  <span className="sb-hint">Ask your company admin for the invite code.</span>
                </label>
              </>
            )}

            <StatusBanner error={error} />

            <button type="submit" className="sb-btn sb-btn-primary au-submit" disabled={busy}>
              {busy ? 'Please wait…' : registering ? 'Create account' : 'Sign in'}
            </button>
          </form>

          {!registering && (
            <p className="sb-hint au-demo">
              Demo accounts: <code>applicant@demo.skillbridge</code> and <code>recruiter@demo.skillbridge</code>. The
              password is <code>DEMO_PASSWORD</code> in the backend's <code>.env</code>.
            </p>
          )}
        </div>
      </div>
    </div>
  )
}
