import { lazy, Suspense, useState } from 'react'
import DocumentInput from '../../components/DocumentInput'
import { IconEyeOff } from '../../components/icons'
import Loader from '../../components/Loader'
import MultiDocumentInput, { type DocItem } from '../../components/MultiDocumentInput'
import StatusBanner from '../../components/StatusBanner'
import { errorMessage } from '../../api/client'
import type { ResponseMeta } from '../../types/common'
import type { RecruiterEvaluation } from '../../types/recruiter'
import InsightsPanel from './InsightsPanel'
import RankingTable from './RankingTable'
import RecommendationCard from './RecommendationCard'
import { evaluateCandidates } from './recruiterApi'
import './recruiter.css'

// The graph library is large, so it loads only when results are shown.
const SkillGraphView = lazy(() => import('./SkillGraphView'))

const MIN_CVS = 2
const MAX_CVS = 5

export default function RecruiterDashboard() {
  const [jdText, setJdText] = useState('')
  const [cvs, setCvs] = useState<DocItem[]>([])
  const [blindMode, setBlindMode] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [meta, setMeta] = useState<ResponseMeta | undefined>()
  const [result, setResult] = useState<RecruiterEvaluation | null>(null)
  const [selected, setSelected] = useState<string | null>(null)

  const readyCvs = cvs.filter((c) => c.text.trim())
  const hint = !jdText.trim()
    ? 'Add a job description.'
    : readyCvs.length < MIN_CVS
      ? `Add at least ${MIN_CVS} CVs (${readyCvs.length} so far).`
      : null

  async function run() {
    setLoading(true)
    setError(null)
    setMeta(undefined)
    setSelected(null)
    try {
      const res = await evaluateCandidates({
        jd_text: jdText,
        candidates: readyCvs.slice(0, MAX_CVS).map((c) => ({ id: c.id, name: c.name || 'Candidate', cv_text: c.text })),
        blind_mode: blindMode,
      })
      setResult(res.data)
      setMeta(res.meta)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="rc">
      <header className="page-head">
        <h2>Evaluate candidates</h2>
        <p>
          Upload a job description and 2–5 CVs to rank candidates, get an explained recommendation and explore the
          skill knowledge graph.
        </p>
      </header>

      <div id="rc-evaluate" className="rc-card">
        <div className="rc-inputs">
          <DocumentInput label="Job description" value={jdText} onChange={setJdText} />
          <MultiDocumentInput label="Candidate CVs" items={cvs} onChange={setCvs} max={MAX_CVS} />
        </div>

        <div className="rc-actions">
          <label className="rc-switch" title="Hide candidate names to reduce bias">
            <input
              type="checkbox"
              role="switch"
              checked={blindMode}
              onChange={(e) => setBlindMode(e.target.checked)}
              disabled={loading}
            />
            <span className="rc-switch__track" aria-hidden="true" />
            <IconEyeOff size={16} />
            <span>
              Blind mode
              <small>Hide names to reduce bias</small>
            </span>
          </label>
          {hint && <span className="rc-hint">{hint}</span>}
          <button className="sb-btn sb-btn-primary" onClick={run} disabled={loading || hint !== null}>
            {loading ? 'Evaluating…' : 'Evaluate candidates'}
          </button>
        </div>
      </div>

      {loading && (
        <Loader message={`Analyzing ${readyCvs.length} CVs… this can take a minute or two.`} />
      )}
      <StatusBanner meta={meta} error={error} />

      {result && !loading && (
        <div className="rc-results">
          <RecommendationCard
            recommendation={result.recommendation}
            top={result.candidates.find((c) => c.id === result.recommendation.candidate_id)}
          />
          <RankingTable candidates={result.candidates} job={result.job} highlighted={selected} />
          <div id="rc-graph" className="rc-graph-grid">
            <Suspense fallback={<Loader message="Loading the skill graph…" />}>
              <SkillGraphView graph={result.graph} selected={selected} onSelect={setSelected} />
            </Suspense>
            <InsightsPanel insights={result.graph.insights} />
          </div>
        </div>
      )}
    </section>
  )
}
