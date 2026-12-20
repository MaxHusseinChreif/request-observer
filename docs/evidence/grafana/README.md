# Monitoring evidence (Prometheus, Grafana, alert)

Recorded 2026-12-20 on a local machine with the published image
`ghcr.io/maxhusseinchreif/request-observer:f37f573061d1099ac0db964214b6097786727b35`
(latest `main`, categories + metrics + alert), 2 app replicas behind Nginx:

```powershell
$env:IMAGE_TAG = "f37f573061d1099ac0db964214b6097786727b35"
docker compose --profile observability up -d --no-build --scale app=2
uv run python scripts/traffic.py --rps 5 --error-ratio 0.2 --duration 540
```

| File | Shows |
|---|---|
| [01-prometheus-targets.png](01-prometheus-targets.png) | Prometheus finds both replicas through DNS service discovery; both targets UP |
| [02-grafana-dashboard.png](02-grafana-dashboard.png) | Provisioned dashboard with real traffic: request rate, error rate against the 5% threshold, failed requests by status, p50/p95 latency, requests by category, replicas UP |
| [03-prometheus-alert-firing.png](03-prometheus-alert-firing.png) | `ObserverHighErrorRate` FIRING in the Prometheus UI |
| [04-alert-live-evaluation.txt](04-alert-live-evaluation.txt) | Alert state every 30-60 s through three phases: quiet at low traffic, pending then firing at 20% errors, resolved after traffic stops |

How to read the dashboard screenshot:
- Before 13:39 only a few rejected requests were sent (phase 1 of the alert log). The error-rate
  panel shows 100%, yet the alert stays quiet: user traffic was 0.06 req/s, under the 0.1 req/s floor.
- From 13:39 the traffic script sends 5 req/s with 20% rejected categories (HTTP 422). The error
  rate settles near 19-20%, well above the dashed 5% line, and only 422 appears in failed requests.
- `/health` is excluded from every panel and from the alert: the Compose health checks call it
  every 10 s per replica (about 0.2 req/s), which would dilute the ratio and fake traffic.

For the screenshots only, Grafana ran with read-only anonymous access through a temporary
override file outside the repository; the committed `compose.yaml` keeps login required.
