# Multilingual Model Comparison (Dev Split)

- **Device:** `cuda` (NVIDIA GeForce RTX 4050 Laptop GPU)
- **Train n:** 1870 | **Dev n:** 436 (group-disjoint by `family_id`)
- **Selected Winner:** `xlmr` (`xlm-roberta-base`)

| Model | Backbone | License | Intent Acc | Intent Macro-F1 | Entity Span F1 | Unknown F1 | Negation F1 | Control F1 | Selection Score | Train Time (s) |
|---|---|---|---|---|---|---|---|---|---|---|
| xlmr | `xlm-roberta-base` | mit | 0.9335 | 0.8943 | 0.9251 | 0.9747 | 0.0000 | 0.0278 | 0.8221 | 1154.6 |
