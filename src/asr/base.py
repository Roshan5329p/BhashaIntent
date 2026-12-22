"""Base ASR adapter interface, result dataclass, and error types."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from src.schemas import ErrorCode


class ASRError(Exception):
    """Structured error raised by ASR adapters."""

    def __init__(self, code: ErrorCode, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass
class ASRResult:
    """Output of a single ASR transcription call."""

    text: str
    language: str
    mode: str
    backend: str
    model_id: str
    revision: str | None
    latency_ms: float
    raw_metadata: dict[str, Any] = field(default_factory=dict)


class BaseASRAdapter(ABC):
    """Abstract base class for BhashaIntent ASR backends."""

    @abstractmethod
    def transcribe(
        self,
        wav_path: str,
        language_pair: str,
        mode: str = "mixed",
    ) -> ASRResult:
        """Transcribe a 16 kHz mono WAV file."""

    @abstractmethod
    def is_ready(self) -> bool:
        """Return True if the backend model is available locally or loaded."""

    @abstractmethod
    def supports_two_witness(self) -> bool:
        """Return True if the backend supports both mixed and native witness modes."""

    @abstractmethod
    def backend_name(self) -> str:
        """Return short backend identifier (e.g. 'whisper', 'flex')."""

    @abstractmethod
    def model_label(self) -> str:
        """Return human-readable model identifier."""

    @abstractmethod
    def revision(self) -> str | None:
        """Return model revision/commit SHA if applicable."""
