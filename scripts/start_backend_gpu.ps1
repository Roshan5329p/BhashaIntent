param(
  [switch]$LocalMT,
  [string]$WhisperModel = "small",
  [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$env:BHASHA_ASR_BACKEND = "whisper"
$env:BHASHA_WHISPER_MODEL = $WhisperModel
$env:BHASHA_DEVICE = "cuda"
$env:BHASHA_COMPUTE_TYPE = "float16"
$env:BHASHA_PRELOAD_ASR = "1"
$env:BHASHA_NLU_BACKEND = "auto"

if ($LocalMT) {
  $env:BHASHA_GENERAL_MT_BACKEND = "nllb"
  Write-Host "[BhashaIntent] Mode: GPU (RTX 4050) | Whisper=$WhisperModel (cuda/float16) | MT=local NLLB-200-600M" -ForegroundColor Green
} else {
  $env:BHASHA_GENERAL_MT_BACKEND = "auto"
  Write-Host "[BhashaIntent] Mode: GPU (RTX 4050) | Whisper=$WhisperModel (cuda/float16) | MT=auto (Workers AI -> MyMemory)" -ForegroundColor Green
}

Write-Host "[BhashaIntent] Starting FastAPI on http://127.0.0.1:$Port (Ctrl+C to stop)..." -ForegroundColor Cyan
& ".\.venv\Scripts\python.exe" -m uvicorn app:app --host 127.0.0.1 --port $Port
