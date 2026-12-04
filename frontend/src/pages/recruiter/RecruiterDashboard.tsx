import { useState } from 'react'
import DocumentInput from '../../components/DocumentInput'
import MultiDocumentInput, { type DocItem } from '../../components/MultiDocumentInput'

export default function RecruiterDashboard() {
  const [jdText, setJdText] = useState('')
  const [cvs, setCvs] = useState<DocItem[]>([])

  return (
    <section>
      <h2>Recruiter workspace</h2>
      <p className="muted">
        Upload a job description and several CVs to compare candidates and explore the skill knowledge graph.
      </p>

      <div className="recruiter-inputs">
        <DocumentInput label="Job description" value={jdText} onChange={setJdText} />
        <MultiDocumentInput label="Candidate CVs" items={cvs} onChange={setCvs} max={5} />
      </div>
      <p className="muted">Candidate evaluation arrives in Phase 2.</p>
    </section>
  )
}
