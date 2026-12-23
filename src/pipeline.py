"""End-to-end BhashaIntent inference pipeline (audio + text, neural or TF-IDF NLU)."""

from __future__ import annotations

import os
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
from src.translate import translate_to_english


class BhashaPipeline:
    """Orchestrates audio decoding, ASR, neural/TF-IDF NLU, slot extraction, and policy."""

    def __init__(
        self,
        schema_path: Path | str = Path("config/schema.yaml"),
        lexicon_path: Path | str = Path("config/lexicon.yaml"),
        thresholds_path: Path | str = Path("config/thresholds.json"),
        nlu_backend: str | None = None,
    ) -> None:
        self.schema: dict[str, Any] = load_schema(schema_path)
        self.lexicon: dict[str, Any] = load_lexicon(lexicon_path)
        self.thresholds: dict[str, Any] = load_thresholds(thresholds_path)

        backend = (nlu_backend or os.getenv("BHASHA_NLU_BACKEND", "auto")).strip().lower()
        self.nlu_backend = backend
        self.neural_nlu: Any | None = None
        self.classifier: IntentClassifier | None = None
        self._model_error: str | None = None

        if backend in ("auto", "neural"):
            try:
                from src.nlu_model import NeuralNLUInference

                dev = os.getenv("BHASHA_NLU_DEVICE") or None
                self.neural_nlu = NeuralNLUInference(device=dev)
            except Exception as exc:
                self.neural_nlu = None
                if backend == "neural":
                    self._model_error = f"Neural NLU load failed: {exc}"

        if self.neural_nlu is None and backend in ("auto", "tfidf"):
            try:
                self.classifier = IntentClassifier()
            except ModelMissingError as exc:
                self.classifier = None
                self._model_error = str(exc)

        self.asr_adapter = create_asr_adapter()

    def _asr_attr(self, name: str, default: Any = None) -> Any:
        val = getattr(self.asr_adapter, name, default)
        return val() if callable(val) else val

    def _intent_model_version(self) -> str | None:
        if self.neural_nlu is not None:
            return str(self.neural_nlu.model_version)
        if self.classifier is not None:
            return str(getattr(self.classifier, "model_version", None))
        return None

    def _models_info(self) -> ModelsInfo:
        asr_name = self._asr_attr("model_label") or self._asr_attr("backend_name")
        return ModelsInfo(asr=asr_name, intent=self._intent_model_version())

    def _run_neural(self, text: str, context: ConversationContext | None) -> Any | None:
        if self.neural_nlu is None or not text or not text.strip():
            return None
        ctx_dict = context.model_dump() if context is not None else None
        return self.neural_nlu.predict(text, context=ctx_dict)

    def _attach_translation(
        self, resp: PredictResponse, text: str, language_pair: str
    ) -> float:
        """Translate original input to English without altering NLU outputs."""
        tr = translate_to_english(text, language_pair=language_pair)
        resp.english_translation = tr.english_translation
        resp.translation_provider = tr.translation_provider
        resp.translation_error = tr.translation_error
        return tr.latency_ms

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

    def _is_nlu_ready(self) -> bool:
        return self.neural_nlu is not None or self.classifier is not None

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

        if not self._is_nlu_ready():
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
        neural_pred = self._run_neural(text, context)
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
            neural_pred=neural_pred,
        )
        nlu_ms = round((time.perf_counter() - t_nlu) * 1000.0, 2)
        tr_ms = self._attach_translation(resp, text, language_pair)
        total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        resp.timings_ms = TimingsMs(
            decode=0.0, asr=0.0, nlu=nlu_ms, translation=tr_ms, total=total_ms
        )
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

        # 3. Check NLU availability
        if not self._is_nlu_ready():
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
        neural_pred = self._run_neural(transcript, context)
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
            neural_pred=neural_pred,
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
        tr_ms = self._attach_translation(resp, transcript, language_pair)
        total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        resp.timings_ms = TimingsMs(
            decode=dec_ms, asr=asr_ms, nlu=nlu_ms, translation=tr_ms, total=total_ms
        )
        return resp

    def health(self) -> HealthResponse:
        ready = self._is_nlu_ready()
        return HealthResponse(
            status="ok" if ready else "degraded",
            ready=ready,
            asr_backend=str(self._asr_attr("backend_name", "unknown")),
            asr_model=str(self._asr_attr("model_label", "unknown")),
            asr_revision=self._asr_attr("revision", None),
            intent_model_version=self._intent_model_version(),
            two_witness_supported=bool(self._asr_attr("supports_two_witness", False)),
            device=str(self._asr_attr("device", "cpu")),
        )
