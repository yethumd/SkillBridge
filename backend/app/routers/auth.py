"""Registration, login, token refresh and logout.

The endpoints are plain `def` functions: SQLite and Argon2 are blocking, so FastAPI runs
them in its thread pool instead of blocking the event loop.
"""

from __future__ import annotations

import re
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse

from app.core import users
from app.core.config import get_settings
from app.core.deps import get_current_user, to_user
from app.core.rate_limit import login_limiter, register_limiter
from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.schemas.auth import LoginRequest, LogoutResult, RegisterRequest, TokenResponse, User
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])

REFRESH_COOKIE = "sb_refresh"
COOKIE_PATH = "/api/auth"

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
NAME_LENGTH = (2, 120)
EMAIL_MAX = 254
PASSWORD_LENGTH = (8, 128)

TOO_MANY = "Too many attempts. Try again in a minute."
BAD_LOGIN = "Invalid email or password."


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _normalise_email(email: str) -> str:
    return email.strip().lower()


def _issue_tokens(response: Response, record: users.UserRecord) -> TokenResponse:
    """Signs the user in: an access token in the body, a new refresh token in the cookie."""
    settings = get_settings()
    access, expires_in = create_access_token(record.id, record.role)
    refresh, jti, expires_at = create_refresh_token(record.id, record.role)
    users.store_refresh(jti, record.id, expires_at)
    response.set_cookie(
        REFRESH_COOKIE,
        refresh,
        max_age=settings.refresh_token_days * 24 * 3600,
        httponly=True,  # JavaScript can't read it
        secure=settings.cookie_secure,
        samesite="strict",
        path=COOKIE_PATH,  # only sent to the auth endpoints
    )
    return TokenResponse(access_token=access, expires_in=expires_in, user=to_user(record))


def _clear_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path=COOKIE_PATH)


def _session_expired() -> JSONResponse:
    """401 that also removes the stale refresh cookie (an HTTPException would drop the cookie)."""
    response = JSONResponse({"detail": "Your session has expired. Please sign in again."}, status.HTTP_401_UNAUTHORIZED)
    _clear_cookie(response)
    return response


def _registration_error(req: RegisterRequest, name: str, email: str, company: str) -> tuple[int, str] | None:
    """The first rule the request breaks, in a fixed order, or None."""
    settings = get_settings()
    if req.role == "recruiter":
        if not settings.recruiter_invite_code:
            return status.HTTP_403_FORBIDDEN, "Recruiter registration is closed."
        if not secrets.compare_digest(
            (req.invite_code or "").strip().encode(), settings.recruiter_invite_code.encode()
        ):  # timing-safe, so the code can't be guessed character by character
            return status.HTTP_403_FORBIDDEN, "Invalid recruiter invite code."
        if not NAME_LENGTH[0] <= len(company) <= NAME_LENGTH[1]:
            return status.HTTP_422_UNPROCESSABLE_CONTENT, "Company name is required for recruiters."
    if not NAME_LENGTH[0] <= len(name) <= NAME_LENGTH[1]:
        return status.HTTP_422_UNPROCESSABLE_CONTENT, f"Please enter your full name ({NAME_LENGTH[0]}-{NAME_LENGTH[1]} characters)."
    if len(email) > EMAIL_MAX or not EMAIL_PATTERN.match(email):
        return status.HTTP_422_UNPROCESSABLE_CONTENT, "Please enter a valid email address."
    pw = req.password
    if not (PASSWORD_LENGTH[0] <= len(pw) <= PASSWORD_LENGTH[1] and re.search(r"[A-Za-z]", pw) and re.search(r"\d", pw)):
        return status.HTTP_422_UNPROCESSABLE_CONTENT, "Password needs at least 8 characters, including a letter and a number."
    return None


@router.post("/register", response_model=ApiResponse[TokenResponse], status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, request: Request, response: Response) -> ApiResponse[TokenResponse]:
    """Create an account and sign in. Recruiters need the company invite code."""
    key = _client_ip(request)
    if register_limiter.blocked(key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, TOO_MANY)

    name = " ".join(req.full_name.split())
    email = _normalise_email(req.email)
    company = " ".join((req.company or "").split())
    if error := _registration_error(req, name, email, company):
        register_limiter.fail(key)
        raise HTTPException(*error)

    try:
        record = users.create_user(
            name, email, hash_password(req.password), req.role, company if req.role == "recruiter" else None
        )
    except users.EmailTakenError as e:
        register_limiter.fail(key)
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.") from e
    return ApiResponse(data=_issue_tokens(response, record))


@router.post("/login", response_model=ApiResponse[TokenResponse])
def login(req: LoginRequest, request: Request, response: Response) -> ApiResponse[TokenResponse]:
    email = _normalise_email(req.email)
    key = f"{email}|{_client_ip(request)}"
    if login_limiter.blocked(key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, TOO_MANY)

    record = users.get_by_email(email)
    if not verify_password(req.password, record.password_hash if record else None) or record is None:
        login_limiter.fail(key)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, BAD_LOGIN)  # never say which part was wrong
    login_limiter.reset(key)
    return ApiResponse(data=_issue_tokens(response, record))


@router.post("/refresh", response_model=ApiResponse[TokenResponse])
def refresh(request: Request, response: Response) -> ApiResponse[TokenResponse] | JSONResponse:
    """New access token from the refresh cookie. The refresh token is single use (rotated)."""
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in.")
    try:
        claims = decode_token(token, "refresh")
    except TokenError:
        return _session_expired()

    user_id = int(claims["sub"])
    record = users.get_by_id(user_id)
    if record is None or not users.consume_refresh(claims["jti"], user_id):
        return _session_expired()
    return ApiResponse(data=_issue_tokens(response, record))


@router.post("/logout", response_model=ApiResponse[LogoutResult])
def logout(request: Request, response: Response) -> ApiResponse[LogoutResult]:
    token = request.cookies.get(REFRESH_COOKIE)
    if token:
        try:
            users.revoke_refresh(decode_token(token, "refresh")["jti"])
        except TokenError:
            pass  # already invalid; clearing the cookie is enough
    _clear_cookie(response)
    return ApiResponse(data=LogoutResult())


@router.get("/me", response_model=ApiResponse[User])
def me(user: User = Depends(get_current_user)) -> ApiResponse[User]:
    return ApiResponse(data=user)
