# BhashaIntent Deployment Guide

## Architecture

BhashaIntent runs as a decoupled HTTPS web frontend and Python FastAPI inference backend:

- **Frontend (Static HTTPS):** Deployed on **Cloudflare Pages** (single production frontend; `vercel.json` is also included if you later sign in to Vercel).
- **Backend (Docker HTTPS):** Deployed on **Railway** running FastAPI, `ffmpeg`, `faster-whisper` (`base`, CPU INT8), and the trained `intent-tfidf-v1.0` classifier (reproducible from tracked `data/train_text.jsonl`).

> **Why HTTPS matters:** Browsers require a secure context (`https://` or `localhost`) for `navigator.mediaDevices.getUserMedia` microphone access. Both Cloudflare Pages and Railway serve HTTPS automatically.

## Live URLs

- **Frontend:** `pending` (updated after Cloudflare Pages deploy)
- **Backend:** `pending` (updated after Railway deploy)

## Frontend Configuration (`web/config.js`)

When served locally (`127.0.0.1` / `localhost`) or directly from Railway (`*.up.railway.app`), the frontend uses same-origin relative `/api/*` requests. On external static hosts (Cloudflare Pages / Vercel), `window.BHASHA_API_BASE` points to the HTTPS FastAPI backend URL.

## Alternative Backend Hosting

### Render (`render.yaml`)

1. Connect `Roshan5329p/BhashaIntent` in Render as a Blueprint.
2. Render reads `render.yaml` and builds `./Dockerfile` (Standard plan / 2 GB RAM recommended for Whisper).
3. Health check runs against `/api/health`.

### Google Cloud Run

```bash
gcloud run deploy bhashaintent-api \
  --source . \
  --region asia-south1 \
  --memory 2Gi \
  --cpu 2 \
  --allow-unauthenticated
```

> **Optional XLM-R checkpoint:** The fine-tuned `models/multitask_nlu/` checkpoint (`multitask-xlmr-v1`) is ~1.08 GB and gitignored. To run it on Cloud Run or Railway instead of `intent-tfidf-v1.0`, host the weights externally (e.g. Hugging Face Hub or cloud object storage), download them at container build/start time, and allocate at least `4Gi` RAM.

## Alternative Frontend Hosting (Vercel)

`vercel.json` configures `outputDirectory: "web"` and `cleanUrls: true`. Once authenticated with Vercel, either:
- Leave `web/config.js` pointing at the HTTPS backend URL, or
- Add a `/api/:path*` rewrite in `vercel.json` to proxy API traffic through Vercel.

Avoid deploying duplicate production frontends simultaneously.
