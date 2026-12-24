<#
.SYNOPSIS
  Background supervisor for BhashaIntent local FastAPI backend + Cloudflare Tunnel.
  Enforces single instance via named mutex, supports GPU->CPU fallback, log rotation,
  Named Tunnel auto-detection (with Quick Tunnel fallback + URL capture), and crash recovery.
#>
$ErrorActionPreference = "Continue"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $RepoRoot "logs"
$SupervisorLog = Join-Path $LogDir "supervisor.log"
$BackendStdout = Join-Path $LogDir "backend_stdout.log"
$BackendStderr = Join-Path $LogDir "backend_stderr.log"
$TunnelStdout = Join-Path $LogDir "tunnel_stdout.log"
$TunnelStderr = Join-Path $LogDir "tunnel_stderr.log"
$TunnelUrlFile = Join-Path $LogDir "tunnel_url.txt"
$StateFile = Join-Path $LogDir "service_state.json"
$StopSentinel = Join-Path $LogDir ".stop_requested"
$ConfigPath = Join-Path $env:LOCALAPPDATA "BhashaIntent\service_config.json"

New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

# Single-instance mutex (Local scope for current user session)
$mutexCreated = $false
$mutex = New-Object System.Threading.Mutex($true, "Local\BhashaIntent_ServiceSupervisor_v1", [ref]$mutexCreated)
if (-not $mutexCreated) {
  exit 0
}

function Rotate-LogIfLarge {
  param([string]$Path, [int64]$MaxBytes = 5242880)
  if ((Test-Path $Path) -and ((Get-Item $Path).Length -gt $MaxBytes)) {
    $prev = "$Path.prev"
    Move-Item -Path $Path -Destination $prev -Force -ErrorAction SilentlyContinue
  }
}

function Write-SupLog {
  param([string]$Message, [string]$Level = "INFO")
  $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
  $line = "[$ts] [$Level] $Message"
  Add-Content -Path $SupervisorLog -Value $line -Encoding UTF8 -ErrorAction SilentlyContinue
}

# Rotate large logs at startup
foreach ($lf in @($SupervisorLog, $BackendStdout, $BackendStderr, $TunnelStdout, $TunnelStderr)) {
  Rotate-LogIfLarge -Path $lf
}

# Clear stale stop sentinel
if (Test-Path $StopSentinel) {
  Remove-Item -Path $StopSentinel -Force -ErrorAction SilentlyContinue
}

# Default configuration
$cfg = [ordered]@{
  Port                = 8000
  LocalMT             = $false
  WhisperModelGpu     = "small"
  WhisperModelCpu     = "tiny"
  NamedTunnelName     = ""
  NamedTunnelHostname = ""
  TunnelTokenFile     = ""
  TunnelProtocol      = "http2"
}

if (Test-Path $ConfigPath) {
  try {
    $loaded = Get-Content -Path $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($key in @("Port", "LocalMT", "WhisperModelGpu", "WhisperModelCpu", "NamedTunnelName", "NamedTunnelHostname", "TunnelTokenFile", "TunnelProtocol")) {
      if ($null -ne $loaded.$key -and ($loaded.$key -isnot [string] -or $loaded.$key -ne "")) {
        $cfg[$key] = $loaded.$key
      }
    }
    Write-SupLog "Loaded config from $ConfigPath"
  } catch {
    Write-SupLog "Failed to parse config at $ConfigPath; using defaults: $($_.Exception.Message)" "WARN"
  }
}

$Port = [int]$cfg.Port
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$HealthUrl = "http://127.0.0.1:$Port/api/health"

if (-not (Test-Path $PythonExe)) {
  Write-SupLog "Python venv executable not found at $PythonExe. Exiting." "ERROR"
  $mutex.ReleaseMutex()
  $mutex.Dispose()
  exit 1
}

function Resolve-Cloudflared {
  $cmd = Get-Command cloudflared -ErrorAction SilentlyContinue
  if ($cmd) { return $cmd.Source }
  $candidates = @(
    "$env:LOCALAPPDATA\cloudflared\cloudflared.exe",
    "C:\Program Files (x86)\cloudflared\cloudflared.exe",
    "C:\Program Files\cloudflared\cloudflared.exe"
  )
  return ($candidates | Where-Object { Test-Path $_ } | Select-Object -First 1)
}

