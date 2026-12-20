# terraform/ — team Kubernetes boundary

Owner: Hussein Chreif (@MaxHusseinChreif). Declares the namespace `request-observer`, a
`ResourceQuota` and a `LimitRange` with the `hashicorp/kubernetes` provider (OpenTofu-compatible).
Details, trade-offs and self-check questions: [`docs/notes/terraform.md`](../docs/notes/terraform.md).

```powershell
cd terraform
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
# Apply to Docker Desktop's cluster (local state, git-ignored):
terraform init
terraform plan
terraform apply
```

Variables (defaults in `variables.tf`, override in a git-ignored `terraform.tfvars`, see
`terraform.tfvars.example`): `config_path`, `config_context`, `namespace`, `quota`,
`container_limits`, `generate_inventory`, `deploy_hosts`.
