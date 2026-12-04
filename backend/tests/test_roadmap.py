import asyncio

import pytest

from app.llm.gateway import LLMError, LLMResult
from app.schemas.applicant import PhaseContent, RoadmapContent, RoadmapRequest, WeekContent
from app.schemas.common import JobProfile, MatchResult, MissingSkill, PartialMatch, SkillMatch
from app.services import roadmap as rm


def _match(required_coverage: int = 50, **kw) -> MatchResult:
    have = [SkillMatch(requirement="React", skill="React", importance="high", required=True)]
    partial = [PartialMatch(requirement="TypeScript", via_skill="JavaScript", note="", importance="high", required=True)]
    missing = [
        MissingSkill(requirement="Cypress", importance="medium", required=True),
        MissingSkill(requirement="AWS", importance="low", required=False),
    ]
    return MatchResult(
        match_score=kw.get("score", 50),
        required_coverage=required_coverage,
        nice_coverage=0,
        have=kw.get("have", have),
        partial=kw.get("partial", partial),
        missing=kw.get("missing", missing),
    )


def _request(weeks: int, hours: int, match: MatchResult | None = None) -> RoadmapRequest:
    return RoadmapRequest(
        job=JobProfile(role_title="Frontend Engineer"),
        match=match or _match(),
        timeframe_weeks=weeks,
        hours_per_week=hours,
    )


@pytest.fixture
def llm_ok(monkeypatch):
    async def fake(messages, schema, **kw):
        return LLMResult(
            data=RoadmapContent(
                weeks=[WeekContent(week=i, goals=[f"goal {i}"], resources=["Docs"], milestone=f"m{i}") for i in range(1, 60)],
                phases=[PhaseContent(phase=i, title=f"P{i}", proof_project="proj", cv_bullet="Built X") for i in range(1, 20)],
            ),
            attempts=1,
            seconds=0.1,
        )

    monkeypatch.setattr(rm, "call_llm", fake)


@pytest.fixture
def llm_down(monkeypatch):
    async def fake(messages, schema, **kw):
        raise LLMError("down")

    monkeypatch.setattr(rm, "call_llm", fake)


def test_week_count_matches_timeframe(llm_ok):
    roadmap, meta = asyncio.run(rm.build_roadmap(_request(weeks=12, hours=10)))
    assert [w.week for w in roadmap.weeks] == list(range(1, 13))
    assert meta.status == "ok"
    assert roadmap.weeks[0].goals == ["goal 1"]


def test_impact_order_and_projected_scores(llm_ok):
    roadmap, _ = asyncio.run(rm.build_roadmap(_request(weeks=12, hours=10)))
    skill_phases = [p for p in roadmap.phases if not p.is_capstone]
    # Biggest score gain first: Cypress (missing must-have, +2.0), TypeScript (partial, +1.5), AWS (nice-to-have)
    assert [p.skills[0] for p in skill_phases] == ["Cypress", "TypeScript", "AWS"]
    scores = [p.projected_score for p in skill_phases]
    assert scores == sorted(scores) and scores[-1] == 100
    assert roadmap.target_score == 100
    assert roadmap.deferred_skills == []


def test_tight_budget_defers_skills(llm_ok):
    roadmap, _ = asyncio.run(rm.build_roadmap(_request(weeks=2, hours=10)))
    assert roadmap.deferred_skills  # 20 h can't cover TypeScript (13 h) + Cypress (15 h) + AWS (8 h)
    assert "fit." in roadmap.feasibility_note
    assert len(roadmap.weeks) == 2


def test_spare_weeks_become_capstone(llm_ok):
    roadmap, _ = asyncio.run(rm.build_roadmap(_request(weeks=26, hours=20)))
    assert roadmap.phases[-1].is_capstone
    assert roadmap.phases[-1].title == "P4"  # LLM text applied, structure from code
    assert roadmap.weeks[-1].focus == [rm.CAPSTONE_TITLE]


def test_llm_failure_uses_templates(llm_down):
    roadmap, meta = asyncio.run(rm.build_roadmap(_request(weeks=4, hours=10)))
    assert meta.status == "degraded"
    assert all(w.goals and w.milestone for w in roadmap.weeks)
    assert all(p.proof_project and p.cv_bullet for p in roadmap.phases)


def test_no_gaps(llm_ok):
    m = _match(required_coverage=100, score=100, partial=[], missing=[])
    roadmap, _ = asyncio.run(rm.build_roadmap(_request(weeks=4, hours=5, match=m)))
    assert "already cover every requirement" in roadmap.feasibility_note
    assert roadmap.target_score == 100


@pytest.mark.parametrize(
    ("coverage", "missing_high_must", "level"),
    [(100, False, "apply_now"), (90, True, "apply_with_prep"), (70, False, "apply_with_prep"), (40, False, "upskill_first")],
)
def test_readiness(coverage, missing_high_must, level):
    missing = [MissingSkill(requirement="Go", importance="high", required=True)] if missing_high_must else []
    assert rm.readiness(_match(required_coverage=coverage, missing=missing)).level == level
