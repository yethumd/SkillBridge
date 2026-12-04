# Dev A: Phase 4 (Registration, login with JWT, and roles)

**Time box:** about 75 minutes. **Branches:** `chore/auth-deps`, `feat/auth-backend`, `feat/auth-ui`, `feat/auth-wire`

Read [CLAUDE.md](../../CLAUDE.md) first. Dev B is modernising the UI at the same time ([dev-b-phase-4.md](dev-b-phase-4.md)); section 0 lists the boundaries that keep us conflict-free.

**Cut-off rule:** if login isn't fully working (both roles, refresh, logout, AI-down mode) 30 minutes before the deadline, don't merge `feat/auth-wire`. The app stays demo-ready without login, and the Production roadmap section in `docs/ARCHITECTURE.md` still covers it.

---

## 0. Boundaries for this phase (agreed with Dev B)

| Area | Who edits it in phase 4 |
|---|---|
| `backend/` (all of it, including `main.py`, `core/`, `routers/auth.py`, `tests/conftest.py`, `tests/test_auth.py`) | **Dev A** |
| `backend/requirements.txt`, `.env.example` | **Dev A** (Dev B agreed to the new packages) |
| `frontend/src/auth/` (new folder) | **Dev A** |
| `frontend/src/main.tsx` | **Dev A**, only to wrap `<App />` (Dev B doesn't edit it in phase 4) |
| `frontend/src/pages/applicant/` | **Dev B**, visual changes only; Dev A doesn't touch it in phase 4 |
| `App.tsx`, `App.css`, `index.css`, `components/`, `api/`, `pages/recruiter/`, `README.md` | **Dev B** |
| `docs/ARCHITECTURE.md` | **Dev A** |

Rules:
- **Don't edit `frontend/src/api/client.ts`.** It exports the axios instance `api`; the auth module adds its interceptors to that instance from `src/auth/`.
- **Don't edit Dev B's routers.** Protect them where they're registered in `main.py`.
- Style the auth screens only with the shared classes (`sb-*`) and CSS variables from `index.css`, so Dev B's redesign styles them too. Put any auth-only CSS in `src/auth/auth.css`, using the `au-` class prefix.

---

## 1. Dependencies (5 minutes) — branch `chore/auth-deps`

- [ ] Add to `backend/requirements.txt` and install:

  ```bash
  pip install "PyJWT==2.*" "pwdlib[argon2]"
  pip freeze | grep -iE "pyjwt|pwdlib|argon2"   # pin the exact versions in requirements.txt
  ```

- [ ] Add to `.env.example` (and your `.env`):

  ```
  JWT_SECRET=change-me-to-a-long-random-string   # python -c "import secrets; print(secrets.token_urlsafe(48))"
  ACCESS_TOKEN_MINUTES=15
  REFRESH_TOKEN_DAYS=7
  AUTH_DB_PATH=backend/data/skillbridge.db
  DEMO_APPLICANT_EMAIL=applicant@demo.skillbridge
  DEMO_RECRUITER_EMAIL=recruiter@demo.skillbridge
  DEMO_PASSWORD=change-me
  RECRUITER_INVITE_CODE=change-me   # shared privately with HR; empty = recruiter sign-up closed
  ```

- [ ] Add `backend/data/` to `.gitignore`.
- [ ] PR `chore(auth): add PyJWT and pwdlib, auth settings`. Merge it **first**, then tell Dev B: *"run `pip install -r requirements.txt`"*.

---

## 2. Backend (about 35 minutes) — branch `feat/auth-backend`

### 2.1 Contract

| Method & path | Request | Response | Notes |
|---|---|---|---|
| `POST /api/auth/register` | `{full_name, email, password, role, company?, invite_code?}` | same as login (signs the user in) | Sets the refresh cookie. See 2.2 for the checks |
| `POST /api/auth/login` | `{email, password}` | `ApiResponse[{access_token, token_type, expires_in, user}]` | Sets the refresh cookie |
| `POST /api/auth/refresh` | refresh cookie | same as login | Rotates the refresh token |
| `POST /api/auth/logout` | refresh cookie | `ApiResponse[{ok: true}]` | Revokes the token, clears the cookie |
| `GET /api/auth/me` | Bearer token | `ApiResponse[User]` | |

`User = {id, full_name, email, role, company}` (`company` is `null` for applicants). `/api/health` stays public.

### 2.2 Registration and roles (option B: recruiter invite code)

**One account, one role**, chosen at sign-up. The role is stored in the `users` table, put in the signed JWT (`"role": "recruiter"`) and checked by the backend on every request; the frontend only uses it to decide which workspace to show.

- **Applicant:** signs up freely with full name, email and password → `role = 'applicant'`.
- **Recruiter:** also gives a company name and the **invite code** from `RECRUITER_INVITE_CODE` → `role = 'recruiter'`. The code is a gate at sign-up only; it isn't saved with the user.

Checks in `POST /api/auth/register`, **in this order**:

| # | Check | Failure |
|---|---|---|
| 1 | Rate limit: at most 5 failed registrations per minute per IP | 429 `"Too many attempts. Try again in a minute."` |
| 2 | Recruiter only: `RECRUITER_INVITE_CODE` is empty | 403 `"Recruiter registration is closed."` |
| 3 | Recruiter only: `secrets.compare_digest(invite_code, RECRUITER_INVITE_CODE)` (timing-safe) | 403 `"Invalid recruiter invite code."` (no account is created) |
| 4 | Recruiter only: `company` given, 2–120 characters | 422 `"Company name is required for recruiters."` |
| 5 | `full_name` 2–120 characters; email matches a simple email pattern (no new package), stored **lowercase** and trimmed | 422 with a readable message |
| 6 | Password 8–128 characters, with at least one letter and one number | 422 `"Password needs at least 8 characters, including a letter and a number."` |
| 7 | Email not already registered | 409 `"An account with this email already exists."` |

Then hash the password, save the user, and sign them in (same response and cookie as login).

Edge cases this covers:
- `role: "recruiter"` sent straight to the API without a code → 403 (the check is in the backend, not only in the form).
- The code leaks → change `RECRUITER_INVITE_CODE` and restart; the old code stops working, existing recruiter accounts keep working.
- An applicant who needs recruiter access registers a separate recruiter account (role changes by an admin go in the Production roadmap).


### 2.3 Files (all yours)

- [ ] `core/config.py`: the new settings (`jwt_secret`, `access_token_minutes`, `refresh_token_days`, `auth_db_path`, demo accounts). Refuse to start if `JWT_SECRET` is missing or shorter than 32 characters.
- [ ] `core/security.py`:
  - `hash_password` / `verify_password` (pwdlib, Argon2)
  - `create_access_token(user)`: HS256 JWT with `sub` (user id), `role`, `type: "access"`, `iat`, `exp`, `jti`
  - `create_refresh_token(user)`: the same with `type: "refresh"` and a longer `exp`
  - `decode_token(token, expected_type)`: checks the signature, expiry and type; raises 401 otherwise. Always pass `algorithms=["HS256"]`
- [ ] `core/users.py`: SQLite through the standard `sqlite3` module. Tables `users(id, full_name, email unique, password_hash, role check in ('applicant','recruiter'), company null, created_at)` and `refresh_tokens(jti, user_id, expires_at, revoked)`. Functions: `create_user`, `get_by_email`, `get_by_id`, `store_refresh`, `is_refresh_valid`, `revoke_refresh`.
- [ ] `core/deps.py`: `get_current_user` (reads `Authorization: Bearer`) and `require_role(*roles)`.
- [ ] `schemas/auth.py`: `RegisterRequest` (full_name, email, password, role, company, invite_code; the rules in 2.2), `LoginRequest`, `User`, `TokenResponse`.
- [ ] `routers/auth.py`, the 5 endpoints:
  - refresh cookie `sb_refresh`: `httponly=True`, `samesite="strict"`, `path="/api/auth"`, `secure` from a setting (False on localhost)
  - wrong email or password → 401 `"Invalid email or password."` (never say which)
  - register: the checks in 2.2, in that order
  - at most 5 failed logins per minute per email + IP, in memory → 429 `"Too many attempts. Try again in a minute."`
  - refresh: valid cookie + not revoked → revoke the old token, issue a new pair (rotation). A reused (revoked) token → 401
- [ ] `main.py`:
  - register `auth.router`
  - protect the other routers at registration, **without editing Dev B's router files**:

    ```python
    app.include_router(files.router, dependencies=[Depends(get_current_user)])
    app.include_router(applicant.router, dependencies=[Depends(require_role("applicant"))])
    app.include_router(recruiter.router, dependencies=[Depends(require_role("recruiter"))])
    ```

  - on startup: create the tables and the two demo accounts if they don't exist (demo recruiter: company "SkillBridge Demo")
- [ ] `tests/conftest.py`: an autouse fixture that overrides `get_current_user` with a fake user for the existing tests (so all 92 keep passing), plus a `client_without_auth` fixture for `test_auth.py`. Tell Dev B this file changed.
- [ ] `tests/test_auth.py`, using a temporary database:
  - register an applicant (no code) → signed in, role `applicant`; login, `/me`
  - register a recruiter with the right code → role `recruiter`, company saved
  - recruiter with a wrong or missing code → 403 and **no user created**; with `RECRUITER_INVITE_CODE` empty → 403 "closed"
  - recruiter without a company → 422; weak password → 422; email saved lowercase
  - duplicate email → 409
  - wrong password → 401 with the generic message
  - expired token, tampered token, refresh token used as access → 401
  - applicant on `/api/recruiter/evaluate` → 403, and the reverse
  - refresh rotation: the old refresh token is rejected after use
  - logout revokes the refresh token
  - 6th failed login → 429
- [ ] `python -m pytest -q`, then PR `feat(auth): JWT login, refresh rotation and role-based access`.

**Note:** once this merges, the API needs a token. The frontend will show 401 errors until `feat/auth-wire` is merged, so merge `feat/auth-backend` and `feat/auth-wire` close together (or merge the backend PR last).

---

## 3. Frontend auth module (about 25 minutes) — branch `feat/auth-ui`

All new files in `frontend/src/auth/`. This doesn't change any existing file, so it can merge anytime.

- [ ] `types.ts`: `User`, `Role`, `TokenResponse`.
- [ ] `tokenStore.ts`: the access token **in memory only** (never localStorage).
- [ ] `authApi.ts`: `login`, `register`, `refresh`, `logout`, `me`, using the shared `api` instance from `../api/client`.
- [ ] `setupInterceptors.ts`: on the shared `api` instance:
  - add `Authorization: Bearer <token>` to every request except `/auth/*`
  - on a 401: call `/auth/refresh` **once** (share one in-flight refresh between parallel requests), retry the request, otherwise sign out
- [ ] `AuthProvider.tsx` + `useAuth()`: `{ user, status: 'loading' | 'signed_in' | 'signed_out', login, register, logout }`. On page load it calls `/auth/refresh`, so a browser refresh keeps the session (through the httpOnly cookie).
- [ ] `LoginPage.tsx`: **Sign in** and **Create account** tabs.
  - Sign in: email, password.
  - Create account: two role cards, **"I'm looking for a job"** (applicant) and **"I'm hiring"** (recruiter); full name, email, password, confirm password. Choosing "I'm hiring" shows **Company name** and **Invite code** (hint: "Ask your company admin for the invite code").
  - The same rules as the backend, checked before submitting (password match, length, letter + number); the backend's message is shown with `StatusBanner` when it still fails.
  - A hint showing the two demo account emails.
- [ ] `AuthGate.tsx`: shows `Loader` while `loading`, `LoginPage` while `signed_out`, otherwise its children.
- [ ] `UserMenu.tsx`: the user's full name, role badge (and company for recruiters), email on hover, and a **Sign out** button. **Dev B places it in the header.**
- [ ] `index.ts`: exports `AuthProvider`, `AuthGate`, `useAuth`, `UserMenu`.
- [ ] `npm run build && npm run lint`, then PR `feat(auth): login screen, session refresh and user menu`. Tell Dev B it's merged, so he can add `UserMenu` and the role-based workspace (his section 3).

---

## 4. Wire it up (5 minutes) — branch `feat/auth-wire`

- [ ] `main.tsx`: wrap the app:

  ```tsx
  <StrictMode>
    <AuthProvider>
      <AuthGate>
        <App />
      </AuthGate>
    </AuthProvider>
  </StrictMode>
  ```

- [ ] Merge this together with `feat/auth-backend`.

---

## 5. Test everything (10 minutes)

- [ ] Fresh start: delete `backend/data/`, start the backend; the demo accounts are created.
- [ ] Applicant demo account: analyse + roadmap work; the Recruiter workspace isn't shown; a direct call to `/api/recruiter/evaluate` returns 403.
- [ ] Recruiter demo account: evaluation works; applicant endpoints return 403.
- [ ] Register a new applicant, sign out, sign in again.
- [ ] Register a recruiter with the code from `.env` → Recruiter workspace; try a wrong code → "Invalid recruiter invite code", and no account is created.
- [ ] Browser refresh keeps the session; Sign out → refresh → back to the login screen.
- [ ] Set `ACCESS_TOKEN_MINUTES=1`, wait 70 seconds, analyse again: it silently refreshes and works.
- [ ] Wrong password 6 times → "Too many attempts".
- [ ] `LLM_CHAOS_MODE=down`: login still works and analysis falls back as before.
- [ ] Check in DevTools: the access token isn't in localStorage, and the `sb_refresh` cookie is HttpOnly.

---

## 6. Docs (5 minutes)

- [ ] `docs/ARCHITECTURE.md`:
  - move authentication from the Production roadmap into the security section, with the registration and roles flow (option B)
  - Production roadmap: single-use, per-email, expiring recruiter invites; admin approval and role changes; email verification; password reset
  - add a login and refresh sequence diagram
  - add the auth endpoints to the API table
- [ ] Give Dev B the README text: the demo accounts, the new `.env` settings (including `RECRUITER_INVITE_CODE`) and "how login works" in 3 lines.
- [ ] CLAUDE.md API contract: the auth endpoints are already listed (added with these task files).
