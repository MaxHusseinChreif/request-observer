# Runtime, observability and host configuration

Owner: Komayl Dbouk. This note grows with each PR: Compose + Nginx first, then Prometheus + Grafana,
then Ansible.

## 1. Compose + Nginx

```
client -> localhost:8080 -> nginx:80 -> app:8000 (one or more replicas)
```

### Run, verify, stop

```powershell
docker compose up -d --build
docker compose ps                               # app healthy, nginx up
curl.exe -i http://localhost:8080/health        # 200 {"status":"ok"}
curl.exe -i http://localhost:8080/metrics       # 403, blocked at the proxy
docker compose down
```

Run the exact image that CI published instead of a local build:

```powershell
$env:IMAGE="ghcr.io/maxhusseinchreif/request-observer"; $env:IMAGE_TAG="<full commit SHA>"
docker compose up -d --no-build
curl.exe http://localhost:8080/info             # "version" is the same SHA
Remove-Item Env:IMAGE, Env:IMAGE_TAG            # back to the local build
```

Show two replicas:

```powershell
docker compose up -d --scale app=2
1..6 | % { curl.exe -s http://localhost:8080/stats }   # two "instance" values, two counters
docker compose logs nginx --tail 6                     # upstream= shows the replica used
```

### Decisions and trade-offs

| Decision | Why | Cost |
|---|---|---|
| Only Nginx publishes a port | One entry point, so the `/metrics` block cannot be bypassed from the host | The app cannot be called directly when debugging; use `docker compose exec` |
| No `container_name` on `app` | Container names are unique, so a fixed name makes `--scale app=2` fail | Names are generated (`request-observer-app-1`) |
| `depends_on: service_healthy` | Nginx starts only once the app really answers, not just when its process exists | Startup takes a few seconds longer |
| Same file for local build and registry image | What we demo is what CI built and tested | Two variables to set |
| `/metrics` returns 403 | Metrics reveal routes, traffic and error rates. Prometheus reads `app:8000` directly | Metrics are not visible in a browser through Nginx |

### How Nginx finds the replicas

Docker's DNS server (`127.0.0.11`) returns one IP address per `app` container.

- With plain `server app:8000;`, Nginx resolves the name **once, at startup**. A replica added later
  gets no traffic until Nginx is reloaded. We tested this: 6 out of 6 requests still went to the
  first replica 25 seconds after scaling. Adding a `resolver` line alone does not change it.
- With `server app:8000 resolve;`, Nginx looks the name up again while running. It needs a `resolver`
  and a shared memory `zone`, so that all worker processes see the same list.
- `valid=2s` is how long an answer is kept. With `10s`, the first requests after scaling all went to
  the old replica. Two seconds costs a few more lookups to a local DNS server.

Limit: scaling is not perfectly seamless. While scaling down and up under constant requests, 1
request out of 150 got a 502, because Nginx can briefly keep the address of a removed container.

### Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `ports are not available` or an unexpected page on 8080 | Another program uses the port | `Get-NetTCPConnection -LocalPort 8080 -State Listen`, then stop that program |
| 502 Bad Gateway | The app is down or restarting | `docker compose ps`, then `docker compose logs app` |
| Nginx never starts | The app is not healthy, so `depends_on` is still waiting | `docker compose logs app` |
| Only one `instance` after scaling | `resolve` is missing, or the new replica is not ready | Check `nginx/nginx.conf` and `docker compose ps` |
| `nginx.conf` change has no effect | Nginx reads its config only at start or reload | `docker compose exec nginx nginx -t`, then `docker compose restart nginx` |
| The wrong image is running | `IMAGE` / `IMAGE_TAG` are still set in the shell, which overrides `.env` | `Remove-Item Env:IMAGE, Env:IMAGE_TAG` |

### Likely defence questions

1. **Why put Nginx in front of the app?** It gives one public entry point where we can block
   `/metrics`, set timeouts and spread traffic over replicas without changing the app. Check:
   `docker compose ps` shows a host port only on `nginx`.
2. **Why does `/stats` give different counts with two replicas?** The counter is in each process's
   memory and Nginx alternates between replicas. A shared total would need a store such as Redis,
   which is out of scope. Check: call `/stats` several times and compare `instance`.
3. **What is the difference between `expose` and `ports`?** `ports` opens a port on the host.
   `expose` only documents the port; containers on the same network could reach it anyway. Check:
   `curl.exe http://localhost:8000/health` fails while the stack is running.
4. **What happens if the app becomes unhealthy while running?** Compose marks it `unhealthy` but does
   not restart it: `restart: unless-stopped` reacts only when the process exits. Kubernetes liveness
   probes do restart a container that fails its check, which is one reason to use Kubernetes.

## 2. Prometheus + Grafana

```
prometheus -> every 15 s -> app replica 1 :8000/metrics
                         -> app replica 2 :8000/metrics
grafana    -> PromQL     -> prometheus:9090
```

