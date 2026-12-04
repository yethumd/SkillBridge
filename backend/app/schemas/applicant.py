"""Applicant-side request/response models."""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import CandidateProfile, JobProfile, LLMOutput, MatchResult

# ---------------------------------------------------------------------------
# Gap analysis
# ---------------------------------------------------------------------------


class AnalyzeRequest(BaseModel):
    cv_text: str = Field(min_length=1, max_length=200_000)
    jd_text: str = Field(min_length=1, max_length=200_000)


class Readiness(BaseModel):
    level: Literal["apply_now", "apply_with_prep", "upskill_first"]
    label: str
    reason: str


class GapAnalysis(BaseModel):
    candidate: CandidateProfile
    job: JobProfile
    match: MatchResult
    readiness: Readiness
    summary: str


# ---------------------------------------------------------------------------
# Upskilling roadmap
# ---------------------------------------------------------------------------


class RoadmapRequest(BaseModel):
    job: JobProfile
    match: MatchResult = Field(description="The `match` object returned by /analyze")
    timeframe_weeks: int = Field(ge=1, le=52)
    hours_per_week: int = Field(ge=1, le=60)


class RoadmapWeek(BaseModel):
    week: int
    focus: list[str]
    goals: list[str]
    resources: list[str]
    milestone: str


class RoadmapPhase(BaseModel):
    title: str
    skills: list[str]
    weeks: list[int]
    proof_project: str
    cv_bullet: str
    projected_score: int = Field(ge=0, le=100, description="Match score once this phase is done")
    is_capstone: bool = False


class Roadmap(BaseModel):
    target_role: str
    timeframe_weeks: int
    hours_per_week: int
    current_score: int
    target_score: int
    phases: list[RoadmapPhase]
    weeks: list[RoadmapWeek]
    deferred_skills: list[str] = Field(default_factory=list, description="Gaps that don't fit the time budget")
    feasibility_note: str


# What the LLM writes for the plan skeleton built in code.


class WeekContent(LLMOutput):
    week: int
    goals: list[str] = Field(default_factory=list, description="2-3 concrete learning goals")
    resources: list[str] = Field(default_factory=list, description="1-3 well-known resources, names only, no URLs")
    milestone: str = ""


class PhaseContent(LLMOutput):
    phase: int = Field(description="Phase number from the plan")
    title: str = ""
    proof_project: str = ""
    cv_bullet: str = ""


class RoadmapContent(LLMOutput):
    weeks: list[WeekContent] = Field(default_factory=list)
    phases: list[PhaseContent] = Field(default_factory=list)
