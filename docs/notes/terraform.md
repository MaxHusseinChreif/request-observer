# Terraform — team Kubernetes boundary

Owner: Hussein Chreif. Code: [`terraform/`](../../terraform). Evidence: [`docs/evidence/terraform/`](../evidence/terraform).

## What it does

Terraform declares the **boundary** the team's workload runs in, on the Kubernetes cluster
(Docker Desktop locally):

| Resource | Name | Purpose |
|---|---|---|
| `kubernetes_namespace_v1` | `request-observer` | the team namespace (isolation, a scope for quota and RBAC) |
| `kubernetes_resource_quota_v1` | `team-quota` | total caps for the namespace: 10 Pods, requests 1 CPU / 1Gi, limits 2 CPU / 2Gi, 5 Services, 10 ConfigMaps |
| `kubernetes_limit_range_v1` | `team-limits` | per-container defaults (requests 50m/64Mi, limits 250m/256Mi) and maximum (500m/512Mi) |
| `local_file` (optional) | `terraform/generated/inventory.yml` | example Ansible inventory rendered from Terraform values (the course workshop pattern), git-ignored |

The workload itself (ConfigMap, Deployment, Service) lives in [`k8s/`](../../k8s), applied with
`kubectl apply -k k8s/`.

## Decisions and trade-offs

- **Provider `hashicorp/kubernetes` (~> 3.6)** configured from a kubeconfig file and context
  (`config_path`, default `~/.kube/config`; `config_context`, default `docker-desktop`). No
  credentials in the repository: they stay in the user's kubeconfig. The course workshop used
  OpenTofu with the `local` provider; this code is OpenTofu-compatible (`tofu init/validate`
  work the same) and also includes the `local_file` inventory to mirror the workshop.
- **Sizing.** The Deployment runs 2 replicas × (requests 50m/64Mi, limits 250m/256Mi). During a
  rolling update with `maxSurge: 1` there are 3 Pods: 150m/192Mi requested, 750m/768Mi limits.
  The quota (1 CPU / 1Gi requests, 2 CPU / 2Gi limits, 10 Pods) fits that with headroom for a
  scale-up demo, but stops a runaway (e.g. `replicas: 50`).
- **Why a LimitRange next to the quota.** Once a quota on CPU/memory exists, Kubernetes
  **rejects** any Pod that doesn't declare requests/limits. The LimitRange injects defaults, so a
  forgotten `resources:` block doesn't break a deploy, and caps each container at 500m/512Mi.
- **Namespace declared twice (known trade-off).** Terraform owns the boundary; `k8s/` owns the
  workload, and `k8s/namespace.yaml` also declares the Namespace so `kubectl apply -k k8s/` works on
  its own (e.g. on a fresh cluster without Terraform). To avoid the tools fighting:
  - the provider ignores kubectl's `last-applied-configuration` annotation (`ignore_annotations`);
  - Terraform declares the same labels as the manifest (`app.kubernetes.io/name`, `part-of`), so a
    `kubectl apply` produces **no drift** in `terraform plan` (tested, see evidence 05);
  - order: `terraform apply` first, then `kubectl apply -k k8s/`. If kubectl created the namespace
    first, `terraform apply` fails with "already exists" → `terraform import kubernetes_namespace_v1.team request-observer`.
  - Danger to know: `terraform destroy` deletes the namespace **and everything in it** (the
    workload too).
- **State.** Local state (`terraform.tfstate`, git-ignored). For a team on a shared cluster we
  would use a remote backend with locking (S3 + DynamoDB, GitLab/HTTP backend, Terraform Cloud).
  CI runs `init -backend=false`: it validates the code without any state or cluster.
- **Lock file committed** (`.terraform.lock.hcl`, hashes for Linux, Windows and macOS) so CI and
  every laptop use the exact same provider builds; CI uses `-lockfile=readonly` so it can't drift.

## Terraform vs Ansible (what to say in the defence)

| | Terraform | Ansible |
|---|---|---|
| Purpose | **Resource lifecycle**: create / update / destroy infrastructure objects | **Host configuration**: what is installed and configured *inside* a machine |
| Model | Declarative desired state + a **state file**; `plan` shows the diff before `apply` | Ordered tasks that must be idempotent; no state file, checks the host on every run |
| In this project | Kubernetes boundary: Namespace + ResourceQuota + LimitRange | Linux deploy host: `deploy` user, Docker + Compose, `/srv/request-observer`, Compose file, start the stack |
| Analogy | builds / reserves the apartment | furnishes it and moves the app in |

