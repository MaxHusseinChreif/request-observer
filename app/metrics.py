"""Prometheus instruments HTTP traffic without unbounded URL labels."""

import time

from prometheus_client import CollectorRegistry, Counter, Histogram
from starlette.types import ASGIApp, Message, Receive, Scope, Send

REGISTRY = CollectorRegistry()

HTTP_REQUESTS = Counter(
    "observer_http_requests",
    "HTTP requests by method, route template, and status",
    ["method", "route", "status"],
    registry=REGISTRY,
)
HTTP_REQUEST_DURATION = Histogram(
    "observer_http_request_duration_seconds",
    "HTTP request duration in seconds by method and route template",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
    registry=REGISTRY,
)
HTTP_REQUESTS_FAILED = Counter(
    "observer_http_requests_failed",
    "HTTP requests with status at least 400 or an unhandled exception",
    ["method", "route", "status"],
    registry=REGISTRY,
)
CATEGORY_REQUESTS = Counter(
    "observer_category_requests",
    "Accepted request registrations by category",
    ["category"],
    registry=REGISTRY,
)


class ObserverMetricsMiddleware:
    """Record one observation after routing, including unmatched paths and exceptions."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/metrics":
            await self.app(scope, receive, send)
            return

        start = time.perf_counter()
        status_code = 500

        async def send_with_status(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_with_status)
        except Exception:
            self._record(scope, 500, time.perf_counter() - start)
            raise
        self._record(scope, status_code, time.perf_counter() - start)

    @staticmethod
    def _record(scope: Scope, status_code: int, duration: float) -> None:
        method = scope["method"]
        route = getattr(scope.get("route"), "path", "unmatched")
        status = str(status_code)
        HTTP_REQUESTS.labels(method=method, route=route, status=status).inc()
        if status_code >= 400:
            HTTP_REQUESTS_FAILED.labels(method=method, route=route, status=status).inc()
        HTTP_REQUEST_DURATION.labels(method=method, route=route).observe(duration)
