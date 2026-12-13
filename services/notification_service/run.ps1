# Start notification-service on a Windows laptop (Windows PowerShell 5.1).
#   powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp 192.168.1.10 -MyIp 192.168.1.21
# Steps: migrate, bootstrap, fetch_public_key, register_consul, waitress.
param(
    [string]$InfraIp,
    [string]$MyIp,
    [int]$Port = 8004,
    [string]$RabbitPassword
)
$ErrorActionPreference = "Continue"
Set-Location -Path $PSScriptRoot
$Py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

function Check-Step($step) {
    if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: $step (exit code $LASTEXITCODE)" -ForegroundColor Red; exit 1 }
}
function Read-PlainSecret($prompt) {
    $secure = Read-Host -Prompt $prompt -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

if (-not $InfraIp -or -not $MyIp) {
    Write-Host "usage: powershell -ExecutionPolicy Bypass -File .\run.ps1 -InfraIp <infra-ip> -MyIp <this-laptop-ip> [-Port 8004]"
    exit 1
}
if (-not (Test-Path $Py)) { Write-Host "No .venv here: run setup.ps1 first." -ForegroundColor Red; exit 1 }

if (-not (Test-Path ".env")) {
    Write-Host "Writing .env (first run)"
    $secret = & $Py -c "import secrets; print(secrets.token_urlsafe(50))"
    $lines = @("SERVICE_NAME=notification", "DJANGO_SECRET_KEY=$secret", "DJANGO_DEBUG=0", "TZ_NAME=Africa/Algiers")
    $rmq = $RabbitPassword
    if (-not $rmq) { $rmq = Read-PlainSecret "RabbitMQ password (RABBITMQ_PASSWORD from the infra laptop)" }
    $lines += "RABBITMQ_USER=sehatii"
    $lines += "RABBITMQ_PASSWORD=$rmq"
    # ASCII, no BOM (the loader also accepts a BOM).
    [System.IO.File]::WriteAllLines((Join-Path $PSScriptRoot ".env"), [string[]]$lines, (New-Object System.Text.ASCIIEncoding))
}

# The parameters always win over .env, so a new network or port needs no edit.
$env:SERVICE_NAME = "notification"
$env:SERVICE_PORT = "$Port"
$env:ADVERTISE_HOST = $MyIp
$env:CONSUL_URL = "http://$($InfraIp):8500"
$env:GATEWAY_URL = "http://$InfraIp"
$env:RABBITMQ_HOST = $InfraIp

& $Py manage.py migrate --noinput
Check-Step "migrate"
& $Py manage.py bootstrap
Check-Step "bootstrap"
& $Py manage.py fetch_public_key
if ($LASTEXITCODE -ne 0) { Write-Host "WARNING: public key not fetched yet; tokens will be refused (401) until you restart this service after auth is up." -ForegroundColor Yellow }
& $Py manage.py register_consul
Check-Step "register_consul"
Write-Host "notification-service listening on 0.0.0.0:$Port (advertised as $MyIp)" -ForegroundColor Green
# The RabbitMQ worker runs next to the API, and is stopped with it.
$worker = Start-Process -FilePath $Py -ArgumentList "manage.py", "consume_events" -NoNewWindow -PassThru
Write-Host "worker started (pid $($worker.Id))"
try {
    & $Py -m waitress --listen=0.0.0.0:$Port --threads=8 notification_service.wsgi:application
} finally {
    if (-not $worker.HasExited) { Stop-Process -Id $worker.Id -Force }
    Write-Host "worker stopped"
}
