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
      id="ap-analyze"
      className="ap-card"
      onSubmit={(e) => {
        e.preventDefault()
        if (ready && !loading) onSubmit()
      }}
    >
      <div className="ap-card__head">
        <div>
          <h3>Your documents</h3>
          <p className="muted">Upload a PDF, DOCX or TXT file, or paste the text.</p>
        </div>
      </div>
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
          className="sb-btn sb-btn-ghost"
          onClick={() => {
            onCvChange(SAMPLE_CV)
            onJdChange(SAMPLE_JD)
          }}
          disabled={loading}
        >
          Load sample
        </button>
        <button type="submit" className="sb-btn sb-btn-primary" disabled={!ready || loading}>
          {loading ? 'Analyzing…' : 'Analyze my fit'}
        </button>
      </div>
    </form>
  )
}
