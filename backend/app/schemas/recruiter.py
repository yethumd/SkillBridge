"""Recruiter-side request/response models: multi-CV evaluation and the skill knowledge graph."""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import Importance, JobProfile, LLMOutput, MatchResult

Source = Literal["llm", "fallback"]

# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------


class CandidateInput(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    cv_text: str = Field(min_length=1, max_length=200_000)


class EvaluateRequest(BaseModel):
    jd_text: str = Field(min_length=1, max_length=200_000)
    candidates: list[CandidateInput] = Field(min_length=2, max_length=5)
    blind_mode: bool = False


# ---------------------------------------------------------------------------
# Ranking (calculated in code)
# ---------------------------------------------------------------------------


class ScoreBreakdown(BaseModel):
    required_coverage: int = Field(ge=0, le=100)
    nice_coverage: int = Field(ge=0, le=100)
    experience_score: int = Field(ge=0, le=100)


class CandidateEvaluation(BaseModel):
    id: str
    name: str
    rank: int
    overall_score: int = Field(ge=0, le=100)
    breakdown: ScoreBreakdown
    years_experience: float | None
    missing_must_haves: list[str]
    strengths: list[str]
    gaps: list[str]
    match: MatchResult
    source: Source


# ---------------------------------------------------------------------------
# Recommendation (code picks, LLM explains)
# ---------------------------------------------------------------------------


class RecommendationText(LLMOutput):
    """What the LLM returns: an explanation of a pick that code already made."""

    reasoning: str = Field(default="", description="2-4 sentences on why the chosen candidate fits best")
    interview_focus: list[str] = Field(default_factory=list, description="1-3 things to check in the interview")


class Recommendation(BaseModel):
    candidate_id: str
    candidate_name: str
    headline: str
    reasoning: str
    interview_focus: list[str]
    source: Source


# ---------------------------------------------------------------------------
# Skill knowledge graph (built in code)
# ---------------------------------------------------------------------------


class GraphNode(BaseModel):
    id: str
    label: str
    type: Literal["job", "candidate", "skill", "domain"]
    is_requirement: bool = False
    required: bool = False
    importance: Importance | None = None
    covered_by: int = 0
    uncovered: bool = False
    score: int | None = None
    rank: int | None = None


class GraphEdge(BaseModel):
    source: str
    target: str
    relation: Literal["requires", "has", "partial", "in_domain"]


class GraphInsights(BaseModel):
    uncovered_requirements: list[str] = Field(default_factory=list)
    most_common_skills: list[tuple[str, int]] = Field(default_factory=list)
    unique_strengths: dict[str, list[str]] = Field(default_factory=dict)


class SkillGraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    insights: GraphInsights


class RecruiterEvaluation(BaseModel):
    job: JobProfile
    candidates: list[CandidateEvaluation]
    recommendation: Recommendation
    graph: SkillGraph
