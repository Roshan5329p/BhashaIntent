"""Train and compare shared multi-task multilingual NLU models (MuRIL vs XLM-R).

Uses data/unified/train.jsonl and tunes thresholds strictly on data/unified/dev.jsonl.
Saves the winning model checkpoint to models/multitask_nlu/ (gitignored) and writes
reports/model_comparison.json and reports/model_comparison.md.

Usage:
    python train_multilingual.py --models muril,xlmr --epochs 4 --batch-size 16
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import random
import shutil
import sys
import time
from typing import Any

import numpy as np
from safetensors.torch import save_file
from seqeval.metrics import f1_score as seqeval_f1
from sklearn.metrics import f1_score
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset
from transformers import AutoTokenizer, get_linear_schedule_with_warmup

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.nlu_model import (
    ACTION_INTENTS,
    ACTION_TO_ID,
    BIO_TO_ID,
    CONTROL_LABELS,
    ID_TO_BIO,
    INTENT_LABELS,
    INTENT_TO_ID,
    BhashaMultiTaskModel,
    decode_bio_entities,
    format_context_str,
)

MODEL_MAP = {
    "muril": ("google/muril-base-cased", "apache-2.0"),
    "xlmr": ("xlm-roberta-base", "mit"),
}


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def align_bio_labels(
    offsets: list[tuple[int, int]],
    sequence_ids: list[int | None],
    entity_spans: list[dict[str, Any]],
) -> list[int]:
    """Assign BIO tag IDs to subword tokens belonging strictly to sequence 0."""
    labels: list[int] = []
    for (ts, te), seq_id in zip(offsets, sequence_ids):
        if seq_id != 0 or te <= ts:
            labels.append(-100)
            continue
        tag_id = BIO_TO_ID["O"]
        for span in entity_spans:
            es, ee = int(span["start"]), int(span["end"])
            etype = str(span["type"]).upper()
            if ts < ee and te > es:
                prefix = "B" if ts <= es else "I"
                candidate = f"{prefix}-{etype}"
                if candidate in BIO_TO_ID:
                    tag_id = BIO_TO_ID[candidate]
                break
        labels.append(tag_id)
    return labels


class MultiTaskNLUDataset(Dataset):
    def __init__(self, records: list[dict[str, Any]], tokenizer: Any, max_len: int = 128) -> None:
        self.items: list[dict[str, Any]] = []
        for rec in records:
            text = rec["text"]
            ctx_str = format_context_str(rec.get("dialogue_context"))
            if ctx_str:
                enc = tokenizer(
                    text,
                    ctx_str,
                    truncation=True,
                    max_length=max_len,
                    return_offsets_mapping=True,
                )
            else:
                enc = tokenizer(
                    text,
                    truncation=True,
                    max_length=max_len,
                    return_offsets_mapping=True,
                )
            offsets = [(int(s), int(e)) for s, e in enc.pop("offset_mapping")]
            seq_ids = enc.sequence_ids()
            bio_labels = align_bio_labels(offsets, seq_ids, rec.get("entity_spans") or [])

            intent_id = INTENT_TO_ID.get(rec["intent"], INTENT_TO_ID["UNKNOWN"])
            neg_vec = [0.0] * len(ACTION_INTENTS)
            for na in rec.get("negated_actions") or []:
                if na in ACTION_TO_ID:
                    neg_vec[ACTION_TO_ID[na]] = 1.0

            dflags = rec.get("dialogue_flags") or {}
            ctrl_vec = [1.0 if dflags.get(k, False) else 0.0 for k in CONTROL_LABELS]

            item: dict[str, Any] = {
                "input_ids": enc["input_ids"],
                "attention_mask": enc["attention_mask"],
                "bio_labels": bio_labels,
                "intent_label": intent_id,
                "neg_label": neg_vec,
                "ctrl_label": ctrl_vec,
                "raw_text": text,
                "offsets": offsets,
                "seq_ids": seq_ids,
                "expected_status": rec.get("expected_status", "ready"),
            }
            if "token_type_ids" in enc:
                item["token_type_ids"] = enc["token_type_ids"]
            self.items.append(item)

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, idx: int) -> dict[str, Any]:
        return self.items[idx]


def make_collate_fn(pad_token_id: int):
    def collate(batch: list[dict[str, Any]]) -> dict[str, Any]:
        max_len = max(len(x["input_ids"]) for x in batch)
        input_ids, attn, bio, tti = [], [], [], []
        has_tti = "token_type_ids" in batch[0]
        for x in batch:
            pad = max_len - len(x["input_ids"])
            input_ids.append(x["input_ids"] + [pad_token_id] * pad)
            attn.append(x["attention_mask"] + [0] * pad)
            bio.append(x["bio_labels"] + [-100] * pad)
            if has_tti:
                tti.append(x["token_type_ids"] + [0] * pad)

        out: dict[str, Any] = {
            "input_ids": torch.tensor(input_ids, dtype=torch.long),
            "attention_mask": torch.tensor(attn, dtype=torch.long),
            "bio_labels": torch.tensor(bio, dtype=torch.long),
            "intent_labels": torch.tensor([x["intent_label"] for x in batch], dtype=torch.long),
            "neg_labels": torch.tensor([x["neg_label"] for x in batch], dtype=torch.float32),
            "ctrl_labels": torch.tensor([x["ctrl_label"] for x in batch], dtype=torch.float32),
            "meta": [
                {
                    "raw_text": x["raw_text"],
                    "offsets": x["offsets"],
                    "seq_ids": x["seq_ids"],
                    "expected_status": x["expected_status"],
                }
                for x in batch
            ],
        }
        if has_tti:
            out["token_type_ids"] = torch.tensor(tti, dtype=torch.long)
        return out

    return collate


@torch.inference_mode()
def evaluate_model(
    model: BhashaMultiTaskModel,
    loader: DataLoader,
    device: torch.device,
) -> dict[str, Any]:
    model.eval()
    intent_true, intent_pred = [], []
    intent_probs_all = []
    bio_true_seqs, bio_pred_seqs = [], []
    neg_true_all, neg_probs_all = [], []
    ctrl_true_all, ctrl_probs_all = [], []
    expected_statuses = []

    for batch in loader:
        kwargs = {
            "input_ids": batch["input_ids"].to(device),
            "attention_mask": batch["attention_mask"].to(device),
        }
        if "token_type_ids" in batch:
            kwargs["token_type_ids"] = batch["token_type_ids"].to(device)

        outputs = model(**kwargs)
        probs = torch.softmax(outputs["intent_logits"], dim=-1).cpu().numpy()
        preds = probs.argmax(axis=-1).tolist()

        intent_probs_all.append(probs)
        intent_pred.extend(preds)
        intent_true.extend(batch["intent_labels"].tolist())

        bio_preds = outputs["bio_logits"].argmax(dim=-1).cpu().tolist()
        bio_gold = batch["bio_labels"].tolist()
        for p_seq, g_seq in zip(bio_preds, bio_gold):
            p_tags, g_tags = [], []
            for p_id, g_id in zip(p_seq, g_seq):
                if g_id == -100:
                    continue
                p_tags.append(ID_TO_BIO[p_id])
                g_tags.append(ID_TO_BIO[g_id])
            bio_pred_seqs.append(p_tags)
            bio_true_seqs.append(g_tags)

        neg_probs_all.append(torch.sigmoid(outputs["negation_logits"]).cpu().numpy())
        neg_true_all.append(batch["neg_labels"].numpy())
        ctrl_probs_all.append(torch.sigmoid(outputs["control_logits"]).cpu().numpy())
        ctrl_true_all.append(batch["ctrl_labels"].numpy())
        expected_statuses.extend([m["expected_status"] for m in batch["meta"]])

    intent_probs_np = np.vstack(intent_probs_all)
    neg_probs_np = np.vstack(neg_probs_all)
    neg_true_np = np.vstack(neg_true_all)
    ctrl_probs_np = np.vstack(ctrl_probs_all)
    ctrl_true_np = np.vstack(ctrl_true_all)

    labels_present = sorted(set(intent_true) | set(intent_pred))
    intent_acc = float(np.mean(np.array(intent_true) == np.array(intent_pred)))
    macro_f1 = float(f1_score(intent_true, intent_pred, labels=labels_present, average="macro", zero_division=0))

    # Unknown intent F1
    unk_id = INTENT_TO_ID["UNKNOWN"]
    unk_true = [1 if y == unk_id else 0 for y in intent_true]
    unk_pred = [1 if y == unk_id else 0 for y in intent_pred]
    unk_f1 = float(f1_score(unk_true, unk_pred, zero_division=0))

    entity_f1 = float(seqeval_f1(bio_true_seqs, bio_pred_seqs, zero_division=0))
    neg_f1 = float(f1_score(neg_true_np.ravel(), (neg_probs_np >= 0.5).astype(int).ravel(), zero_division=0))
    ctrl_f1 = float(f1_score(ctrl_true_np.ravel(), (ctrl_probs_np >= 0.5).astype(int).ravel(), zero_division=0))

    # Tune top1 & margin thresholds on dev probabilities (never on test!)
    top1_vals = intent_probs_np.max(axis=-1)
    sorted_p = np.sort(intent_probs_np, axis=-1)
    margin_vals = sorted_p[:, -1] - sorted_p[:, -2]

    best_score = -1.0
    best_top1, best_margin = 0.50, 0.15
    for t1 in (0.40, 0.45, 0.50, 0.55, 0.60, 0.65):
        for mg in (0.10, 0.15, 0.20, 0.25):
            accepted = (top1_vals >= t1) & (margin_vals >= mg) & (np.array(intent_pred) != unk_id)
            correct_acc = np.sum(accepted & (np.array(intent_pred) == np.array(intent_true)))
            wrong_acc = np.sum(accepted & (np.array(intent_pred) != np.array(intent_true)))
            cov = float(np.sum(accepted) / max(1, len(intent_true)))
            iar = float(wrong_acc / max(1, len(intent_true)))
            score = cov - 3.5 * iar
            if score > best_score:
                best_score = score
                best_top1, best_margin = t1, mg

    # Composite selection metric prioritizing intent Macro-F1 and entity span F1
    selection_score = 0.50 * macro_f1 + 0.30 * entity_f1 + 0.10 * neg_f1 + 0.10 * unk_f1

    return {
        "intent_accuracy": round(intent_acc, 4),
        "intent_macro_f1": round(macro_f1, 4),
        "entity_span_f1": round(entity_f1, 4),
        "unknown_f1": round(unk_f1, 4),
        "negation_f1": round(neg_f1, 4),
        "control_f1": round(ctrl_f1, 4),
        "selection_score": round(selection_score, 4),
        "tuned_top1": best_top1,
        "tuned_margin": best_margin,
    }


def train_one_backbone(
    alias: str,
    train_records: list[dict[str, Any]],
    dev_records: list[dict[str, Any]],
    args: argparse.Namespace,
    device: torch.device,
) -> tuple[dict[str, Any], Path]:
    backbone_name, license_name = MODEL_MAP[alias]
    print(f"\n=== Training {alias} ({backbone_name}, {license_name}) on {device} ===")

    tokenizer = AutoTokenizer.from_pretrained(backbone_name, use_fast=True)
    train_ds = MultiTaskNLUDataset(train_records, tokenizer, max_len=args.max_len)
    dev_ds = MultiTaskNLUDataset(dev_records, tokenizer, max_len=args.max_len)

    collate = make_collate_fn(tokenizer.pad_token_id or 0)
    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, collate_fn=collate)
    dev_loader = DataLoader(dev_ds, batch_size=args.batch_size * 2, shuffle=False, collate_fn=collate)

    # Mildly damp dominant class weights
    counts = Counter(r["intent"] for r in train_records)
    total = sum(counts.values())
    cls_weights = torch.tensor(
        [np.sqrt(total / max(1, counts.get(lbl, 1) * len(INTENT_LABELS))) for lbl in INTENT_LABELS],
        dtype=torch.float32,
        device=device,
    )

    model = BhashaMultiTaskModel(backbone_name=backbone_name, pretrained=True).to(device)
    intent_loss_fn = nn.CrossEntropyLoss(weight=cls_weights)
    bio_loss_fn = nn.CrossEntropyLoss(ignore_index=-100)
    neg_pos_weight = torch.full((len(ACTION_INTENTS),), 8.0, device=device)
    neg_loss_fn = nn.BCEWithLogitsLoss(pos_weight=neg_pos_weight)
    bce_loss_fn = nn.BCEWithLogitsLoss()

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    total_steps = len(train_loader) * args.epochs
    scheduler = get_linear_schedule_with_warmup(
        optimizer,
        num_warmup_steps=max(1, int(total_steps * 0.1)),
        num_training_steps=total_steps,
    )
    use_amp = device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    tmp_dir = args.out_dir / f"_candidate_{alias}"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    best_metrics: dict[str, Any] = {"selection_score": -1.0}
    history: list[dict[str, Any]] = []
    t_start = time.perf_counter()

    for epoch in range(1, args.epochs + 1):
        model.train()
        running_loss = 0.0
        for batch in train_loader:
            optimizer.zero_grad(set_to_none=True)
            kwargs = {
                "input_ids": batch["input_ids"].to(device),
                "attention_mask": batch["attention_mask"].to(device),
            }
            if "token_type_ids" in batch:
                kwargs["token_type_ids"] = batch["token_type_ids"].to(device)

            intent_y = batch["intent_labels"].to(device)
            bio_y = batch["bio_labels"].to(device)
            neg_y = batch["neg_labels"].to(device)
            ctrl_y = batch["ctrl_labels"].to(device)

            with torch.amp.autocast("cuda", dtype=torch.float16, enabled=use_amp):
                outputs = model(**kwargs)
                l_intent = intent_loss_fn(outputs["intent_logits"], intent_y)
                l_bio = bio_loss_fn(outputs["bio_logits"].view(-1, outputs["bio_logits"].size(-1)), bio_y.view(-1))
                l_neg = neg_loss_fn(outputs["negation_logits"], neg_y)
                l_ctrl = bce_loss_fn(outputs["control_logits"], ctrl_y)
                loss = l_intent + 0.9 * l_bio + 0.6 * l_neg + 0.4 * l_ctrl

            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            running_loss += float(loss.item())

        avg_loss = running_loss / max(1, len(train_loader))
        dev_m = evaluate_model(model, dev_loader, device)
        dev_m["epoch"] = epoch
        dev_m["train_loss"] = round(avg_loss, 4)
        history.append(dev_m)
        print(
            f"  [epoch {epoch}/{args.epochs}] loss={avg_loss:.4f} "
            f"intent_f1={dev_m['intent_macro_f1']:.4f} ent_f1={dev_m['entity_span_f1']:.4f} "
            f"unk_f1={dev_m['unknown_f1']:.4f} neg_f1={dev_m['negation_f1']:.4f} "
            f"sel={dev_m['selection_score']:.4f}"
        )

        if dev_m["selection_score"] > best_metrics["selection_score"]:
            best_metrics = dict(dev_m)
            # Save best weights + tokenizer + encoder config
            save_file({k: v.detach().cpu().contiguous() for k, v in model.state_dict().items()}, str(tmp_dir / "model.safetensors"))
            tokenizer.save_pretrained(str(tmp_dir))
            model.config.save_pretrained(str(tmp_dir / "encoder_config"))

    train_time_s = round(time.perf_counter() - t_start, 2)
    cfg = {
        "model_version": f"multitask-{alias}-v1",
        "backbone_alias": alias,
        "backbone_name": backbone_name,
        "license": license_name,
        "max_len": args.max_len,
        "intent_labels": INTENT_LABELS,
        "action_intents": ACTION_INTENTS,
        "control_labels": CONTROL_LABELS,
        "negation_thresh": 0.5,
        "control_thresh": 0.5,
        "tuned_top1": best_metrics["tuned_top1"],
        "tuned_margin": best_metrics["tuned_margin"],
        "train_samples": len(train_records),
        "dev_samples": len(dev_records),
        "epochs": args.epochs,
        "lr": args.lr,
        "batch_size": args.batch_size,
        "train_time_s": train_time_s,
        "best_dev_metrics": best_metrics,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    (tmp_dir / "nlu_config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    # Free GPU VRAM between models
    del model, optimizer, scaler, scheduler
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    return {
        "alias": alias,
        "backbone_name": backbone_name,
        "license": license_name,
        "train_time_s": train_time_s,
        "best_dev_metrics": best_metrics,
        "history": history,
    }, tmp_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Train and compare MuRIL vs XLM-R multi-task NLU models.")
    parser.add_argument("--train-path", type=Path, default=REPO_ROOT / "data" / "unified" / "train.jsonl")
    parser.add_argument("--dev-path", type=Path, default=REPO_ROOT / "data" / "unified" / "dev.jsonl")
    parser.add_argument("--models", default="muril,xlmr", help="Comma-separated: muril,xlmr")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-len", type=int, default=128)
    parser.add_argument("--lr", type=float, default=3e-5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / "models" / "multitask_nlu")
    args = parser.parse_args()

    set_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device} | GPU: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'none'}")

    train_records = load_jsonl(args.train_path)
    dev_records = load_jsonl(args.dev_path)
    print(f"Loaded train={len(train_records)}, dev={len(dev_records)}")

    requested = [m.strip().lower() for m in args.models.split(",") if m.strip().lower() in MODEL_MAP]
    if not requested:
        raise ValueError("No valid model aliases requested (use muril, xlmr).")

    results: list[dict[str, Any]] = []
    dirs: dict[str, Path] = {}
    for alias in requested:
        res, tmp_dir = train_one_backbone(alias, train_records, dev_records, args, device)
        results.append(res)
        dirs[alias] = tmp_dir

    winner = max(results, key=lambda r: r["best_dev_metrics"]["selection_score"])
    win_alias = winner["alias"]
    print(f"\n>>> Winner on dev set: {win_alias} ({winner['backbone_name']}) sel={winner['best_dev_metrics']['selection_score']:.4f}")

    # Promote winning checkpoint to args.out_dir
    for fname in ("model.safetensors", "nlu_config.json", "tokenizer.json", "tokenizer_config.json", "vocab.txt", "sentencepiece.bpe.model", "special_tokens_map.json"):
        src = dirs[win_alias] / fname
        if src.exists():
            shutil.copy2(src, args.out_dir / fname)
    enc_src = dirs[win_alias] / "encoder_config"
    enc_dst = args.out_dir / "encoder_config"
    if enc_dst.exists():
        shutil.rmtree(enc_dst)
    shutil.copytree(enc_src, enc_dst)

    # Clean up temporary candidate directories
    for d in dirs.values():
        shutil.rmtree(d, ignore_errors=True)

    # Update config/thresholds.json with dev-calibrated thresholds
    thresh_path = REPO_ROOT / "config" / "thresholds.json"
    thresholds = {
        "top1": winner["best_dev_metrics"]["tuned_top1"],
        "margin": winner["best_dev_metrics"]["tuned_margin"],
        "close_intent_margin": 0.12,
        "tuned_on": "data/unified/dev.jsonl",
        "model_version": f"multitask-{win_alias}-v1",
        "note": "Calibrated strictly on held-out group-disjoint dev split; re-tune on human dev audio when collected.",
    }
    thresh_path.write_text(json.dumps(thresholds, indent=2), encoding="utf-8")

    reports_dir = REPO_ROOT / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    comparison = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "hardware": {
            "platform": platform.platform(),
            "device": str(device),
            "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        },
        "train_n": len(train_records),
        "dev_n": len(dev_records),
        "winner": win_alias,
        "results": results,
    }
    (reports_dir / "model_comparison.json").write_text(json.dumps(comparison, indent=2), encoding="utf-8")

    md = [
        "# Multilingual Model Comparison (Dev Split)",
        "",
        f"- **Device:** `{device}` ({torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'})",
        f"- **Train n:** {len(train_records)} | **Dev n:** {len(dev_records)} (group-disjoint by `family_id`)",
        f"- **Selected Winner:** `{win_alias}` (`{winner['backbone_name']}`)",
        "",
        "| Model | Backbone | License | Intent Acc | Intent Macro-F1 | Entity Span F1 | Unknown F1 | Negation F1 | Control F1 | Selection Score | Train Time (s) |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        m = r["best_dev_metrics"]
        md.append(
            f"| {r['alias']} | `{r['backbone_name']}` | {r['license']} | {m['intent_accuracy']:.4f} | "
            f"{m['intent_macro_f1']:.4f} | {m['entity_span_f1']:.4f} | {m['unknown_f1']:.4f} | "
            f"{m['negation_f1']:.4f} | {m['control_f1']:.4f} | {m['selection_score']:.4f} | {r['train_time_s']:.1f} |"
        )
    (reports_dir / "model_comparison.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Saved winner to {args.out_dir} and comparison to reports/model_comparison.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