The app only exposes its current counter values. Prometheus collects them every 15 seconds and keeps
the history. Grafana stores no metrics: it queries Prometheus and draws the result.

### Run, verify, stop

```powershell
Copy-Item .env.example .env                     # once, then set GRAFANA_ADMIN_PASSWORD in .env
docker compose --profile observability up -d --build
# http://localhost:9090/targets   request-observer targets are UP, one per replica
# http://localhost:9090/rules     ObserverHighErrorRate (needs alerts.yml)
# http://localhost:3000           Dashboards > Request Observer > Request Observer
docker compose --profile observability down     # add -v to also delete the stored data
```

Check the Prometheus config:

```powershell
docker run --rm -v "${PWD}/monitoring/prometheus:/etc/prometheus" --entrypoint promtool prom/prometheus:v3.17.0 check config /etc/prometheus/prometheus.yml
```

### Decisions and trade-offs

| Decision | Why | Cost |
|---|---|---|
| Compose profile `observability` | Plain `docker compose up` stays app + Nginx | The profile must also be given to `down` |
| `dns_sd_configs`, not `static_configs` | Every replica becomes its own target | A new replica appears after up to 15 s |
| Ports bound to `127.0.0.1` | Prometheus has no login, so it must not be reachable from the network | Remote access would need a tunnel or an authenticated proxy |
| Dashboard and datasource as files | Reviewed in Git and identical on every machine | Changes are made in the JSON, not saved in the UI |
| Grafana checks for its password at startup | No silent `admin/admin`, and the rest of the stack still runs without a `.env` | A small custom `entrypoint` |
| Retention of 2 days | Enough for a demo, little disk space | No long-term history |

### Why each replica is scraped separately

Each replica counts only its own requests. With a static `app:8000`, a scrape could reach replica 1 and
the next one replica 2, all stored as one series. The value would jump up and down, and `rate()`
reads every drop as a restart, so the result would be wrong. With DNS discovery each replica has its
own `instance` label, and `sum(rate(...))` adds them into the global view. Always `rate` first, then
`sum`. Kubernetes has the same situation with two Pods.

### Reading the dashboard

| Panel | Question it answers |
|---|---|
| Request rate by route | How much traffic is there, and where? |
| Error rate | Are we above the 5% alert threshold (dashed line)? |
| Failed requests by status | Is the client wrong (4xx) or the service broken (5xx)? |
| Latency p50 / p95 | How slow is a typical request, and a slow one? |
| Requests by category | Which categories are used? (business metric) |
| Replicas scraped | Can Prometheus read every replica? |

- `rate(x[5m])` is the average increase per second over the last 5 minutes.
- `or vector(0)` in the error rate shows 0% when nothing has failed yet. Without it the panel says
  "No data", because the failure counter does not exist before the first failure.
- `/health` is left out of traffic and latency: the container health check calls it every 10 seconds and
  would make latency look better than users see. The error rate leaves it out too, exactly like the
  alert: with 2 replicas the health checks alone are 0.2 req/s, which would dilute the ratio and
  satisfy the alert's 0.1 req/s traffic floor without any user traffic.
- `histogram_quantile` estimates p95 from the histogram buckets, so it is not an exact value.

### Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Grafana restarts, log says `set GRAFANA_ADMIN_PASSWORD in .env` | No `.env`, or an empty password | Create `.env`, then `up -d` again |
| New password in `.env` is refused | Grafana stores the password in its volume at the first start | `docker compose exec grafana grafana cli admin reset-admin-password <new>` |
| Target DOWN with `404 Not Found` | This app version has no `/metrics` | Rebuild the app from a `main` that has the metrics |
| Panels say "No data" | No traffic yet, or fewer than two scrapes | Send requests and wait about 30 seconds |
| An edited dashboard JSON does not show up | Grafana checks the files every 30 s | Wait, then reload the page; otherwise `docker compose restart grafana` |
| `ObserverHighErrorRate` is missing in `/rules` | `alerts.yml` was added after Prometheus started | `curl.exe -X POST http://localhost:9090/-/reload` |

### Likely defence questions

5. **Why does Prometheus bypass Nginx?** Nginx blocks `/metrics` and would send each scrape to a
   different replica. Prometheus is on the same network and reads each replica directly. Check:
   `/targets` lists container addresses, not `nginx`.
6. **Why pull metrics instead of the app pushing them?** The app does not need to know Prometheus
   exists, and a failed scrape is itself a signal (`up == 0`). Check: stop one replica and watch the
   targets page.
7. **Is the alert sent by Grafana?** No. Prometheus evaluates `alerts.yml` every 15 seconds; Grafana
   only draws the same ratio. We have no Alertmanager, so nobody is notified: the alert is visible on
   the Prometheus Alerts page.
