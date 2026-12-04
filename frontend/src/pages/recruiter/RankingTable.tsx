import { Fragment, useState } from 'react'
import ScoreBadge from '../../components/ScoreBadge'
import { scoreColor } from '../../components/helpers'
import type { JobProfile } from '../../types/common'
import type { CandidateEvaluation } from '../../types/recruiter'

interface Props {
  candidates: CandidateEvaluation[]
  job: JobProfile
  highlighted: string | null
}

type Label = (requirement: string) => string

/** "FastAPI" -> "FastAPI (or Django)" when the job accepts alternatives. */
function requirementLabeler(job: JobProfile): Label {
  const alternatives = new Map(job.requirements.map((r) => [r.name, r.alternatives ?? []]))
  return (name) => {
    const alts = alternatives.get(name) ?? []
    return alts.length ? `${name} (or ${alts.join(' or ')})` : name
  }
}

function Bar({ label, value }: { label: string; value: number }) {
  return (
    <div className="rc-bar" title={`${label}: ${value}%`}>
      <span className="rc-bar-label">{label}</span>
      <span className="rc-bar-track">
        <span className="rc-bar-fill" style={{ width: `${value}%`, background: scoreColor(value) }} />
      </span>
      <span className="rc-bar-value">{value}</span>
    </div>
  )
}

function Details({ c, label }: { c: CandidateEvaluation; label: Label }) {
  const { have, partial, missing } = c.match
  return (
    <div className="rc-details">
      <div>
        <div className="rc-subhead">Has ({have.length})</div>
        <ul>
          {have.map((m) => (
            <li key={m.requirement}>
              <span className="rc-chip rc-chip-have">{label(m.requirement)}</span>
              {m.evidence && <span className="rc-evidence">“{m.evidence}”</span>}
            </li>
          ))}
        </ul>
      </div>
      <div>
        <div className="rc-subhead">Partial ({partial.length})</div>
        <ul>
          {partial.map((p) => (
            <li key={p.requirement}>
              <span className="rc-chip rc-chip-partial">{label(p.requirement)}</span>
              <span className="rc-evidence">via {p.via_skill}</span>
            </li>
          ))}
        </ul>
      </div>
      <div>
        <div className="rc-subhead">Missing ({missing.length})</div>
        <ul>
          {missing.map((m) => (
            <li key={m.requirement}>
              <span className={`rc-chip ${m.required ? 'rc-chip-missing' : 'rc-chip-soft'}`}>{label(m.requirement)}</span>
              {m.required && <span className="rc-evidence">must-have</span>}
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}

export default function RankingTable({ candidates, job, highlighted }: Props) {
  const [open, setOpen] = useState<string | null>(null)
  const label = requirementLabeler(job)

  return (
    <div id="rc-ranking" className="rc-card">
      <div className="rc-card-head">
        <h3>Ranking</h3>
        <span className="rc-hint">Click a candidate for details</span>
      </div>
      <div className="rc-table-wrap">
        <table className="rc-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Candidate</th>
              <th>Score</th>
              <th>Breakdown</th>
              <th>Strengths</th>
              <th>Gaps</th>
            </tr>
          </thead>
          <tbody>
            {candidates.map((c) => {
              const isOpen = open === c.id
              return (
                <Fragment key={c.id}>
                  <tr
                    className={`rc-row${isOpen ? ' open' : ''}${highlighted === c.id ? ' highlighted' : ''}`}
                    onClick={() => setOpen(isOpen ? null : c.id)}
                    tabIndex={0}
                    onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && setOpen(isOpen ? null : c.id)}
                    aria-expanded={isOpen}
                  >
                    <td className="rc-rank">
                      <span className={c.rank === 1 ? 'rc-rank-badge top' : 'rc-rank-badge'}>{c.rank}</span>
                    </td>
                    <td className="rc-cand">
                      <div className="rc-name">
                        <span className="rc-caret">{isOpen ? '▾' : '▸'}</span>
                        {c.name}
                      </div>
                      <div className="rc-meta">
                        {c.years_experience != null ? `${c.years_experience} yrs` : 'experience unknown'}
                        {c.source === 'fallback' && ' · keyword match'}
                      </div>
                    </td>
                    <td className="rc-score-cell">
                      <ScoreBadge score={c.overall_score} />
                    </td>
                    <td className="rc-bars">
                      <Bar label="Must-have" value={c.breakdown.required_coverage} />
                      <Bar label="Nice" value={c.breakdown.nice_coverage} />
                      <Bar label="Experience" value={c.breakdown.experience_score} />
                    </td>
                    <td data-label="Strengths">
                      <div className="rc-chips">
                        {c.strengths.map((s) => (
                          <span key={s} className="rc-chip rc-chip-have">
                            {s}
                          </span>
                        ))}
                        {c.strengths.length === 0 && <span className="muted">none</span>}
                      </div>
                    </td>
                    <td data-label="Gaps">
                      <div className="rc-chips">
                        {c.missing_must_haves.map((s) => (
                          <span key={s} className="rc-chip rc-chip-missing" title="Missing must-have">
                            {label(s)}
                          </span>
                        ))}
                        {c.gaps
                          .filter((g) => !c.missing_must_haves.includes(g))
                          .map((g) => (
                            <span key={g} className="rc-chip rc-chip-soft">
                              {label(g)}
                            </span>
                          ))}
                        {c.gaps.length === 0 && c.missing_must_haves.length === 0 && (
                          <span className="muted">none</span>
                        )}
                      </div>
                    </td>
                  </tr>
                  {isOpen && (
                    <tr className="rc-details-row">
                      <td colSpan={6}>
                        <Details c={c} label={label} />
                      </td>
                    </tr>
                  )}
                </Fragment>
              )
            })}
          </tbody>
        </table>
      </div>
      <p className="rc-footnote muted">
        Score = 60% must-have coverage + 20% nice-to-have coverage + 20% experience, calculated in code.
      </p>
    </div>
  )
}
