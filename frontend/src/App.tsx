import { useEffect, useState, type ComponentType } from 'react'
import { checkHealth } from './api/client'
import { UserMenu, useAuth } from './auth'
import {
  IconClose,
  IconFile,
  IconGraph,
  IconList,
  IconMenu,
  IconRoute,
  IconSliders,
  IconSparkle,
  IconTarget,
  IconUsers,
  LogoMark,
} from './components/icons'
import { useSectionNav } from './components/useSectionNav'
import ApplicantDashboard from './pages/applicant/ApplicantDashboard'
import RecruiterDashboard from './pages/recruiter/RecruiterDashboard'
import type { Health } from './types/common'
import './App.css'

// null = API unreachable, undefined = first check still running
type HealthState = Health | null | undefined

const HEALTH_POLL_MS = 30_000

interface NavItem {
  id: string // id of the section on the page
  label: string
  icon: ComponentType<{ size?: number }>
  needs?: string // shown when the section isn't there yet
}

// Each workspace is one page; the sidebar jumps between its sections.
const NAV: Record<'applicant' | 'recruiter', NavItem[]> = {
  applicant: [
    { id: 'ap-analyze', label: 'Your documents', icon: IconFile },
    { id: 'ap-gaps', label: 'Gap analysis', icon: IconTarget, needs: 'Run an analysis first' },
    { id: 'ap-whatif', label: 'What-if', icon: IconSliders, needs: 'Appears when you have gaps' },
    { id: 'ap-roadmap', label: 'Roadmap', icon: IconRoute, needs: 'Run an analysis first' },
  ],
  recruiter: [
    { id: 'rc-evaluate', label: 'Evaluate', icon: IconUsers },
    { id: 'rc-recommendation', label: 'Recommendation', icon: IconSparkle, needs: 'Evaluate candidates first' },
    { id: 'rc-ranking', label: 'Ranking', icon: IconList, needs: 'Evaluate candidates first' },
    { id: 'rc-graph', label: 'Skill graph', icon: IconGraph, needs: 'Evaluate candidates first' },
  ],
}

function statusOf(health: HealthState): { className: string; text: string; title: string } {
  if (health === undefined) return { className: '', text: 'Checking API…', title: '' }
  if (health === null) return { className: 'down', text: 'API offline', title: 'The backend is not reachable. Is it running on port 8000?' }
  if (!health.llm_reachable)
    return {
      className: 'degraded',
      text: 'AI offline · fallback mode',
      title: `The ${health.model} model can't be reached. Results use rule-based analysis until it is back.`,
    }
  return { className: 'up', text: 'AI online', title: `AI model: ${health.model}` }
}

export default function App() {
  // The workspace comes from the signed-in account; the backend enforces the same rule.
  const { user } = useAuth()
  const role = user?.role ?? 'applicant'
  const [health, setHealth] = useState<HealthState>(undefined)
  const [menuOpen, setMenuOpen] = useState(false)
  const items = NAV[role]
  const { present, active, go } = useSectionNav(items.map((i) => i.id))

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

  useEffect(() => {
    if (!menuOpen) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setMenuOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [menuOpen])

  const status = statusOf(health)

  return (
    <div className={`shell${menuOpen ? ' menu-open' : ''}`}>
      <a className="skip-link" href="#main">
        Skip to content
      </a>

      <aside className="sidebar" aria-label="Sidebar">
        <div className="sidebar-brand">
          <LogoMark />
          <div>
            <strong>SkillBridge</strong>
            <span>{role === 'applicant' ? 'Applicant workspace' : 'Recruiter workspace'}</span>
          </div>
          <button type="button" className="icon-btn sidebar-close" onClick={() => setMenuOpen(false)} aria-label="Close menu">
            <IconClose />
          </button>
        </div>

        <nav className="sidebar-nav" aria-label="Workspace sections">
          <span className="sidebar-label">Workspace</span>
          {items.map(({ id, label, icon: Icon, needs }) => {
            const ready = present.has(id)
            return (
              <button
                key={id}
                type="button"
                className={`nav-item${active === id ? ' active' : ''}`}
                aria-current={active === id ? 'location' : undefined}
                aria-disabled={!ready}
                title={ready ? undefined : needs}
                onClick={() => {
                  if (!ready) return
                  go(id)
                  setMenuOpen(false)
                }}
              >
                <Icon />
                <span>{label}</span>
              </button>
            )
          })}
        </nav>

        <div className="sidebar-foot">
          <span className={`status ${status.className}`} title={status.title} role="status">
            {status.text}
            {health && health.chaos_mode !== 'off' && <span className="chaos-tag">chaos: {health.chaos_mode}</span>}
          </span>
          <UserMenu />
        </div>
      </aside>

      <button type="button" className="scrim" aria-label="Close menu" tabIndex={-1} onClick={() => setMenuOpen(false)} />

      <div className="shell-main">
        <header className="mobile-bar">
          <button type="button" className="icon-btn" onClick={() => setMenuOpen(true)} aria-label="Open menu" aria-expanded={menuOpen}>
            <IconMenu />
          </button>
          <LogoMark size={24} />
          <strong>SkillBridge</strong>
          <span className={`status status-dot ${status.className}`} title={status.text} />
        </header>

        <main id="main" className="content">
          {role === 'applicant' ? <ApplicantDashboard /> : <RecruiterDashboard />}
        </main>
      </div>
    </div>
  )
}
