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

| Member | GitHub | Area | Main pull requests |
|---|---|---|---|
| Hussein Chreif (lead) | [@MaxHusseinChreif](https://github.com/MaxHusseinChreif) | CI pipeline, Git workflow and branch protection, Dockerfile, Terraform, contract, docs, evidence, reviews | [#1](https://github.com/MaxHusseinChreif/request-observer/pull/1) bootstrap (CI, Dockerfile, governance), [#2](https://github.com/MaxHusseinChreif/request-observer/pull/2), [#4](https://github.com/MaxHusseinChreif/request-observer/pull/4) Terraform |
| Hussein Chalhoub | [@husseinchalhoubb](https://github.com/husseinchalhoubb) | Application enhancement, Prometheus metrics, alert rule and its tests | [#10](https://github.com/MaxHusseinChreif/request-observer/pull/10) categories, [#12](https://github.com/MaxHusseinChreif/request-observer/pull/12) metrics, [#11](https://github.com/MaxHusseinChreif/request-observer/pull/11) alert |
| Komayl Dbouk | [@komayl-dbouk](https://github.com/komayl-dbouk) | Compose + Nginx, Prometheus/Grafana stack, Ansible | [#3](https://github.com/MaxHusseinChreif/request-observer/pull/3) Compose + Nginx, [#6](https://github.com/MaxHusseinChreif/request-observer/pull/6) Prometheus + Grafana, [#9](https://github.com/MaxHusseinChreif/request-observer/pull/9) Ansible |
| Mostafa Younes | [@younes285](https://github.com/younes285) | Kubernetes workload and its demonstrations | [#7](https://github.com/MaxHusseinChreif/request-observer/pull/7) manifests, [#8](https://github.com/MaxHusseinChreif/request-observer/pull/8) runbook, [#13](https://github.com/MaxHusseinChreif/request-observer/pull/13) + [#14](https://github.com/MaxHusseinChreif/request-observer/pull/14) category demo |

Contribution summary from Git history on `main` (2026-12-20, commits excluding merge commits and
the starter kit): Hussein Chreif 30, Hussein Chalhoub 10, Komayl Dbouk 8, Mostafa Younes 4. Every
change reached `main` through a reviewed pull request; the lead reviewed every teammate pull request
(review reports with locally re-run commands), and teammates reviewed the lead's pull requests.
Live view: [Insights → Contributors](https://github.com/MaxHusseinChreif/request-observer/graphs/contributors) and
[closed pull requests](https://github.com/MaxHusseinChreif/request-observer/pulls?q=is%3Apr+is%3Aclosed).

Each member keeps a learning note with decisions, trade-offs, troubleshooting and self-check questions:
[app and metrics](docs/notes/app-and-metrics.md),
[runtime, observability, Ansible](docs/notes/runtime-observability-ansible.md),
[Kubernetes](docs/notes/kubernetes.md), [Terraform](docs/notes/terraform.md).

## Version control

- **Protected `main`**: pull request required, 1 approval, code-owner review
  ([`.github/CODEOWNERS`](.github/CODEOWNERS)), stale approvals dismissed, conversations must be
  resolved, required checks `quality`, `quality-terraform`, `test`, `build` with the branch up to
  date, no force push, no deletion, and the rules also apply to admins.
- **Ownership**: each area has an owner; a teammate's pull request needs the lead's approval, the
  lead's pull requests need a teammate's approval. Rules: [`CONTRIBUTING.md`](CONTRIBUTING.md).
- **Branches** `feat/`, `fix/`, `infra/`, `docs/`, `chore/`, `ci/`; **Conventional Commits**;
  **merge commits only** (squash and rebase disabled), so each pull request stays visible in history.
- **Pull request template** ([`.github/pull_request_template.md`](.github/pull_request_template.md)):
  summary, how it was verified (real output), evidence, requests to other owners, checklist.
- Representative reviewed pull requests:
  [#5](https://github.com/MaxHusseinChreif/request-observer/pull/5) (changes requested, then split into [#7](https://github.com/MaxHusseinChreif/request-observer/pull/7) + [#8](https://github.com/MaxHusseinChreif/request-observer/pull/8)),
  [#6](https://github.com/MaxHusseinChreif/request-observer/pull/6) (review with live checks), [#11](https://github.com/MaxHusseinChreif/request-observer/pull/11) (review found that health checks
  could fire the alert; fixed before merge).

## CI pipeline

Workflow: [`.github/workflows/ci.yml`](.github/workflows/ci.yml), stages chained with `needs:`:

| Stage | Job | What it does | Runs on |
|---|---|---|---|
| quality | `quality` | `ruff format --check`, `ruff check`, `mypy app` | every pull request and push to `main` |
| quality | `quality-terraform` | `terraform fmt -check`, `init -backend=false -lockfile=readonly`, `validate` | every pull request and push to `main` |
| quality | `quality-k8s` | `kubectl kustomize k8s/`, `kubeconform -strict` schema check, image must be pinned to a full SHA | every pull request and push to `main` |
| quality | `quality-ansible` | `ansible-lint` (production profile), `ansible-playbook --syntax-check` | every pull request and push to `main` |
| quality | `quality-monitoring` | `docker compose config` (with and without `observability`), `promtool check config`, `promtool test rules`, dashboard JSON check | every pull request and push to `main` |
| test | `test` | `pytest` with coverage, report uploaded as an artifact | after all five quality jobs |
| build | `build` | Docker build with `APP_VERSION=<SHA>`, container smoke test on `/health` | after `test` |
| publish | `publish` | push `ghcr.io/maxhusseinchreif/request-observer:<full commit SHA>` | only on push to `main`, after a merge |

Evidence:
- Successful run on `main`, all eight jobs including publish:
  [run 50656642123](https://github.com/MaxHusseinChreif/request-observer/actions/runs/50656642123) (commit `dbddc5d`).
- **Failed check example**: pull request [#19](https://github.com/MaxHusseinChreif/request-observer/pull/19) introduces a lint
  error on purpose. `quality` fails, `test` and `build` never run, and the merge is blocked. Output
  in [`evidence.md`](evidence.md#ci-failed-check-example).
- Real failure on `main`: the very first publish failed with a registry `unknown blob` error
  ([run 50521271546, attempt 1](https://github.com/MaxHusseinChreif/request-observer/actions/runs/50521271546/attempts/1)); re-running the job
  succeeded. Since [#15](https://github.com/MaxHusseinChreif/request-observer/pull/15), `publish` retries `docker push` three times with a growing wait.

## Containerization & delivery

- [`Dockerfile`](Dockerfile): multi-stage build with `uv` and a locked dependency set
  (`uv sync --frozen`), Python 3.12 slim runtime, non-root user (uid 10001), `HEALTHCHECK` on
  `/health`, commit SHA baked in as `APP_VERSION` and as an OCI label.
- Published image: `ghcr.io/maxhusseinchreif/request-observer:<full commit SHA>`, public package,
  no `latest`. Latest `main`: `ghcr.io/maxhusseinchreif/request-observer:dbddc5d74412680852ed4254338e4ef5d67e38fb`.
- [`compose.yaml`](compose.yaml): the app behind Nginx; only Nginx publishes a port (8080), the app
  can be scaled (`--scale app=2`), `/metrics` is blocked at the proxy. Health check through the
  proxy: [`docs/evidence/compose/02-health-through-nginx.txt`](docs/evidence/compose/02-health-through-nginx.txt).
- The same SHA image runs in all three environments: Compose (`IMAGE_TAG`), Kubernetes
  (`k8s/kustomization.yaml`) and the Ansible host (`app_image_tag`).

## Kubernetes

- Manifests in [`k8s/`](k8s/): Namespace, ConfigMap, Deployment (2 replicas, readiness and
  liveness probes with different timings, requests and limits), NodePort Service; Kustomize sets the
  image SHA in one place.
- Runbook with every command: [`docs/notes/kubernetes.md`](docs/notes/kubernetes.md).
- Evidence ([`docs/evidence/k8s/`](docs/evidence/k8s/)):
  [two Pods running](docs/evidence/k8s/02-two-pods-running.txt),
  [Service reaches both instances](docs/evidence/k8s/03-service-access-two-instances.txt),
  [deleted Pod is recreated](docs/evidence/k8s/04-pod-deleted-recreated.txt),
  [ConfigMap change visible after restart](docs/evidence/k8s/05-configmap-change-visible.txt),
  [probes](docs/evidence/k8s/06-probes-describe.txt),
  [readiness failure](docs/evidence/k8s/07-readiness-failure.txt),
  [liveness failure](docs/evidence/k8s/08-liveness-failure.txt).

## Observability & monitoring

Metrics exposed by the app on `/metrics` (route templates as labels, bounded cardinality):
`observer_http_requests_total`, `observer_http_request_duration_seconds` (histogram),
`observer_http_requests_failed_total` (status ≥ 400), `observer_category_requests_total`.

PromQL behind the dashboard panels (`/health` excluded, see
[`docs/CONTRACTS.md`](docs/CONTRACTS.md#5-alert)):

| Question | Query |
|---|---|
| Request rate | `sum by (route) (rate(observer_http_requests_total{route!="/health"}[1m]))` |
| Error rate (%) | `100 * (sum(rate(observer_http_requests_failed_total{route!="/health"}[5m])) or vector(0)) / sum(rate(observer_http_requests_total{route!="/health"}[5m]))` |
| p95 latency | `histogram_quantile(0.95, sum by (le) (rate(observer_http_request_duration_seconds_bucket{route!="/health"}[5m])))` |
| Requests by category | `sort_desc(sum by (category) (increase(observer_category_requests_total[15m])))` |
| Failed requests by status | `sum by (status) (rate(observer_http_requests_failed_total[5m]))` |
| Replicas scraped | `up{job="request-observer"}` |

- Alert `ObserverHighErrorRate` ([`monitoring/prometheus/alerts.yml`](monitoring/prometheus/alerts.yml)):
  more than 5% failed requests over 5 minutes, only when user traffic is above 0.1 req/s, for
  5 minutes. 5% is a 95% success objective; `for: 5m` ignores short spikes; the traffic guard avoids
  alerts on 1 failure out of 2 requests. Unit tests with `promtool test rules`:
  [`docs/evidence/alert/01-promtool-test.txt`](docs/evidence/alert/01-promtool-test.txt).
- **Triggered alert**: quiet below the traffic guard, pending then firing at 20% errors, resolved
  after traffic stops: [`docs/evidence/grafana/04-alert-live-evaluation.txt`](docs/evidence/grafana/04-alert-live-evaluation.txt).
- Dashboard and screenshots: [`docs/evidence/grafana/`](docs/evidence/grafana/).

## Infrastructure as Code

- **Terraform** ([`terraform/`](terraform/), note [`docs/notes/terraform.md`](docs/notes/terraform.md)):
  `hashicorp/kubernetes` provider; declares the namespace, a `ResourceQuota` and a `LimitRange`
  sized for the 2-replica Deployment. Evidence: [fmt/init/validate](docs/evidence/terraform/01-fmt-init-validate.txt),
  [plan](docs/evidence/terraform/02-plan.txt), [apply](docs/evidence/terraform/03-apply.txt),
  [idempotency and overlap with `k8s/`](docs/evidence/terraform/05-idempotency-and-overlap.txt),
  [quota and limit range behaviour](docs/evidence/terraform/06-limitrange-quota-behaviour.txt).
- **Ansible** ([`ansible/`](ansible/)): configures a Debian/Ubuntu host with three roles:
  `deploy_user`, `docker` (Docker apt repository + Compose plugin), `app_stack`
  (`/srv/request-observer`, Compose file with the pinned image SHA, Nginx config, start with
  `community.docker.docker_compose_v2`). Evidence: [ansible-lint](docs/evidence/ansible/01-ansible-lint.txt),
  [syntax check](docs/evidence/ansible/02-syntax-check.txt),
  [real run, second run `changed=0`](docs/evidence/ansible/03-real-run-idempotent.txt).
- Terraform answers "what exists" (declared resources, plan before apply); Ansible answers "how a
  machine is configured" (ordered, idempotent tasks). Details in
  [`docs/architecture.md`](docs/architecture.md#4-infrastructure-as-code).

## Application enhancement

**Request categories with input validation.** `POST /requests` accepts an optional
`{"category": "..."}` body. No body means `general`. The value is trimmed and lower-cased, limited
to 32 characters, and must be in `ALLOWED_CATEGORIES` (set by Compose or the Kubernetes ConfigMap),
otherwise HTTP 422 lists the allowed values. `/stats` adds counts per category and `/info` shows
the allowed list. Full contract: [`docs/CONTRACTS.md`](docs/CONTRACTS.md#3-enhancement--request-categories-with-input-validation).

Tests ([`tests/`](tests/)): normalisation, unknown and invalid categories, malformed JSON, counts
only for accepted requests, configuration read at call time, plus the metrics tests. 22 tests,
100% coverage: [`docs/evidence/app/01-pytest-coverage.txt`](docs/evidence/app/01-pytest-coverage.txt),
example requests: [`docs/evidence/app/02-category-requests.txt`](docs/evidence/app/02-category-requests.txt).

## Reproducibility

Prerequisites: Python 3.12, [uv](https://docs.astral.sh/uv/), Docker Desktop (with Kubernetes for
the Kubernetes part), Terraform 1.x for the Terraform part.

```powershell
# Setup and checks (same as CI)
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

Docker Compose (app behind Nginx, then the monitoring stack):

```powershell
Copy-Item .env.example .env                     # then set GRAFANA_ADMIN_PASSWORD in .env
docker compose up -d --build
curl.exe -i http://localhost:8080/health        # 200 {"status":"ok"} through Nginx
curl.exe -i http://localhost:8080/metrics       # 403, blocked at the proxy
docker compose --profile observability up -d --scale app=2
uv run python scripts/traffic.py --rps 5 --error-ratio 0.2 --duration 600
# Prometheus http://localhost:9090 (Alerts), Grafana http://localhost:3000 (dashboard "Request Observer")
docker compose --profile observability down
```

Kubernetes (Docker Desktop, context `docker-desktop`):

```powershell
terraform -chdir=terraform init
terraform -chdir=terraform apply                # namespace, quota, limit range
kubectl apply -k k8s/
kubectl -n request-observer rollout status deployment/request-observer
.\k8s\start-nodeport-relay.ps1                  # kind mode only: exposes NodePort 30080 on localhost
curl.exe http://localhost:30080/info
```

Validation of the infrastructure code:

```powershell
terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform validate
docker run --rm -v "${PWD}/monitoring/prometheus:/work" -w /work --entrypoint promtool prom/prometheus:v3.17.0 test rules tests/alerts_test.yml
# Ansible runs on Linux (or WSL / a container): commands in docs/notes/runtime-observability-ansible.md
```

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness check, returns `{"status": "ok"}` |
| GET | `/info` | Service metadata: version, environment, instance, allowed categories |
| POST | `/requests` | Increments the in-memory counter; optional `{"category": "..."}` body |
| GET | `/stats` | Current request count, counts per category, instance metadata |
| GET | `/metrics` | Prometheus metrics (blocked at the Nginx proxy) |

## About the in-memory counter

The counter lives in process memory: each instance (container or Pod) has its own value, and it
resets on restart. With two replicas behind a load balancer, different instances report different
counts. On Kubernetes, 9 requests through the NodePort ended as 5 on one Pod and 4 on the other
([evidence](docs/evidence/k8s/03-service-access-two-instances.txt)); Compose shows the same with
`--scale app=2` ([evidence](docs/evidence/compose/04-scale-two-instances.txt)). This is intentional:
sharing the counter (Redis or a database) is out of scope. Prometheus solves the "total" question
instead: `sum(observer_http_requests_total)` adds the counters of all replicas.
