import type { ResponseMeta } from '../types/common'
import './components.css'

interface Props {
  meta?: ResponseMeta
  error?: string | null
}

/** Error (red), fallback mode (amber) or plain warnings (grey). Renders nothing when all is well. */
export default function StatusBanner({ meta, error }: Props) {
  if (error) {
    return (
      <div className="sb-banner sb-banner-error" role="alert">
        {error}
      </div>
    )
  }
  if (!meta) return null

  const warnings = meta.warnings ?? []
  if (meta.status === 'degraded') {
    return (
      <div className="sb-banner sb-banner-degraded" role="status">
        <strong>Running in fallback mode.</strong> The AI model was unavailable for part of this result, so
        rule-based analysis was used.
        {warnings.length > 0 && (
          <ul>
            {warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        )}
      </div>
    )
  }
  if (warnings.length > 0) {
    return (
      <div className="sb-banner sb-banner-info" role="status">
        <ul style={{ margin: 0 }}>
          {warnings.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      </div>
    )
  }
  return null
}
