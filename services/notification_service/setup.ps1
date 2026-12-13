# Create .venv and install notification-service's requirements (Windows PowerShell 5.1).
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1
$ErrorActionPreference = "Continue"
Set-Location -Path $PSScriptRoot
$base = $null
foreach ($candidate in @(@("py", "-3.13"), @("py", "-3.12"), @("python"))) {
    $exe = $candidate[0]
    $args2 = @()
    if ($candidate.Length -gt 1) { $args2 = $candidate[1..($candidate.Length - 1)] }
    if (Get-Command $exe -ErrorAction SilentlyContinue) {
        & $exe @args2 -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { $base = $candidate; break }
    }
}
if (-not $base) {
    Write-Host "Python 3.12+ not found. Install it: winget install -e --id Python.Python.3.13" -ForegroundColor Red
    exit 1
}
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    $exe = $base[0]
    $args2 = @()
    if ($base.Length -gt 1) { $args2 = $base[1..($base.Length - 1)] }
    & $exe @args2 -m venv .venv
    if ($LASTEXITCODE -ne 0) { Write-Host "venv creation failed" -ForegroundColor Red; exit 1 }
}
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { Write-Host "pip install failed" -ForegroundColor Red; exit 1 }
Write-Host "setup done for notification-service. Next: powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <infra-ip> -MyIp <this-ip>" -ForegroundColor Green
