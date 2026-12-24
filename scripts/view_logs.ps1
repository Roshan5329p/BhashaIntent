param(
  [ValidateSet("all", "supervisor", "backend", "tunnel")]
  [string]$Log = "all",
  [int]$Tail = 40,
  [switch]$Follow
)

$RepoRoot = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $RepoRoot "logs"

$map = [ordered]@{
  supervisor = @((Join-Path $LogDir "supervisor.log"))
  backend    = @((Join-Path $LogDir "backend_stdout.log"), (Join-Path $LogDir "backend_stderr.log"))
  tunnel     = @((Join-Path $LogDir "tunnel_stderr.log"))
}

$targets = if ($Log -eq "all") {
  $map.supervisor + $map.backend + $map.tunnel
} else {
  $map[$Log]
}

if ($Follow) {
  $existing = $targets | Where-Object { Test-Path $_ }
  if (-not $existing) {
    Write-Host "No log files found in $LogDir yet." -ForegroundColor Yellow
    exit 0
  }
  Get-Content -Path $existing -Tail $Tail -Wait
  exit 0
}

foreach ($f in $targets) {
  Write-Host "`n=== $(Split-Path -Leaf $f) ===" -ForegroundColor Cyan
  if (Test-Path $f) {
    Get-Content -Path $f -Tail $Tail
  } else {
    Write-Host "(not created yet)" -ForegroundColor Gray
  }
}
