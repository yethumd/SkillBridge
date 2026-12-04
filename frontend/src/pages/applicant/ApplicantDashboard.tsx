import { useState } from 'react'
import { errorMessage } from '../../api/client'
import { IconInfo } from '../../components/icons'
import Loader from '../../components/Loader'
import StatusBanner from '../../components/StatusBanner'
import type { ApiResponse } from '../../types/common'
import type { GapAnalysis } from '../../types/applicant'
import AnalysisForm from './AnalysisForm'
import { analyze } from './applicantApi'
import GapView from './GapView'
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
      <header className="page-head">
        <h2>Find your gaps</h2>
        <p>Compare your CV with a job description, see exactly what's missing, and get a roadmap sized to your time.</p>
      </header>

      <AnalysisForm cv={cv} jd={jd} onCvChange={setCv} onJdChange={setJd} onSubmit={runAnalysis} loading={loading} />

      {loading && <Loader message="Reading your CV and the job description… this can take up to a minute." />}
      {!loading && <StatusBanner meta={result?.meta} error={error} />}

      {result && !loading && result.data.job.requirements.length === 0 && (
        <div className="ap-card ap-empty">
          <span className="ap-empty__icon">
            <IconInfo />
          </span>
          <h4>No requirements found in the job description</h4>
          <p className="muted">
            Check that the second box contains a job description (with skills or qualifications), then analyze again.
          </p>
        </div>
      )}

      {result && !loading && result.data.job.requirements.length > 0 && (
        <div className="ap-results" key={runId}>
          <GapView analysis={result.data} />
          <WhatIfSimulator match={result.data.match} />
          <RoadmapPanel analysis={result.data} />
        </div>
      )}
    </section>
  )
}
