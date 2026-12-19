"""Read service configuration at request time."""

import os


def get_version() -> str:
    return os.environ.get("APP_VERSION", "dev")


def get_environment() -> str:
    return os.environ.get("APP_ENVIRONMENT", "local")


def get_allowed_categories() -> list[str]:
    raw = os.environ.get("ALLOWED_CATEGORIES", "general,web,mobile,api")
    categories: list[str] = []
    for item in raw.split(","):
        category = item.strip().lower()
        if category and category not in categories:
            categories.append(category)
    return categories
