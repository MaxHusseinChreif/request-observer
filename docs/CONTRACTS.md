# Shared interface contract

This file is the **single source of truth** for every name, port, label and path that more than one
area depends on. Code against this file, not against each other's branches. A change to the contract
is made by a PR to this file first (owner: Hussein Chreif), then implemented.

## 1. Service

| Item | Value |
|---|---|
| Service name | `request-observer` |
| Container port | `8000` |
| Python | 3.12 |
| Dependency manager | `uv` (`uv.lock` is committed; CI uses `uv sync --frozen`) |
| Lint / format | `ruff` (line length 100) — `ruff format --check .` then `ruff check .` |
| Type check | `mypy app` |
| Tests | `pytest` (+ `pytest-cov`) |

## 2. Environment variables

| Variable | Values | Default | Set by |
|---|---|---|---|
| `APP_VERSION` | commit SHA | `dev` | Docker build arg `APP_VERSION` (CI passes the full commit SHA) |
| `APP_ENVIRONMENT` | `local` \| `compose` \| `kubernetes` | `local` | Compose file / Kubernetes ConfigMap |
| `ALLOWED_CATEGORIES` | comma-separated list | `general,web,mobile,api` | Compose file / Kubernetes ConfigMap |

Configuration is read at request time from the environment (so tests can use `monkeypatch.setenv`).
In Kubernetes, env vars are injected only when a container starts: a ConfigMap change needs
`kubectl rollout restart`.

## 3. Enhancement — request categories with input validation

### `POST /requests`
- Optional JSON body: `{"category": "<string>"}`.
- No body (or empty body) → category `general`. `general` is **always** allowed, even if it is not
  listed in `ALLOWED_CATEGORIES` (keeps the starter behaviour and tests).
- The category is trimmed and lower-cased. Max length after trimming: **32** characters.
- It must be in `ALLOWED_CATEGORIES` (also normalised) or be `general`, otherwise **HTTP 422**.
- Malformed JSON, wrong type (`{"category": 5}`), empty string or too long → **HTTP 422**.

```http
POST /requests                                   -> 200
{"count": 1, "served_by": "request-observer-7d9-abcde", "category": "general", "category_count": 1}

POST /requests  {"category": "  WEB "}           -> 200
{"count": 2, "served_by": "request-observer-7d9-abcde", "category": "web", "category_count": 1}

POST /requests  {"category": "sports"}           -> 422
{"detail": "category 'sports' is not allowed; allowed: general, web, mobile, api"}
```

### `GET /stats`
Keeps `request_count`, `instance`, `version`, `environment`; adds `by_category`:
```json
{"request_count": 2, "instance": "request-observer-7d9-abcde", "version": "3f9c2a1...",
 "environment": "kubernetes", "by_category": {"general": 1, "web": 1}}
```

### `GET /info`
Keeps `service`, `version`, `environment`, `instance`; adds `allowed_categories`:
```json
{"service": "request-observer", "version": "3f9c2a1...", "environment": "kubernetes",
 "instance": "request-observer-7d9-abcde", "allowed_categories": ["general", "web", "mobile", "api"]}
```

Counters (total and per category) live **in process memory**: each replica has its own values and
they reset on restart. This is intentional (no database/Redis in scope).

## 4. Metrics — `GET /metrics` (Prometheus text format, `prometheus-client`)

| Metric | Type | Labels | Meaning |
|---|---|---|---|
| `observer_http_requests_total` | Counter | `method`, `route`, `status` | every HTTP request |
| `observer_http_request_duration_seconds` | Histogram | `method`, `route` | request duration; buckets `0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5` |
| `observer_http_requests_failed_total` | Counter | `method`, `route`, `status` | status ≥ 400, or unhandled exception (counted as `500`) |
| `observer_category_requests_total` | Counter | `category` | accepted `POST /requests` per category (business metric) |

Rules:
- `route` is the **route template** (e.g. `/requests`), never the raw URL → bounded cardinality.
  Unknown paths → `route="unmatched"`.
- `/metrics` itself is **not** instrumented.
- No high-cardinality labels (no user input, no IDs, no instance in app labels — Prometheus adds
  `instance` itself when scraping).
- **Failed = status ≥ 400.** The course defines error rate as 5xx / all. We deliberately include 4xx:
  in this service a 4xx burst is real user impact (e.g. a bad `ALLOWED_CATEGORIES` rollout rejects a
  category clients use), and it lets us run a controlled alert test without injecting fake 5xx.
  The `status` label keeps 4xx and 5xx separable; the dashboard shows them as separate series.

Sample:
```
observer_http_requests_total{method="POST",route="/requests",status="200"} 41.0
observer_http_requests_total{method="POST",route="/requests",status="422"} 9.0
observer_http_requests_failed_total{method="POST",route="/requests",status="422"} 9.0
observer_http_request_duration_seconds_bucket{le="0.005",method="POST",route="/requests"} 47.0
observer_http_request_duration_seconds_bucket{le="+Inf",method="POST",route="/requests"} 50.0
observer_http_request_duration_seconds_count{method="POST",route="/requests"} 50.0
observer_category_requests_total{category="web"} 12.0
```

