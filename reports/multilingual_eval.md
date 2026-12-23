# Multilingual Generalization Evaluation

- **Platform:** `Windows-10-10.0.26300-SP0`
- **Unified Test Split (`family_id`-disjoint):** n = 334
- **Unseen Manual Eval Set:** n = 70

## Backend: `tfidf` (`intent-tfidf-v1.0`)

### Unified Group-Disjoint Test — Overall

| Slice | n | Intent Acc | Macro-F1 | Entity F1 | Unknown F1 | Clarify F1 | Incorrect Accept | Coverage | Median ms |
|---|---|---|---|---|---|---|---|---|---|
| `overall` | 334 | 279/334 (83.5%) | 0.788 | 0.810 | 0.831 | 0.655 | 11/334 (3.3%) | 35.9% | 77.2 |

### Unified Test — By Language

| Slice | n | Intent Acc | Macro-F1 | Entity F1 | Unknown F1 | Clarify F1 | Incorrect Accept | Coverage | Median ms |
|---|---|---|---|---|---|---|---|---|---|
| `hi_devanagari` | 79 | 61/79 (77.2%) | 0.560 | 0.491 | 0.836 | 0.400 | 5/79 (6.3%) | 12.7% | 77.1 |
| `hi_roman` | 33 | 23/33 (69.7%) | 0.586 | 0.840 | 0.500 | 0.588 | 0/33 (0.0%) | 39.4% | 76.8 |
| `hi_te_en_mixed` | 27 | 23/27 (85.2%) | 0.762 | 0.917 | 0.000 | 1.000 | 0/27 (0.0%) | 66.7% | 79.5 |
| `hinglish` | 47 | 35/47 (74.5%) | 0.619 | 0.692 | 0.783 | 0.600 | 1/47 (2.1%) | 27.7% | 76.9 |
| `te_roman` | 28 | 28/28 (100.0%) | 1.000 | 0.978 | 0.000 | 1.000 | 0/28 (0.0%) | 82.1% | 98.4 |
| `te_telugu` | 77 | 72/77 (93.5%) | 0.884 | 0.976 | 0.949 | 0.706 | 4/77 (5.2%) | 32.5% | 77.8 |
| `tenglish` | 43 | 37/43 (86.1%) | 0.786 | 0.865 | 0.833 | 0.833 | 1/43 (2.3%) | 41.9% | 71.2 |

### Unified Test — By Script

| Slice | n | Intent Acc | Macro-F1 | Entity F1 | Unknown F1 | Clarify F1 | Incorrect Accept | Coverage | Median ms |
|---|---|---|---|---|---|---|---|---|---|
| `devanagari` | 59 | 47/59 (79.7%) | 0.663 | 0.486 | 0.842 | 0.545 | 4/59 (6.8%) | 15.2% | 74.7 |
| `latin` | 178 | 146/178 (82.0%) | 0.805 | 0.853 | 0.717 | 0.754 | 2/178 (1.1%) | 47.8% | 77.2 |
| `mixed` | 39 | 33/39 (84.6%) | 0.523 | 0.692 | 0.903 | 0.000 | 1/39 (2.6%) | 15.4% | 135.4 |
| `telugu` | 58 | 53/58 (91.4%) | 0.862 | 0.968 | 0.927 | 0.857 | 4/58 (6.9%) | 34.5% | 74.2 |

### Unseen Manual Eval — Overall

| Slice | n | Intent Acc | Macro-F1 | Entity F1 | Unknown F1 | Clarify F1 | Incorrect Accept | Coverage | Median ms |
|---|---|---|---|---|---|---|---|---|---|
| `overall` | 70 | 56/70 (80.0%) | 0.823 | 0.781 | 0.581 | 0.769 | 1/70 (1.4%) | 55.7% | 72.8 |

### Unseen Manual Eval — By Language

