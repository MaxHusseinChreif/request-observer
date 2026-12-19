terraform {
  # Works with Terraform >= 1.6 and OpenTofu >= 1.6 (same HCL and provider registry protocol).
  required_version = ">= 1.6.0"

  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 3.6"
    }
    local = {
      source  = "hashicorp/local"
      version = "~> 2.9"
    }
  }
}
