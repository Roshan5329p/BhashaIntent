"""End-to-end BhashaIntent inference pipeline (audio + text)."""

from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any

from src.asr import ASRError, create_asr_adapter
from src.audio import AudioProcessingError, decode_and_validate_audio
from src.intent import IntentClassifier, ModelMissingError
from src.policy import (
    check_two_witness_digits,
    evaluate_policy,
    load_schema,
    load_thresholds,
)
from src.schemas import (
    ConversationContext,
    ErrorCode,
    ErrorDetail,
    HealthResponse,
    LanguagePairInfo,
    ModelsInfo,
    PredictResponse,
    StatusEnum,
    TimingsMs,
)
from src.slots import load_lexicon


class BhashaPipeline:
    """Orchestrates audio decoding, ASR, slot extraction, intent classification, and policy."""

    def __init__(
        self,
        schema_path: Path | str = Path("config/schema.yaml"),
        lexicon_path: Path | str = Path("config/lexicon.yaml"),
        thresholds_path: Path | str = Path("config/thresholds.json"),
    ) -> None:
        self.schema: dict[str, Any] = load_schema(schema_path)
        self.lexicon: dict[str, Any] = load_lexicon(lexicon_path)
        self.thresholds: dict[str, Any] = load_thresholds(thresholds_path)

        self._model_error: str | None = None
        try:
            self.classifier: IntentClassifier | None = IntentClassifier()
        except ModelMissingError as exc:
            self.classifier = None
            self._model_error = str(exc)

        self.asr_adapter = create_asr_adapter()

    def _models_info(self) -> ModelsInfo:
        asr_name = self._asr_attr("model_label") or self._asr_attr("backend_name")
        intent_ver = getattr(self.classifier, "model_version", None) if self.classifier else None
        return ModelsInfo(asr=asr_name, intent=intent_ver)

    def _asr_attr(self, name: str, default: Any = None) -> Any:
        val = getattr(self.asr_adapter, name, default)
        return val() if callable(val) else val

    def _error_response(
        self,
        request_id: str,
        input_type: str,
        language_pair: str,
        language_source: str,
        code: ErrorCode,
        message: str,
        timings_ms: TimingsMs,
        transcript: str | None = None,
    ) -> PredictResponse:
        return PredictResponse(
            request_id=request_id,
            input_type=input_type,  # type: ignore[arg-type]
            status=StatusEnum.ERROR,
            transcript=transcript,
            language_pair=LanguagePairInfo(
                value=language_pair,  # type: ignore[arg-type]
                source=language_source,  # type: ignore[arg-type]
            ),
            reason_codes=[code.value],
            timings_ms=timings_ms,
            models=self._models_info(),
            error=ErrorDetail(code=code, message=message),
        )

    def predict_text(
        self,
        text: str,
        language_pair: str = "hi-en",
        reference_date: str | None = None,
        context: ConversationContext | None = None,
        input_type: str = "text",
        language_source: str = "supplied",
    ) -> PredictResponse:
        t_start = time.perf_counter()
        request_id = f"req_{uuid.uuid4().hex[:12]}"

        if self.classifier is None:
            total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
            return self._error_response(
                request_id,
                input_type,
                language_pair,
                language_source,
                ErrorCode.MODEL_MISSING,
                self._model_error or "Intent model is not loaded.",
                TimingsMs(total=total_ms),
                transcript=text,
            )

        t_nlu = time.perf_counter()
        resp = evaluate_policy(
            transcript=text,
            language_pair=language_pair,
            classifier=self.classifier,
            request_id=request_id,
            input_type=input_type,
            language_source=language_source,
            reference_date=reference_date,
            context=context,
            schema=self.schema,
            lexicon=self.lexicon,
            thresholds=self.thresholds,
            models=self._models_info(),
        )
        nlu_ms = round((time.perf_counter() - t_nlu) * 1000.0, 2)
        total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        resp.timings_ms = TimingsMs(decode=0.0, asr=0.0, nlu=nlu_ms, total=total_ms)
        return resp

    def predict_audio(
        self,
        audio_bytes: bytes,
        filename: str,
        language_pair: str = "hi-en",
        reference_date: str | None = None,
        context: ConversationContext | None = None,
        input_type: str = "upload",
        two_witness: bool | None = None,
        language_source: str = "supplied",
    ) -> PredictResponse:
        t_start = time.perf_counter()
        request_id = f"req_{uuid.uuid4().hex[:12]}"

        # 1. Decode & validate audio
        t_dec = time.perf_counter()
        try:
            decoded = decode_and_validate_audio(audio_bytes, filename)
        except AudioProcessingError as exc:
            dec_ms = round((time.perf_counter() - t_dec) * 1000.0, 2)
            total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
            code_val = getattr(exc, "code", ErrorCode.INVALID_AUDIO.value)
            try:
                err_code = ErrorCode(code_val)
            except ValueError:
                err_code = ErrorCode.INVALID_AUDIO
            return self._error_response(
                request_id,
                input_type,
                language_pair,
                language_source,
                err_code,
                str(exc),
                TimingsMs(decode=dec_ms, total=total_ms),
            )
        dec_ms = round((time.perf_counter() - t_dec) * 1000.0, 2)

        # 2. ASR transcription + cleanup
        t_asr = time.perf_counter()
        try:
            asr_result = self.asr_adapter.transcribe(
                decoded.wav_path, language_pair=language_pair, mode="mixed"
            )
            transcript = asr_result.text if hasattr(asr_result, "text") else str(asr_result)
        except ASRError as exc:
            asr_ms = round((time.perf_counter() - t_asr) * 1000.0, 2)
            total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
            decoded.cleanup()
            return self._error_response(
                request_id,
                input_type,
                language_pair,
                language_source,
                ErrorCode.ASR_FAILED,
                str(exc),
                TimingsMs(decode=dec_ms, asr=asr_ms, total=total_ms),
            )
        asr_ms = round((time.perf_counter() - t_asr) * 1000.0, 2)

        # 3. Check classifier availability
        if self.classifier is None:
            decoded.cleanup()
            total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
            return self._error_response(
                request_id,
                input_type,
                language_pair,
                language_source,
                ErrorCode.MODEL_MISSING,
                self._model_error or "Intent model is not loaded.",
                TimingsMs(decode=dec_ms, asr=asr_ms, total=total_ms),
                transcript=transcript,
            )

        # 4. NLU & Policy
        t_nlu = time.perf_counter()
        resp = evaluate_policy(
            transcript=transcript,
            language_pair=language_pair,
            classifier=self.classifier,
            request_id=request_id,
            input_type=input_type,
            language_source=language_source,
            reference_date=reference_date,
            context=context,
            schema=self.schema,
            lexicon=self.lexicon,
            thresholds=self.thresholds,
            models=self._models_info(),
        )

        # 5. Optional P1 Two-Witness Digit Check
        tw_supported = bool(self._asr_attr("supports_two_witness", False))
        use_two_witness = bool(two_witness) and tw_supported
        if use_two_witness and "consumer_id" in resp.slots:
            try:
                native_res = self.asr_adapter.transcribe(
                    decoded.wav_path, language_pair=language_pair, mode="native"
                )
                native_text = native_res.text if hasattr(native_res, "text") else str(native_res)
                agreed, _ = check_two_witness_digits(resp.slots.get("consumer_id"), native_text)
                if not agreed:
                    resp.slots.pop("consumer_id", None)
                    resp.status = StatusEnum.CLARIFY
                    resp.needs_clarification = True
                    if "consumer_id" not in resp.missing_slots:
                        resp.missing_slots.append("consumer_id")
                    if "DIGIT_DISAGREEMENT" not in resp.reason_codes:
                        resp.reason_codes.append("DIGIT_DISAGREEMENT")
                    resp.clarification_question = self.schema["clarification_templates"][
                        "digit_disagreement"
                    ][language_pair]
            except ASRError:
                pass
        decoded.cleanup()

        nlu_ms = round((time.perf_counter() - t_nlu) * 1000.0, 2)
        total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        resp.timings_ms = TimingsMs(decode=dec_ms, asr=asr_ms, nlu=nlu_ms, total=total_ms)
        return resp

    def health(self) -> HealthResponse:
        ready = self.classifier is not None
        return HealthResponse(
            status="ok" if ready else "degraded",
            ready=ready,
            asr_backend=str(self._asr_attr("backend_name", "unknown")),
            asr_model=str(self._asr_attr("model_label", "unknown")),
            asr_revision=self._asr_attr("revision", None),
            intent_model_version=(
                getattr(self.classifier, "model_version", None) if self.classifier else None
            ),
            two_witness_supported=bool(self._asr_attr("supports_two_witness", False)),
            device=str(self._asr_attr("device", "cpu")),
        )
