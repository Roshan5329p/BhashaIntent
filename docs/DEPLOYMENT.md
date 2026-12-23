# BhashaIntent Deployment Guide

## Architecture

BhashaIntent runs as a decoupled HTTPS web frontend and Python FastAPI inference backend:

- **Frontend (Static HTTPS):** Deployed on **Cloudflare Pages** directly from `Roshan5329p/BhashaIntent` (`main`, `root_dir: web`) as the single production frontend. `vercel.json` is also included if you later sign in to Vercel (remove the Pages project first to avoid duplicate production frontends).
- **Backend (Docker HTTPS):** Ready-to-deploy `Dockerfile` + `.dockerignore` + `render.yaml` running FastAPI, `ffmpeg`, `faster-whisper` (`tiny`, CPU INT8 for Render Free 512 MB RAM; `small` optional on 2 GB+ tiers), and the trained `intent-tfidf-v1.0` classifier (reproducible from tracked `data/train_text.jsonl`).

> **Why HTTPS matters:** Browsers require a secure context (`https://` or `localhost`) for `navigator.mediaDevices.getUserMedia` microphone access. Both Cloudflare Pages and managed backend hosts (Render, Cloud Run, Railway) serve HTTPS automatically.

## Live URLs

- **Frontend (Production HTTPS):** https://bhashaintent.pages.dev
- **Backend (Production HTTPS):** https://bhashaintent-api.onrender.com (Render Blueprint `bhashaintent-api`, Docker, Free tier)

## Connecting the Frontend to a Backend URL

Once your FastAPI backend is live over HTTPS, you can connect the frontend in either of two ways:

1. **Instant runtime override (no rebuild):** Open
   `https://bhashaintent.pages.dev/?api=https://<your-backend-host>`
   (persisted safely in `localStorage` under `bhasha_api_base`).
2. **Permanent default:** Configured in `web/config.js` as `https://bhashaintent-api.onrender.com` for external static hosts (same-origin on `localhost`, `127.0.0.1`, `*.onrender.com`, and `*.up.railway.app`). Pushing to `main` redeploys Cloudflare Pages automatically.

## Deploying the Python Backend

### Option 1 — Render (`render.yaml`, recommended)

1. Go to Render → **New → Blueprint**.
2. Select `https://github.com/Roshan5329p/BhashaIntent` (`main`).
3. Render automatically reads `render.yaml`, builds `./Dockerfile`, configures env vars (`BHASHA_ASR_BACKEND=whisper`, `BHASHA_WHISPER_MODEL=tiny`, `BHASHA_DEVICE=cpu`, `BHASHA_COMPUTE_TYPE=int8`, `BHASHA_NLU_BACKEND=auto`, `BHASHA_CORS_ORIGINS=*`), and checks `/api/health`.
4. Runs on `plan: free` ($0 / 512 MB RAM) with multilingual `faster-whisper-tiny`. Switch to `plan: standard` (2 GB RAM) and `BHASHA_WHISPER_MODEL=small` for higher accuracy on paid plans.

### Option 2 — Google Cloud Run

```bash
gcloud run deploy bhashaintent-api \
  --source . \
  --region asia-south1 \
  --memory 2Gi \
  --cpu 2 \
  --allow-unauthenticated
```

> **Optional XLM-R checkpoint:** The fine-tuned `models/multitask_nlu/` checkpoint (`multitask-xlmr-v1`) is ~1.08 GB and gitignored. To run it on Cloud Run, Render, or Railway instead of `intent-tfidf-v1.0`, host the weights externally (e.g. Hugging Face Hub or cloud object storage), download them at container build/start time, and allocate at least `4Gi` RAM.

### Option 3 — Railway

Upgrade the Railway plan or free an unused project slot, then create a new service from `Roshan5329p/BhashaIntent` (`main`), set health check path to `/api/health`, and generate a public HTTPS domain.

## Alternative Frontend Hosting (Vercel)

`vercel.json` configures `outputDirectory: "web"` and `cleanUrls: true`. Once authenticated with Vercel, either:
- Leave `web/config.js` pointing at the HTTPS backend URL, or
- Add a `/api/:path*` rewrite in `vercel.json` to proxy API traffic through Vercel.

Avoid deploying duplicate production frontends simultaneously.
