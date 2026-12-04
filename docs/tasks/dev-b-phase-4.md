# Dev B: Phase 4 (Modern UI)

> **Update:** the UI modernisation moved to Dev A (branch `feat/ui-ocean-mist`, theme "Ocean mist": sidebar, tokens in `src/theme.css`, all screens restyled, dark mode). Sections 1–5 below are done or no longer needed; see the ownership table in [CLAUDE.md](../../CLAUDE.md). The demo and fresh-clone checks at the end still apply to both of us.

**Time box:** about 75 minutes. **Branches:** `chore/cleanup`, `feat/ui-design-system`, `feat/ui-recruiter`, `feat/ui-applicant`, `feat/ui-auth-header`

Read [CLAUDE.md](../../CLAUDE.md) first, then update:

```bash
git checkout main && git pull
cd backend && pip install -r requirements.txt   # again after Dev A merges chore/auth-deps
```

Dev A is adding login with JWT tokens at the same time ([dev-a-phase-4.md](dev-a-phase-4.md)). Section 0 lists the boundaries that keep us conflict-free.

**Cut-off rule:** stop starting new visual work 30 minutes before the deadline. After that, only fixes, the fresh-clone test and demo rehearsal.

---

## 0. Boundaries for this phase (agreed with Dev A)

| Area | Who edits it in phase 4 |
|---|---|
| `index.css`, `App.tsx`, `App.css`, `components/`, `api/`, `pages/recruiter/`, `README.md` | **Dev B** |
| `frontend/src/pages/applicant/` | **Dev B**, **visual changes only** (markup and CSS). Don't change `scoring.ts`, `applicantApi.ts`, `sampleData.ts` or what the components calculate. Dev A doesn't touch this folder in phase 4 |
| `frontend/src/auth/` (new) | **Dev A**. Don't edit it; use what it exports |
| `frontend/src/main.tsx` | **Dev A** (only to wrap `<App />`). Don't edit it in phase 4 |
| `backend/` (all of it, including `tests/conftest.py`), `requirements.txt`, `.env.example` | **Dev A**. If a backend change is needed for the UI, ask Dev A |
| `frontend/package.json` | Ask Dev A first (see section 2) |

Rules:
- **Don't change `api/client.ts`'s exported `api` instance** (its name or its `baseURL`). Dev A's auth module adds token interceptors to it.
- **Keep the existing class names and prefixes** (`sb-` shared, `ap-` applicant, `rc-` recruiter). Change how they look, not what they're called. Dev A's login screen uses `sb-*` classes and your CSS variables, so it follows your new design automatically.
- **Put the design in CSS variables** in `index.css` (colours, radius, shadows, spacing, font). That's what makes every screen, the login page included, look consistent.

---

## 1. Cleanup (5 minutes) — branch `chore/cleanup`

- [ ] Fix the lint warning: `src/components/helpers.ts:30`, unnecessary `\-` in the regex.
- [ ] Delete the old branch: `git push origin --delete development`.
- [ ] From now on, push and merge PRs as **`vihanga445`** (the last merges were made as `vihanga789`).

---

## 2. Design system (about 20 minutes) — branch `feat/ui-design-system`

**Files:** `index.css`, `App.css`, `components/components.css`, `components/*.tsx`

- [ ] **Design tokens** in `index.css` `:root`:
  - colour palette: primary, surface, background, text, muted, and the success / warning / danger used for scores
  - border radius, shadows, spacing scale, a font stack (e.g. Inter / system-ui)
- [ ] **Dark mode** via `@media (prefers-color-scheme: dark)` overriding the same variables (optional, only if quick).
- [ ] **Shared components:** consistent cards, buttons (primary, secondary, link), inputs and tabs, the dropzone (hover and drag states), `StatusBanner` (info, warning, error), `Loader` (skeleton or spinner), `ScoreBadge`.
- [ ] **Header (`App.tsx`):** logo, workspace switch and API status pill. Leave space on the right for Dev A's `UserMenu` (section 4).
- [ ] **Responsive:** check at 375 px (mobile), 768 px and 1280 px; nothing overflows.
- [ ] **Accessibility:** visible focus outlines, enough colour contrast, every button has a label.
- [ ] **New packages** (icons, animations): `package.json` needs Dev A's OK first. Prefer CSS only; if you add one, keep it to a single small package (e.g. `lucide-react`) and tell Dev A to run `npm install` after the merge.
- [ ] `npm run build && npm run lint`, then PR `feat(ui): design tokens, refreshed shared components and header`.

