# SkillBridge

AI-powered recruitment and career gap analysis platform with two workspaces:

- **Applicant dashboard**: upload a CV and job description, see what you have vs. what you're missing, and get a time-bound upskilling roadmap.
- **Recruiter dashboard**: evaluate multiple CVs against a role, explore a skill knowledge graph, and get a recommended candidate with reasoning.

All AI runs through the company-provided `gemma4:26b` endpoint. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the system and AI design.

## Tech stack

- **Backend:** Python 3.12, FastAPI, Pydantic, httpx
- **Frontend:** React, TypeScript, Vite, Cytoscape.js

## Setup

Requirements: Python 3.12, Node.js 20+.

```bash
git clone <repo-url> SkillBridge && cd SkillBridge
cp .env.example .env
```

### Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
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
```

## Team workflow

- `main` is always runnable. Work on `feat/...` branches and merge via pull request.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `chore:`).
