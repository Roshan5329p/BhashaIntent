# BhashaIntent Annotation Guide

This guide defines how human speech clips (`data/dev.jsonl`, `data/test.jsonl`) and text records are transcribed and labeled against `config/schema.yaml` and `src/schemas.py`.

## 1. Recording Protocol
- Use the goal-based scenario cards in `docs/scenario_cards.md` (`data/scenario_cards.json`).
- **Do not read scripts aloud.** Give the speaker the goal and fictional details and let them speak naturally in `hi-en` or `te-en`.
- Record across varied conditions (`clean`, `noisy_fan`, `noisy_traffic`, `far_mic`, `fast_speech`).
- Obtain explicit consent before publishing any audio (`consent_public: true` only when explicitly granted).

## 2. Transcription Rules
- Transcribe **verbatim**, preserving code-mixing, hesitations, and self-corrections.
- Preserve script as produced or reviewed (Latin Romanized, Devanagari, Telugu, or mixed-script).
- Preserve **leading zeros** in spoken or written IDs (e.g., `"zero zero four five two one"` or `"004521"` -> slot `"004521"` as a string, never an integer).

## 3. Intent Taxonomy (9 Intents)
Label the user's primary requested action from `config/schema.yaml`:
- `CHECK_BILL` — Check current bill amount or due date (`required: [service]`, `optional: [consumer_id]`)
- `PAY_BILL` — Simulated bill payment (`required: [service, consumer_id]`, `needs_confirmation: true`)
- `CHECK_APPLICATION_STATUS` — Track submitted application (`required: [application_id]`)
- `REGISTER_COMPLAINT` — File civic/utility complaint (`required: [complaint_category]`, `optional: [location]`, `needs_confirmation: true`)
- `BOOK_APPOINTMENT` — Book service center appointment (`required: [date]`, `optional: [service]`, `needs_confirmation: true`)
- `CANCEL_APPOINTMENT` — Cancel existing appointment (`required_any_of: [[appointment_id], [date]]`, `optional: [service]`, `needs_confirmation: true`)
- `FIND_OFFICE` — Locate nearest public-service office (`required: [location]`, `optional: [service]`)
- `HELP` — Ask what the assistant can do (`required: []`)
- `UNKNOWN` — Out-of-scope, small talk, or questions mentioning utilities/bills/offices without requesting a supported action (e.g., *"Why is my electricity bill so high?"*, *"Office kitne baje khulta hai?"*).

## 4. Slot Annotation
- `service`: one of `electricity`, `water`, `property_tax`, `gas`.
- `complaint_category`: one of `power_outage`, `water_supply`, `streetlight`, `garbage`, `billing`, `other`.
- `consumer_id`: 4–12 digit string preserving leading zeros (e.g., `"004521"`).
- `application_id`: 4–16 char alphanumeric/hyphen string preserving leading zeros (e.g., `"APP-0042"`).
- `appointment_id`: 3–16 char alphanumeric/hyphen string preserving leading zeros (e.g., `"APT-009"`).
- `date`: ISO `YYYY-MM-DD` resolved against `reference_date` (`"2026-12-23"`) in `Asia/Kolkata`.
  - Note: `"kal"` / `"कल"` without disambiguating context is **ambiguous** (yesterday vs. tomorrow) -> `expected_status: "clarify"`.
- `location`: 2–80 char locality, area, ward, or city name.

## 5. Negation vs. Fault Descriptions
- **Action negation (`negated_actions`)**: Speaker explicitly forbids an action, e.g., *"Bill pay mat karna, sirf amount check karo"* -> `intent: "CHECK_BILL"`, `negated_actions: ["PAY_BILL"]`.
- **Fault descriptions (NOT negation)**: Words like `"nahi"`, `"ledu"`, `"ravatledu"`, `"not working"` describing a civic problem (e.g., *"bijli nahi aa rahi"*, *"neellu ravatledu"*) are **not** action negations; annotate `negated_actions: []` and `intent: "REGISTER_COMPLAINT"`.

## 6. `expected_status` Invariants
- `"ready"`: Non-destructive intent with all required slots present and unambiguous.
- `"confirm"`: State-changing intent (`PAY_BILL`, `REGISTER_COMPLAINT`, `BOOK_APPOINTMENT`, `CANCEL_APPOINTMENT`) with all required slots present.
- `"clarify"`: Missing required slot, ambiguous date (`"kal"`), slot conflict, or multiple/negated intent ambiguity.
- `"unknown"`: `intent == "UNKNOWN"`.
