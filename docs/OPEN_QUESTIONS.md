# Open Questions & Unverified Items

> **Important:** None of the items below have been verified from an official AICUXORA 2027 PS-02 PDF provided by the team. They must **never** be stated as official organizer rules until confirmed.

## 1. Official PS-02 Problem Statement & Scope
- **Full PS-02 problem text:** minimum required languages, minimum intents, official metrics, and hard constraints are unverified.
- **Discrepancy noted from public web listings (22 Dec 2026):**
  - Public event listings for AICUXORA 2027 PS-02 (*"Low-Resource Indian Language Code-Mixed Speech-to-Intent"*) describe examples such as *Kanglish* (Kannada-English) and *Hinglish* in noisy edge environments (e.g., local transit ticketing kiosks or hyperlocal delivery), and mention fine-tuning Whisper-small/medium or IndicWhisper with LoRA on IndicVoices.
  - Our current implementation targets **Telugu-English (`te-en`) and Hindi-English (`hi-en`)** public-service requests with 9 intents and meaning-safe checks (without neural fine-tuning).
  - **Action required:** Reconcile with the official PS-02 PDF/rulebook as soon as the team has it. Official text takes precedence.

## 2. Judging Rubric & Submission Rules
- **Rubric weights:** Unverified whether weights are `Innovation 30 / Technical 25 / Feasibility & Impact 25 / UX & Presentation 20` or five unweighted criteria (`problem understanding, innovation, technical execution, impact, presentation`). Our docs and deck cover all five.
- **Deck slide limit:** Assumed 10 slides max (common preliminary round cap; unverified).
- **Pitch video rules:** Unverified whether the 3-minute pitch video must be strictly "unedited" / single-take.
- **Sprint & AI-assistance rules:** Unverified policy on pre-written code vs sprint-written code and AI-assisted coding disclosure. (We disclose AI-assisted engineering transparently in `README.md`.)
- **Exact cutoff hour and timezone:** Registration and submission deadline is listed as **25 December 2026**; exact cutoff hour/timezone (assumed IST) is unverified. Team plan targets **24 December 2026**.

## 3. Pending Data & Model Access
- **Hugging Face access:** `bodhan-ai/indic-transcribe-flex` requires accepting model terms and providing `HF_TOKEN` (`hf auth login`).
- **Human audio datasets (`data/dev.jsonl`, `data/test.jsonl`):** Currently `0` human clips recorded; awaiting >= 40 dev clips (2+ speakers) and >= 40–60 test clips (2+ other speakers) with signed consent.
- **Native speaker review:** `data/train_text.jsonl` (810 template records) has `native_reviewed: false` until reviewed by native Hindi and Telugu speakers.
