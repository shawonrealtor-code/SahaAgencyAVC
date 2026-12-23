# Saha AVC - starts everything and opens the concierge screen.
#   powershell -ExecutionPolicy Bypass -File .\START.ps1
# It waits for each part to be ready (Docker, Ollama, voice, backend, screen) instead of
# giving up, so it also works right after the PC starts, when everything is still loading.
Set-Location $PSScriptRoot

function Ok($url) {
  try { Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 5 | Out-Null; return $true } catch { return $false }
}
function Listening($port) {
  [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}
# Waits until $test returns true, up to $seconds. Returns true if it became ready.
function WaitFor($name, $seconds, [scriptblock]$test) {
  $until = (Get-Date).AddSeconds($seconds)
  Write-Host "Waiting for $name..." -NoNewline
  while ((Get-Date) -lt $until) {
    if (& $test) { Write-Host " ready" -ForegroundColor Green; return $true }
    Write-Host "." -NoNewline
    Start-Sleep -Seconds 3
  }
  Write-Host " not ready" -ForegroundColor Red
  return $false
}

# 1. Docker Desktop
docker info *> $null
if ($LASTEXITCODE -ne 0) {
  $exe = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
  if (-not (Get-Process 'Docker Desktop' -ErrorAction SilentlyContinue) -and (Test-Path $exe)) { Start-Process $exe }
}
if (-not (WaitFor 'Docker' 180 { docker info *> $null; $LASTEXITCODE -eq 0 })) {
  Write-Host "Docker did not start. Open Docker Desktop, wait until it says 'running', then run START again." -ForegroundColor Red; exit 1
}

# 2. Ollama (the AI)
if (-not (Ok 'http://127.0.0.1:11434/api/tags')) {
  $app = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama app.exe'
  if (Test-Path $app) { Start-Process $app }
  elseif (Get-Command ollama -ErrorAction SilentlyContinue) { Start-Process ollama -ArgumentList 'serve' -WindowStyle Hidden }
}
if (-not (WaitFor 'Ollama' 90 { Ok 'http://127.0.0.1:11434/api/tags' })) {
  Write-Host "Ollama did not start. Open Ollama from the Start menu, then run START again." -ForegroundColor Red; exit 1
}

# 3. Kokoro (her voice): the Docker container that publishes port 8880
if (-not (Listening 8880)) {
  $kokoro = docker ps -a --filter 'publish=8880' --format '{{.Names}}' | Select-Object -First 1
  if ($kokoro) { docker start $kokoro *> $null }
}
if (-not (WaitFor 'voice (Kokoro)' 90 { Listening 8880 })) {
  Write-Host "The voice is not running: premade videos still work, live answers will be silent." -ForegroundColor Yellow
}

# 4. Backend
docker compose up -d
if ($LASTEXITCODE -ne 0) { Write-Host "Docker could not start the backend. Run: docker compose up -d --build" -ForegroundColor Red; exit 1 }
if (-not (WaitFor 'backend' 120 { Ok 'http://127.0.0.1:8081/health' })) {
  Write-Host "The backend did not answer. See: docker logs saha-avc-api" -ForegroundColor Red; exit 1
}

# 5. Screen server (skipped if autostart already runs it)
if (-not (Listening 5173)) {
  Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\avatar-frontend'; npm.cmd run dev"
}
if (-not (WaitFor 'screen' 90 { Ok 'http://127.0.0.1:5173' })) {
  Write-Host "The screen server did not start. Check the window running 'npm run dev'." -ForegroundColor Red; exit 1
}

Start-Process "http://localhost:5173"
Write-Host "Opened http://localhost:5173 - press F11 in Chrome for full screen." -ForegroundColor Green
$ip = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
       Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' -and $_.PrefixOrigin -ne 'WellKnown' } |
       Select-Object -First 1).IPAddress
if ($ip) { Write-Host "Other devices on the same Wi-Fi: http://$($ip):5173" -ForegroundColor Cyan }
Write-Host "Using the hosted website (securepayllc.com)? Also run:  powershell -ExecutionPolicy Bypass -File .\ONLINE.ps1" -ForegroundColor Cyan
