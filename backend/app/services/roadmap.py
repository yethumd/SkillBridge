"""Applicant guidance: readiness verdict, summary and the upskilling roadmap.

The roadmap is planned in code (priorities, time budget, week schedule, projected
scores) and only the wording (goals, resources, projects, CV bullets) comes from the LLM.
If the LLM fails, templates fill the same plan, so the roadmap is always available.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field

from app.core.config import get_settings
from app.llm.gateway import LLMError, call_llm
from app.llm.prompt_loader import load_prompt
from app.schemas.applicant import (
    Readiness,
    Roadmap,
    RoadmapContent,
    RoadmapPhase,
    RoadmapRequest,
    RoadmapWeek,
)
from app.schemas.common import CandidateProfile, Importance, JobProfile, MatchResult, ResponseMeta
from app.services.matching import IMPORTANCE_WEIGHT, NICE_TO_HAVE_FACTOR, PARTIAL_CREDIT

log = logging.getLogger("skillbridge.roadmap")

# Readiness thresholds (required-skill coverage, %)
APPLY_NOW_COVERAGE = 85
APPLY_WITH_PREP_COVERAGE = 60

# Estimated study hours to close one gap
HOURS_BY_IMPORTANCE: dict[str, int] = {"high": 25, "medium": 15, "low": 8}
PARTIAL_HOURS_FACTOR = 0.5  # already partly there -> half the effort
MAX_GAPS = 30

CAPSTONE_TITLE = "Capstone project & interview prep"


# ---------------------------------------------------------------------------
# Readiness and summary
# ---------------------------------------------------------------------------


def readiness(match: MatchResult) -> Readiness:
    blockers = [m.requirement for m in match.missing if m.required and m.importance == "high"]
    must_total = sum(1 for x in (*match.have, *match.partial, *match.missing) if x.required)
    must_have = sum(1 for x in match.have if x.required)

    if match.required_coverage >= APPLY_NOW_COVERAGE and not blockers:
        return Readiness(
            level="apply_now",
            label="Apply now",
            reason=f"You cover {must_have} of {must_total} must-have requirements with no critical gaps.",
        )
    if match.required_coverage >= APPLY_WITH_PREP_COVERAGE:
        focus = blockers or [m.requirement for m in match.missing if m.required][:2] or [p.requirement for p in match.partial][:2]
        tail = f" Prepare {', '.join(focus)} before interviews." if focus else ""
        return Readiness(
            level="apply_with_prep",
            label="Apply, but prepare",
            reason=f"You cover {match.required_coverage}% of the must-haves.{tail}",
        )
    gaps = blockers or [m.requirement for m in match.missing if m.required][:3]
    return Readiness(
        level="upskill_first",
        label="Upskill first",
        reason=f"You cover {match.required_coverage}% of the must-haves. Close the key gaps first"
        + (f": {', '.join(gaps)}." if gaps else "."),
    )


def summary(candidate: CandidateProfile, job: JobProfile, match: MatchResult) -> str:
    role = job.role_title or "this role"
    who = candidate.name or "You"
    verb = "match" if who == "You" else "matches"
    text = (
        f"{who} {verb} {match.match_score}% of {role}: {len(match.have)} requirement(s) covered, "
        f"{len(match.partial)} partially covered and {len(match.missing)} missing."
    )
    top = [m.requirement for m in sorted(match.missing, key=lambda m: -_weight(m.importance, m.required))][:3]
    if top:
        text += f" Biggest gaps: {', '.join(top)}."
    return text


# ---------------------------------------------------------------------------
# Roadmap planning (code)
# ---------------------------------------------------------------------------


def _weight(importance: Importance, required: bool) -> float:
    return IMPORTANCE_WEIGHT[importance] * (1.0 if required else NICE_TO_HAVE_FACTOR)


@dataclass
class _Gap:
    skill: str
    importance: Importance
    required: bool
    partial: bool
    hours: int
    gain: float  # score weight gained by closing this gap
    weeks: list[int] = field(default_factory=list)


@dataclass
class _Plan:
    weeks: list[list[str]]  # focus skills per week (index 0 = week 1)
    included: list[_Gap]
    deferred: list[_Gap]
    total_weight: float
    earned_weight: float


def _gaps(match: MatchResult) -> list[_Gap]:
    gaps = []
    for m in match.missing:
        w = _weight(m.importance, m.required)
        gaps.append(_Gap(m.requirement, m.importance, m.required, False, HOURS_BY_IMPORTANCE[m.importance], w))
    for p in match.partial:
        w = _weight(p.importance, p.required)
        hours = max(1, round(HOURS_BY_IMPORTANCE[p.importance] * PARTIAL_HOURS_FACTOR))
        gaps.append(_Gap(p.requirement, p.importance, p.required, True, hours, w * (1 - PARTIAL_CREDIT)))
    # Impact first: must-haves, then biggest score gain, then quickest wins.
    gaps.sort(key=lambda g: (not g.required, -g.gain, g.hours))
    return gaps[:MAX_GAPS]


def plan_roadmap(match: MatchResult, timeframe_weeks: int, hours_per_week: int) -> _Plan:
    weights = [_weight(x.importance, x.required) for x in (*match.have, *match.partial, *match.missing)]
    total = sum(weights)
    earned = sum(_weight(h.importance, h.required) for h in match.have) + sum(
        _weight(p.importance, p.required) * PARTIAL_CREDIT for p in match.partial
    )

    budget = timeframe_weeks * hours_per_week
    included: list[_Gap] = []
    deferred: list[_Gap] = []
    used = 0
    for gap in _gaps(match):
        if used + gap.hours <= budget:
            included.append(gap)
            used += gap.hours
        else:
            deferred.append(gap)

    weeks: list[list[str]] = [[] for _ in range(timeframe_weeks)]
    week, capacity = 0, hours_per_week
    for gap in included:
        remaining = gap.hours
        while remaining > 0 and week < timeframe_weeks:
            take = min(remaining, capacity)
            remaining -= take
            capacity -= take
            if gap.skill not in weeks[week]:
                weeks[week].append(gap.skill)
                gap.weeks.append(week + 1)
            if capacity == 0:
                week, capacity = week + 1, hours_per_week

    return _Plan(weeks=weeks, included=included, deferred=deferred, total_weight=total, earned_weight=earned)


def _score(earned: float, total: float) -> int:
    return min(100, round(100 * earned / total)) if total else 0


def _skeleton(plan: _Plan, match: MatchResult) -> tuple[list[RoadmapPhase], list[RoadmapWeek]]:
    """Phases and weeks with structure and scores filled in; text comes from the LLM or templates."""
    phases: list[RoadmapPhase] = []
    earned = plan.earned_weight
    for gap in plan.included:
        earned += gap.gain
        phases.append(
            RoadmapPhase(
                title=gap.skill,
                skills=[gap.skill],
                weeks=gap.weeks,
                proof_project="",
                cv_bullet="",
                projected_score=_score(earned, plan.total_weight),
            )
        )

    free_weeks = [i + 1 for i, focus in enumerate(plan.weeks) if not focus]
    if free_weeks:
        phases.append(
            RoadmapPhase(
                title=CAPSTONE_TITLE,
                skills=[g.skill for g in plan.included] or [],
                weeks=free_weeks,
                proof_project="",
                cv_bullet="",
                projected_score=phases[-1].projected_score if phases else match.match_score,
                is_capstone=True,
            )
        )

    weeks = [
        RoadmapWeek(week=i + 1, focus=focus or [CAPSTONE_TITLE], goals=[], resources=[], milestone="")
        for i, focus in enumerate(plan.weeks)
    ]
    return phases, weeks


def _feasibility_note(plan: _Plan, timeframe_weeks: int, hours_per_week: int) -> str:
    budget = timeframe_weeks * hours_per_week
    needed = sum(g.hours for g in plan.included)
    if not plan.included and not plan.deferred:
        return "You already cover every requirement. Use this time for a portfolio project and interview practice."
    if plan.deferred:
        names = ", ".join(g.skill for g in plan.deferred[:5])
        verb = "doesn't" if len(plan.deferred) == 1 else "don't"
        return (
            f"At {hours_per_week} h/week for {timeframe_weeks} week(s) (~{budget} h), {names} {verb} fit. "
            "The plan covers the highest-impact gaps first; extend the timeframe or weekly hours to include the rest."
        )
    return f"All {len(plan.included)} gap(s) fit: about {needed} of your {budget} available hours, highest impact first."


# ---------------------------------------------------------------------------
# Text: LLM with template fallback
# ---------------------------------------------------------------------------


def _template_week(week: RoadmapWeek, first_week: dict[str, int], last_week: dict[str, int]) -> None:
    if week.focus == [CAPSTONE_TITLE]:
        week.goals = ["Combine the new skills in one capstone project", "Practise interview questions on the new skills"]
        week.resources = ["Your capstone project repository", "Common interview questions for the role"]
        week.milestone = "Capstone progress pushed to GitHub"
        return
    goals, resources = [], []
    for skill in week.focus:
        if first_week.get(skill) == week.week:
            goals.append(f"Learn the fundamentals of {skill}")
        elif last_week.get(skill) == week.week:
            goals.append(f"Apply {skill} in the phase project")
        else:
            goals.append(f"Practise {skill} with hands-on exercises")
        resources.append(f"Official {skill} documentation")
    week.goals = goals
    week.resources = resources[:3]
    week.milestone = f"Finish a working exercise using {', '.join(week.focus)}"


def _template_phase(phase: RoadmapPhase, role: str) -> None:
    skills = ", ".join(phase.skills) or "your core skills"
    if phase.is_capstone:
        phase.proof_project = f"A small end-to-end project for a {role} scenario that uses {skills}"
        phase.cv_bullet = f"Built an end-to-end project combining {skills}"
    else:
        phase.title = f"{skills} foundations"
        phase.proof_project = f"A small, realistic {role} feature built with {skills}"
        phase.cv_bullet = f"Built a {role.lower()} feature using {skills}, published on GitHub"


def _apply_content(
    content: RoadmapContent, phases: list[RoadmapPhase], weeks: list[RoadmapWeek]
) -> int:
    """Copy LLM text onto the skeleton; structure and scores from code always win. Returns gaps filled."""
    filled = 0
    by_week = {w.week: w for w in content.weeks}
    for week in weeks:
        c = by_week.get(week.week)
        if c and c.goals and c.milestone:
            week.goals = [g.strip() for g in c.goals if g.strip()][:4]
            week.resources = [r.strip() for r in c.resources if r.strip()][:3]
            week.milestone = c.milestone.strip()
            filled += 1
    by_phase = {p.phase: p for p in content.phases}
    for i, phase in enumerate(phases, start=1):
        c = by_phase.get(i)
        if c and c.proof_project and c.cv_bullet:
            phase.title = (c.title or phase.title).strip()
            phase.proof_project = c.proof_project.strip()
            phase.cv_bullet = c.cv_bullet.strip()
            filled += 1
    return filled


def _plan_for_prompt(role: str, req: RoadmapRequest, phases: list[RoadmapPhase], weeks: list[RoadmapWeek]) -> str:
    return json.dumps(
        {
            "target_role": role,
            "hours_per_week": req.hours_per_week,
            "phases": [
                {"phase": i, "skills": p.skills, "weeks": p.weeks, "capstone": p.is_capstone}
                for i, p in enumerate(phases, start=1)
            ],
            "weeks": [{"week": w.week, "focus": w.focus} for w in weeks],
        },
        ensure_ascii=False,
    )


async def build_roadmap(req: RoadmapRequest) -> tuple[Roadmap, ResponseMeta]:
    meta = ResponseMeta()
    role = req.job.role_title or "target role"
    plan = plan_roadmap(req.match, req.timeframe_weeks, req.hours_per_week)
    phases, weeks = _skeleton(plan, req.match)

    filled = 0
    try:
        result = await call_llm(
            [
                {"role": "system", "content": load_prompt("roadmap")},
                {"role": "user", "content": f"<plan>\n{_plan_for_prompt(role, req, phases, weeks)}\n</plan>"},
            ],
            RoadmapContent,
            task="roadmap",
            max_output_tokens=8192,
        )
        meta.llm_calls += result.attempts
        filled = _apply_content(result.data, phases, weeks)
    except LLMError as e:
        log.warning("roadmap text fell back to templates: %s", e)
        meta.status = "degraded"
        meta.llm_calls += get_settings().llm_max_retries
        meta.warnings.append("AI roadmap writing was unavailable; the plan uses standard templates.")

    first_week = {g.skill: g.weeks[0] for g in plan.included if g.weeks}
    last_week = {g.skill: g.weeks[-1] for g in plan.included if g.weeks}
    for week in weeks:
        if not week.goals:
            _template_week(week, first_week, last_week)
    for phase in phases:
        if not phase.proof_project:
            _template_phase(phase, role)

    if meta.status == "ok" and filled < len(weeks) + len(phases):
        meta.warnings.append("Some roadmap details were completed from templates.")

    roadmap = Roadmap(
        target_role=role,
        timeframe_weeks=req.timeframe_weeks,
        hours_per_week=req.hours_per_week,
        current_score=req.match.match_score,
        target_score=phases[-1].projected_score if phases else req.match.match_score,
        phases=phases,
        weeks=weeks,
        deferred_skills=[g.skill for g in plan.deferred],
        feasibility_note=_feasibility_note(plan, req.timeframe_weeks, req.hours_per_week),
    )
    return roadmap, meta
