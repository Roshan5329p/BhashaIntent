# BhashaIntent — Workspace Rules & Contracts (AGENTS.md)

## Non-Negotiable Rules
1. Never invent results, benchmarks, requirements, files, or working integrations. Unmeasured values are `pending`.
2. Never substitute canned or hard-coded predictions for inference. If inference fails, show an error.
3. All services, offices, accounts, and actions are fictional and simulated. No real payments or APIs.
4. Report what ran, what passed, and what is unverified. Do not claim a check you did not perform.
5. Write original code. Do not copy other teams' PS-02 code or models. Attribute every dependency, model, and dataset.
6. No secrets, private recordings, or model weights in git.
7. Publish voices only with explicit permission (`consent_public: true`).
8. Ask the user before anything destructive, paid, or publicly visible (deploy, tunnel, push to a public repo).
9. Whenever a task pauses, blocks, or stops waiting unexpectedly, notify the user clearly once with the current status and next step (and never say you are waiting without actually scheduling a timer or background task).

## Environment
- OS: Windows 11, PowerShell 5.1 (never use `&&` or `||` in shell commands; use `;` and check `$LASTEXITCODE`).
- Python: `.venv\Scripts\python.exe` (Python 3.10.21).
- Pytest: `.venv\Scripts\pytest.exe -q`.

## Frozen Contracts (Stage 1)
- Intents, slots, enumerations, formats, and clarification templates: `config/schema.yaml`.
- Trilingual / 3-script lexicon (Latin, Devanagari, Telugu): `config/lexicon.yaml`.
- Classifier thresholds: `config/thresholds.json`.
- API & dataset Pydantic models: `src/schemas.py`.
- Invariants:
  - `schema_version = "1.0"`, `timezone = "Asia/Kolkata"`.
  - `status` in `{"ready", "confirm", "clarify", "unknown", "error"}`.
  - `needs_clarification` is `True` if and only if `status == "clarify"`.
  - `consumer_id`, `application_id`, `appointment_id` are ALWAYS `str` (never `int`), preserving leading zeros.
  - `error.code` in `{"INVALID_AUDIO", "TOO_SHORT", "TOO_LONG", "SILENCE", "ASR_FAILED", "MODEL_MISSING", "INTERNAL"}`.

## File Ownership Boundaries
- `src/audio.py`, `src/asr/*`, `scripts/download_models.py`, `scripts/bakeoff.py` -> Audio & ASR
- `scripts/make_text_data.py`, `scripts/scenario_cards.py`, `src/normalize.py`, `src/intent.py`, `train.py`, `data/*` -> NLU Data & Intent
- `src/slots.py`, `src/policy.py`, `src/pipeline.py` -> Slots, Policy & Pipeline
- `web/*` -> Frontend UI
- `app.py`, `evaluate.py`, `tests/*`, `docs/*`, `README.md`, `ATTRIBUTION.md` -> Integration, Eval & Docs
