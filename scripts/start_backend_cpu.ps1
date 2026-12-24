param(
  [string]$WhisperModel = "tiny",
  [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$env:BHASHA_ASR_BACKEND = "whisper"
$env:BHASHA_WHISPER_MODEL = $WhisperModel
$env:BHASHA_DEVICE = "cpu"
$env:BHASHA_COMPUTE_TYPE = "int8"
$env:BHASHA_WHISPER_CPU_THREADS = "1"
$env:BHASHA_WHISPER_BEAM_SIZE = "1"
$env:BHASHA_NLU_BACKEND = "auto"
$env:BHASHA_GENERAL_MT_BACKEND = "auto"

Write-Host "[BhashaIntent] Mode: CPU fallback | Whisper=$WhisperModel (cpu/int8) | MT=auto" -ForegroundColor Yellow
Write-Host "[BhashaIntent] Starting FastAPI on http://127.0.0.1:$Port (Ctrl+C to stop)..." -ForegroundColor Cyan
& ".\.venv\Scripts\python.exe" -m uvicorn app:app --host 127.0.0.1 --port $Port
