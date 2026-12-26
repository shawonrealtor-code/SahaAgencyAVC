# Saha AVC - permanent Cloudflare tunnel (one-time setup, run as Administrator).
#   powershell -ExecutionPolicy Bypass -File .\CLOUDFLARE-SETUP.ps1 -Hostname avc-api.YOURDOMAIN.com
#
# Makes this PC's backend (localhost:8081) reachable at https://<Hostname> through a named
# Cloudflare tunnel installed as a Windows service: it starts with Windows (before anyone signs in),
# reconnects by itself, and the address never changes. Replaces ONLINE.ps1 (ngrok) for daily use.
#
# Needs: a free Cloudflare account, and the domain in -Hostname added to that account
# (its nameservers pointing to Cloudflare). The PC must still be on and not asleep.
param(
  [Parameter(Mandatory = $true)][string]$Hostname,
  [string]$TunnelName = 'saha-avc'
)
Set-Location $PSScriptRoot
$ErrorActionPreference = 'Stop'

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
  [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) {
  Write-Host "Run this as Administrator: right-click PowerShell > Run as administrator." -ForegroundColor Red; exit 1
}

# 1. Install cloudflared once.
if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
  Write-Host "Installing cloudflared..." -ForegroundColor Cyan
  winget install --id Cloudflare.cloudflared -e --accept-source-agreements --accept-package-agreements
  $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}
$exe = (Get-Command cloudflared -ErrorAction SilentlyContinue).Source
if (-not $exe) { Write-Host "cloudflared not found. Open a new Administrator PowerShell and run this again." -ForegroundColor Red; exit 1 }

$cfDir = Join-Path $env:USERPROFILE '.cloudflared'
New-Item -ItemType Directory -Force -Path $cfDir | Out-Null

# 2. Sign in to Cloudflare (opens the browser: pick the domain of -Hostname).
if (-not (Test-Path (Join-Path $cfDir 'cert.pem'))) {
  Write-Host "A browser window opens: sign in to Cloudflare and click the domain for $Hostname." -ForegroundColor Cyan
  & $exe tunnel login
  if (-not (Test-Path (Join-Path $cfDir 'cert.pem'))) { Write-Host "Cloudflare sign-in did not finish." -ForegroundColor Red; exit 1 }
}

# 3. Create the tunnel (or reuse it).
$ErrorActionPreference = 'Continue'
$list = & $exe tunnel list --output json 2>$null | ConvertFrom-Json
$tunnel = $list | Where-Object { $_.name -eq $TunnelName } | Select-Object -First 1
if (-not $tunnel) {
  & $exe tunnel create $TunnelName
  $list = & $exe tunnel list --output json 2>$null | ConvertFrom-Json
  $tunnel = $list | Where-Object { $_.name -eq $TunnelName } | Select-Object -First 1
}
if (-not $tunnel) { Write-Host "Could not create the tunnel '$TunnelName'." -ForegroundColor Red; exit 1 }
$id = $tunnel.id
$creds = Join-Path $cfDir "$id.json"
Write-Host "Tunnel: $TunnelName ($id)" -ForegroundColor Green

# 4. Point the hostname at the tunnel (creates the DNS record in Cloudflare).
& $exe tunnel route dns --overwrite-dns $TunnelName $Hostname

# 5. Config for the Windows service (kept outside the user profile so the service can read it).
$svcDir = Join-Path $env:ProgramData 'SahaAVC\cloudflared'
New-Item -ItemType Directory -Force -Path $svcDir | Out-Null
Copy-Item $creds (Join-Path $svcDir "$id.json") -Force
$config = Join-Path $svcDir 'config.yml'
@"
tunnel: $id
credentials-file: $(Join-Path $svcDir "$id.json")
ingress:
  - hostname: $Hostname
    service: http://127.0.0.1:8081
  - service: http_status:404
"@ | Set-Content -Path $config -Encoding ASCII

# 6. Install / refresh the Windows service.
if (Get-Service cloudflared -ErrorAction SilentlyContinue) {
  Stop-Service cloudflared -ErrorAction SilentlyContinue
  & $exe service uninstall *> $null
  Start-Sleep -Seconds 2
}
& $exe --config $config service install
Set-Service cloudflared -StartupType Automatic
# Restart the service by itself if it ever crashes.
sc.exe failure cloudflared reset= 86400 actions= restart/5000/restart/5000/restart/30000 | Out-Null
Start-Service cloudflared -ErrorAction SilentlyContinue

# 7. Check.
Write-Host "Checking https://$Hostname/health ..." -ForegroundColor Cyan
$ok = $false
foreach ($i in 1..20) {
  try { if ((Invoke-RestMethod "https://$Hostname/health" -TimeoutSec 5).status -eq 'healthy') { $ok = $true; break } } catch {}
  Start-Sleep -Seconds 3
}
if ($ok) {
  Write-Host "Online: https://$Hostname" -ForegroundColor Green
} else {
  Write-Host "The tunnel is installed, but https://$Hostname/health did not answer yet." -ForegroundColor Yellow
  Write-Host "Make sure the backend runs (START.ps1) and wait a minute for DNS. Service status: Get-Service cloudflared" -ForegroundColor Yellow
}
Write-Host ""
Write-Host "Last step: put https://$Hostname first in avatar-frontend\public\backend.json and push to GitHub." -ForegroundColor Cyan
Write-Host 'Example:  { "api": ["https://' + $Hostname + '", "https://retorted-sprite-sprinkler.ngrok-free.dev"] }' -ForegroundColor Cyan
