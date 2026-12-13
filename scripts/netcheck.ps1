# Per-laptop network check (Windows PowerShell 5.1): this laptop's IP and the infra laptop's ports.
#   powershell -ExecutionPolicy Bypass -File .\scripts\netcheck.ps1 -InfraIp 192.168.1.10
param([string]$InfraIp)
if (-not $InfraIp) { Write-Host "usage: powershell -ExecutionPolicy Bypass -File .\scripts\netcheck.ps1 -InfraIp <infra-ip>"; exit 1 }
Write-Host "This laptop: $env:COMPUTERNAME"
Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
    ForEach-Object { Write-Host ("IPv4 {0} on {1}" -f $_.IPAddress, $_.InterfaceAlias) }
Get-NetConnectionProfile | ForEach-Object { Write-Host ("Network '{0}' on {1}: {2}" -f $_.Name, $_.InterfaceAlias, $_.NetworkCategory) }
$failed = $false
foreach ($port in 8500, 5672, 80, 8080) {
    $client = New-Object System.Net.Sockets.TcpClient
    $ok = $false
    try { $ok = $client.ConnectAsync($InfraIp, $port).Wait(3000) } catch { $ok = $false }
    $client.Close()
    if ($ok) { Write-Host ("OK    {0}:{1}" -f $InfraIp, $port) -ForegroundColor Green }
    else { Write-Host ("FAIL  {0}:{1}" -f $InfraIp, $port) -ForegroundColor Red; $failed = $true }
}
if ($failed) { Write-Host "NETCHECK: some ports unreachable (firewall on the infra laptop? same Wi-Fi? infra started?)"; exit 1 }
Write-Host "NETCHECK: all OK"
