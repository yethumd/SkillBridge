# Dev B: Phase 3 (README, fixes, polish, demo)

**Time box:** about 75 minutes, then code freeze. **Branches:** one short branch per item below

Read [CLAUDE.md](../../CLAUDE.md) first, then update your local `main`:

```bash
git checkout main && git pull
```

## Where we are

All four required features are on `main` (PRs #1–#12). Your recruiter evaluation, ranking, recommendation and skill graph work end to end with the sample files. Dev A is writing `docs/ARCHITECTURE.md` (including a **Production roadmap** section) and testing edge cases.

What's left is what the judges read and try to break: the **README**, a few **bugs**, and a smooth **demo**.

---

## 0. Housekeeping (5 minutes)

- [ ] **Push, open and merge PRs as `vihanga445`.** Four commits on `main` are by `vihanga789`. Check your Git identity:

  ```bash
  git config user.email      # should be vihangaabeynayaka789@gmail.com
  ```

- [ ] Delete the empty `development` branch on GitHub (it only holds old commits that are already on `main`):

  ```bash
  git push origin --delete development
  ```

---

## 1. Add `alternatives` to the TypeScript type (5 minutes) — branch `fix/types-alternatives`

PR #12 added a new field to the backend `JobRequirement`: requirements like "FastAPI or Django" now list the other options.

- [ ] In `frontend/src/types/common.ts`, add it to `JobRequirement`:

  ```ts
  alternatives: string[]   // other options that fully satisfy it ("FastAPI or Django")
  ```

- [ ] Optional: in the recruiter UI, show them next to the requirement, e.g. "FastAPI (or Django)".
- [ ] `npm run build` and `npm run lint`, then commit `fix(types): add JobRequirement.alternatives`.

---

## 2. Fix the DocumentInput stale file name (10 minutes) — branch `fix/document-input-filename`

**File:** `frontend/src/components/DocumentInput.tsx`

**Bug:** `fileName` is local state, but `value` comes from the parent. When the parent changes or clears the text (Applicant **Load sample**, or a new analysis), the old "📄 cv_amaya_fernando.pdf" label stays and now describes the wrong text.

- [ ] Remember which text the file produced, and show the file name only while `value` still equals that text. For example, store `{ name, text }` after a parse and render the name only if `value === file.text`. If the user edits the text, show "edited" or hide the name.
- [ ] Test it:
  - upload a CV, then press **Load sample** on the applicant page
  - upload a CV, then press **Clear**
  - upload a CV, then edit a line
- [ ] Commit `fix(ui): don't show a stale file name after the text changes`.

---

## 3. README (about 30 minutes) — branch `docs/readme`

The README already has setup, project structure and team workflow. Add what the judges look for:

- [ ] **Features** section: a short list per workspace:
  - **Applicant:** gap analysis (have / partial / missing), readiness verdict, what-if simulator, time-bound roadmap with progress tracking
  - **Recruiter:** multi-CV ranking with score breakdown, explained recommendation, skill knowledge graph with insights, blind mode
- [ ] **Screenshots:** put them in `docs/screenshots/`, using the files in `samples/`:
  - applicant gap view
  - roadmap
  - recruiter ranking
  - skill graph
  - the degraded (fallback) banner
- [ ] **Quick demo:** point to `samples/README.md` (demo flows and expected results).
- [ ] **AI and resilience** (3–5 lines plus a link): "All AI goes through gemma4:26b via one gateway, with schema validation, retries and a rule-based fallback; the LLM extracts and writes, code scores and ranks." Link to [docs/ARCHITECTURE.md](../ARCHITECTURE.md).
- [ ] **Configuration table:** every variable in `.env.example`, including `LLM_CHAOS_MODE` and how to use it for a resilience demo.
- [ ] **API table:** the 5 endpoints (copy from CLAUDE.md) and the Swagger link http://localhost:8000/docs.
- [ ] **Testing:** `python -m pytest -q` (the LLM is never called), `npm run build`, `npm run lint`.
- [ ] **Security and production roadmap:** one line plus a link to the Production roadmap section of `docs/ARCHITECTURE.md` (auth/JWT and roles, database, rate limiting, CV data retention, Docker/CI).
- [ ] **Team:** both names and roles.

Commit: `docs(readme): features, screenshots, configuration, API and resilience`.

---

## 4. Polish (only if time allows, in this order)

- [ ] **Lazy-load the graph** (bundle over 500 KB warning on `npm run build`): load `SkillGraphView` with `React.lazy` + `Suspense` in `RecruiterDashboard.tsx`, so cytoscape is only downloaded when the graph is shown. Branch `perf/lazy-graph`.
- [ ] **Blind mode before the LLM:** names are already hidden in the response, but the CV text sent to the model still contains them. Redact the candidate's name, email and phone from `cv_text` before extraction when `blind_mode` is true (in `routers/recruiter.py` or a helper in your files). Add a test in `test_recruiter.py`.
- [ ] Break-it testing of the recruiter side:
  - the same CV uploaded twice
  - one empty CV among three
  - 5 candidates (the maximum)
  - a CV with a prompt-injection line
  - `LLM_CHAOS_MODE=down` / `timeout`

If a problem is in a Dev A file (`services/extraction.py`, `matching.py`, gateway, applicant pages), don't fix it: tell Dev A.

---

## 5. Code freeze checklist (both developers)

- [ ] All PRs merged, `main` pulled on both machines.
- [ ] **Fresh-clone test:** clone into a new folder, follow only the README, run backend and frontend, run both flows.
- [ ] `python -m pytest -q` passes, `npm run build` and `npm run lint` pass.
- [ ] No `.env`, `.venv/`, `node_modules/` or `dist/` committed.
- [ ] Both developers have verified commits on `main` under their own accounts.
- [ ] Rehearse the 5-minute demo with Dev A: applicant → recruiter → chaos mode down → architecture.
