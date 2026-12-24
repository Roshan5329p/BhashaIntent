# BhashaIntent (AICUXORA 2027 · PS-02)

A voice interface for public-service requests in **Telugu-English (`te-en`)** and **Hindi-English (`hi-en`)** speech. It returns a structured intent and required details—or asks one focused clarification question when evidence is insufficient.

> **Core Research Claim:** *We measure whether meaning-safe checks reduce incorrect acceptance in code-mixed service speech, and at what coverage.*

> **Simulation & Privacy Notice:** All services, offices, accounts, and receipts are **fictional and simulated**. No real payments or government API calls occur. Uploaded or recorded audio is processed ephemerally and deleted immediately after each request.

---

## Live Cloud-Hosted App (No Laptop Required)

- **Live Website:** https://bhashaintent.pages.dev/
- **Architecture:** 100% serverless on **Cloudflare Pages** + **Pages Functions** (`web/functions/api/*`) + **Workers AI Free tier** (`env.AI` binding in `web/wrangler.jsonc`).
- **No laptop, RTX 4050, Render server, Cloudflare Tunnel, or manual API URL is required.**

### Cloud Models & Free-Tier Cost Controls
| Capability | Cloudflare Workers AI Model (Free Plan) | Limits / Safeguards |
|---|---|---|
| **Multilingual Translation (`hi↔en`, `te↔en`, `hi↔te`, Hinglish/Tenglish)** | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | Max `800` chars text, `8 KB` JSON body, `temperature: 0`, no paid fallback |
| **Speech-to-Text (Mic & Audio Upload)** | `@cf/openai/whisper-large-v3-turbo` (fallback: `@cf/openai/whisper`) | Max `3 MB` / `20s` recording, chunked base64 encoding, empty-speech rejection |
| **Structured Public-Service NLU & Policy** | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` + deterministic JS schema validator | Exact `config/schema.yaml` enums, leading-zero ID preservation, clarification & `SIMULATED` receipt (`crypto.randomUUID()`) |
| **Daily Quota Handling** | Workers AI Free plan (**10,000 Neurons/day**, resets `00:00 UTC`) | Detects HTTP 429 / quota exhaustion and returns a clear user-facing message (no paid overage) |

### Cloud Deployment Commands
Pushing to `main` automatically builds and deploys `web/` + `web/functions/` via Cloudflare Pages Git integration. For manual CLI deployment:

```powershell
# Deploy static UI + Pages Functions directly with Wrangler
npx wrangler pages deploy web --project-name bhashaintent --branch main
```

### Cloud API Endpoints (Same-Origin `/api/*`)
- `GET /api/health` — Workers AI binding readiness (`asr_backend: "cf-whisper"`)
- `GET /api/examples` — Multilingual demo utterances
- `POST /api/translate-text` — Everyday Hindi / Telugu / English / Hinglish / Tenglish translation
- `POST /api/translate-audio` — Whisper speech-to-text + translation
- `POST /api/predict-text` — Public-service intent, slots, negation, English translation & clarification policy
- `POST /api/predict` — Whisper speech-to-text + public-service NLU
- `POST /api/simulate` — Deterministic slot/confirmation validation + `SIM-XXXXXXXX` receipt

*(The optional local Python/FastAPI backend in `app.py` and Windows startup scripts in `scripts/` remain available for offline research, local GPU benchmarking, and model training.)*

---

## Demo Link & Status

- **Public Cloud Demo Link:** https://bhashaintent.pages.dev/ (live, serverless, zero laptop dependency)
- **Primary Local ASR (`bodhan-ai/indic-transcribe-flex`):** Adapter implemented (`src/asr/flex.py`); awaiting Hugging Face access token (`HF_TOKEN`) for optional offline use.
- **Local CPU/GPU ASR Fallback (`faster-whisper` `small`):** Downloaded and verified locally for offline dev.
- **Human Speech Evaluation (`data/dev.jsonl`, `data/test.jsonl`):** `pending` — awaiting human speaker recordings via `docs/scenario_cards.md`.

---

## Architecture

```mermaid
flowchart LR
    A["Mic / Upload / Text Fallback"] --> B["FFmpeg -> 16kHz Mono WAV<br/>0.4-20s, 5MB, Frame-RMS VAD"]
    B --> C["ASR Adapter<br/>Indic-Transcribe-Flex or Whisper small"]
    C --> D["3-Script Normalizer<br/>NFC, ASCII lower, Digits, Number Words"]
    D --> E["Slot Extractor<br/>Offsets, Dates, IDs, Corrections"]
    D --> F["Intent Classifier<br/>char_wb TF-IDF + LogisticRegression"]
    E --> G["9-Step Meaning-Safe Policy<br/>Fault Masking, Negation, Clarify, Confirm"]
    F --> G
    G --> H["PredictResponse JSON + Meaning Strip UI"]
    H -->|"confirmed=true"| I["/api/simulate -> SIMULATED Receipt"]
```

---

## Setup & Run (Tested Commands)

### Windows (PowerShell 5.1)
```powershell
uv venv --python 3.10 .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Optional for Indic-Transcribe-Flex:
# hf auth login
python scripts\download_models.py --backend whisper
python scripts\make_text_data.py
python train.py
pytest -q
python scripts\bakeoff.py --manifest data\dev.jsonl
python evaluate.py --manifest data\dev.jsonl
uvicorn app:app --host 127.0.0.1 --port 8000
```

### Linux / macOS
```bash
python3.10 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_models.py --backend whisper
python scripts/make_text_data.py && python train.py
pytest -q
uvicorn app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`.

---

## Hardware, CPU Path & Measured Memory

- **Development / Test Machine:** Windows 11 (`10.0.26300`), 13th Gen Intel Core i7-13650HX (14 cores / 20 threads), 23.78 GB RAM, NVIDIA GeForce RTX 4050 Laptop GPU (6141 MiB).
- **CPU Inference Path (`faster-whisper` `small`, `compute_type="int8"`):**
  - Measured process RSS before model load: `52.1 MB`
  - Measured process RSS after model load: `380.1 MB` (`load_ms = 1277.1 ms`)
  - Measured process RSS after 1.5 s synthetic tone inference: `403.2 MB` (`inf_ms = 27325.1 ms` cold pass on non-speech tone)
  - *Note:* Real human speech latency on CPU and GPU will be measured in `scripts/bakeoff.py` and `evaluate.py` once human dev/test clips are collected.

---

## Results (Honest Counts)

| Check / Split | Scope | Result |
|---|---|---|
| Automated Test Suite (`pytest -q`) | Schema, 3-script normalization, dates, Section 6 policy, API errors, unseen eval | **32 passed, 2 failed, 1 skipped** (2 genuine XLM-R edge-case misses documented below; consented audio test skipped) |
| Intent Classifier CV (`train.py`) | 810 synthetic template utterances (`eval_scope: synthetic_text_cv_only`) | **0.976** 5-fold stratified macro-F1 (TF-IDF baseline) |
| MuRIL vs XLM-R (`train_multilingual.py`) | Unified dev split (`n=436`, group-disjoint by `family_id`) | Winner: **`xlm-roberta-base` (`multitask-xlmr-v1`)** — Intent F1 `0.894`, Entity F1 `0.925`, Unknown F1 `0.975` (see [reports/model_comparison.md](reports/model_comparison.md)) |
| Unified Test Split (`evaluate_multilingual.py`) | `data/unified/test.jsonl` (`n=334`, `family_id`-disjoint) | XLM-R: **315/334 (`94.3%`)** intent acc, **`0.893`** macro-F1, **`0.910`** entity F1, **`0.954`** unknown F1, **`2/334 (0.6%)`** incorrect accept vs TF-IDF `83.5%` / `0.788` / `0.810` / `0.831` / `3.3%` |
| Unseen Manual Eval (`evaluate_multilingual.py`) | `data/unseen_eval.jsonl` (`n=70`, novel phrasing & localities) | XLM-R: **61/70 (`87.1%`)** intent acc, **`0.876`** macro-F1, **`0.887`** entity F1, **`0.667`** unknown F1, **`0.800`** clarify F1 vs TF-IDF `80.0%` / `0.823` / `0.781` / `0.581` / `0.769` |
| ASR Bake-off (`scripts/bakeoff.py`) | `data/dev.jsonl` human speech | `pending` (0 human dev clips) |
| System A / B / C (`evaluate.py`) | `data/dev.jsonl` & `data/test.jsonl` human speech | `pending` (0 human audio clips) |

Full per-language and per-script breakdowns + failure examples: [reports/multilingual_eval.md](reports/multilingual_eval.md).

### Multilingual Training & Evaluation Commands
```powershell
# Optional GPU/ML dependencies
uv pip install --python .venv\Scripts\python.exe --index-url https://download.pytorch.org/whl/cu124 torch
uv pip install --python .venv\Scripts\python.exe transformers safetensors sentencepiece accelerate seqeval

# Download licensed external datasets (gitignored under data/external/)
.venv\Scripts\python.exe scripts\download_datasets.py

# Build leak-free group-disjoint unified dataset + unseen manual eval set
.venv\Scripts\python.exe scripts\build_multilingual_dataset.py
.venv\Scripts\python.exe scripts\make_unseen_eval.py

# Train & compare MuRIL vs XLM-R on GPU (checkpoints saved to models/multitask_nlu/, gitignored)
.venv\Scripts\python.exe train_multilingual.py --models muril,xlmr --epochs 4 --batch-size 16
.venv\Scripts\python.exe train_multilingual.py --models xlmr --epochs 5 --batch-size 16

# Evaluate TF-IDF vs neural multi-task checkpoint by language & script
.venv\Scripts\python.exe evaluate_multilingual.py
```

See [docs/DATASET_PROVENANCE.md](docs/DATASET_PROVENANCE.md) for licenses/provenance and [docs/ADDING_INTENTS.md](docs/ADDING_INTENTS.md) for extending intents and examples.

---

## Limitations & Safety Design

1. **ASR-Dropped Negation:** If the ASR model drops a negation word completely (e.g., omitting *"mat"* or *"cheyyoddu"*), downstream rules cannot reliably recover it. That is why all consequential actions (`PAY_BILL`, `REGISTER_COMPLAINT`, `BOOK_APPOINTMENT`, `CANCEL_APPOINTMENT`) **always require explicit confirmation** with digit-by-digit ID readback, and `/api/simulate` refuses unconfirmed consequential requests server-side.
2. **Uncalibrated Classifier Scores:** `scores.top1` and `scores.margin` are raw model outputs, not calibrated probabilities, and are never labeled `"confidence %"` in the UI.
3. **Kiosk / Helpline Impact:** Real-world deployment in municipal kiosks or helplines is a hypothesis requiring user testing and noise-robustness evaluation.

---

## Privacy, Attribution & AI-Assistance Disclosure

- **Privacy:** Temporary audio files are deleted in `finally` blocks immediately after each request. No private recordings, secrets, or model weights are committed to git.
- **Model Attribution:**
  - **Built with Indic-Transcribe-Flex from Bodhan AI / AI4Bharat** (crediting **NVIDIA Canary-1B-v2**; Indic Open Model License v1.0 — review hosting terms before any public deployment).
  - Fallback ASR: **faster-whisper** / OpenAI Whisper `small` (MIT License).
  - Full dependency and dataset licenses are in [ATTRIBUTION.md](ATTRIBUTION.md).
- **AI-Assistance Disclosure:** Code, tests, and documentation were authored with AI coding assistance under human-specified contracts and verified locally via `pytest`, `uvicorn`, and browser inspection.
