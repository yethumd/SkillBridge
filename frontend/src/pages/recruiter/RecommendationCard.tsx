import { IconSparkle } from '../../components/icons'
import ScoreBadge from '../../components/ScoreBadge'
import type { CandidateEvaluation, Recommendation } from '../../types/recruiter'

interface Props {
  recommendation: Recommendation
  top: CandidateEvaluation | undefined
}

export default function RecommendationCard({ recommendation, top }: Props) {
  return (
    <div id="rc-recommendation" className="rc-card rc-recommendation">
      {top && <ScoreBadge score={top.overall_score} label="Overall" />}
      <div className="rc-recommendation-body">
        <div className="rc-eyebrow">
          <IconSparkle size={14} />
          Recommendation
          {recommendation.source === 'fallback' && <span className="rc-tag">from scores</span>}
        </div>
        <h3>{recommendation.headline}</h3>
        <p>{recommendation.reasoning}</p>
        {recommendation.interview_focus.length > 0 && (
          <>
            <div className="rc-subhead">Interview focus</div>
            <ul className="rc-focus">
              {recommendation.interview_focus.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          </>
        )}
      </div>
    </div>
  )
}
