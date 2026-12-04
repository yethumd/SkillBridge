"""Shared schemas used by both the applicant and recruiter sides.

Owned by the shared core. Agree on changes with the whole team before editing.
"""

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ResponseMeta(BaseModel):
    status: Literal["ok", "degraded"] = "ok"
    warnings: list[str] = Field(default_factory=list)
    llm_calls: int = 0


class ApiResponse(BaseModel, Generic[T]):
    """Every endpoint returns this envelope: {data, meta}."""

    data: T
    meta: ResponseMeta = Field(default_factory=ResponseMeta)
