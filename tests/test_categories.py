"""Category validation, configuration, and counter behavior."""

import pytest
from fastapi.testclient import TestClient

from app.config import get_allowed_categories
from app.main import app, reset_counter

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_state(monkeypatch: pytest.MonkeyPatch) -> None:
    reset_counter()
    monkeypatch.delenv("ALLOWED_CATEGORIES", raising=False)


def test_no_body_uses_general() -> None:
    response = client.post("/requests")
    assert response.status_code == 200
    assert response.json()["category"] == "general"
    assert response.json()["category_count"] == 1


@pytest.mark.parametrize("value, expected", [("web", "web"), ("  MoBiLe ", "mobile")])
def test_valid_category_is_normalized(value: str, expected: str) -> None:
    response = client.post("/requests", json={"category": value})
    assert response.status_code == 200
    assert response.json()["category"] == expected


def test_unknown_category_lists_allowed_values() -> None:
    response = client.post("/requests", json={"category": "sports"})
    assert response.status_code == 422
    assert response.json() == {
        "detail": "category 'sports' is not allowed; allowed: general, web, mobile, api"
    }


@pytest.mark.parametrize("value", ["x" * 33, "", "   ", 5])
def test_invalid_category_is_rejected(value: object) -> None:
    assert client.post("/requests", json={"category": value}).status_code == 422


def test_malformed_json_is_rejected() -> None:
    response = client.post(
        "/requests", content=b"{bad", headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422


def test_category_counts_and_stats_only_include_accepted_requests() -> None:
    first = client.post("/requests", json={"category": "web"}).json()
    second = client.post("/requests", json={"category": "mobile"}).json()
    third = client.post("/requests", json={"category": " WEB "}).json()
    assert client.post("/requests", json={"category": "sports"}).status_code == 422

    assert [(item["count"], item["category_count"]) for item in (first, second, third)] == [
        (1, 1),
        (2, 1),
        (3, 2),
    ]
    stats = client.get("/stats").json()
    assert stats["request_count"] == 3
    assert stats["by_category"] == {"web": 2, "mobile": 1}


def test_allowed_categories_are_read_at_call_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALLOWED_CATEGORIES", "alpha, BETA")
    assert client.post("/requests", json={"category": "beta"}).status_code == 200
    assert client.post("/requests", json={"category": "web"}).status_code == 422
    assert client.post("/requests").status_code == 200
    assert client.get("/info").json()["allowed_categories"] == ["alpha", "beta"]


def test_allowed_categories_trim_drop_empty_and_deduplicate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALLOWED_CATEGORIES", " web, WEB, , API,api ")
    assert get_allowed_categories() == ["web", "api"]
