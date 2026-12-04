import { useEffect, useState } from 'react'
import { checkHealth } from './api/client'
import ApplicantDashboard from './pages/applicant/ApplicantDashboard'
import RecruiterDashboard from './pages/recruiter/RecruiterDashboard'
import './App.css'

type Role = 'applicant' | 'recruiter'

export default function App() {
  const [role, setRole] = useState<Role>('applicant')
  const [apiUp, setApiUp] = useState<boolean | null>(null)

  useEffect(() => {
    checkHealth().then(setApiUp)
  }, [])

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
        <span className={`status ${apiUp ? 'up' : apiUp === false ? 'down' : ''}`}>
          {apiUp === null ? 'Checking API…' : apiUp ? 'API online' : 'API offline'}
        </span>
      </header>

      <main>{role === 'applicant' ? <ApplicantDashboard /> : <RecruiterDashboard />}</main>
    </div>
  )
}
