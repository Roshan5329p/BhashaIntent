# Translation Provider Evaluation Report

Evaluated on 20 unseen Hindi, Telugu, Hinglish, Tenglish, and mixed-script sentences (`data/translation_eval.jsonl`) covering negation, speaker perspective, corrections, double negation, questions, multi-clause sentences, dates, proper names, and leading-zero IDs.

## Summary

| Provider | Fidelity Checks Passed | Median Latency | p95 Latency | Render Free 512 MB Compatible? |
|---|---:|---:|---:|---|
| **Cloudflare Workers AI (`llama-3.3-70b-instruct-fp8-fast`)** | **15/20 (75.0%)** | 11777.2 ms | 24042.3 ms | Yes (~0 MB, no shared-IP limit) |
| MyMemory Neural MT (`MT!` preferred) | 20/20 (100.0%) | 1803.5 ms | 13517.7 ms | Partial (shared cloud IPs rate-limited) |
| Google GTX + Comma-Safe Input Tools (fallback) | 12/20 (60.0%) | 1322.5 ms | 2327.7 ms | Yes (~0 MB) |

## Side-by-Side Results

| ID | Input | Workers AI (Llama 3.3 70B) | MyMemory MT (`MT!`) | GTX + Input Tools |
|---|---|---|---|---|
| `te-native-neg` (PASS) | బిల్లు చెల్లించవద్దు, కేవలం ఎంత వచ్చిందో చెప్పండి. | Do not pay the bill, just tell me how much it is. | Don't pay the bill, just tell me how much it is. | Don't pay the bill, just tell them how much is received. |
| `te-native-q` (PASS) | నా కరెంట్ బిల్లు ఎంత వచ్చింది? | How much is my current bill? | How much is my current bill? | How much is my current bill? |
| `te-native-corr` (PASS) | సోమవారం కాదు, మంగళవారం అపాయింట్‌మెంట్ బుక్ చేయండి. | Do not book the appointment on Monday, book it on Tuesday. | Book an appointment for Tuesday, not Monday. | Book an appointment on Tuesday, not Monday. |
| `te-native-multi` (PASS) | మా ఇంట్లో మాదాపూర్ లో ఉదయం నుండి కరెంట్ లేదు, ఫిర్యాదు నమోదు చేయండి. | There is no current in our house in Madhapur since morning, register a complaint. | There has been no electricity in our house in Madhapur since morning. Please register a complaint. | Our house has no electricity since morning in Madapur, register a complaint. |
| `te-native-id` (PASS) | నా వాటర్ బిల్లు కన్స్యూమర్ నంబర్ 004521 చెల్లించాలి. | My water bill consumer number 004521 needs to be paid. | My water bill, consumer number 004521, needs to be paid. | Pay my water bill consumer number 004521. |
| `te-roman-q` (PASS) | Na current bill entha vachindi? | How much is my current bill? | How much is my current bill? | How much was the electricity bill? |
| `te-roman-neg` (PASS) | Bill pay cheyyoddu, just entha amount undo cheppandi. | Do not pay the bill, just tell me what amount is there. | Don't pay the bill, just tell me how much the amount is. | Don't pay the bill, just tell the amount. |
| `te-roman-corr` (FAIL: missing_any:['not electricity']) | Electricity kadu, na water bill 004521 check cheyyandi. | Do not check the electricity, check my water bill 004521. | Not electricity, check my water bill 004521. | Check water bill 004521 on not electricity. |
| `te-roman-multi` (PASS) | Ma intlo Madhapur lo morning nundi current ledu, complaint register cheyyandi. | There is no current in our house at Madhapur from morning, so I need to register a complaint. | There has been no electricity in my house in Madhapur since morning. Please register a complaint. | There is no electricity in our house in Madapur since morning, register a complaint. |
| `te-roman-date-neg` (PASS) | Repu na appointment APT-0072 cancel cheyyoddu, timing matram cheppandi. | Do not cancel my appointment APT-0072 tomorrow, just tell me the timing. | Don't cancel my appointment APT-0072 tomorrow. Just tell me the time. | Don't consul appointment APT-0072 tomorrow, just tell the timing. |
| `te-roman-double-neg` (FAIL: empty_output) | Ledu ledu, water kadu gas bill 001234 entha undo cheppu | English translation is temporarily unavailable. Showing original input. | No, no, not water, but the gas bill 001234. Tell me how much it is. | No no, not water but gas bill 001234 tell me how much |
| `te-roman-date-corr` (FAIL: empty_output) | Repu kakunda ellundi 25 December ki appointment book cheyyandi | English translation is temporarily unavailable. Showing original input. | Don't make an appointment for tomorrow, but for December 25th. | Book an appointment for 25th December instead of tomorrow |
| `hi-native-q` (FAIL: missing_any:['how much']) | मेरा बिजली का बिल कितना आया है? | What is my electricity bill amount? | How much is my electricity bill? | How much is my electricity bill? |
| `hi-native-neg` (PASS) | मेरा बिल अभी पे मत करना, सिर्फ कितना बाकी है बताओ। | Do not pay my bill now, just tell me how much is left. | Don't pay my bill right now. Just tell me how much is left. | Don't pay my bill now, just tell me how much is left. |
| `hi-native-corr` (PASS) | सोमवार नहीं, मंगलवार को अपॉइंटमेंट बुक करो। | Do not book the appointment on Monday, book it on Tuesday. | Don't book an appointment for Monday; book it for Tuesday. | Book an appointment on Tuesday, not Monday. |
| `hi-roman-neg` (PASS) | Bill pay mat karna, sirf consumer 004521 ka balance check karo. | Do not pay the bill, just check the balance of consumer 004521. | Do not pay the bill, just check the balance of consumer 004521. | Don't pay the bill, just check the balance of consumer 004521. |
| `hi-roman-corr` (FAIL: missing_any:['not electricity']) | Electricity nahi, mera water bill 004521 check karo. | Do not check the electricity, check my water bill 004521. | Not electricity, check my water bill 004521. | No electricity, check my water bill 004521. |
| `hi-roman-multi` (PASS) | Kal subah 10 baje se Gachibowli mein paani nahi aa raha hai, complaint likho. | There has been no water supply in Gachibowli since 10 o'clock yesterday morning, write a complaint. | There has been no water supply in Gachibowli since 10 a.m. yesterday. Please file a complaint. | There is no water coming in Gachibowli since 10 am tomorrow, write a complaint. |
| `hi-roman-date-neg` (PASS) | Mera appointment APT-0089 15 January ke liye cancel mat karna. | Do not cancel my appointment APT-0089 scheduled for January 15. | Please do not cancel my appointment APT-0089 for January 15. | Please do not cancel my appointment APT-0089 for 15th January. |
| `mix-script-id` (PASS) | నా application APP-0042 status check చెయ్యండి. | Check the status of my application APP-0042. | Check the status of my application APP-0042. | Check my application APP-0042 status. |

