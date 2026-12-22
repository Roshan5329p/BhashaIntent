"""ASR adapter factory and public exports."""

from __future__ import annotations

import os

from src.asr.base import ASRError, ASRResult, BaseASRAdapter
from src.asr.flex import IndicTranscribeFlexAdapter
from src.asr.whisper import WhisperASRAdapter

__all__ = [
    "ASRError",
    "ASRResult",
    "BaseASRAdapter",
    "IndicTranscribeFlexAdapter",
    "WhisperASRAdapter",
    "create_asr_adapter",
]


def _build_flex_adapter() -> IndicTranscribeFlexAdapter:
    model_id = os.getenv("BHASHA_FLEX_MODEL", "bodhan-ai/indic-transcribe-flex")
    revision = os.getenv("BHASHA_FLEX_REVISION") or None
    device = os.getenv("BHASHA_DEVICE", "cpu")
    return IndicTranscribeFlexAdapter(
        model_id=model_id,
        revision=revision,
        device=device,
    )


def _build_whisper_adapter() -> WhisperASRAdapter:
    model_size = os.getenv("BHASHA_WHISPER_MODEL", "small")
    device = os.getenv("BHASHA_DEVICE", "cpu")
    compute_type = os.getenv("BHASHA_COMPUTE_TYPE", "int8")
    return WhisperASRAdapter(
        model_size=model_size,
        device=device,
        compute_type=compute_type,
    )


def create_asr_adapter(backend: str | None = None) -> BaseASRAdapter:
    """Create the configured ASR adapter.

    Reads ``BHASHA_ASR_BACKEND`` (default ``"auto"``) when ``backend`` is None.
    In ``"auto"`` mode, selects IndicTranscribe-Flex only if its local snapshot
    is already ready; otherwise falls back to Whisper.
    """
    selected = (backend or os.getenv("BHASHA_ASR_BACKEND", "auto")).strip().lower()

    if selected == "flex":
        return _build_flex_adapter()
    if selected == "whisper":
        return _build_whisper_adapter()
    if selected == "auto":
        flex = _build_flex_adapter()
        if flex.is_ready():
            return flex
        return _build_whisper_adapter()

    raise ValueError(
        f"Unsupported ASR backend '{selected}'. Expected 'auto', 'whisper', or 'flex'."
    )
