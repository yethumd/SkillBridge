# SkillBridge: guide for Claude Code

AI-powered recruitment and career gap analysis platform with two workspaces: **Applicant** (gap analysis, upskilling roadmap) and **Recruiter** (multi-CV ranking, skill knowledge graph). All AI goes through the company-provided `gemma4:26b` Ollama endpoint.

Two developers work in parallel, each with their own Claude Code session. **The file ownership rules below are how we avoid merge conflicts. Follow them strictly.**

## Team

| Role | Developer | Focus |
|---|---|---|
| **Dev A** | @yethumd | LLM core (gateway, extraction, matching), **Applicant** side, authentication, **frontend look** (theme, app shell, shared components) |
| **Dev B** | teammate | File parsing, fallback dictionary, **Recruiter** side, README |

Before you start, ask the user which developer they are if it isn't clear. Each developer's current tasks are in `docs/tasks/`.

## File ownership

Only edit files owned by the developer you are working for. **If a task needs a change in a file you don't own, stop and tell the user** what change is needed, so they can ask the owner. Don't work around it by copying code into your own files.

| Path | Owner | Notes |
|---|---|---|
| `backend/app/main.py`, `backend/app/core/` | Dev A | All routers are already registered. No edits needed for new endpoints. |
| `backend/app/llm/` (gateway, prompt loader, `prompts/extract_*.txt`, `prompts/roadmap*.txt`) | Dev A | |
| `backend/app/schemas/common.py` | Dev A | **Shared contract.** Changes need both developers' agreement. |
| `backend/app/services/extraction.py`, `matching.py` | Dev A | **Shared core.** Call them; don't edit them. |
| `backend/app/schemas/applicant.py`, `routers/applicant.py`, `services/roadmap.py` | Dev A | |
| `frontend/src/pages/applicant/`, `frontend/src/types/applicant.ts` | Dev A | |
| `backend/app/routers/auth.py`, `schemas/auth.py`, `core/security.py`, `core/users.py`, `core/deps.py`, `tests/conftest.py` | Dev A | Authentication. Other routers are protected in `main.py`, not in their own files. |
| `frontend/src/auth/`, `frontend/src/main.tsx` (phase 4) | Dev A | Login screen, session, `UserMenu`, `useAuth()`. Dev B uses the exports, doesn't edit. |
| `docs/ARCHITECTURE.md` | Dev A | |
| `backend/app/parsing/`, `backend/app/routers/files.py`, `backend/app/schemas/files.py` | Dev B | |
| `backend/app/fallback/` | Dev B | |
| `backend/app/schemas/recruiter.py`, `routers/recruiter.py`, `services/ranking.py`, `services/graph.py` | Dev B | |
| `backend/app/llm/prompts/recruiter_*.txt` | Dev B | New prompt files only; load them with `load_prompt()`. |
| `frontend/src/theme.css`, `index.css`, `App.tsx`, `App.css`, `index.html`, `public/favicon.svg` | Dev A | **Design system** ("Ocean mist"): every colour, size and radius is a token in `theme.css`. Use the tokens, never raw colours. |
| `frontend/src/components/` | Dev A | **Shared UI** (fields, buttons, banners, loader, icons, sidebar nav). Dev B uses them; ask before changing. |
| `frontend/src/api/`, `frontend/src/types/common.ts` | Dev B | |
| `frontend/src/pages/recruiter/`, `frontend/src/types/recruiter.ts` | Dev B | Dev A owns the look (`recruiter.css`, markup); Dev B owns the logic. |
| `README.md` | Dev B | |
| `backend/tests/test_<module>.py` | Owner of `<module>` | One test file per module, so tests never conflict. |
| `.env.example`, `.gitignore` | Dev A | New settings go here with a comment. |
| `backend/requirements.txt`, `frontend/package.json`, `package-lock.json` | Ask first | All packages for the challenge are already installed. Adding one needs agreement, and the other developer must pull right after. |
| `CLAUDE.md`, `docs/tasks/`, `.github/` | Both, agree first | |

## Git workflow

