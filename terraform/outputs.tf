output "namespace" {
  description = "Team namespace created by Terraform."
  value       = kubernetes_namespace_v1.team.metadata[0].name
}

output "resource_quota" {
  description = "Name and hard limits of the namespace ResourceQuota."
  value = {
    name = kubernetes_resource_quota_v1.team.metadata[0].name
    hard = kubernetes_resource_quota_v1.team.spec[0].hard
  }
}

output "limit_range" {
  description = "Name of the per-container LimitRange."
  value       = kubernetes_limit_range_v1.team.metadata[0].name
}

output "ansible_inventory_file" {
  description = "Path of the generated example Ansible inventory (null when disabled)."
  value       = var.generate_inventory ? local_file.ansible_inventory[0].filename : null
}
