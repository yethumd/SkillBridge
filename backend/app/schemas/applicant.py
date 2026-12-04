"""Applicant-side request/response models."""

from pydantic import BaseModel, Field

from app.schemas.common import CandidateProfile, JobProfile, MatchResult


class AnalyzeRequest(BaseModel):
    cv_text: str = Field(min_length=1, max_length=200_000)
    jd_text: str = Field(min_length=1, max_length=200_000)


class GapAnalysis(BaseModel):
    candidate: CandidateProfile
    job: JobProfile
    match: MatchResult
