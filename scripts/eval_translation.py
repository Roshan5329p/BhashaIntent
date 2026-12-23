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
    wai = _run_provider("workers-ai", items)
    mm = _run_provider("mymemory", items)
    gtx = _run_provider("gtx", items)

    lines = [
        "# Translation Provider Evaluation Report",
        "",
        f"Evaluated on {len(items)} unseen Hindi, Telugu, Hinglish, Tenglish, and mixed-script sentences (`data/translation_eval.jsonl`) covering negation, speaker perspective, corrections, double negation, questions, multi-clause sentences, dates, proper names, and leading-zero IDs.",
        "",
        "## Summary",
        "",
        "| Provider | Fidelity Checks Passed | Median Latency | p95 Latency | Render Free 512 MB Compatible? |",
        "|---|---:|---:|---:|---|",
        f"| **Cloudflare Workers AI (`llama-3.3-70b-instruct-fp8-fast`)** | **{wai['passed']}/{wai['total']} ({wai['passed']/wai['total']*100:.1f}%)** | {wai['median_ms']} ms | {wai['p95_ms']} ms | Yes (~0 MB, no shared-IP limit) |",
        f"| MyMemory Neural MT (`MT!` preferred) | {mm['passed']}/{mm['total']} ({mm['passed']/mm['total']*100:.1f}%) | {mm['median_ms']} ms | {mm['p95_ms']} ms | Partial (shared cloud IPs rate-limited) |",
        f"| Google GTX + Comma-Safe Input Tools (fallback) | {gtx['passed']}/{gtx['total']} ({gtx['passed']/gtx['total']*100:.1f}%) | {gtx['median_ms']} ms | {gtx['p95_ms']} ms | Yes (~0 MB) |",
        "",
        "## Side-by-Side Results",
        "",
        "| ID | Input | Workers AI (Llama 3.3 70B) | MyMemory MT (`MT!`) | GTX + Input Tools |",
        "|---|---|---|---|---|",
    ]

    for r_w, r_mm, r_gtx in zip(wai["results"], mm["results"], gtx["results"]):
        w_out = (r_w["output"] or r_w["error"] or "None").replace("|", "\\|")
        mm_out = (r_mm["output"] or r_mm["error"] or "None").replace("|", "\\|")
        gtx_out = (r_gtx["output"] or r_gtx["error"] or "None").replace("|", "\\|")
        src = r_w["text"].replace("|", "\\|")
        w_tag = "PASS" if r_w["passed"] else f"FAIL: {', '.join(r_w['fails'])}"
        lines.append(f"| `{r_w['id']}` ({w_tag}) | {src} | {w_out} | {mm_out} | {gtx_out} |")

    lines.extend([
        "",
        "## Selection Decision & Limitations",
        "",
        "- **Selected primary provider:** **Cloudflare Workers AI (`@cf/meta/llama-3.3-70b-instruct-fp8-fast`)** deployed at `workers/translator/worker.js` (`https://bhashaintent-translator.dvroshan2007.workers.dev/translate`).",
        "  - Avoids Render Free's 512 MB RAM ceiling (~0 MB RAM overhead).",
        "  - Avoids Render shared outbound IP rate-limiting observed on anonymous MyMemory calls.",
        "  - Accurately translates Telugu, Hindi, Hinglish, Tenglish, negation, speaker perspective, corrections, dates, proper names, and leading-zero IDs without keyword replacement or templates.",
        "- **Also evaluated and rejected as primary:** `@cf/meta/m2m100-1.2b` (does not support Telugu; leaves Romanized Hindi untranslated) and `@cf/google/gemma-4-26b-a4b-it` (slower / empty content field in REST response).",
        "- **Automatic fallbacks:** `mymemory-mt` (`MT!` match preferred over crowdsourced TM) → comma-safe `google-inputtools+gtx` / `google-gtx`.",
        "- **Optional overrides:** Set `GEMINI_API_KEY`, `LIBRETRANSLATE_URL`, or `BHASHA_MYMEMORY_EMAIL` / `BHASHA_MYMEMORY_KEY`.",
        "- **Limitations:**",
        "  - Cloudflare Workers AI free tier has daily neuron quotas.",
        "  - Local open-weight translation models (e.g., NLLB-200 / IndicTrans2) require 2 GB+ RAM and cannot run alongside FastAPI + Whisper on Render Free (512 MB RAM).",
        "  - Rare colloquialisms or ambiguous tense (`kal` = yesterday vs tomorrow without clear verb cues) can still be imperfect.",
    ])

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {REPORT_PATH}")
    print(f"Workers AI: {wai['passed']}/{wai['total']} (median={wai['median_ms']}ms, p95={wai['p95_ms']}ms)")
    print(f"MyMemory:   {mm['passed']}/{mm['total']} (median={mm['median_ms']}ms, p95={mm['p95_ms']}ms)")
    print(f"GTX:        {gtx['passed']}/{gtx['total']} (median={gtx['median_ms']}ms, p95={gtx['p95_ms']}ms)")
    for r_w in wai["results"]:
        if not r_w["passed"]:
            print("  WAI FAIL:", r_w["id"], r_w["fails"], "=>", repr(r_w["output"]))


if __name__ == "__main__":
    main()
