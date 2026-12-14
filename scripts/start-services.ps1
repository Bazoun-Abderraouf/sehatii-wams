# Starts several Sehatii services on this laptop, each in its own window, in the right order
# (Windows PowerShell 5.1). Used for the two-PC setup (docs/TWO_PC_SETUP.en.md):
#   PC1: powershell -ExecutionPolicy Bypass -File .\scripts\start-services.ps1 -InfraIp <PC1-ip> -Services auth,ui
#   PC2: powershell -ExecutionPolicy Bypass -File .\scripts\start-services.ps1 -InfraIp <PC1-ip> -Services directory,directory2,booking,notification
# To restart one service later (for example after Ctrl+C during the demo), run it again with only that service.
# "directory2" is the second directory instance (port 8012, same folder and database as directory).
param(
    [string]$InfraIp,
    [string]$MyIp,
    [string[]]$Services
)
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot

$Table = [ordered]@{
    "auth"         = @{ Folder = "auth_service";         Port = 8001 }
    "directory"    = @{ Folder = "directory_service";    Port = 8002 }
    "directory2"   = @{ Folder = "directory_service";    Port = 8012 }
    "booking"      = @{ Folder = "booking_service";      Port = 8003 }
    "notification" = @{ Folder = "notification_service"; Port = 8004 }
    "ui"           = @{ Folder = "ui_service";           Port = 8000 }
}

function Read-PlainSecret($prompt) {
    $secure = Read-Host -Prompt $prompt -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

function Test-Port($hostName, $port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $task = $client.ConnectAsync($hostName, $port)
        return ($task.Wait(2000) -and $client.Connected)
    } catch { return $false }
    finally { $client.Close() }
}

