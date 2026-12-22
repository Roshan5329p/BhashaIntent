"""Train BhashaIntent intent classifier on data/train_text.jsonl.

Note: Cross-validation metrics on train_text.jsonl are strictly
`synthetic_text_cv_only` and must NEVER be reported as speech test accuracy.
Human speech evaluation requires real clips in data/dev.jsonl and data/test.jsonl.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import sys
from typing import Any

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline

_REPO_ROOT = Path(__file__).resolve().parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from src.intent import format_classifier_input
from src.normalize import normalize_text

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger("bhashaintent.train")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if not path.exists() or path.stat().st_size == 0:
        return records
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def _build_features(records: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    texts: list[str] = []
    labels: list[str] = []
    for rec in records:
        norm = normalize_text(rec["transcript"]).normalized_text
        texts.append(format_classifier_input(norm, rec["language_pair"]))
        labels.append(rec["intent"])
    return texts, labels


def _make_candidate_1() -> Pipeline:
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(2, 5),
                    sublinear_tf=True,
                    min_df=1,
                ),
            ),
            (
                "clf",
                LogisticRegression(
                    C=4.0,
                    max_iter=1000,
                    class_weight="balanced",
                ),
            ),
        ]
    )


def _try_candidate_2(
    texts: list[str],
    labels: list[str],
    cv: StratifiedKFold,
    compare_e5: bool,
) -> tuple[float | None, Any | None]:
    if not compare_e5:
        logger.info("Candidate 2 (intfloat/multilingual-e5-small) skipped (pass --compare-e5 to enable).")
        return None, None
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore[import-not-found]
    except ImportError:
        logger.info(
            "Candidate 2 (intfloat/multilingual-e5-small) skipped: sentence_transformers is not installed."
        )
        return None, None

    logger.info("Evaluating Candidate 2: intfloat/multilingual-e5-small + LogisticRegression...")
    embedder = SentenceTransformer("intfloat/multilingual-e5-small")
    prefixed = [f"query: {t}" for t in texts]
    embeddings = embedder.encode(prefixed, normalize_embeddings=True, show_progress_bar=False)
    clf = LogisticRegression(C=4.0, max_iter=1000, class_weight="balanced")
    preds = cross_val_predict(clf, embeddings, labels, cv=cv)
    macro_f1 = float(f1_score(labels, preds, average="macro"))
    logger.info("Candidate 2 synthetic_text_cv_only macro_f1=%.4f", macro_f1)
    clf.fit(embeddings, labels)
    return macro_f1, (embedder, clf)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train BhashaIntent intent classifier.")
    parser.add_argument(
        "--train-path",
        type=Path,
        default=_REPO_ROOT / "data" / "train_text.jsonl",
    )
    parser.add_argument(
        "--dev-path",
        type=Path,
        default=_REPO_ROOT / "data" / "dev.jsonl",
    )
    parser.add_argument(
        "--model-dir",
        type=Path,
        default=_REPO_ROOT / "models",
    )
    parser.add_argument(
        "--compare-e5",
        action="store_true",
        help="Optionally compare Candidate 2 (intfloat/multilingual-e5-small) if sentence_transformers is installed.",
    )
    args = parser.parse_args()

    if not args.train_path.exists():
        raise FileNotFoundError(f"Training data not found: {args.train_path}")

    train_sha256 = _sha256_file(args.train_path)
    train_records = _load_jsonl(args.train_path)
    if not train_records:
        raise ValueError(f"Training data is empty: {args.train_path}")

    X_train, y_train = _build_features(train_records)
    logger.info("Loaded %d training records (sha256=%s)", len(X_train), train_sha256[:12])

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    cand1 = _make_candidate_1()
    cv_preds = cross_val_predict(cand1, X_train, y_train, cv=cv)
    cand1_f1 = float(f1_score(y_train, cv_preds, average="macro"))
    logger.info("Candidate 1 (TF-IDF char_wb 2-5 + LogReg) synthetic_text_cv_only macro_f1=%.4f", cand1_f1)

    _try_candidate_2(X_train, y_train, cv, args.compare_e5)

    # Fit selected Candidate 1 on full train_text.jsonl
    cand1.fit(X_train, y_train)

    dev_records = _load_jsonl(args.dev_path)
    human_dev_records = [r for r in dev_records if r.get("source") == "human"]
    dev_macro_f1: float | str = "pending"
    if human_dev_records:
        X_dev, y_dev = _build_features(human_dev_records)
        dev_preds = cand1.predict(X_dev)
        dev_macro_f1 = float(f1_score(y_dev, dev_preds, average="macro"))
        logger.info("Human dev evaluation (%d clips) macro_f1=%.4f", len(X_dev), dev_macro_f1)
    else:
        logger.info("No human dev clips found in %s; dev_human_macro_f1=pending", args.dev_path)

    args.model_dir.mkdir(parents=True, exist_ok=True)
    model_path = args.model_dir / "intent_model.joblib"
    meta_path = args.model_dir / "intent_meta.json"

    joblib.dump(cand1, model_path)

    meta = {
        "model_version": "intent-tfidf-v1.0",
        "candidate": "candidate_1_tfidf_char_wb_logreg",
        "train_data_sha256": train_sha256,
        "classes": [str(c) for c in cand1.classes_],
        "num_train_samples": len(X_train),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "synthetic_cv_macro_f1": round(cand1_f1, 6),
        "eval_scope": "synthetic_text_cv_only",
        "dev_human_macro_f1": dev_macro_f1,
    }
    with meta_path.open("w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)

    logger.info("Saved model to %s and metadata to %s", model_path, meta_path)


if __name__ == "__main__":
    main()
