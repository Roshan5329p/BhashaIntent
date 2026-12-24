"""FastAPI application for BhashaIntent."""

from __future__ import annotations

import json
import os
import re
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import yaml
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from src.asr import ASRError
from src.audio import AudioProcessingError, MAX_UPLOAD_BYTES, decode_and_validate_audio
from src.general_translator import translate_general
from src.pipeline import BhashaPipeline
from src.schemas import (
    ConversationContext,
    ErrorCode,
    ErrorDetail,
    HealthResponse,
    LanguagePairInfo,
    PredictResponse,
    PredictTextRequest,
    SimulateRequest,
    SimulateResponse,
    StatusEnum,
    TimingsMs,
    TranslateResponse,
    TranslateTextRequest,
)

ROOT_DIR = Path(__file__).resolve().parent
WEB_DIR = ROOT_DIR / "web"
SAMPLE_PATH = ROOT_DIR / "data" / "sample.jsonl"
SCHEMA_PATH = ROOT_DIR / "config" / "schema.yaml"

with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
    SCHEMA_CFG = yaml.safe_load(f)


class SlidingWindowRateLimiter:
    """Simple in-memory per-IP sliding-window rate limiter."""

    def __init__(self, max_requests: int = 30, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        if self.max_requests <= 0:
            return True
        now = time.monotonic()
        q = self._hits[key]
        cutoff = now - self.window_seconds
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= self.max_requests:
            return False
        q.append(now)
        return True


def _get_rate_limiter() -> SlidingWindowRateLimiter:
    limit = int(os.getenv("BHASHA_RATE_LIMIT_PER_MIN", "30"))
    return SlidingWindowRateLimiter(max_requests=limit, window_seconds=60)


rate_limiter = _get_rate_limiter()
pipeline = BhashaPipeline()

app = FastAPI(title="BhashaIntent", version="1.0.0")

_cors_raw = os.getenv("BHASHA_CORS_ORIGINS", "").strip()
_cors_regex: str | None = None
if not _cors_raw:
    _allow_origins = [
        "https://bhashaintent.pages.dev",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ]
    _cors_regex = r"^https://([a-z0-9-]+\.)?bhashaintent\.pages\.dev$"
elif _cors_raw == "*":
    _allow_origins = ["*"]
else:
    _allow_origins = [o.strip() for o in _cors_raw.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allow_origins,
    allow_origin_regex=_cors_regex,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _maybe_preload_asr() -> None:
    if os.getenv("BHASHA_PRELOAD_ASR", "").strip().lower() in {"1", "true", "yes"}:
        ensure = getattr(pipeline.asr_adapter, "ensure_loaded", None)
        if callable(ensure):
            try:
                ensure()
            except Exception:
                # Keep server booting cleanly; ASR errors surface on request.
                pass

if WEB_DIR.exists():
    app.mount("/web", StaticFiles(directory=str(WEB_DIR)), name="web")
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


def _check_rate_limit(request: Request) -> None:
    if os.getenv("BHASHA_DISABLE_RATE_LIMIT", "").lower() in {"1", "true", "yes"}:
        return
    forwarded = request.headers.get("x-forwarded-for", "")
    client_ip = (
        forwarded.split(",")[0].strip()
        if forwarded.strip()
        else (request.client.host if request.client else "unknown")
    )
    if not rate_limiter.allow(client_ip):
        raise HTTPException(
            status_code=429,
            detail={"code": "RATE_LIMITED", "message": "Too many requests. Please wait a moment and try again."},
        )


@app.exception_handler(Exception)
async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # Never expose internal stack traces to callers.
    return JSONResponse(
        status_code=500,
        content={
            "code": ErrorCode.INTERNAL.value,
            "message": "An internal processing error occurred. Please retry.",
        },
    )


@app.get("/")
def index() -> FileResponse:
    index_file = WEB_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend not found")
    return FileResponse(str(index_file))


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return pipeline.health()


@app.get("/api/examples")
def get_examples() -> dict[str, Any]:
    examples: list[dict[str, Any]] = []
    if SAMPLE_PATH.exists():
        with open(SAMPLE_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                examples.append(
                    {
                        "id": rec.get("id"),
                        "language_pair": rec.get("language_pair"),
                        "transcript": rec.get("transcript"),
                        "example_type": "text_example",
                        "label": "Text example",
                        "reference_date": rec.get("reference_date", "2026-12-23"),
                    }
                )
    return {"examples": examples}


@app.post("/api/predict-text", response_model=PredictResponse)
def predict_text(payload: PredictTextRequest, request: Request) -> PredictResponse:
    _check_rate_limit(request)
    try:
        return pipeline.predict_text(
            text=payload.text,
            language_pair=payload.language_pair,
            reference_date=payload.reference_date,
            context=payload.context,
            input_type="text",
        )
    except Exception:
        return PredictResponse(
            request_id=str(uuid.uuid4()),
            input_type="text",
            status=StatusEnum.ERROR,
            language_pair=LanguagePairInfo(value=payload.language_pair, source="supplied"),
            error=ErrorDetail(code=ErrorCode.INTERNAL, message="Text NLU processing failed."),
        )


@app.post("/api/predict", response_model=PredictResponse)
async def predict_audio(
    request: Request,
    audio: UploadFile = File(...),
    language_pair: str = Form("hi-en"),
    reference_date: str | None = Form(None),
    context: str | None = Form(None),
    input_type: str = Form("upload"),
) -> PredictResponse:
    _check_rate_limit(request)
    lp = language_pair if language_pair in {"hi-en", "te-en"} else "hi-en"
    in_type = input_type if input_type in {"microphone", "upload"} else "upload"

    parsed_ctx: ConversationContext | None = None
    if context:
        try:
            parsed_ctx = ConversationContext(**json.loads(context))
        except Exception:
            parsed_ctx = None

    try:
        raw_bytes = await audio.read(MAX_UPLOAD_BYTES + 1)
        if len(raw_bytes) > MAX_UPLOAD_BYTES:
            return PredictResponse(
                request_id=str(uuid.uuid4()),
                input_type=in_type,
                status=StatusEnum.ERROR,
                language_pair=LanguagePairInfo(value=lp, source="supplied"),
                error=ErrorDetail(
                    code=ErrorCode.INVALID_AUDIO,
                    message="Audio file exceeds the 5 MB limit.",
                ),
            )

        return pipeline.predict_audio(
            audio_bytes=raw_bytes,
            filename=audio.filename or "audio.webm",
            language_pair=lp,
            reference_date=reference_date,
            context=parsed_ctx,
            input_type=in_type,
        )
    except Exception:
        return PredictResponse(
            request_id=str(uuid.uuid4()),
            input_type=in_type,
            status=StatusEnum.ERROR,
            language_pair=LanguagePairInfo(value=lp, source="supplied"),
            error=ErrorDetail(code=ErrorCode.INTERNAL, message="Audio processing failed."),
        )


def _validate_slots_for_simulate(intent: str, slots: dict[str, Any]) -> list[str]:
    intents_cfg = SCHEMA_CFG.get("intents", {})
    if intent not in intents_cfg or intent == "UNKNOWN":
        raise HTTPException(
            status_code=400,
            detail={"code": "INVALID_INTENT", "message": f"Unsupported intent for simulation: {intent}"},
        )

    spec = intents_cfg[intent]
    missing: list[str] = []
    for req in spec.get("required", []):
        val = slots.get(req)
        if val is None or str(val).strip() == "":
            missing.append(req)

    req_any = spec.get("required_any_of")
    if req_any:
        satisfied = any(
            all(slots.get(k) is not None and str(slots.get(k)).strip() != "" for k in group)
            for group in req_any
        )
        if not satisfied:
            missing.append("appointment_id")

    # Format checks for provided slots
    formats = SCHEMA_CFG.get("slot_formats", {})
    enums = SCHEMA_CFG.get("enums", {})
    for key, val in slots.items():
        if val is None or str(val).strip() == "":
            continue
        sval = str(val).strip()
        if key in enums and sval not in enums[key]:
            raise HTTPException(
                status_code=400,
                detail={"code": "INVALID_SLOT", "message": f"Invalid value for {key}: {sval}"},
            )
        if key in formats and "pattern" in formats[key]:
            if not re.match(formats[key]["pattern"], sval):
                raise HTTPException(
                    status_code=400,
                    detail={"code": "INVALID_SLOT", "message": f"Invalid format for {key}."},
                )

    return missing


@app.post("/api/simulate", response_model=SimulateResponse)
def simulate_action(payload: SimulateRequest, request: Request) -> SimulateResponse:
    _check_rate_limit(request)
    # Coerce ID slots to string preserving leading zeros
    clean_slots = dict(payload.slots or {})
    for id_key in ("consumer_id", "application_id", "appointment_id"):
        if id_key in clean_slots and clean_slots[id_key] is not None:
            clean_slots[id_key] = str(clean_slots[id_key]).strip()

    missing = _validate_slots_for_simulate(payload.intent, clean_slots)
    if missing:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "MISSING_SLOTS",
                "message": f"Missing required details: {', '.join(missing)}",
                "missing_slots": missing,
            },
        )

    needs_conf = bool(SCHEMA_CFG["intents"][payload.intent].get("needs_confirmation", False))
    if needs_conf and not payload.confirmed:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "CONFIRMATION_REQUIRED",
                "message": "Consequential action requires explicit user confirmation (confirmed=true).",
            },
        )

    receipt_id = f"SIM-{uuid.uuid4().hex[:8].upper()}"
    slot_parts = [f"{k}={v}" for k, v in clean_slots.items() if v is not None and str(v).strip() != ""]
    summary = f"SIMULATED {payload.intent} executed" + (f" ({', '.join(slot_parts)})" if slot_parts else "")

    return SimulateResponse(
        simulated=True,
        label="SIMULATED",
        receipt_id=receipt_id,
        intent=payload.intent,
        slots=clean_slots,
        summary=summary,
    )


