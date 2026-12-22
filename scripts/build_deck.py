"""Generate the 10-slide BhashaIntent architecture & pitch deck (docs/deck.pdf)."""

from __future__ import annotations

from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape
from reportlab.pdfgen import canvas

PAGE_W, PAGE_H = 960, 540  # 16:9 widescreen points

BG = colors.HexColor("#0B1026")
SURFACE = colors.HexColor("#141B3C")
BORDER = colors.HexColor("#27326B")
TEXT = colors.HexColor("#EEF1FF")
MUTED = colors.HexColor("#A9B1D6")
TEAL = colors.HexColor("#2DD4BF")
AMBER = colors.HexColor("#F5B14C")
SUCCESS = colors.HexColor("#5EE6A8")
ERROR = colors.HexColor("#FF7A70")

SLIDES = [
    {
        "num": "01 / 10",
        "tag": "AICUXORA 2027 · PS-02",
        "title": "BhashaIntent",
        "subtitle": "Meaning-Safe Voice Interface for Telugu-English & Hindi-English Public Services",
        "bullets": [
            "Problem Statement: PS-02 — Low-Resource Indian Language Code-Mixed Speech-to-Intent",
            "Target Languages: Hindi-English (hi-en) and Telugu-English (te-en)",
            "Core Claim: We measure whether meaning-safe checks reduce incorrect acceptance in code-mixed service speech, and at what coverage.",
            "Team: BhashaIntent Team (Fictional/Simulated Public-Service Prototype)",
        ],
        "note": "All services, accounts, offices, and receipts are fictional and simulated.",
    },
    {
        "num": "02 / 10",
        "tag": "USER PROBLEM",
        "title": "Why Standard Voice Bots Fail Citizens",
        "bullets": [
            "Rigid English-only forms exclude millions who naturally code-mix Hindi/Telugu + English.",
            "Dropped or misunderstood negation turns 'bill pay mat karna, sirf check karo' into an unintended payment.",
            "Leading-zero IDs (e.g., '004521') get mangled when parsed as integers.",
            "Silent guessing on missing or conflicting slots causes silent errors instead of focused clarification.",
        ],
        "note": "Goal: Return structured intent + slots, or ask one focused question when evidence is insufficient.",
    },
    {
        "num": "03 / 10",
        "tag": "CODE-MIXING CHALLENGES",
        "title": "3-Script Reality & Linguistic Edge Cases",
        "bullets": [
            "Mixed script output: Indic words in Devanagari/Telugu, English words & digits in Latin (or phonetic native script).",
            "Negation vs. Fault Description: 'bijli nahi aa rahi' / 'current ledu' is a power_outage fault, NOT action negation.",
            "Self-Correction vs. Conflict: 'Monday... sorry Tuesday' resolves to Tuesday; 'Monday Tuesday' must clarify.",
            "Ambiguous 'kal' & Weekdays: 'kal' means tomorrow only in future-facing requests; same-weekday asks for confirmation.",
        ],
        "note": "Downstream normalization & slot extraction support Latin, Devanagari, and Telugu scripts uniformly.",
    },
    {
        "num": "04 / 10",
        "tag": "SYSTEM ARCHITECTURE",
        "title": "End-to-End Local-First Pipeline",
        "bullets": [
            "1. Audio Gate (src/audio.py): FFmpeg -> 16 kHz mono WAV, 0.4–20s & 5 MB limits, pre-ASR frame-RMS VAD.",
            "2. ASR Adapter (src/asr/): Indic-Transcribe-Flex (primary, gated) or faster-whisper small INT8 (CPU fallback).",
            "3. 3-Script Normalizer (src/normalize.py): NFC, ASCII lowercase, script digits, spoken number words with offsets.",
            "4. NLU & 9-Step Policy (src/intent.py, src/slots.py, src/policy.py): TF-IDF + LR + clause negation + confirmation gate.",
        ],
        "note": "Single FastAPI + Uvicorn service serving static HTML/CSS/ES-module UI; zero external build step.",
    },
    {
        "num": "05 / 10",
        "tag": "DATA & ANNOTATION",
        "title": "Data Strategy & Strict Split Hygiene",
        "bullets": [
            "Train (text-only): 810 template utterances (45/intent x 9 intents x 2 language pairs) across Romanized, mixed, and native scripts.",
            "Dev & Test (human audio): Scenario-card protocol (scripts/scenario_cards.py, 26 natural cards, >=30% clarify/unknown).",
            "Strict rule: Synthetic text is NEVER used for speech evaluation; dev/test human audio remains separate by speaker.",
            "Annotation guide (data/annotation_guide.md): Covers leading-zero strings, negation, self-correction, and expected status.",
        ],
        "note": "Current human audio dev/test splits: pending speaker recordings (0 fabricated metrics).",
    },
    {
        "num": "06 / 10",
        "tag": "MODELS & VALIDATION",
        "title": "Models, Thresholds & Two-Witness Check",
        "bullets": [
            "ASR Primary: bodhan-ai/indic-transcribe-flex (1.2B, Indic Open Model License v1.0) — adapter ready, awaiting HF token.",
            "ASR CPU Fallback: faster-whisper small (INT8, MIT) — downloaded and verified locally.",
            "Intent Classifier: char_wb (2–5) TF-IDF + balanced LogisticRegression (5-fold synthetic text CV macro-F1: 0.976).",
            "P1 Innovation (Flex only): Two-witness digit check compares mixed-mode digits vs. native-mode spoken number words.",
        ],
        "note": "Scores are uncalibrated model outputs and are never displayed as 'confidence %' in the UI.",
    },
    {
        "num": "07 / 10",
        "tag": "MEASURED COMPARISON",
        "title": "Verification & Evaluation Status (Honest Counts)",
        "bullets": [
            "Automated Test Suite (pytest): 21 passed, 1 skipped (consented human audio fixture absent) — 0 failures.",
            "System A (always-accept) vs. B (meaning-safe) vs. C (gold transcript + B): Harness ready (evaluate.py); speech metrics pending human audio.",
            "Browser UI Verification: 0 console errors; verified at 1280x800 desktop & 390x844 mobile with zero overflow.",
            "Measured CPU Runtime (Whisper small INT8): Recorded in README.md from live psutil probe.",
        ],
        "note": "Every unmeasured speech metric is marked 'pending' per non-negotiable honesty rules.",
    },
    {
        "num": "08 / 10",
        "tag": "LIVE DEMO",
        "title": "Voice-First Meaning Strip & Safe Confirmation",
        "bullets": [
            "Meaning Strip: Highlights actions (teal), slots (amber), and negated actions (strikethrough + 'not requested').",
            "Editable Slot Chips: Users can inspect and fix extracted values (including leading-zero IDs) before execution.",
            "Consequential Gate: PAY_BILL, REGISTER_COMPLAINT, BOOK/CANCEL_APPOINTMENT require explicit confirmation.",
            "Server Revalidation: /api/simulate rejects unconfirmed consequential requests with HTTP 400.",
        ],
        "note": "Demo order: hi-en payment -> te-en bill check -> negation -> missing slot -> fault/noisy clip.",
    },
    {
        "num": "09 / 10",
        "tag": "COST & LIMITATIONS",
        "title": "Compute Footprint & Honest Limitations",
        "bullets": [
            "Runs locally on CPU (faster-whisper small INT8) with zero paid APIs or cloud dependencies.",
            "Critical Limitation: If ASR drops a negation word completely, downstream rules cannot recover it.",
            "Mitigation: Mandatory explicit confirmation + digit-by-digit ID readback for all consequential actions.",
            "Indic-Transcribe-Flex (~1.2B) requires HF access approval and GPU/higher RAM for low-latency inference.",
        ],
        "note": "Audio is processed ephemerally in temp files and deleted immediately after each request.",
    },
    {
        "num": "10 / 10",
        "tag": "IMPACT & NEXT STEPS",
        "title": "Deployment Hypothesis & Roadmap",
        "bullets": [
            "Hypothesis: Kiosk or municipal helpline voice front-ends could reduce form friction (requires real user testing).",
            "Immediate Next (22–24 Dec): Collect 40+ dev & 60+ test human clips from >=4 speakers; run bake-off & threshold tuning.",
            "If HF token granted: Benchmark Indic-Transcribe-Flex + Two-Witness Digit Check vs. Whisper small on human clips.",
            "Submission Ready: Public repo, README, attribution, open questions, 10-slide deck, and 3-minute pitch script.",
        ],
        "note": "BhashaIntent — Built for AICUXORA 2027 (PS-02).",
    },
]


