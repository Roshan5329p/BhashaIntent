"""Audio decoding, validation, and pre-ASR silence detection for BhashaIntent."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import imageio_ffmpeg
import numpy as np
import soundfile as sf

from src.schemas import ErrorCode

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MIN_DURATION_S = 0.4
MAX_DURATION_S = 20.0
TARGET_SR = 16000

_FRAME_DURATION_S = 0.020
_FRAME_SAMPLES = int(TARGET_SR * _FRAME_DURATION_S)  # 320 samples at 16 kHz
_MIN_OVERALL_RMS = 0.004
_FRAME_ACTIVE_RMS = 0.008
_MIN_ACTIVE_RATIO = 0.05
_MIN_VOICED_DURATION_S = 0.08
_FFMPEG_TIMEOUT_S = 15

_ALLOWED_EXTENSIONS = {".webm", ".ogg", ".wav", ".mp3", ".m4a", ".flac"}


class AudioProcessingError(Exception):
    """Structured error raised when audio decoding or validation fails."""

    def __init__(self, code: ErrorCode, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass
class DecodedAudio:
    """Decoded mono 16 kHz PCM audio and validation metrics."""

    wav_path: str
    samples: np.ndarray
    duration_s: float
    rms: float
    active_ratio: float
    decode_ms: float
    sample_rate: int = TARGET_SR

    def cleanup(self) -> None:
        """Delete the temporary WAV file safely if it exists."""
        if self.wav_path:
            try:
                os.remove(self.wav_path)
            except OSError:
                pass


def _resolve_ffmpeg() -> str:
    """Locate ffmpeg binary from PATH or imageio_ffmpeg fallback."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        return ffmpeg_bin
    try:
        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        if ffmpeg_bin and os.path.isfile(ffmpeg_bin):
            return ffmpeg_bin
    except Exception as exc:
        raise AudioProcessingError(
            ErrorCode.INVALID_AUDIO,
            f"ffmpeg is unavailable for audio decoding: {exc}",
        ) from exc
    raise AudioProcessingError(
        ErrorCode.INVALID_AUDIO,
        "ffmpeg executable not found.",
    )


def _safe_remove(path: str | None) -> None:
    """Remove a file path if it exists, ignoring OS errors."""
    if path:
        try:
            os.remove(path)
        except OSError:
            pass


