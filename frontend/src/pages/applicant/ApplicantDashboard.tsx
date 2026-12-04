import { useState } from 'react'
import { errorMessage } from '../../api/client'
import type { ApiResponse } from '../../types/common'
import type { GapAnalysis } from '../../types/applicant'
import AnalysisForm from './AnalysisForm'
import { analyze } from './applicantApi'
import GapView from './GapView'
import Notice from './Notice'
import RoadmapPanel from './RoadmapPanel'
import WhatIfSimulator from './WhatIfSimulator'
import './applicant.css'

export default function ApplicantDashboard() {
  const [cv, setCv] = useState('')
  const [jd, setJd] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<ApiResponse<GapAnalysis> | null>(null)
  const [runId, setRunId] = useState(0)

  async function runAnalysis() {
    setLoading(true)
    setError(null)
    try {
      const res = await analyze(cv, jd)
      setResult(res)
      setRunId((n) => n + 1)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="ap">
      <div className="ap-intro">
        <h2>Applicant workspace</h2>
        <p className="muted">
          Compare your CV with a job description, see exactly what's missing, and get a roadmap sized to your time.
        </p>
      </div>

      <AnalysisForm cv={cv} jd={jd} onCvChange={setCv} onJdChange={setJd} onSubmit={runAnalysis} loading={loading} />

      {loading && <p className="muted ap-loading">Reading your CV and the job description… this can take up to a minute.</p>}
      <Notice meta={loading ? null : result?.meta} error={error} />

      {result && !loading && (
        <div className="ap-results" key={runId}>
          <GapView analysis={result.data} />
          <WhatIfSimulator match={result.data.match} />
          <RoadmapPanel analysis={result.data} />
        </div>
      )}
    </section>
  )
}
