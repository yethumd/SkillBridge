# SkillBridge

AI-powered recruitment and career gap analysis platform with two workspaces. Each account is either an applicant or a recruiter and only sees its own workspace:

- **Applicant dashboard**: upload a CV and job description, see what you have vs. what you're missing, and get a time-bound upskilling roadmap.
- **Recruiter dashboard**: evaluate multiple CVs against a role, explore a skill knowledge graph, and get a recommended candidate with reasoning.

All AI runs through the company-provided `gemma4:26b` endpoint. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the system and AI design.

![Recruiter ranking and recommendation](docs/screenshots/recruiter-ranking.jpg)

## Features

**Applicant**

- **Gap analysis:** every job requirement is sorted into *have* (with the line from your CV as evidence), *partially there* (a related skill, or fewer years than asked) and *missing*.
- **Readiness verdict:** "Apply now", "Apply, but prepare" or "Upskill first", based on must-have coverage.
- **What-if simulator:** tick skills you plan to learn and see the match score change.
- **Time-bound roadmap:** pick a timeframe and weekly hours; phases are ordered by impact on your score, each with goals, resources, a proof project, a CV bullet and progress tracking.

**Recruiter**

- **Multi-CV ranking:** 2–5 CVs scored against one job description, with a breakdown (must-haves, nice-to-haves, experience), strengths and ⚠ missing must-haves.
- **Explained recommendation:** code picks the best candidate; the AI explains why and suggests what to probe in the interview.
- **Skill knowledge graph:** job, candidates, skills and domains in one interactive graph. Click a candidate to highlight their skills; requirements nobody covers are red.
- **Insights:** uncovered requirements, most common skills and each candidate's unique strengths.
- **Blind mode:** hides candidate names to reduce bias.

**Both:** sign-in with applicant and recruiter accounts, PDF, DOCX and TXT upload or paste, a sidebar to jump between sections, dark mode, a phone layout, and a clear "fallback mode" banner when the AI is unavailable (the app keeps working).

## Screenshots

| Applicant gap analysis | Upskilling roadmap |
|---|---|
| ![Gap analysis](docs/screenshots/applicant-gap-analysis.jpg) | ![Roadmap](docs/screenshots/applicant-roadmap.jpg) |
| **Skill knowledge graph** | **Fallback mode (AI down)** |
| ![Skill graph](docs/screenshots/recruiter-skill-graph.jpg) | ![Fallback mode](docs/screenshots/fallback-mode.jpg) |

## Quick demo

Sample files are in [`samples/`](samples/): one job description and three CVs (PDF, DOCX and TXT). [samples/README.md](samples/README.md) has the demo flows and the results to expect.

