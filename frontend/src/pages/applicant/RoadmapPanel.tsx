import { useMemo, useState } from 'react'
import { errorMessage } from '../../api/client'
import { IconBook, IconFlag } from '../../components/icons'
import Loader from '../../components/Loader'
import StatusBanner from '../../components/StatusBanner'
import type { ResponseMeta } from '../../types/common'
import type { GapAnalysis, Roadmap } from '../../types/applicant'
import { generateRoadmap } from './applicantApi'

const TIMEFRAMES = [
  { label: '4 weeks', weeks: 4 },
  { label: '3 months', weeks: 12 },
  { label: '6 months', weeks: 24 },
]
const HOURS = [5, 10, 20]

function hashKey(text: string): string {
  let h = 0
  for (let i = 0; i < text.length; i++) h = (Math.imul(31, h) + text.charCodeAt(i)) | 0
  return (h >>> 0).toString(36)
}

/** Ticked goals, saved in localStorage per roadmap so progress survives a reload. */
function useProgress(roadmap: Roadmap | null) {
  const key = useMemo(
    () =>
      roadmap
        ? `skillbridge.progress.${hashKey(JSON.stringify([roadmap.target_role, roadmap.weeks.map((w) => [w.focus, w.goals])]))}`
        : null,
    [roadmap],
  )
  const saved = useMemo(() => {
    if (!key) return new Set<string>()
    try {
      return new Set(JSON.parse(localStorage.getItem(key) ?? '[]') as string[])
    } catch {
      return new Set<string>()
    }
  }, [key])
  const [edited, setEdited] = useState<{ key: string | null; done: Set<string> } | null>(null)
  const done = edited && edited.key === key ? edited.done : saved

  const toggle = (id: string) => {
    const next = new Set(done)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    if (key) localStorage.setItem(key, JSON.stringify([...next]))
    setEdited({ key, done: next })
  }

  return { done, toggle }
}