def decode_and_validate_audio(
    audio_bytes: bytes,
    filename: str = "audio.wav",
    retain_path: str | None = None,
) -> DecodedAudio:
    """Decode uploaded/recorded audio bytes to 16 kHz mono PCM WAV and validate.

    Args:
        audio_bytes: Raw audio payload in any ffmpeg-supported format.
        filename: Original filename used to infer container extension.
        retain_path: Optional output WAV path to keep. When None, a temporary
            WAV file is created and the caller is responsible for calling
            ``DecodedAudio.cleanup()``.

    Returns:
        DecodedAudio with float32 mono 16 kHz samples and signal metrics.

    Raises:
        AudioProcessingError: With ErrorCode INVALID_AUDIO, TOO_SHORT,
            TOO_LONG, or SILENCE.
    """
    t0 = time.perf_counter()

    if not audio_bytes:
        raise AudioProcessingError(
            ErrorCode.INVALID_AUDIO,
            "Audio payload is empty.",
        )

    if len(audio_bytes) > MAX_UPLOAD_BYTES:
        raise AudioProcessingError(
            ErrorCode.INVALID_AUDIO,
            f"Audio exceeds maximum allowed size of {MAX_UPLOAD_BYTES} bytes.",
        )

    ffmpeg_exe = _resolve_ffmpeg()
    ext = Path(filename or "audio.wav").suffix.lower()
    if ext not in _ALLOWED_EXTENSIONS:
        ext = ".bin"

    in_path: str | None = None
    out_wav_path: str | None = None
    cleanup_out_on_error = retain_path is None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as in_tmp:
            in_tmp.write(audio_bytes)
            in_path = in_tmp.name

        if retain_path is not None:
            Path(retain_path).parent.mkdir(parents=True, exist_ok=True)
            out_wav_path = str(retain_path)
        else:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as out_tmp:
                out_wav_path = out_tmp.name

        cmd = [
            ffmpeg_exe,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            in_path,
            "-ac",
            "1",
            "-ar",
            str(TARGET_SR),
            "-c:a",
            "pcm_s16le",
            out_wav_path,
        ]

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=_FFMPEG_TIMEOUT_S,
            )
        except subprocess.TimeoutExpired as exc:
            raise AudioProcessingError(
                ErrorCode.INVALID_AUDIO,
                f"Audio decoding timed out after {_FFMPEG_TIMEOUT_S}s.",
            ) from exc
        except OSError as exc:
            raise AudioProcessingError(
                ErrorCode.INVALID_AUDIO,
                f"Failed to invoke ffmpeg for audio decoding: {exc}",
            ) from exc

        if proc.returncode != 0:
            stderr_msg = (proc.stderr or "").strip()
            detail = f": {stderr_msg}" if stderr_msg else ""
            raise AudioProcessingError(
                ErrorCode.INVALID_AUDIO,
                f"Could not decode audio file{detail}",
            )

        try:
            samples, sr = sf.read(out_wav_path, dtype="float32", always_2d=False)
        except Exception as exc:
            raise AudioProcessingError(
                ErrorCode.INVALID_AUDIO,
                f"Decoded WAV could not be read: {exc}",
            ) from exc

        samples = np.asarray(samples, dtype=np.float32)
        if samples.ndim > 1:
            samples = np.mean(samples, axis=1, dtype=np.float32)

        if sr <= 0 or samples.size == 0:
            raise AudioProcessingError(
                ErrorCode.TOO_SHORT,
                "Audio contains no samples.",
            )

        duration_s = float(samples.size / sr)
        if duration_s < MIN_DURATION_S:
            raise AudioProcessingError(
                ErrorCode.TOO_SHORT,
                f"Audio is too short ({duration_s:.2f}s). Minimum duration is {MIN_DURATION_S}s.",
            )
        if duration_s > MAX_DURATION_S:
            raise AudioProcessingError(
                ErrorCode.TOO_LONG,
                f"Audio is too long ({duration_s:.2f}s). Maximum duration is {MAX_DURATION_S}s.",
            )

        overall_rms = float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))
        n_frames = samples.size // _FRAME_SAMPLES
        if n_frames > 0:
            framed = samples[: n_frames * _FRAME_SAMPLES].reshape(n_frames, _FRAME_SAMPLES)
            frame_rms = np.sqrt(np.mean(np.square(framed, dtype=np.float64), axis=1))
            active_frames = int(np.sum(frame_rms >= _FRAME_ACTIVE_RMS))
            active_ratio = float(active_frames / n_frames)
            voiced_duration_s = active_frames * _FRAME_DURATION_S
        else:
            active_ratio = 0.0
            voiced_duration_s = 0.0

        if (
            overall_rms < _MIN_OVERALL_RMS
            or active_ratio < _MIN_ACTIVE_RATIO
            or voiced_duration_s < _MIN_VOICED_DURATION_S
        ):
            raise AudioProcessingError(
                ErrorCode.SILENCE,
                "No speech detected (silence or very low volume). Please speak clearly into the microphone.",
            )

        decode_ms = (time.perf_counter() - t0) * 1000.0
        cleanup_out_on_error = False
        return DecodedAudio(
            wav_path=out_wav_path,
            samples=samples,
            duration_s=duration_s,
            rms=overall_rms,
            active_ratio=active_ratio,
            decode_ms=decode_ms,
            sample_rate=int(sr),
        )
    except AudioProcessingError:
        if cleanup_out_on_error:
            _safe_remove(out_wav_path)
        raise
    except Exception as exc:
        if cleanup_out_on_error:
            _safe_remove(out_wav_path)
        raise AudioProcessingError(
            ErrorCode.INVALID_AUDIO,
            f"Unexpected audio processing failure: {exc}",
        ) from exc
    finally:
        _safe_remove(in_path)
