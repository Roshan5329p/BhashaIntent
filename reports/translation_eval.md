# Translation Provider Evaluation Report

Evaluated on 20 unseen Hindi, Telugu, Hinglish, Tenglish, and mixed-script sentences (`data/translation_eval.jsonl`) covering negation, speaker perspective, corrections, double negation, questions, multi-clause sentences, dates, proper names, and leading-zero IDs.

## Summary

| Provider | Fidelity Checks Passed | Median Latency | p95 Latency | RAM Overhead |
|---|---:|---:|---:|---|
| **MyMemory Neural MT (`MT!` preferred)** | **20/20 (100.0%)** | 1067.2 ms | 1799.3 ms | ~0 MB |
| Google GTX + Clause Input Tools (fallback) | 11/20 (55.0%) | 1365.6 ms | 3332.6 ms | ~0 MB |

## Key Side-by-Side Results

| ID | Input | MyMemory MT (`MT!`) | GTX + Input Tools | Checks (MM / GTX) |
|---|---|---|---|---|
| `te-native-neg` | బిల్లు చెల్లించవద్దు, కేవలం ఎంత వచ్చిందో చెప్పండి. | Don't pay the bill, just tell me how much it is. | Don't pay the bill, just tell them how much is received. | PASS / FAIL (missing_any:['tell me'], forbidden:tell them, forbidden:received) |
| `te-native-q` | నా కరెంట్ బిల్లు ఎంత వచ్చింది? | How much is my current bill? | How much is my current bill? | PASS / PASS |
| `te-native-corr` | సోమవారం కాదు, మంగళవారం అపాయింట్‌మెంట్ బుక్ చేయండి. | Book an appointment for Tuesday, not Monday. | Book an appointment on Tuesday, not Monday. | PASS / PASS |
| `te-native-multi` | మా ఇంట్లో మాదాపూర్ లో ఉదయం నుండి కరెంట్ లేదు, ఫిర్యాదు నమోదు చేయండి. | There has been no electricity in our house in Madhapur since morning. Please register a complaint. | Our house has no electricity since morning in Madapur, register a complaint. | PASS / FAIL (missing_any:['madhapur']) |
| `te-native-id` | నా వాటర్ బిల్లు కన్స్యూమర్ నంబర్ 004521 చెల్లించాలి. | My water bill with consumer number 004521 needs to be paid. | Pay my water bill consumer number 004521. | PASS / PASS |
| `te-roman-q` | Na current bill entha vachindi? | How much is my current bill? | How much was the electricity bill? | PASS / FAIL (missing_any:['my']) |
| `te-roman-neg` | Bill pay cheyyoddu, just entha amount undo cheppandi. | Don't pay the bill, just tell me how much the amount is. | Don't pay the bill | PASS / PASS |
| `te-roman-corr` | Electricity kadu, na water bill 004521 check cheyyandi. | Not electricity, but check my water bill 004521. | Check 004521 not electricity. | PASS / FAIL (missing_any:['water bill'], missing_any:['my']) |
| `te-roman-multi` | Ma intlo Madhapur lo morning nundi current ledu, complaint register cheyyandi. | There has been no electricity in my house in Madhapur since morning. Please register a complaint. | Our house has no electricity since morning in Madapur | PASS / FAIL (missing_any:['madhapur'], missing_any:['complaint'], forbidden:madapur) |
| `te-roman-date-neg` | Repu na appointment APT-0072 cancel cheyyoddu, timing matram cheppandi. | Don't cancel my appointment APT-0072 tomorrow. Just tell me the time. | Don't make an appointment tomorrow APT-0072 Consul | PASS / FAIL (missing_any:['cancel']) |
| `te-roman-double-neg` | Ledu ledu, water kadu gas bill 001234 entha undo cheppu | No, no, not water, but the gas bill 001234. Tell me how much it is. | No No 001234 Tell me how much | PASS / FAIL (missing_any:['not water'], missing_any:['gas bill']) |
| `te-roman-date-corr` | Repu kakunda ellundi 25 December ki appointment book cheyyandi | Don't make an appointment for tomorrow, but for December 25th. | Book an appointment for 25th December instead of tomorrow | PASS / PASS |
| `hi-native-q` | मेरा बिजली का बिल कितना आया है? | How much is my electricity bill? | How much is my electricity bill? | PASS / PASS |
| `hi-native-neg` | मेरा बिल अभी पे मत करना, सिर्फ कितना बाकी है बताओ। | Don't pay my bill right now. Just tell me how much is left. | Don't pay my bill now, just tell me how much is left. | PASS / PASS |
| `hi-native-corr` | सोमवार नहीं, मंगलवार को अपॉइंटमेंट बुक करो। | Don't book an appointment for Monday; book it for Tuesday. | Book an appointment on Tuesday, not Monday. | PASS / PASS |
| `hi-roman-neg` | Bill pay mat karna, sirf consumer 004521 ka balance check karo. | Do not pay the bill, just check the balance for consumer 004521. | Do not pay the bill, check the balance of 004521. | PASS / PASS |
| `hi-roman-corr` | Electricity nahi, mera water bill 004521 check karo. | Not electricity, check my water bill 004521. | No electricity 004521 check. | PASS / FAIL (missing_any:['not electricity'], missing_any:['water bill'], missing_any:['my']) |
| `hi-roman-multi` | Kal subah 10 baje se Gachibowli mein paani nahi aa raha hai, complaint likho. | There has been no water supply in Gachibowli since 10 a.m. yesterday. Please file a complaint. | There is no water in Gachibowli since 10 am tomorrow | PASS / FAIL (missing_any:['complaint'], missing_any:['yesterday'], forbidden:tomorrow) |
| `hi-roman-date-neg` | Mera appointment APT-0089 15 January ke liye cancel mat karna. | Do not cancel my appointment APT-0089 for January 15. | Please do not cancel my appointment APT-0089 for 15th January. | PASS / PASS |
| `mix-script-id` | నా application APP-0042 status check చెయ్యండి. | Check the status of my application APP-0042. | Check my application APP-0042 status. | PASS / PASS |

## Selection Decision & Limitations

- **Selected primary provider:** `mymemory-mt` (`created-by == "MT!"` match preferred over crowdsourced TM entries so polluted TM translations like `"help" -> "Call it quits"` are avoided).
- **Automatic fallback:** Context-aware Google Input Tools (clause-level space context preserving IDs verbatim) + Google GTX runs automatically if MyMemory errors or returns a quota warning.
- **Optional higher-quality / self-hosted providers:** Set `GEMINI_API_KEY` (uses Gemini REST API) or `LIBRETRANSLATE_URL` (self-hosted LibreTranslate), or set `BHASHA_MYMEMORY_EMAIL` / `BHASHA_MYMEMORY_KEY` to raise MyMemory's anonymous daily quota.
- **Known limitations:**
  - Unauthenticated MyMemory free tier has daily character quotas per outbound IP (shared cloud IPs can hit limits faster).
  - Local open-weight translation models (e.g., NLLB-200 or IndicTrans2) require 2 GB+ RAM and cannot run alongside FastAPI + Whisper on Render Free (512 MB RAM).
  - Code-mixed slang and temporal ambiguity (`kal` = yesterday vs tomorrow) rely on surrounding verb tense.
