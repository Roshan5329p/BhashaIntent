param(
  [int]$Port = 8000
)

$ErrorActionPreference = "Continue"

$TaskName = "BhashaIntent-AutoStart"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $RepoRoot "logs"
$StateFile = Join-Path $LogDir "service_state.json"
$TunnelUrlFile = Join-Path $LogDir "tunnel_url.txt"
$HealthUrl = "http://127.0.0.1:$Port/api/health"

Write-Host "=== BhashaIntent Service Status ===" -ForegroundColor Cyan

# Scheduled task
$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($task) {
  Write-Host ("Scheduled Task : {0} ({1})" -f $TaskName, $task.State)
} else {
  Write-Host ("Scheduled Task : {0} (NOT installed)" -f $TaskName) -ForegroundColor Yellow
}

# Supervisor
$sups = @(Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -and $_.CommandLine -match "service_supervisor\.ps1" })
Write-Host ("Supervisor     : {0}" -f ($(if ($sups.Count -gt 0) { "RUNNING (PID=$($sups[0].ProcessId))" } else { "STOPPED" })))

# State metadata
$state = $null
if (Test-Path $StateFile) {
  try { $state = Get-Content -Path $StateFile -Raw | ConvertFrom-Json } catch {}
}

# Backend processes & health
$pyProcs = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
  Where-Object {
    $_.CommandLine -and
    $_.CommandLine -match "uvicorn" -and
    $_.CommandLine -match "app:app" -and
    $_.CommandLine -match "--port\s+$Port(\s|$)"
  })
$healthStatus = "UNREACHABLE"
$healthDetail = ""
try {
  $h = Invoke-RestMethod -Uri $HealthUrl -TimeoutSec 3 -ErrorAction Stop
  $healthStatus = "HEALTHY ($($h.status))"
  $healthDetail = " | asr=$($h.asr_backend)/$($h.asr_model) | nlu=$($h.intent_model_version)"
} catch {}
$modeStr = if ($state -and $state.backend_mode) { $state.backend_mode } else { "unknown" }
$restartsStr = if ($state) { $state.backend_restarts } else { 0 }
$pidsStr = if ($pyProcs.Count -gt 0) { ($pyProcs.ProcessId -join ", ") } else { "none" }
Write-Host ("Backend        : {0} | mode={1} | pids={2} | restarts={3}{4}" -f $healthStatus, $modeStr, $pidsStr, $restartsStr, $healthDetail)

# Tunnel processes & URL
$cfProcs = @(Get-CimInstance Win32_Process -Filter "Name='cloudflared.exe'" -ErrorAction SilentlyContinue |
  Where-Object {
    $_.CommandLine -and (
      $_.CommandLine -match "127\.0\.0\.1:$Port" -or
      $_.CommandLine -match "localhost:$Port" -or
      $_.CommandLine -match "config\.yml" -or
      $_.CommandLine -match "tunnel\s+--protocol\s+\S+\s+run"
    )
  })
$tMode = if ($state -and $state.tunnel_mode) { $state.tunnel_mode } else { "unknown" }
$tRestarts = if ($state) { $state.tunnel_restarts } else { 0 }
$tUrl = ""
if ($cfProcs.Count -gt 0) {
  if (Test-Path $TunnelUrlFile) {
    $tUrl = (Get-Content -Path $TunnelUrlFile -Raw -ErrorAction SilentlyContinue).Trim()
  } elseif ($state -and $state.tunnel_url) {
    $tUrl = $state.tunnel_url
  }
  if (-not $tUrl -and (Test-Path (Join-Path $LogDir "tunnel_stderr.log"))) {
    $raw = Get-Content -Path (Join-Path $LogDir "tunnel_stderr.log") -Raw -ErrorAction SilentlyContinue
    if ($raw -and ($raw -match "(https://[a-z0-9.-]+\.trycloudflare\.com)")) {
      $tUrl = $Matches[1]
    }
  }
}
$tPids = if ($cfProcs.Count -gt 0) { ($cfProcs.ProcessId -join ", ") } else { "none" }
Write-Host ("Cloudflared    : {0} | mode={1} | pids={2} | restarts={3}" -f ($(if ($cfProcs.Count -gt 0) { "RUNNING" } else { "STOPPED" }), $tMode, $tPids, $tRestarts))
if ($tUrl) {
  Write-Host ("Tunnel URL     : {0}" -f $tUrl) -ForegroundColor Green
  Write-Host ("Website Link   : https://bhashaintent.pages.dev/?api={0}" -f $tUrl) -ForegroundColor Cyan
} else {
  Write-Host "Tunnel URL     : (not available)" -ForegroundColor Yellow
}
Write-Host ("Logs Folder    : {0}" -f $LogDir)
