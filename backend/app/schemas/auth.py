"""Registration, login and user models.

Field rules (name length, email format, password strength, recruiter invite code) are
checked in routers/auth.py, so every failure returns one readable message.
"""

from typing import Literal

from pydantic import BaseModel, Field

Role = Literal["applicant", "recruiter"]


class RegisterRequest(BaseModel):
    full_name: str = Field(max_length=500)
    email: str = Field(max_length=500)
    password: str = Field(max_length=500)
    role: Role
    company: str | None = Field(default=None, max_length=500)
    invite_code: str | None = Field(default=None, max_length=500)


class LoginRequest(BaseModel):
    email: str = Field(max_length=500)
    password: str = Field(max_length=500)


class User(BaseModel):
    id: int
    full_name: str
    email: str
    role: Role
    company: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int  # seconds
    user: User


class LogoutResult(BaseModel):
    ok: bool = True
