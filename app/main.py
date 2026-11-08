"""Request Observer — a minimal FastAPI starter application."""

import os
import socket
import threading

from fastapi import FastAPI

app = FastAPI(title="Request Observer")

# Process-local counter. Deliberately local to this running instance.
_counter = 0
_counter_lock = threading.Lock()


def get_hostname() -> str:
    """Return the machine hostname using the standard library."""
    return socket.gethostname()


def get_version() -> str:
    """Return the configured app version, defaulting to 'dev'."""
    return os.environ.get("APP_VERSION", "dev")


def get_environment() -> str:
    """Return the configured environment, defaulting to 'local'."""
    return os.environ.get("APP_ENVIRONMENT", "local")


def reset_counter() -> None:
    """Reset the in-memory counter. Intended for tests only."""
    global _counter
    with _counter_lock:
        _counter = 0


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
    }


@app.post("/requests")
def register_request() -> dict:
    global _counter
    with _counter_lock:
        _counter += 1
        count = _counter
    return {"count": count, "served_by": get_hostname()}


@app.get("/stats")
def stats() -> dict:
    with _counter_lock:
        count = _counter
    return {
        "request_count": count,
        "instance": get_hostname(),
        "version": get_version(),
        "environment": get_environment(),
    }
