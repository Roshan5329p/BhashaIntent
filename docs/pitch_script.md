# BhashaIntent — 3-Minute Pitch Script

**Total target runtime:** `03:00` (single-take human delivery; label any prerecorded fallback clips clearly if used).

---

### [0:00 – 0:30] The Problem
- **Speaker:** "Public-service portals and helplines force citizens to navigate rigid English forms—even though millions of Indians naturally speak in code-mixed Hindi-English or Telugu-English."
- "Standard voice bots fail in three dangerous ways: they drop or misread negation—turning *'bill pay mat karna, sirf check karo'* into an unintended payment; they mangle leading-zero consumer IDs like `004521`; and they guess when details are missing instead of asking."
- "BhashaIntent is a voice-to-action interface for Telugu-English and Hindi-English public-service requests that returns structured intents and slots—or asks one focused clarification question when evidence is insufficient."

### [0:30 – 1:10] Architecture & Meaning-Safe Checks
- **Speaker:** "Our pipeline runs locally in four stages: server-side FFmpeg normalization and pre-ASR silence detection, code-mixed ASR via `Indic-Transcribe-Flex` (or `faster-whisper` small on CPU fallback), 3-script normalization across Latin, Devanagari, and Telugu, and a 9-step meaning-safe decision policy."
- "Our core research question is: **we measure whether meaning-safe checks reduce incorrect acceptance in code-mixed service speech, and at what coverage.**"
- "Three key safeguards: (1) clause-level action negation vs. fault-description masking—so *'bijli nahi aa rahi'* logs a power outage instead of cancelling the complaint; (2) self-correction resolution—*'Monday... sorry Tuesday'* resolves to Tuesday; and (3) for consequential actions like payments, mandatory confirmation with digit-by-digit ID readback—plus an optional P1 two-witness digit check comparing Flex mixed vs. native modes."

### [1:10 – 2:10] Live Demo (5-Step Order)
- **Speaker:** *(Run live or clearly labeled recorded clips in this exact order; show actual outputs)*
  1. **Hindi-English:** *"Water bill pay karna hai, consumer number zero zero four five two one"* → Show Meaning Strip, `PAY_BILL`, `consumer_id: "004521"` (leading zeros preserved), digit-by-digit readback, and **Confirm (Simulated)** → `SIMULATED` receipt.
  2. **Telugu-English:** *"Na electricity bill amount check cheyyi, consumer number 4521"* → Show `CHECK_BILL`, `ready`.
  3. **Negation:** *"Bill pay mat karna, sirf amount check karo"* → Point to Meaning Strip: `"Bill pay"` struck through with `"not requested"`, `CHECK_BILL`, clarifying missing `service`.
  4. **Missing detail:** *"Appointment book cheyyi"* → Focused Telugu-English clarification asking for the date, plus one-turn reply.
  5. **Noisy / fault clip:** *"Ghar mein bijli nahi aa rahi, complaint register karo"* (or real noisy dev clip) → `REGISTER_COMPLAINT` (`power_outage`), `confirm`.

### [2:10 – 2:40] Measured Results (Honest Counts)
- **Speaker:** "On our automated test suite, **21/21** core contract, normalization, date, negation, and API error-path tests pass (with the consented human audio test skipped until recordings are added)."
- "On our 810-utterance 3-script synthetic training set, 5-fold CV macro-F1 is `0.976` (`eval_scope: synthetic_text_cv_only`)."
- *(Update live before recording once human clips are collected:)* "On our frozen human speech test set (`n = [pending]`), System A vs. System B vs. System C measured results are: [insert exact `numerator/denominator` counts for Incorrect Acceptance Rate, Coverage, and Accepted Accuracy, plus median CPU latency]."

### [2:40 – 3:00] Impact, Limitations & Next Steps
- **Speaker:** "If deployed in municipal kiosks or helplines—a hypothesis that still requires real user testing—meaning-safe clarification prevents costly wrong actions while keeping all processing ephemeral."
- "Key limitation: if ASR drops a negation word completely, rules cannot recover it—which is why consequential actions always require explicit confirmation."
- "Thank you."