def draw_slide(c: canvas.Canvas, slide: dict) -> None:
    # Background
    c.setFillColor(BG)
    c.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)

    # Top accent bar
    c.setFillColor(TEAL)
    c.rect(0, PAGE_H - 6, PAGE_W, 6, stroke=0, fill=1)

    # Header tag & slide number
    c.setFillColor(AMBER)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(48, PAGE_H - 42, slide["tag"])

    c.setFillColor(MUTED)
    c.setFont("Helvetica", 11)
    c.drawRightString(PAGE_W - 48, PAGE_H - 42, slide["num"])

    # Title & Subtitle
    c.setFillColor(TEXT)
    c.setFont("Helvetica-Bold", 28)
    c.drawString(48, PAGE_H - 84, slide["title"])

    subtitle = slide.get("subtitle", "")
    if subtitle:
        c.setFillColor(TEAL)
        c.setFont("Helvetica", 14)
        c.drawString(48, PAGE_H - 110, subtitle)

    # Main content card
    card_x, card_y, card_w, card_h = 48, 86, PAGE_W - 96, PAGE_H - 220
    c.setFillColor(SURFACE)
    c.setStrokeColor(BORDER)
    c.setLineWidth(1.2)
    c.roundRect(card_x, card_y, card_w, card_h, 12, stroke=1, fill=1)

    # Bullets
    y = card_y + card_h - 42
    for bullet in slide["bullets"]:
        c.setFillColor(TEAL)
        c.circle(card_x + 24, y + 4, 4, stroke=0, fill=1)

        c.setFillColor(TEXT)
        c.setFont("Helvetica", 14)
        # Wrap long lines cleanly
        words = bullet.split()
        lines: list[str] = []
        cur = ""
        for w in words:
            test = (cur + " " + w).strip()
            if len(test) <= 84:
                cur = test
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)

        for idx, line in enumerate(lines):
            c.drawString(card_x + 40, y - idx * 20, line)
        y -= max(54, len(lines) * 20 + 22)

    # Footer note
    c.setFillColor(MUTED)
    c.setFont("Helvetica-Oblique", 11)
    c.drawString(48, 42, slide["note"])
    c.drawRightString(PAGE_W - 48, 42, "BhashaIntent · AICUXORA 2027 PS-02")


def main() -> None:
    out = Path("docs/deck.pdf")
    out.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(out), pagesize=(PAGE_W, PAGE_H))
    c.setTitle("BhashaIntent — AICUXORA 2027 PS-02")
    for slide in SLIDES:
        draw_slide(c, slide)
        c.showPage()
    c.save()
    print(f"Generated {out} with {len(SLIDES)} slides.")


if __name__ == "__main__":
    main()
