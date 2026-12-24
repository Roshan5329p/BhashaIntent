# General-Purpose Translation Evaluation Report

Evaluated on **315 unseen everyday sentences** (`data/everyday_eval.jsonl`: 105 Hindi/Hinglish, 105 Telugu/Tenglish, 105 English) spanning 7 everyday domains: education, family, travel, shopping, food, work, and casual speech across all 6 directions (`hi↔en`, `te↔en`, `hi↔te`).

## Hardware & Model Gating Summary

- **Local hardware:** NVIDIA GeForce RTX 4050 Laptop GPU (6 GB VRAM), 23.8 GB RAM.
- **`ai4bharat/indictrans2-*` distilled models (`200M` / `320M`):** `gated=auto` on Hugging Face (require `HF_TOKEN` + license acceptance; not configured in this environment).
- **`ai4bharat/IndicXlit`:** Open (`gated=False`); integrated optionally in `src/transliterate.py` when `ai4bharat-transliteration` is installed, with Google Input Tools fallback and English-word preservation.
- **`facebook/nllb-200-distilled-600M`:** Open (`gated=False`), single unified checkpoint covering `hin_Deva`, `tel_Telu`, and `eng_Latn`.
- **Cloudflare Workers AI (`@cf/meta/llama-3.3-70b-instruct-fp8-fast`):** Used for the deployed Render Free (512 MB RAM) backend (`~0 MB` backend RAM overhead).

## Measured Metrics

| Backend | Sentences | Target Script Valid | Numbers Preserved | Median Latency | p95 Latency | Peak Host RAM | Peak GPU VRAM |
|---|---:|---:|---:|---:|---:|---:|---:|
| **NLLB-200-distilled-600M (local fp16)** | 315 | 315/315 (100.0%) | 61/64 (95.3%) | 444.6 ms | 1313.5 ms | 5858.2 MB | 1207.4 MB |
| **Cloudflare Workers AI (Llama 3.3 70B)** | 21 (stratified) | 21/21 (100.0%) | — | 951.4 ms | 1586.9 ms | ~0 MB (remote) | 0 MB (remote) |

### Per-Language Breakdown (NLLB-200 Local, 105 sentences each)

| Source Language | Total | Completed | Target Script Valid |
|---|---:|---:|---:|
| `hi` | 105 | 105 | 105/105 (100.0%) |
| `te` | 105 | 105 | 105/105 (100.0%) |
| `en` | 105 | 105 | 105/105 (100.0%) |

## Stratified Side-by-Side Sample (All 7 Topics × 3 Languages)

