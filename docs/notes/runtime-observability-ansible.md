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
