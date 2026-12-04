# SkillBridge

AI-powered recruitment and career gap analysis platform with two workspaces:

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

**Both:** PDF, DOCX and TXT upload or paste, and a clear "fallback mode" banner when the AI is unavailable (the app keeps working).

## Screenshots

| Applicant gap analysis | Upskilling roadmap |
|---|---|
| ![Gap analysis](docs/screenshots/applicant-gap-analysis.jpg) | ![Roadmap](docs/screenshots/applicant-roadmap.jpg) |
| **Skill knowledge graph** | **Fallback mode (AI down)** |
| ![Skill graph](docs/screenshots/recruiter-skill-graph.jpg) | ![Fallback mode](docs/screenshots/fallback-mode.jpg) |

## Quick demo

Sample files are in [`samples/`](samples/): one job description and three CVs (PDF, DOCX and TXT). [samples/README.md](samples/README.md) has the demo flows and the results to expect.

1. **Applicant:** upload `samples/cv_dilini_perera.txt` and `samples/job_description_fullstack.pdf`, click **Analyze my fit**, try the what-if simulator, then **Generate roadmap**.
2. **Recruiter:** upload the job description and all three CVs, click **Evaluate candidates**. Amaya Fernando should rank first; Terraform shows up as the requirement nobody covers.
3. **Resilience:** restart the backend with `LLM_CHAOS_MODE=down` (see [Configuration](#configuration)) and run either flow again.

## AI and resilience

All AI calls go through one gateway (`backend/app/llm/gateway.py`) to `gemma4:26b`, with a JSON schema for every response, Pydantic validation, JSON repair, retries with backoff, and a rule-based fallback when the model is down or returns bad output. The **LLM extracts and writes; code scores, ranks and builds the graph**, so results are explainable, repeatable and testable. CV and job text is wrapped in tags and treated as data, never as instructions. Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Tech stack

- **Backend:** Python 3.12, FastAPI, Pydantic, httpx, pypdf, python-docx
- **Frontend:** React, TypeScript, Vite, Cytoscape.js

## Setup

Requirements: Python 3.12, Node.js 20+.

```bash
git clone https://github.com/yethumd/SkillBridge.git && cd SkillBridge
cp .env.example .env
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

**Resilience demo:** set `LLM_CHAOS_MODE=down` in `.env` (or start the backend with it, e.g. `LLM_CHAOS_MODE=down uvicorn app.main:app --port 8000`; in PowerShell `$env:LLM_CHAOS_MODE='down'` first) and restart the backend. The header shows "AI offline · fallback mode", and both workspaces still return results from the rule-based fallback, with a yellow banner explaining what was degraded. `bad_json` and `timeout` exercise the repair and retry paths.

## API

Every endpoint except health returns the envelope `{data, meta}`, where `meta` has `status` (`ok` or `degraded`), `warnings` and `llm_calls`. Interactive docs: http://localhost:8000/docs

| Method & path | Request | `data` in response |
|---|---|---|
| `GET /api/health` | none | `{status, model, llm_reachable, chaos_mode}` (no envelope) |
| `POST /api/files/parse` | multipart `file` (PDF, DOCX, TXT, up to 5 MB) | `{filename, text, char_count}` |
| `POST /api/applicant/analyze` | `{cv_text, jd_text}` | `{candidate, job, match, readiness, summary}` |
| `POST /api/applicant/roadmap` | `{job, match, timeframe_weeks, hours_per_week}` | `Roadmap` |
| `POST /api/recruiter/evaluate` | `{jd_text, candidates: [{id, name, cv_text}] (2–5), blind_mode}` | `{job, candidates, recommendation, graph}` |

Bad input returns `422` (or `413` / `415` for uploads) with a readable `detail` message.

## Testing

```bash
cd backend && python -m pytest -q     # the real LLM is never called
cd frontend && npm run build          # type-check and production build
cd frontend && npm run lint
```

## Security and production roadmap

This is a hackathon prototype: no authentication, data is held in memory only, and CVs are not stored. Before production it needs auth (JWT and roles), a database, rate limiting, a CV data retention policy, and Docker/CI. See the Production roadmap in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#10-production-roadmap).

## Project structure

```
backend/app/
  core/       settings
  llm/        LLM gateway and prompts
  schemas/    request/response models
  services/   extraction, matching, roadmap, ranking, graph
  routers/    API endpoints (files, applicant, recruiter)
  parsing/    PDF / DOCX / TXT text extraction
  fallback/   rule-based fallback (skill dictionary)
frontend/src/
  api/        API client
  types/      TypeScript types mirroring backend schemas
  pages/      applicant/ and recruiter/ workspaces
  components/ shared UI
samples/      demo job description and CVs
docs/         architecture, screenshots, task lists
```

## Team

| Developer | Role |
|---|---|
| **Yethum Danith** ([@yethumd](https://github.com/yethumd)) | Dev A: LLM gateway, extraction and matching core, Applicant workspace (gap analysis, what-if, roadmap), architecture |
| **Vihanga Abeynayake** ([@vihanga445](https://github.com/vihanga445)) | Dev B: file parsing, fallback skill dictionary, shared UI components, Recruiter workspace (ranking, recommendation, skill graph), README |

## Team workflow

- `main` is always runnable. Work on short `feat/...`, `fix/...` or `docs/...` branches and merge via pull request with a merge commit.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `chore:`).
