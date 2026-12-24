param(
  [int]$Port = 8000,
  [int]$WaitSeconds = 90
)

$ErrorActionPreference = "Stop"

$TaskName = "BhashaIntent-AutoStart"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $RepoRoot "logs"
$VbsPath = Join-Path $PSScriptRoot "run_hidden.vbs"
$SupervisorPath = Join-Path $PSScriptRoot "service_supervisor.ps1"
$TunnelUrlFile = Join-Path $LogDir "tunnel_url.txt"
$HealthUrl = "http://127.0.0.1:$Port/api/health"

$supRunning = Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -and $_.CommandLine -match "service_supervisor\.ps1" }

if ($supRunning) {
  Write-Host "[BhashaIntent] Supervisor is already running (PID=$($supRunning[0].ProcessId)). No duplicate started." -ForegroundColor Yellow
} else {
  $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
  if ($task) {
    Write-Host "[BhashaIntent] Starting via Scheduled Task '$TaskName'..." -ForegroundColor Cyan
    Start-ScheduledTask -TaskName $TaskName
  } else {
    Write-Host "[BhashaIntent] Starting supervisor hidden via wscript..." -ForegroundColor Cyan
    Start-Process -FilePath "wscript.exe" -ArgumentList "//B //Nologo `"$VbsPath`" `"$SupervisorPath`"" -WorkingDirectory $RepoRoot
  }
}

# Wait for backend health
$healthy = $false
$deadline = (Get-Date).AddSeconds($WaitSeconds)
while ((Get-Date) -lt $deadline) {
  try {
    $r = Invoke-WebRequest -Uri $HealthUrl -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
    if ($r.StatusCode -eq 200) {
      $healthy = $true
      break
    }
  } catch {}
  Start-Sleep -Seconds 2
}

if (-not $healthy) {
  Write-Host "[BhashaIntent] Backend did not respond healthy within ${WaitSeconds}s. Check logs with scripts\view_logs.ps1." -ForegroundColor Red
  exit 1
}

Write-Host "[BhashaIntent] Backend is healthy at http://127.0.0.1:$Port" -ForegroundColor Green

# Wait briefly for tunnel URL file
$tunnelUrl = ""
$tDeadline = (Get-Date).AddSeconds(25)
while ((Get-Date) -lt $tDeadline) {
  if (Test-Path $TunnelUrlFile) {
    $candidate = (Get-Content -Path $TunnelUrlFile -Raw -ErrorAction SilentlyContinue).Trim()
    if ($candidate) {
      $tunnelUrl = $candidate
      break
    }
  }
  Start-Sleep -Seconds 1
}

if ($tunnelUrl) {
  Write-Host "[BhashaIntent] Cloudflare Tunnel URL: $tunnelUrl" -ForegroundColor Green
  Write-Host "[BhashaIntent] Open website: https://bhashaintent.pages.dev/?api=$tunnelUrl" -ForegroundColor Cyan
} else {
  Write-Host "[BhashaIntent] Tunnel URL not captured yet. Check with scripts\status_service.ps1 or scripts\view_logs.ps1 -Log tunnel." -ForegroundColor Yellow
}
