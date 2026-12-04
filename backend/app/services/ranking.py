"""Candidate ranking and the recommendation for the recruiter dashboard.

Code decides: every score, the order and the recommended candidate are calculated
here from the structured match results. The LLM is only asked to *explain* the
pick that code already made, from short summaries (never full CVs).
"""

from __future__ import annotations

import json
import logging

from app.llm.gateway import LLMError, call_llm
from app.llm.prompt_loader import load_prompt
from app.schemas.common import CandidateProfile, JobProfile, MatchResult, ResponseMeta
from app.schemas.recruiter import (
    CandidateEvaluation,
    Recommendation,
    RecommendationText,
    ScoreBreakdown,
)
from app.services.matching import IMPORTANCE_WEIGHT

log = logging.getLogger("skillbridge.ranking")

# overall = 0.6 × required coverage + 0.2 × nice-to-have coverage + 0.2 × experience
WEIGHT_REQUIRED = 0.6
WEIGHT_NICE = 0.2
WEIGHT_EXPERIENCE = 0.2

DEFAULT_TARGET_YEARS = 3.0  # when no requirement states min_years
UNKNOWN_EXPERIENCE_SCORE = 50  # neutral when the CV doesn't show total years

TOP_STRENGTHS = 3
TOP_GAPS = 3
MAX_INTERVIEW_FOCUS = 3
MAX_COMPARED = 4  # candidates summarised for the LLM besides the pick


# ---------------------------------------------------------------------------
# Scores
# ---------------------------------------------------------------------------


def target_years(job: JobProfile) -> float:
    years = [r.min_years for r in job.requirements if r.min_years]
    return max(years) if years else DEFAULT_TARGET_YEARS


def experience_score(candidate_years: float | None, job: JobProfile) -> int:
    if candidate_years is None:
        return UNKNOWN_EXPERIENCE_SCORE
    return round(min(100.0, 100.0 * max(candidate_years, 0.0) / target_years(job)))


def overall_score(breakdown: ScoreBreakdown, job: JobProfile) -> int:
    """Weighted score. A requirement group the job doesn't have is left out and the weights renormalised."""
    parts = [(WEIGHT_EXPERIENCE, breakdown.experience_score)]
    if any(r.required for r in job.requirements):
        parts.append((WEIGHT_REQUIRED, breakdown.required_coverage))
    if any(not r.required for r in job.requirements):
        parts.append((WEIGHT_NICE, breakdown.nice_coverage))
    total_weight = sum(w for w, _ in parts)
    return round(sum(w * v for w, v in parts) / total_weight)


def _importance_rank(importance: str) -> float:
    return -IMPORTANCE_WEIGHT.get(importance, 0.0)


def evaluate_candidate(
    candidate_id: str, name: str, profile: CandidateProfile, job: JobProfile, result: MatchResult
) -> CandidateEvaluation:
    """Scores for one candidate. `rank` is set later by rank_candidates()."""
    breakdown = ScoreBreakdown(
        required_coverage=result.required_coverage,
        nice_coverage=result.nice_coverage,
        experience_score=experience_score(profile.total_years_experience, job),
    )
    strengths = [m.requirement for m in sorted(result.have, key=lambda m: (not m.required, _importance_rank(m.importance)))]
    gaps = [m.requirement for m in sorted(result.missing, key=lambda m: (not m.required, _importance_rank(m.importance)))]
    return CandidateEvaluation(
        id=candidate_id,
        name=name,
        rank=0,
        overall_score=overall_score(breakdown, job),
        breakdown=breakdown,
        years_experience=profile.total_years_experience,
        missing_must_haves=[m.requirement for m in result.missing if m.required],
        strengths=strengths[:TOP_STRENGTHS],
        gaps=gaps[:TOP_GAPS],
        match=result,
        source=profile.source,
    )


def rank_candidates(evaluations: list[CandidateEvaluation]) -> list[CandidateEvaluation]:
    """Sort by overall score, then required coverage, then fewer missing must-haves (stable), and number 1..N."""
    ordered = sorted(
        evaluations,
        key=lambda e: (-e.overall_score, -e.breakdown.required_coverage, len(e.missing_must_haves)),
    )
    return [e.model_copy(update={"rank": i}) for i, e in enumerate(ordered, start=1)]


# ---------------------------------------------------------------------------
# Recommendation
# ---------------------------------------------------------------------------


