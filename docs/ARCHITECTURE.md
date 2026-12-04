# SkillBridge Architecture

SkillBridge turns unstructured CVs and job descriptions into structured, explainable decisions for two users:

- **Applicants:** what they have, what they're missing, and a time-bound plan to close the gap.
- **Recruiters:** a ranked shortlist, a recommendation with reasoning, and a skill knowledge graph.

Each person signs in with an account of one role, **applicant** or **recruiter**, and sees only that workspace (section 5).

All AI runs through the company-provided `gemma4:26b` model. The one design rule behind everything below:

> **The LLM extracts facts and writes explanations. Code decides.**
> Scores, rankings, readiness, roadmap structure and the graph are calculated in code from the extracted facts, so results are explainable, repeatable and testable.

---

## 1. System overview

```mermaid
flowchart LR
    subgraph Browser
        UI[React + TypeScript<br/>Applicant · Recruiter]
    end
    subgraph Backend[FastAPI backend]
        A[Auth<br/>JWT · roles · rate limit]
        R[Routers<br/>files · applicant · recruiter]
        P[Parser<br/>PDF · DOCX · TXT]
        X[Extraction<br/>+ evidence check + cache]
        M[Matching<br/>have / partial / missing]
        S[Roadmap · Ranking · Graph]
        F[Fallback<br/>skill dictionary + templates]
        G[LLM gateway]
    end
    LLM[(gemma4:26b<br/>Ollama /api/chat)]
    DB[(SQLite<br/>users · refresh tokens)]

    UI -->|sign in, register, refresh| A
    UI -->|REST /api + Bearer token| R
    R -. role check .-> A
    A --> DB
    R --> P
    R --> X --> M --> S
    X --> G
    S --> G
    G -->|HTTPS, JSON schema| LLM
    X -. LLM failed .-> F
    S -. LLM failed .-> F
```

| Layer | Path | Responsibility |
|---|---|---|
| Frontend | `frontend/src/pages/applicant`, `pages/recruiter`, `components` | Upload or paste documents, show results, what-if simulator, roadmap progress, graph |
| Frontend auth | `frontend/src/auth/` | Sign-in and registration screens, session restore, token refresh, user menu |
| Auth | `backend/app/routers/auth.py`, `core/security.py`, `core/users.py`, `core/deps.py` | Registration, login, JWT tokens, role checks, SQLite user store |
| Routers | `backend/app/routers/` | Validate input (Pydantic), call services, return `ApiResponse[T]` |
| Parsing | `backend/app/parsing/` | File bytes → clean text; rejects unsupported and scanned files |
| Extraction | `backend/app/services/extraction.py` | Text → `CandidateProfile` / `JobProfile` via the LLM, with an evidence check and cache |
| Matching | `backend/app/services/matching.py` | Deterministic comparison and scores (shared by both workspaces) |
| Roadmap | `backend/app/services/roadmap.py` | Readiness, gap ordering, week plan in code; LLM writes the content |
| Ranking, Graph | `backend/app/services/ranking.py`, `graph.py` | Recruiter scores, order, recommendation, knowledge graph |
| LLM gateway | `backend/app/llm/gateway.py` | The **only** code that talks to the model |
| Prompts | `backend/app/llm/prompts/*.txt` | Versioned prompt files, never inline in code |
| Fallback | `backend/app/fallback/skills.py` | Skill dictionary, synonyms, categories for keyword extraction |

---

## 2. Request flows

### Applicant: gap analysis

