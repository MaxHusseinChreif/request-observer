"""Tests for the Request Observer application."""

import socket

from fastapi.testclient import TestClient

from app.main import app, reset_counter

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_requests_increments_counter():
    reset_counter()

    first = client.post("/requests")
    assert first.status_code == 200
    assert first.json()["count"] == 1
    assert first.json()["served_by"] == socket.gethostname()

    second = client.post("/requests")
    assert second.json()["count"] == 2


def test_info_returns_safe_defaults(monkeypatch):
    monkeypatch.delenv("APP_VERSION", raising=False)
    monkeypatch.delenv("APP_ENVIRONMENT", raising=False)

    response = client.get("/info")
    assert response.status_code == 200

    body = response.json()
    assert body["service"] == "request-observer"
    assert body["version"] == "dev"
    assert body["environment"] == "local"
    assert body["instance"] == socket.gethostname()
