"""Intent classification wrapper for BhashaIntent."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

import joblib

_REPO_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_MODEL_PATH = _REPO_ROOT / "models" / "intent_model.joblib"
_DEFAULT_META_PATH = _REPO_ROOT / "models" / "intent_meta.json"


class ModelMissingError(Exception):
    """Raised when the trained intent model artifact is missing."""


@dataclass
class IntentPrediction:
    intent: str
    top1: float
    margin: float
    top2_intent: str | None
    probs: dict[str, float]
    model_version: str


def format_classifier_input(normalized_text: str, language_pair: str) -> str:
    """Format normalized text with language-pair prefix expected by the classifier."""
    return f"__lp_{language_pair}__ {normalized_text}"


class IntentClassifier:
    """Loads the trained intent classifier and predicts calibrated class probabilities."""

    def __init__(
        self,
        model_path: str | Path = _DEFAULT_MODEL_PATH,
        meta_path: str | Path = _DEFAULT_META_PATH,
    ) -> None:
        self.model_path = Path(model_path)
        self.meta_path = Path(meta_path)
        if not self.model_path.exists():
            raise ModelMissingError(
                f"Intent model not found at {self.model_path}. Run train.py first."
            )

        self._pipeline = joblib.load(self.model_path)
        self.meta: dict[str, Any] = {}
        if self.meta_path.exists():
            with self.meta_path.open("r", encoding="utf-8") as fh:
                self.meta = json.load(fh)

        self.model_version: str = str(self.meta.get("model_version", "unknown"))
        self.classes: list[str] = [str(c) for c in self._pipeline.classes_]

    def predict(
        self,
        normalized_text: str,
        language_pair: str,
        excluded_intents: set[str] | None = None,
    ) -> IntentPrediction:
        """Predict intent probabilities, optionally zeroing out excluded intents and renormalizing."""
        model_input = format_classifier_input(normalized_text, language_pair)
        raw_probs = self._pipeline.predict_proba([model_input])[0]

        probs: dict[str, float] = {
            cls_name: float(prob) for cls_name, prob in zip(self.classes, raw_probs)
        }

        if excluded_intents:
            for intent_name in excluded_intents:
                if intent_name in probs:
                    probs[intent_name] = 0.0
            total = sum(probs.values())
            if total > 0.0:
                probs = {k: v / total for k, v in probs.items()}
            elif "UNKNOWN" in probs:
                probs = {k: (1.0 if k == "UNKNOWN" else 0.0) for k in probs}

        ranked = sorted(probs.items(), key=lambda item: item[1], reverse=True)
        top1_intent, top1_prob = ranked[0]
        top2_intent = ranked[1][0] if len(ranked) > 1 else None
        top2_prob = ranked[1][1] if len(ranked) > 1 else 0.0
        margin = float(top1_prob - top2_prob)

        return IntentPrediction(
            intent=top1_intent,
            top1=float(top1_prob),
            margin=margin,
            top2_intent=top2_intent,
            probs=probs,
            model_version=self.model_version,
        )