@app.post("/api/translate-text", response_model=TranslateResponse)
def translate_text_endpoint(payload: TranslateTextRequest, request: Request) -> TranslateResponse:
    """General-purpose Hindi/Telugu/English text translation (independent of intent NLU)."""
    _check_rate_limit(request)
    t_start = time.perf_counter()
    req_id = f"tr_{uuid.uuid4().hex[:12]}"
    res = translate_general(
        text=payload.text,
        source_lang=payload.source_lang,
        target_lang=payload.target_lang,
    )
    total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
    if res.error or not res.translated_text:
        return TranslateResponse(
            request_id=req_id,
            input_type="text",
            status="error",
            original_text=payload.text,
            source_lang=payload.source_lang,
            detected_source_lang=res.detected_source_lang,
            target_lang=payload.target_lang,
            provider=res.provider,
            timings_ms=TimingsMs(translation=res.latency_ms, total=total_ms),
            error=ErrorDetail(
                code=ErrorCode.INTERNAL,
                message=res.error or "Translation failed. Please retry.",
            ),
        )
    return TranslateResponse(
        request_id=req_id,
        input_type="text",
        status="ok",
        original_text=res.original_text,
        translated_text=res.translated_text,
        source_lang=res.source_lang,
        detected_source_lang=res.detected_source_lang,
        target_lang=res.target_lang,
        provider=res.provider,
        timings_ms=TimingsMs(translation=res.latency_ms, total=total_ms),
    )