function Test-Health($port) {
    try {
        $r = Invoke-WebRequest -Uri ("http://127.0.0.1:{0}/health/" -f $port) -UseBasicParsing -TimeoutSec 3
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

function Read-InfraEnv($key) {
    $file = Join-Path $Root "infra\.env"
    if (-not (Test-Path $file)) { return $null }
    foreach ($line in Get-Content $file) {
        if ($line -match ("^{0}=(.*)$" -f [regex]::Escape($key))) { return $Matches[1] }
    }
    return $null
}

if (-not $InfraIp -or -not $Services) {
    Write-Host "usage: powershell -ExecutionPolicy Bypass -File .\scripts\start-services.ps1 -InfraIp <PC1-ip> -Services auth,ui [-MyIp <this-laptop-ip>]"
    Write-Host ("services: {0}" -f (($Table.Keys) -join ", "))
    exit 1
}

# "-Services auth,ui" arrives as one string when called with -File: split it.
$wanted = @()
foreach ($s in $Services) { $wanted += ($s -split "[,\s]+" | Where-Object { $_ }) }
$wanted = $wanted | ForEach-Object { $_.ToLower() }
foreach ($s in $wanted) {
    if (-not $Table.Contains($s)) { Write-Host ("unknown service: {0}" -f $s) -ForegroundColor Red; exit 1 }
}
$ordered = @($Table.Keys | Where-Object { $wanted -contains $_ })

if (-not $MyIp) {
    $MyIp = (Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq 'Up' } | Select-Object -First 1).IPv4Address.IPAddress
    if ($MyIp -is [array]) { $MyIp = $MyIp[0] }
}
if (-not $MyIp) { Write-Host "Could not find this laptop's IP: run ipconfig and pass -MyIp <ip>." -ForegroundColor Red; exit 1 }
Write-Host ("This laptop: {0}   Infrastructure (PC1): {1}" -f $MyIp, $InfraIp) -ForegroundColor Cyan

# 1. The infrastructure must be reachable from here.
$bad = @()
foreach ($p in 8500, 5672, 80) { if (-not (Test-Port $InfraIp $p)) { $bad += $p } }
if ($bad.Count -gt 0) {
    Write-Host ("Cannot reach {0} on port(s) {1}." -f $InfraIp, ($bad -join ", ")) -ForegroundColor Red
    Write-Host "Check: same Wi-Fi or hotspot on both PCs, infrastructure started on PC1 (infra\start-infra.ps1), firewall rule 'Sehatii infra' on PC1." -ForegroundColor Red
    exit 1
}
Write-Host "Infrastructure reachable: Consul, RabbitMQ, Traefik." -ForegroundColor Green

# 2. Each service needs its virtual environment.
foreach ($s in $ordered) {
    $py = Join-Path $Root ("services\{0}\.venv\Scripts\python.exe" -f $Table[$s].Folder)
    if (-not (Test-Path $py)) {
        Write-Host ("No .venv for {0}: run services\{1}\setup.ps1 first." -f $s, $Table[$s].Folder) -ForegroundColor Red
        exit 1
    }
}

# 3. Firewall: the ports of these services must accept connections from the other PC.
$ports = @($ordered | ForEach-Object { $Table[$_].Port } | Sort-Object -Unique)
if (-not (Get-NetFirewallRule -DisplayName 'Sehatii services' -ErrorAction SilentlyContinue)) {
    Write-Host "WARNING: no firewall rule 'Sehatii services' yet. In PowerShell 'Run as administrator', run:" -ForegroundColor Yellow
    Write-Host ("  New-NetFirewallRule -DisplayName 'Sehatii services' -Direction Inbound -Protocol TCP -LocalPort {0} -Action Allow" -f ($ports -join ",")) -ForegroundColor Yellow
}

# 4. Secrets, asked once (only on the first run, when the service has no .env yet).
$adminEmail = $null; $adminPassword = $null; $rabbit = $null
if ($ordered -contains "auth" -and -not (Test-Path (Join-Path $Root "services\auth_service\.env"))) {
    $adminEmail = Read-InfraEnv "FIRST_ADMIN_EMAIL"
    $adminPassword = Read-InfraEnv "FIRST_ADMIN_PASSWORD"
    if (-not $adminEmail) { $adminEmail = Read-Host "Admin email (the one on the paper)" }
    if (-not $adminPassword) { $adminPassword = Read-PlainSecret "Admin password (the one on the paper)" }
}
$needRabbit = $false
foreach ($s in "booking", "notification") {
    if ($ordered -contains $s -and -not (Test-Path (Join-Path $Root ("services\{0}\.env" -f $Table[$s].Folder)))) { $needRabbit = $true }
}
if ($needRabbit) {
    $rabbit = Read-InfraEnv "RABBITMQ_PASSWORD"
    if (-not $rabbit) { $rabbit = Read-PlainSecret "RabbitMQ password (the one on the paper)" }
}

# 5. Start each service in its own window, then wait until it answers on /health/.
foreach ($s in $ordered) {
    $port = $Table[$s].Port
    if (Test-Health $port) { Write-Host ("{0} is already running on port {1}: skipped." -f $s, $port) -ForegroundColor Green; continue }
    $file = Join-Path $Root ("services\{0}\run.ps1" -f $Table[$s].Folder)
    # The window gets a title ("Sehatii notification :8004") so the operator finds it during the demo.
    # The command goes in encoded form: no quoting problem with spaces in the folder path.
    $q = { param($v) "'" + ($v -replace "'", "''") + "'" }
    $cmd = "`$Host.UI.RawUI.WindowTitle = " + (& $q ("Sehatii {0} :{1}" -f $s, $port)) + "; & " + (& $q $file) +
        " -InfraIp " + (& $q $InfraIp) + " -MyIp " + (& $q $MyIp) + " -Port $port"
    if ($s -eq "auth" -and $adminEmail) { $cmd += " -AdminEmail " + (& $q $adminEmail) + " -AdminPassword " + (& $q $adminPassword) }
    if (($s -eq "booking" -or $s -eq "notification") -and $rabbit) { $cmd += " -RabbitPassword " + (& $q $rabbit) }
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($cmd))
    Start-Process powershell -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-EncodedCommand", $encoded) | Out-Null
    Write-Host ("Starting {0} on port {1} (its own window)..." -f $s, $port) -NoNewline
    $ok = $false
    for ($i = 0; $i -lt 90; $i++) {
        Start-Sleep -Seconds 2
        if (Test-Health $port) { $ok = $true; break }
        Write-Host "." -NoNewline
    }
    Write-Host ""
    if (-not $ok) {
        Write-Host ("{0} did not answer within 3 minutes: read the red lines in its window, then run this script again." -f $s) -ForegroundColor Red
        exit 1
    }
    Write-Host ("{0} is up on {1}:{2}" -f $s, $MyIp, $port) -ForegroundColor Green
}

Write-Host ""
Write-Host "All started. Keep every service window open: closing one stops that service." -ForegroundColor Green
Write-Host ("Consul: http://{0}:8500/ui/dc1/services" -f $InfraIp)