Sign in first (see [Sign in](#sign-in)).

1. **Applicant:** sign in as `applicant@demo.skillbridge`, upload `samples/cv_dilini_perera.txt` and `samples/job_description_fullstack.pdf`, click **Analyze my fit**, try the what-if simulator, then **Generate roadmap**.
2. **Recruiter:** sign in as `recruiter@demo.skillbridge`, upload the job description and all three CVs, click **Evaluate candidates**. Amaya Fernando should rank first; Terraform shows up as the requirement nobody covers.
3. **Resilience:** restart the backend with `LLM_CHAOS_MODE=down` (see [Configuration](#configuration)) and run either flow again.

## AI and resilience

All AI calls go through one gateway (`backend/app/llm/gateway.py`) to `gemma4:26b`, with a JSON schema for every response, Pydantic validation, JSON repair, retries with backoff, and a rule-based fallback when the model is down or returns bad output. The **LLM extracts and writes; code scores, ranks and builds the graph**, so results are explainable, repeatable and testable. CV and job text is wrapped in tags and treated as data, never as instructions. Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Tech stack

- **Backend:** Python 3.12, FastAPI, Pydantic, httpx, pypdf, python-docx, SQLite, PyJWT, Argon2 (pwdlib)
- **Frontend:** React, TypeScript, Vite, Cytoscape.js

## Setup

Requirements: Python 3.12, Node.js 20+.

```bash
git clone https://github.com/yethumd/SkillBridge.git && cd SkillBridge
cp .env.example .env
```

In `.env`, set at least `JWT_SECRET` (32+ characters; the backend refuses to start without it), `DEMO_PASSWORD` and `RECRUITER_INVITE_CODE`. Generate a secret with:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

### Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate          # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### Frontend

```bash
cd frontend
npm install
npm run dev
```

App: http://localhost:5173 (API calls to `/api` are proxied to the backend).

## Sign in

The app opens on a sign-in screen. Every account is an **applicant** or a **recruiter**, and each only sees its own workspace (the backend checks the role too).

**Demo accounts** are created when the backend starts, if `DEMO_PASSWORD` is set in `.env`:

| Role | Email | Password |
|---|---|---|
| Applicant | `applicant@demo.skillbridge` | the `DEMO_PASSWORD` value in `.env` |
| Recruiter | `recruiter@demo.skillbridge` | the `DEMO_PASSWORD` value in `.env` |

**New accounts:** click **Create account** and pick a role.

- **Applicants** need a name, email and password (at least 8 characters, with a letter and a number).
- **Recruiters** also need a company name and the **invite code**: the `RECRUITER_INVITE_CODE` value in `.env`. If it's empty, recruiter sign-up is closed.

Sessions use a short-lived access token (15 minutes, kept in memory) and a refresh token in an httpOnly cookie (7 days), so reloading the page keeps you signed in. **Sign out** is at the bottom of the sidebar. Users are stored in SQLite at `backend/data/skillbridge.db`, created automatically.

## Configuration

Settings are read from `.env` in the repository root (copy `.env.example`). Environment variables override the file.

| Variable | Default | What it does |
|---|---|---|
| `LLM_BASE_URL` | `https://ollama.tools-treinetic.xyz` | Ollama endpoint (no API key needed) |
| `LLM_MODEL` | `gemma4:26b` | Model used for every AI call |
| `LLM_TIMEOUT_SECONDS` | `90` | Timeout for one LLM call |
| `LLM_MAX_RETRIES` | `3` | Attempts per call before falling back |
| `LLM_MAX_CONCURRENCY` | `3` | LLM calls allowed in parallel |
| `LLM_CHAOS_MODE` | `off` | Failure simulation: `off`, `bad_json`, `timeout` or `down` |
| `JWT_SECRET` | none (required) | Signs the login tokens; at least 32 characters |
| `ACCESS_TOKEN_MINUTES` | `15` | Lifetime of the access token |
| `REFRESH_TOKEN_DAYS` | `7` | Lifetime of the refresh cookie |
| `COOKIE_SECURE` | `false` | Set to `true` when served over HTTPS |
| `AUTH_DB_PATH` | `backend/data/skillbridge.db` | SQLite database for users and sessions |
| `RECRUITER_INVITE_CODE` | empty | Code recruiters need to sign up; empty closes recruiter sign-up |
| `DEMO_APPLICANT_EMAIL`, `DEMO_RECRUITER_EMAIL`, `DEMO_PASSWORD` | demo emails, empty | Demo accounts created at startup when `DEMO_PASSWORD` is set |

**Resilience demo:** set `LLM_CHAOS_MODE=down` in `.env` (or start the backend with it, e.g. `LLM_CHAOS_MODE=down uvicorn app.main:app --port 8000`; in PowerShell `$env:LLM_CHAOS_MODE='down'` first) and restart the backend. The sidebar shows "AI offline · fallback mode", and both workspaces still return results from the rule-based fallback, with a yellow banner explaining what was degraded. `bad_json` and `timeout` exercise the repair and retry paths.

## API

Every endpoint except health and `/api/auth/*` needs `Authorization: Bearer <access token>`: applicant endpoints need an applicant account, recruiter endpoints a recruiter account, and file parsing any signed-in user. Every endpoint except health returns the envelope `{data, meta}`, where `meta` has `status` (`ok` or `degraded`), `warnings` and `llm_calls`. Interactive docs: http://localhost:8000/docs

| Method & path | Request | `data` in response |
|---|---|---|
| `GET /api/health` | none | `{status, model, llm_reachable, chaos_mode}` (no envelope) |
| `POST /api/auth/register` | `{full_name, email, password, role, company?, invite_code?}` | same as login |
| `POST /api/auth/login` | `{email, password}` | `{access_token, token_type, expires_in, user}` + refresh cookie |
| `POST /api/auth/refresh` | refresh cookie | same as login (rotates the refresh token) |
| `POST /api/auth/logout` | refresh cookie | `{ok}`, clears the cookie |
| `GET /api/auth/me` | Bearer token | `{id, full_name, email, role, company}` |
| `POST /api/files/parse` | multipart `file` (PDF, DOCX, TXT, up to 5 MB) | `{filename, text, char_count}` |
| `POST /api/applicant/analyze` | `{cv_text, jd_text}` | `{candidate, job, match, readiness, summary}` |
| `POST /api/applicant/roadmap` | `{job, match, timeframe_weeks, hours_per_week}` | `Roadmap` |
| `POST /api/recruiter/evaluate` | `{jd_text, candidates: [{id, name, cv_text}] (2–5), blind_mode}` | `{job, candidates, recommendation, graph}` |

Bad input returns `422` (or `413` / `415` for uploads) with a readable `detail` message. Missing or expired sign-in returns `401`, the wrong role `403`, and too many failed sign-in attempts `429`.

## Testing

```bash
cd backend && python -m pytest -q     # the real LLM is never called
cd frontend && npm run build          # type-check and production build
cd frontend && npm run lint
```

## Security and production roadmap

Implemented: sign-in with roles (JWT access tokens and rotating refresh tokens in an httpOnly cookie), Argon2 password hashing, an invite code for recruiters, and limits on failed sign-in and sign-up attempts. CVs and job descriptions are not stored; only user accounts are kept (SQLite). Before production it still needs a managed database, a CV data retention policy, HTTPS, and Docker/CI. See the Production roadmap in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#10-production-roadmap).

## Project structure

```
backend/app/
  core/       settings, users database (SQLite), tokens, roles, rate limits
  llm/        LLM gateway and prompts
  schemas/    request/response models
  services/   extraction, matching, roadmap, ranking, graph
  routers/    API endpoints (auth, files, applicant, recruiter)
  parsing/    PDF / DOCX / TXT text extraction
  fallback/   rule-based fallback (skill dictionary)
frontend/src/
  auth/       sign-in screen, session, user card
  api/        API client
  types/      TypeScript types mirroring backend schemas
  pages/      applicant/ and recruiter/ workspaces
  components/ shared UI and icons
  theme.css   design tokens (colours, type, spacing, dark mode)
samples/      demo job description and CVs
docs/         architecture, screenshots, task lists
```

## Team

| Developer | Role |
|---|---|
| **Yethum Danith** ([@yethumd](https://github.com/yethumd)) | Dev A: LLM gateway, extraction and matching core, Applicant workspace (gap analysis, what-if, roadmap), authentication (JWT, roles), UI design system and sidebar, architecture |
| **Vihanga Abeynayake** ([@vihanga445](https://github.com/vihanga445)) | Dev B: file parsing, fallback skill dictionary, shared UI components, Recruiter workspace (ranking, recommendation, skill graph), README |

## Team workflow

- `main` is always runnable. Work on short `feat/...`, `fix/...` or `docs/...` branches and merge via pull request with a merge commit.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `chore:`).
