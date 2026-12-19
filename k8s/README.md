# Kubernetes

Owner: Mostafa Younes (`@younes285`). Names, ports and labels follow
[`docs/CONTRACTS.md` section 8](../docs/CONTRACTS.md#8-kubernetes).

This bundle contains a Namespace, ConfigMap, two-replica Deployment and NodePort
Service. Kustomize sets the full-SHA image tag in one place.

The companion documentation PR supplies the [runbook](../docs/notes/kubernetes.md)
with validation, demos, real evidence, and the current application-image limitation.
That link becomes available on main after the documentation PR merges.
For Docker Desktop's kind mode,
start the optional localhost-only relay before accessing NodePort from Windows:

```powershell
.\k8s\start-nodeport-relay.ps1
curl.exe --fail --silent --show-error http://localhost:30080/health
# Stop and remove the helper when finished:
docker rm -f request-observer-nodeport-relay
```

The helper reuses the Deployment's pinned image and forwards TCP connections to
the real node port 30080. Kubernetes still balances traffic across both Pods.
It changes neither the Service type nor the cluster configuration.

```powershell
kubectl --context docker-desktop apply -k k8s/
kubectl --context docker-desktop -n request-observer rollout status deployment/request-observer
```