| Slice | n | Intent Acc | Macro-F1 | Entity F1 | Unknown F1 | Clarify F1 | Incorrect Accept | Coverage | Median ms |
|---|---|---|---|---|---|---|---|---|---|
| `hi_devanagari` | 10 | 8/10 (80.0%) | 0.741 | 0.632 | 0.667 | 0.000 | 0/10 (0.0%) | 60.0% | 86.5 |
| `hi_roman` | 10 | 7/10 (70.0%) | 0.600 | 0.800 | 0.400 | 0.500 | 0/10 (0.0%) | 50.0% | 76.3 |
| `hi_te_en_mixed` | 8 | 8/8 (100.0%) | 1.000 | 0.952 | 1.000 | 0.000 | 0/8 (0.0%) | 75.0% | 70.7 |
| `hinglish` | 12 | 9/12 (75.0%) | 0.815 | 0.783 | 0.500 | 0.667 | 1/12 (8.3%) | 58.3% | 72.7 |
| `te_roman` | 9 | 9/9 (100.0%) | 1.000 | 1.000 | 1.000 | 1.000 | 0/9 (0.0%) | 33.3% | 72.9 |
| `te_telugu` | 9 | 7/9 (77.8%) | 0.722 | 0.824 | 0.500 | 0.000 | 0/9 (0.0%) | 66.7% | 69.5 |
| `tenglish` | 12 | 8/12 (66.7%) | 0.685 | 0.609 | 0.500 | 1.000 | 0/12 (0.0%) | 50.0% | 66.5 |

### Unseen Manual Eval — By Script

| Slice | n | Intent Acc | Macro-F1 | Entity F1 | Unknown F1 | Clarify F1 | Incorrect Accept | Coverage | Median ms |
|---|---|---|---|---|---|---|---|---|---|
| `devanagari` | 8 | 6/8 (75.0%) | 0.667 | 0.533 | 0.667 | 0.000 | 0/8 (0.0%) | 50.0% | 80.6 |
| `latin` | 51 | 41/51 (80.4%) | 0.832 | 0.804 | 0.571 | 0.800 | 1/51 (2.0%) | 52.9% | 70.5 |
| `mixed` | 4 | 3/4 (75.0%) | 0.556 | 0.857 | 0.000 | 0.000 | 0/4 (0.0%) | 75.0% | 108.0 |
| `telugu` | 7 | 6/7 (85.7%) | 0.809 | 0.857 | 0.667 | 0.000 | 0/7 (0.0%) | 71.4% | 69.5 |

### Sample Unseen Failures (17 total)

- **`u01`** (hi_devanagari, devanagari): `क्या आप बता सकते हैं कि मेरा गैस बिल अभी कितना बाकी है?` — gold=(CHECK_BILL, `ready`) vs pred=(UNKNOWN, `unknown`)
- **`u02`** (hi_roman, latin): `bhaisaab bijlee ka bil kitna bana hai is baar, no 006543` — gold=(CHECK_BILL, `ready`) vs pred=(UNKNOWN, `unknown`)
- **`u04`** (te_telugu, telugu): `నా ఇంటి పన్ను బిల్ ఇంకా ఎంత కట్టాలో చూపించగలరా?` — gold=(CHECK_BILL, `ready`) vs pred=(UNKNOWN, `unknown`)
- **`u06`** (tenglish, latin): `plz dont pay my water bill just show how much is due` — gold=(CHECK_BILL, `ready`) vs pred=(UNKNOWN, `unknown`)
- **`u08`** (hinglish, latin): `bill pay mat karna yaar, bas gas ka amnt bata do` — gold=(CHECK_BILL, `ready`) vs pred=(None, `clarify`)
- **`u09`** (hi_devanagari, devanagari): `कृपया मेरे पानी के बिल का भुगतान तुरंत करें, ग्राहक संख्या 007711` — gold=(PAY_BILL, `confirm`) vs pred=(UNKNOWN, `unknown`)
- **`u10`** (hi_roman, latin): `mujhe property tax jama karwana hai` — gold=(PAY_BILL, `clarify`) vs pred=(UNKNOWN, `unknown`)
- **`u11`** (hinglish, latin): `clear my electricty dues for account 003344 right away` — gold=(PAY_BILL, `confirm`) vs pred=(UNKNOWN, `unknown`)
- **`u17`** (hi_roman, latin): `mera naya connection ka aavedan kahan tak pahuncha` — gold=(CHECK_APPLICATION_STATUS, `clarify`) vs pred=(UNKNOWN, `unknown`)
- **`u19`** (te_telugu, mixed): `నా దరఖాస్తు APP-2090 ఏ దశలో ఉందో చెప్పండి` — gold=(CHECK_APPLICATION_STATUS, `ready`) vs pred=(UNKNOWN, `unknown`)

