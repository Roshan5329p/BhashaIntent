# Attribution & Licenses

BhashaIntent is original code written for AICUXORA 2027 (PS-02). All third-party models, datasets, libraries, and fonts are attributed below.

## Models
1. **Indic-Transcribe-Flex (`bodhan-ai/indic-transcribe-flex`)** — Primary ASR adapter (optional, gated).
   - **Authors:** Bodhan AI / AI4Bharat.
   - **Architecture lineage:** Built on **NVIDIA Canary-1B-v2** (credit required).
   - **License:** Indic Open Model License v1.0.
   - **Hosting condition:** Review the Indic Open Model License v1.0 terms regarding hosting the model for third parties before any public deployment.
   - **Status:** Adapter implemented (`src/asr/flex.py`); model weights not bundled and not yet downloaded pending `HF_TOKEN` access approval.

2. **`faster-whisper` (`Systran/faster-whisper-small`, CTranslate2 INT8)** — CPU Fallback ASR.
   - **Upstream model:** OpenAI Whisper `small` (MIT License).
   - **Inference engine:** `faster-whisper` / CTranslate2 (MIT License).
   - **Status:** Downloaded locally to HF cache and verified on CPU (`int8`).

3. **`xlm-roberta-base` (`multitask-xlmr-v1`)** — Active shared multi-task NLU encoder (fine-tuned locally on RTX 4050).
   - **License:** MIT License.
   - **Status:** Fine-tuned and promoted to `models/multitask_nlu/` (gitignored).

4. **`google/muril-base-cased`** — Evaluated candidate multilingual encoder.
   - **License:** Apache-2.0 License.
   - **Status:** Benchmarked on identical dev split (`reports/model_comparison.md`); XLM-R selected as winner.

5. **`intfloat/multilingual-e5-small`** — Optional Candidate 2 intent embedding model.
   - **License:** MIT License.
   - **Status:** Supported in `train.py --compare-e5` if `sentence-transformers` is installed; not installed in default minimal environment (Candidate 1 TF-IDF + LogisticRegression selected).

## Python Dependencies (from `requirements.txt`)
- `fastapi==0.162.5` (MIT)
- `uvicorn==0.54.0` (BSD-3-Clause)
- `python-multipart==0.0.32` (Apache-2.0)
- `pydantic==2.14.4` (MIT)
- `pyyaml==6.0.5` (MIT)
- `scikit-learn==1.7.2` (BSD-3-Clause)
- `joblib==1.6.0` (BSD-3-Clause)
- `numpy==2.2.6` (BSD-3-Clause)
- `soundfile==0.14.0` (BSD-3-Clause)
- `imageio-ffmpeg==0.8.2` (BSD-2-Clause; bundles FFmpeg binary — LGPL/GPL depending on build)
- `faster-whisper==1.2.1` (MIT)
- `huggingface-hub==2.8.0` (Apache-2.0)
- `pytest==9.2.0` (MIT)
- `httpx==0.29.0` (BSD-3-Clause)
- `psutil==7.2.2` (BSD-3-Clause)
- `reportlab==5.1.0` (BSD)
- `tzdata==2026.6` (Apache-2.0)

## Typography
- **Space Grotesk**, **Noto Sans**, **Noto Sans Devanagari**, **Noto Sans Telugu** via Google Fonts (SIL Open Font License 1.1).

## Datasets
- `data/train_text.jsonl` (810 records): Template-generated code-mixed utterances created by `scripts/make_text_data.py` (`source: "template"`, `native_reviewed: false`).
- `data/external/` (gitignored; downloaded via `scripts/download_datasets.py`):
  - **Amazon MASSIVE v1.1** (`hi-IN`, `te-IN`, `en-US`) — **CC-BY-4.0** (used strictly for out-of-scope `UNKNOWN` utterances).
  - **LingoIITGN IndicTalk** (`hindi.jsonl`, `telugu.jsonl`) — **CC-BY-4.0** (used strictly for out-of-scope `UNKNOWN` conversational utterances).
  - **Google Dakshina v1.0** (`hi`/`te` transliteration lexicons) — **CC-BY-SA-4.0** (optional via `--include-dakshina`; not downloaded by default).
- **Skipped/Reference-only:** `AI4Bharat/indicnlp_catalog` (meta-catalog, heterogeneous licenses) and Telugu-English Medical Dialog (`S0885230822000729`, paywalled/unclear redistribution + medical domain mismatch). See [docs/DATASET_PROVENANCE.md](docs/DATASET_PROVENANCE.md).
- `data/unseen_eval.jsonl` (70 records): Manually authored unseen evaluation set (`needs_native_review`), never used in training or tuning.
- `data/dev.jsonl`, `data/test.jsonl`: Empty placeholders awaiting consented human speaker audio recordings via `scripts/scenario_cards.py`.
