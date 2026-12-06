$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    python d1_gate.py verify
    if ($LASTEXITCODE -ne 0) { throw "D1 bounded verification failed; inspect evidence/d1_gate_v1/verification_manifest.json" }
} finally {
    Pop-Location
}
