# Dev A: Phase 2 (Applicant side)

**Time box:** about 90 minutes. **Branches:** `feat/applicant-roadmap` (backend), then `feat/applicant-ui` (frontend)

Read [CLAUDE.md](../../CLAUDE.md) first. Phase 1 (LLM gateway, extraction, matching, `POST /api/applicant/analyze`) is merged.

Work order: **backend first** (about 45 minutes). By the time you start the UI, Dev B's shared components (`DocumentInput`, `StatusBanner`, `Loader`, `ScoreBadge`, `types/common.ts`) should be on `main`. Don't create your own copies of them. If they're not merged yet, start the UI with a plain `<textarea>` inside `pages/applicant/` and switch over later.

---

## 1. Gap analysis extras (backend)

**Files:** `backend/app/schemas/applicant.py`, `backend/app/routers/applicant.py`, `backend/app/services/roadmap.py` (verdict helper can live here), `backend/tests/test_roadmap.py`

Add to `GapAnalysis`, all calculated **in code** (no extra LLM call):

```python
class Readiness(BaseModel):
    level: Literal["apply_now", "apply_with_prep", "upskill_first"]
    label: str        # "Apply now" / "Apply, but prepare" / "Upskill first"
    reason: str       # e.g. "You cover 6 of 7 must-haves; prepare TypeScript before interviews."

class GapAnalysis(BaseModel):
    candidate: CandidateProfile
    job: JobProfile
    match: MatchResult
    readiness: Readiness
    summary: str      # 1-2 sentences built from a template, e.g. "You match 68% of Senior Frontend Engineer..."
```

Rules (put the thresholds in named constants):
- `apply_now`: required coverage ≥ 85% and no missing high-importance must-have
- `apply_with_prep`: required coverage ≥ 60%
- `upskill_first`: otherwise

---

## 2. Upskilling roadmap (backend): our main differentiator

**Endpoint:** `POST /api/applicant/roadmap`

```python
class RoadmapRequest(BaseModel):
    job: JobProfile
    match: MatchResult                   # from /analyze, so nothing is extracted twice
    timeframe_weeks: int = Field(ge=1, le=52)
    hours_per_week: int = Field(ge=1, le=60)
```

**Response:** `ApiResponse[Roadmap]`

```python
class RoadmapWeek(BaseModel):
    week: int
    focus: str                 # skill(s) this week
    goals: list[str]
    resources: list[str]       # resource names/types (official docs, course name), no made-up URLs
    milestone: str

class RoadmapPhase(BaseModel):
    title: str                 # e.g. "TypeScript foundations"
    weeks: list[int]
    skills: list[str]
    proof_project: str         # small project proving the skill
    cv_bullet: str             # ready-made CV line once the project is done
    projected_score: int       # match score after this phase (calculated in code)

class Roadmap(BaseModel):
    timeframe_weeks: int
    hours_per_week: int
    current_score: int
    target_score: int
    phases: list[RoadmapPhase]
    weeks: list[RoadmapWeek]
    deferred_skills: list[str]  # didn't fit the time budget
    feasibility_note: str       # e.g. "At 5 h/week, Cypress and AWS don't fit in 4 weeks; focused on must-haves."
```

**Flow: code plans, the LLM writes:**
1. **Prioritize (code):** gaps = missing + partial. Sort by weight (`IMPORTANCE_WEIGHT` × must-have factor from `matching.py`). Partial skills need less time than missing ones.
2. **Budget (code):** estimate hours per skill (named constants, e.g. high 25 h, medium 15 h, low 8 h; partial × 0.5). Fill `timeframe_weeks × hours_per_week`. What doesn't fit goes to `deferred_skills`, explained in `feasibility_note`.
3. **Skeleton (code):** assign skills to weeks and group them into phases. **Projected score** per phase: recompute the score as if those skills were now "have", using the same weights as `match()`.
4. **Content (LLM, one call):** new prompt `app/llm/prompts/roadmap.txt`. Send the skeleton (weeks, skills, hours) plus the role, and get goals, resources, milestones, a proof project and a CV bullet per phase. Use an `LLMOutput` schema. **Validate in code** that week numbers and skills match the skeleton; overwrite anything the model changed.
5. **Fallback:** if `LLMError`, fill the skeleton from templates ("Learn the fundamentals of X", "Official X documentation", "Build a small project using X") and mark the response `degraded`.

**Tests** (`tests/test_roadmap.py`, mock `call_llm` with monkeypatch): N weeks in gives exactly N weeks out; a tight budget produces deferred skills and a note; projected scores go up and the last one is ≤ 100; LLM failure gives the template fallback with `status == "degraded"`; readiness thresholds.

---

## 3. Applicant UI

**Files:** `frontend/src/pages/applicant/*`, `frontend/src/types/applicant.ts` (mirror `schemas/applicant.py`)

1. **Inputs:** CV `DocumentInput` + JD `DocumentInput` → **Analyze** button. `Loader` while waiting, `StatusBanner` for meta/errors.
2. **Result header:** `ScoreBadge` (match score), required/nice coverage, readiness verdict card, summary.
3. **Gap view, side by side:**
   - **What You Have:** skill, evidence quote, ✅ *Verified* badge when `verified`
   - **Partially There:** requirement, "via Vue.js", note
   - **What You Haven't:** requirement, importance chip, must-have/nice-to-have
4. **What-if simulator** (frontend only, no API call): checkboxes on missing/partial skills update the score live. Mirror the weights from `matching.py` in one constant block in `types/applicant.ts` and comment that they must match.
5. **Roadmap:** timeframe picker (4 weeks / 3 months / 6 months / custom), hours-per-week picker (5 / 10 / 20) → **Generate roadmap**. Show the feasibility note, phases with projected score (a small progress line from current to target score), and a week-by-week timeline with goals, resources and milestone. Show each phase's proof project and CV bullet.
6. **Progress tracking:** checkbox per week goal, saved in `localStorage` (key from a hash of job + timeframe), with an overall progress bar.

---

## 4. Done when

- [ ] Backend tests pass, `npm run build` and `npm run lint` pass
- [ ] Full flow works in the browser: upload CV + JD → gap view → what-if → roadmap → tick progress
- [ ] With `LLM_CHAOS_MODE=down` the whole applicant flow still works with the amber fallback banner
- [ ] Only Dev A files changed. PRs merged with merge commits.

---

## Phase 3 (together, last 45 minutes)

- **Dev A:** `docs/ARCHITECTURE.md` (diagram, LLM flow, design decisions, failure-case table), break-it testing (bad JSON, timeout, AI down, empty/wrong files, prompt-injection CV), log review.
- **Dev B:** `README.md` (features of both dashboards, setup, screenshots), UI polish.
- **Both:** code freeze, fresh-clone test, demo rehearsal (applicant flow → recruiter flow → switch chaos mode on and show the app surviving).

---

## Starting this with Claude Code

> I'm **Dev A**. Read `CLAUDE.md` and `docs/tasks/dev-a-phase-2.md`. Create `feat/applicant-roadmap` from an up-to-date `main` and implement the backend part (sections 1 and 2) with tests. Only touch files Dev A owns. Don't push or merge without asking me.
