# BhashaIntent Deployment Guide (Local Windows RTX 4050 + Cloudflare Tunnel + Cloudflare Pages)

## Architecture

- **Frontend (Static HTTPS):** https://bhashaintent.pages.dev/ (Cloudflare Pages, deployed from `Roshan5329p/BhashaIntent`, `main`, `root_dir: web`).
- **Backend (Local Windows Laptop):** FastAPI running on `http://127.0.0.1:8000` using your RTX 4050 (6 GB VRAM) with `faster-whisper` (`cuda`/`float16`) and CPU fallback (`cpu`/`int8`).
- **Public HTTPS Bridge:** **Cloudflare Tunnel** (`cloudflared`) exposes *only* `http://127.0.0.1:8000` over HTTPS — no unrelated local services or router ports are opened.
- **No Paid Hosting Required:** Uses your laptop for FastAPI + Whisper + NLU and Cloudflare Pages + optional free Workers AI / MyMemory for translation.

> **Important:** Your Windows laptop must remain **powered on, awake, and connected to the internet** while users access the live website through the tunnel. Quick Tunnel URLs (`https://*.trycloudflare.com`) change every time `cloudflared` restarts.

---

## 1. Initial Windows Setup (PowerShell)

Skip `git clone` if the repository is already on your laptop:

```powershell
git clone https://github.com/Roshan5329p/BhashaIntent.git
cd BhashaIntent

py -3.10 -m venv .venv

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 2. Download Speech (and Optional Local MT) Models

```powershell
# Download Whisper speech recognition model (defaults to `small`)
.\.venv\Scripts\python.exe scripts\download_models.py --backend whisper

# Optional: pre-download NLLB-200-distilled-600M for offline local translation (~2.4 GB disk, ~1.2 GB VRAM fp16)
.\.venv\Scripts\python.exe scripts\download_models.py --backend nllb
```

## 3. Start Backend (Terminal 1)

### Option A — RTX 4050 GPU (Recommended: ~5× faster & lower RAM than CPU)

```powershell
.\scripts\start_backend_gpu.ps1
```

Or run the commands manually:

```powershell
$env:BHASHA_ASR_BACKEND = "whisper"
$env:BHASHA_WHISPER_MODEL = "small"
$env:BHASHA_DEVICE = "cuda"
$env:BHASHA_COMPUTE_TYPE = "float16"
$env:BHASHA_PRELOAD_ASR = "1"
$env:BHASHA_NLU_BACKEND = "auto"

.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

To run **local offline NLLB-200-distilled-600M** on your GPU instead of the remote Workers AI translator:

```powershell
.\scripts\start_backend_gpu.ps1 -LocalMT
```

### Option B — CPU Fallback

```powershell
.\scripts\start_backend_cpu.ps1
```

Or manually:

```powershell
$env:BHASHA_ASR_BACKEND = "whisper"
$env:BHASHA_WHISPER_MODEL = "tiny"
$env:BHASHA_DEVICE = "cpu"
$env:BHASHA_COMPUTE_TYPE = "int8"

.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

## 4. Install & Start Cloudflare Quick Tunnel (Terminal 2)

```powershell
winget install --id Cloudflare.cloudflared --exact
cloudflared --version
```

Start the tunnel:

```powershell
.\scripts\start_tunnel.ps1
# or directly:
cloudflared tunnel --url http://localhost:8000
```

Copy the printed `https://<random-id>.trycloudflare.com` URL.

## 5. Connect the Cloudflare Pages Frontend

**Quick Tunnel URLs are never hardcoded in git.** Connect `https://bhashaintent.pages.dev/` in either way:

1. **Direct link (saves to browser `localStorage`):**
   `https://bhashaintent.pages.dev/?api=https://<random-id>.trycloudflare.com`
2. **In-app Backend Connection bar:**
   Click the status pill (`Backend offline` / `Ready`) at the top of the page, paste the `https://<random-id>.trycloudflare.com` URL, and click **Connect**.

## 6. Stable Public Demo (Named Cloudflare Tunnel with Your Own Domain)

When you own a domain on Cloudflare DNS:

```powershell
cloudflared tunnel login
cloudflared tunnel create bhashaintent-api
cloudflared tunnel route dns bhashaintent-api api.yourdomain.com
cloudflared tunnel run --url http://127.0.0.1:8000 bhashaintent-api
```

Then either set `window.BHASHA_API_BASE = "https://api.yourdomain.com";` in `web/config.js` and push to `main` (Cloudflare Pages redeploys automatically), or share `https://bhashaintent.pages.dev/?api=https://api.yourdomain.com`.

## 7. CORS Configuration

By default (`BHASHA_CORS_ORIGINS` unset), `app.py` explicitly allows:
- `https://bhashaintent.pages.dev`
- `https://*.bhashaintent.pages.dev` (preview deployments)
- `http://127.0.0.1:8000` and `http://localhost:8000`

Override with a comma-separated list if using a custom domain:

```powershell
$env:BHASHA_CORS_ORIGINS = "https://bhashaintent.pages.dev,https://yourdomain.com"
```

## 8. Troubleshooting

- **`Backend offline` / tunnel unavailable:** Confirm Terminal 1 (`uvicorn`) is listening on `127.0.0.1:8000`, Terminal 2 (`cloudflared`) is still open, and the pasted URL matches the latest `trycloudflare.com` address (no trailing slash needed).
- **CORS error in browser console:** Ensure `BHASHA_CORS_ORIGINS` includes your exact frontend origin (`https://bhashaintent.pages.dev`).
- **Microphone blocked:** Microphone access requires HTTPS (`https://bhashaintent.pages.dev/`) or `http://localhost:8000`.
- **CUDA error on startup:** Fall back cleanly with `.\scripts\start_backend_cpu.ps1`.
