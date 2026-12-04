"""FastAPI dependencies: who is calling, and may they use this endpoint?

Routers are protected where they are registered in main.py:
    app.include_router(recruiter.router, dependencies=[Depends(require_role("recruiter"))])
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core import users
from app.core.security import TokenError, decode_token
from app.schemas.auth import User

_bearer = HTTPBearer(auto_error=False, description="Access token from /api/auth/login")

_UNAUTHORIZED = {"WWW-Authenticate": "Bearer"}


def to_user(record: users.UserRecord) -> User:
    return User(id=record.id, full_name=record.full_name, email=record.email, role=record.role, company=record.company)


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in.", headers=_UNAUTHORIZED)
    try:
        claims = decode_token(credentials.credentials, "access")
    except TokenError as e:
        message = "Your session has expired. Please sign in again." if str(e) == "expired" else "Please sign in."
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, message, headers=_UNAUTHORIZED) from e
    record = users.get_by_id(int(claims["sub"]))
    if record is None:  # the account no longer exists
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in.", headers=_UNAUTHORIZED)
    return to_user(record)  # the role comes from the database, the source of truth


def require_role(*roles: str) -> Callable[..., User]:
    def check(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"This workspace is for {' or '.join(roles)} accounts.")
        return user

    return check
