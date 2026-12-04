import type { GraphInsights } from '../../types/recruiter'

export default function InsightsPanel({ insights }: { insights: GraphInsights }) {
  const unique = Object.entries(insights.unique_strengths)
  return (
    <div className="rc-card rc-insights">
      <h3>Insights</h3>

      <div className="rc-subhead">Requirements no candidate covers</div>
      {insights.uncovered_requirements.length ? (
        <div className="rc-chips">
          {insights.uncovered_requirements.map((r) => (
            <span key={r} className="rc-chip rc-chip-missing">
              {r}
            </span>
          ))}
        </div>
      ) : (
        <p className="muted">Every requirement is covered by at least one candidate.</p>
      )}

      <div className="rc-subhead">Most common skills</div>
      {insights.most_common_skills.length ? (
        <ul className="rc-plain">
          {insights.most_common_skills.map(([skill, count]) => (
            <li key={skill}>
              <strong>{skill}</strong> <span className="muted">· {count} candidates</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted">No shared skills.</p>
      )}

      <div className="rc-subhead">Unique strengths</div>
      {unique.length ? (
        <ul className="rc-plain">
          {unique.map(([name, skills]) => (
            <li key={name}>
              <strong>{name}</strong>: {skills.join(', ')}
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted">No candidate has a skill the others lack.</p>
      )}
    </div>
  )
}
