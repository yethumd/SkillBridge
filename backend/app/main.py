import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core import users
from app.core.config import get_settings
from app.core.deps import get_current_user, require_role
from app.core.security import check_secret, hash_password
from app.llm import gateway
from app.routers import applicant, auth, files, recruiter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("skillbridge")

settings = get_settings()

DEMO_ACCOUNTS = [
    # (email setting, full name, role, company)
    ("demo_applicant_email", "Demo Applicant", "applicant", None),
    ("demo_recruiter_email", "Demo Recruiter", "recruiter", "SkillBridge Demo"),
]


def create_demo_accounts() -> None:
    """One applicant and one recruiter from .env, so the app can be tried without signing up."""
    s = get_settings()
    if not s.demo_password:
        return
    for setting, name, role, company in DEMO_ACCOUNTS:
        email = getattr(s, setting).strip().lower()
        if email and users.get_by_email(email) is None:
            users.create_user(name, email, hash_password(s.demo_password), role, company)
            log.info("Created demo %s account %s", role, email)


@asynccontextmanager
async def lifespan(_: FastAPI):
    check_secret()  # refuse to start without a strong JWT_SECRET
    users.init_db()
    create_demo_accounts()
    yield


app = FastAPI(
    title="SkillBridge API",
    description="AI-powered recruitment & career gap analysis platform",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,  # the refresh token is an httpOnly cookie
    allow_methods=["*"],
    allow_headers=["*"],
)

# All routers are registered here. Access rules are applied here too, so the routers
# themselves don't change: applicants and recruiters each get only their own workspace.
app.include_router(auth.router)
app.include_router(files.router, dependencies=[Depends(get_current_user)])
app.include_router(applicant.router, dependencies=[Depends(require_role("applicant"))])
app.include_router(recruiter.router, dependencies=[Depends(require_role("recruiter"))])


@app.get("/api/health", tags=["health"])
async def health() -> dict:
    return {
        "status": "ok",
        "model": settings.llm_model,
        "llm_reachable": await gateway.ping(),
        "chaos_mode": settings.llm_chaos_mode,
    }
