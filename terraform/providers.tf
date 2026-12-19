# The provider talks to the Kubernetes API using a kubeconfig file and one of its contexts.
# Default: Docker Desktop's local cluster. No credentials are stored in this repository.
provider "kubernetes" {
  config_path    = var.config_path
  config_context = var.config_context

  # `kubectl apply -k k8s/` also manages the Namespace object and adds this annotation:
  # ignore it so Terraform does not report drift on every plan.
  ignore_annotations = [
    "^kubectl\\.kubernetes\\.io/last-applied-configuration$",
  ]
}
