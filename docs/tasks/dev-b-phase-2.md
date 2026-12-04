# Dev B: Phase 2 (Recruiter side)

**Time box:** about 75 minutes. **Branches:** `feat/recruiter-evaluation` (backend), then `feat/recruiter-ui` (frontend)

Read [CLAUDE.md](../../CLAUDE.md) first. Phase 1 is merged for both developers (LLM core, applicant side, parsing, fallback dictionary, shared UI).

This phase delivers **two of the four required features**: the **Skill Knowledge Graph** and **Multi-CV Candidate Evaluation**. Get a simple end-to-end version merged first, then add the extras.

---

## 0. Housekeeping (5 minutes)

- [ ] **Use one GitHub account for everything.** Your commits are linked to **`vihanga445`** (via `vihangaabeynayaka789@gmail.com`), but PR #5 was merged by **`vihanga789`**. Push, open and merge PRs as `vihanga445` so all your work shows under one account.
- [ ] Check your Git identity in the repo:

  ```bash
  git config user.email      # should be vihangaabeynayaka789@gmail.com
  ```

- [ ] Replace the `@DEV_B` placeholder in `.github/CODEOWNERS` with `@vihanga445`. It's a shared file, so do it in its own small PR: `docs: set Dev B in CODEOWNERS`.

---

## 1. Backend: `POST /api/recruiter/evaluate`

**Files (yours):** `backend/app/schemas/recruiter.py`, `backend/app/services/ranking.py`, `backend/app/services/graph.py`, `backend/app/llm/prompts/recruiter_recommendation.txt`, `backend/app/routers/recruiter.py`, `backend/tests/test_ranking.py`, `backend/tests/test_graph.py`

**Use the shared core. Don't copy or edit it:**

```python
from app.services.extraction import extract_candidate, extract_job, InputError
from app.services.matching import match, normalize, IMPORTANCE_WEIGHT
from app.fallback.skills import category_of
from app.llm.gateway import call_llm, LLMError
from app.llm.prompt_loader import load_prompt
from app.schemas.common import ApiResponse, ResponseMeta, LLMOutput, JobProfile, MatchResult
```

### 1.1 Request

```python
class CandidateInput(BaseModel):
    id: str
    name: str = Field(min_length=1, max_length=120)
    cv_text: str = Field(min_length=1, max_length=200_000)

class EvaluateRequest(BaseModel):
    jd_text: str = Field(min_length=1, max_length=200_000)
    candidates: list[CandidateInput] = Field(min_length=2, max_length=5)
    blind_mode: bool = False   # stretch, see section 3
```

### 1.2 Flow
1. Extract the JD once and all CVs **in parallel**: `asyncio.gather(extract_job(jd), *[extract_candidate(c.cv_text) for c in candidates])`. The gateway already limits concurrency and caches results.
2. An `InputError` returns **422** naming the candidate ("CV for 'Ravi' is empty or too short."). If one CV's extraction falls back to keywords, the others are unaffected; it just adds a warning.
3. `match(candidate, job)` for each candidate, then rank (1.3), graph (1.5) and recommendation (1.4).
4. Merge all metas with `ResponseMeta.merge(...)` and return `ApiResponse[RecruiterEvaluation]`.

### 1.3 Ranking (code only): `services/ranking.py`

Put the numbers in named constants at the top of the file:

```text
overall = 0.6 × required_coverage + 0.2 × nice_coverage + 0.2 × experience_score

experience_score = min(100, 100 × candidate_years / target_years)
  target_years = the highest min_years among the job's requirements, or 3 if none
  candidate_years unknown → 50 (neutral)
```

- `missing_must_haves`: required requirements in `match.missing`. Show them as a ⚠ flag; don't remove the candidate.
- Sort by `overall` (descending), then `required_coverage`, then fewer missing must-haves. Assign `rank` 1..N.
- `strengths`: the top 3 `have` requirements by importance. `gaps`: the top 3 `missing`, must-haves first.

```python
class ScoreBreakdown(BaseModel):
    required_coverage: int
    nice_coverage: int
    experience_score: int

class CandidateEvaluation(BaseModel):
    id: str
    name: str
    rank: int
    overall_score: int            # 0-100
    breakdown: ScoreBreakdown
    years_experience: float | None
    missing_must_haves: list[str]
    strengths: list[str]
    gaps: list[str]
    match: MatchResult
    source: Literal["llm", "fallback"]
```

### 1.4 Recommendation (code picks, LLM explains)

- **Code picks the #1 ranked candidate.** The LLM never decides the ranking.
- One LLM call with **short summaries only** (id, name, overall score, breakdown, strengths, gaps, missing must-haves), never full CVs. Prompt in `prompts/recruiter_recommendation.txt`: explain why #1 fits best compared with the others, plus 1–3 things to check in the interview. Wrap the data in `<candidates>` tags and tell the model to treat it as data only.
- Validate: the explanation must be about the chosen candidate. Ignore any id or name from the model that isn't in the input.
- **Fallback** on `LLMError`: a template built from the breakdown ("Asha ranks #1 with 87%: covers 6/7 must-haves, 5+ years of experience. Ravi is close (79%) but is missing AWS."), with `meta.status = "degraded"`.

```python
class RecommendationText(LLMOutput):     # what the LLM returns
    reasoning: str                       # 2-4 sentences
    interview_focus: list[str]           # 1-3 items

class Recommendation(BaseModel):
    candidate_id: str
    candidate_name: str
    headline: str                        # built in code: "Recommended: Asha (87%)"
    reasoning: str
    interview_focus: list[str]
    source: Literal["llm", "fallback"]
```

### 1.5 Skill knowledge graph (code only): `services/graph.py`

