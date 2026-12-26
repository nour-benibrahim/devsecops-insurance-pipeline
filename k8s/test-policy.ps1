$ErrorActionPreference = "Stop"
$cluster = @("--kubeconfig=$env:LOCALAPPDATA\insurance-kind\config", "--context=kind-insurance", "-n", "insurance")
$template = kubectl @cluster get deployment insurance-api -o json | ConvertFrom-Json
if (!$template) { throw "Missing insurance-api deployment" }
foreach ($rule in "baseline", "require-read-only", "require-image-digest", "require-resource-limits") {
    $pod = @{
        apiVersion = "v1"
        kind = "Pod"
        metadata = @{name = "policy-test"; namespace = "insurance"}
        spec = ($template.spec.template.spec | ConvertTo-Json -Depth 40 | ConvertFrom-Json)
    }
    $container = $pod.spec.containers[0]
    switch ($rule) {
        "require-read-only" { $container.securityContext.readOnlyRootFilesystem = $false }
        "require-image-digest" { $container.image = "example.invalid/demo:latest" }
        "require-resource-limits" { $container.resources.limits.PSObject.Properties.Remove("memory") }
    }
    $ErrorActionPreference = "Continue"
    $result = $pod | ConvertTo-Json -Depth 50 | kubectl @cluster create --dry-run=server -f - 2>&1
    $code = $LASTEXITCODE
    $ErrorActionPreference = "Stop"
    if ($rule -eq "baseline") {
        if ($code -ne 0) { throw "$result" }
        Write-Output "PASS: compliant pod accepted"
    } else {
        if ($code -eq 0 -or "$result" -notmatch $rule -or "$result" -notmatch "insurance-container-guard") {
            throw "Unexpected result for $rule - $result"
        }
        Write-Output "PASS: denied by $rule"
    }
}
