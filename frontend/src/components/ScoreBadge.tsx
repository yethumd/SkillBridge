import type { CSSProperties } from 'react'
import { scoreColor } from './helpers'
import './components.css'

interface Props {
  score: number
  label?: string
}

/** Circular 0-100 score. Green ≥ 75, amber ≥ 50, red otherwise. */
export default function ScoreBadge({ score, label }: Props) {
  const value = Math.max(0, Math.min(100, Math.round(Number.isFinite(score) ? score : 0)))
  const style = { '--pct': value, '--color': scoreColor(value) } as CSSProperties

  return (
    <div className="sb-score" title={label ? `${label}: ${value}/100` : `${value}/100`}>
      <div className="sb-score-ring" style={style} role="img" aria-label={`${label ?? 'Score'} ${value} out of 100`}>
        <span>{value}</span>
      </div>
      {label && <div className="sb-score-label">{label}</div>}
    </div>
  )
}
