"""Passwords (Argon2) and JWT access/refresh tokens.

Access token: short-lived, sent as `Authorization: Bearer`, kept in memory by the frontend.
Refresh token: long-lived, only in an httpOnly cookie, single use (rotated on every refresh).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

ALGORITHM = "HS256"
ISSUER = "skillbridge"
MIN_SECRET_LENGTH = 32

TokenType = Literal["access", "refresh"]

_hasher = PasswordHash.recommended()  # Argon2id
# Verified when the email doesn't exist, so a wrong email takes as long as a wrong password.
_DUMMY_HASH = _hasher.hash("not-a-real-password-0")


class TokenError(Exception):
    """The token is missing, malformed, expired, of the wrong type or has a bad signature."""


def check_secret() -> None:
    """Refuse to run with a missing or weak signing secret."""
    if len(get_settings().jwt_secret) < MIN_SECRET_LENGTH:
        raise RuntimeError(
            f"JWT_SECRET must be set to at least {MIN_SECRET_LENGTH} characters. "
            'Generate one: python -c "import secrets; print(secrets.token_urlsafe(48))"'
        )


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        _hasher.verify(password, _DUMMY_HASH)
        return False
    return _hasher.verify(password, password_hash)


def _encode(user_id: int, role: str, token_type: TokenType, lifetime: timedelta) -> tuple[str, str, datetime]:
    check_secret()
    now = datetime.now(UTC)
    jti = uuid.uuid4().hex
    expires = now + lifetime
    payload = {
        "iss": ISSUER,
        "sub": str(user_id),
        "role": role,
        "type": token_type,
        "iat": now,
        "exp": expires,
        "jti": jti,
    }
    return jwt.encode(payload, get_settings().jwt_secret, algorithm=ALGORITHM), jti, expires


def create_access_token(user_id: int, role: str) -> tuple[str, int]:
    """Returns (token, lifetime in seconds)."""
    minutes = get_settings().access_token_minutes
    token, _, _ = _encode(user_id, role, "access", timedelta(minutes=minutes))
    return token, minutes * 60


def create_refresh_token(user_id: int, role: str) -> tuple[str, str, datetime]:
    """Returns (token, jti, expiry). The jti is stored so the token can be revoked."""
    return _encode(user_id, role, "refresh", timedelta(days=get_settings().refresh_token_days))


def decode_token(token: str, expected_type: TokenType) -> dict[str, Any]:
    check_secret()
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[ALGORITHM],  # never trust the token's own "alg" header
            issuer=ISSUER,
            options={"require": ["exp", "iat", "sub", "jti", "type"]},
        )
    except jwt.ExpiredSignatureError as e:
        raise TokenError("expired") from e
    except jwt.InvalidTokenError as e:
        raise TokenError("invalid") from e
    if claims.get("type") != expected_type:
        raise TokenError("wrong token type")
    return claims
