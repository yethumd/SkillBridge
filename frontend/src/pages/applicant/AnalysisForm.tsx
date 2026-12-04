import DocumentInput from '../../components/DocumentInput'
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
        <DocumentInput label="Your CV" value={cv} onChange={onCvChange} placeholder="Paste your CV text here" />
        <DocumentInput
          label="Target job description"
          value={jd}
          onChange={onJdChange}
          placeholder="Paste the job description here"
        />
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
