# Serve Scout with HTTP Basic Auth and a Cloudflare quick tunnel.
# Usage: .\scripts\serve-cloud.ps1 [-Port 8766] [-User scout]
# Set SCOUT_LLM_API_KEY first, or enter the model key in Settings after startup.

param(
    [int]$Port = 8766,
    [string]$User = "scout"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$cloudflared = "C:\Program Files (x86)\cloudflared\cloudflared.exe"
if (-not (Test-Path $cloudflared)) {
    $found = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($found) { $cloudflared = $found.Source }
}
if (-not (Test-Path $cloudflared)) {
    throw "cloudflared is not installed. Install it with: winget install --id Cloudflare.cloudflared --exact"
}

$scoutHome = Join-Path $env:USERPROFILE ".scout"
New-Item -ItemType Directory -Force -Path $scoutHome | Out-Null
$credFile = Join-Path $scoutHome "cloud-access.txt"
if (-not (Test-Path $credFile)) {
    $alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
    # Readable but strong: four groups of five unambiguous characters.
    $password = (1..4 | ForEach-Object {
        -join (1..5 | ForEach-Object { $alphabet[(Get-Random -Maximum $alphabet.Length)] })
    }) -join "-"
    $token = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N").Substring(0, 8)
    Set-Content -Path $credFile -Value "user=$User`npassword=$password`ntoken=$token" -Encoding ascii
    icacls $credFile /inheritance:r /grant:r "$($env:USERNAME):(M)" | Out-Null
}
$lines = Get-Content $credFile
$User = (($lines | Where-Object { $_ -like "user=*" }) -replace "^user=", "")
$password = (($lines | Where-Object { $_ -like "password=*" }) -replace "^password=", "")
$tokenLine = $lines | Where-Object { $_ -like "token=*" }
if (-not $tokenLine) {
    $token = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N").Substring(0, 8)
    Add-Content -Path $credFile -Value "token=$token" -Encoding ascii
} else {
    $token = ($tokenLine -replace "^token=", "")
}

$env:SCOUT_ACCESS_USER = $User
$env:SCOUT_ACCESS_PASSWORD = $password
$env:SCOUT_ACCESS_TOKEN = $token
$env:PYTHONPATH = ""

$owners = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique
foreach ($owner in $owners) { Stop-Process -Id $owner -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 1

$server = Start-Process -FilePath ".\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "scout", "serve", "--no-open", "--port", "$Port" `
    -WorkingDirectory $root -WindowStyle Hidden -PassThru
Start-Sleep -Seconds 3

Write-Host ""
Write-Host "Scout cloud access" -ForegroundColor Green
Write-Host "  local:    http://127.0.0.1:$Port"
Write-Host "  user:     $User"
Write-Host "  password: $password"
Write-Host "  credentials file: $credFile"
Write-Host "  one-click:  https://<tunnel-host>/?access=$token"
Write-Host ""
if (-not $env:SCOUT_LLM_API_KEY) {
    Write-Host "  note: SCOUT_LLM_API_KEY is not set; enter the key in Settings after startup." -ForegroundColor Yellow
}
Write-Host "Starting Cloudflare quick tunnel. Press Ctrl+C to stop the tunnel (the local server keeps running)." -ForegroundColor Cyan
Write-Host ""

& $cloudflared tunnel --url "http://127.0.0.1:$Port" --no-autoupdate

