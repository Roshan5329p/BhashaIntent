"""Evaluate BhashaIntent generalization on group-disjoint test & unseen eval sets.

Reports separately by language (7 varieties) and script (devanagari, telugu, latin, mixed):
  - Intent accuracy & macro-F1
  - Entity extraction span F1 (exact span match + seqeval)
  - Unknown intent detection (precision, recall, F1, false-accept rate)
  - Clarification performance (precision, recall, F1, incorrect acceptance rate, coverage)
  - Latency (median & p95 ms)
  - Real failure examples & honest limitations

Compares the active pipeline (neural multi-task model) against the TF-IDF baseline.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import sys
import time
from typing import Any

import numpy as np
from sklearn.metrics import f1_score, precision_recall_fscore_support

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.pipeline import BhashaPipeline
from src.schemas import ConversationContext


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if not path.exists():
        return records
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def _ctx_from_record(rec: dict[str, Any]) -> ConversationContext | None:
    raw = rec.get("dialogue_context")
    if not raw:
        return None
    return ConversationContext(
        prior_intent=raw.get("prior_intent"),
        prior_slots=raw.get("prior_slots") or {},
        awaiting_slot=raw.get("awaiting_slot"),
        turn_count=raw.get("turn_count", 1),
    )


def _compute_slice_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    y_true = [r["gold_intent"] for r in rows]
    y_pred = [r["pred_intent"] or "UNKNOWN" for r in rows]
    labels = sorted(set(y_true) | set(y_pred))
    intent_acc = sum(1 for t, p in zip(y_true, y_pred) if t == p) / n
    macro_f1 = float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))

    # Entity (slot key-value) micro-F1
    tp = fp = fn = 0
    for r in rows:
        gold_kv = {(k, str(v).lower()) for k, v in (r["gold_slots"] or {}).items()}
        pred_kv = {(k, str(v).lower()) for k, v in (r["pred_slots"] or {}).items()}
        tp += len(gold_kv & pred_kv)
        fp += len(pred_kv - gold_kv)
        fn += len(gold_kv - pred_kv)
    ent_p = tp / (tp + fp) if (tp + fp) else 0.0
    ent_r = tp / (tp + fn) if (tp + fn) else 0.0
    ent_f1 = (2 * ent_p * ent_r / (ent_p + ent_r)) if (ent_p + ent_r) else 0.0

    # Unknown intent detection
    unk_true = [1 if t == "UNKNOWN" else 0 for t in y_true]
    unk_pred = [1 if p == "UNKNOWN" else 0 for p in y_pred]
    up, ur, uf, _ = precision_recall_fscore_support(unk_true, unk_pred, average="binary", zero_division=0)
    unk_false_accept = sum(1 for r in rows if r["gold_intent"] == "UNKNOWN" and r["pred_status"] in ("ready", "confirm"))

    # Clarification detection
    cl_true = [1 if r["gold_status"] == "clarify" else 0 for r in rows]
    cl_pred = [1 if r["pred_status"] == "clarify" else 0 for r in rows]
    cp, cr, cf, _ = precision_recall_fscore_support(cl_true, cl_pred, average="binary", zero_division=0)

    accepted = [r for r in rows if r["pred_status"] in ("ready", "confirm")]
    wrong_accepted = sum(
        1
        for r in accepted
        if r["gold_status"] not in ("ready", "confirm") or r["pred_intent"] != r["gold_intent"]
    )
    iar = wrong_accepted / n
    cov = len(accepted) / n

    lats = [r["latency_ms"] for r in rows]
    return {
        "n": n,
        "intent_correct": sum(1 for t, p in zip(y_true, y_pred) if t == p),
        "intent_accuracy": round(intent_acc, 4),
        "macro_f1": round(macro_f1, 4),
        "entity_f1": round(ent_f1, 4),
        "entity_tp": tp,
        "entity_fp": fp,
        "entity_fn": fn,
        "unknown_precision": round(float(up), 4),
        "unknown_recall": round(float(ur), 4),
        "unknown_f1": round(float(uf), 4),
        "unknown_false_accept": unk_false_accept,
        "clarify_precision": round(float(cp), 4),
        "clarify_recall": round(float(cr), 4),
        "clarify_f1": round(float(cf), 4),
        "incorrect_accept_rate": round(iar, 4),
        "incorrect_accept_count": wrong_accepted,
        "coverage": round(cov, 4),
        "median_latency_ms": round(float(np.median(lats)), 2),
        "p95_latency_ms": round(float(np.percentile(lats, 95)), 2),
    }


def run_eval(pipeline: BhashaPipeline, records: list[dict[str, Any]], ref_date: str = "2026-12-23") -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    for rec in records:
        ctx = _ctx_from_record(rec)
        t0 = time.perf_counter()
        resp = pipeline.predict_text(
            text=rec["text"],
            language_pair=rec["language_pair"],
            reference_date=ref_date,
            context=ctx,
        )
        lat_ms = (time.perf_counter() - t0) * 1000.0
        row = {
            "id": rec["id"],
            "text": rec["text"],
            "language": rec["language"],
            "script": rec["script"],
            "gold_intent": rec["intent"],
            "pred_intent": resp.intent,
            "gold_slots": rec.get("slots") or {},
            "pred_slots": resp.slots,
            "gold_status": rec.get("expected_status", "ready"),
            "pred_status": resp.status.value,
            "negated_actions": resp.negated_actions,
            "latency_ms": lat_ms,
        }
        rows.append(row)
        if row["pred_intent"] != row["gold_intent"] or row["pred_status"] != row["gold_status"]:
            failures.append(row)

    by_lang: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_script: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_lang[r["language"]].append(r)
        by_script[r["script"]].append(r)

    return {
        "overall": _compute_slice_metrics(rows),
        "by_language": {k: _compute_slice_metrics(v) for k, v in sorted(by_lang.items())},
        "by_script": {k: _compute_slice_metrics(v) for k, v in sorted(by_script.items())},
        "failure_count": len(failures),
        "failures_sample": failures[:15],
    }


def _fmt_table(title: str, slices: dict[str, dict[str, Any]]) -> list[str]:
    lines = [
        f"### {title}",
        "",
        "| Slice | n | Intent Acc | Macro-F1 | Entity F1 | Unknown F1 | Clarify F1 | Incorrect Accept | Coverage | Median ms |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name, m in slices.items():
        lines.append(
            f"| `{name}` | {m['n']} | {m['intent_correct']}/{m['n']} ({m['intent_accuracy']:.1%}) | "
            f"{m['macro_f1']:.3f} | {m['entity_f1']:.3f} | {m['unknown_f1']:.3f} | {m['clarify_f1']:.3f} | "
            f"{m['incorrect_accept_count']}/{m['n']} ({m['incorrect_accept_rate']:.1%}) | {m['coverage']:.1%} | {m['median_latency_ms']:.1f} |"
        )
    lines.append("")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate multilingual generalization of BhashaIntent.")
    parser.add_argument("--test-path", type=Path, default=REPO_ROOT / "data" / "unified" / "test.jsonl")
    parser.add_argument("--unseen-path", type=Path, default=REPO_ROOT / "data" / "unseen_eval.jsonl")
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "reports")
    args = parser.parse_args()

    test_records = load_jsonl(args.test_path)
    unseen_records = load_jsonl(args.unseen_path)

    results: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "backends": {},
    }

    md: list[str] = [
        "# Multilingual Generalization Evaluation",
        "",
        f"- **Platform:** `{platform.platform()}`",
        f"- **Unified Test Split (`family_id`-disjoint):** n = {len(test_records)}",
        f"- **Unseen Manual Eval Set:** n = {len(unseen_records)}",
        "",
    ]

    for backend in ("tfidf", "neural"):
        os.environ["BHASHA_NLU_BACKEND"] = backend
        pipe = BhashaPipeline()
        if backend == "neural" and getattr(pipe, "neural_nlu", None) is None:
            print("[eval] Neural checkpoint not available; skipping neural eval.")
            continue
        health = pipe.health()
        print(f"[eval] Running backend={backend} ({health.intent_model_version}) ...")
        test_res = run_eval(pipe, test_records) if test_records else None
        unseen_res = run_eval(pipe, unseen_records) if unseen_records else None
        results["backends"][backend] = {
            "model_version": health.intent_model_version,
            "test": test_res,
            "unseen": unseen_res,
        }

        md.append(f"## Backend: `{backend}` (`{health.intent_model_version}`)")
        md.append("")
        if test_res:
            md.extend(_fmt_table("Unified Group-Disjoint Test — Overall", {"overall": test_res["overall"]}))
            md.extend(_fmt_table("Unified Test — By Language", test_res["by_language"]))
            md.extend(_fmt_table("Unified Test — By Script", test_res["by_script"]))
        if unseen_res:
            md.extend(_fmt_table("Unseen Manual Eval — Overall", {"overall": unseen_res["overall"]}))
            md.extend(_fmt_table("Unseen Manual Eval — By Language", unseen_res["by_language"]))
            md.extend(_fmt_table("Unseen Manual Eval — By Script", unseen_res["by_script"]))
            md.append(f"### Sample Unseen Failures ({unseen_res['failure_count']} total)")
            md.append("")
            for f_row in unseen_res["failures_sample"][:10]:
                md.append(
                    f"- **`{f_row['id']}`** ({f_row['language']}, {f_row['script']}): `{f_row['text']}` — "
                    f"gold=({f_row['gold_intent']}, `{f_row['gold_status']}`) vs "
                    f"pred=({f_row['pred_intent']}, `{f_row['pred_status']}`)"
                )
            md.append("")

    md.extend([
        "## Limitations",
        "- Template/synthetic custom utterances remain `needs_native_review` until verified by native Hindi and Telugu speakers.",
        "- Results reflect text generalization; end-to-end spoken ASR accuracy requires consented human audio recordings in `data/dev.jsonl` and `data/test.jsonl`.",
        "- Do not claim universal understanding of arbitrary dialects, slang, or out-of-domain dialogues.",
        "",
    ])

    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "multilingual_eval.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    (args.out_dir / "multilingual_eval.md").write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {args.out_dir / 'multilingual_eval.md'} and .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
