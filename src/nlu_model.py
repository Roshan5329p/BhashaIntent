"""Shared multi-task multilingual Transformer NLU model (MuRIL / XLM-R).

Predicts jointly:
  1. Intent classification (9 intents)
  2. Token-level BIO entity extraction (15 tags, mapped to exact raw char spans)
  3. Action negation detection (8 non-UNKNOWN action intents, multi-label)
  4. Dialogue control flags (has_negation, has_correction, is_multi_intent, needs_clarification)
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import time
from typing import Any

import torch
from torch import nn
from transformers import AutoConfig, AutoModel, AutoTokenizer

INTENT_LABELS: list[str] = [
    "CHECK_BILL",
    "PAY_BILL",
    "CHECK_APPLICATION_STATUS",
    "REGISTER_COMPLAINT",
    "BOOK_APPOINTMENT",
    "CANCEL_APPOINTMENT",
    "FIND_OFFICE",
    "HELP",
    "UNKNOWN",
]
INTENT_TO_ID = {label: idx for idx, label in enumerate(INTENT_LABELS)}

ACTION_INTENTS: list[str] = [label for label in INTENT_LABELS if label != "UNKNOWN"]
ACTION_TO_ID = {label: idx for idx, label in enumerate(ACTION_INTENTS)}

ENTITY_TYPES: list[str] = [
    "service",
    "consumer_id",
    "application_id",
    "appointment_id",
    "date",
    "location",
    "complaint_category",
]
BIO_LABELS: list[str] = ["O"] + [
    f"{prefix}-{etype.upper()}" for etype in ENTITY_TYPES for prefix in ("B", "I")
]
BIO_TO_ID = {label: idx for idx, label in enumerate(BIO_LABELS)}
ID_TO_BIO = {idx: label for idx, label in enumerate(BIO_LABELS)}

CONTROL_LABELS: list[str] = [
    "has_negation",
    "has_correction",
    "is_multi_intent",
    "needs_clarification",
]

_REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_NEURAL_DIR = _REPO_ROOT / "models" / "multitask_nlu"


def format_context_str(context: dict[str, Any] | None) -> str | None:
    """Serialize optional dialogue context into a compact string for sequence-pair encoding."""
    if not context:
        return None
    parts: list[str] = []
    prior_intent = context.get("prior_intent")
    if prior_intent:
        parts.append(f"prior_intent={prior_intent}")
    awaiting = context.get("awaiting_slot")
    if awaiting:
        parts.append(f"awaiting={awaiting}")
    prior_slots = context.get("prior_slots") or {}
    if isinstance(prior_slots, dict) and prior_slots:
        slot_txt = ", ".join(f"{k}={v}" for k, v in prior_slots.items() if v is not None and str(v).strip() != "")
        if slot_txt:
            parts.append(f"slots={slot_txt}")
    return " | ".join(parts) if parts else None


class BhashaMultiTaskModel(nn.Module):
    """Shared multilingual Transformer encoder with 4 lightweight task heads."""

    def __init__(
        self,
        backbone_name: str,
        num_intents: int = len(INTENT_LABELS),
        num_bio: int = len(BIO_LABELS),
        num_actions: int = len(ACTION_INTENTS),
        num_controls: int = len(CONTROL_LABELS),
        dropout: float = 0.15,
        pretrained: bool = True,
    ) -> None:
        super().__init__()
        self.backbone_name = backbone_name
        if pretrained:
            self.encoder = AutoModel.from_pretrained(backbone_name)
            self.config = self.encoder.config
        else:
            self.config = AutoConfig.from_pretrained(backbone_name)
            self.encoder = AutoModel.from_config(self.config)

        hidden = int(self.config.hidden_size)
        self.dropout = nn.Dropout(dropout)
        self.intent_head = nn.Linear(hidden, num_intents)
        self.bio_head = nn.Linear(hidden, num_bio)
        self.negation_head = nn.Linear(hidden, num_actions)
        self.control_head = nn.Linear(hidden, num_controls)

    def forward(
        self,
        input_ids: torch.Tensor,
        attention_mask: torch.Tensor,
        token_type_ids: torch.Tensor | None = None,
    ) -> dict[str, torch.Tensor]:
        kwargs: dict[str, Any] = {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
        }
        if token_type_ids is not None and "token_type_ids" in self.encoder.forward.__code__.co_varnames:
            kwargs["token_type_ids"] = token_type_ids

        outputs = self.encoder(**kwargs)
        seq_out = outputs.last_hidden_state  # [B, T, H]
        # Masked mean pooling blends utterance + context cleanly across MuRIL and XLM-R
        mask = attention_mask.unsqueeze(-1).float()
        pooled = (seq_out * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-6)
        pooled = self.dropout(pooled)

        return {
            "intent_logits": self.intent_head(pooled),
            "bio_logits": self.bio_head(self.dropout(seq_out)),
            "negation_logits": self.negation_head(pooled),
            "control_logits": self.control_head(pooled),
        }


@dataclass
class NeuralNLUPrediction:
    intent: str
    top1: float
    margin: float
    top2_intent: str | None
    probs: dict[str, float]
    entities: list[dict[str, Any]] = field(default_factory=list)
    negated_actions: list[str] = field(default_factory=list)
    dialogue_flags: dict[str, bool] = field(default_factory=dict)
    raw_flag_scores: dict[str, float] = field(default_factory=dict)
    raw_negation_scores: dict[str, float] = field(default_factory=dict)
    model_version: str = "multitask-nlu-v1"
    backbone: str = ""
    latency_ms: float = 0.0


def decode_bio_entities(
    raw_text: str,
    tag_ids: list[int],
    offsets: list[tuple[int, int]],
    sequence_ids: list[int | None],
) -> list[dict[str, Any]]:
    """Decode token-level BIO predictions strictly on sequence 0 into exact raw character spans."""
    entities: list[dict[str, Any]] = []
    cur_type: str | None = None
    cur_start: int | None = None
    cur_end: int | None = None

    def _flush() -> None:
        nonlocal cur_type, cur_start, cur_end
        if cur_type is not None and cur_start is not None and cur_end is not None and cur_end > cur_start:
            val = raw_text[cur_start:cur_end].strip()
            if val:
                entities.append(
                    {
                        "type": cur_type.lower(),
                        "start": int(cur_start),
                        "end": int(cur_end),
                        "value": val,
                    }
                )
        cur_type = None
        cur_start = None
        cur_end = None

    for tag_id, (s, e), seq_id in zip(tag_ids, offsets, sequence_ids):
        if seq_id != 0 or e <= s:
            _flush()
            continue
        label = ID_TO_BIO.get(int(tag_id), "O")
        if label == "O":
            _flush()
            continue
        prefix, etype = label.split("-", 1)
        if prefix == "B":
            _flush()
            cur_type = etype
            cur_start = s
            cur_end = e
        elif prefix == "I":
            if cur_type == etype and cur_start is not None:
                cur_end = e
            else:
                _flush()
                cur_type = etype
                cur_start = s
                cur_end = e

    _flush()
    return entities


class NeuralNLUInference:
    """Loads a saved BhashaMultiTaskModel checkpoint and runs inference on CPU or CUDA."""

    def __init__(
        self,
        model_dir: str | Path = DEFAULT_NEURAL_DIR,
        device: str | None = None,
    ) -> None:
        from safetensors.torch import load_file

        self.model_dir = Path(model_dir)
        cfg_path = self.model_dir / "nlu_config.json"
        weights_path = self.model_dir / "model.safetensors"
        if not cfg_path.exists() or not weights_path.exists():
            raise FileNotFoundError(
                f"Neural NLU checkpoint not found at {self.model_dir}. Run train_multilingual.py first."
            )

        self.meta: dict[str, Any] = json.loads(cfg_path.read_text(encoding="utf-8"))
        self.backbone_name: str = str(self.meta["backbone_name"])
        self.model_version: str = str(self.meta.get("model_version", "multitask-nlu-v1"))
        self.max_len: int = int(self.meta.get("max_len", 128))
        self.negation_thresh: float = float(self.meta.get("negation_thresh", 0.5))
        self.control_thresh: float = float(self.meta.get("control_thresh", 0.5))

        if device is None:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        else:
            self.device = torch.device(device)

        self.tokenizer = AutoTokenizer.from_pretrained(str(self.model_dir), use_fast=True)
        self.model = BhashaMultiTaskModel(
            backbone_name=str(self.model_dir / "encoder_config"),
            pretrained=False,
        )
        state_dict = load_file(str(weights_path), device="cpu")
        self.model.load_state_dict(state_dict, strict=True)
        self.model.to(self.device)
        self.model.eval()

    @torch.inference_mode()
    def predict(
        self,
        raw_text: str,
        context: dict[str, Any] | None = None,
        excluded_intents: set[str] | None = None,
    ) -> NeuralNLUPrediction:
        t0 = time.perf_counter()
        ctx_str = format_context_str(context)

        if ctx_str:
            enc = self.tokenizer(
                raw_text,
                ctx_str,
                truncation=True,
                max_length=self.max_len,
                return_offsets_mapping=True,
                return_tensors="pt",
            )
        else:
            enc = self.tokenizer(
                raw_text,
                truncation=True,
                max_length=self.max_len,
                return_offsets_mapping=True,
                return_tensors="pt",
            )

        offsets = [(int(s), int(e)) for s, e in enc.pop("offset_mapping")[0].tolist()]
        seq_ids = enc.sequence_ids(0)
        tensors = {k: v.to(self.device) for k, v in enc.items()}

        outputs = self.model(**tensors)

        intent_probs_t = torch.softmax(outputs["intent_logits"][0], dim=-1).cpu().tolist()
        probs: dict[str, float] = {
            label: float(p) for label, p in zip(INTENT_LABELS, intent_probs_t)
        }
        if excluded_intents:
            for ex in excluded_intents:
                if ex in probs:
                    probs[ex] = 0.0
            total = sum(probs.values())
            if total > 0.0:
                probs = {k: v / total for k, v in probs.items()}
            elif "UNKNOWN" in probs:
                probs = {k: (1.0 if k == "UNKNOWN" else 0.0) for k in probs}

        ranked = sorted(probs.items(), key=lambda item: item[1], reverse=True)
        top1_intent, top1_prob = ranked[0]
        top2_intent = ranked[1][0] if len(ranked) > 1 else None
        margin = float(top1_prob - (ranked[1][1] if len(ranked) > 1 else 0.0))

        bio_ids = outputs["bio_logits"][0].argmax(dim=-1).cpu().tolist()
        entities = decode_bio_entities(raw_text, bio_ids, offsets, seq_ids)

        neg_probs = torch.sigmoid(outputs["negation_logits"][0]).cpu().tolist()
        raw_neg = {label: float(p) for label, p in zip(ACTION_INTENTS, neg_probs)}
        negated = [label for label, p in raw_neg.items() if p >= self.negation_thresh]

        ctrl_probs = torch.sigmoid(outputs["control_logits"][0]).cpu().tolist()
        raw_ctrl = {label: float(p) for label, p in zip(CONTROL_LABELS, ctrl_probs)}
        flags = {label: (p >= self.control_thresh) for label, p in raw_ctrl.items()}

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return NeuralNLUPrediction(
            intent=top1_intent,
            top1=float(top1_prob),
            margin=margin,
            top2_intent=top2_intent,
            probs=probs,
            entities=entities,
            negated_actions=negated,
            dialogue_flags=flags,
            raw_flag_scores=raw_ctrl,
            raw_negation_scores=raw_neg,
            model_version=self.model_version,
            backbone=self.backbone_name,
            latency_ms=latency_ms,
        )
