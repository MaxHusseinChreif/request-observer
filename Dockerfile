# syntax=docker/dockerfile:1

# ---- Stage 1: build the virtual environment with uv -------------------------
FROM ghcr.io/astral-sh/uv:0.12.13-python3.12-trixie-slim AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Dependencies first (cached layer while uv.lock is unchanged).
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY app ./app

# ---- Stage 2: minimal runtime image -----------------------------------------
FROM python:3.12.14-slim-trixie AS runtime

ARG APP_VERSION=dev

LABEL org.opencontainers.image.source="https://github.com/MaxHusseinChreif/request-observer" \
      org.opencontainers.image.title="request-observer" \
      org.opencontainers.image.description="FastAPI request counter/observer service" \
      org.opencontainers.image.revision="${APP_VERSION}"

ENV APP_VERSION=${APP_VERSION} \
    PATH="/app/.venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser

WORKDIR /app
COPY --from=builder --chown=10001:10001 /app /app

USER 10001

EXPOSE 8000

# No curl in the image: use the Python standard library.
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else 1)"]

# --proxy-headers: trust X-Forwarded-* from Nginx (client IP/scheme in logs).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
