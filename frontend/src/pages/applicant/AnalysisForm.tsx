import { SAMPLE_CV, SAMPLE_JD } from './sampleData'

interface Props {
  cv: string
  jd: string
  onCvChange: (text: string) => void
  onJdChange: (text: string) => void
  onSubmit: () => void
  loading: boolean
}

const MIN_CHARS = 30

// TODO(Dev A): swap the textareas for Dev B's shared DocumentInput (upload or paste) once it is on main.
export default function AnalysisForm({ cv, jd, onCvChange, onJdChange, onSubmit, loading }: Props) {
  const ready = cv.trim().length >= MIN_CHARS && jd.trim().length >= MIN_CHARS

  return (
    <form
      className="ap-card"
      onSubmit={(e) => {
        e.preventDefault()
        if (ready && !loading) onSubmit()
      }}
    >
      <div className="ap-inputs">
        <label className="ap-field">
          <span>Your CV</span>
          <textarea
            value={cv}
            onChange={(e) => onCvChange(e.target.value)}
            placeholder="Paste your CV text here"
            rows={12}
          />
          <small>{cv.trim().length.toLocaleString()} characters</small>
        </label>
        <label className="ap-field">
          <span>Target job description</span>
          <textarea
            value={jd}
            onChange={(e) => onJdChange(e.target.value)}
            placeholder="Paste the job description here"
            rows={12}
          />
          <small>{jd.trim().length.toLocaleString()} characters</small>
        </label>
      </div>
      <div className="ap-actions">
        <button
          type="button"
          className="ap-btn ap-btn--ghost"
          onClick={() => {
            onCvChange(SAMPLE_CV)
            onJdChange(SAMPLE_JD)
          }}
          disabled={loading}
        >
          Load sample
        </button>
        <button type="submit" className="ap-btn" disabled={!ready || loading}>
          {loading ? 'Analyzing…' : 'Analyze my fit'}
        </button>
      </div>
    </form>
  )
}
