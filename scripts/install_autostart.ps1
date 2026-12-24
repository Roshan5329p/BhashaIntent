param(
  [switch]$LocalMT,
  [switch]$StartNow,
  [int]$Port = 8000,
  [string]$WhisperModelGpu = "small",
  [string]$WhisperModelCpu = "tiny",
  [string]$NamedTunnelName = "",
  [string]$NamedTunnelHostname = "",
  [string]$TunnelTokenFile = "",
  [string]$TunnelProtocol = "http2"
)

$ErrorActionPreference = "Stop"

$TaskName = "BhashaIntent-AutoStart"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$VbsPath = Join-Path $PSScriptRoot "run_hidden.vbs"
$SupervisorPath = Join-Path $PSScriptRoot "service_supervisor.ps1"
$ConfigDir = Join-Path $env:LOCALAPPDATA "BhashaIntent"
$ConfigPath = Join-Path $ConfigDir "service_config.json"

if (-not (Test-Path $VbsPath)) { throw "Missing launcher: $VbsPath" }
if (-not (Test-Path $SupervisorPath)) { throw "Missing supervisor: $SupervisorPath" }

# Save private config outside the git repository
New-Item -ItemType Directory -Path $ConfigDir -Force | Out-Null
$cfg = [ordered]@{
  Port                = $Port
  LocalMT             = [bool]$LocalMT
  WhisperModelGpu     = $WhisperModelGpu
  WhisperModelCpu     = $WhisperModelCpu
  NamedTunnelName     = $NamedTunnelName
  NamedTunnelHostname = $NamedTunnelHostname
  TunnelTokenFile     = $TunnelTokenFile
  TunnelProtocol      = $TunnelProtocol
}
$cfg | ConvertTo-Json -Depth 3 | Set-Content -Path $ConfigPath -Encoding UTF8 -Force
Write-Host "[BhashaIntent] Saved private config to $ConfigPath" -ForegroundColor Gray

# Build Scheduled Task (runs hidden at user sign-in, no admin required)
$action = New-ScheduledTaskAction `
  -Execute "wscript.exe" `
  -Argument "//B //Nologo `"$VbsPath`" `"$SupervisorPath`"" `
  -WorkingDirectory $RepoRoot

$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME

$settings = New-ScheduledTaskSettingsSet `
  -AllowStartIfOnBatteries `
  -DontStopIfGoingOnBatteries `
  -ExecutionTimeLimit ([TimeSpan]::Zero) `
  -MultipleInstances IgnoreNew `
  -RestartCount 3 `
  -RestartInterval (New-TimeSpan -Minutes 1)
$settings.Priority = 5

$principal = New-ScheduledTaskPrincipal `
  -UserId $env:USERNAME `
  -LogonType Interactive `
  -RunLevel Limited

Register-ScheduledTask `
  -TaskName $TaskName `
  -Action $action `
  -Trigger $trigger `
  -Settings $settings `
  -Principal $principal `
  -Description "Starts BhashaIntent local FastAPI backend (GPU with CPU fallback) and Cloudflare Tunnel silently on sign-in." `
  -Force | Out-Null

Write-Host "[BhashaIntent] Registered Windows Scheduled Task '$TaskName' (AtLogOn for $env:USERNAME, hidden background)." -ForegroundColor Green

if ($StartNow) {
  & (Join-Path $PSScriptRoot "start_service.ps1")
} else {
  Write-Host "[BhashaIntent] To start now, run: powershell -ExecutionPolicy Bypass -File `"$PSScriptRoot\start_service.ps1`"" -ForegroundColor Cyan
}
