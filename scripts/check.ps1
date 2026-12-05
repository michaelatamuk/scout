# Run the local quality gate. Usage: .\scripts\check.ps1
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    throw "No .venv found. Create one with: python -m venv .venv; .\.venv\Scripts\pip install -e '.[dev]'"
}

$env:PYTHONPATH = ""

Write-Host "› ruff" -ForegroundColor Cyan
& .\.venv\Scripts\ruff.exe check src tests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "› mypy" -ForegroundColor Cyan
& .\.venv\Scripts\mypy.exe
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "› pytest" -ForegroundColor Cyan
& .\.venv\Scripts\python.exe -m pytest -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if (Test-Path ".\web\package.json") {
    Write-Host "› web build" -ForegroundColor Cyan
    Push-Location web
    try {
        cmd /c npm run build
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    finally {
        Pop-Location
    }
}

Write-Host "All checks passed." -ForegroundColor Green
