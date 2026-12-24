param(
  [int]$Port = 8000
)

$ErrorActionPreference = "Continue"

$TaskName = "BhashaIntent-AutoStart"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $RepoRoot "logs"
$StopSentinel = Join-Path $LogDir ".stop_requested"

New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
"stop" | Set-Content -Path $StopSentinel -Encoding UTF8 -Force

# Give supervisor a moment to shut down cleanly
Start-Sleep -Seconds 4

$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($task -and $task.State -eq "Running") {
  Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
}

# Stop lingering supervisor processes
$sups = Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -and $_.CommandLine -match "service_supervisor\.ps1" }
foreach ($p in $sups) {
  Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
}

# Stop lingering uvicorn backend processes on our port (including uv child python.exe)
$pyProcs = Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
  Where-Object {
    $_.CommandLine -and
    $_.CommandLine -match "uvicorn" -and
    $_.CommandLine -match "app:app" -and
    $_.CommandLine -match "--port\s+$Port(\s|$)"
  }
foreach ($p in $pyProcs) {
  Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
}

# Stop lingering cloudflared tunnel processes targeting our port or named config
$cfProcs = Get-CimInstance Win32_Process -Filter "Name='cloudflared.exe'" -ErrorAction SilentlyContinue |
  Where-Object {
    $_.CommandLine -and (
      $_.CommandLine -match "127\.0\.0\.1:$Port" -or
      $_.CommandLine -match "localhost:$Port" -or
      $_.CommandLine -match "config\.yml" -or
      $_.CommandLine -match "tunnel\s+--protocol\s+\S+\s+run"
    )
  }
foreach ($p in $cfProcs) {
  Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
}

Remove-Item -Path $StopSentinel -Force -ErrorAction SilentlyContinue
Write-Host "[BhashaIntent] Stopped supervisor, backend (port $Port), and Cloudflare Tunnel." -ForegroundColor Green
