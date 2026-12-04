import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.llm import gateway
from app.routers import applicant, files, recruiter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

settings = get_settings()

app = FastAPI(
    title="SkillBridge API",
    description="AI-powered recruitment & career gap analysis platform",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# All routers are registered here once, so feature work never needs to edit this file.
app.include_router(files.router)
app.include_router(applicant.router)
app.include_router(recruiter.router)


@app.get("/api/health", tags=["health"])
async def health() -> dict:
    return {
        "status": "ok",
        "model": settings.llm_model,
        "llm_reachable": await gateway.ping(),
        "chaos_mode": settings.llm_chaos_mode,
    }
