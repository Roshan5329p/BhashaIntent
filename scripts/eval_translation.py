"""Benchmark translation providers on data/translation_eval.jsonl and write reports/translation_eval.md."""

from __future__ import annotations

import json
import os
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.translate import translate_to_english

EVAL_PATH = ROOT / "data" / "translation_eval.jsonl"
REPORT_PATH = ROOT / "reports" / "translation_eval.md"


def _check_item(item: dict, output: str | None) -> tuple[bool, list[str]]:
    if not output:
        return False, ["empty_output"]
    low = output.lower()
    fails: list[str] = []
    for group in item.get("must_contain_any", []):
        if not any(term.lower() in low for term in group):
            fails.append(f"missing_any:{group}")
    for bad in item.get("must_not_contain", []):
        if bad.lower() in low:
            fails.append(f"forbidden:{bad}")
    for req_id in item.get("preserve_ids", []):
        if req_id not in output:
            fails.append(f"id_lost:{req_id}")
    return (len(fails) == 0), fails


def _run_provider(provider: str, items: list[dict]) -> dict:
    old = os.environ.get("BHASHA_TRANSLATE_PROVIDER")
    os.environ["BHASHA_TRANSLATE_PROVIDER"] = provider
    results = []
    latencies = []
    passed = 0
    try:
        for item in items:
            res = translate_to_english(item["text"], item["language_pair"])
            ok, fails = _check_item(item, res.english_translation)
            if ok:
                passed += 1
            latencies.append(res.latency_ms)
            results.append(
                {
                    "id": item["id"],
                    "lp": item["language_pair"],
                    "category": item["category"],
                    "text": item["text"],
                    "reference": item["reference"],
                    "output": res.english_translation,
                    "provider_used": res.translation_provider,
                    "error": res.translation_error,
                    "latency_ms": res.latency_ms,
                    "passed": ok,
                    "fails": fails,
                }
            )
    finally:
        if old is None:
            os.environ.pop("BHASHA_TRANSLATE_PROVIDER", None)
        else:
            os.environ["BHASHA_TRANSLATE_PROVIDER"] = old

    return {
        "provider": provider,
        "passed": passed,
        "total": len(items),
        "median_ms": round(statistics.median(latencies), 1) if latencies else 0.0,
        "p95_ms": round(sorted(latencies)[int(0.95 * (len(latencies) - 1))], 1) if latencies else 0.0,
        "results": results,
    }


def main() -> None:
    items = [
        json.loads(line)
        for line in EVAL_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    mm = _run_provider("mymemory", items)
    gtx = _run_provider("gtx", items)

    lines = [
        "# Translation Provider Evaluation Report",
        "",
        f"Evaluated on {len(items)} unseen Hindi, Telugu, Hinglish, Tenglish, and mixed-script sentences (`data/translation_eval.jsonl`) covering negation, speaker perspective, corrections, double negation, questions, multi-clause sentences, dates, proper names, and leading-zero IDs.",
        "",
        "## Summary",
        "",
        "| Provider | Fidelity Checks Passed | Median Latency | p95 Latency | RAM Overhead |",
        "|---|---:|---:|---:|---|",
        f"| **MyMemory Neural MT (`MT!` preferred)** | **{mm['passed']}/{mm['total']} ({mm['passed']/mm['total']*100:.1f}%)** | {mm['median_ms']} ms | {mm['p95_ms']} ms | ~0 MB |",
        f"| Google GTX + Clause Input Tools (fallback) | {gtx['passed']}/{gtx['total']} ({gtx['passed']/gtx['total']*100:.1f}%) | {gtx['median_ms']} ms | {gtx['p95_ms']} ms | ~0 MB |",
        "",
        "## Key Side-by-Side Results",
        "",
        "| ID | Input | MyMemory MT (`MT!`) | GTX + Input Tools | Checks (MM / GTX) |",
        "|---|---|---|---|---|",
    ]

    for r_mm, r_gtx in zip(mm["results"], gtx["results"]):
        mm_mark = "PASS" if r_mm["passed"] else f"FAIL ({', '.join(r_mm['fails'])})"
        gtx_mark = "PASS" if r_gtx["passed"] else f"FAIL ({', '.join(r_gtx['fails'])})"
        mm_out = (r_mm["output"] or r_mm["error"] or "None").replace("|", "\\|")
        gtx_out = (r_gtx["output"] or r_gtx["error"] or "None").replace("|", "\\|")
        src = r_mm["text"].replace("|", "\\|")
        lines.append(f"| `{r_mm['id']}` | {src} | {mm_out} | {gtx_out} | {mm_mark} / {gtx_mark} |")

    lines.extend([
        "",
        "## Selection Decision & Limitations",
        "",
        "- **Selected primary provider:** `mymemory-mt` (`created-by == \"MT!\"` match preferred over crowdsourced TM entries so polluted TM translations like `\"help\" -> \"Call it quits\"` are avoided).",
        "- **Automatic fallback:** Context-aware Google Input Tools (clause-level space context preserving IDs verbatim) + Google GTX runs automatically if MyMemory errors or returns a quota warning.",
        "- **Optional higher-quality / self-hosted providers:** Set `GEMINI_API_KEY` (uses Gemini REST API) or `LIBRETRANSLATE_URL` (self-hosted LibreTranslate), or set `BHASHA_MYMEMORY_EMAIL` / `BHASHA_MYMEMORY_KEY` to raise MyMemory's anonymous daily quota.",
        "- **Known limitations:**",
        "  - Unauthenticated MyMemory free tier has daily character quotas per outbound IP (shared cloud IPs can hit limits faster).",
        "  - Local open-weight translation models (e.g., NLLB-200 or IndicTrans2) require 2 GB+ RAM and cannot run alongside FastAPI + Whisper on Render Free (512 MB RAM).",
        "  - Code-mixed slang and temporal ambiguity (`kal` = yesterday vs tomorrow) rely on surrounding verb tense.",
    ])

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {REPORT_PATH}")
    print(f"MyMemory: {mm['passed']}/{mm['total']} (median={mm['median_ms']}ms, p95={mm['p95_ms']}ms)")
    print(f"GTX:      {gtx['passed']}/{gtx['total']} (median={gtx['median_ms']}ms, p95={gtx['p95_ms']}ms)")
    for r_mm in mm["results"]:
        if not r_mm["passed"]:
            print("  MM FAIL:", r_mm["id"], r_mm["fails"], "=>", repr(r_mm["output"]))


if __name__ == "__main__":
    main()