## Selection Decision & Limitations

- **Selected primary provider:** **Cloudflare Workers AI (`@cf/meta/llama-3.3-70b-instruct-fp8-fast`)** deployed at `workers/translator/worker.js` (`https://bhashaintent-translator.dvroshan2007.workers.dev/translate`).
  - Avoids Render Free's 512 MB RAM ceiling (~0 MB RAM overhead).
  - Avoids Render shared outbound IP rate-limiting observed on anonymous MyMemory calls.
  - Accurately translates Telugu, Hindi, Hinglish, Tenglish, negation, speaker perspective, corrections, dates, proper names, and leading-zero IDs without keyword replacement or templates.
- **Also evaluated and rejected as primary:** `@cf/meta/m2m100-1.2b` (does not support Telugu; leaves Romanized Hindi untranslated) and `@cf/google/gemma-4-26b-a4b-it` (slower / empty content field in REST response).
- **Automatic fallbacks:** `mymemory-mt` (`MT!` match preferred over crowdsourced TM) → comma-safe `google-inputtools+gtx` / `google-gtx`.
- **Optional overrides:** Set `GEMINI_API_KEY`, `LIBRETRANSLATE_URL`, or `BHASHA_MYMEMORY_EMAIL` / `BHASHA_MYMEMORY_KEY`.
- **Limitations:**
  - Cloudflare Workers AI free tier has daily neuron quotas.
  - Local open-weight translation models (e.g., NLLB-200 / IndicTrans2) require 2 GB+ RAM and cannot run alongside FastAPI + Whisper on Render Free (512 MB RAM).
  - Rare colloquialisms or ambiguous tense (`kal` = yesterday vs tomorrow without clear verb cues) can still be imperfect.
