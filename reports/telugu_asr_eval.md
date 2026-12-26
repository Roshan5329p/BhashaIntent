# Telugu & Tenglish Voice Recognition Benchmark (Cloudflare Workers AI Free Tier)

**Date:** 2026-12-26  
**Deployed Target Tested:** `https://bhashaintent.pages.dev/api/translate-audio` & `/api/translate-text` (`ca3a9ba`)  
**ASR Model:** `@cf/openai/whisper-large-v3-turbo` (`language: "te" | "hi" | "en"`, `vad_filter: true`, `condition_on_previous_text: false`)  
**Translation Model:** `@cf/meta/llama-3.3-70b-instruct-fp8-fast`  
**Raw Data:** [telugu_asr_eval_raw.json](telugu_asr_eval_raw.json)

---

## 1. Real Human Telugu Speech (`google/fleurs` `te_in` Validation, CC-BY-4.0, `n=10`)

Measured **transcription accuracy (WER/CER)** separately from **translation accuracy (`MT(ref)` vs `MT(asr)`)**.

| ID | Speaker | WER (Raw) | CER (Raw) | ASR Latency | Key Error Pattern |
|---|---|---|---|---|---|
| 1519 | M | `0.737` | `0.250` | `2994 ms` | Agglutinative suffix garbled (`మెరుగుపరుచుకోవచ్చు` → `మరగపారచాగాచాచా`) |
| 1577 | F | `0.714` | `0.162` | `2938 ms` | `అర్థం` → `కర్తం`, `ఖచ్చితంగా` → `పచ్చితంగా` (negation `కాదు` preserved) |
| 1538 | M | `0.667` | `0.600` | `15940 ms` | Truncated tail (`ఇది నిర...`) + English proper names transliterated |
| 1652 | M | `1.000` | `0.170` | `1346 ms` | Loanword/name splits (`ఆర్థోడాక్స్` → `అర్తో డాక్స`, `మోల్డోవాలో` → `మిల్డో వాలో`) |
| 1608 | F | `0.636` | `0.243` | `10822 ms` | Multi-clause + name (`armand versace` → `ఆర్మన వార్సేస్`) |
| 1548 | M | `0.769` | `0.299` | `6135 ms` | Vowel & spacing errors (`వేల మైళ్ల` → `వెళమాయల`, `శాటిలైట్ ని` → `శాట్లేట్ను`) |
| 1516 | M | `0.643` | `0.287` | `2663 ms` | Negation `చేయకండి` preserved; `గౌరవించి` → `గవరువించి` |
| 1544 | M | `1.158` | `0.225` | `3577 ms` | Word splits + minor insertions (`కీటకాలు` → `కిటకాలు`) |
| 1562 | F | `0.462` | `0.128` | `2045 ms` | Best clip (`ఇనుము బండ్ల` → `ఇనిముబాండి`) |
| 1539 | M | `0.722` | `0.236` | `9198 ms` | Truncated final word (`తెలియ`) |

