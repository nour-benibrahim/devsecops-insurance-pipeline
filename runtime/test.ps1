$cfg = "$env:LOCALAPPDATA\insurance-kind\config"
$id = docker run -d --network none -e HOST_ROOT=/ --cap-drop ALL --cap-add BPF --cap-add PERFMON --cap-add SYS_RESOURCE `
  -v "${PSScriptRoot}/rules.yaml:/rules.yaml:ro" --entrypoint /usr/bin/falco falcosecurity/falco:0.41.3 `
  -r /rules.yaml -o engine.kind=modern_ebpf -o json_output=true -U -M 30
if ($LASTEXITCODE) { throw "Falco failed to start" }
try {
    Start-Sleep 5
    kubectl --kubeconfig="$cfg" --context kind-insurance -n insurance exec deployment/insurance-api -- sh -c "echo insurance-falco-demo"
    if ($LASTEXITCODE) { throw "Demo command failed" }
    Start-Sleep 2
    $alert = docker logs $id | Select-String 'Insurance shell demo'
    if (!$alert) { throw "No matching Falco alert" }
    $path = Join-Path $env:TEMP "insurance-falco-$id.jsonl"
    $alert.Line | Set-Content $path -Encoding utf8
    $alert.Line
    Write-Output "Evidence: $path"
} finally {
    docker rm -f $id | Out-Null
}
