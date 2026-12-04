"""Candidate ranking (code only) and the recommendation (code picks, LLM explains)."""

import asyncio

import pytest

from app.llm.gateway import LLMError, LLMResult
from app.schemas.common import CandidateProfile, CandidateSkill, JobProfile, JobRequirement
from app.schemas.recruiter import RecommendationText
from app.services import ranking
from app.services.matching import match


def req(name, required=True, importance="high", min_years=None):
    return JobRequirement(name=name, required=required, importance=importance, min_years=min_years)


def cand(*skills, years=None):
    return CandidateProfile(skills=[CandidateSkill(name=s, evidence=s, verified=True) for s in skills], total_years_experience=years)


JOB = JobProfile(
    role_title="Backend Engineer",
    requirements=[req("Python"), req("FastAPI"), req("AWS", min_years=None), req("Redis", required=False, importance="low")],
)


def evaluate(cid, profile, job=JOB):
    return ranking.evaluate_candidate(cid, cid.title(), profile, job, match(profile, job))


# --- experience score -------------------------------------------------------


def test_experience_unknown_years_is_neutral_50():
    assert ranking.experience_score(None, JOB) == 50


def test_experience_uses_default_target_when_job_states_none():
    assert ranking.target_years(JOB) == ranking.DEFAULT_TARGET_YEARS == 3
    assert ranking.experience_score(1.5, JOB) == 50
    assert ranking.experience_score(10, JOB) == 100


def test_experience_target_is_highest_min_years():
    job = JobProfile(requirements=[req("Python", min_years=2), req("AWS", min_years=5)])
    assert ranking.target_years(job) == 5
    assert ranking.experience_score(4, job) == 80


# --- one candidate ------------------------------------------------------------


def test_overall_formula_and_breakdown():
    e = evaluate("asha", cand("Python", "FastAPI", "AWS", "Redis", years=6))
    assert e.breakdown.model_dump() == {"required_coverage": 100, "nice_coverage": 100, "experience_score": 100}
    assert e.overall_score == 100

    e = evaluate("ravi", cand("Python", "FastAPI", years=None))
    # required 2/3 -> 67, nice 0, experience 50 -> 0.6*67 + 0 + 0.2*50 = 50.2
    assert (e.breakdown.required_coverage, e.overall_score) == (67, 50)


def test_missing_must_haves_flagged_but_candidate_kept():
    e = evaluate("ravi", cand("Python", "FastAPI", years=4))
    assert e.missing_must_haves == ["AWS"]
    assert e.gaps[0] == "AWS"  # must-haves first, before the nice-to-have Redis
    assert "Redis" in e.gaps


def test_strengths_are_top_have_by_importance():
    job = JobProfile(requirements=[req("Git", importance="low"), req("Python", importance="high"), req("SQL", importance="medium"), req("Docker", importance="high")])
    e = evaluate("x", cand("Git", "Python", "SQL", "Docker"), job)
    assert e.strengths == ["Python", "Docker", "SQL"]


def test_source_follows_profile():
    p = cand("Python")
    p.source = "fallback"
    assert evaluate("x", p).source == "fallback"


# --- ranking ------------------------------------------------------------------


def test_rank_order_by_overall_score():
    evals = [evaluate("low", cand("Python", years=1)), evaluate("top", cand("Python", "FastAPI", "AWS", years=5)), evaluate("mid", cand("Python", "FastAPI", years=3))]
    ranked = ranking.rank_candidates(evals)
    assert [(e.rank, e.id) for e in ranked] == [(1, "top"), (2, "mid"), (3, "low")]


def _with(e, **changes):
    return e.model_copy(update=changes)


def test_tie_breaks_required_coverage_then_fewer_missing_must_haves():
    base = evaluate("a", cand("Python", years=3))
    a = _with(base, id="a", overall_score=70, breakdown=base.breakdown.model_copy(update={"required_coverage": 60}), missing_must_haves=["X"])
    b = _with(base, id="b", overall_score=70, breakdown=base.breakdown.model_copy(update={"required_coverage": 80}), missing_must_haves=["X", "Y"])
    c = _with(base, id="c", overall_score=70, breakdown=base.breakdown.model_copy(update={"required_coverage": 60}), missing_must_haves=[])
    assert [e.id for e in ranking.rank_candidates([a, b, c])] == ["b", "c", "a"]


def test_full_ties_keep_input_order():
    e = evaluate("a", cand("Python", years=3))
    ranked = ranking.rank_candidates([_with(e, id="first"), _with(e, id="second")])
    assert [x.id for x in ranked] == ["first", "second"]


# --- recommendation -------------------------------------------------------------


def _ranked():
    return ranking.rank_candidates([evaluate("asha", cand("Python", "FastAPI", "AWS", years=6)), evaluate("ravi", cand("Python", "FastAPI", years=2))])


def test_fallback_recommendation_names_the_top_candidate(monkeypatch):
    async def down(*_a, **_k):
        raise LLMError("down")

    monkeypatch.setattr(ranking, "call_llm", down)
    rec, meta = asyncio.run(ranking.recommend(_ranked(), JOB))
    assert rec.candidate_id == "asha" and rec.source == "fallback"
    assert rec.headline.startswith("Recommended: Asha (")
    assert "Asha ranks #1" in rec.reasoning and "Ravi" in rec.reasoning
    assert rec.interview_focus and meta.status == "degraded" and meta.warnings


def test_llm_recommendation_explains_code_pick(monkeypatch):
    seen = {}

    async def fake(messages, schema, **kwargs):
        seen["user"] = messages[-1]["content"]
        return LLMResult(data=RecommendationText(reasoning="Asha covers every must-have.", interview_focus=["Ask about AWS scale", "", "b", "c", "d"]), attempts=1, seconds=0.1)

    monkeypatch.setattr(ranking, "call_llm", fake)
    rec, meta = asyncio.run(ranking.recommend(_ranked(), JOB))
    assert rec.source == "llm" and rec.candidate_id == "asha" and meta.status == "ok" and meta.llm_calls == 1
    assert rec.interview_focus == ["Ask about AWS scale", "b", "c"]  # empty dropped, max 3
    assert "<candidates>" in seen["user"] and "cv_text" not in seen["user"]


def test_llm_reasoning_about_someone_else_is_replaced(monkeypatch):
    async def fake(*_a, **_k):
        return LLMResult(data=RecommendationText(reasoning="Ravi is the strongest choice.", interview_focus=["x"]), attempts=1, seconds=0.1)

    monkeypatch.setattr(ranking, "call_llm", fake)
    rec, meta = asyncio.run(ranking.recommend(_ranked(), JOB))
    assert rec.candidate_id == "asha" and "Asha ranks #1" in rec.reasoning and rec.source == "fallback"
    assert meta.warnings


def test_single_candidate_recommendation_has_no_comparison(monkeypatch):
    async def down(*_a, **_k):
        raise LLMError("down")

    monkeypatch.setattr(ranking, "call_llm", down)
    only = ranking.rank_candidates([evaluate("asha", cand("Python", years=1))])
    rec, _ = asyncio.run(ranking.recommend(only, JOB))
    assert rec.candidate_id == "asha" and "Asha ranks #1" in rec.reasoning


def test_recommend_rejects_empty_list():
    with pytest.raises(ValueError):
        asyncio.run(ranking.recommend([], JOB))


def test_job_without_nice_to_haves_renormalises_weights():
    job = JobProfile(requirements=[req("Python"), req("FastAPI")])
    e = evaluate("asha", cand("Python", "FastAPI", years=5), job)
    assert e.overall_score == 100  # not capped at 80 by an empty nice-to-have group
