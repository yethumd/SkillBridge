"""Recruiter dashboard: multi-CV evaluation and skill knowledge graph."""

import asyncio

from fastapi import APIRouter, HTTPException

from app.schemas.common import ApiResponse, CandidateProfile, ResponseMeta
from app.schemas.recruiter import CandidateInput, EvaluateRequest, RecruiterEvaluation
from app.services.extraction import InputError, extract_candidate, extract_job
from app.services.graph import build_graph
from app.services.matching import match
from app.services.ranking import evaluate_candidate, rank_candidates, recommend

router = APIRouter(prefix="/api/recruiter", tags=["recruiter"])


async def _extract(c: CandidateInput, display_name: str) -> tuple[CandidateProfile, ResponseMeta]:
    try:
        return await extract_candidate(c.cv_text)
    except InputError as e:
        raise HTTPException(status_code=422, detail=f"CV for '{display_name}' is empty or too short.") from e


@router.post("/evaluate", response_model=ApiResponse[RecruiterEvaluation])
async def evaluate(req: EvaluateRequest) -> ApiResponse[RecruiterEvaluation]:
    """Rank 2-5 CVs against one job description, recommend one, and build the skill graph."""
    if len({c.id for c in req.candidates}) != len(req.candidates):
        raise HTTPException(status_code=422, detail="Each candidate needs a unique id.")

    # Blind mode hides names everywhere (table, graph, recommendation) to reduce bias.
    names = {
        c.id: (f"Candidate {i}" if req.blind_mode else c.name.strip() or f"Candidate {i}")
        for i, c in enumerate(req.candidates, start=1)
    }

    try:
        job_task = extract_job(req.jd_text)
        (job, jd_meta), *extracted = await asyncio.gather(
            job_task, *[_extract(c, names[c.id]) for c in req.candidates]
        )
    except InputError as e:
        raise HTTPException(status_code=422, detail="The job description is empty or too short.") from e

    profiles = {c.id: profile for c, (profile, _) in zip(req.candidates, extracted)}
    ranked = rank_candidates(
        [evaluate_candidate(c.id, names[c.id], profiles[c.id], job, match(profiles[c.id], job)) for c in req.candidates]
    )
    graph = build_graph(job, ranked, profiles)
    recommendation, rec_meta = await recommend(ranked, job)

    meta = ResponseMeta.merge(jd_meta, *(m for _, m in extracted), rec_meta)
    meta.warnings = list(dict.fromkeys(meta.warnings))  # the same fallback warning per CV reads as noise
    return ApiResponse(
        data=RecruiterEvaluation(job=job, candidates=ranked, recommendation=recommendation, graph=graph),
        meta=meta,
    )
