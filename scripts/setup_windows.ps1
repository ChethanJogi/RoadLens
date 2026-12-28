# RoadLens - Windows 11 setup script (PowerShell).
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
# It creates a local virtual environment, installs dependencies and runs the data checks.
# It does not deploy anything and does not need administrator rights.

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "== RoadLens setup =="
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "Python was not found. Install Python 3.12 from https://www.python.org/downloads/ and tick 'Add python.exe to PATH'."
    exit 1
}
python --version

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment .venv ..."
    python -m venv .venv
}
$Py = Join-Path $Root ".venv\Scripts\python.exe"
& $Py -m pip install --upgrade pip
& $Py -m pip install -r requirements.lock.txt
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Running data checks ..."
& $Py -m data_pipeline
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "Done. Next steps (choose one):"
Write-Host "  A) Static site (offline demo mode):"
Write-Host "     cd files\roadlens-site ; ..\..\.venv\Scripts\python.exe -m http.server 3000"
Write-Host "     open http://localhost:3000"
Write-Host "  B) Backend API + site (server sign-in, admin, API):"
Write-Host "     `$env:ROADLENS_DEMO_MODE='1' ; .venv\Scripts\python.exe -m uvicorn backend.main:app --port 3000"
Write-Host "     open http://localhost:3000   (demo accounts only when ROADLENS_DEMO_MODE=1)"
Write-Host "  C) Run tests:"
Write-Host "     .venv\Scripts\python.exe -m pytest"
Write-Host ""
Write-Host "Production start (no demo accounts; create an admin first):"
Write-Host "     .venv\Scripts\python.exe -m backend.create_admin admin@example.com `"Admin Name`""
Write-Host "     `$env:ROADLENS_ENV='production' ; `$env:ROADLENS_COOKIE_SECURE='1' ; .venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000"
