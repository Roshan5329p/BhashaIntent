"""FastAPI entrypoint for BhashaIntent (Stage 1 skeleton; wired in Stage 3)."""

from __future__ import annotations

import os
from fastapi import FastAPI

from src.schemas import HealthResponse

app = FastAPI(title="BhashaIntent", version="0.1.0")


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="degraded",
        ready=False,
        asr_backend=os.getenv("BHASHA_ASR_BACKEND", "auto"),
        asr_model=os.getenv("BHASHA_WHISPER_MODEL", "small"),
        asr_revision=None,
        intent_model_version=None,
        two_witness_supported=False,
        device=os.getenv("BHASHA_DEVICE", "cpu"),
    )