| Topic | Dir | Input | NLLB-200-600M (Local) | Workers AI (Llama 3.3 70B) |
|---|---|---|---|---|
| education | `hi→en` | कल मेरा कॉलेज का exam है, बहुत डर लग रहा है। | I have a college exam tomorrow, I'm scared. | My college exam is tomorrow, I'm feeling very scared. |
| family | `hi→en` | माँ की तबीयत आज थोड़ी ठीक नहीं है। | Mother 's health is not very good today. | My mother's health is not quite okay today. |
| travel | `hi→en` | यहाँ से सबसे नजदीकी मेट्रो स्टेशन कितनी दूर है? | How far is the nearest metro station from here? | How far is the nearest metro station from here? |
| shopping | `hi→en` | इस शर्ट की कीमत कितनी है, कोई discount है क्या? | What is the price of this shirt, is there any discount? | What is the price of this shirt, is there any discount? |
| food | `hi→en` | आज खाने में क्या बना है माँ? | What's made for dinner today, Mom? | What's been made for food today, mom? |
| work | `hi→en` | मेरा laptop आज office meeting में freeze हो गया। | My laptop froze at an office meeting today. | My laptop froze during the office meeting today. |
| casual | `hi→en` | अरे यार, आज मौसम बहुत अच्छा हो रहा है! | Hey, man, the weather's going great today! | Hey friend, the weather is turning out to be really great today! |
| education | `te→en` | రేపు నా కాలేజ్ exam ఉంది, చాలా భయంగా ఉంది. | My college exam is tomorrow, it's very scary. | I have a college exam tomorrow, it's really scary. |
| family | `te→en` | అమ్మకు ఈరోజు కొంచెం జ్వరం ఉంది, ఆసుపత్రికి తీసుకెళ్లాలి. | Mom has a little fever today, she needs to be taken to the hospital. | My mother has a slight fever today, I need to take her to the hospital. |
| travel | `te→en` | ఇక్కడి నుండి దగ్గరలోని మెట్రో స్టేషన్ ఎంత దూరం? | How far is the nearest metro station from here? | How far is the nearest metro station from here? |
| shopping | `te→en` | ఈ షర్ట్ ధర ఎంత, ఏమైనా discount ఉందా? | What is the price of this shirt, is there any discount? | What is the price of this shirt, is there any discount? |
| food | `te→en` | ఈరోజు భోజనంలో ఏమి వండావు అమ్మా? | What didn't you cook for lunch today, Mom? | What did you cook for lunch today, mom? |
| work | `te→en` | నాకు ఈరోజు ఆఫీస్‌లో చాలా పని ఉంది, రాత్రి ఆలస్యంగా వస్తాను. | I have a lot to do in the office today, I'll be late at night. | I have a lot of work in the office today, I will come home late tonight. |
| casual | `te→en` | అబ్బా, ఈరోజు వాతావరణం చాలా బాగుంది! | Dad, the weather is great today! | Dad, the weather is very nice today! |
| education | `en→hi` | My college exam is tomorrow, and I am really nervous. | मेरा कॉलेज परीक्षा कल है, और मैं वास्तव में घबराया हूँ. | मेरी कॉलेज परीक्षा कल है, और मैं वास्तव में चिंतित हूँ। |
| family | `en→hi` | My mother has a slight fever today; I need to take her to the clinic. | मेरी माँ को आज हल्का बुखार है, मुझे उसे क्लिनिक ले जाना है। | मेरी माँ को आज हल्का बुखार है; मुझे उन्हें क्लिनिक ले जाने की जरूरत है। |
| travel | `en→hi` | Where is the nearest metro station? I don't want to miss my train. | निकटतम मेट्रो स्टेशन कहाँ है? मैं अपनी ट्रेन को याद नहीं करना चाहता। | निकटतम मेट्रो स्टेशन कहाँ है? मैं अपनी ट्रेन चूकना नहीं चाहता। |
| shopping | `en→hi` | How much is this shirt, and is there any discount? | यह शर्ट कितनी है, और क्या कोई छूट है? | यह शर्ट कितनी है, और क्या इसमें कोई छूट है? |
| food | `en→hi` | What did you cook for lunch today, Mom? | आपने आज दोपहर के भोजन के लिए क्या बनाया है, माँ? | आज दोपहर के लिए तुमने क्या पकाया था, माँ? |
| work | `en→hi` | My laptop froze during the office meeting today. | आज कार्यालय की बैठक के दौरान मेरा लैपटॉप ठण्डा हो गया। | मेरा लैपटॉप आज ऑफिस की मीटिंग के दौरान हैंग हो गया। |
| casual | `en→hi` | Oh man, the weather is so nice today! | ओह आदमी, आज मौसम इतना अच्छा है! | अरे वाह, आज का मौसम बहुत ही अच्छा है! |

## Fine-Tuning Assessment & Hosting Requirements

- **Fine-tuning needed?** No immediate fine-tuning is required for everyday pretrained translation quality using Workers AI Llama 3.3 70B or local NLLB-200 + selective Roman transliteration.
- **Hosting requirements:**
  - **Render Free (512 MB RAM):** Must use remote `workers-ai` backend (`~0 MB` extra RAM). Non-silent Whisper audio transcription still exceeds 512 MB RAM on Render Free.
  - **Local RTX 4050 (6 GB VRAM) / Paid GPU or ≥ 4 GB RAM Cloud Run:** Can run `BHASHA_GENERAL_MT_BACKEND=nllb` (`facebook/nllb-200-distilled-600M`) locally alongside `faster-whisper`.
- **Unsupported / limited cases:**
  - Rare regional idioms, heavy multi-language sentence fragments without verb tense cues, and audio files > 5 MB or > 20 s.
  - `IndicTrans2` distilled models require Hugging Face license acceptance (`HF_TOKEN`).
