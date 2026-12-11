"""Existing HTTP contract plus opt-in envelope helpers (never applied globally)."""

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class Envelope(BaseModel, Generic[T]):
    code: int | str = 0
    message: str = "success"
    data: T | None = None


class Page(BaseModel, Generic[T]):
    items: list[T]
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total: int = Field(ge=0)


def ok(data=None) -> dict:
    """Optional envelope; existing routes continue returning business objects."""
    return {"code": 0, "message": "success", "data": data}


def error(code: str, message: str, *, details=None, request_id: str | None = None) -> dict:
    return {"code": code, "message": message, "details": details or {}, "request_id": request_id}
