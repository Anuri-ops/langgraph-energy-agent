# Local kind-only infrastructure check; no model calls, no secrets printed.
[CmdletBinding()]
param([switch]$ScaleTest)
$ErrorActionPreference = 'Stop'

function Invoke-Kube {
    & kubectl @args
    if ($LASTEXITCODE -ne 0) { throw "kubectl failed" }
}

$context = (Invoke-Kube config current-context | Out-String).Trim()
if ($context -notin @('kind-energy-agent', 'kind-energy-agent-ci')) {
    throw 'Only the named local kind lab contexts are supported.'
}
# Pin every workload command to the verified context and namespace.
function Invoke-Lab {
    Invoke-Kube --context $context --namespace default @args
}
function Wait-Ready([int]$Expected) {
    Invoke-Lab rollout status deployment/energy-agent --timeout=180s
    $deployment = (Invoke-Lab get deployment energy-agent -o json | Out-String) | ConvertFrom-Json
    if ($deployment.spec.replicas -ne $Expected -or
        $deployment.status.readyReplicas -ne $Expected) {
        throw "Expected $Expected ready replicas."
    }
    Write-Output "Ready replicas: $Expected"
}

Invoke-Lab get 'deployments,pods,services'
if ($ScaleTest) {
    Wait-Ready 1
    try {
        Invoke-Lab scale deployment/energy-agent --replicas=2
        Wait-Ready 2
        Invoke-Lab get pods -l app=energy-agent
    } finally {
        Invoke-Lab scale deployment/energy-agent --replicas=1
        Wait-Ready 1
    }
}
Write-Output 'Local Kubernetes operations checks passed.'