@app.post("/api/translate-audio", response_model=TranslateResponse)
async def translate_audio_endpoint(
    request: Request,
    audio: UploadFile = File(...),
    source_lang: str = Form("auto"),
    target_lang: str = Form("en"),
    input_type: str = Form("upload"),
) -> TranslateResponse:
    """General-purpose audio transcription + translation (independent of intent NLU)."""
    _check_rate_limit(request)
    t_start = time.perf_counter()
    req_id = f"tra_{uuid.uuid4().hex[:12]}"
    src = source_lang if source_lang in {"auto", "hi", "te", "en"} else "auto"
    tgt = target_lang if target_lang in {"hi", "te", "en"} else "en"
    in_type = input_type if input_type in {"microphone", "upload"} else "upload"

    try:
        raw_bytes = await audio.read(MAX_UPLOAD_BYTES + 1)
        if len(raw_bytes) > MAX_UPLOAD_BYTES:
            return TranslateResponse(
                request_id=req_id,
                input_type=in_type,
                status="error",
                source_lang=src,
                target_lang=tgt,
                timings_ms=TimingsMs(total=round((time.perf_counter() - t_start) * 1000.0, 2)),
                error=ErrorDetail(
                    code=ErrorCode.INVALID_AUDIO,
                    message="Audio file exceeds the 5 MB limit.",
                ),
            )
    except Exception:
        return TranslateResponse(
            request_id=req_id,
            input_type=in_type,
            status="error",
            source_lang=src,
            target_lang=tgt,
            timings_ms=TimingsMs(total=round((time.perf_counter() - t_start) * 1000.0, 2)),
            error=ErrorDetail(code=ErrorCode.INTERNAL, message="Failed to read uploaded audio."),
        )

    t_dec = time.perf_counter()
    try:
        decoded = decode_and_validate_audio(raw_bytes, audio.filename or "audio.webm")
    except AudioProcessingError as exc:
        dec_ms = round((time.perf_counter() - t_dec) * 1000.0, 2)
        total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        return TranslateResponse(
            request_id=req_id,
            input_type=in_type,
            status="error",
            source_lang=src,
            target_lang=tgt,
            timings_ms=TimingsMs(decode=dec_ms, total=total_ms),
            error=ErrorDetail(code=exc.code, message=exc.message),
        )
    dec_ms = round((time.perf_counter() - t_dec) * 1000.0, 2)

    t_asr = time.perf_counter()
    try:
        asr_result = pipeline.asr_adapter.transcribe(
            decoded.wav_path, language_pair=src, mode="mixed"
        )
        transcript = asr_result.text if hasattr(asr_result, "text") else str(asr_result)
        asr_lang = getattr(asr_result, "language", None)
    except ASRError as exc:
        asr_ms = round((time.perf_counter() - t_asr) * 1000.0, 2)
        total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        decoded.cleanup()
        return TranslateResponse(
            request_id=req_id,
            input_type=in_type,
            status="error",
            source_lang=src,
            target_lang=tgt,
            timings_ms=TimingsMs(decode=dec_ms, asr=asr_ms, total=total_ms),
            error=ErrorDetail(code=ErrorCode.ASR_FAILED, message=str(exc)),
        )
    finally:
        decoded.cleanup()
    asr_ms = round((time.perf_counter() - t_asr) * 1000.0, 2)

    effective_src = asr_lang if (src == "auto" and asr_lang in {"hi", "te", "en"}) else src
    res = translate_general(text=transcript, source_lang=effective_src, target_lang=tgt)
    total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)

    if res.error or not res.translated_text:
        return TranslateResponse(
            request_id=req_id,
            input_type=in_type,
            status="error",
            original_text=transcript,
            source_lang=src,
            detected_source_lang=res.detected_source_lang or asr_lang,
            target_lang=tgt,
            provider=res.provider,
            timings_ms=TimingsMs(decode=dec_ms, asr=asr_ms, translation=res.latency_ms, total=total_ms),
            error=ErrorDetail(
                code=ErrorCode.INTERNAL,
                message=res.error or "Translation failed after transcription.",
            ),
        )

    return TranslateResponse(
        request_id=req_id,
        input_type=in_type,
        status="ok",
        original_text=transcript,
        translated_text=res.translated_text,
        source_lang=src,
        detected_source_lang=res.detected_source_lang or asr_lang,
        target_lang=tgt,
        provider=res.provider,
        timings_ms=TimingsMs(decode=dec_ms, asr=asr_ms, translation=res.latency_ms, total=total_ms),
    )


if WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIR)), name="web_root")
