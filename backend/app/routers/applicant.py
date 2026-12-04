"""Applicant dashboard: gap analysis and upskilling roadmap."""

import asyncio

from fastapi import APIRouter, HTTPException

from app.schemas.applicant import AnalyzeRequest, GapAnalysis, Roadmap, RoadmapRequest
from app.schemas.common import ApiResponse, ResponseMeta
from app.services.extraction import InputError, extract_candidate, extract_job
from app.services.matching import match
from app.services.roadmap import build_roadmap, readiness, summary

router = APIRouter(prefix="/api/applicant", tags=["applicant"])


@router.post("/analyze", response_model=ApiResponse[GapAnalysis])
async def analyze(req: AnalyzeRequest) -> ApiResponse[GapAnalysis]:
    """Compare a CV with a job description: what the applicant has, partially has, and is missing."""
    try:
        (candidate, cv_meta), (job, jd_meta) = await asyncio.gather(
            extract_candidate(req.cv_text), extract_job(req.jd_text)
        )
    except InputError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e

    result = match(candidate, job)
    return ApiResponse(
        data=GapAnalysis(
            candidate=candidate,
            job=job,
            match=result,
            readiness=readiness(result),
            summary=summary(candidate, job, result),
        ),
        meta=ResponseMeta.merge(cv_meta, jd_meta),
    )


@router.post("/roadmap", response_model=ApiResponse[Roadmap])
async def roadmap(req: RoadmapRequest) -> ApiResponse[Roadmap]:
    """Time-bound upskilling roadmap for the gaps found by /analyze, ordered by impact on the match score."""
    data, meta = await build_roadmap(req)
    return ApiResponse(data=data, meta=meta)