## Backend: `neural` (`multitask-xlmr-v1`)

### Unified Group-Disjoint Test — Overall

| Slice | n | Intent Acc | Macro-F1 | Entity F1 | Unknown F1 | Clarify F1 | Incorrect Accept | Coverage | Median ms |
|---|---|---|---|---|---|---|---|---|---|
| `overall` | 334 | 315/334 (94.3%) | 0.893 | 0.910 | 0.954 | 0.844 | 2/334 (0.6%) | 44.0% | 42.0 |

### Unified Test — By Language

| Slice | n | Intent Acc | Macro-F1 | Entity F1 | Unknown F1 | Clarify F1 | Incorrect Accept | Coverage | Median ms |
|---|---|---|---|---|---|---|---|---|---|
| `hi_devanagari` | 79 | 73/79 (92.4%) | 0.795 | 0.787 | 0.990 | 0.632 | 0/79 (0.0%) | 19.0% | 42.3 |
| `hi_roman` | 33 | 31/33 (93.9%) | 0.818 | 0.963 | 0.800 | 0.909 | 2/33 (6.1%) | 69.7% | 47.4 |
| `hi_te_en_mixed` | 27 | 27/27 (100.0%) | 1.000 | 1.000 | 0.000 | 1.000 | 0/27 (0.0%) | 81.5% | 58.0 |
| `hinglish` | 47 | 46/47 (97.9%) | 0.955 | 0.746 | 0.973 | 1.000 | 0/47 (0.0%) | 48.9% | 41.4 |
| `te_roman` | 28 | 27/28 (96.4%) | 0.846 | 0.978 | 0.000 | 0.909 | 0/28 (0.0%) | 78.6% | 55.5 |
| `te_telugu` | 77 | 70/77 (90.9%) | 0.824 | 0.976 | 0.932 | 0.750 | 0/77 (0.0%) | 27.3% | 41.3 |
| `tenglish` | 43 | 41/43 (95.3%) | 0.835 | 1.000 | 0.938 | 0.909 | 0/43 (0.0%) | 48.8% | 41.4 |

### Unified Test — By Script

| Slice | n | Intent Acc | Macro-F1 | Entity F1 | Unknown F1 | Clarify F1 | Incorrect Accept | Coverage | Median ms |
|---|---|---|---|---|---|---|---|---|---|
| `devanagari` | 59 | 53/59 (89.8%) | 0.760 | 0.745 | 0.986 | 0.632 | 0/59 (0.0%) | 17.0% | 41.1 |
| `latin` | 178 | 172/178 (96.6%) | 0.902 | 0.929 | 0.937 | 0.946 | 2/178 (1.1%) | 62.4% | 42.5 |
| `mixed` | 39 | 39/39 (100.0%) | 1.000 | 1.000 | 1.000 | 0.000 | 0/39 (0.0%) | 25.6% | 70.5 |
| `telugu` | 58 | 51/58 (87.9%) | 0.790 | 0.968 | 0.907 | 0.750 | 0/58 (0.0%) | 27.6% | 40.8 |

### Unseen Manual Eval — Overall

| Slice | n | Intent Acc | Macro-F1 | Entity F1 | Unknown F1 | Clarify F1 | Incorrect Accept | Coverage | Median ms |
|---|---|---|---|---|---|---|---|---|---|
| `overall` | 70 | 61/70 (87.1%) | 0.876 | 0.887 | 0.667 | 0.800 | 1/70 (1.4%) | 62.9% | 44.4 |

### Unseen Manual Eval — By Language

