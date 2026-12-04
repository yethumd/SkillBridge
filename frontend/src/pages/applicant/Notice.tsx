import type { ResponseMeta } from '../../types/common'

// TODO(Dev A): replace with Dev B's shared StatusBanner once it is on main.
export default function Notice({ meta, error }: { meta?: ResponseMeta | null; error?: string | null }) {
  if (error) {
    return (
      <div className="ap-notice ap-notice--error" role="alert">
        {error}
      </div>
    )
  }
  if (!meta || meta.warnings.length === 0) return null
  const degraded = meta.status === 'degraded'
  return (
    <div className={`ap-notice ${degraded ? 'ap-notice--warn' : 'ap-notice--info'}`} role="status">
      {degraded && <strong>Running in fallback mode. </strong>}
      <ul>
        {meta.warnings.map((w) => (
          <li key={w}>{w}</li>
        ))}
      </ul>
    </div>
  )
}