```mermaid
sequenceDiagram
    actor A as Applicant
    participant UI as React
    participant API as FastAPI
    participant X as Extraction
    participant G as LLM gateway
    participant M as Matching (code)

    A->>UI: Upload CV + JD (PDF/DOCX/TXT) or paste
    UI->>API: POST /api/files/parse (each file)
    API-->>UI: clean text
    UI->>API: POST /api/applicant/analyze {cv_text, jd_text}
    par CV and JD in parallel
        API->>X: extract_candidate(cv)
        X->>G: call_llm(extract_cv, CVExtraction)
        G-->>X: validated JSON
        X->>X: evidence check (drop skills not in the CV)
    and
        API->>X: extract_job(jd)
        X->>G: call_llm(extract_jd, JDExtraction)
    end
    API->>M: match(candidate, job)
    M-->>API: have / partial / missing + scores
    API->>API: readiness + summary (code)
    API-->>UI: {data: {candidate, job, match, readiness, summary}, meta}
    UI-->>A: Gap view, what-if simulator
```

### Applicant: roadmap

1. The UI sends the job, the match result, the timeframe (1–52 weeks) and hours per week (1–60).
2. **Code** orders the gaps and builds the week plan (section 4.3): which skill in which week, hours, projected score after each phase, a capstone phase, and what doesn't fit.
3. **One LLM call** writes the content for that fixed plan: phase goals, weekly tasks, resources, a project idea. The plan is sent inside `<plan>` tags.
4. If the LLM fails, template content is used and the response is marked `degraded`. The structure is the same either way.

### Recruiter: multi-CV evaluation

1. `POST /api/recruiter/evaluate` with one JD and 2–5 CVs (optional **blind mode**).
2. The JD and all CVs are extracted in parallel (`asyncio.gather`; the gateway limits concurrency to 3).
3. Each candidate is matched with the same `match()` the applicant side uses, then scored and ranked in code.
4. The skill graph is built in code from the match results.
5. One LLM call writes the recommendation reasoning and interview focus for the **already chosen** top candidate. If it fails, a template explanation is used.

---

## 3. LLM gateway

`call_llm(messages, Schema, task="name") -> LLMResult` returns a validated Pydantic object or raises `LLMError`. Nothing else calls the endpoint.

```mermaid
flowchart TD
    A[call_llm] --> B[POST /api/chat<br/>format = JSON schema<br/>temperature 0, think false]
    B -->|timeout, connection error,<br/>408/425/429/5xx/520-524| R[backoff 1s, 2s, 4s… + jitter]
    R --> B
    B -->|done_reason = length| T[double the token budget] --> B
    B --> P[parse JSON<br/>strip fences, json_repair]
    P -->|invalid| V[repair prompt with the<br/>validation error] --> B
    P --> S[validate against Pydantic schema]
    S -->|invalid| V
    S -->|valid| OK[return data + attempts]
    B -->|attempts used up| E[LLMError → caller's fallback]
```

| Technique | Why |
|---|---|
| **Structured output:** the Pydantic model's JSON schema is sent as Ollama's `format` | The model is constrained to the exact shape we parse |
| **`LLMOutput` base class** marks every field `required` in that schema | Otherwise the model silently omits optional fields |
| **Parse + `json_repair`** | Tolerates markdown fences, extra text and small syntax errors |
| **Repair prompt** with the validation error on the next attempt | The model fixes its own output instead of repeating the same mistake |
| **Retries with exponential backoff** (default 3 attempts) | Transient network errors, rate limits and Cloudflare 52x errors |
| **Token budget doubled** on truncated output | Long CVs or roadmaps don't fail on the first try |
| **Concurrency limit** (semaphore, default 3) | A 5-CV evaluation doesn't overload the shared endpoint |
| **`temperature 0`, `think: false`** | Repeatable extraction and faster responses |
| **Chaos mode** `LLM_CHAOS_MODE=down\|timeout\|bad_json` | Demonstrates and tests every failure path without breaking the real endpoint |
| **Health check** `GET /api/health` (`llm_reachable`) | The UI header shows *online*, *AI offline (fallback mode)* or *API offline* |

