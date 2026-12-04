"""Registration, login, tokens, refresh rotation and role-based access."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core import users
from app.core.rate_limit import login_limiter, register_limiter
from app.core.security import ALGORITHM, ISSUER
from app.main import app

pytestmark = pytest.mark.real_auth

PASSWORD = "Secret123"
INVITE = "TEST-INVITE"  # set in conftest.py


@pytest.fixture(autouse=True)
def _clean_state(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTH_DB_PATH", str(tmp_path / "auth.db"))
    login_limiter.clear()
    register_limiter.clear()
    yield
    login_limiter.clear()
    register_limiter.clear()


@pytest.fixture
def client():
    # https base URL so the client sends Secure cookies too; without `with`, startup isn't run.
    return TestClient(app, base_url="https://testserver")


def register(client, email="amaya@example.com", role="applicant", **extra):
    body = {"full_name": "Amaya Fernando", "email": email, "password": PASSWORD, "role": role, **extra}
    return client.post("/api/auth/register", json=body)


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


# --- registration --------------------------------------------------------------------


def test_applicant_registers_without_a_code_and_is_signed_in(client):
    r = register(client, email="  Amaya@Example.COM ")
    assert r.status_code == 201
    data = r.json()["data"]
    assert data["user"] == {"id": data["user"]["id"], "full_name": "Amaya Fernando", "email": "amaya@example.com", "role": "applicant", "company": None}
    assert data["token_type"] == "bearer" and data["expires_in"] == 15 * 60
    assert "sb_refresh" in r.cookies
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/api/auth" in cookie

    me = client.get("/api/auth/me", headers=bearer(data["access_token"]))
    assert me.status_code == 200 and me.json()["data"]["email"] == "amaya@example.com"


def test_recruiter_registers_with_the_invite_code(client):
    r = register(client, email="hr@lumina.com", role="recruiter", company="Lumina Health", invite_code=INVITE)
    assert r.status_code == 201
    user = r.json()["data"]["user"]
    assert user["role"] == "recruiter" and user["company"] == "Lumina Health"


@pytest.mark.parametrize("code", ["WRONG", "", None])
def test_recruiter_without_the_right_code_is_refused_and_not_created(client, code):
    r = register(client, email="fake@hr.com", role="recruiter", company="Acme", invite_code=code)
    assert r.status_code == 403
    assert r.json()["detail"] == "Invalid recruiter invite code."
    assert users.get_by_email("fake@hr.com") is None


def test_recruiter_registration_closed_without_a_configured_code(client, monkeypatch):
    monkeypatch.setenv("RECRUITER_INVITE_CODE", "")
    from app.core.config import get_settings

    get_settings.cache_clear()
    r = register(client, email="hr@acme.com", role="recruiter", company="Acme", invite_code="anything")
    assert r.status_code == 403 and r.json()["detail"] == "Recruiter registration is closed."


def test_recruiter_needs_a_company(client):
    r = register(client, email="hr@acme.com", role="recruiter", invite_code=INVITE)
    assert r.status_code == 422 and "Company name" in r.json()["detail"]


def test_applicant_company_is_ignored(client):
    r = register(client, company="Somewhere")
    assert r.json()["data"]["user"]["company"] is None


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("password", "short1", "Password needs"),
        ("password", "longpassword", "Password needs"),  # no number
        ("password", "12345678", "Password needs"),  # no letter
        ("email", "not-an-email", "valid email"),
        ("full_name", "A", "full name"),
    ],
)
def test_invalid_fields_give_a_readable_422(client, field, value, message):
    body = {"full_name": "Amaya Fernando", "email": "a@example.com", "password": PASSWORD, "role": "applicant", field: value}
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 422 and message in r.json()["detail"]


def test_duplicate_email_is_409(client):
    register(client)
    r = register(client, email="AMAYA@example.com")
    assert r.status_code == 409 and "already exists" in r.json()["detail"]


def test_unknown_role_is_rejected(client):
    r = register(client, role="admin")
    assert r.status_code == 422


# --- login ---------------------------------------------------------------------------


def test_login_with_the_right_password(client):
    register(client)
    r = client.post("/api/auth/login", json={"email": "Amaya@example.com", "password": PASSWORD})
    assert r.status_code == 200 and r.json()["data"]["user"]["role"] == "applicant"


@pytest.mark.parametrize("email", ["amaya@example.com", "nobody@example.com"])
def test_wrong_password_or_unknown_email_get_the_same_message(client, email):
    register(client)
    r = client.post("/api/auth/login", json={"email": email, "password": "Wrong1234"})
    assert r.status_code == 401 and r.json()["detail"] == "Invalid email or password."


def test_too_many_failed_logins_is_429(client):
    register(client)
    for _ in range(5):
        client.post("/api/auth/login", json={"email": "amaya@example.com", "password": "Wrong1234"})
    r = client.post("/api/auth/login", json={"email": "amaya@example.com", "password": PASSWORD})
    assert r.status_code == 429


def test_too_many_failed_registrations_is_429(client):
    for _ in range(5):
        register(client, role="recruiter", company="Acme", invite_code="guess")
    r = register(client, role="recruiter", company="Acme", invite_code=INVITE)
    assert r.status_code == 429


# --- tokens and roles ----------------------------------------------------------------


def _token(**overrides):
    now = datetime.now(UTC)
    claims = {"iss": ISSUER, "sub": "1", "role": "applicant", "type": "access", "iat": now, "exp": now + timedelta(minutes=5), "jti": "x"}
    secret = overrides.pop("secret", "test-secret-" + "x" * 40)
    claims.update(overrides)
    return jwt.encode(claims, secret, algorithm=ALGORITHM)


def test_protected_endpoint_needs_a_token(client):
    r = client.post("/api/applicant/analyze", json={"cv_text": "x", "jd_text": "y"})
    assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "overrides",
    [
        {"exp": datetime.now(UTC) - timedelta(minutes=1)},  # expired
        {"secret": "another-secret-" + "y" * 40},  # tampered / signed with another key
        {"type": "refresh"},  # a refresh token used as an access token
    ],
)
def test_bad_tokens_are_401(client, overrides):
    register(client)
    r = client.get("/api/auth/me", headers=bearer(_token(**overrides)))
    assert r.status_code == 401


def test_unsigned_token_is_rejected(client):
    register(client)
    token = jwt.encode({"iss": ISSUER, "sub": "1", "type": "access", "jti": "x", "iat": 0, "exp": 9999999999}, None, algorithm="none")
    assert client.get("/api/auth/me", headers=bearer(token)).status_code == 401


def test_each_role_only_gets_its_own_workspace(client):
    applicant = register(client).json()["data"]["access_token"]
    recruiter = register(client, email="hr@lumina.com", role="recruiter", company="Lumina", invite_code=INVITE).json()["data"]["access_token"]

    r = client.post("/api/recruiter/evaluate", headers=bearer(applicant), json={})
    assert r.status_code == 403 and "recruiter" in r.json()["detail"]
    r = client.post("/api/applicant/analyze", headers=bearer(recruiter), json={})
    assert r.status_code == 403 and "applicant" in r.json()["detail"]

    # the right role gets past the check (422 = the empty body was validated next)
    assert client.post("/api/applicant/analyze", headers=bearer(applicant), json={}).status_code == 422
    assert client.post("/api/recruiter/evaluate", headers=bearer(recruiter), json={}).status_code == 422


def test_role_in_a_forged_token_does_not_matter(client):
    """The role comes from the database, not from the token."""
    user_id = register(client).json()["data"]["user"]["id"]
    forged = _token(sub=str(user_id), role="recruiter")  # correct key, so this models a stale role
    assert client.post("/api/recruiter/evaluate", headers=bearer(forged), json={}).status_code == 403


def test_health_stays_public(client, monkeypatch):
    from app.llm import gateway

    async def up():
        return True

    monkeypatch.setattr(gateway, "ping", up)
    assert client.get("/api/health").status_code == 200


# --- refresh and logout --------------------------------------------------------------


def test_refresh_rotates_the_token_and_the_old_one_stops_working(client):
    register(client)
    old_cookie = client.cookies.get("sb_refresh")

    r = client.post("/api/auth/refresh")
    assert r.status_code == 200 and r.json()["data"]["access_token"]
    assert client.cookies.get("sb_refresh") != old_cookie

    # replaying the old token is refused, and as a possible theft it ends every session
    client.cookies.set("sb_refresh", old_cookie, domain="testserver.local", path="/api/auth")
    assert client.post("/api/auth/refresh").status_code == 401


def test_refresh_without_a_cookie_is_401(client):
    assert client.post("/api/auth/refresh").status_code == 401


def test_logout_revokes_the_refresh_token(client):
    register(client)
    cookie = client.cookies.get("sb_refresh")
    assert client.post("/api/auth/logout").json()["data"] == {"ok": True}

    client.cookies.set("sb_refresh", cookie, domain="testserver.local", path="/api/auth")
    assert client.post("/api/auth/refresh").status_code == 401