export default function RoadmapPanel({ analysis }: { analysis: GapAnalysis }) {
  const [weeks, setWeeks] = useState(12)
  const [customWeeks, setCustomWeeks] = useState(false)
  const [hours, setHours] = useState(10)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [meta, setMeta] = useState<ResponseMeta | null>(null)
  const [roadmap, setRoadmap] = useState<Roadmap | null>(null)
  const { done, toggle } = useProgress(roadmap)

  const totalGoals = roadmap?.weeks.reduce((n, w) => n + w.goals.length, 0) ?? 0
  const doneGoals = roadmap ? roadmap.weeks.reduce((n, w) => n + w.goals.filter((_, i) => done.has(`${w.week}:${i}`)).length, 0) : 0
  const progress = totalGoals ? Math.round((100 * doneGoals) / totalGoals) : 0

  async function generate() {
    setLoading(true)
    setError(null)
    try {
      const res = await generateRoadmap({
        job: analysis.job,
        match: analysis.match,
        timeframe_weeks: weeks,
        hours_per_week: hours,
      })
      setRoadmap(res.data)
      setMeta(res.meta)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <section id="ap-roadmap" className="ap-card">
      <div className="ap-card__head">
        <div>
          <h3>Upskilling roadmap</h3>
          <p className="muted">A plan ordered by impact on your match score, sized to the time you actually have.</p>
        </div>
      </div>

      <div className="ap-roadmap-controls">
        <div className="ap-control">
          <span>Timeframe</span>
          <div className="ap-segment">
            {TIMEFRAMES.map((t) => (
              <button
                key={t.weeks}
                type="button"
                className={!customWeeks && weeks === t.weeks ? 'is-active' : ''}
                onClick={() => {
                  setCustomWeeks(false)
                  setWeeks(t.weeks)
                }}
              >
                {t.label}
              </button>
            ))}
            <button type="button" className={customWeeks ? 'is-active' : ''} onClick={() => setCustomWeeks(true)}>
              Custom
            </button>
          </div>
          {customWeeks && (
            <label className="ap-inline">
              <input
                type="number"
                min={1}
                max={52}
                value={weeks}
                onChange={(e) => setWeeks(Math.max(1, Math.min(52, Number(e.target.value) || 1)))}
              />
              weeks
            </label>
          )}
        </div>
        <div className="ap-control">
          <span>Study time</span>
          <div className="ap-segment">
            {HOURS.map((h) => (
              <button key={h} type="button" className={hours === h ? 'is-active' : ''} onClick={() => setHours(h)}>
                {h} h/week
              </button>
            ))}
          </div>
        </div>
        <button type="button" className="sb-btn sb-btn-primary" onClick={generate} disabled={loading}>
          {loading ? 'Planning…' : roadmap ? 'Regenerate roadmap' : 'Generate roadmap'}
        </button>
      </div>

      {loading && <Loader message="Building your plan… this can take up to a minute." />}
      {!loading && <StatusBanner meta={meta ?? undefined} error={error} />}

      {roadmap && !loading && (
        <div className="ap-roadmap">
          <div className="ap-roadmap-summary">
            <div className="ap-progression">
              <span className="ap-step">Now {roadmap.current_score}%</span>
              {roadmap.phases.map((p, i) => (
                <span key={i} className={`ap-step ${p.is_capstone ? 'ap-step--capstone' : ''}`}>
                  {p.is_capstone ? <IconFlag size={14} aria-label="Capstone" /> : `${p.projected_score}%`}
                </span>
              ))}
            </div>
            <p>
              <strong>
                {roadmap.current_score}% → {roadmap.target_score}%
              </strong>{' '}
              in {roadmap.timeframe_weeks} week(s) at {roadmap.hours_per_week} h/week. {roadmap.feasibility_note}
            </p>
            {roadmap.deferred_skills.length > 0 && (
              <p className="muted">Later: {roadmap.deferred_skills.join(', ')}</p>
            )}
            <div className="ap-progress">
              <div className="ap-progress__label">
                <span>Your progress</span>
                <span>
                  {doneGoals}/{totalGoals} goals · <strong>{progress}%</strong>
                </span>
              </div>
              <div
                className="ap-progressbar"
                role="progressbar"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={progress}
                aria-label="Goals done"
              >
                <div style={{ width: `${progress}%` }} />
              </div>
            </div>
          </div>

          <div className="ap-phases">
            {roadmap.phases.map((p, i) => (
              <article key={i} className={`ap-phase ${p.is_capstone ? 'ap-phase--capstone' : ''}`}>
                <header>
                  <span className="muted">
                    Phase {i + 1} · week{p.weeks.length > 1 ? 's' : ''} {p.weeks.join(', ')}
                  </span>
                  <h5>{p.title}</h5>
                  {!p.is_capstone && <span className="ap-chip ap-chip--score">→ {p.projected_score}% match</span>}
                </header>
                <p>
                  <strong>Proof project:</strong> {p.proof_project}
                </p>
                <p className="ap-cv-bullet">
                  <strong>CV bullet:</strong> {p.cv_bullet}
                </p>
              </article>
            ))}
          </div>

          <ol className="ap-weeks">
            {roadmap.weeks.map((w) => (
              <li key={w.week} className={`ap-week${w.goals.length > 0 && w.goals.every((_, i) => done.has(`${w.week}:${i}`)) ? ' is-complete' : ''}`}>
                <div className="ap-week__head">
                  <strong>Week {w.week}</strong>
                  <span className="muted">{w.focus.join(' · ')}</span>
                </div>
                <ul className="ap-goals">
                  {w.goals.map((g, i) => {
                    const id = `${w.week}:${i}`
                    return (
                      <li key={id}>
                        <label className={done.has(id) ? 'is-done' : ''}>
                          <input type="checkbox" checked={done.has(id)} onChange={() => toggle(id)} />
                          {g}
                        </label>
                      </li>
                    )
                  })}
                </ul>
                {w.resources.length > 0 && (
                  <p className="ap-meta-line muted">
                    <IconBook size={14} /> {w.resources.join(' · ')}
                  </p>
                )}
                <p className="ap-meta-line ap-milestone">
                  <IconFlag size={14} /> {w.milestone}
                </p>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  )
}
