# Contributing

Read this file and [`docs/CONTRACTS.md`](docs/CONTRACTS.md) before your first change.

## Team and file ownership

Each person owns separate files, so we can work in parallel without merge conflicts.
**Do not edit files you don't own.** `.github/CODEOWNERS` enforces the reviews.

| Owner | Area | Owns |
|---|---|---|
| Hussein Chreif (`@MaxHusseinChreif`) — lead | Delivery & governance, Terraform | `Dockerfile`, `.dockerignore`, `.github/`, `.gitignore`, `.gitattributes`, `CONTRIBUTING.md`, `README.md`, `evidence.md`, `docs/CONTRACTS.md`, `docs/architecture.md`, `docs/defence-qa.md`, dev-tool config in `pyproject.toml`, `terraform/`, `docs/notes/terraform.md`, `docs/evidence/terraform/` |
| Hussein Chalhoub (`@husseinchalhoubb`) | Application & metrics | `app/`, `tests/`, `scripts/traffic.py`, `monitoring/prometheus/alerts.yml`, `monitoring/prometheus/tests/`, runtime dependencies in `pyproject.toml` + `uv.lock`, `docs/notes/app-and-metrics.md`, `docs/evidence/app/`, `docs/evidence/alert/` |
| Komayl Dbouk (`@komayl-dbouk`) | Runtime, observability, host config | `compose.yaml`, `.env.example`, `nginx/`, `monitoring/prometheus/prometheus.yml`, `monitoring/grafana/`, `ansible/`, `docs/notes/runtime-observability-ansible.md`, `docs/evidence/compose/`, `docs/evidence/grafana/`, `docs/evidence/ansible/` |
| Mostafa Younes (`@younes285`) | Kubernetes | `k8s/`, `docs/notes/kubernetes.md`, `docs/evidence/k8s/` |

### Need a change in someone else's area?
Don't edit their files. Write it in your PR description under **"Requests to other owners"**
(file, what, why) and tell the owner. They make the change in their own PR. A change to a shared
name/port/label starts with a PR to `docs/CONTRACTS.md`.

## Workflow

1. `main` is protected: no direct pushes, no force pushes. Every change goes through a pull request.
2. Start from the latest `main`:
   ```powershell
   git switch main; git pull
   git switch -c feat/request-categories
   ```
3. Branch prefixes: `feat/`, `fix/`, `ci/`, `infra/`, `docs/`, `chore/`.
   Push branches to **this repository** (not a personal fork).
4. Commit with [Conventional Commits](https://www.conventionalcommits.org/):
   ```
   feat(app): validate request category against ALLOWED_CATEGORIES
   test(app): cover category normalisation and 422 edge cases
   fix(k8s): raise liveness initialDelaySeconds to avoid restart loop
   ```
   Bad: `update`, `fix`, `final version 2`. Commit from your own account (`git config user.email`
   must be an email verified on your GitHub account).
5. Stage explicit paths (`git add app tests`), check `git status` before every commit.
6. Open the PR against `MaxHusseinChreif/request-observer` → `main` and fill the template.
   Run `gh repo set-default MaxHusseinChreif/request-observer` once in your clone, so `gh pr create`
   never targets the upstream starter repository.
7. Link your issue with `Closes #N`. Wait for all checks to be green (`gh pr checks --watch`).
8. Review: a code owner must approve. On requested changes, push **new commits** on the same branch
   (no force-push), reply to each thread, re-request review.
9. Merging: **merge commits only** (squash and rebase are disabled, so everyone's commits stay in
   history). Only the lead clicks "Merge", after approval.

## Local verification

```powershell
uv sync
uv run ruff format --check .
uv run ruff check .
uv run mypy app
uv run pytest --cov=app
docker build -t request-observer:local .
docker run --rm -d -p 8000:8000 --name ro request-observer:local
curl.exe -i http://localhost:8000/health
docker stop ro
```
Fix formatting automatically with `uv run ruff format .` and `uv run ruff check --fix .`.

## Rules

- Never commit secrets (passwords, tokens, keys). `.env` is git-ignored; `.env.example` holds placeholders.
- Pin versions (images, actions, tools). No `latest` tags.
- Every area keeps a learning note in `docs/notes/` and evidence in `docs/evidence/<area>/`.
- Everyone must be able to explain every part of the system, not only their own.