function Get-BackendProcesses {
  Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
    Where-Object {
      $_.CommandLine -and
      $_.CommandLine -match "uvicorn" -and
      $_.CommandLine -match "app:app" -and
      $_.CommandLine -match "--port\s+$Port(\s|$)"
    }
}

function Get-TunnelProcesses {
  Get-CimInstance Win32_Process -Filter "Name='cloudflared.exe'" -ErrorAction SilentlyContinue |
    Where-Object {
      $_.CommandLine -and (
        $_.CommandLine -match "127\.0\.0\.1:$Port" -or
        $_.CommandLine -match "localhost:$Port" -or
        ($cfg.NamedTunnelName -and $_.CommandLine -match [regex]::Escape($cfg.NamedTunnelName)) -or
        $_.CommandLine -match "config\.yml" -or
        $_.CommandLine -match "tunnel\s+--protocol\s+\S+\s+run"
      )
    }
}

function Test-BackendHealth {
  try {
    $resp = Invoke-WebRequest -Uri $HealthUrl -TimeoutSec 3 -UseBasicParsing -ErrorAction Stop
    return ($resp.StatusCode -eq 200)
  } catch {
    $script:LastHealthErr = $_.Exception.Message
    return $false
  }
}

function Save-ServiceState {
  $state = [ordered]@{
    supervisor_pid  = $PID
    port            = $Port
    backend_pid     = $script:BackendPid
    backend_mode    = $script:BackendMode
    backend_restarts = $script:BackendRestarts
    tunnel_pid      = $script:TunnelPid
    tunnel_mode     = $script:TunnelMode
    tunnel_url      = $script:TunnelUrl
    tunnel_restarts = $script:TunnelRestarts
    updated_at      = (Get-Date).ToUniversalTime().ToString("o")
  }
  try {
    $state | ConvertTo-Json -Depth 4 | Set-Content -Path $StateFile -Encoding UTF8 -Force
  } catch {
    Write-SupLog "Failed to write state file: $($_.Exception.Message)" "WARN"
  }
}

