# Application and metrics learning note

## Request categories

`POST /requests` accepts an optional JSON body. With no body, it uses `general`, preserving the
starter behavior. Pydantic validates the shape and type, trims and lowercases the category, and
rejects values outside 1–32 characters. The endpoint checks the current `ALLOWED_CATEGORIES`
environment variable and returns 422 for a category that is not allowed. `general` is always
allowed. Configuration is read at call time so a test can change it without reloading the module.

The total count and each category count are process-local memory protected by locks. Locks prevent
lost increments when requests run concurrently. `/stats` returns a copy of the category counts so
callers cannot mutate the internal dictionary. A rejected request changes neither count. Each
replica has separate values, and a restart clears them; Prometheus later collects a durable view
of traffic over time.

### Demo

```powershell
uv sync --frozen
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest --cov=app --cov-report=term-missing
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another PowerShell window:

```powershell
$webPayload = Join-Path $env:TEMP 'ro-web.json'
$badPayload = Join-Path $env:TEMP 'ro-sports.json'
Set-Content -LiteralPath $webPayload -Value '{"category":" WEB "}' -Encoding Ascii -NoNewline
Set-Content -LiteralPath $badPayload -Value '{"category":"sports"}' -Encoding Ascii -NoNewline
curl.exe -s -X POST http://localhost:8000/requests
curl.exe -s -X POST http://localhost:8000/requests -H "Content-Type: application/json" --data-binary "@$webPayload"
curl.exe -s -i -X POST http://localhost:8000/requests -H "Content-Type: application/json" --data-binary "@$badPayload"
curl.exe -s http://localhost:8000/stats
curl.exe -s http://localhost:8000/info
```

The first request is `general`, the second is normalized to `web`, and the third returns 422.
The stats count should be 2, with one request in each accepted category.

### Troubleshooting

| Symptom | Likely cause | Check and fix |
|---|---|---|
| All configured categories return 422 | `ALLOWED_CATEGORIES` has unexpected values | Inspect `/info`; set the comma-separated variable and restart the container |
| `/stats` resets to zero | The process restarted or traffic hit another replica | Inspect the instance hostname; use Prometheus for totals across replicas |
| A category with spaces fails | The input becomes empty after trimming | Send 1–32 non-space characters |
| A ConfigMap edit has no effect | Kubernetes injects env vars at container start | Run `kubectl rollout restart deployment/request-observer -n request-observer` |

## Self-check questions

1. **What does the category validator do?** It trims, lowercases, and enforces 1–32 characters;
   send mixed case or whitespace to verify the response, and empty input to verify 422.
2. **Why is `general` always accepted?** It keeps bodyless starter requests working even if the
   configured list omits it; send a bodyless POST with a list that excludes `general`.
3. **Why read environment variables at call time?** It makes configuration visible to each request
   and permits tests to use `monkeypatch`; change the variable in a test and call `/info` again.
4. **Why use a lock?** Concurrent increments can otherwise lose updates; compare accepted requests
   with the final count under concurrent load.
5. **Why does `/stats` return a copy?** It prevents callers from changing the internal dictionary;
   mutate a snapshot in a test and fetch a second snapshot.
6. **Why return 422?** The JSON is syntactically valid but its value violates the input contract;
   send an unknown category and check the response and unchanged stats.
7. **Why do counts reset?** They live in one process, without shared storage; restart and inspect
   `/stats` before sending new traffic.
8. **Why can two replicas show different counts?** Each Pod has its own memory; query both Pod
   instances and compare their `instance` and counts.
9. **How does the category list reach Kubernetes?** The ConfigMap supplies the environment variable
   at Pod startup; inspect the ConfigMap and restart Pods after an edit.
10. **How does this change fit CI?** A feature branch PR runs quality, test, and build before review;
    inspect each check and keep the immutable image publish step for merged `main`.

11. **Why use a dedicated Prometheus registry?** It isolates these four metrics from library
    defaults and lets tests inspect the exact samples; check `/metrics` for the four families.
12. **Why use route templates for labels?** Raw paths create a new time series for each typo or
    identifier, which can exhaust memory; request an unknown URL and look for `route="unmatched"`.
13. **Why skip `/metrics` in middleware?** A scrape should not inflate the app's traffic or error
    ratio; compare the request counter before and after a scrape.
14. **How are 422 errors represented?** They increment both HTTP requests and failed requests,
    with `status="422"`; send an unallowed category and inspect the two counters.
15. **Why use counter deltas in tests?** Prometheus counters are process-wide and keep growing;
    compare samples before and after one request rather than assuming a starting value of zero.

## Prometheus metrics

`/metrics` exposes four metric families from a dedicated registry: HTTP request count, request
duration, failed request count, and accepted category count. The two HTTP counters carry method,
route template, and status labels; the histogram carries method and route template. The histogram
buckets are fixed by the contract. These dimensions let us calculate total traffic, latency, and
error ratio without creating a separate series for each raw URL. Unknown URLs use `unmatched`.

The middleware skips `/metrics`, starts a monotonic timer before calling the app, and records the
status and elapsed time afterward. It counts every response with status at least 400 as failed.
For an unhandled exception it records status 500 as failed and re-raises, allowing the server's
normal error handling to continue. Only an accepted `POST /requests` increments the category
metric. Each process exports its own counters, and Prometheus combines instances with `sum(rate())`.

### Metrics demo

```powershell
uv sync --frozen
uv run ruff format --check .
uv run ruff check .
uv run mypy app scripts
uv run pytest --cov=app --cov-report=term-missing
docker build -t request-observer:local .
docker run --rm -d -p 8000:8000 --name ro request-observer:local
curl.exe -s -X POST http://localhost:8000/requests
curl.exe -s http://localhost:8000/metrics | Select-String observer_
docker stop ro
```

To generate a controlled error ratio through Nginx, run
`uv run python scripts/traffic.py --base-url http://localhost:8080 --rps 5 --error-ratio 0.3 --duration 900`.
It prints 2xx, 4xx, 5xx, and connection-error totals every ten seconds and at the end. Stop it
with Ctrl+C. An unallowed category supplies the 422 responses; if configuration changes to allow
that category, the error ratio will fall and the alert will not fire.

