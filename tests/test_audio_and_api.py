"""Tests for audio validation, API endpoints, error paths, concurrency, and Whisper readiness."""

from __future__ import annotations

import io
import os
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

os.environ["BHASHA_DISABLE_RATE_LIMIT"] = "1"
import app as app_module  # noqa: E402
from src.asr.base import ASRError  # noqa: E402
from src.schemas import ErrorCode  # noqa: E402

client = TestClient(app_module.app)


def _make_wav_bytes(duration_s: float, freq_hz: float = 0.0, amp: float = 0.0, sr: int = 16000) -> bytes:
    n = int(duration_s * sr)
    t = np.linspace(0, duration_s, n, endpoint=False)
    samples = (amp * np.sin(2 * np.pi * freq_hz * t)).astype(np.float32) if amp > 0 else np.zeros(n, dtype=np.float32)
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def test_health_and_examples():
    r_index = client.get("/")
    assert r_index.status_code == 200
    assert client.get("/web/styles.css").status_code == 200
    assert client.get("/web/app.js").status_code == 200

    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["intent_model_version"] is not None

    ex = client.get("/api/examples")
    assert ex.status_code == 200
    assert len(ex.json()["examples"]) >= 8


def test_audio_error_paths():
    # Silence
    sil_wav = _make_wav_bytes(1.5, amp=0.0)
    r_sil = client.post(
        "/api/predict",
        files={"audio": ("silence.wav", sil_wav, "audio/wav")},
        data={"language_pair": "hi-en"},
    )
    assert r_sil.status_code == 200
    assert r_sil.json()["status"] == "error"
    assert r_sil.json()["error"]["code"] == "SILENCE"

    # Too short
    short_wav = _make_wav_bytes(0.15, freq_hz=440.0, amp=0.2)
    r_short = client.post(
        "/api/predict",
        files={"audio": ("short.wav", short_wav, "audio/wav")},
        data={"language_pair": "hi-en"},
    )
    assert r_short.json()["error"]["code"] == "TOO_SHORT"

    # Too long
    long_wav = _make_wav_bytes(21.0, freq_hz=440.0, amp=0.2)
    r_long = client.post(
        "/api/predict",
        files={"audio": ("long.wav", long_wav, "audio/wav")},
        data={"language_pair": "hi-en"},
    )
    assert r_long.json()["error"]["code"] == "TOO_LONG"

    # Malformed file
    r_bad = client.post(
        "/api/predict",
        files={"audio": ("bad.wav", b"NOT_AUDIO_BYTES_12345", "audio/wav")},
        data={"language_pair": "te-en"},
    )
    assert r_bad.json()["error"]["code"] == "INVALID_AUDIO"


def test_simulate_requires_confirmation_and_validates():
    # Unconfirmed consequential action must be refused
    r_refuse = client.post(
        "/api/simulate",
        json={"intent": "PAY_BILL", "slots": {"service": "water", "consumer_id": "004521"}, "confirmed": False},
    )
    assert r_refuse.status_code == 400
    assert r_refuse.json()["detail"]["code"] == "CONFIRMATION_REQUIRED"

    # Confirmed consequential action succeeds with SIMULATED receipt
    r_ok = client.post(
        "/api/simulate",
        json={"intent": "PAY_BILL", "slots": {"service": "water", "consumer_id": "004521"}, "confirmed": True},
    )
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["simulated"] is True
    assert body["label"] == "SIMULATED"
    assert body["slots"]["consumer_id"] == "004521"


def test_forced_asr_failure_and_missing_model():
    orig_asr = app_module.pipeline.asr_adapter
    orig_clf = app_module.pipeline.classifier
    orig_neural = app_module.pipeline.neural_nlu

    class _FailingASR:
        def transcribe(self, *args, **kwargs):
            raise ASRError(ErrorCode.ASR_FAILED, "Simulated ASR failure")

        def is_ready(self):
            return True

        def supports_two_witness(self):
            return False

        def backend_name(self):
            return "mock"

        def model_label(self):
            return "mock"

        def revision(self):
            return None

    try:
        app_module.pipeline.asr_adapter = _FailingASR()
        tone_wav = _make_wav_bytes(1.2, freq_hz=440.0, amp=0.2)
        r = client.post(
            "/api/predict",
            files={"audio": ("tone.wav", tone_wav, "audio/wav")},
            data={"language_pair": "hi-en"},
        )
        assert r.json()["status"] == "error"
        assert r.json()["error"]["code"] == "ASR_FAILED"

        app_module.pipeline.classifier = None
        app_module.pipeline.neural_nlu = None
        r_missing = client.post("/api/predict-text", json={"text": "Water bill check karo", "language_pair": "hi-en"})
        assert r_missing.json()["status"] == "error"
        assert r_missing.json()["error"]["code"] == "MODEL_MISSING"
    finally:
        app_module.pipeline.asr_adapter = orig_asr
        app_module.pipeline.classifier = orig_clf
        app_module.pipeline.neural_nlu = orig_neural


def test_repeated_and_concurrent_text_requests():
    def _call(i: int):
        resp = client.post(
            "/api/predict-text",
            json={
                "text": "Na electricity bill amount check cheyyi, consumer number 4521",
                "language_pair": "te-en",
                "reference_date": "2026-12-23",
            },
        )
        return resp.status_code, resp.json()["status"], resp.json()["intent"]

    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(_call, range(8)))
    assert all(code == 200 and st == "ready" and intent == "CHECK_BILL" for code, st, intent in results)


CONSENTED_FIXTURE = Path("data/fixtures/consented/sample_hi_en.wav")


@pytest.mark.skipif(not CONSENTED_FIXTURE.exists(), reason="No consented human audio fixture present yet")
def test_end_to_end_consented_human_audio():
    r = client.post(
        "/api/predict",
        files={"audio": (CONSENTED_FIXTURE.name, CONSENTED_FIXTURE.read_bytes(), "audio/wav")},
        data={"language_pair": "hi-en"},
    )
    assert r.status_code == 200
    assert r.json()["status"] in {"ready", "confirm", "clarify", "unknown"}