function Start-UvicornProcess {
  param([string]$Mode) # "gpu" or "cpu"

  $envKeys = @(
    "BHASHA_ASR_BACKEND",
    "BHASHA_PRELOAD_ASR",
    "BHASHA_NLU_BACKEND",
    "BHASHA_WHISPER_MODEL",
    "BHASHA_DEVICE",
    "BHASHA_COMPUTE_TYPE",
    "BHASHA_WHISPER_CPU_THREADS",
    "BHASHA_WHISPER_BEAM_SIZE",
    "BHASHA_GENERAL_MT_BACKEND"
  )
  $savedEnv = @{}
  foreach ($k in $envKeys) {
    $savedEnv[$k] = [System.Environment]::GetEnvironmentVariable($k, "Process")
  }

  try {
    $env:BHASHA_ASR_BACKEND = "whisper"
    # Lazy-load Whisper on first audio request so FastAPI never stalls startup under Task Scheduler.
    $env:BHASHA_PRELOAD_ASR = "0"
    $env:BHASHA_NLU_BACKEND = "auto"

    if ($Mode -eq "gpu") {
      $env:BHASHA_WHISPER_MODEL = [string]$cfg.WhisperModelGpu
      $env:BHASHA_DEVICE = "cuda"
      $env:BHASHA_COMPUTE_TYPE = "float16"
      $env:BHASHA_GENERAL_MT_BACKEND = if ($cfg.LocalMT) { "nllb" } else { "auto" }
      Remove-Item Env:BHASHA_WHISPER_CPU_THREADS -ErrorAction SilentlyContinue
      Remove-Item Env:BHASHA_WHISPER_BEAM_SIZE -ErrorAction SilentlyContinue
    } else {
      $env:BHASHA_WHISPER_MODEL = [string]$cfg.WhisperModelCpu
      $env:BHASHA_DEVICE = "cpu"
      $env:BHASHA_COMPUTE_TYPE = "int8"
      $env:BHASHA_WHISPER_CPU_THREADS = "1"
      $env:BHASHA_WHISPER_BEAM_SIZE = "1"
      $env:BHASHA_GENERAL_MT_BACKEND = "auto"
    }

    # Rotate old run logs cleanly before redirecting fresh handles
    Rotate-LogIfLarge -Path $BackendStdout
    Rotate-LogIfLarge -Path $BackendStderr
    if (Test-Path $BackendStdout) { Remove-Item -Path $BackendStdout -Force -ErrorAction SilentlyContinue }
    if (Test-Path $BackendStderr) { Remove-Item -Path $BackendStderr -Force -ErrorAction SilentlyContinue }

    $proc = Start-Process `
      -FilePath $PythonExe `
      -ArgumentList @("-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", "$Port") `
      -WorkingDirectory $RepoRoot `
      -WindowStyle Hidden `
      -RedirectStandardOutput $BackendStdout `
      -RedirectStandardError $BackendStderr `
      -PassThru

    return [pscustomobject]@{
      Process = $proc
      Mode    = $Mode
    }
  } catch {
    Write-SupLog "Exception launching $Mode backend: $($_.Exception.Message)" "ERROR"
    return $null
  } finally {
    foreach ($k in $envKeys) {
      [System.Environment]::SetEnvironmentVariable($k, $savedEnv[$k], "Process")
    }
  }
}

function Dispose-ProcStreams {
  param($Handle)
  # No-op when using Start-Process file redirection (kept for clean lifecycle symmetry)
}

function Stop-BackendAll {
  if ($script:BackendHandle) {
    try {
      if (-not $script:BackendHandle.Process.HasExited) {
        $script:BackendHandle.Process.Kill()
      }
    } catch {}
    Dispose-ProcStreams -Handle $script:BackendHandle
    $script:BackendHandle = $null
  }
  foreach ($p in (Get-BackendProcesses)) {
    try { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue } catch {}
  }
  $script:BackendPid = $null
}

function Start-BhashaBackend {
  $existing = @(Get-BackendProcesses)
  if ($existing.Count -gt 0 -and (Test-BackendHealth)) {
    $script:BackendPid = $existing[0].ProcessId
    $script:BackendMode = "adopted"
    $script:BackendHandle = $null
    Write-SupLog "Adopted existing healthy uvicorn backend (PID=$($script:BackendPid))"
    Save-ServiceState
    return $true
  }

  # Clean any unhealthy orphan uvicorn process on our port
  foreach ($p in $existing) {
    Write-SupLog "Stopping unhealthy orphan uvicorn process PID=$($p.ProcessId)" "WARN"
    try { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue } catch {}
  }

  # Try GPU first
  Write-SupLog "Starting backend in GPU mode (Whisper=$($cfg.WhisperModelGpu), cuda/float16, LocalMT=$($cfg.LocalMT))"
  $handle = Start-UvicornProcess -Mode "gpu"
  if ($handle) {
    $deadline = (Get-Date).AddSeconds(120)
    while ((Get-Date) -lt $deadline) {
      if (Test-Path $StopSentinel) {
        Stop-BackendAll
        return $false
      }
      if ($handle.Process.HasExited) {
        Write-SupLog "GPU backend exited early with code $($handle.Process.ExitCode). Falling back to CPU." "WARN"
        Dispose-ProcStreams -Handle $handle
        $handle = $null
        break
      }
      if (Test-BackendHealth) {
        $script:BackendHandle = $handle
        $script:BackendPid = $handle.Process.Id
        $script:BackendMode = "gpu"
        $script:BackendHealthySince = Get-Date
        Write-SupLog "Backend healthy in GPU mode (PID=$($script:BackendPid))"
        Save-ServiceState
        return $true
      }
      Start-Sleep -Seconds 2
    }
    if ($handle) {
      Write-SupLog "GPU backend did not pass /api/health within 120s (lastErr=$($script:LastHealthErr)). Preserving stderr and falling back to CPU." "WARN"
      if (Test-Path $BackendStderr) {
        Copy-Item -Path $BackendStderr -Destination (Join-Path $LogDir "backend_gpu_stderr.log") -Force -ErrorAction SilentlyContinue
      }
      try { $handle.Process.Kill() } catch {}
      Dispose-ProcStreams -Handle $handle
      Stop-BackendAll
    }
  } else {
    Write-SupLog "Failed to launch GPU backend process. Falling back to CPU." "WARN"
  }

  # CPU fallback
  Write-SupLog "Starting backend in CPU fallback mode (Whisper=$($cfg.WhisperModelCpu), cpu/int8)"
  $handle = Start-UvicornProcess -Mode "cpu"
  if (-not $handle) {
    Write-SupLog "Failed to launch CPU backend process." "ERROR"
    return $false
  }
  $deadline = (Get-Date).AddSeconds(90)
  while ((Get-Date) -lt $deadline) {
    if (Test-Path $StopSentinel) {
      Stop-BackendAll
      return $false
    }
    if ($handle.Process.HasExited) {
      Write-SupLog "CPU backend exited early with code $($handle.Process.ExitCode)." "ERROR"
      Dispose-ProcStreams -Handle $handle
      return $false
    }
    if (Test-BackendHealth) {
      $script:BackendHandle = $handle
      $script:BackendPid = $handle.Process.Id
      $script:BackendMode = "cpu"
      $script:BackendHealthySince = Get-Date
      Write-SupLog "Backend healthy in CPU fallback mode (PID=$($script:BackendPid))"
      Save-ServiceState
      return $true
    }
    Start-Sleep -Seconds 2
  }
  Write-SupLog "CPU backend did not pass /api/health within 90s." "ERROR"
  try { $handle.Process.Kill() } catch {}
  Dispose-ProcStreams -Handle $handle
  Stop-BackendAll
  return $false
}

function Stop-TunnelAll {
  if ($script:TunnelHandle) {
    try {
      if (-not $script:TunnelHandle.Process.HasExited) {
        $script:TunnelHandle.Process.Kill()
      }
    } catch {}
    Dispose-ProcStreams -Handle $script:TunnelHandle
    $script:TunnelHandle = $null
  }
  foreach ($p in (Get-TunnelProcesses)) {
    try { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue } catch {}
  }
  $script:TunnelPid = $null
}

function Start-BhashaTunnel {
  $cfExe = Resolve-Cloudflared
  if (-not $cfExe) {
    Write-SupLog "cloudflared.exe not found. Skipping tunnel startup." "ERROR"
    $script:TunnelMode = "missing"
    Save-ServiceState
    return $false
  }

  $existing = @(Get-TunnelProcesses)
  if ($existing.Count -gt 0) {
    $script:TunnelPid = $existing[0].ProcessId
    $script:TunnelMode = "adopted"
    $script:TunnelHandle = $null
    if (Test-Path $TunnelUrlFile) {
      $script:TunnelUrl = (Get-Content -Path $TunnelUrlFile -Raw -ErrorAction SilentlyContinue).Trim()
    }
    Write-SupLog "Adopted existing cloudflared process (PID=$($script:TunnelPid), URL=$($script:TunnelUrl))"
    Save-ServiceState
    return $true
  }

  $proto = [string]$cfg.TunnelProtocol
  $tokenFile = [string]$cfg.TunnelTokenFile
  $namedTunnel = [string]$cfg.NamedTunnelName
  $namedHost = [string]$cfg.NamedTunnelHostname
  $userCfConfig = Join-Path $env:USERPROFILE ".cloudflared\config.yml"

  $argList = @()
  $savedToken = [System.Environment]::GetEnvironmentVariable("TUNNEL_TOKEN", "Process")

  try {
    if ($tokenFile -and (Test-Path $tokenFile)) {
      $env:TUNNEL_TOKEN = (Get-Content -Path $tokenFile -Raw -Encoding UTF8).Trim()
      $argList = @("tunnel", "--protocol", $proto, "run")
      $script:TunnelMode = "named-token"
      $script:TunnelUrl = if ($namedHost) { "https://$($namedHost.TrimStart('https://').TrimEnd('/'))" } else { "" }
      Write-SupLog "Starting Named Cloudflare Tunnel via token file (hostname=$($script:TunnelUrl))"
    } elseif ($namedTunnel) {
      $argList = @("tunnel", "--protocol", $proto, "run", "--url", "http://127.0.0.1:$Port", $namedTunnel)
      $script:TunnelMode = "named"
      $script:TunnelUrl = if ($namedHost) { "https://$($namedHost.TrimStart('https://').TrimEnd('/'))" } else { "" }
      Write-SupLog "Starting Named Cloudflare Tunnel '$namedTunnel' -> http://127.0.0.1:$Port"
    } elseif ((Test-Path $userCfConfig) -and ((Get-Content -Path $userCfConfig -Raw -ErrorAction SilentlyContinue) -match "(?m)^\s*tunnel\s*:")) {
      $argList = @("tunnel", "--protocol", $proto, "--config", $userCfConfig, "run")
      $script:TunnelMode = "named-config"
      $script:TunnelUrl = if ($namedHost) { "https://$($namedHost.TrimStart('https://').TrimEnd('/'))" } else { "" }
      Write-SupLog "Starting Named Cloudflare Tunnel using $userCfConfig"
    } else {
      $argList = @("tunnel", "--protocol", $proto, "--url", "http://127.0.0.1:$Port")
      $script:TunnelMode = "quick"
      $script:TunnelUrl = ""
      if (Test-Path $TunnelUrlFile) { Remove-Item -Path $TunnelUrlFile -Force -ErrorAction SilentlyContinue }
      Write-SupLog "No Named Tunnel configured. Starting Cloudflare Quick Tunnel ($proto) -> http://127.0.0.1:$Port"
    }

    Rotate-LogIfLarge -Path $TunnelStdout
    Rotate-LogIfLarge -Path $TunnelStderr
    if (Test-Path $TunnelStdout) { Remove-Item -Path $TunnelStdout -Force -ErrorAction SilentlyContinue }
    if (Test-Path $TunnelStderr) { Remove-Item -Path $TunnelStderr -Force -ErrorAction SilentlyContinue }

    $proc = Start-Process `
      -FilePath $cfExe `
      -ArgumentList $argList `
      -WorkingDirectory $RepoRoot `
      -WindowStyle Hidden `
      -RedirectStandardOutput $TunnelStdout `
      -RedirectStandardError $TunnelStderr `
      -PassThru
  } catch {
    Write-SupLog "Failed to start cloudflared process: $($_.Exception.Message)" "ERROR"
    return $false
  } finally {
    [System.Environment]::SetEnvironmentVariable("TUNNEL_TOKEN", $savedToken, "Process")
  }

  $script:TunnelHandle = [pscustomobject]@{
    Process = $proc
  }
  $script:TunnelPid = $proc.Id
  $script:TunnelHealthySince = Get-Date

  if ($script:TunnelMode -eq "quick") {
    $deadline = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $deadline) {
      if (Test-Path $StopSentinel) {
        Stop-TunnelAll
        return $false
      }
      if ($proc.HasExited) {
        Write-SupLog "cloudflared exited early with code $($proc.ExitCode)." "WARN"
        Dispose-ProcStreams -Handle $script:TunnelHandle
        $script:TunnelHandle = $null
        $script:TunnelPid = $null
        Save-ServiceState
        return $false
      }
      $errText = Get-Content -Path $TunnelStderr -Raw -ErrorAction SilentlyContinue
      if ($errText -and ($errText -match "(https://[a-z0-9.-]+\.trycloudflare\.com)")) {
        $script:TunnelUrl = $Matches[1]
        $script:TunnelUrl | Set-Content -Path $TunnelUrlFile -Encoding UTF8 -Force
        Write-SupLog "Quick Tunnel URL captured: $($script:TunnelUrl)"
        Write-SupLog "Connect website at: https://bhashaintent.pages.dev/?api=$($script:TunnelUrl)"
        break
      }
      Start-Sleep -Seconds 1
    }
  } elseif ($script:TunnelUrl) {
    $script:TunnelUrl | Set-Content -Path $TunnelUrlFile -Encoding UTF8 -Force
  }

  Save-ServiceState
  return $true
}

