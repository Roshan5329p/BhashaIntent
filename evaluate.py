"""Evaluation harness for BhashaIntent (Systems A, B, and C).

Usage:
    python evaluate.py --manifest data/dev.jsonl
    python evaluate.py --manifest data/test.jsonl --final
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import time
from pathlib import Path
from typing import Any

import numpy as np
import psutil
from sklearn.metrics import f1_score

from src.intent import IntentClassifier, ModelMissingError
from src.normalize import normalize_text
from src.pipeline import BhashaPipeline
from src.policy import evaluate_policy
from src.schemas import DatasetRecord, StatusEnum
from src.slots import extract_slots


def _ratio_str(num: int, den: int) -> str:
    if den == 0:
        return "0/0 (pending)"
    return f"{num}/{den} ({num / den:.1%})"


def _load_records(manifest_path: Path) -> list[DatasetRecord]:
    records: list[DatasetRecord] = []
    if not manifest_path.exists():
        return records
    with open(manifest_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            records.append(DatasetRecord(**json.loads(line)))
    return records


def _is_frame_exact(pred_intent: str | None, pred_slots: dict[str, Any], rec: DatasetRecord) -> bool:
    if pred_intent != rec.intent:
        return False
    for k, v in rec.slots.items():
        if str(pred_slots.get(k, "")) != str(v):
            return False
    return True


def _compute_metrics(
    rows: list[dict[str, Any]],
    records: list[DatasetRecord],
    latencies_ms: list[float],
) -> dict[str, Any]:
    n = len(records)
    if n == 0:
        return {"n": 0, "status": "pending"}

    y_true = [r.intent for r in records]
    y_pred = [row["intent"] or "UNKNOWN" for row in rows]
    labels = sorted(set(y_true) | set(y_pred))

    intent_correct = sum(1 for t, p in zip(y_true, y_pred) if t == p)
    macro_f1 = float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))

    per_lp: dict[str, Any] = {}
    for lp in ("hi-en", "te-en"):
        idxs = [i for i, r in enumerate(records) if r.language_pair == lp]
        if idxs:
            lt = [y_true[i] for i in idxs]
            lp_pred = [y_pred[i] for i in idxs]
            ll = sorted(set(lt) | set(lp_pred))
            per_lp[lp] = {
                "n": len(idxs),
                "intent_correct": sum(1 for t, p in zip(lt, lp_pred) if t == p),
                "macro_f1": float(f1_score(lt, lp_pred, labels=ll, average="macro", zero_division=0)),
            }

    slot_correct = 0
    slot_total = 0
    id_exact = 0
    id_total = 0
    neg_correct = 0
    neg_total = 0
    frame_exact = 0

    accepted_count = 0
    correct_accepted = 0
    incorrect_accepted = 0
    clarify_count = 0
    unnecessary_clarify = 0

    for rec, row in zip(records, rows):
        pred_slots = row["slots"]
        for k, v in rec.slots.items():
            slot_total += 1
            if str(pred_slots.get(k, "")) == str(v):
                slot_correct += 1
            if k in {"consumer_id", "application_id", "appointment_id"}:
                id_total += 1
                if str(pred_slots.get(k, "")) == str(v):
                    id_exact += 1

        if rec.negated_actions:
            neg_total += 1
            if set(rec.negated_actions).issubset(set(row["negated_actions"])):
                neg_correct += 1

        is_exact = _is_frame_exact(row["intent"], pred_slots, rec)
        if is_exact:
            frame_exact += 1

        is_accepted = row["status"] in {"ready", "confirm"}
        should_accept = rec.expected_status in {StatusEnum.READY, StatusEnum.CONFIRM}

        if is_accepted:
            accepted_count += 1
            if should_accept and is_exact:
                correct_accepted += 1
            else:
                incorrect_accepted += 1

        if row["status"] == "clarify":
            clarify_count += 1
            if should_accept:
                unnecessary_clarify += 1

    med_ms = float(np.median(latencies_ms)) if latencies_ms else None
    p95_ms = float(np.percentile(latencies_ms, 95)) if latencies_ms else None

    return {
        "n": n,
        "intent_correct": intent_correct,
        "intent_accuracy": intent_correct / n,
        "macro_f1": macro_f1,
        "per_language_pair": per_lp,
        "slot_correct": slot_correct,
        "slot_total": slot_total,
        "slot_accuracy": (slot_correct / slot_total) if slot_total else None,
        "frame_exact": frame_exact,
        "complete_frame_accuracy": frame_exact / n,
        "id_exact": id_exact,
        "id_total": id_total,
        "id_exact_match": (id_exact / id_total) if id_total else None,
        "neg_correct": neg_correct,
        "neg_total": neg_total,
        "negation_accuracy": (neg_correct / neg_total) if neg_total else None,
        "accepted_count": accepted_count,
        "correct_accepted": correct_accepted,
        "incorrect_accepted": incorrect_accepted,
        "incorrect_acceptance_rate": incorrect_accepted / n,
        "coverage": accepted_count / n,
        "accepted_accuracy": (correct_accepted / accepted_count) if accepted_count else None,
        "clarify_count": clarify_count,
        "clarification_rate": clarify_count / n,
        "unnecessary_clarify": unnecessary_clarify,
        "unnecessary_clarification_rate": unnecessary_clarify / n,
        "median_latency_ms": round(med_ms, 1) if med_ms is not None else None,
        "p95_latency_ms": round(p95_ms, 1) if p95_ms is not None else None,
    }


def _write_pending_reports(out_dir: Path, manifest_path: Path, hw: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    reason = f"pending — 0 human audio clips in {manifest_path.as_posix()}. Synthetic text data is excluded from speech evaluation."
    payload = {
        "status": "pending",
        "reason": reason,
        "manifest": manifest_path.as_posix(),
        "hardware": hw,
        "systems": {"A": "pending", "B": "pending", "C": "pending"},
    }
    (out_dir / "metrics.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    (out_dir / "results.md").write_text(
        "# Evaluation Results\n\n"
        f"- **Status:** `{reason}`\n"
        f"- **Hardware:** {hw['machine']} | Python {hw['python']} | CPU cores: {hw['cpu_count']}\n"
        "- **Systems:** A (always-accept ASR+NLU), B (full meaning-safe policy), C (gold transcript + B) — all `pending` until human audio recordings are added.\n",
        encoding="utf-8",
    )
    (out_dir / "failures.md").write_text(
        "# Failure Analysis\n\n"
        f"Status: `{reason}`\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate BhashaIntent Systems A, B, and C.")
    parser.add_argument("--manifest", default="data/dev.jsonl", help="Path to JSONL manifest")
    parser.add_argument("--final", action="store_true", help="Mark as final frozen test evaluation")
    parser.add_argument("--out-dir", default="reports", help="Output directory")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    hw = {
        "machine": platform.platform(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "ram_gb": round(psutil.virtual_memory().total / (1024 ** 3), 2),
    }

    records = _load_records(manifest_path)
    # Filter to existing audio files for speech evaluation
    audio_records = [r for r in records if r.audio and Path(r.audio).exists()]
    if not audio_records:
        _write_pending_reports(out_dir, manifest_path, hw)
        print(f"Evaluation status: pending (0 audio clips found in {manifest_path}).")
        return 0

    pipe = BhashaPipeline()
    rows_a: list[dict[str, Any]] = []
    rows_b: list[dict[str, Any]] = []
    rows_c: list[dict[str, Any]] = []
    lat_a: list[float] = []
    lat_b: list[float] = []
    lat_c: list[float] = []
    failures: list[str] = []

    for rec in audio_records:
        audio_bytes = Path(rec.audio).read_bytes()
        # System B (full pipeline)
        resp_b = pipe.predict_audio(
            audio_bytes=audio_bytes,
            filename=Path(rec.audio).name,
            language_pair=rec.language_pair,
            reference_date=rec.reference_date,
            input_type="upload",
        )
        rows_b.append(
            {
                "id": rec.id,
                "status": resp_b.status.value,
                "intent": resp_b.intent,
                "slots": resp_b.slots,
                "negated_actions": resp_b.negated_actions,
                "transcript": resp_b.transcript,
            }
        )
        lat_b.append(resp_b.timings_ms.total or 0.0)

        # System A (ASR transcript + classifier + slot extraction, always accepts)
        t0 = time.perf_counter()
        asr_text = resp_b.transcript or ""
        norm_a = normalize_text(asr_text)
        try:
            pred_a = pipe.classifier.predict(norm_a.normalized_text, rec.language_pair) if pipe.classifier else None
        except ModelMissingError:
            pred_a = None
        slot_res_a = extract_slots(asr_text, norm_a, rec.language_pair, rec.reference_date, predicted_intent=pred_a.intent if pred_a else None)
        rows_a.append(
            {
                "id": rec.id,
                "status": "ready",
                "intent": pred_a.intent if pred_a else "UNKNOWN",
                "slots": slot_res_a.slots,
                "negated_actions": [],
            }
        )
        lat_a.append((resp_b.timings_ms.decode or 0.0) + (resp_b.timings_ms.asr or 0.0) + (time.perf_counter() - t0) * 1000.0)

        # System C (gold transcript + B)
        resp_c = pipe.predict_text(
            text=rec.transcript,
            language_pair=rec.language_pair,
            reference_date=rec.reference_date,
            input_type="text",
        )
        rows_c.append(
            {
                "id": rec.id,
                "status": resp_c.status.value,
                "intent": resp_c.intent,
                "slots": resp_c.slots,
                "negated_actions": resp_c.negated_actions,
            }
        )
        lat_c.append(resp_c.timings_ms.total or 0.0)

        if resp_b.status.value != rec.expected_status.value or not _is_frame_exact(resp_b.intent, resp_b.slots, rec):
            failures.append(
                f"- **{rec.id}** ({rec.language_pair}, {rec.condition}): "
                f"gold=({rec.intent}, {rec.slots}, {rec.expected_status.value}) vs "
                f"B=({resp_b.intent}, {resp_b.slots}, {resp_b.status.value}) | ASR: `{resp_b.transcript}`"
            )

    metrics = {
        "status": "evaluated",
        "final": args.final,
        "manifest": manifest_path.as_posix(),
        "n": len(audio_records),
        "note": "Sample size is small; no statistical significance claims are made.",
        "hardware": hw,
        "systems": {
            "A": _compute_metrics(rows_a, audio_records, lat_a),
            "B": _compute_metrics(rows_b, audio_records, lat_b),
            "C": _compute_metrics(rows_c, audio_records, lat_c),
        },
    }
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    md_lines = [
        f"# Evaluation Results ({'FINAL TEST' if args.final else 'DEV'})",
        "",
        f"- **Manifest:** `{manifest_path.as_posix()}` (n = {len(audio_records)})",
        f"- **Hardware:** {hw['machine']} | Python {hw['python']} | RAM {hw['ram_gb']} GB",
        "- **Note:** Sample size is small; no statistical significance claims are made.",
        "",
        "| System | Intent Acc | Macro-F1 | Frame Exact | Incorrect Accept | Coverage | Accepted Acc | Median ms |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for sys_name in ("A", "B", "C"):
        m = metrics["systems"][sys_name]
        md_lines.append(
            f"| {sys_name} | {_ratio_str(m['intent_correct'], m['n'])} | "
            f"{m['macro_f1']:.3f} | {_ratio_str(m['frame_exact'], m['n'])} | "
            f"{_ratio_str(m['incorrect_accepted'], m['n'])} | {_ratio_str(m['accepted_count'], m['n'])} | "
            f"{_ratio_str(m['correct_accepted'], m['accepted_count'])} | {m['median_latency_ms']} |"
        )
    (out_dir / "results.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    (out_dir / "failures.md").write_text(
        "# Failure Analysis\n\n" + ("\n".join(failures) if failures else "No failures recorded.") + "\n",
        encoding="utf-8",
    )
    print(f"Evaluated n={len(audio_records)} clips -> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
