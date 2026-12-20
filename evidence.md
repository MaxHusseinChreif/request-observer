# Evidence

One place to find the proof for each deliverable. Command outputs and screenshots live in
`docs/evidence/<area>/`; every file there was recorded from a real run (dates inside the files).

| Deliverable | Evidence | Owner |
|---|---|---|
| CI pipeline, green run with every stage | [run 50656642123](https://github.com/MaxHusseinChreif/request-observer/actions/runs/50656642123) on `main` (quality, quality-terraform, quality-k8s, quality-ansible, quality-monitoring, test, build, publish) | Hussein Chreif |
| CI failed check example (merge blocked) | [below](#ci-failed-check-example) | Hussein Chreif |
| Registry image tagged with the commit SHA | `ghcr.io/maxhusseinchreif/request-observer:dbddc5d74412680852ed4254338e4ef5d67e38fb`, [package page](https://github.com/MaxHusseinChreif/request-observer/pkgs/container/request-observer) | Hussein Chreif |
| Application enhancement and tests | [pytest + coverage](docs/evidence/app/01-pytest-coverage.txt), [category requests](docs/evidence/app/02-category-requests.txt), [`/metrics`](docs/evidence/app/03-metrics-endpoint.txt) | Hussein Chalhoub |
| Compose runtime, health check through Nginx | [compose ps](docs/evidence/compose/01-compose-ps.txt), [health through Nginx](docs/evidence/compose/02-health-through-nginx.txt), [`/metrics` blocked](docs/evidence/compose/03-metrics-blocked.txt), [two replicas](docs/evidence/compose/04-scale-two-instances.txt) | Komayl Dbouk |
| Prometheus targets and Grafana dashboard with traffic | [targets](docs/evidence/grafana/01-prometheus-targets.png), [dashboard](docs/evidence/grafana/02-grafana-dashboard.png), [how to read them](docs/evidence/grafana/README.md) | Komayl Dbouk |
| Alert evaluation | [promtool unit tests](docs/evidence/alert/01-promtool-test.txt), [live: quiet → pending → firing → resolved](docs/evidence/grafana/04-alert-live-evaluation.txt), [firing in Prometheus](docs/evidence/grafana/03-prometheus-alert-firing.png) | Hussein Chalhoub / Komayl Dbouk |
| Kubernetes workload | [validation](docs/evidence/k8s/00-validation.txt), [apply](docs/evidence/k8s/01-apply-and-rollout.txt), [2 Pods](docs/evidence/k8s/02-two-pods-running.txt), [Service → both Pods](docs/evidence/k8s/03-service-access-two-instances.txt), [Pod recreated](docs/evidence/k8s/04-pod-deleted-recreated.txt), [ConfigMap change](docs/evidence/k8s/05-configmap-change-visible.txt), [probes](docs/evidence/k8s/06-probes-describe.txt), [readiness failure](docs/evidence/k8s/07-readiness-failure.txt), [liveness failure](docs/evidence/k8s/08-liveness-failure.txt) | Mostafa Younes |
| Terraform validation and behaviour | [fmt/init/validate](docs/evidence/terraform/01-fmt-init-validate.txt), [plan](docs/evidence/terraform/02-plan.txt), [apply](docs/evidence/terraform/03-apply.txt), [kubectl check](docs/evidence/terraform/04-kubectl-verify.txt), [idempotency + overlap](docs/evidence/terraform/05-idempotency-and-overlap.txt), [quota + limit range](docs/evidence/terraform/06-limitrange-quota-behaviour.txt) | Hussein Chreif |
| Ansible validation and real run | [ansible-lint](docs/evidence/ansible/01-ansible-lint.txt), [syntax check](docs/evidence/ansible/02-syntax-check.txt), [real run, idempotent](docs/evidence/ansible/03-real-run-idempotent.txt) | Komayl Dbouk |

## CI failed check example

Pull request [#19](https://github.com/MaxHusseinChreif/request-observer/pull/19)
(branch `demo/failing-quality-gate`) adds a lint error on purpose and is never merged.

```text
$ gh pr checks 19          (run 50624319073, 2026-12-20)
quality            fail      8s
quality-terraform  pass      8s
test               skipping
build              skipping
publish            skipping

$ gh run view 50624319073 --log-failed      (job quality, step "ruff check")
##[error]app/main.py:3:8: F401 `os` imported but unused
##[error]Process completed with exit code 1.

$ gh pr view 19 --json mergeStateStatus
BLOCKED
```

[Workflow run 50624319073](https://github.com/MaxHusseinChreif/request-observer/actions/runs/50624319073)

What it shows: the first stage stops the pipeline (`test` and `build` never start because of
`needs:`), no image is built or published, and branch protection refuses the merge because a
required check failed.

## Real failure on `main` and how it was handled

The first publish after the bootstrap merge failed with a registry error while GHCR created the
package ([run 50521271546, attempt 1](https://github.com/MaxHusseinChreif/request-observer/actions/runs/50521271546/attempts/1),
job `publish`: `unknown blob`). The other jobs had passed, so only the failed job was re-run, and it
succeeded. Pull request [#15](https://github.com/MaxHusseinChreif/request-observer/pull/15), merged since, makes the publish step retry `docker push` three
times with a growing wait.
