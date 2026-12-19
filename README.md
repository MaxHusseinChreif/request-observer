# Request Observer

[![CI](https://github.com/MaxHusseinChreif/request-observer/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MaxHusseinChreif/request-observer/actions/workflows/ci.yml)

A small FastAPI service that counts requests, delivered and operated with a full CI/CD system:
reviewed pull requests → automated quality gates → an immutable container image → Docker Compose
behind Nginx, Kubernetes and an Ansible-configured Linux host → Prometheus metrics, a Grafana
dashboard and an alert.

- Shared contract (names, ports, metrics): [`docs/CONTRACTS.md`](docs/CONTRACTS.md)
- How we work: [`CONTRIBUTING.md`](CONTRIBUTING.md)
- Evidence: [`evidence.md`](evidence.md) · Architecture: [`docs/architecture.md`](docs/architecture.md)

## Evidence overview

| Component | Expected evidence | Where |
|---|---|---|
| Team members | Names and individual contributions | [Team & contributions](#team--contributions) |
| Version control | Representative branches, commits and pull requests | [Version control](#version-control) |
| CI pipeline | Pipeline configuration, successful execution and an example of a failed check | [CI pipeline](#ci-pipeline) |
| Containerization and delivery | Dockerfile, published image and corresponding version | [Containerization & delivery](#containerization--delivery) |
| Kubernetes | Deployment manifests and evidence of a running application | [Kubernetes](#kubernetes) |
| Observability and monitoring | Prometheus queries, Grafana dashboards and evidence of a triggered alert | [Observability](#observability--monitoring) |
| Infrastructure as Code | Infrastructure definitions and validation results | [Infrastructure as Code](#infrastructure-as-code) |
| Application enhancement | Description of the implemented feature and its associated tests | [Enhancement](#application-enhancement) |
| Reproducibility | Instructions to build, run and verify the project | [Reproducibility](#reproducibility) |

## Team & contributions

| Member | GitHub | Area |
|---|---|---|
| Hussein Chreif (lead) | [@MaxHusseinChreif](https://github.com/MaxHusseinChreif) | Delivery & governance: CI pipeline, Git workflow, Dockerfile, Terraform, docs, evidence, reviews |
| Hussein Chalhoub | [@husseinchalhoubb](https://github.com/husseinchalhoubb) | Application enhancement, Prometheus metrics, alert rule |
| Komayl Dbouk | [@komayl-dbouk](https://github.com/komayl-dbouk) | Compose + Nginx, Prometheus/Grafana stack, Ansible |
| Mostafa Younes | [@younes285](https://github.com/younes285) | Kubernetes workload and demonstrations |

TODO (lead): contribution summary from Git history (commits, merged PRs, contributors graph).

## Version control

TODO (lead): protected `main`, feature branches, reviewed PRs, merge commits only, links to
representative PRs.

## CI pipeline

Workflow: [`.github/workflows/ci.yml`](.github/workflows/ci.yml) — four stages chained in order:

| Stage | What it does | Runs on |
|---|---|---|
| `quality` | `ruff format --check`, `ruff check`, `mypy app` | every PR and every push to `main` |
| `test` | `pytest` with coverage, reports uploaded | every PR and every push to `main` |
| `build` | Docker build, smoke test `/health`, image saved as artifact | every PR and every push to `main` |
| `publish` | push `ghcr.io/maxhusseinchreif/request-observer:<commit SHA>` | only on push to `main` (after a merge) |

TODO (lead): links to a green run, a failed check example, required checks.

## Containerization & delivery

TODO (lead + Komayl Dbouk): Dockerfile highlights, published image + version, Compose run.

## Kubernetes

TODO (Mostafa Younes): manifests, demo commands and evidence.

## Observability & monitoring

TODO (Hussein Chalhoub + Komayl Dbouk): metrics, PromQL queries, dashboard, alert and its threshold.

## Infrastructure as Code

TODO (Hussein Chreif: Terraform + Komayl Dbouk: Ansible): Terraform vs Ansible, validation results.

## Application enhancement

TODO (Hussein Chalhoub): request categories with input validation, tests.

## Reproducibility

Prerequisites: Python 3.12, [uv](https://docs.astral.sh/uv/), Docker Desktop (with Kubernetes for
the Kubernetes part).

```powershell
# Setup and checks
uv sync
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest --cov=app

# Run the app directly
uv run uvicorn app.main:app --reload        # http://127.0.0.1:8000

# Build and run the image
docker build -t request-observer:local .
docker run --rm -d -p 8000:8000 --name ro request-observer:local
curl.exe -i http://localhost:8000/health
docker stop ro
```

TODO (Komayl Dbouk): Compose run/stop + health check through Nginx. TODO (Mostafa Younes):
Kubernetes apply/verify.

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness check, returns `{"status": "ok"}` |
| GET | `/info` | Service metadata: version, environment, instance |
| POST | `/requests` | Increments the in-memory counter |
| GET | `/stats` | Current request count and instance metadata |

## About the in-memory counter

The counter lives in process memory: each instance (container or Pod) has its own value, and it
resets on restart. With two replicas behind a load balancer, different instances report different
counts. This is intentional; sharing the counter (Redis/database) is out of scope.
TODO (lead): full explanation with the Kubernetes demo output.
