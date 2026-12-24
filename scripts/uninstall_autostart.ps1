param(
  [int]$Port = 8000
)

$ErrorActionPreference = "Continue"
$TaskName = "BhashaIntent-AutoStart"

& (Join-Path $PSScriptRoot "stop_service.ps1") -Port $Port

$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($task) {
  Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
  Write-Host "[BhashaIntent] Unregistered Scheduled Task '$TaskName'. Automatic startup is disabled." -ForegroundColor Green
} else {
  Write-Host "[BhashaIntent] Scheduled Task '$TaskName' was not registered." -ForegroundColor Yellow
}
