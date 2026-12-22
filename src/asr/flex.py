"""IndicTranscribe-Flex ASR adapter using local Hugging Face snapshot."""

from __future__ import annotations

import importlib
import sys
import time
from pathlib import Path
from typing import Any

from huggingface_hub import snapshot_download

from src.asr.base import ASRError, ASRResult, BaseASRAdapter
from src.schemas import ErrorCode

_SUPPORTED_MODES = {"mixed", "native"}
_LANGUAGE_MAP = {
    "hi-en": "hi",
    "te-en": "te",
}


class IndicTranscribeFlexAdapter(BaseASRAdapter):
    """Adapter for bodhan-ai/indic-transcribe-flex with mixed/native witness modes."""

    def __init__(
        self,
        model_id: str = "bodhan-ai/indic-transcribe-flex",
        revision: str | None = None,
        device: str = "cpu",
    ) -> None:
        self.model_id = model_id
        self._revision = revision or None
        self.device = device
        self._snapshot_dir: str | None = None
        self._model: Any = None
        self._resolved_revision: str | None = self._revision

    def backend_name(self) -> str:
        return "flex"

    def model_label(self) -> str:
        return self.model_id

    def revision(self) -> str | None:
        return self._resolved_revision

    def supports_two_witness(self) -> bool:
        return True

    def _find_local_snapshot(self) -> str | None:
        """Return local Hugging Face snapshot directory if already cached."""
        try:
            snap = snapshot_download(
                repo_id=self.model_id,
                revision=self._revision,
                local_files_only=True,
            )
            if snap and Path(snap).is_dir():
                self._snapshot_dir = snap
                snap_name = Path(snap).name
                if len(snap_name) >= 7:
                    self._resolved_revision = self._revision or snap_name
                return snap
        except Exception:
            return None
        return None

    def is_ready(self) -> bool:
        """Return True only if the Flex snapshot is present locally."""
        if self._model is not None:
            return True
        return self._find_local_snapshot() is not None

    def _ensure_loaded(self) -> None:
        """Load IndicTranscribe from the local snapshot directory."""
        if self._model is not None:
            return

        snap = self._snapshot_dir or self._find_local_snapshot()
        if not snap:
            raise ASRError(
                ErrorCode.MODEL_MISSING,
                f"IndicTranscribe-Flex model '{self.model_id}' is not downloaded locally "
                "or access has not been granted on Hugging Face.",
            )

        snap_path = str(Path(snap).resolve())
        if snap_path not in sys.path:
            sys.path.insert(0, snap_path)

        try:
            # Try importing custom IndicTranscribe from the snapshot or installed package.
            cls = None
            for mod_name in ("indic_transcribe", "modeling_indic_transcribe", "model"):
                try:
                    mod = importlib.import_module(mod_name)
                    if hasattr(mod, "IndicTranscribe"):
                        cls = getattr(mod, "IndicTranscribe")
                        break
                except ImportError:
                    continue

            if cls is None:
                raise ImportError(
                    f"Could not locate IndicTranscribe class in snapshot '{snap_path}'."
                )

            if hasattr(cls, "from_pretrained"):
                self._model = cls.from_pretrained(snap_path, device=self.device)
            else:
                self._model = cls(snap_path, device=self.device)
        except ASRError:
            raise
        except Exception as exc:
            raise ASRError(
                ErrorCode.MODEL_MISSING,
                f"Failed to load IndicTranscribe-Flex from '{snap_path}': {exc}",
            ) from exc

    def transcribe(
        self,
        wav_path: str,
        language_pair: str,
        mode: str = "mixed",
    ) -> ASRResult:
        """Transcribe WAV audio using IndicTranscribe-Flex in 'mixed' or 'native' mode."""
        if mode not in _SUPPORTED_MODES:
            raise ASRError(
                ErrorCode.ASR_FAILED,
                f"Unsupported Flex mode '{mode}'. Expected one of {sorted(_SUPPORTED_MODES)}.",
            )
        if language_pair not in _LANGUAGE_MAP:
            raise ASRError(
                ErrorCode.ASR_FAILED,
                f"Unsupported language_pair '{language_pair}'. Expected one of {list(_LANGUAGE_MAP)}.",
            )

        self._ensure_loaded()
        lang = _LANGUAGE_MAP[language_pair]

        t0 = time.perf_counter()
        try:
            if hasattr(self._model, "transcribe"):
                output = self._model.transcribe(wav_path, language=lang, mode=mode)
            else:
                output = self._model(wav_path, language=lang, mode=mode)

            if isinstance(output, dict):
                transcript = str(output.get("text", "")).strip()
                raw_meta = dict(output)
            else:
                transcript = str(output).strip()
                raw_meta = {"raw_output": transcript}
        except ASRError:
            raise
        except Exception as exc:
            raise ASRError(
                ErrorCode.ASR_FAILED,
                f"IndicTranscribe-Flex transcription failed: {exc}",
            ) from exc

        latency_ms = (time.perf_counter() - t0) * 1000.0
        return ASRResult(
            text=transcript,
            language=lang,
            mode=mode,
            backend=self.backend_name(),
            model_id=self.model_label(),
            revision=self.revision(),
            latency_ms=latency_ms,
            raw_metadata=raw_meta,
        )
