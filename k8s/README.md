# Kubernetes

Owner: Mostafa Younes (`@younes285`). Names, ports and labels follow
[`docs/CONTRACTS.md` section 8](../docs/CONTRACTS.md#8-kubernetes).

This bundle contains a Namespace, ConfigMap, two-replica Deployment and NodePort
Service. Kustomize sets the full-SHA image tag in one place.

See the [runbook](../docs/notes/kubernetes.md) for validation, demos, real evidence,
and the current Windows NodePort and application-image limitations.

```powershell
kubectl --context docker-desktop apply -k k8s/
kubectl --context docker-desktop -n request-observer rollout status deployment/request-observer
```
