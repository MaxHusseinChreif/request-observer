variable "config_path" {
  description = "Path to the kubeconfig file used by the Kubernetes provider."
  type        = string
  default     = "~/.kube/config"
}

variable "config_context" {
  description = "Kubeconfig context to use (Docker Desktop's cluster by default)."
  type        = string
  default     = "docker-desktop"
}

variable "namespace" {
  description = "Team namespace: the Kubernetes boundary the workload in k8s/ is deployed into."
  type        = string
  default     = "request-observer"

  validation {
    condition     = can(regex("^[a-z0-9]([-a-z0-9]{0,61}[a-z0-9])?$", var.namespace))
    error_message = "The namespace must be a valid DNS-1123 label (lowercase letters, digits, '-', max 63 chars)."
  }
}

variable "quota" {
  description = "Hard limits for the whole namespace (ResourceQuota)."
  type = object({
    pods            = string
    requests_cpu    = string
    requests_memory = string
    limits_cpu      = string
    limits_memory   = string
    services        = string
    configmaps      = string
  })
  default = {
    pods            = "10"
    requests_cpu    = "1"
    requests_memory = "1Gi"
    limits_cpu      = "2"
    limits_memory   = "2Gi"
    services        = "5"
    configmaps      = "10"
  }
}

variable "container_limits" {
  description = "Per-container defaults and bounds (LimitRange)."
  type = object({
    default_request_cpu    = string
    default_request_memory = string
    default_limit_cpu      = string
    default_limit_memory   = string
    max_cpu                = string
    max_memory             = string
  })
  default = {
    default_request_cpu    = "50m"
    default_request_memory = "64Mi"
    default_limit_cpu      = "250m"
    default_limit_memory   = "256Mi"
    max_cpu                = "500m"
    max_memory             = "512Mi"
  }
}

variable "generate_inventory" {
  description = "Also render an example Ansible inventory into terraform/generated/ (git-ignored)."
  type        = bool
  default     = true
}

variable "deploy_hosts" {
  description = "Example deployment hosts written to the generated Ansible inventory."
  type        = map(string)
  default = {
    "app-host-1" = "203.0.113.10" # documentation-only address (RFC 5737)
  }
}