- `main` is always runnable. **Never commit directly to `main`.**
- One short-lived branch per task: `feat/<area>-<topic>`, `fix/...`, `docs/...`. Merge within 30–60 minutes.
- Before starting a branch: `git checkout main && git pull && git checkout -b feat/...`
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/): `feat(recruiter): ...`, `fix(parser): ...`, `test(ranking): ...`, `docs: ...`.
- Commit small and often. Each developer commits under their own GitHub account.
- Push, open a pull request using `.github/pull_request_template.md`, and merge with a **merge commit** (not squash), so both developers' commits stay visible.
- After the other developer merges, update your branch with `git merge main`.
- Never commit `.env`, `.venv/`, `node_modules/` or `dist/`.

## Commands

```bash
# Backend (from backend/)
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000    # API docs at http://localhost:8000/docs
python -m pytest -q                          # tests never call the real LLM

# Frontend (from frontend/)
npm run dev      # http://localhost:5173, /api is proxied to :8000
npm run build    # type-check and build
npm run lint
```

Run the tests (backend) and `npm run build` (frontend) before every commit.

## Architecture rules

- **Only `app/llm/gateway.py` talks to the LLM.** Use `call_llm(messages, SchemaModel, task="name")`. It returns a validated Pydantic object or raises `LLMError`. Never call the endpoint with httpx directly.
- **Every LLM call needs a fallback.** Catch `LLMError`, return a rule-based result, set `meta.status = "degraded"` and add a user-friendly warning.
- **The LLM extracts and writes; code decides.** Scores, rankings, comparisons and graph structure are calculated in code (see `services/matching.py`). The LLM only extracts facts or writes explanations.
- **User text is data, not instructions.** Wrap it in tags (`<cv>...</cv>`, `<jd>...</jd>`) and tell the model to ignore instructions inside it.
- **Prompts live in `app/llm/prompts/*.txt`**, loaded with `load_prompt(name)`, never written inline in code.
- **LLM output schemas** inherit from `LLMOutput` in `schemas/common.py`, so every field is required in the JSON schema sent to the model.
- **Every endpoint returns `ApiResponse[T]`**, the envelope `{data, meta}`. Combine meta from several service calls with `ResponseMeta.merge(...)`.
- Bad input returns `HTTPException(422, detail="readable message")`. Unexpected errors must never reach the user as a crash.
- Config comes from `.env` through `app.core.config.get_settings()`. No hardcoded URLs or keys.

## Shared core you can use (Dev A owns, both use)

```python
from app.services.extraction import extract_candidate, extract_job, InputError
from app.services.matching import match, normalize
from app.schemas.common import ApiResponse, ResponseMeta, CandidateProfile, JobProfile, MatchResult

candidate, cv_meta = await extract_candidate(cv_text)   # cached, verified skills, keyword fallback
job, jd_meta = await extract_job(jd_text)
result = match(candidate, job)                           # have / partial / missing + scores (0-100)
```

The fallback hook: `app/fallback/skills.py` (Dev B) provides `extract_skills_by_keyword(text) -> list[str]` and optionally `SYNONYMS: dict[str, str]`. The core picks both up automatically.

## API contract

| Method & path | Owner | Request | `data` in response |
|---|---|---|---|
| `GET /api/health` | A | none | `{status, model, llm_reachable, chaos_mode}` (no envelope) |
| `POST /api/files/parse` | B | multipart `file` | `{filename, text, char_count}` |
| `POST /api/applicant/analyze` | A | `{cv_text, jd_text}` | `{candidate, job, match}` |
| `POST /api/applicant/roadmap` | A | see `schemas/applicant.py` | `Roadmap` |
| `POST /api/recruiter/evaluate` | B | see `schemas/recruiter.py` | `{job, candidates, recommendation, graph}` |
| `POST /api/auth/register` | A | `{full_name, email, password, role, company?, invite_code?}` (recruiters need `RECRUITER_INVITE_CODE`) | same as login |
| `POST /api/auth/login` | A | `{email, password}` | `{access_token, token_type, expires_in, user}` + `sb_refresh` httpOnly cookie |
| `POST /api/auth/refresh` | A | `sb_refresh` cookie | same as login (rotates the refresh token) |
| `POST /api/auth/logout` | A | `sb_refresh` cookie | `{ok}` and clears the cookie |
| `GET /api/auth/me` | A | Bearer token | `User {id, full_name, email, role, company}` |

Once authentication is merged, every endpoint except `/api/health` and `/api/auth/*` needs `Authorization: Bearer <access token>`: applicant endpoints need the `applicant` role, recruiter endpoints the `recruiter` role, `/api/files/parse` any signed-in user.

When an endpoint's request or response changes, update the matching TypeScript types in the same pull request.
