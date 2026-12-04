"""Shared schemas used by both the applicant and recruiter sides.

Owned by the shared core. Agree on changes with the whole team before editing.

Two kinds of models live here:
- *Extraction* models: what the LLM must return (sent to the model as a JSON schema).
- *Profile / match* models: what the rest of the app works with, after validation,
  evidence checks and scoring done in code.
"""

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")

Importance = Literal["high", "medium", "low"]
Source = Literal["llm", "fallback"]


# ---------------------------------------------------------------------------
# API envelope
# ---------------------------------------------------------------------------


class ResponseMeta(BaseModel):
    status: Literal["ok", "degraded"] = "ok"
    warnings: list[str] = Field(default_factory=list)
    llm_calls: int = 0

    @classmethod
    def merge(cls, *metas: "ResponseMeta") -> "ResponseMeta":
        """Combine the meta of several service calls into one response meta."""
        return cls(
            status="degraded" if any(m.status == "degraded" for m in metas) else "ok",
            warnings=[w for m in metas for w in m.warnings],
            llm_calls=sum(m.llm_calls for m in metas),
        )


class ApiResponse(BaseModel, Generic[T]):
    """Every endpoint returns this envelope: {data, meta}."""

    data: T
    meta: ResponseMeta = Field(default_factory=ResponseMeta)


# ---------------------------------------------------------------------------
# LLM extraction output (the JSON schema the model must follow)
# ---------------------------------------------------------------------------


def _all_fields_required(schema: dict) -> None:
    # Python defaults keep the models easy to build in code (fallback, tests), but the schema
    # sent to the model marks every field required, so it can't silently skip fields.
    schema["required"] = list(schema.get("properties", {}))


class LLMOutput(BaseModel):
    model_config = ConfigDict(json_schema_extra=_all_fields_required)


class ExtractedSkill(LLMOutput):
    name: str = Field(description="One atomic skill, e.g. 'React' or 'Team Leadership'")
    category: str = Field(default="Other", description="Domain, e.g. Frontend, Backend, Cloud, Data, Soft Skill")
    years: float | None = Field(default=None, description="Years of experience if stated or derivable, else null")
    evidence: str = Field(default="", description="Short quote copied verbatim from the CV")


class CVExtraction(LLMOutput):
    is_cv: bool = Field(default=True, description="False if the text is not a CV/resume")
    candidate_name: str | None = None
    headline: str | None = Field(default=None, description="Current or most recent role")
    total_years_experience: float | None = None
    skills: list[ExtractedSkill] = Field(default_factory=list)


class JobRequirement(LLMOutput):
    name: str = Field(description="One atomic skill or qualification")
    category: str = "Other"
    importance: Importance = "medium"
    required: bool = Field(default=True, description="True = must-have, False = nice-to-have")
    min_years: float | None = None
    alternatives: list[str] = Field(
        default_factory=list,
        description="Other options that fully satisfy this requirement ('FastAPI or Django')",
    )
    related_skills: list[str] = Field(
        default_factory=list,
        description="Up to 4 skills that partially transfer to this requirement",
    )


class JDExtraction(LLMOutput):
    is_job_description: bool = True
    role_title: str | None = None
    seniority: str | None = None
    domain: str | None = None
    requirements: list[JobRequirement] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Profiles used by the rest of the app
# ---------------------------------------------------------------------------


class CandidateSkill(ExtractedSkill):
    verified: bool = Field(default=False, description="Evidence or skill name found in the CV text")


class CandidateProfile(BaseModel):
    name: str | None = None
    headline: str | None = None
    total_years_experience: float | None = None
    skills: list[CandidateSkill] = Field(default_factory=list)
    source: Source = "llm"


class JobProfile(BaseModel):
    role_title: str | None = None
    seniority: str | None = None
    domain: str | None = None
    requirements: list[JobRequirement] = Field(default_factory=list)
    source: Source = "llm"


# ---------------------------------------------------------------------------
# Matching result (calculated in code, never by the LLM)
# ---------------------------------------------------------------------------


class SkillMatch(BaseModel):
    requirement: str
    skill: str
    evidence: str = ""
    verified: bool = False
    importance: Importance
    required: bool


class PartialMatch(BaseModel):
    requirement: str
    via_skill: str
    note: str
    importance: Importance
    required: bool


class MissingSkill(BaseModel):
    requirement: str
    category: str = "Other"
    importance: Importance
    required: bool


class MatchResult(BaseModel):
    match_score: int = Field(ge=0, le=100)
    required_coverage: int = Field(ge=0, le=100, description="% of must-have requirements covered")
    nice_coverage: int = Field(ge=0, le=100, description="% of nice-to-have requirements covered")
    have: list[SkillMatch] = Field(default_factory=list)
    partial: list[PartialMatch] = Field(default_factory=list)
    missing: list[MissingSkill] = Field(default_factory=list)
    extra_skills: list[str] = Field(default_factory=list, description="Candidate skills the job doesn't ask for")