---

## 3. Workspaces (about 35 minutes)

### 3.1 Recruiter — branch `feat/ui-recruiter`

**Files:** `pages/recruiter/*`

- [ ] Ranking table: clearer score bars, a highlighted #1 row, readable on mobile (cards under 768 px).
- [ ] Recommendation card: emphasise the pick, reasoning and interview focus.
- [ ] Skill graph: the legend and controls styled with the new tokens; **lazy-load it** with `React.lazy` + `Suspense` (fixes the large-bundle warning on build).
- [ ] An empty state before the first evaluation (what to upload, a 3-step hint).
- [ ] PR `feat(ui): modern recruiter workspace`.

### 3.2 Applicant — branch `feat/ui-applicant` (visual changes only)

**Files:** `pages/applicant/*.tsx` markup and `applicant.css`

- [ ] Gap view: score ring, readiness verdict and the three columns (have / partial / missing) as modern cards with clear colours.
- [ ] What-if simulator: chips with a clear checked state; animate the score change.
- [ ] Roadmap: phases as a timeline, week cards, progress bar.
- [ ] Don't change any calculation, API call or state logic. If something needs a logic change, tell Dev A.
- [ ] PR `feat(ui): modern applicant workspace`.

---

## 4. Login in the header (10 minutes, after Dev A merges `feat/auth-ui`) — branch `feat/ui-auth-header`

Dev A's `src/auth/` exports:

```ts
import { UserMenu, useAuth } from './auth'
const { user } = useAuth()
// { id, full_name, email, role: 'applicant' | 'recruiter', company: string | null } or null
```

- [ ] In `App.tsx`, put `<UserMenu />` on the right of the header (it shows the user's name, role badge, company for recruiters, and Sign out).
- [ ] Optional: greet the user in each workspace heading, e.g. "Welcome, Amaya" or "Recruiter workspace · Lumina Health".
- [ ] Show only the signed-in user's workspace: an applicant sees the Applicant workspace and a recruiter sees the Recruiter workspace. Hide the workspace switch, or show the other tab disabled with a tooltip "Sign in as a recruiter to use this".
- [ ] Check the login screen with your design; if something looks off, tell Dev A which `sb-*` class or variable to use.
- [ ] PR `feat(ui): user menu and role-based workspace`.

**Note:** these lines only work after `feat/auth-ui` is on `main`. Until then, keep the current workspace switch.

---

## 5. README (5 minutes, after login is merged)

- [ ] Replace the README sentence "no authentication" in the *Security and production roadmap* section with how login works. Dev A will send you the text: the demo accounts, the new `.env` settings (including `RECRUITER_INVITE_CODE`), how applicants and recruiters register, and access token in memory plus a refresh cookie.
- [ ] Update the screenshots if the design changed a lot (`docs/screenshots/`).

---

## 6. Code freeze checklist (both developers)

- [ ] All PRs merged, `main` pulled on both machines, `pip install -r requirements.txt` and `npm install` run.
- [ ] **Fresh-clone test:** clone into a new folder, follow only the README, sign in with each demo account, run both flows.
- [ ] `python -m pytest -q` passes; `npm run build` and `npm run lint` pass with no warnings.
- [ ] No `.env`, `.venv/`, `node_modules/`, `dist/` or `backend/data/` committed.
- [ ] Rehearse the demo once: register a recruiter with the invite code (and show a wrong code is refused) → login as applicant → gap analysis → roadmap → sign out → login as recruiter → ranking → graph → chaos mode down.