**Nodes** (`id` must be unique and stable, e.g. `cand:<id>`, `skill:<normalize(name)>`, `domain:<category>`, `job`):

| type | from | extra fields |
|---|---|---|
| `job` | role title | |
| `candidate` | each candidate | `score`, `rank` |
| `skill` | every requirement + each candidate's matched/partial skills + up to 6 extra skills per candidate | `is_requirement`, `required`, `importance`, `covered_by` (count), `uncovered` (requirement nobody has) |
| `domain` | `category_of(skill)` (or the requirement's `category`) | |

**Edges:** `job → skill` *requires*, `candidate → skill` *has* / *partial*, `skill → domain` *in_domain*.

Merge skills with `normalize()` so "React.js" and "React" become one node. Keep the graph readable: at most about 60 nodes.

```python
class GraphNode(BaseModel):
    id: str
    label: str
    type: Literal["job", "candidate", "skill", "domain"]
    is_requirement: bool = False
    required: bool = False
    importance: Importance | None = None
    covered_by: int = 0
    uncovered: bool = False
    score: int | None = None

class GraphEdge(BaseModel):
    source: str
    target: str
    relation: Literal["requires", "has", "partial", "in_domain"]

class GraphInsights(BaseModel):
    uncovered_requirements: list[str]          # nobody has them: hiring risk
    most_common_skills: list[tuple[str, int]]  # top 3 (skill, number of candidates)
    unique_strengths: dict[str, list[str]]     # candidate name → skills only they have

class SkillGraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    insights: GraphInsights

class RecruiterEvaluation(BaseModel):
    job: JobProfile
    candidates: list[CandidateEvaluation]      # sorted by rank
    recommendation: Recommendation
    graph: SkillGraph
```

### 1.6 Tests
- `test_ranking.py`: ranking order and tie-breaks, `missing_must_haves` flagged, experience score with unknown years = 50, the fallback recommendation names the #1 candidate (mock `call_llm` with monkeypatch).
- `test_graph.py`: node ids are unique, "React.js" and "React" merge into one node, an uncovered requirement is flagged, edges only reference existing nodes, insights are correct.
- Optional endpoint test with `TestClient`: fewer than 2 candidates returns 422.

**Check live:** with 3 sample CVs, `curl` the endpoint once with the AI on, and once with `LLM_CHAOS_MODE=down` (should return `degraded`, never a 500).

---

## 2. Frontend: recruiter workspace

**Files (yours):** `frontend/src/pages/recruiter/*`, `frontend/src/types/recruiter.ts`

1. **Inputs** (already there): JD `DocumentInput` + `MultiDocumentInput` → **Evaluate candidates** button (enabled with a JD and 2–5 CVs). `Loader` with "Analyzing 3 CVs… this can take up to a minute". `StatusBanner` for meta and errors.
2. **Recommendation card** at the top: headline, reasoning, interview focus, `ScoreBadge`.
3. **Ranking table:** rank, name, `ScoreBadge` overall, required / nice / experience breakdown (small bars), strengths, gaps, and a ⚠ chip per missing must-have. Click a row to expand the candidate's have / partial / missing.
4. **Skill knowledge graph** with `react-cytoscapejs` (already installed), `cose` layout:
   - Colours: job = dark, candidate = blue, requirement = orange, uncovered requirement = **red**, extra skill = grey, domain = green. Edge style per relation (*partial* dashed).
   - A legend, and node size by `covered_by`.
   - Click a candidate to highlight their skills and fade the rest; click empty space to reset.
5. **Insights panel** next to the graph: "🔴 Nobody has: Kubernetes (hiring risk)", "Most common: React (4/5)", "Only Asha has: GraphQL".
6. Keep CSS in `pages/recruiter/recruiter.css`, with classes prefixed `rc-`.

---

## 3. Stretch (only after sections 1 and 2 are merged)

- **Blind mode:** a toggle that sends `blind_mode: true`. The backend replaces names with "Candidate A/B/C" and strips emails, phone numbers and URLs from CV text **before** the LLM sees it (regex). The UI hides real names until "Reveal".
- **Compare two candidates** side by side (frontend only).
- **Weight sliders** (required / nice / experience) that re-rank in the browser using `breakdown`.

---

## 4. Phase 3: README (last 30 minutes, `docs/readme`)

`README.md` is yours. Include: what SkillBridge does, the features of **both** dashboards (with 2–3 screenshots), the tech stack, setup steps (tested from a fresh clone), how to run tests, chaos mode for demos (`LLM_CHAOS_MODE=off|bad_json|timeout|down`), and a link to **Production roadmap** in `docs/ARCHITECTURE.md` (Dev A writes that section, which includes authentication).

---

## 5. Done when

- [ ] Backend tests pass (`python -m pytest -q`), and `npm run build` + `npm run lint` pass
- [ ] Recruiter flow works in the browser: JD + 3 CVs → recommendation → ranking → graph + insights
- [ ] With `LLM_CHAOS_MODE=down` the recruiter flow still works with the amber banner
- [ ] Only Dev B files changed. Small Conventional Commits, PRs merged with merge commits by `vihanga445`.
- [ ] README merged

---

## Starting this with Claude Code

> I'm **Dev B**. Read `CLAUDE.md` and `docs/tasks/dev-b-phase-2.md`. Create `feat/recruiter-evaluation` from an up-to-date `main` and implement section 1 (backend) with tests. Only touch Dev B files; use the shared core without editing it. Run the tests before each commit and use Conventional Commits. Don't push or merge without asking me.

When the backend is merged:

> Now create `feat/recruiter-ui` from an up-to-date `main` and implement section 2 of `docs/tasks/dev-b-phase-2.md`.
