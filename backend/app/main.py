from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.routers import applicant, files, recruiter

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
def health() -> dict:
    return {"status": "ok", "model": settings.llm_model}
