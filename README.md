# Request Observer

A small, clean FastAPI starter application for the DevOps & CI/CD final project. It provides a working HTTP service that counts incoming requests and reports basic metadata. Students add the delivery and operability layers themselves.

## Purpose

The application exposes a few simple endpoints so students have a real service to package, deploy, and observe with Docker, Compose, Nginx, GitLab CI, Prometheus, Grafana, Kubernetes, Terraform, and Ansible.

## Prerequisites

- Python 3.12
- [uv](https://docs.astral.sh/uv/)

## Setup

Install dependencies and create a virtual environment:

```bash
uv sync
```

This creates a `.venv` and installs both the runtime and dev (test) dependencies declared in `pyproject.toml`.

## Run locally

```bash
uv run uvicorn app.main:app --reload
```

The service listens on `http://127.0.0.1:8000` by default.

## Tests

```bash
uv run pytest
```

## Endpoints

| Method | Path        | Description                                       |
| ------ | ----------- | ------------------------------------------------- |
| GET    | `/health`   | Liveness check, returns `{"status": "ok"}`.       |
| GET    | `/info`     | Service metadata: version, environment, instance. |
| POST   | `/requests` | Increments the in-memory counter.                 |
| GET    | `/stats`    | Current request count and instance metadata.       |

## About the counter

The request counter is intentionally stored in process memory. It is local to each running application instance and resets when the process restarts. Sharing or persisting the counter is out of scope for this starter.

> Docker, Compose, Nginx, GitLab CI, Prometheus, Grafana, Kubernetes, Terraform, and Ansible are intentionally not included in this starter. They form the delivery and operability work of the final project.
