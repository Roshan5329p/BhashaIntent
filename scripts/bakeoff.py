"""ASR backend bakeoff evaluation on human dev audio clips."""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
from pathlib import Path
from typing import Any

import psutil

# Ensure project root is on sys.path when invoked as `python scripts/bakeoff.py`
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.asr import ASRError, create_asr_adapter
from src.audio import AudioProcessingError, decode_and_validate_audio

_NEGATION_TOKENS = {
    "not",
    "no",
    "never",
    "dont",
    "don't",
    "nahi",
    "nahin",
    "mat",
    "na",
    "नहीं",
    "मत",
    "ना",
    "వద్దు",
    "కాదు",
    "లేదు",
}

_ACTION_TOKENS = {
    "pay",
    "check",
    "book",
    "reschedule",
    "cancel",
    "download",
    "status",
    "complaint",
    "bhugtan",
    "bharna",
    "check",
    "radd",
    "रद्द",
    "भुगतान",
    "రద్దు",
    "చెల్లించండి",
}

_SERVICE_DATE_TOKENS = {
    "electricity",
    "water",
    "gas",
    "property",
    "tax",
    "passport",
    "ration",
    "aadhaar",
    "bijli",
    "paani",
    "pani",
    "बिजली",
    "पानी",
    "కరెంట్",
    "నీరు",
    "today",
    "tomorrow",
    "aaj",
    "kal",
    "आज",
    "कल",
    "రేపు",
    "ఈరోజు",
}


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[\w\u0900-\u097F\u0C00-\u0C7F]+", text.lower())


def _extract_digits(text: str) -> list[str]:
    return re.findall(r"\d+", text)


def _preserved_subset(ref_tokens: set[str], hyp_tokens: set[str]) -> bool | None:
    if not ref_tokens:
        return None
    return ref_tokens.issubset(hyp_tokens)


def _evaluate_sample(ref_text: str, hyp_text: str) -> dict[str, bool | None]:
    ref_toks = set(_tokenize(ref_text))
    hyp_toks = set(_tokenize(hyp_text))

    ref_digits = _extract_digits(ref_text)
    hyp_digits = _extract_digits(hyp_text)
    digits_ok: bool | None = None
    if ref_digits:
        digits_ok = all(d in hyp_digits for d in ref_digits)

    action_ok = _preserved_subset(ref_toks & _ACTION_TOKENS, hyp_toks)
    negation_ok = _preserved_subset(ref_toks & _NEGATION_TOKENS, hyp_toks)
    service_date_ok = _preserved_subset(ref_toks & _SERVICE_DATE_TOKENS, hyp_toks)

    return {
        "digits": digits_ok,
        "action": action_ok,
        "negation": negation_ok,
        "service_date": service_date_ok,
    }


def _rate(flags: list[bool | None]) -> str:
    valid = [f for f in flags if f is not None]
    if not valid:
        return "n/a"
    pct = (sum(1 for f in valid if f) / len(valid)) * 100.0
    return f"{pct:.1f}% ({sum(1 for f in valid if f)}/{len(valid)})"


def _load_audio_records(manifest_path: Path) -> list[dict[str, Any]]:
    if not manifest_path.is_file():
        return []
    records: list[dict[str, Any]] = []
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        audio_rel = rec.get("audio")
        if audio_rel and Path(audio_rel).is_file():
            records.append(rec)
    return records


def _write_pending_report(out_path: Path, manifest_path: Path, backends: list[str]) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    content = (
        "# ASR Bakeoff Report\n\n"
        "Status: pending (0 human dev clips available)\n\n"
        f"- Manifest checked: `{manifest_path}`\n"
        f"- Backends configured: {', '.join(f'`{b}`' for b in backends)}\n"
        "- No metrics were generated because zero existing audio clips were found.\n"
    )
    out_path.write_text(content, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run ASR backend bakeoff on dev audio clips.")
    parser.add_argument(
        "--manifest",
        default="data/dev.jsonl",
        help="Path to JSONL manifest containing audio paths and reference transcripts.",
    )
    parser.add_argument(
        "--backends",
        default="whisper,flex",
        help="Comma-separated ASR backends to evaluate.",
    )
    parser.add_argument(
        "--out",
        default="reports/asr_bakeoff.md",
        help="Output markdown report path.",
    )
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    out_path = Path(args.out)
    backends = [b.strip() for b in args.backends.split(",") if b.strip()]

    records = _load_audio_records(manifest_path)
    if not records:
        _write_pending_report(out_path, manifest_path, backends)
        print(f"Status: pending (0 human dev clips available). Wrote {out_path}.")
        return 0

    proc = psutil.Process(os.getpid())
    lines = [
        "# ASR Bakeoff Report\n",
        f"Status: completed ({len(records)} audio clips evaluated)\n",
        f"- Manifest: `{manifest_path}`\n",
        "",
        "| Backend | Model | Ready | Evaluated | Median Latency (ms) | Peak RSS (MB) | Action Words | Negation | Exact Digits | Service/Date |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]

    for backend in backends:
        try:
            adapter = create_asr_adapter(backend)
        except Exception as exc:
            lines.append(f"| `{backend}` | unknown | False | 0 | n/a | n/a | n/a | n/a | n/a | Error: {exc} |")
            continue

        if not adapter.is_ready():
            lines.append(
                f"| `{backend}` | `{adapter.model_label()}` | False | 0 | n/a | n/a | n/a | n/a | n/a | MODEL_MISSING |"
            )
            continue

        latencies: list[float] = []
        action_flags: list[bool | None] = []
        neg_flags: list[bool | None] = []
        digit_flags: list[bool | None] = []
        sd_flags: list[bool | None] = []
        peak_rss_mb = proc.memory_info().rss / (1024 * 1024)
        evaluated = 0

        for rec in records:
            audio_bytes = Path(rec["audio"]).read_bytes()
            decoded = None
            try:
                decoded = decode_and_validate_audio(audio_bytes, filename=rec["audio"])
                res = adapter.transcribe(
                    decoded.wav_path,
                    language_pair=rec.get("language_pair", "hi-en"),
                    mode="mixed",
                )
                evaluated += 1
                latencies.append(res.latency_ms)
                rss_mb = proc.memory_info().rss / (1024 * 1024)
                if rss_mb > peak_rss_mb:
                    peak_rss_mb = rss_mb
                scores = _evaluate_sample(rec.get("transcript", ""), res.text)
                action_flags.append(scores["action"])
                neg_flags.append(scores["negation"])
                digit_flags.append(scores["digits"])
                sd_flags.append(scores["service_date"])
            except (AudioProcessingError, ASRError):
                continue
            finally:
                if decoded is not None:
                    decoded.cleanup()

        med_lat = f"{statistics.median(latencies):.1f}" if latencies else "n/a"
        lines.append(
            f"| `{backend}` | `{adapter.model_label()}` | True | {evaluated}/{len(records)} | "
            f"{med_lat} | {peak_rss_mb:.1f} | {_rate(action_flags)} | {_rate(neg_flags)} | "
            f"{_rate(digit_flags)} | {_rate(sd_flags)} |"
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Bakeoff complete. Report written to {out_path}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