### Metrics troubleshooting

| Symptom | Likely cause | Check and fix |
|---|---|---|
| `/metrics` returns 404 | Running an image built before the metrics PR | Rebuild and redeploy the new image digest |
| No HTTP counter samples | No app request has created labeled samples yet | Send a request to `/health` or `/requests`, then scrape again |
| Unknown URLs create many series | Raw URL used as a label | Check the `unmatched` label in the middleware and tests |
| Error ratio stays at zero during the demo | The error category became allowed or Prometheus misses the app | Check `/info`, send a 422 request, then inspect Prometheus targets |

## Error-rate alert

The alert divides the five-minute rate of failed requests by the five-minute rate of all requests.
Above 5% means the service is missing a roughly 95% success objective. It also requires more than
0.1 requests per second, so one failure among a few overnight requests does not page the team.
The `for: 5m` timer keeps short spikes from firing: an alert moves from inactive to pending when
the expression first becomes true, then to firing if it stays true for five minutes. It returns
to inactive once the expression stops being true.

Here, failed means **every status at least 400**, although the course slide uses 5xx. A burst of
4xx can be user impact too: a bad `ALLOWED_CATEGORIES` ConfigMap rollout could reject a category
that clients use. Counting 4xx also makes the controlled traffic demo possible without fake 5xx.
The `status` label still lets a dashboard separate 4xx from 5xx.

The Prometheus rule unit test supplies synthetic counter series for a low error ratio, too little
traffic, a sustained high ratio, and recovery. Once the observability Compose profile exists,
run the live demo through Nginx:

```powershell
docker run --rm -v "${PWD}/monitoring/prometheus:/work" -w /work --entrypoint promtool prom/prometheus:v3.17.0 check rules alerts.yml
docker run --rm -v "${PWD}/monitoring/prometheus:/work" -w /work --entrypoint promtool prom/prometheus:v3.17.0 test rules tests/alerts_test.yml
docker compose --profile observability up -d
uv run python scripts/traffic.py --base-url http://localhost:8080 --rps 5 --error-ratio 0.3 --duration 900
```

Watch the Prometheus Alerts page: the rule should become pending, then firing after five minutes,
and resolve after errors stop. If it stays inactive, check that Prometheus is scraping the app,
loading the rule file, and receiving both request counter families. If it stays pending, the
condition may be dropping below the threshold before the five-minute timer completes.
