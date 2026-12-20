# Kubernetes runbook

## Scope and current verification

Mostafa Younes owns `k8s/`, this note, and `docs/evidence/k8s/`.
Names and ports follow `docs/CONTRACTS.md`. Tested on Windows PowerShell,
Docker Desktop 4.44.3, context `docker-desktop`, Kubernetes v1.36.4, using
Docker Desktop's `kind` provisioning mode. Deployment and category API evidence
were refreshed on 2026-12-20; the optional probe-failure experiments were recorded
on 2026-12-19.

The deployed image is
`ghcr.io/maxhusseinchreif/request-observer:f37f573061d1099ac0db964214b6097786727b35`,
the same commit that Compose and Ansible deploy. Main CI run 50615123240 built,
tested and published it. It includes the category enhancement (PR #10), the
Prometheus metrics on `/metrics` (PR #12) and the alert rule (PR #11). The rollout
from the previous pin `4f5a4bb` is recorded in
[image f37f573 rollout](../evidence/k8s/12-image-f37f573-rollout.txt). The earlier
evidence files below were recorded with `4f5a4bb`; the Kubernetes behaviour they
show did not change.

The final [image/API verification](../evidence/k8s/10-category-image-verification.txt)
checks both replicas under concurrent NodePort requests after restoring the
original categories. The relay's fresh-start safety checks are recorded in
[startup evidence](../evidence/k8s/11-relay-startup-health.txt).

Observed results, with real output under [evidence](../evidence/k8s/):

- Formatting, lint, and type checks passed; pytest: 15 passed, 1 dependency warning.
- Kubeconform v0.8.0: 4 valid resources, 0 invalid, 0 errors.
- Server dry run and apply passed; Deployment reached 2/2 ready.
- Both Pod instances responded through the internal Service and through the
  node's NodePort from a client inside the cluster.
- A deleted Pod was replaced and the Deployment returned to 2/2 ready.
- Windows `localhost:30080` initially refused connections; direct access to the
  node IP timed out. A localhost-only Docker TCP relay now forwards Windows
  connections to the real node NodePort. `/health` passes and repeated `/stats`
  responses show both Pod names with separate process-local counts.
  Service port-forward on `localhost:8081` was also tested successfully.
- The full category ConfigMap demo checks `/info` and `POST /requests` on the
  category-enabled image, rather than only inspecting container environment.
  The original environment-only transcript is retained separately as historical
  evidence in [05a](../evidence/k8s/05a-configmap-before-category-image.txt).

## Decisions and trade-offs

The Namespace groups this workload. The ConfigMap contains non-secret settings.
The Deployment asks its ReplicaSet to maintain two Pods. The Service selects
ready Pods using `app.kubernetes.io/name: request-observer` and gives clients a
stable destination even when Pods change IPs.

Rolling updates use `maxUnavailable: 0` and `maxSurge: 1`, so an update can create
one extra active Pod before removing an old one. Readiness gates traffic to new
Pods. This supports availability but does not guarantee every request succeeds.
Terminating Pods can temporarily make the total Pod count exceed three.
Five old ReplicaSets are retained for rollback history.

The common labels identify the app and its project. The named port `http`
connects probes and Service target port to container port 8000. The image name
and immutable SHA tag are substituted once through Kustomize.

Each Pod requests 50m CPU and 64Mi memory and is limited to 250m CPU and 256Mi
memory. Three active Pods request 150m/192Mi and have limits 750m/768Mi, inside
the contracted Terraform quota (requests 1 CPU/1Gi; limits 2 CPU/2Gi; 10 Pods).
Each container is below the configured LimitRange maximum of 500m/512Mi.
This arithmetic is not evidence that Terraform's resources are already applied.
ResourceQuota admission requires the relevant requests/limits to be specified;
a LimitRange can supply defaults before quota evaluation.

Terraform owns the infrastructure boundary: Namespace, quota and LimitRange.
These manifests also declare the Namespace to allow standalone workload demos.
That overlap needs coordination: do not delete or change the shared Namespace
independently of its Terraform owner. The workload remains owned by `k8s/`.

The container runs as UID 10001, without privilege escalation or capabilities,
and with a read-only root filesystem. The deployed Pods became ready with these
settings. If a future dependency needs writable storage, diagnose its error
before changing the security settings; use a narrowly mounted writable volume
when justified.

## Prepare and validate

Run commands from the repository root in PowerShell. These examples explicitly
target `docker-desktop` to avoid changing another cluster.

```powershell
kubectl config current-context
kubectl --context docker-desktop get nodes
docker pull ghcr.io/maxhusseinchreif/request-observer:f37f573061d1099ac0db964214b6097786727b35
docker pull ghcr.io/yannh/kubeconform:v0.8.0
kubectl kustomize k8s/
docker run --rm -v "${PWD}/k8s:/k8s" ghcr.io/yannh/kubeconform:v0.8.0 -strict -summary -ignore-filename-pattern kustomization.yaml /k8s
# A server dry run does not persist a Namespace for later resources.
# Bootstrap it once on an empty cluster, then validate the complete bundle.
kubectl --context docker-desktop apply -f k8s/namespace.yaml
kubectl --context docker-desktop apply -k k8s/ --dry-run=server
kubectl --context docker-desktop apply -k k8s/
kubectl --context docker-desktop -n request-observer rollout status deployment/request-observer --timeout=120s
```

Real output: [apply and rollout](../evidence/k8s/01-apply-and-rollout.txt).

### Fallback when the node pulls the image too slowly

The kind node keeps its own image store, separate from the host's Docker. On
2026-12-20 a new Pod waited minutes in `ContainerCreating` while the node pulled
from GHCR at about 50 KB/s. Copy the image the host already pulled into the node
**before** `kubectl apply`; the tag stays the same, so the Deployment does not change:

```powershell
$image = "ghcr.io/maxhusseinchreif/request-observer:f37f573061d1099ac0db964214b6097786727b35"
$tar = Join-Path $env:TEMP "request-observer-image.tar"
docker save -o $tar $image
docker cp $tar desktop-control-plane:/request-observer-image.tar
docker exec desktop-control-plane ctr -n k8s.io images import /request-observer-image.tar
docker exec desktop-control-plane rm /request-observer-image.tar
Remove-Item $tar
docker exec desktop-control-plane crictl images | Select-String request-observer
```

`imagePullPolicy` is `IfNotPresent`, so the kubelet uses the imported image. Three
things we learned, all in [image f37f573 rollout](../evidence/k8s/12-image-f37f573-rollout.txt):

- Do not pipe `docker save` into `docker exec`: Windows PowerShell 5.1 passes the
  stream as text and `ctr` reports `invalid tar header`.
- Do not copy into `/tmp` on the node: it is a separate mount, `ctr` cannot see the file.
- If a registry pull has already started, the kubelet keeps it and pulls one image
  at a time, so later Pods wait behind it. The old Pods keep serving meanwhile
  (`maxUnavailable: 0`). On this local cluster,
  `docker exec desktop-control-plane systemctl restart kubelet` cancels the pull
  without stopping running containers, and the rollout then finishes from the
  imported image.

## Demo 1: two running Pods

```powershell
kubectl --context docker-desktop -n request-observer get deploy,rs,pods,svc,cm -o wide
kubectl --context docker-desktop -n request-observer get pods -o wide
```

Check Deployment ready 2/2, both Pods 1/1, and Service `80:30080/TCP`.
Real output: [two Pods](../evidence/k8s/02-two-pods-running.txt).

## Demo 2: Service access and separate counters

On Docker Desktop kind, start the optional host TCP relay once:

```powershell
.\k8s\start-nodeport-relay.ps1
```

It reuses the deployed full-SHA image, reads the node address, checks that the
node belongs to Docker network `kind`, and publishes only `127.0.0.1:30080`.
The launcher unwraps the Docker JSON root array consistently in Windows
PowerShell and waits for a successful `/health` response before reporting ready.
The Python TCP relay forwards each connection to the node's real port 30080.
It does not select a Pod or bypass Kubernetes Service balancing. Its container
has a read-only root filesystem, runs as UID 10001, and drops all capabilities.
Do not start it on hosts where NodePort already works or port 30080 is occupied.

Then run the required host checks:

```powershell
curl.exe --fail --silent --show-error http://localhost:30080/health
1..8 | ForEach-Object { curl.exe --fail --silent --show-error -X POST http://localhost:30080/requests; Write-Output '' }
1..16 | ForEach-Object { curl.exe --fail --silent --show-error http://localhost:30080/stats; Write-Output '' }
```

Connections are distributed across ready Pods; strict alternation is not
guaranteed. Each Pod has its own process memory, so counters can differ, and a
recreated Pod starts at zero. A shared Redis/database would be needed for shared
durable state. Once metrics exist, scrape every Pod and aggregate the appropriate
counter rates with `sum(rate(...))`; summing current process counters alone does
not preserve history across restarts.

Real successful Windows responses and the loopback binding are saved in
[host NodePort access](../evidence/k8s/03-service-access-two-instances.txt).
The [relay validation](../evidence/k8s/09-relay-validation.txt) also records 32
concurrent Windows requests reaching both Pods, plus quality and schema checks.
The original failure is retained in
[before the relay](../evidence/k8s/03-host-nodeport-before-relay.txt).
Stop the relay when the demo is finished:

```powershell
docker rm -f request-observer-nodeport-relay
```

For the alternative single-Pod HTTP demo, run this in a separate terminal:

```powershell
kubectl --context docker-desktop -n request-observer port-forward svc/request-observer 8081:80
# In the original terminal:
curl.exe --fail --silent --show-error http://localhost:8081/health
```

Port-forward selects one Pod, so it cannot demonstrate balancing and may need
restarting after that Pod is deleted or replaced. Keep the NodePort Service.
The Docker TCP relay, in contrast, still routes through the real NodePort.

To reproduce the successful NodePort balancing test from inside the cluster,
obtain the node address dynamically and pass it to Python:

```powershell
$nodeInfo = kubectl --context docker-desktop get nodes -o json | ConvertFrom-Json
$nodeAddress = ($nodeInfo.items[0].status.addresses | Where-Object type -eq 'InternalIP').address
@'
import sys, urllib.request
base = 'http://' + sys.argv[1] + ':30080/'
for path, method in [('health', 'GET')] + [('requests', 'POST')] * 16 + [('stats', 'GET')] * 16:
    request = urllib.request.Request(base + path, method=method)
    with urllib.request.urlopen(request, timeout=5) as response:
        print(path, response.read().decode())
'@ | kubectl --context docker-desktop -n request-observer exec -i deployment/request-observer -- python - $nodeAddress
```

Real results with both instances and differing counters:
[NodePort inside cluster](../evidence/k8s/03-nodeport-in-cluster.txt).
This uses the node's port 30080, rather than the Service's ClusterIP.

## Demo 3: deleted Pod is replaced

```powershell
$podName = kubectl --context docker-desktop -n request-observer get pods -l app.kubernetes.io/name=request-observer -o jsonpath='{.items[0].metadata.name}'
kubectl --context docker-desktop -n request-observer get pods -o wide
kubectl --context docker-desktop -n request-observer delete pod $podName
kubectl --context docker-desktop -n request-observer rollout status deployment/request-observer --timeout=90s
kubectl --context docker-desktop -n request-observer get pods -o wide
# Optional live display; Ctrl+C stops watching, not the workload:
kubectl --context docker-desktop -n request-observer get pods -w
```

The ReplicaSet observes fewer than two Pods and creates another. Compare Pod
names and ages; deleting a Pod does not change the desired replica count.
Real output: [recovery](../evidence/k8s/04-pod-deleted-recreated.txt).

## Demo 4: ConfigMap injection and restart

Use a patch file to avoid Windows PowerShell's native JSON quoting differences.

```powershell
$patchPath = Join-Path $env:TEMP 'request-observer-configmap-patch.json'
$requestBodyPath = Join-Path $env:TEMP 'request-observer-iot-request.json'
'{"data":{"ALLOWED_CATEGORIES":"general,web,mobile,api,iot"}}' | Set-Content -LiteralPath $patchPath -Encoding ascii
'{"category":"iot"}' | Set-Content -LiteralPath $requestBodyPath -Encoding ascii
curl.exe --fail --silent --show-error http://localhost:30080/info
# Initially iot is absent from /info and rejected with HTTP 422:
curl.exe --silent --show-error --write-out '\nHTTP %{http_code}\n' -H 'Content-Type: application/json' --data-binary "@$requestBodyPath" http://localhost:30080/requests
kubectl --context docker-desktop -n request-observer exec deployment/request-observer -- printenv ALLOWED_CATEGORIES
kubectl --context docker-desktop -n request-observer patch configmap request-observer-config --type merge --patch-file $patchPath
# Without restart, /info still excludes iot and POST still returns 422:
curl.exe --fail --silent --show-error http://localhost:30080/info
curl.exe --silent --show-error --write-out '\nHTTP %{http_code}\n' -H 'Content-Type: application/json' --data-binary "@$requestBodyPath" http://localhost:30080/requests
kubectl --context docker-desktop -n request-observer exec deployment/request-observer -- printenv ALLOWED_CATEGORIES
kubectl --context docker-desktop -n request-observer rollout restart deployment/request-observer
kubectl --context docker-desktop -n request-observer rollout status deployment/request-observer --timeout=90s
kubectl --context docker-desktop -n request-observer exec deployment/request-observer -- printenv ALLOWED_CATEGORIES
# After rollout, /info includes iot and POST returns 200:
curl.exe --fail --silent --show-error http://localhost:30080/info
curl.exe --silent --show-error --write-out '\nHTTP %{http_code}\n' -H 'Content-Type: application/json' --data-binary "@$requestBodyPath" http://localhost:30080/requests
Remove-Item -LiteralPath $patchPath
```

Before restart, the old container keeps `general,web,mobile,api`; after restart,
the new container gets `general,web,mobile,api,iot`. Reading the environment at
request time does not update the environment of an already running process.
The deployed image reports `allowed_categories` and enforces it. Repeat requests
to observe both Pod instance names; balancing does not guarantee strict alternation.
If using port-forward, restart it after the rollout and use port 8081.
Restore the declared settings afterwards:

```powershell
kubectl --context docker-desktop apply -k k8s/
kubectl --context docker-desktop -n request-observer rollout restart deployment/request-observer
kubectl --context docker-desktop -n request-observer rollout status deployment/request-observer --timeout=90s
kubectl --context docker-desktop -n request-observer exec deployment/request-observer -- printenv ALLOWED_CATEGORIES
curl.exe --fail --silent --show-error http://localhost:30080/info
# Restored behavior: iot is absent and rejected with HTTP 422 again.
curl.exe --silent --show-error --write-out '\nHTTP %{http_code}\n' -H 'Content-Type: application/json' --data-binary "@$requestBodyPath" http://localhost:30080/requests
Remove-Item -LiteralPath $requestBodyPath
```

Real output: [ConfigMap change](../evidence/k8s/05-configmap-change-visible.txt).
An initial attempt hit a transport disconnect on the first request immediately
after rollout; its cleanup restored the original configuration. That diagnostic
is retained in [05b](../evidence/k8s/05b-api-rollout-transport-failure.txt).
Deployment readiness does not guarantee that every routing update has reached
every client path at that instant. If the first connection closes after rollout,
retry after a short wait. The recorded API verification logs bounded transport
retries; unexpected HTTP statuses, image versions or category values still fail.

## Demo 5: readiness versus liveness

```powershell
kubectl --context docker-desktop -n request-observer describe pod
kubectl --context docker-desktop -n request-observer get endpointslices
```

Readiness checks `/health` after 2 seconds, then every 5 seconds. Three failures
make the container unready and remove it from normal Service routing without a
restart. Liveness starts after 10 seconds and checks every 10 seconds; three
failures trigger a container restart. Both have a 2-second timeout. More tolerant
liveness timing gives startup and transient delays more room before restarting.
These timings are not a substitute for a startup probe for a much slower app.

Actual configured probes and events:
[describe output](../evidence/k8s/06-probes-describe.txt).

The optional failing-probe experiments were also run as temporary live patches,
then reverted. The committed manifests retain `/health` for both probes.
The readiness experiment created a new `Running` but `0/1` ready Pod, with zero
restarts and `ready: false` in its EndpointSlice. The old two ready Pods kept
serving because `maxUnavailable` is zero. An unready endpoint can remain present
in an EndpointSlice with its readiness flag false; it is excluded from normal
Service traffic rather than necessarily disappearing from the object.

Reproduce the readiness experiment:

```powershell
$probePatchPath = Join-Path $env:TEMP 'request-observer-probe-patch.json'
'{"spec":{"template":{"spec":{"containers":[{"name":"app","readinessProbe":{"httpGet":{"path":"/does-not-exist","port":"http"}}}]}}}}' | Set-Content -LiteralPath $probePatchPath -Encoding ascii
kubectl --context docker-desktop -n request-observer patch deployment request-observer --type strategic --patch-file $probePatchPath
Start-Sleep -Seconds 20
kubectl --context docker-desktop -n request-observer get pods -o wide
kubectl --context docker-desktop -n request-observer get endpointslices -o yaml
kubectl --context docker-desktop -n request-observer describe pod
kubectl --context docker-desktop apply -k k8s/
kubectl --context docker-desktop -n request-observer rollout status deployment/request-observer --timeout=90s
Remove-Item -LiteralPath $probePatchPath
```

Real output: [readiness failure](../evidence/k8s/07-readiness-failure.txt).
For the liveness experiment, use the same patch structure with `livenessProbe`
instead of `readinessProbe`; keep readiness on `/health`. Wait for the rollout,
then watch `kubectl get pods -w` until `RESTARTS` increases. Inspect events for
failed liveness probes and container restarts, then restore using `apply -k`
and wait for the healthy rollout. Stop any watch with Ctrl+C before restoring.
Real output: [liveness failure](../evidence/k8s/08-liveness-failure.txt).

## Host networking explanation

Kind documents that Docker Desktop on Windows needs host port mappings to reach
node ports: see [extra port mappings](https://kind.sigs.k8s.io/docs/user/configuration/#extra-port-mappings).
For NodePort, the mapped container port must equal the Service's nodePort.
The desired mapping is host `127.0.0.1:30080` to node container port `30080`.
How that mapping is configured depends on the Docker Desktop provisioner and
version. A standalone kind configuration cannot be assumed to configure the
Docker Desktop-managed cluster.

The provided relay avoids a cluster reset: Docker publishes a local port on a
separate helper container attached to the existing `kind` network. The helper
connects to the Kubernetes node's IP and NodePort; kube-proxy then routes traffic
to ready Pods. No Docker Desktop settings, node port mappings, or cluster
provisioning were changed. The host acceptance commands now pass while the relay
is running. This is an explicit local networking aid, not a production ingress.
Remove the helper after use and rerun its launcher if the node address changes.

## Image alternatives and private registry access

The normal demo uses the public, full-SHA GHCR image and needs no pull secret.
For a private package, create a registry Secret at runtime with a PAT limited to
`read:packages` and reference it using `imagePullSecrets`. Never commit the token,
Secret contents, or shell output containing credentials.

The local-image alternative is:

```powershell
docker build -t request-observer:local .
kubectl --context docker-desktop -n request-observer set image deployment/request-observer app=request-observer:local
```

This is conditional on the Kubernetes node having access to that image. Docker
Desktop's `kind` nodes can have a separate image store: building on the host is
not proof that the node can use the image. Import it with the `ctr` command in
[the fallback above](#fallback-when-the-node-pulls-the-image-too-slowly) or keep
using GHCR. The local-image alternative was not tested here. Restore the SHA image
with `kubectl apply -k k8s/` afterwards.

## Clean up without deleting the Namespace

`kubectl delete -k k8s/` would also delete the Namespace, because `k8s/` declares
it, and with it the Terraform-managed ResourceQuota and LimitRange. Remove only
the workload by its label, and leave the Namespace to Terraform:

```powershell
docker rm -f request-observer-nodeport-relay
kubectl --context docker-desktop -n request-observer delete deployment,service,configmap -l app.kubernetes.io/name=request-observer
kubectl --context docker-desktop -n request-observer get all,cm,quota,limitrange
```

Pods, the ReplicaSet and the Service go away; `resourcequota/team-quota` and
`limitrange/team-limits` stay. `kubectl apply -k k8s/` brings the workload back.
To remove everything, run `terraform destroy` in `terraform/` after this.

## Troubleshooting

| Symptom | Likely cause | Check and fix |
|---|---|---|
| ImagePullBackOff | Wrong tag, registry networking, private package | Read `describe pod` events; pull the exact tag; configure a runtime pull Secret if necessary |
| CrashLoopBackOff | Startup error, permission issue, or failed liveness | Inspect `kubectl logs --previous` and events; fix the cause before relaxing probes |
| Running but not Ready | Readiness path, port, timeout, or app failure | Inspect events, app logs, and probe configuration |
| Service has no ready endpoints | Selector mismatch or unready Pods | Compare Service selector and Pod labels; inspect EndpointSlices |
| Windows NodePort connection refused | Docker Desktop kind does not publish the node's port to Windows | Run `k8s/start-nodeport-relay.ps1`; inspect `docker logs request-observer-nodeport-relay`; keep Service as NodePort |
| Relay launcher reports a name conflict | The helper already exists | Inspect `docker ps -a`; remove `request-observer-nodeport-relay` when appropriate, then rerun the launcher |
| Local image cannot be pulled | Host and node image stores differ | Make image available to the actual node or use the public SHA image |
| ConfigMap changed but app did not | Existing container environment is unchanged | Restart Deployment, wait for rollout, check each new Pod |
| allowed_categories absent from /info | Old application image or incomplete rollout | Check `/info.version`, the rendered image SHA and rollout status; use the verified category-enabled image |
| Quota admission rejection | Missing resource values or insufficient namespace quota | Inspect ResourceQuota and LimitRange; coordinate with Terraform owner |
| Dry run says namespace not found | Namespace was only dry-run created | Apply namespace first, then rerun the bundle dry run |

## Ten likely defence questions

1. **Why a Deployment?** It manages rollout history and a ReplicaSet, which
   reconciles the desired two Pods. Verify by deleting one Pod and comparing names.
2. **Why a Service?** Pod IPs change; the Service maintains a stable destination
   and routes to matching ready endpoints. Inspect selectors and EndpointSlices.
3. **Why different probe timings?** Readiness controls traffic and liveness
   restarts containers, so liveness is more tolerant. Verify `describe pod`.
4. **Why do counters differ?** Each Pod has separate process memory. Request
   `/stats` through the Service and compare instance names and counts.
5. **Why restart after a ConfigMap edit?** Environment variables are injected at
   container creation. Compare `printenv` before the edit, before restart and after.
6. **Why a SHA tag?** It identifies the published main commit and permits a
   repeatable deployment. Compare the rendered image with the CI publish result.
7. **Why requests and limits?** Requests guide scheduling and quota admission;
   limits bound resource use. CPU can throttle; exceeding memory can cause OOM
   termination. Inspect resource settings and Pod events.
8. **Why allow one extra Pod?** It lets a ready replacement come up before an old
   Pod is removed. Watch a rollout and check quota headroom, including termination.
9. **Why is port-forward insufficient for balancing?** It selects one backing
   Pod. Compare that path with NodePort requests that show both instance names.
10. **How do Terraform and Ansible relate?** Terraform manages the cluster's
    namespace boundary and policy; Ansible configures a host and Compose deployment.
    Kubernetes reconciles this workload. Verify each owner's manifests and evidence.
