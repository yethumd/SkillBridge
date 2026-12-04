import type { GapAnalysis, Importance } from '../../types/applicant'
import { scoreTone } from './scoring'

function ImportanceChip({ importance, required }: { importance: Importance; required: boolean }) {
  return (
    <span className="ap-chips">
      <span className={`ap-chip ap-chip--${importance}`}>{importance}</span>
      <span className="ap-chip">{required ? 'must-have' : 'nice-to-have'}</span>
    </span>
  )
}

export function ScoreRing({ score, label }: { score: number; label: string }) {
  return (
    <div className={`ap-score ap-score--${scoreTone(score)}`} style={{ ['--pct' as string]: `${score}%` }}>
      <div className="ap-score__inner">
        <strong>{score}%</strong>
        <span>{label}</span>
      </div>
    </div>
  )
}

export default function GapView({ analysis }: { analysis: GapAnalysis }) {
  const { match, readiness, summary, candidate, job } = analysis

  return (
    <>
      <section className="ap-card ap-header">
        <ScoreRing score={match.match_score} label="match" />
        <div className="ap-header__body">
          <h3>
            {job.role_title ?? 'Target role'}
            {candidate.name && <span className="muted"> · {candidate.name}</span>}
          </h3>
          <p>{summary}</p>
          <div className="ap-stats">
            <span>
              Must-haves covered <strong>{match.required_coverage}%</strong>
            </span>
            <span>
              Nice-to-haves covered <strong>{match.nice_coverage}%</strong>
            </span>
          </div>
        </div>
        <div className={`ap-verdict ap-verdict--${readiness.level}`}>
          <strong>{readiness.label}</strong>
          <span>{readiness.reason}</span>
        </div>
      </section>

      <section className="ap-columns">
        <div className="ap-card ap-col ap-col--have">
          <h4>What you have ({match.have.length})</h4>
          {match.have.length === 0 && <p className="muted">No direct matches yet.</p>}
          <ul>
            {match.have.map((h) => (
              <li key={h.requirement}>
                <div className="ap-row">
                  <strong>{h.requirement}</strong>
                  {h.verified && <span className="ap-badge" title="Evidence found in your CV">✓ Verified</span>}
                </div>
                {h.evidence && <q className="ap-evidence">{h.evidence}</q>}
                <ImportanceChip importance={h.importance} required={h.required} />
              </li>
            ))}
          </ul>
        </div>

        <div className="ap-card ap-col ap-col--partial">
          <h4>Partially there ({match.partial.length})</h4>
          {match.partial.length === 0 && <p className="muted">Nothing partial.</p>}
          <ul>
            {match.partial.map((p) => (
              <li key={p.requirement}>
                <div className="ap-row">
                  <strong>{p.requirement}</strong>
                  <span className="muted">via {p.via_skill}</span>
                </div>
                <span className="ap-note">{p.note}</span>
                <ImportanceChip importance={p.importance} required={p.required} />
              </li>
            ))}
          </ul>
        </div>

        <div className="ap-card ap-col ap-col--missing">
          <h4>What you haven't ({match.missing.length})</h4>
          {match.missing.length === 0 && <p className="muted">No missing requirements. 🎉</p>}
          <ul>
            {match.missing.map((m) => (
              <li key={m.requirement}>
                <strong>{m.requirement}</strong>
                <ImportanceChip importance={m.importance} required={m.required} />
              </li>
            ))}
          </ul>
        </div>
      </section>

      {match.extra_skills.length > 0 && (
        <p className="muted ap-extra">
          Other strengths not asked for in this role: {match.extra_skills.join(', ')}
        </p>
      )}
    </>
  )
}