$script:LastHealthErr = ""
# Runtime state
$script:BackendHandle = $null
$script:BackendPid = $null
$script:BackendMode = "stopped"
$script:BackendRestarts = 0
$script:BackendBackoff = 5
$script:BackendHealthySince = $null

$script:TunnelHandle = $null
$script:TunnelPid = $null
$script:TunnelMode = "stopped"
$script:TunnelUrl = ""
$script:TunnelRestarts = 0
$script:TunnelBackoff = 5
$script:TunnelHealthySince = $null

Write-SupLog "Supervisor started (PID=$PID, Repo=$RepoRoot, Port=$Port)"
Save-ServiceState

# Initial startup: backend first, then tunnel
Start-BhashaBackend | Out-Null
if (Test-BackendHealth) {
  Start-BhashaTunnel | Out-Null
}

# Monitoring & crash-recovery loop
try {
  while ($true) {
    if (Test-Path $StopSentinel) {
      Write-SupLog "Stop requested via sentinel. Shutting down tunnel and backend."
      Stop-TunnelAll
      Stop-BackendAll
      break
    }

    # Check backend liveness (tracked PID or any uvicorn on Port)
    $backendAlive = $false
    if ($script:BackendHandle) {
      if (-not $script:BackendHandle.Process.HasExited) {
        $backendAlive = $true
      } else {
        Write-SupLog "Backend process (PID=$($script:BackendPid)) exited with code $($script:BackendHandle.Process.ExitCode)." "WARN"
        Dispose-ProcStreams -Handle $script:BackendHandle
        $script:BackendHandle = $null
        $script:BackendPid = $null
      }
    } elseif ($script:BackendPid) {
      if (Get-Process -Id $script:BackendPid -ErrorAction SilentlyContinue) {
        $backendAlive = $true
      } else {
        $script:BackendPid = $null
      }
    }
    if (-not $backendAlive) {
      $found = @(Get-BackendProcesses)
      if ($found.Count -gt 0 -and (Test-BackendHealth)) {
        $script:BackendPid = $found[0].ProcessId
        $backendAlive = $true
      }
    }

    if (-not $backendAlive) {
      $script:BackendRestarts++
      Write-SupLog "Restarting backend in $($script:BackendBackoff)s (restart #$($script:BackendRestarts))..." "WARN"
      Save-ServiceState
      Start-Sleep -Seconds $script:BackendBackoff
      if (Test-Path $StopSentinel) { continue }
      if (Start-BhashaBackend) {
        $script:BackendBackoff = 5
      } else {
        $script:BackendBackoff = [Math]::Min(60, $script:BackendBackoff * 2)
      }
    } elseif ($script:BackendHealthySince -and ((Get-Date) - $script:BackendHealthySince).TotalSeconds -ge 60) {
      $script:BackendBackoff = 5
    }

    # Check tunnel liveness (only start/restart if backend is healthy)
    if ($backendAlive -and (Test-BackendHealth)) {
      $tunnelAlive = $false
      if ($script:TunnelHandle) {
        if (-not $script:TunnelHandle.Process.HasExited) {
          $tunnelAlive = $true
        } else {
          Write-SupLog "cloudflared process (PID=$($script:TunnelPid)) exited with code $($script:TunnelHandle.Process.ExitCode)." "WARN"
          Dispose-ProcStreams -Handle $script:TunnelHandle
          $script:TunnelHandle = $null
          $script:TunnelPid = $null
        }
      } elseif ($script:TunnelPid) {
        if (Get-Process -Id $script:TunnelPid -ErrorAction SilentlyContinue) {
          $tunnelAlive = $true
        } else {
          $script:TunnelPid = $null
        }
      }
      if (-not $tunnelAlive) {
        $foundT = @(Get-TunnelProcesses)
        if ($foundT.Count -gt 0) {
          $script:TunnelPid = $foundT[0].ProcessId
          $tunnelAlive = $true
        }
      }

      if (-not $tunnelAlive) {
        $script:TunnelRestarts++
        Write-SupLog "Restarting Cloudflare Tunnel in $($script:TunnelBackoff)s (restart #$($script:TunnelRestarts))..." "WARN"
        Save-ServiceState
        Start-Sleep -Seconds $script:TunnelBackoff
        if (Test-Path $StopSentinel) { continue }
        if (Start-BhashaTunnel) {
          $script:TunnelBackoff = 5
        } else {
          $script:TunnelBackoff = [Math]::Min(60, $script:TunnelBackoff * 2)
        }
      } elseif ($script:TunnelHealthySince -and ((Get-Date) - $script:TunnelHealthySince).TotalSeconds -ge 60) {
        $script:TunnelBackoff = 5
      }
    }

    Start-Sleep -Seconds 5
  }
} finally {
  $script:BackendMode = "stopped"
  $script:TunnelMode = "stopped"
  Save-ServiceState
  Write-SupLog "Supervisor stopped."
  try { $mutex.ReleaseMutex() } catch {}
  try { $mutex.Dispose() } catch {}
}
