# BhashaIntent Datasets (`data/`)

All records follow the `DatasetRecord` Pydantic schema in `src/schemas.py` and the frozen taxonomy in `config/schema.yaml`.

## Files

| File | Purpose | Source | Status |
|---|---|---|---|
| `train_text.jsonl` | Synthetic trilingual / 3-script text training set (`>= 35` utterances per intent per language pair; 9 intents × 2 language pairs = 810 records) | `template` (`scripts/make_text_data.py`) | Generated |
| `sample.jsonl` | 10 clean demo text examples across `hi-en` and `te-en` covering leading-zero spoken digits, self-correction, fault descriptions, negation, missing slots, and `UNKNOWN` | `template` (`scripts/make_text_data.py`) | Generated |
| `scenario_cards.json` | 26 natural goal-based scenario cards for human speech recording (`hi-en` & `te-en`) | `scripts/scenario_cards.py` | Generated |
| `dev.jsonl` | Held-out human speech development set for threshold tuning and ASR/NLU validation | `human` | Empty placeholder (`pending`) |
| `test.jsonl` | Held-out human speech test set for final reporting | `human` | Empty placeholder (`pending`) |

## Provenance & Evaluation Rules

1. **No synthetic-as-speech reporting**: Cross-validation on `train_text.jsonl` is strictly `synthetic_text_cv_only` and must never be reported as speech test accuracy.
2. **Human speech clips**: `dev.jsonl` and `test.jsonl` are reserved exclusively for real human speech recordings (`source: "human"`). Until human clips are recorded and annotated, `dev.jsonl` and `test.jsonl` remain empty (0 bytes) and `evaluate.py` reports speech metrics as `pending`.
3. **Privacy**: Never commit private audio recordings to git. Only publish clips with `consent_public: true`.
4. **Reference date**: All relative date annotations use `reference_date: "2026-12-23"` in `Asia/Kolkata` unless otherwise specified.