def _summary(e: CandidateEvaluation) -> dict:
    return {
        "id": e.id,
        "name": e.name,
        "rank": e.rank,
        "overall_score": e.overall_score,
        "required_coverage": e.breakdown.required_coverage,
        "nice_to_have_coverage": e.breakdown.nice_coverage,
        "experience_score": e.breakdown.experience_score,
        "years_experience": e.years_experience,
        "strengths": e.strengths,
        "gaps": e.gaps,
        "missing_must_haves": e.missing_must_haves,
    }


def _must_have_count(e: CandidateEvaluation, job: JobProfile) -> str:
    total = sum(1 for r in job.requirements if r.required)
    return f"covers {total - len(e.missing_must_haves)}/{total} must-haves" if total else "no must-haves were listed"


def fallback_reasoning(ranked: list[CandidateEvaluation], job: JobProfile) -> str:
    top = ranked[0]
    parts = [f"{top.name} ranks #1 with {top.overall_score}%: {_must_have_count(top, job)}"]
    if top.years_experience is not None:
        parts[0] += f", {top.years_experience:g}+ years of experience"
    parts[0] += "."
    if top.strengths:
        parts.append(f"Strongest in {', '.join(top.strengths)}.")
    if len(ranked) > 1:
        second = ranked[1]
        gap = f" but is missing {', '.join(second.missing_must_haves[:2])}" if second.missing_must_haves else ""
        parts.append(f"{second.name} is next ({second.overall_score}%){gap}.")
    return " ".join(parts)


def fallback_focus(top: CandidateEvaluation) -> list[str]:
    focus = [f"Probe experience with {g}, which the CV doesn't show." for g in top.missing_must_haves]
    focus += [f"Ask how they would close the gap in {g}." for g in top.gaps if g not in top.missing_must_haves]
    if not focus and top.strengths:
        focus.append(f"Verify depth in {top.strengths[0]} with a concrete project example.")
    return focus[:MAX_INTERVIEW_FOCUS] or ["Confirm the CV's experience claims with concrete examples."]


def _clean_focus(items: list[str]) -> list[str]:
    return [s.strip() for s in items if s and s.strip()][:MAX_INTERVIEW_FOCUS]


async def recommend(ranked: list[CandidateEvaluation], job: JobProfile) -> tuple[Recommendation, ResponseMeta]:
    """Explain why the #1 ranked candidate (chosen in code) is recommended."""
    if not ranked:
        raise ValueError("recommend() needs at least one ranked candidate")
    top = ranked[0]
    meta = ResponseMeta()
    headline = f"Recommended: {top.name} ({top.overall_score}%)"

    def fallback(warning: str, focus: list[str] | None = None) -> tuple[Recommendation, ResponseMeta]:
        meta.status = "degraded"
        meta.warnings.append(warning)
        return (
            Recommendation(
                candidate_id=top.id,
                candidate_name=top.name,
                headline=headline,
                reasoning=fallback_reasoning(ranked, job),
                interview_focus=focus or fallback_focus(top),
                source="fallback",
            ),
            meta,
        )

    payload = {
        "role": job.role_title or "the role",
        "recommended": _summary(top),
        "others": [_summary(e) for e in ranked[1 : 1 + MAX_COMPARED]],
    }
    try:
        result = await call_llm(
            [
                {"role": "system", "content": load_prompt("recruiter_recommendation")},
                {"role": "user", "content": f"<candidates>\n{json.dumps(payload, indent=1)}\n</candidates>"},
            ],
            RecommendationText,
            task="recruiter_recommendation",
            temperature=0.2,
        )
    except LLMError as e:
        log.warning("recommendation fell back to the template: %s", e)
        return fallback("AI explanation was unavailable; the recommendation summary was built from the scores.")

    meta.llm_calls += result.attempts
    text = result.data
    reasoning = text.reasoning.strip()
    focus = _clean_focus(text.interview_focus)
    if not reasoning or top.name.lower() not in reasoning.lower():
        return fallback("The AI explanation didn't describe the recommended candidate, so a rule-based summary is shown.", focus)

    return (
        Recommendation(
            candidate_id=top.id,
            candidate_name=top.name,
            headline=headline,
            reasoning=reasoning,
            interview_focus=focus or fallback_focus(top),
            source="llm",
        ),
        meta,
    )