## 5. Alert

File `monitoring/prometheus/alerts.yml`, group `request-observer`, alert `ObserverHighErrorRate`:
```yaml
expr: |
  (
    sum(rate(observer_http_requests_failed_total{route!="/health"}[5m]))
    / sum(rate(observer_http_requests_total{route!="/health"}[5m]))
  ) > 0.05
  and sum(rate(observer_http_requests_total{route!="/health"}[5m])) > 0.1
for: 5m
labels:
  severity: warning
```
Threshold reasoning: 5% ≈ a 95% success objective; `for: 5m` filters short spikes; the
`> 0.1 req/s` guard avoids alerting on 1 failure out of 2 requests. Unit test:
`monitoring/prometheus/tests/alerts_test.yml` (`promtool test rules`).

**`/health` is excluded from all three rates** (and from every dashboard panel). The Compose health
checks and the Kubernetes probes call it every few seconds: with 2 replicas that alone is about
0.2 req/s, above the traffic guard, so a handful of user errors would fire the alert, and the health
200s would dilute the ratio. Found in review of the alert PR (reproduced live: 22 rejected requests
in 7 minutes fired the old rule); the promtool case `health_checks_do_not_make_a_few_errors_fire`
keeps it fixed.

## 6. Ports and runtime

| Component | Host port | Internal |
|---|---|---|
| Nginx (reverse proxy) | `8080` | `80` → `app:8000` |
| App | not published in Compose | `8000` |
| Prometheus | `9090` | scrapes `app:8000` on the Compose network |
| Grafana | `3000` | datasource `http://prometheus:9090` |

- `docker compose up -d` starts **app + Nginx** only.
- `docker compose --profile observability up -d` adds Prometheus + Grafana.
- Nginx denies `/metrics` from outside (`location = /metrics { deny all; }`).
- Grafana admin password comes from `.env` (git-ignored); `.env.example` holds placeholders only.
- Health check through the proxy: `curl -i http://localhost:8080/health` → `200 {"status":"ok"}`.

## 7. Container image

| Item | Value |
|---|---|
| Registry image | `ghcr.io/maxhusseinchreif/request-observer:<full commit SHA>` |
| Tags | immutable commit SHA only — **no `latest`** |
| Published | only by the `publish` job, only after a merge to `main` |
| Label | `org.opencontainers.image.source=https://github.com/MaxHusseinChreif/request-observer` |
| Local tag | `request-observer:local` |
| User | non-root (uid `10001`) |

## 8. Kubernetes

| Object | Name / value |
|---|---|
| Namespace | `request-observer` |
| Common labels | `app.kubernetes.io/name: request-observer`, `app.kubernetes.io/part-of: cicd-final-project` |
| ConfigMap | `request-observer-config` — `APP_ENVIRONMENT=kubernetes`, `ALLOWED_CATEGORIES=general,web,mobile,api` |
| Deployment | `request-observer`, 2 replicas, container `app`, port name `http` 8000 |
| Probes | readiness + liveness `GET /health` on `http`, **different timings** (liveness more tolerant) |
| Resources | requests `cpu 50m / memory 64Mi`, limits `cpu 250m / memory 256Mi` |
| Service | `request-observer`, type `NodePort`, port `80` → `http`, nodePort `30080` |
| Image tag | set once in `k8s/kustomization.yaml` (`images:`) |

Why NodePort for the demo: `kubectl port-forward svc/...` tunnels to **one** Pod, so it cannot show
load balancing across the two replicas; NodePort goes through kube-proxy and spreads connections.

## 9. Infrastructure as Code

- **Terraform** (`terraform/`): provider `hashicorp/kubernetes` configured from variables
  `config_path` (default `~/.kube/config`) and `config_context` (default `docker-desktop`); declares the namespace
  (variable `namespace`, default `request-observer`), a `ResourceQuota` and a `LimitRange` sized so
  the 2-replica Deployment fits. OpenTofu-compatible. Validation:
  `terraform fmt -check`, `terraform init -backend=false`, `terraform validate`.
  Terraform owns the boundary (namespace/quota); `k8s/` owns the workload. Both declare the
  Namespace object — a documented trade-off.
- **Ansible** (`ansible/`): generic Debian/Ubuntu host; roles `deploy_user`, `docker`, `app_stack`;
  app directory `/srv/request-observer`; production Compose file pulls
  `ghcr.io/maxhusseinchreif/request-observer:{{ app_image_tag }}`. Validation:
  `ansible-lint ansible/`, `ansible-playbook -i ansible/inventory.example.yml ansible/site.yml --syntax-check`.