- **Aggregate Real Human Baseline (`n=10`):** **`avg WER = 0.751` (75.1%)**, **`avg CER = 0.260` (26.0%)**.
- **Translation vs ASR Separation:**
  - `MT(ref)` (translating the ground-truth human Telugu transcript): **consistently faithful and natural English** across all 10 sentences.
  - `MT(asr)` (translating Whisper's noisy Telugu transcript): errors cascade directly from Whisper's Telugu spelling/truncation slips (e.g., `మరగపారచాగాచాచా` → `"ruining"`, `అర్తో డాక్స మిల్డో వాలో` → `"Arto Docs Christian Mildo Valo"`).

---

## 2. Audio Preprocessing A/B Test (`google/fleurs` `te_in`, `n=5`)

| Variant | Avg WER | Avg CER | Verdict |
|---|---|---|---|
| **Raw uploaded audio** | **`0.751`** | `0.285` | Keep |
| Peak-normalized (`-1 dBFS`) + `250 ms` pad (16 kHz mono WAV) | `0.790` | `0.277` | **No WER gain** — did **not** add aggressive normalization/padding |

---

## 3. Separate Neural TTS Set (`edge-tts` — Male & Female Voices)

*(Reported separately from real human FLEURS speech.)*

| Case | Voice | Spoken | Raw Whisper Transcript | Translation |
|---|---|---|---|---|
| `te_water_F` | `te-IN-ShrutiNeural` | `నాకు నీళ్లు కావాలి` | `నాకు నేలు కావాలి` | `I need land` *(ASR error: `నీళ్లు` → `నేలు`)* |
| `te_water_M` | `te-IN-MohanNeural` | `నాకు నీళ్లు కావాలి` | `నాకు నీల్లు కావాలి.` | `I want blue ones.` *(ASR geminate slip + literal MT)* |
| `te_college_F` | `te-IN-ShrutiNeural` | `రేపు నేను కాలేజీకి వెళ్తున్నాను` | `రేపు నేను కాలే జి కి విల్తునాను` | `Tomorrow I will go to Kalee G.` *(split loanword)* |
| `te_college_M` | `te-IN-MohanNeural` | `రేపు నేను కాలేజీకి వెళ్తున్నాను` | `రేపు నేను కాలే జికి వితునాను` | `Tomorrow I will give it to Kale.` *(split loanword)* |
| `te_bill_F` | `te-IN-ShrutiNeural` | `నా కరెంట్ బిల్లు ఎంత వచ్చింది?` | `నా కరెంట్ బిలు ఎంతవచ్చింది.` | `My current bill is how much.` ✅ |
| `te_name_num_M` | `te-IN-MohanNeural` | `రాజేష్ గారి కన్స్యూమర్ నంబర్ 004521 చెక్ చేయండి.` | `రాజేశ్ గారి కంస్యుమర నంబర సున్నా సున్నా నాలుగు అయిదు రేండు ఉకటి చెక్ చేండి` | `Please check Rajesh's consumer number 00452.` *(dropped final digit `1`)* |
| `tenglish_office_F` | `te-IN-ShrutiNeural` | `Nenu repu office ki vellanu.` | `నేనో రేపు అఫిస్ కి విలాను.` | `I won't go to the office tomorrow.` ✅ |
| `tenglish_bill_neg_F` | `te-IN-ShrutiNeural` | `Please bill pay cheyyaku.` | `ప్లీస్ బిల్ పే చేయకు.` | `Please don't pay the bill.` ✅ *(norm variant flipped `చేయకు` → `చేయగు`)* |
| `hi_water_F` | `hi-IN-SwaraNeural` | `मुझे पानी चाहिए` | `मुझे पानी चाहिए` | `I need water` ✅ |
| `en_bill_F` | `en-IN-NeerjaNeural` | `Please check my electricity bill for consumer number 004521.` | `Please check my electricity bill for consumer number 004521.` | `कृपया उपभोक्ता संख्या 004521 के लिए मेरा बिजली बिल जाँचें।` ✅ |

---

## 4. Model & Free-Tier Hosting Assessment

| Option | Hosted on Cloudflare Workers AI? | Cost | Decision |
|---|---|---|---|
| `@cf/openai/whisper-large-v3-turbo` | **Yes** | Free tier (~`$0.000513/min` eq. Neurons) | **Keep** (lowest cost, supports `language`, `vad_filter`, `segments`) |
| `@cf/deepgram/nova-3` | Yes (partner) | ~`$0.0052/min` (~10× Neuron cost) | Skip for free-tier budget |
| **AI4Bharat IndicConformer (`600M`)** | **No** | No guaranteed free permanent REST API (requires self-hosted GPU or ephemeral HF Space) | Cannot host reliably on free Cloudflare stack |

---

## 5. Change Prepared Locally (Zero Hardcoded Word Substitutions, Not Yet Deployed)

- **[web/functions/_shared/bhasha.js](../web/functions/_shared/bhasha.js):** Added general context-aware ASR-transcript and spoken-digit preservation instructions to `buildTranslationPrompt` so Llama-3.3-70B does not drop trailing spoken digits (`ఉకటి`/`ఒకటి`) or literally mistranslate minor Whisper spelling slips — with **zero** hardcoded word replacements.
- **Edit transcript & retranslation:** Preserved and working cleanly.
- **Hindi & English:** Both regression cases transcribed and translated verbatim (`hi_water_F`, `en_bill_F`).

## 6. Remaining Limitations

1. **Raw Telugu ASR ceiling on `@cf/openai/whisper-large-v3-turbo`:** On real human `google/fleurs` `te_in` speech, Whisper averages **`WER = 0.751`, `CER = 0.260`**. Prompting or audio normalization cannot fix acoustic vowel/consonant/truncation errors made by Whisper itself; a Telugu-specialized ASR model (e.g., AI4Bharat IndicConformer) would be required to reduce raw Telugu WER substantially.
2. **Whisper parameter ablation (`vad_filter: false` / `initial_prompt` / `beam_size`):** Not executed in this run due to tool payload constraints for raw WAV base64; can be run via a temporary Worker or dashboard Playground if desired.
3. **Human Tenglish/regional accents:** FLEURS `te_in` covers standard read Telugu (male/female, with some English loanwords/proper names); spontaneous conversational Tenglish and Telangana/Andhra regional accents still require live testing with local speakers.
