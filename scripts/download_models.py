"""Download and verify ASR model weights for BhashaIntent."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from huggingface_hub import HfApi, snapshot_download


def download_whisper(
    model_size: str,
    device: str = "cpu",
    compute_type: str = "int8",
    download_root: str | None = None,
) -> None:
    """Download faster-whisper model weights into local cache."""
    from faster_whisper import WhisperModel

    print(f"[whisper] Downloading/verifying model='{model_size}' (device={device}, compute_type={compute_type})...")
    WhisperModel(
        model_size,
        device=device,
        compute_type=compute_type,
        download_root=download_root,
        local_files_only=False,
    )
    print(f"[whisper] Model '{model_size}' is ready.")


def download_flex(
    model_id: str,
    revision: str | None = None,
    manifest_path: Path = Path("models/flex_manifest.json"),
) -> None:
    """Check Hugging Face auth, download IndicTranscribe-Flex, and write manifest."""
    token = os.getenv("HF_TOKEN") or None
    api = HfApi(token=token)

    try:
        user_info = api.whoami()
        username = user_info.get("name") or user_info.get("fullname") or "authenticated-user"
        print(f"[flex] Authenticated to Hugging Face as '{username}'.")
    except Exception as exc:
        print(
            "[flex] ERROR: Hugging Face authentication required for gated model "
            f"'{model_id}'. Set HF_TOKEN or run `huggingface-cli login`. Details: {exc}",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc

    print(f"[flex] Downloading snapshot for '{model_id}' (revision={revision or 'main'})...")
    snapshot_dir = snapshot_download(
        repo_id=model_id,
        revision=revision,
        token=token,
        local_files_only=False,
    )

    info = api.model_info(repo_id=model_id, revision=revision)
    resolved_sha = getattr(info, "sha", None) or Path(snapshot_dir).name

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "model_id": model_id,
        "requested_revision": revision,
        "resolved_sha": resolved_sha,
        "snapshot_path": str(Path(snapshot_dir).resolve()),
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    manifest_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"[flex] Snapshot downloaded (sha={resolved_sha}). Manifest written to {manifest_path}.")


def download_nllb(model_id: str = "facebook/nllb-200-distilled-600M") -> None:
    """Download/verify facebook/nllb-200-distilled-600M for local offline translation."""
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    print(f"[nllb] Downloading/verifying '{model_id}'...")
    AutoTokenizer.from_pretrained(model_id)
    AutoModelForSeq2SeqLM.from_pretrained(model_id)
    print(f"[nllb] Model '{model_id}' is ready.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Download BhashaIntent ASR/MT models.")
    parser.add_argument(
        "--backend",
        choices=["whisper", "flex", "nllb", "all"],
        default="whisper",
        help="Which model backend(s) to download.",
    )
    parser.add_argument(
        "--whisper-model",
        default=os.getenv("BHASHA_WHISPER_MODEL", "small"),
        help="faster-whisper model size or path (default: small).",
    )
    parser.add_argument(
        "--flex-model",
        default=os.getenv("BHASHA_FLEX_MODEL", "bodhan-ai/indic-transcribe-flex"),
        help="Hugging Face repo ID for IndicTranscribe-Flex.",
    )
    parser.add_argument(
        "--flex-revision",
        default=os.getenv("BHASHA_FLEX_REVISION") or None,
        help="Optional git revision/SHA for IndicTranscribe-Flex.",
    )
    parser.add_argument(
        "--device",
        default=os.getenv("BHASHA_DEVICE", "cpu"),
        help="Target device for Whisper model check (default: cpu).",
    )
    parser.add_argument(
        "--compute-type",
        default=os.getenv("BHASHA_COMPUTE_TYPE", "int8"),
        help="CTranslate2 compute type for Whisper (default: int8).",
    )
    parser.add_argument(
        "--download-root",
        default=None,
        help="Optional custom cache directory for Whisper.",
    )
    args = parser.parse_args()

    if args.backend in ("whisper", "all"):
        download_whisper(
            model_size=args.whisper_model,
            device=args.device,
            compute_type=args.compute_type,
            download_root=args.download_root,
        )

    if args.backend in ("flex", "all"):
        download_flex(
            model_id=args.flex_model,
            revision=args.flex_revision,
        )

    if args.backend in ("nllb", "all"):
        download_nllb(os.getenv("BHASHA_NLLB_MODEL", "facebook/nllb-200-distilled-600M"))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