| Slice | n | Intent Acc | Macro-F1 | Entity F1 | Unknown F1 | Clarify F1 | Incorrect Accept | Coverage | Median ms |
|---|---|---|---|---|---|---|---|---|---|
| `hi_devanagari` | 10 | 8/10 (80.0%) | 0.796 | 0.762 | 0.500 | 1.000 | 0/10 (0.0%) | 70.0% | 50.8 |
| `hi_roman` | 10 | 8/10 (80.0%) | 0.722 | 1.000 | 0.500 | 0.667 | 0/10 (0.0%) | 50.0% | 43.8 |
| `hi_te_en_mixed` | 8 | 8/8 (100.0%) | 1.000 | 0.952 | 1.000 | 0.000 | 0/8 (0.0%) | 75.0% | 43.3 |
| `hinglish` | 12 | 9/12 (75.0%) | 0.741 | 0.880 | 0.500 | 0.667 | 1/12 (8.3%) | 58.3% | 48.2 |
| `te_roman` | 9 | 8/9 (88.9%) | 0.852 | 1.000 | 0.667 | 0.909 | 0/9 (0.0%) | 22.2% | 43.3 |
| `te_telugu` | 9 | 9/9 (100.0%) | 1.000 | 1.000 | 1.000 | 0.000 | 0/9 (0.0%) | 88.9% | 50.7 |
| `tenglish` | 12 | 11/12 (91.7%) | 0.941 | 0.741 | 0.800 | 1.000 | 0/12 (0.0%) | 75.0% | 42.0 |

### Unseen Manual Eval — By Script

| Slice | n | Intent Acc | Macro-F1 | Entity F1 | Unknown F1 | Clarify F1 | Incorrect Accept | Coverage | Median ms |
|---|---|---|---|---|---|---|---|---|---|
| `devanagari` | 8 | 6/8 (75.0%) | 0.738 | 0.706 | 0.500 | 1.000 | 0/8 (0.0%) | 62.5% | 47.3 |
| `latin` | 51 | 44/51 (86.3%) | 0.848 | 0.891 | 0.667 | 0.786 | 1/51 (2.0%) | 56.9% | 43.3 |
| `mixed` | 4 | 4/4 (100.0%) | 1.000 | 1.000 | 0.000 | 0.000 | 0/4 (0.0%) | 100.0% | 60.4 |
| `telugu` | 7 | 7/7 (100.0%) | 1.000 | 1.000 | 1.000 | 0.000 | 0/7 (0.0%) | 85.7% | 45.5 |

### Sample Unseen Failures (11 total)

- **`u01`** (hi_devanagari, devanagari): `क्या आप बता सकते हैं कि मेरा गैस बिल अभी कितना बाकी है?` — gold=(CHECK_BILL, `ready`) vs pred=(UNKNOWN, `unknown`)
- **`u08`** (hinglish, latin): `bill pay mat karna yaar, bas gas ka amnt bata do` — gold=(CHECK_BILL, `ready`) vs pred=(None, `clarify`)
- **`u17`** (hi_roman, latin): `mera naya connection ka aavedan kahan tak pahuncha` — gold=(CHECK_APPLICATION_STATUS, `clarify`) vs pred=(UNKNOWN, `unknown`)
- **`u29`** (hi_te_en_mixed, latin): `Malakpet mein paani ravatledu complaint pettu` — gold=(REGISTER_COMPLAINT, `confirm`) vs pred=(REGISTER_COMPLAINT, `clarify`)
- **`u52`** (hi_roman, latin): `kaise use karein isko bata do` — gold=(HELP, `ready`) vs pred=(None, `clarify`)
- **`u53`** (hinglish, latin): `what tasks can this voice bot handle` — gold=(HELP, `ready`) vs pred=(UNKNOWN, `unknown`)
- **`u55`** (te_roman, latin): `em panulu cheyagalavo okasari cheppu` — gold=(HELP, `ready`) vs pred=(None, `clarify`)
- **`u64`** (hi_devanagari, devanagari): `बिल पे मत करो भाई, रहने दो` — gold=(UNKNOWN, `clarify`) vs pred=(PAY_BILL, `clarify`)
- **`u65`** (tenglish, latin): `complaint register cheyyoddu please` — gold=(UNKNOWN, `clarify`) vs pred=(None, `clarify`)
- **`u66`** (hinglish, latin): `Check my water bill and also file a garbage complaint in Dwarka` — gold=(CHECK_BILL, `clarify`) vs pred=(REGISTER_COMPLAINT, `confirm`)

## Limitations
- Template/synthetic custom utterances remain `needs_native_review` until verified by native Hindi and Telugu speakers.
- Results reflect text generalization; end-to-end spoken ASR accuracy requires consented human audio recordings in `data/dev.jsonl` and `data/test.jsonl`.
- Do not claim universal understanding of arbitrary dialects, slang, or out-of-domain dialogues.
