$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    python run_corrections.py
    if ($LASTEXITCODE -ne 0) { throw "D1 verification failed. See evidence/run_manifest.json and logs." }
} finally {
    Pop-Location
}
