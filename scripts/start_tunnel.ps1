param(
  [int]$Port = 8000
)

$ErrorActionPreference = "Stop"

$cf = Get-Command cloudflared -ErrorAction SilentlyContinue
if ($cf) {
  $cfExe = $cf.Source
} else {
  $candidates = @(
    "$env:LOCALAPPDATA\cloudflared\cloudflared.exe",
    "C:\Program Files (x86)\cloudflared\cloudflared.exe",
    "C:\Program Files\cloudflared\cloudflared.exe"
  )
  $cfExe = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}

if (-not $cfExe) {
  Write-Host "[cloudflared] Not found. Install it with:" -ForegroundColor Red
  Write-Host "  winget install --id Cloudflare.cloudflared --exact" -ForegroundColor White
  exit 1
}

Write-Host "[cloudflared] Version:" -ForegroundColor Cyan
& $cfExe --version
Write-Host ""
Write-Host "[BhashaIntent] Starting Cloudflare Quick Tunnel -> http://127.0.0.1:$Port" -ForegroundColor Green
Write-Host "[BhashaIntent] Copy the generated https://<random>.trycloudflare.com URL and open:" -ForegroundColor Yellow
Write-Host "  https://bhashaintent.pages.dev/?api=https://<random>.trycloudflare.com" -ForegroundColor White
Write-Host "[BhashaIntent] NOTE: Quick Tunnel URLs change on restart. Keep this laptop powered on and connected." -ForegroundColor Gray
Write-Host ""

& $cfExe tunnel --protocol http2 --url "http://127.0.0.1:$Port"
