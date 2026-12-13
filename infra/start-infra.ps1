# Start Consul, RabbitMQ and Traefik on the infra laptop (L1) under Windows, with Docker Desktop.
#   powershell -ExecutionPolicy Bypass -File .\infra\start-infra.ps1
# The first run asks for the group's secrets and writes infra\.env (never overwritten).
# Stop everything later with: docker compose -f docker-compose.infra.yml down   (in the infra folder)
$ErrorActionPreference = "Continue"
Set-Location -Path $PSScriptRoot

function Read-PlainSecret($prompt) {
    $secure = Read-Host -Prompt $prompt -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker Desktop is not running: start it, wait for 'Engine running', then run this script again." -ForegroundColor Red
    exit 1
}

$envFile = Join-Path $PSScriptRoot ".env"
if (-not (Test-Path $envFile)) {
    Write-Host "Writing infra\.env (first run). Use the values from the group's paper: letters and digits only."
    $rmq = Read-PlainSecret "RabbitMQ password"
    $email = Read-Host "Admin email (the same one L2 types)"
    $adminPw = Read-PlainSecret "Admin password (8+ characters, the same one L2 types)"
    if ($rmq -notmatch '^[A-Za-z0-9]+$' -or $adminPw -notmatch '^[A-Za-z0-9]{8,}$' -or $email -notmatch '^[^@\s]+@[^@\s]+$') {
        Write-Host "A value is not valid (letters and digits only; admin password 8+ characters). Nothing written. Run again." -ForegroundColor Red
        exit 1
    }
    $chars = [char[]]'abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    $secret = -join (1..50 | ForEach-Object { $chars | Get-Random })
    $lines = @("RABBITMQ_PASSWORD=$rmq", "FIRST_ADMIN_EMAIL=$email", "FIRST_ADMIN_PASSWORD=$adminPw", "DJANGO_SECRET_KEY=$secret")
    [System.IO.File]::WriteAllLines($envFile, [string[]]$lines, (New-Object System.Text.ASCIIEncoding))
}

docker compose -f docker-compose.infra.yml up -d
if ($LASTEXITCODE -ne 0) { Write-Host "docker compose failed: look at the message above." -ForegroundColor Red; exit 1 }
docker compose -f docker-compose.infra.yml ps

$ip = (Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq 'Up' } | Select-Object -First 1).IPv4Address.IPAddress
if ($ip -is [array]) { $ip = $ip[0] }
if (-not $ip) { $ip = "<this laptop's IP: see ipconfig>" }

if (-not (Get-NetFirewallRule -DisplayName 'Sehatii infra' -ErrorAction SilentlyContinue)) {
    Write-Host "WARNING: no firewall rule 'Sehatii infra' yet. In PowerShell 'Run as administrator', run:" -ForegroundColor Yellow
    Write-Host "  New-NetFirewallRule -DisplayName 'Sehatii infra' -Direction Inbound -Protocol TCP -LocalPort 80,8080,8500,5672,15672 -Action Allow" -ForegroundColor Yellow
}

Write-Host ""
Write-Host ("L1-ip (give it to every laptop): {0}" -f $ip) -ForegroundColor Green
Write-Host ("Site      http://{0}/" -f $ip)
Write-Host ("Consul    http://{0}:8500/ui/dc1/services" -f $ip)
Write-Host ("Traefik   http://{0}:8080/dashboard/" -f $ip)
Write-Host ("RabbitMQ  http://{0}:15672/  (user sehatii)" -f $ip)
