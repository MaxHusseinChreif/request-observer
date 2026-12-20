# Run from PowerShell when Docker Desktop kind does not publish NodePort to Windows.
$ErrorActionPreference = 'Stop'

$nodeJson = kubectl --context docker-desktop get nodes -o json
if ($LASTEXITCODE -ne 0) { throw 'Could not read Docker Desktop nodes.' }
$nodeInfo = $nodeJson | ConvertFrom-Json
$nodeAddress = ($nodeInfo.items[0].status.addresses | Where-Object type -eq 'InternalIP').address
if (-not $nodeAddress) { throw 'Node has no InternalIP.' }

$networkJson = docker network inspect kind
if ($LASTEXITCODE -ne 0) { throw 'Docker network kind is not available.' }
$networkInfo = $networkJson | ConvertFrom-Json
# Windows PowerShell can retain the JSON root array as a nested pipeline value.
while ($networkInfo -is [System.Array]) {
    if ($networkInfo.Count -ne 1) { throw 'Expected exactly one Docker kind network.' }
    $networkInfo = $networkInfo[0]
}
$nodeOnNetwork = @($networkInfo.Containers.PSObject.Properties | Where-Object {
    ($_.Value.IPv4Address -split '/')[0] -eq $nodeAddress
})
if ($nodeOnNetwork.Count -eq 0) { throw 'The Kubernetes node is not on Docker network kind.' }

$deploymentJson = kubectl --context docker-desktop -n request-observer get deployment request-observer -o json
if ($LASTEXITCODE -ne 0) { throw 'Deploy request-observer before starting the relay.' }
$deploymentInfo = $deploymentJson | ConvertFrom-Json
$appImage = ($deploymentInfo.spec.template.spec.containers | Where-Object name -eq 'app').image
if ($appImage -notmatch '^ghcr\.io/maxhusseinchreif/request-observer:[a-f0-9]{40}$') {
    throw 'Expected the deployed public full-SHA request-observer image.'
}

$relayPath = Join-Path $PSScriptRoot 'nodeport-relay.py'
docker run --detach --name request-observer-nodeport-relay --network kind `
    --publish '127.0.0.1:30080:30080' --read-only --user '10001:10001' `
    --cap-drop ALL --security-opt no-new-privileges `
    --env PYTHONDONTWRITEBYTECODE=1 `
    --mount "type=bind,source=$relayPath,target=/nodeport-relay.py,readonly" `
    --entrypoint python $appImage -u /nodeport-relay.py $nodeAddress
if ($LASTEXITCODE -ne 0) { throw 'Relay startup failed. Inspect Docker output above.' }

# Docker can return a container ID before Python and the published port are ready.
$relayReady = $false
for ($attempt = 0; $attempt -lt 20; $attempt++) {
    try {
        $health = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:30080/health' -TimeoutSec 2
        if ($health.StatusCode -eq 200 -and ($health.Content | ConvertFrom-Json).status -eq 'ok') {
            $relayReady = $true
            break
        }
    } catch {
        # Retry while Docker's port publication and the relay finish starting.
    }
    Start-Sleep -Milliseconds 500
}
if (-not $relayReady) {
    docker logs request-observer-nodeport-relay --tail 20
    throw 'Relay started, but NodePort health did not become ready. Inspect the container and Pods.'
}
Write-Output "Windows localhost:30080 now forwards to node ${nodeAddress}:30080."
Write-Output 'Cleanup: docker rm -f request-observer-nodeport-relay'
