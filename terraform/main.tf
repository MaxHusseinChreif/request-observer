locals {
  labels = {
    "app.kubernetes.io/part-of"    = "cicd-final-project"
    "app.kubernetes.io/managed-by" = "terraform"
  }
}

# The team boundary: everything the application needs lives in this namespace.
# k8s/namespace.yaml (kubectl) declares the same Namespace object with the workload labels.
# Declaring those labels here too keeps both tools in agreement (no drift on `terraform plan`);
# kubectl never removes managed-by because it is not in its own manifest.
resource "kubernetes_namespace_v1" "team" {
  metadata {
    name = var.namespace
    labels = merge(local.labels, {
      "app.kubernetes.io/name" = "request-observer"
    })
  }
}

# Caps the total resources the namespace can consume.
# Sized for the workload in k8s/: 2 replicas x (requests 50m/64Mi, limits 250m/256Mi),
# plus 1 extra Pod during a rolling update (maxSurge: 1) = 150m/192Mi requested,
# 750m/768Mi limits, 3 Pods: well inside the quota, with headroom for a scale-up demo.
# Once a quota on CPU/memory exists, Pods without requests/limits are rejected:
# the LimitRange below supplies defaults so that never surprises us.
resource "kubernetes_resource_quota_v1" "team" {
  metadata {
    name      = "team-quota"
    namespace = kubernetes_namespace_v1.team.metadata[0].name
    labels    = local.labels
  }

  spec {
    hard = {
      "pods"            = var.quota.pods
      "requests.cpu"    = var.quota.requests_cpu
      "requests.memory" = var.quota.requests_memory
      "limits.cpu"      = var.quota.limits_cpu
      "limits.memory"   = var.quota.limits_memory
      "services"        = var.quota.services
      "configmaps"      = var.quota.configmaps
    }
  }
}

# Per-container defaults (applied when a container declares nothing) and maximums.
resource "kubernetes_limit_range_v1" "team" {
  metadata {
    name      = "team-limits"
    namespace = kubernetes_namespace_v1.team.metadata[0].name
    labels    = local.labels
  }

  spec {
    limit {
      type = "Container"
      default_request = {
        cpu    = var.container_limits.default_request_cpu
        memory = var.container_limits.default_request_memory
      }
      default = {
        cpu    = var.container_limits.default_limit_cpu
        memory = var.container_limits.default_limit_memory
      }
      max = {
        cpu    = var.container_limits.max_cpu
        memory = var.container_limits.max_memory
      }
    }
  }
}

# Course-workshop pattern: Terraform hands its knowledge to Ansible through an inventory file.
# Example only (no real hosts are provisioned); the output folder is git-ignored.
resource "local_file" "ansible_inventory" {
  count = var.generate_inventory ? 1 : 0

  filename        = "${path.module}/generated/inventory.yml"
  file_permission = "0644"
  content = templatefile("${path.module}/templates/inventory.yml.tftpl", {
    hosts     = var.deploy_hosts
    namespace = kubernetes_namespace_v1.team.metadata[0].name
  })
}
