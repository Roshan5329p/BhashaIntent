# Multilingual Model Comparison (Held-Out Group-Disjoint Dev Splits)

- **Device:** `cuda` (NVIDIA GeForce RTX 4050 Laptop GPU)
- **Active Checkpoint:** `models/multitask_nlu/` (`xlm-roberta-base` v2, `multitask-xlmr-v1`, gitignored)

| Run | Backbone | License | Dev `n` | Epochs | Intent Acc | Intent Macro-F1 | Entity Span F1 | Unknown F1 | Negation F1 | Selection Score | Train Time (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `muril` (v1) | `google/muril-base-cased` | apache-2.0 | 364 | 4 | 0.8297 | 0.7163 | 0.0000 | 0.8959 | 0.0000 | 0.4477 | 109.7 |
| `xlmr` (v1) | `xlm-roberta-base` | mit | 364 | 4 | 0.9121 | 0.8679 | 0.7250 | 0.9754 | 0.0000 | 0.7490 | 565.3 |
| **`xlmr` (v2, active)** | `xlm-roberta-base` | mit | 436 | 5 | **0.9335** | **0.8943** | **0.9251** | **0.9747** | 0.0000* | **0.8221** | 1154.6 |

*\*In `xlmr` (v2), `negation_f1` peaked at `0.1714` at epoch 4 with `pos_weight=8.0` and was `0.0000` at epoch 5; deterministic clause-level action negation + fault masking in `src/policy.py` remains the primary negation safeguard.*
