"""Tests for general-purpose Hindi/Telugu/English translation and selective transliteration."""

from __future__ import annotations

import io
import wave
from typing import Any

from fastapi.testclient import TestClient
import pytest

import app as app_module
from src.asr.base import ASRResult
from src.transliterate import transliterate_roman_preserving_english


def _silent_wav(dur_s: float = 1.0, sr: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"\x00\x00" * int(sr * dur_s))
    return buf.getvalue()


def test_selective_transliteration_preserves_english_and_ids(monkeypatch: pytest.MonkeyPatch):
    """English words and alphanumeric IDs stay untouched while Roman Hindi/Telugu transliterate."""
    monkeypatch.setattr(
        "src.transliterate._inputtools_batch",
        lambda words, lang: {"mera": "मेरा", "aaj": "आज", "mein": "में", "gaya": "गया"},
    )
    out, preserved, _ = transliterate_roman_preserving_english(
        "Mera laptop aaj office meeting mein freeze ho gaya APP-0042",
        "hi",
    )
    assert "मेरा" in out
    assert "laptop" in out
    assert "office" in out
    assert "meeting" in out
    assert "APP-0042" in out
    assert "laptop" in preserved
    assert "meeting" in preserved


def test_translate_text_endpoint_is_independent_of_classifier():
    client = TestClient(app_module.app)
    r = client.post(
        "/api/translate-text",
        json={
            "text": "My college exam is tomorrow, and I am really nervous.",
            "source_lang": "en",
            "target_lang": "hi",
        },
    )
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "ok"
    assert d["target_lang"] == "hi"
    assert d["translated_text"]
    assert "intent" not in d


def test_translate_audio_rejects_silence():
    client = TestClient(app_module.app)
    r = client.post(
        "/api/translate-audio",
        files={"audio": ("silence.wav", _silent_wav(), "audio/wav")},
        data={"source_lang": "auto", "target_lang": "en", "input_type": "upload"},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "error"
    assert d["error"]["code"] == "SILENCE"


def test_translate_audio_with_mocked_asr(monkeypatch: pytest.MonkeyPatch):
    def _fake_transcribe(wav_path: str, language_pair: str = "auto", mode: str = "mixed") -> ASRResult:
        return ASRResult(
            text="నాకు ఈరోజు ఆఫీస్‌లో చాలా పని ఉంది.",
            language="te",
            mode=mode,
            backend="mock",
            model_id="mock",
            revision=None,
            latency_ms=5.0,
        )

    def _fake_decode(audio_bytes: bytes, filename: str = "audio.wav"):
        class _Dummy:
            wav_path = "dummy.wav"
            def cleanup(self) -> None:
                return None
        return _Dummy()

    monkeypatch.setattr(app_module, "decode_and_validate_audio", _fake_decode)
    monkeypatch.setattr(app_module.pipeline.asr_adapter, "transcribe", _fake_transcribe)

    client = TestClient(app_module.app)
    r = client.post(
        "/api/translate-audio",
        files={"audio": ("speech.wav", b"RIFFfake", "audio/wav")},
        data={"source_lang": "auto", "target_lang": "en", "input_type": "microphone"},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "ok"
    assert d["original_text"] == "నాకు ఈరోజు ఆఫీస్‌లో చాలా పని ఉంది."
    assert d["translated_text"]
    assert "office" in d["translated_text"].lower() or "work" in d["translated_text"].lower()
