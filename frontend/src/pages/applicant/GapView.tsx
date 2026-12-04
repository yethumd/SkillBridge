import { IconCheck } from '../../components/icons'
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
    <div
      className={`ap-score ap-score--${scoreTone(score)}`}
      style={{ ['--pct' as string]: `${score}%` }}
      role="img"
      aria-label={`${label} ${score}%`}
    >
      <div className="ap-score__inner">
        <strong>{score}%</strong>
        <span>{label}</span>
      </div>
    </div>
  )
}

function StatTile({ label, value, hint, pct }: { label: string; value: string; hint: string; pct?: number }) {
  return (
    <div className="ap-tile">
      <span className="ap-tile__label">{label}</span>
      <strong className="ap-tile__value">{value}</strong>
      {pct !== undefined && (
        <span className="ap-meter" aria-hidden="true">
          <span className={`ap-meter__fill ap-meter__fill--${scoreTone(pct)}`} style={{ width: `${pct}%` }} />
        </span>
      )}
      <span className="ap-tile__hint">{hint}</span>
    </div>
  )
}

export default function GapView({ analysis }: { analysis: GapAnalysis }) {
  const { match, readiness, summary, candidate, job } = analysis
  const total = match.have.length + match.partial.length + match.missing.length

  return (
    <>
      <section id="ap-gaps" className="ap-card ap-overview">
        <div className="ap-overview__main">
          <ScoreRing score={match.match_score} label="match" />
          <div className="ap-overview__body">
            <span className="ap-eyebrow">Gap analysis</span>
            <h3>
              {job.role_title ?? 'Target role'}
              {candidate.name && <span className="muted"> · {candidate.name}</span>}
            </h3>
            <p>{summary}</p>
          </div>
        </div>
        <div className={`ap-verdict ap-verdict--${readiness.level}`}>
          <strong>{readiness.label}</strong>
          <span>{readiness.reason}</span>
        </div>
      </section>

      <div className="ap-tiles">
        <StatTile label="Must-haves covered" value={`${match.required_coverage}%`} pct={match.required_coverage} hint="Weighted by importance" />
        <StatTile label="Nice-to-haves covered" value={`${match.nice_coverage}%`} pct={match.nice_coverage} hint="Bonus requirements" />
        <StatTile label="Requirements met" value={`${match.have.length}/${total}`} hint={`${match.partial.length} partially`} />
        <StatTile label="Gaps to close" value={String(match.missing.length + match.partial.length)} hint={`${match.missing.length} missing · ${match.partial.length} partial`} />
      </div>

      <section className="ap-columns" aria-label="Requirements by status">
        <div className="ap-card ap-col ap-col--have">
          <h4>
            <span className="ap-dot" /> What you have <span className="ap-count">{match.have.length}</span>
          </h4>
          {match.have.length === 0 && <p className="muted ap-col__empty">No direct matches yet.</p>}
          <ul>
            {match.have.map((h) => (
              <li key={h.requirement}>
                <div className="ap-row">
                  <strong>{h.requirement}</strong>
                  {h.verified && (
                    <span className="ap-badge" title="Evidence found in your CV">
                      <IconCheck size={12} /> Verified
                    </span>
                  )}
                </div>
                {h.evidence && <q className="ap-evidence">{h.evidence}</q>}
                <ImportanceChip importance={h.importance} required={h.required} />
              </li>
            ))}
          </ul>
        </div>

        <div className="ap-card ap-col ap-col--partial">
          <h4>
            <span className="ap-dot" /> Partially there <span className="ap-count">{match.partial.length}</span>
          </h4>
          {match.partial.length === 0 && <p className="muted ap-col__empty">Nothing partial.</p>}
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
          <h4>
            <span className="ap-dot" /> What you haven't <span className="ap-count">{match.missing.length}</span>
          </h4>
          {match.missing.length === 0 && <p className="muted ap-col__empty">No missing requirements.</p>}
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
        <div className="ap-extra">
          <span className="muted">Other strengths not asked for in this role</span>
          <div className="ap-chips ap-chips--wrap">
            {match.extra_skills.map((s) => (
              <span key={s} className="ap-chip">
                {s}
              </span>
            ))}
          </div>
        </div>
      )}
    </>
  )
}
