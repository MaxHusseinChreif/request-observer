"""Request Observer — a minimal FastAPI starter application."""

import os  # deliberate lint error for the failed-check demo, never merged
import socket
import threading

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app import categories
from app.categories import CategoryIn
from app.config import get_allowed_categories, get_environment, get_version
from app.metrics import CATEGORY_REQUESTS, REGISTRY, ObserverMetricsMiddleware

app = FastAPI(title="Request Observer")
app.add_middleware(ObserverMetricsMiddleware)

# Process-local counter. Deliberately local to this running instance.
_counter = 0
_counter_lock = threading.Lock()


def get_hostname() -> str:
    """Return the machine hostname using the standard library."""
    return socket.gethostname()


def reset_counter() -> None:
    """Reset the in-memory counter. Intended for tests only."""
    global _counter
    with _counter_lock:
        _counter = 0
    categories.reset()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/info")
def info() -> dict:
    return {
        "service": "request-observer",
        "version": get_version(),
        "environment": get_environment(),
        "instance": get_hostname(),
        "allowed_categories": get_allowed_categories(),
    }


@app.post("/requests")
def register_request(body: CategoryIn | None = None) -> dict:
    global _counter
    category = body.category if body is not None else "general"
    if not categories.is_allowed(category):
        allowed = list(dict.fromkeys(["general", *get_allowed_categories()]))
        raise HTTPException(
            status_code=422,
            detail=f"category '{category}' is not allowed; allowed: {', '.join(allowed)}",
        )
    with _counter_lock:
        _counter += 1
        count = _counter
    category_count = categories.record(category)
    CATEGORY_REQUESTS.labels(category=category).inc()
    return {
        "count": count,
        "served_by": get_hostname(),
        "category": category,
        "category_count": category_count,
    }


@app.get("/stats")
def stats() -> dict:
    with _counter_lock:
        count = _counter
    return {
        "request_count": count,
        "instance": get_hostname(),
        "version": get_version(),
        "environment": get_environment(),
        "by_category": categories.snapshot(),
    }


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(REGISTRY), media_type=CONTENT_TYPE_LATEST)
