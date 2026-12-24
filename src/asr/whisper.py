"""Whisper ASR adapter backed by faster-whisper."""

from __future__ import annotations

import os
import time
from typing import Any

from src.asr.base import ASRError, ASRResult, BaseASRAdapter
from src.schemas import ErrorCode

_LANGUAGE_MAP: dict[str, str | None] = {
    "hi-en": "hi",
    "te-en": "te",
    "hi": "hi",
    "te": "te",
    "en": "en",
    "auto": None,
}


class WhisperASRAdapter(BaseASRAdapter):
    """faster-whisper adapter for Hindi-English and Telugu-English speech."""

    def __init__(
        self,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        local_files_only: bool = False,
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.local_files_only = local_files_only
        self._model: Any = None

    def backend_name(self) -> str:
        return "whisper"

    def model_label(self) -> str:
        return f"faster-whisper-{self.model_size}"

    def revision(self) -> str | None:
        return None

    def supports_two_witness(self) -> bool:
        return False

    def is_ready(self) -> bool:
        """Check whether the Whisper model is loaded or cached locally."""
        if self._model is not None:
            return True
        if os.path.isdir(self.model_size):
            return True
        try:
            from faster_whisper.utils import download_model

            download_model(self.model_size, local_files_only=True)
            return True
        except Exception:
            return False

    def ensure_loaded(self) -> None:
        """Lazy-load faster_whisper.WhisperModel on first use."""
        if self._model is not None:
            return
        try:
            from faster_whisper import WhisperModel

            cpu_threads = int(os.getenv("BHASHA_WHISPER_CPU_THREADS", "0"))
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
                cpu_threads=cpu_threads,
                num_workers=1,
                local_files_only=self.local_files_only,
            )
        except Exception as exc:
            msg = str(exc)
            lower = msg.lower()
            if (
                isinstance(exc, FileNotFoundError)
                or "local" in lower
                or "not found" in lower
                or "cannot find" in lower
                or "download" in lower
                or "connection" in lower
                or "offline" in lower
                or "404" in lower
            ):
                raise ASRError(
                    ErrorCode.MODEL_MISSING,
                    f"Whisper model '{self.model_size}' is missing or could not be downloaded: {msg}",
                ) from exc
            raise ASRError(
                ErrorCode.MODEL_MISSING,
                f"Failed to load Whisper model '{self.model_size}': {msg}",
            ) from exc

    def transcribe(
        self,
        wav_path: str,
        language_pair: str,
        mode: str = "mixed",
    ) -> ASRResult:
        """Transcribe WAV audio using faster-whisper with raw transcript preserved."""
        if language_pair not in _LANGUAGE_MAP:
            raise ASRError(
                ErrorCode.ASR_FAILED,
                f"Unsupported language_pair '{language_pair}'. Expected one of {list(_LANGUAGE_MAP)}.",
            )

        self.ensure_loaded()
        lang = _LANGUAGE_MAP[language_pair]

        t0 = time.perf_counter()
        beam_size = max(1, int(os.getenv("BHASHA_WHISPER_BEAM_SIZE", "5")))
        try:
            transcribe_kwargs: dict[str, Any] = {
                "task": "transcribe",
                "vad_filter": False,
                "beam_size": beam_size,
            }
            if lang is not None:
                transcribe_kwargs["language"] = lang
            segments, info = self._model.transcribe(wav_path, **transcribe_kwargs)
            transcript = " ".join(
                seg.text.strip() for seg in segments if getattr(seg, "text", "").strip()
            ).strip()
        except ASRError:
            raise
        except Exception as exc:
            raise ASRError(
                ErrorCode.ASR_FAILED,
                f"Whisper transcription failed: {exc}",
            ) from exc

        latency_ms = (time.perf_counter() - t0) * 1000.0
        raw_metadata = {
            "detected_language": getattr(info, "language", lang),
            "language_probability": getattr(info, "language_probability", None),
            "duration": getattr(info, "duration", None),
            "beam_size": beam_size,
            "vad_filter": False,
        }
        return ASRResult(
            text=transcript,
            language=lang,
            mode=mode,
            backend=self.backend_name(),
            model_id=self.model_label(),
            revision=self.revision(),
            latency_ms=latency_ms,
            raw_metadata=raw_metadata,
        )
