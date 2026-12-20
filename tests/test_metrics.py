"""Metric names, labels, and changes caused by HTTP requests."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from prometheus_client import generate_latest

from app.main import app
from app.metrics import REGISTRY, ObserverMetricsMiddleware

client = TestClient(app)


def sample(name: str, labels: dict[str, str]) -> float:
    return REGISTRY.get_sample_value(name, labels) or 0.0


def test_metrics_endpoint_exposes_all_families() -> None:
    client.post("/requests", json={"category": "web"})
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    for family in (
        "observer_http_requests_total",
        "observer_http_request_duration_seconds_bucket",
        "observer_http_requests_failed_total",
        "observer_category_requests_total",
    ):
        assert family in response.text


def test_successful_request_has_route_template_and_duration() -> None:
    labels = {"method": "GET", "route": "/health", "status": "200"}
    duration_labels = {"method": "GET", "route": "/health"}
    before_requests = sample("observer_http_requests_total", labels)
    before_duration = sample("observer_http_request_duration_seconds_count", duration_labels)
    assert client.get("/health").status_code == 200
    assert sample("observer_http_requests_total", labels) == before_requests + 1
    assert sample("observer_http_request_duration_seconds_count", duration_labels) == (
        before_duration + 1
    )


def test_422_increments_failed_counter() -> None:
    labels = {"method": "POST", "route": "/requests", "status": "422"}
    before_all = sample("observer_http_requests_total", labels)
    before_failed = sample("observer_http_requests_failed_total", labels)
    assert client.post("/requests", json={"category": "sports"}).status_code == 422
    assert sample("observer_http_requests_total", labels) == before_all + 1
    assert sample("observer_http_requests_failed_total", labels) == before_failed + 1


def test_unmatched_path_uses_bounded_label() -> None:
    labels = {"method": "GET", "route": "unmatched", "status": "404"}
    before = sample("observer_http_requests_total", labels)
    assert client.get("/does-not-exist").status_code == 404
    assert sample("observer_http_requests_total", labels) == before + 1


def test_scraping_metrics_does_not_change_any_counter() -> None:
    before = generate_latest(REGISTRY)
    assert client.get("/metrics").status_code == 200
    assert generate_latest(REGISTRY) == before


def test_category_counter_only_changes_for_accepted_requests() -> None:
    labels = {"category": "web"}
    before = sample("observer_category_requests_total", labels)
    assert client.post("/requests", json={"category": "web"}).status_code == 200
    assert client.post("/requests", json={"category": "sports"}).status_code == 422
    assert sample("observer_category_requests_total", labels) == before + 1


def test_unhandled_exception_is_counted_as_500() -> None:
    throwaway = FastAPI()
    throwaway.add_middleware(ObserverMetricsMiddleware)

    @throwaway.get("/boom")
    def boom() -> None:
        raise RuntimeError("test exception")

    labels = {"method": "GET", "route": "/boom", "status": "500"}
    before_all = sample("observer_http_requests_total", labels)
    before_failed = sample("observer_http_requests_failed_total", labels)
    with TestClient(throwaway, raise_server_exceptions=False) as test_client:
        assert test_client.get("/boom").status_code == 500
    assert sample("observer_http_requests_total", labels) == before_all + 1
    assert sample("observer_http_requests_failed_total", labels) == before_failed + 1
