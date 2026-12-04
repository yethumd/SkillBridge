"""File upload models."""

from pydantic import BaseModel


class ParsedFile(BaseModel):
    filename: str
    text: str
    char_count: int
