# Dev B: Phase 1 (file parsing, fallback dictionary, shared UI)

**Time box:** about 60 minutes. **Branch:** `feat/parser-and-shared-ui`

Read [CLAUDE.md](../../CLAUDE.md) first: it has the file ownership rules, Git workflow and architecture rules.

The shared LLM core is already on `main`: the gateway, CV/JD extraction, matching and `POST /api/applicant/analyze`. This phase builds the pieces both sides need for files and UI, and gets you ready for the Recruiter side in Phase 2.

---

## 0. Setup (about 10 minutes)

Requirements: Python 3.12 and Node.js 20+ (`brew install python@3.12 node`).

```bash
cd ~/development && git clone https://github.com/yethumd/SkillBridge.git && cd SkillBridge
cp .env.example .env
cd backend && python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python -m pytest -q            # should pass
cd ../frontend && npm install
```

Run `uvicorn app.main:app --reload --port 8000` in `backend/` and `npm run dev` in `frontend/`. At http://localhost:5173 the header should show **API online**.

```bash
git checkout -b feat/parser-and-shared-ui
```

---

## 1. File parsing API

**Files (yours):** `backend/app/parsing/parser.py`, `backend/app/schemas/files.py`, `backend/app/routers/files.py`, `backend/tests/test_parsing.py`

**Endpoint:** `POST /api/files/parse` (multipart field `file`). Returns `ApiResponse[ParsedFile]`:

```python
class ParsedFile(BaseModel):
    filename: str
    text: str
    char_count: int
```

**Requirements:**
- Supports `.pdf` (pypdf), `.docx` (python-docx) and `.txt`/`.md` (UTF-8, `errors="replace"`). Check the extension and that the file isn't empty.
- Size limit: `get_settings().max_upload_mb` (5 MB). Larger files return **413** with a readable message.
- Unsupported type returns **415**: "Please upload a PDF, DOCX or TXT file."
- Clean the text: join broken lines, collapse repeated spaces and blank lines.
- Scanned or image-only PDF (less than about 50 characters of text) returns **422**: "We couldn't read text from this PDF. It may be a scanned image; please paste the text instead."
- Corrupt files return 422, never 500. Wrap parser errors.
- Parsing is CPU-bound, so make the endpoint a plain `def` (FastAPI runs it in a thread pool).

**Tests** (`tests/test_parsing.py`, small files built in the test): a TXT file parses, a DOCX file parses, an unsupported extension gives 415, an empty file gives 422, a file over the limit gives 413. Use `fastapi.testclient.TestClient(app)`.

---

## 2. Fallback skill dictionary

**Files (yours):** `backend/app/fallback/skills.py`, `backend/tests/test_fallback.py`

The shared core already imports these names automatically, so **keep the names exactly as written**:

```python
SKILLS: dict[str, str]          # canonical display name -> category, about 150 entries
                                # e.g. "React": "Frontend", "PostgreSQL": "Database", "Team Leadership": "Soft Skill"
SYNONYMS: dict[str, str]        # lowercase alias -> canonical name, e.g. "js": "JavaScript", "k8s": "Kubernetes",
                                # "reactjs": "React", "postgres": "PostgreSQL", "amazon web services": "AWS"

def extract_skills_by_keyword(text: str) -> list[str]:
    """Canonical skill names found in text (whole-word, case-insensitive, aliases included), no duplicates, in order found."""

def category_of(skill_name: str) -> str:
    """Category for a skill name (uses normalize() from app.services.matching), 'Other' if unknown."""
```

- Categories to use: Frontend, Backend, Mobile, Cloud, DevOps, Data, AI/ML, Database, Testing, Security, Design, Management, Soft Skill, Other. These match the extraction prompts and become the domain nodes in the Recruiter skill graph.
- Use whole-word matching so "Go" doesn't match "good". Escape skills like `C++`, `C#` and `.NET` (use `(?<!\w)` / `(?!\w)` instead of `\b`).
- This module is the safety net when the LLM is down, so it must never raise. Return `[]` on odd input.

**Tests:** "Experienced in JS, ReactJS and k8s" gives `["JavaScript", "React", "Kubernetes"]`; "good communication" doesn't include Go; `category_of("react.js") == "Frontend"`.

---

## 3. Shared frontend pieces (Dev A uses these, so keep the props exactly as written)

**Files (yours):** `frontend/src/types/common.ts`, `frontend/src/api/client.ts`, `frontend/src/components/*`

### 3.1 Types: `types/common.ts`
Mirror `backend/app/schemas/common.py` in TypeScript: `Importance`, `CandidateSkill`, `CandidateProfile`, `JobRequirement`, `JobProfile`, `SkillMatch`, `PartialMatch`, `MissingSkill`, `MatchResult`, plus `ParsedFile`. Keep the existing `ApiResponse` and `ResponseMeta`.

