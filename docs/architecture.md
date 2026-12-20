# Architecture

Four views of the same system: how a change is delivered, how it runs with Compose, how it runs on
Kubernetes, and how infrastructure is declared. Names, ports and labels are defined in
[`CONTRACTS.md`](CONTRACTS.md).

## 1. Delivery flow (from a branch to a published image)

```mermaid
flowchart LR
    dev["Developer<br/>feature branch<br/>feat/ fix/ infra/ docs/"] --> pr["Pull request<br/>template + CODEOWNERS<br/>review"]
    pr --> ci
    subgraph ci["CI workflow (.github/workflows/ci.yml)"]
        direction LR
        q["quality<br/>ruff, mypy"] --> t["test<br/>pytest + coverage"]
        qt["quality-terraform<br/>fmt, validate"] --> t
        t --> b["build<br/>docker build<br/>smoke test /health"]
        b --> p["publish<br/>only on push to main"]
    end
    pr -- "approved + checks green<br/>merge commit" --> main[("protected main")]
    main --> ci
    p --> reg[("GHCR<br/>request-observer:&lt;full commit SHA&gt;")]
    reg --> compose["Docker Compose<br/>IMAGE_TAG=&lt;SHA&gt;"]
    reg --> k8s["Kubernetes<br/>kustomization newTag"]
    reg --> host["Ansible host<br/>app_image_tag"]
```

- `main` is protected: pull request required, 1 approval, code-owner review, stale approvals
  dismissed, conversations resolved, required checks `quality`, `quality-terraform`, `test`,
  `build` (branch must be up to date), no force push, no deletion, rules apply to admins too.
- On a pull request the workflow runs everything except `publish`. After the merge, the same jobs
  run on `main` and `publish` pushes the image tagged with the merge commit SHA. There is no
  `latest`: every environment names the exact commit it runs.
- The image carries the SHA inside it too (`APP_VERSION` build argument), so `GET /info` proves
  which commit is running.

## 2. Runtime with Docker Compose

```mermaid
flowchart LR
    user["Client / traffic.py"] -- "localhost:8080" --> nginx["Nginx<br/>reverse proxy<br/>/metrics denied (403)"]
    nginx -- "app:8000<br/>Docker DNS, re-resolved" --> app1["app replica 1"]
    nginx --> app2["app replica 2"]
    subgraph obs["profile: observability"]
        prom["Prometheus :9090<br/>DNS service discovery on 'app'<br/>alerts.yml"]
        graf["Grafana :3000<br/>provisioned datasource + dashboard"]
    end
    prom -- "scrape /metrics<br/>every replica" --> app1
    prom --> app2
    graf -- PromQL --> prom
```

- Only Nginx publishes an application port, so `/metrics` cannot be reached from the host;
  Prometheus reads it on the internal network.
- Prometheus finds each replica as its own target, so `up` shows both and nothing is averaged away.
- The counter is in process memory: each replica has its own count (see README).

## 3. Runtime on Kubernetes (Docker Desktop)

```mermaid
flowchart TB
    tf["Terraform<br/>Namespace + ResourceQuota + LimitRange"] --> ns
    kz["kubectl apply -k k8s/<br/>Kustomize sets the image SHA"] --> ns
    subgraph ns["namespace request-observer"]
        cm["ConfigMap<br/>request-observer-config<br/>APP_ENVIRONMENT, ALLOWED_CATEGORIES"]
        dep["Deployment request-observer<br/>2 replicas, requests 50m/64Mi, limits 250m/256Mi"]
        pod1["Pod 1<br/>readiness + liveness on /health"]
        pod2["Pod 2<br/>readiness + liveness on /health"]
        svc["Service NodePort<br/>80 -> 8000, nodePort 30080"]
        cm -. "env at container start" .-> pod1
        cm -. "env at container start" .-> pod2
        dep --> pod1
        dep --> pod2
        svc --> pod1
        svc --> pod2
    end
    win["Windows localhost:30080"] -- "relay container<br/>(kind mode does not publish NodePorts)" --> svc
```

- Readiness removes a Pod from the Service endpoints without restarting it; liveness restarts the
  container. Different timings: liveness is more tolerant, so a slow Pod is taken out of traffic
  before it is killed.
- ConfigMap values are injected as environment variables, read when a container starts: a change
  needs `kubectl rollout restart` (demonstrated through the API with the `iot` category).
- NodePort goes through kube-proxy and spreads connections over both Pods;
  `kubectl port-forward` would tunnel to a single Pod.

## 4. Infrastructure as Code

```mermaid
flowchart LR
    subgraph terraform["Terraform (terraform/)"]
        prov["provider hashicorp/kubernetes<br/>config_path + config_context"]
        res["Namespace<br/>ResourceQuota<br/>LimitRange"]
        inv["local_file: example Ansible inventory<br/>(terraform/generated/, git-ignored)"]
        prov --> res
    end
    subgraph ansible["Ansible (ansible/)"]
        site["site.yml"] --> r1["deploy_user"]
        site --> r2["docker<br/>Docker apt repo + compose plugin"]
        site --> r3["app_stack<br/>/srv/request-observer<br/>compose with app_image_tag + nginx.conf"]
    end
    res --> cluster[("Kubernetes cluster")]
    r3 --> vm[("Debian/Ubuntu host")]
    inv -. "inventory format" .-> site
```

| | Terraform | Ansible |
|---|---|---|
| Question it answers | What exists? (declared resources, state, plan before apply) | How is a machine configured? (ordered, idempotent tasks) |
| Here it manages | The namespace boundary: quota and default limits | A Linux host: deploy user, Docker, the Compose stack |
| Proof of idempotency | Second `terraform plan`: no changes | Second run: `changed=0` |

Terraform owns the boundary, `k8s/` owns the workload. Both declare the Namespace object: Terraform
must create it before the quota, and `kubectl apply -k` must work on its own. They set the same
name and labels, so neither shows drift; this overlap is a documented trade-off.

## 5. Security choices (summary)

- Container runs as non-root (uid 10001); image tags are immutable SHAs.
- Workflow token is read-only by default; only `publish` gets `packages: write`.
- No secrets in Git: `.env` is ignored, `.env.example` has empty placeholders, Grafana refuses to
  start without an admin password.
- `/metrics` is blocked at the proxy; Prometheus and Grafana are local and private.
