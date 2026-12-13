# Seed the demo data and run the checks from the infra laptop (L1) under Windows.
#   powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp <L1-ip> -Seed   (first time: seed, then test)
#   powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp <L1-ip>         (test only: smoke test + deployment check)
# The admin credentials are read from infra\.env (written by infra\start-infra.ps1).
param(
    [string]$InfraIp,
    [switch]$Seed
)
$ErrorActionPreference = "Continue"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location -Path $repo

if (-not $InfraIp) {
    Write-Host "usage: powershell -ExecutionPolicy Bypass -File .\scripts\run_checks.ps1 -InfraIp <L1-ip> [-Seed]"
    exit 1
}
$envFile = Join-Path $repo "infra\.env"
if (-not (Test-Path $envFile)) { Write-Host "No infra\.env: run infra\start-infra.ps1 first." -ForegroundColor Red; exit 1 }
$cfg = @{}
Get-Content $envFile | ForEach-Object { if ($_ -match '^\s*([A-Z_]+)=(.*)$') { $cfg[$Matches[1]] = $Matches[2].Trim() } }

$py = Join-Path $repo ".venv-scripts\Scripts\python.exe"
if (-not (Test-Path $py)) {
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) { Write-Host "Python is missing: winget install -e --id Python.Python.3.13, reopen PowerShell, run again." -ForegroundColor Red; exit 1 }
    $base = $null
    foreach ($v in '-3.13', '-3.12') { & py $v -c "print(1)" *> $null; if ($LASTEXITCODE -eq 0) { $base = $v; break } }
    if (-not $base) { Write-Host "Python 3.12+ not found: winget install -e --id Python.Python.3.13" -ForegroundColor Red; exit 1 }
    & py $base -m venv .venv-scripts
    & $py -m pip install -q requests
    if ($LASTEXITCODE -ne 0) { Write-Host "pip install requests failed (internet?)" -ForegroundColor Red; exit 1 }
}

$env:PYTHONIOENCODING = 'utf-8'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$gateway = "http://{0}" -f $InfraIp
$consul = "http://{0}:8500" -f $InfraIp
$traefik = "http://{0}:8080" -f $InfraIp
$proof = Join-Path $repo "docs\deployment-proof"
if (-not (Test-Path $proof)) { New-Item -ItemType Directory -Path $proof | Out-Null }

if ($Seed) {
    & $py scripts\seed_demo.py --gateway $gateway --admin-email $cfg['FIRST_ADMIN_EMAIL'] --admin-password $cfg['FIRST_ADMIN_PASSWORD']
    if ($LASTEXITCODE -ne 0) { Write-Host "The seed failed: is every service green in Consul?" -ForegroundColor Red; exit 1 }
}

$smoke = & $py scripts\smoke_test.py --gateway $gateway --consul $consul 2>&1 | Out-String
$smoke
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
[System.IO.File]::WriteAllText((Join-Path $proof "smoke_test_$stamp.txt"), $smoke, (New-Object System.Text.UTF8Encoding($false)))
& $py scripts\check_deployment.py --consul $consul --traefik $traefik
Write-Host ("Saved: docs\deployment-proof\smoke_test_{0}.txt and the check_deployment file next to it." -f $stamp) -ForegroundColor Green
