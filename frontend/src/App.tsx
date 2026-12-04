import { useEffect, useState } from 'react'
import { checkHealth } from './api/client'
import ApplicantDashboard from './pages/applicant/ApplicantDashboard'
import RecruiterDashboard from './pages/recruiter/RecruiterDashboard'
import type { Health } from './types/common'
import './App.css'

type Role = 'applicant' | 'recruiter'

// null = API unreachable, undefined = first check still running
type HealthState = Health | null | undefined

const HEALTH_POLL_MS = 30_000

function statusOf(health: HealthState): { className: string; text: string; title: string } {
  if (health === undefined) return { className: '', text: 'Checking API…', title: '' }
  if (health === null) return { className: 'down', text: 'API offline', title: 'The backend is not reachable. Is it running on port 8000?' }
  if (!health.llm_reachable)
    return {
      className: 'degraded',
      text: 'AI offline · fallback mode',
      title: `The ${health.model} model can't be reached. Results use rule-based analysis until it is back.`,
    }
  return { className: 'up', text: 'API online', title: `AI model: ${health.model}` }
}

export default function App() {
  const [role, setRole] = useState<Role>('applicant')
  const [health, setHealth] = useState<HealthState>(undefined)

  useEffect(() => {
    let cancelled = false
    const poll = () => checkHealth().then((h) => !cancelled && setHealth(h))
    poll()
    const timer = setInterval(poll, HEALTH_POLL_MS)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [])

  const status = statusOf(health)

  return (
    <div className="app">
      <header className="topbar">
        <h1>SkillBridge</h1>
        <nav className="role-switch" aria-label="Workspace">
          <button className={role === 'applicant' ? 'active' : ''} onClick={() => setRole('applicant')}>
            Applicant
          </button>
          <button className={role === 'recruiter' ? 'active' : ''} onClick={() => setRole('recruiter')}>
            Recruiter
          </button>
        </nav>
        <span className={`status ${status.className}`} title={status.title} role="status">
          {status.text}
          {health && health.chaos_mode !== 'off' && <span className="chaos-tag">chaos: {health.chaos_mode}</span>}
        </span>
      </header>

      <main>{role === 'applicant' ? <ApplicantDashboard /> : <RecruiterDashboard />}</main>
    </div>
  )
}
