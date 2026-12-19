"""Validation and process-local category counts."""

import threading

from pydantic import BaseModel, field_validator

from app.config import get_allowed_categories


class CategoryIn(BaseModel):
    category: str

    @field_validator("category")
    @classmethod
    def normalize_category(cls, value: str) -> str:
        category = value.strip().lower()
        if not 1 <= len(category) <= 32:
            raise ValueError("category must contain 1 to 32 characters after trimming")
        return category


_counts: dict[str, int] = {}
_counts_lock = threading.Lock()


def record(category: str) -> int:
    with _counts_lock:
        _counts[category] = _counts.get(category, 0) + 1
        return _counts[category]


def snapshot() -> dict[str, int]:
    with _counts_lock:
        return _counts.copy()


def reset() -> None:
    with _counts_lock:
        _counts.clear()


def is_allowed(category: str) -> bool:
    return category == "general" or category in get_allowed_categories()
