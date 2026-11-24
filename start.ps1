param(
    [int]$Port = 8766,
    [switch]$Install,
    [switch]$Lan
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$chatPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$chatFirstRun = -not (Test-Path -LiteralPath $chatPython)
if ($chatFirstRun) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create Python environment.' }
}
if ($Install -or $chatFirstRun) {
    & $chatPython -m pip install -r backend/requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
}
if (-not (Test-Path -LiteralPath '.env')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}
if ($Install -or -not (Test-Path -LiteralPath 'frontend/dist/index.html')) {
    Push-Location frontend
    try {
        npm.cmd ci --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
        npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
    } finally { Pop-Location }
}
$chatBindAddress = if ($Lan) { '0.0.0.0' } else { '127.0.0.1' }
Write-Host "Qingliao: http://127.0.0.1:$Port"
& $chatPython -m uvicorn backend.main:app --host $chatBindAddress --port $Port
