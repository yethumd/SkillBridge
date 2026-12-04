import { useMemo, useState } from 'react'
import type { MatchResult } from '../../types/applicant'
import { scoreTone, simulateScore } from './scoring'

export default function WhatIfSimulator({ match }: { match: MatchResult }) {
  const [learned, setLearned] = useState<Set<string>>(new Set())
  const gaps = useMemo(
    () => [
      ...match.missing.map((m) => ({ name: m.requirement, kind: 'missing' as const, required: m.required })),
      ...match.partial.map((p) => ({ name: p.requirement, kind: 'partial' as const, required: p.required })),
    ],
    [match],
  )
  const score = simulateScore(match, learned)
  const delta = score - match.match_score

  if (gaps.length === 0) return null

  const toggle = (name: string) =>
    setLearned((prev) => {
      const next = new Set(prev)
      if (next.has(name)) next.delete(name)
      else next.add(name)
      return next
    })

  return (
    <section id="ap-whatif" className="ap-card">
      <div className="ap-row ap-row--between ap-card__head">
        <div>
          <h3>What-if simulator</h3>
          <p className="muted">Tick the skills you plan to learn and see how your match score changes.</p>
        </div>
        <div className={`ap-whatif-score ap-text--${scoreTone(score)}`}>
          {match.match_score}% → <strong>{score}%</strong>
          {delta > 0 && <span className="ap-delta">+{delta}</span>}
        </div>
      </div>
      <div className="ap-toggles">
        {gaps.map((g) => (
          <label key={g.name} className={`ap-toggle ${learned.has(g.name) ? 'is-on' : ''}`}>
            <input type="checkbox" checked={learned.has(g.name)} onChange={() => toggle(g.name)} />
            {g.name}
            <small>{g.kind === 'partial' ? 'partial' : g.required ? 'must-have' : 'nice-to-have'}</small>
          </label>
        ))}
      </div>
    </section>
  )
}