They meet in our repo too: Terraform can render the inventory Ansible uses (`generated/inventory.yml`).

## How to run and demo (PowerShell, Docker Desktop with Kubernetes)

```powershell
cd terraform
terraform fmt -check -recursive        # formatting (no output = OK)
terraform init -backend=false          # download pinned providers, no backend
terraform validate                     # "Success! The configuration is valid."
terraform init                         # local state, to actually apply
terraform plan                         # 4 to add (namespace, quota, limit range, inventory file)
terraform apply
kubectl get ns request-observer --show-labels
kubectl -n request-observer describe resourcequota team-quota
kubectl -n request-observer describe limitrange team-limits
terraform plan                         # second run: "No changes" (idempotent)
```

LimitRange in action (evidence 06):
```powershell
kubectl -n request-observer run lr-demo --image=busybox:1.37 --restart=Never --command -- sleep 30
kubectl -n request-observer get pod lr-demo -o jsonpath='{.spec.containers[0].resources}'
# {"limits":{"cpu":"250m","memory":"256Mi"},"requests":{"cpu":"50m","memory":"64Mi"}}
# A container with limits.cpu=1 is rejected: "maximum cpu usage per Container is 500m, but limit is 1"
```

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Error: ... context "docker-desktop" does not exist` | Kubernetes not enabled in Docker Desktop, or another context name | enable Kubernetes; `kubectl config get-contexts`; set `config_context` in `terraform.tfvars` |
| `namespaces "request-observer" already exists` | `kubectl apply -k k8s/` ran before Terraform | `terraform import kubernetes_namespace_v1.team request-observer` |
| Pods `Forbidden: exceeded quota` | Deployment scaled or resources raised beyond the quota | lower replicas/resources, or raise the quota in `variables.tf` (reviewed change) |
| Pods `Forbidden: maximum cpu usage per Container` | container limit above the LimitRange max | respect 500m/512Mi or change the LimitRange |
| CI `fmt -check` fails | unformatted `.tf` file | `terraform fmt -recursive` and commit |
| CI init fails with lock file error | provider version changed without updating the lock | `terraform providers lock -platform=linux_amd64 -platform=windows_amd64 -platform=darwin_arm64 -platform=darwin_amd64` |

## Likely defence questions

1. **Why Terraform for the namespace and not just YAML?** Terraform manages the lifecycle with a
   state and a `plan` diff before any change, reviewable in a PR; the boundary (quota, limits) is
   platform policy, separate from the app manifests the developers change often.
2. **What does `init -backend=false` prove, and what doesn't it?** Providers download and the code
   is syntactically and type-valid. It doesn't contact the cluster: only `plan`/`apply` do.
3. **What is the state file, and why isn't it in Git?** Terraform's record of what it manages
   (IDs, attributes). It can contain sensitive values and must not be edited concurrently: a
   team uses a remote backend with locking.
4. **Why a LimitRange if the Deployment already sets resources?** Safety net: with a CPU/memory
   quota, Pods without requests/limits are rejected; the LimitRange supplies defaults and caps
   each container.
5. **What happens if someone sets `replicas: 20`?** The quota allows 10 Pods, so the ReplicaSet
   creates 10 and the rest are refused (`exceeded quota: team-quota ... pods`); the Deployment
   stays partially available and `kubectl describe rs` / events show why.
6. **Terraform and `kubectl` both declare the Namespace. Problem?** Known trade-off: same object,
   two owners. We prevent drift (ignored annotation, same labels), apply Terraform first, and know
   `terraform destroy` removes the namespace and its workload.
7. **How would you run this against the course cluster?** Change `config_path`/`config_context`
   (tfvars, not committed), use a remote backend, run `plan` in CI and `apply` after approval.
8. **Terraform or Ansible to install Docker on a VM?** Ansible (host configuration). Terraform
   would create the VM itself.
9. **Why pin the provider and commit the lock file?** Reproducibility: the same provider build
   everywhere; upgrades become explicit, reviewed changes.
10. **What does `terraform plan` show after `kubectl apply -k k8s/`?** "No changes": we tested it
    (evidence 05) after making Terraform declare the same labels and ignore kubectl's annotation.