Configuration comes from `.env` (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`, `LLM_MAX_CONCURRENCY`, `LLM_CHAOS_MODE`). No URLs or keys in the code.

### Where the LLM is used

| Task | Prompt | Output schema | Fallback when it fails |
|---|---|---|---|
| CV extraction | `extract_cv.txt` | `CVExtraction` | Keyword extraction with the skill dictionary |
| JD extraction | `extract_jd.txt` | `JDExtraction` | Keyword extraction with the skill dictionary |
| Roadmap content | `roadmap.txt` | `RoadmapContent` | Template tasks and resources for the same plan |
| Recruiter reasoning | `recruiter_recommendation.txt` | `RecommendationText` | Template reasoning from the scores |

Every fallback sets `meta.status = "degraded"` and adds a user-friendly warning, which the UI shows as a banner.

---

## 4. How results are calculated (code, not the LLM)

### 4.1 Extraction safeguards

- **Evidence check:** each extracted CV skill must have its evidence quote, or its name as a whole word, in the CV text. Otherwise it is dropped with a warning. This stops hallucinated skills.
- **Normalisation and synonyms:** "React.js" = "ReactJS" = "React", "Postgres" = "PostgreSQL", "Mentorship" = "Mentoring".
- **Requirement alternatives:** "FastAPI or Django" becomes one requirement with `alternatives: ["Django"]`; any option fully satisfies it.
- **Cache** by SHA-256 of the text: the same document returns the same result instantly, and the recruiter's shared JD is extracted once.
- **Input limits:** under 30 characters is rejected (422); over 30,000 characters is cut, with a warning.

### 4.2 Matching and scores

For each requirement:

| Result | Rule | Credit |
|---|---|---|
| **Have** | The candidate has the skill or one of its alternatives, with enough years if `min_years` is set | 100% |
| **Partial** | Has it with fewer years than required, or has a related skill (Vue.js → React, MySQL → PostgreSQL) | 50% |
| **Missing** | Neither | 0% |

Weights: importance **high 3 / medium 2 / low 1**, and a nice-to-have counts **× 0.5**.

```
match_score       = Σ(weight × credit) / Σ(weight)            over all requirements
required_coverage = the same, over must-haves only
nice_coverage     = the same, over nice-to-haves only
```

**Readiness** (applicant):

| Level | Rule |
|---|---|
| Apply now | must-have coverage ≥ 85% and no missing high-importance must-have |
| Apply, but prepare | must-have coverage ≥ 60% |
| Upskill first | below 60% |

The frontend what-if simulator uses the same formula, so ticking a skill shows the exact new score instantly without another API call.

### 4.3 Roadmap planning

- Each gap gets an hour estimate: high 25 h, medium 15 h, low 8 h; a partial gap needs half.
- Gaps are ordered by **impact**: must-haves first, then the biggest score gain, then the quickest wins.
- Gaps are placed into weeks within `timeframe × hours per week`. A capstone phase (project + interview prep) closes the plan.
- Each phase shows the **projected match score** after completing it.
- Gaps that don't fit are listed in a feasibility note ("3 skills don't fit in 4 weeks at 5 h/week…").
- Progress (ticked tasks) is saved in the browser.

### 4.4 Recruiter ranking

```
overall = 0.6 × must-have coverage + 0.2 × nice-to-have coverage + 0.2 × experience score
experience score = min(100, candidate years / target years × 100)   (target = highest min_years in the JD, default 3; unknown = 50)
```

If the JD has no nice-to-haves (or no must-haves), that part is left out and the weights are rescaled. Ties are broken by must-have coverage, then by fewer missing must-haves. **Blind mode** replaces names with "Candidate 1…N" in the ranking, graph and recommendation.

### 4.5 Skill knowledge graph

Built in code from the match results:

- **Nodes:** the job, the candidates, the skills (every requirement plus the most shared extra skills) and the domains. At most 60 nodes, so it stays readable.
- **Edges:** job *requires* skill; candidate *has* skill or *partial* skill; skill *in domain* domain.
- **Insights:** requirements nobody covers, the most common skills, and each candidate's unique strengths.

---

## 5. Authentication, security and data handling

### 5.1 Accounts and roles

**One account has one role**, chosen at registration:

| Role | Who can register | Workspace | API access |
|---|---|---|---|
| `applicant` | Anyone: full name, email, password | Applicant (gap analysis, roadmap) | `/api/applicant/*`, `/api/files/parse` |
| `recruiter` | Only with the company **invite code** (`RECRUITER_INVITE_CODE`), plus a company name | Recruiter (ranking, graph) | `/api/recruiter/*`, `/api/files/parse` |

The role is stored in the database, carried in the signed access token, and **checked by the backend on every request** (`require_role` in `core/deps.py`; the routers are protected where they're registered in `main.py`). The frontend only uses it to decide which workspace to show; hiding a tab is never the protection. The backend reads the role from the database, not from the token, so a changed role takes effect on the next request.

**Registration checks, in order:**

| # | Check | Failure |
|---|---|---|
| 1 | At most 5 failed registrations per minute per IP | 429 |
| 2 | Recruiter: `RECRUITER_INVITE_CODE` is set | 403 "Recruiter registration is closed." |
| 3 | Recruiter: the invite code matches (`secrets.compare_digest`, timing-safe) | 403 "Invalid recruiter invite code." (no account is created) |
| 4 | Recruiter: company name, 2–120 characters | 422 |
| 5 | Full name 2–120 characters; valid email, stored lowercase | 422 |
| 6 | Password 8–128 characters, with a letter and a number | 422 |
| 7 | Email not already registered | 409 |

The invite code is a gate at sign-up only; it isn't stored with the user. Changing it in `.env` stops the old code without affecting existing accounts.

### 5.2 Tokens and sessions

| Token | Lifetime | Where it lives | Used for |
|---|---|---|---|
| **Access token** (JWT, HS256) | 15 minutes | JavaScript memory only (never localStorage) | `Authorization: Bearer` on every API call |
| **Refresh token** (JWT, HS256) | 7 days | `sb_refresh` cookie: httpOnly, SameSite=Strict, path `/api/auth`, Secure on HTTPS | Getting a new access token |

Both tokens carry `sub` (user id), `role`, `type`, `iat`, `exp`, `jti` and `iss`; the backend only accepts HS256, checks the type (a refresh token can't be used as an access token), and refuses to start if `JWT_SECRET` is shorter than 32 characters.

```mermaid
sequenceDiagram
    actor U as User
    participant UI as React (auth module)
    participant API as FastAPI
    participant DB as SQLite

    U->>UI: Email + password
    UI->>API: POST /api/auth/login
    API->>DB: find user, verify Argon2 hash
    API->>DB: store refresh token id (jti)
    API-->>UI: access token (body) + sb_refresh cookie (httpOnly)
    UI->>API: POST /api/applicant/analyze + Bearer token
    API->>API: verify token, load user, check role
    API-->>UI: result

    Note over UI,API: 15 minutes later the access token has expired
    UI->>API: POST /api/applicant/analyze (old token)
    API-->>UI: 401
    UI->>API: POST /api/auth/refresh (cookie sent automatically)
    API->>DB: refresh token valid and unused? mark it used
    API-->>UI: new access token + new refresh cookie
    UI->>API: retry the request with the new token
```

- **Rotation:** each refresh token works once. Reusing an old one (a sign it may have been stolen) revokes all of that user's sessions.
- **One refresh at a time:** parallel requests that all get a 401 share a single refresh call, so they never trip the reuse check.
- **Page reload:** the app calls `/api/auth/refresh` on load, so the user stays signed in for up to 7 days without the token ever touching browser storage.
- **Logout:** revokes the refresh token in the database and clears the cookie.
- **Passwords:** hashed with Argon2id (`pwdlib`). A login with an unknown email still runs a hash check, so response time doesn't reveal which emails exist, and both cases return "Invalid email or password."
- **Brute force:** at most 5 failed logins per minute per email and IP (429).
- **Demo accounts:** one applicant and one recruiter are created at startup from `.env` (`DEMO_APPLICANT_EMAIL`, `DEMO_RECRUITER_EMAIL`, `DEMO_PASSWORD`).

### 5.3 Security and data handling

| Concern | Handling |
|---|---|
| **Prompt injection** in a CV or JD | User text is wrapped in `<cv>`, `<jd>` and `<plan>` tags; the system prompt says to treat it as data and ignore instructions inside it. Even if the model obeys an injected line, scores are computed in code and unsupported skills are dropped by the evidence check |
| **Hallucinations** | Evidence check; the LLM never produces scores |
| **Uploads** | Only PDF, DOCX, TXT, MD; maximum 5 MB; checked in the browser and again on the server |
| **Secrets and config** | `.env` (not committed); `.env.example` documents every variable; `JWT_SECRET` must be at least 32 characters |
| **XSS and token theft** | The access token is only in memory and the refresh token in an httpOnly cookie, so an injected script can't read either from storage |
| **CSRF** | The refresh cookie is SameSite=Strict and limited to `/api/auth`; every other endpoint needs the Bearer header, which a cross-site form can't send |
| **Errors** | Bad input → 422 with a readable message; LLM failures → fallback; unexpected errors never reach the user as a crash |
| **Personal data** | CVs are processed in memory only and never stored. The database holds only accounts (name, email, password hash, role, company) and refresh-token ids |
| **CORS** | Only the frontend origin (`http://localhost:5173` by default), with credentials allowed for the refresh cookie |

---

## 6. Failure cases handled

| Case | What happens |
|---|---|
| LLM endpoint down or unreachable | Retries with backoff, then keyword fallback; `degraded` banner; header shows "AI offline (fallback mode)" |
| LLM timeout or Cloudflare 524 | Retried with backoff, then fallback |
| Invalid, partial or non-JSON output | JSON repair, then a repair prompt with the validation error, then retry |
| Output cut off at the token limit | Retried with double the token budget |
| Model adds skills not in the CV | Dropped by the evidence check, with a warning |
| Empty or very short CV/JD | 422: "The CV is empty or too short to analyze." |
| Very long CV/JD | Cut to the first 30,000 characters, with a warning |
| Scanned (image-only) PDF | Readable error asking for a text PDF or pasted text |
| Unsupported file type or over 5 MB | Rejected in the browser and by the API |
| Document isn't a CV or JD (e.g. a recipe) | Warning when the model says so *and* fewer than 3 skills or requirements were found |
| CV and job description swapped | Detected from the document structure (headings like "Requirements" vs. "Education", emails, date ranges): "Did you swap the CV and the job description?" |
| JD with no clear requirements | Warning, plus an empty-state message in the UI |
| Prompt injection ("ignore previous instructions…") | Treated as data; scores are calculated in code |
| Timeframe too short for all gaps | Roadmap covers the highest-impact gaps and lists what doesn't fit |
| One CV fails in a 5-CV evaluation | Only that CV uses the fallback; the rest are unaffected |
| Duplicate candidate ids | 422 with a readable message |
| Not signed in, or a tampered or expired token | 401; the frontend refreshes once and retries, otherwise shows the login screen |
| Wrong role (an applicant calls a recruiter endpoint) | 403 "This workspace is for recruiter accounts." |
| Recruiter sign-up without the right invite code | 403, and no account is created |
| Password guessing | 429 after 5 failed logins in a minute |
| Reused (possibly stolen) refresh token | 401, and all of that user's sessions are revoked |

**Try it:** set `LLM_CHAOS_MODE=down` (or `timeout`, `bad_json`) in `.env`, restart the backend, and run either flow. `bad_json` shows the repair path succeeding; `down` and `timeout` show the fallback.

---

## 7. API

Every endpoint (except health) returns the same envelope. Everything except `/api/health` and `/api/auth/*` needs `Authorization: Bearer <access token>`.

```json
{ "data": { ... }, "meta": { "status": "ok | degraded", "warnings": [], "llm_calls": 2 } }
```

| Method & path | Who | Request | `data` |
|---|---|---|---|
| `GET /api/health` | anyone | none | `{status, model, llm_reachable, chaos_mode}` (no envelope) |
| `POST /api/auth/register` | anyone | `{full_name, email, password, role, company?, invite_code?}` | `{access_token, token_type, expires_in, user}` + refresh cookie |
| `POST /api/auth/login` | anyone | `{email, password}` | same as register |
| `POST /api/auth/refresh` | refresh cookie | none | same as register (rotates the cookie) |
| `POST /api/auth/logout` | refresh cookie | none | `{ok}` and clears the cookie |
| `GET /api/auth/me` | signed in | none | `{id, full_name, email, role, company}` |
| `POST /api/files/parse` | signed in | multipart `file` | `{filename, text, char_count}` |
| `POST /api/applicant/analyze` | applicant | `{cv_text, jd_text}` | `{candidate, job, match, readiness, summary}` |
| `POST /api/applicant/roadmap` | applicant | `{job, match, timeframe_weeks, hours_per_week}` | `Roadmap` |
| `POST /api/recruiter/evaluate` | recruiter | `{jd_text, candidates[2–5], blind_mode}` | `{job, candidates, recommendation, graph}` |

Interactive docs: http://localhost:8000/docs (use **Authorize** with an access token from `/api/auth/login`)

---

## 8. Testing

- **Backend:** `python -m pytest -q` (123 tests). The real LLM is never called: the gateway is tested with a mocked HTTP transport (retries, repair, truncation, chaos modes) and the services with fixed profiles. `test_auth.py` uses a temporary database and covers registration rules, the invite code, login, expired, tampered and wrong-type tokens, role checks, refresh rotation, reuse detection, logout and rate limits; the other tests run as a signed-in user with the right role.
- **Frontend:** `npm run build` (TypeScript type check) and `npm run lint` (oxlint).
- **Manual:** sample CVs and a JD in [`samples/`](../samples/README.md), with the expected results.

---

## 9. Team workflow

- One repository, a branch per task, pull requests with a template, merge commits (both developers' commits stay visible), Conventional Commits.
- Each file has one owner (see [CLAUDE.md](../CLAUDE.md)), so two developers working in parallel never conflict.
- Shared contracts (`schemas/common.py`, `types/common.ts`) change only with both developers' agreement.

---

## 10. Production roadmap

What we left out on purpose for the challenge, and how we'd add it:

| Area | Plan |
|---|---|
| **Accounts** | Email verification, password reset, sign-in with a company identity provider (OAuth2/OIDC SSO) |
| **Recruiter access** | Single-use, per-email invites that expire (instead of one shared code); admin approval and role changes; organisations, so recruiters see only their own company's candidates |
| **Database** | PostgreSQL (SQLAlchemy + Alembic migrations) for users, profiles, analyses, roadmaps and progress (now SQLite for accounts, in memory and in the browser for the rest) |
| **Personal data** | Consent on upload, a retention period with automatic deletion, encryption at rest, the right to delete (GDPR / Sri Lanka PDPA) |
| **Shared cache** | Redis instead of the in-process cache, so several workers share results |
| **Long tasks** | A background job queue for 5-CV evaluations, with progress updates |
| **Abuse protection** | Rate limits shared across workers in Redis (now per process), upload virus scanning |
| **Observability** | Request IDs, structured logs, metrics for LLM latency, retries and fallback rate |
| **AI quality** | A labelled evaluation set of CVs and JDs to measure extraction accuracy when prompts or models change |
| **Deployment** | Docker Compose, CI (tests, build, lint on every pull request), HTTPS behind a reverse proxy |