### 3.2 API client: `api/client.ts`
Add `parseFile(file: File): Promise<ApiResponse<ParsedFile>>` (multipart upload to `/files/parse`). Keep `api`, `errorMessage` and `checkHealth` as they are.

### 3.3 Components
| Component | Props | Behaviour |
|---|---|---|
| `components/DocumentInput.tsx` | `label: string`, `value: string`, `onChange(text: string): void`, `placeholder?: string` | Tabs or toggle: **Upload file** (PDF/DOCX/TXT, drag and drop + button, calls `parseFile`, fills the text) or **Paste text** (textarea). Shows the file name and character count, and parsing errors inline using `errorMessage`. |
| `components/MultiDocumentInput.tsx` | `label: string`, `items: {id: string; name: string; text: string}[]`, `onChange(items): void`, `max?: number` (default 5) | Upload several files at once (parsed one by one, 2 at a time). List with name, remove button and "add pasted CV". Name defaults to the file name without its extension. Used by the Recruiter page. |
| `components/StatusBanner.tsx` | `meta?: ResponseMeta`, `error?: string \| null` | Red banner for `error`. Amber "Running in fallback mode" banner with the warnings when `meta.status === 'degraded'`. Grey list of warnings when status is ok but warnings exist. Renders nothing otherwise. |
| `components/Loader.tsx` | `message: string` | Spinner + message, e.g. "Analyzing CV… this can take up to a minute". |
| `components/ScoreBadge.tsx` | `score: number`, `label?: string` | Circular or pill score 0–100. Green ≥ 75, amber ≥ 50, red otherwise. |

Keep styles simple and consistent: put shared CSS in `components/components.css`, imported by each component. Don't add a UI library.

### 3.4 App shell
In `App.tsx`, show the health status from `checkHealth()` with three states: API offline, **AI offline** (`llm_reachable === false`, "fallback mode"), and online. Update `checkHealth()` to return the health object instead of a boolean.

---

## 4. Done when

- [ ] `python -m pytest -q` passes (including your new tests) and `npm run build` + `npm run lint` pass
- [ ] Uploading a real PDF CV in the UI fills the text box
- [ ] Uploading a `.png` shows a clear error, not a crash
- [ ] Only your files changed (`git status`, see CLAUDE.md ownership)
- [ ] Small Conventional Commits pushed, PR opened with the template and merged with a **merge commit**
- [ ] Tell Dev A it's merged. Their applicant page will import `DocumentInput`, `StatusBanner`, `Loader` and `ScoreBadge`

---

## Next: Phase 2, Recruiter side (after merging Phase 1)

Branch `feat/recruiter-evaluation`, all in your files: `schemas/recruiter.py`, `routers/recruiter.py`, `services/ranking.py`, `services/graph.py`, `prompts/recruiter_*.txt`, `pages/recruiter/`, `types/recruiter.ts`.

1. `POST /api/recruiter/evaluate` with `{jd_text, candidates: [{id, name, cv_text}], blind_mode, weights?}`. Extract the JD once and the CVs in parallel (`asyncio.gather`; the gateway already limits concurrency), then `match()` each candidate.
2. **Ranking in code:** score breakdown (required coverage, nice-to-have coverage, experience), a must-have filter ("⚠ missing must-have: AWS"), sorted list.
3. **Recommendation:** one LLM call with short candidate summaries (not full CVs) explains the top pick. Fallback: a template using the score breakdown.
4. **Skill graph** built in code: nodes `candidate | skill | requirement | domain`, edges `has | requires | in_domain`. Mark requirements no candidate covers. Add insights: requirements nobody has, the most common skill, unique strengths.
5. **UI:** `MultiDocumentInput` + JD `DocumentInput`, ranking table with the score breakdown, recommendation card, Cytoscape graph (`react-cytoscapejs`, `cose` layout, colours by node type, legend), insights panel.
6. Stretch: blind mode (hide names, emails and phone numbers before sending to the LLM), side-by-side compare, weight sliders that re-rank in the browser.

---

## Starting this with Claude Code

Open Claude Code in the `SkillBridge` folder and paste:

> I'm **Dev B**. Read `CLAUDE.md` and `docs/tasks/dev-b-phase-1.md`. Create the branch `feat/parser-and-shared-ui` from an up-to-date `main` and implement Phase 1 step by step. Only touch files Dev B owns. Run the backend tests and the frontend build before each commit, and use Conventional Commits. Don't push or merge without asking me.
