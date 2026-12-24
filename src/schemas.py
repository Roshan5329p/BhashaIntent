"""Pydantic v2 contracts for BhashaIntent API and dataset records."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class StatusEnum(str, Enum):
    READY = "ready"
    CONFIRM = "confirm"
    CLARIFY = "clarify"
    UNKNOWN = "unknown"
    ERROR = "error"


class ErrorCode(str, Enum):
    INVALID_AUDIO = "INVALID_AUDIO"
    TOO_SHORT = "TOO_SHORT"
    TOO_LONG = "TOO_LONG"
    SILENCE = "SILENCE"
    ASR_FAILED = "ASR_FAILED"
    MODEL_MISSING = "MODEL_MISSING"
    INTERNAL = "INTERNAL"


class ErrorDetail(BaseModel):
    code: ErrorCode
    message: str


class LanguagePairInfo(BaseModel):
    value: Literal["hi-en", "te-en"]
    source: Literal["supplied", "default"] = "supplied"


class EvidenceItem(BaseModel):
    type: str
    start: int = Field(ge=0)
    end: int = Field(ge=0)


class Scores(BaseModel):
    top1: float | None = None
    margin: float | None = None


class TimingsMs(BaseModel):
    decode: float | None = None
    asr: float | None = None
    nlu: float | None = None
    translation: float | None = None
    total: float | None = None


class ModelsInfo(BaseModel):
    asr: str | None = None
    intent: str | None = None


class PredictResponse(BaseModel):
    schema_version: str = "1.0"
    request_id: str
    input_type: Literal["microphone", "upload", "text"]
    status: StatusEnum
    transcript: str | None = None
    english_translation: str | None = None
    translation_provider: str | None = None
    translation_error: str | None = None
    normalized_text: str | None = None
    language_pair: LanguagePairInfo
    intent: str | None = None
    slots: dict[str, Any] = Field(default_factory=dict)
    missing_slots: list[str] = Field(default_factory=list)
    negated_actions: list[str] = Field(default_factory=list)
    needs_clarification: bool = False
    clarification_question: str | None = None
    reason_codes: list[str] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    scores: Scores = Field(default_factory=Scores)
    timings_ms: TimingsMs = Field(default_factory=TimingsMs)
    models: ModelsInfo = Field(default_factory=ModelsInfo)
    error: ErrorDetail | None = None

    @model_validator(mode="after")
    def _enforce_invariants(self) -> "PredictResponse":
        expected_clarify = self.status == StatusEnum.CLARIFY
        if self.needs_clarification != expected_clarify:
            self.needs_clarification = expected_clarify
        for key in ("consumer_id", "application_id", "appointment_id"):
            if key in self.slots and self.slots[key] is not None:
                self.slots[key] = str(self.slots[key])
        return self


class ConversationContext(BaseModel):
    prior_intent: str | None = None
    prior_slots: dict[str, Any] = Field(default_factory=dict)
    awaiting_slot: str | None = None
    turn_count: int = 1


class PredictTextRequest(BaseModel):
    text: str
    language_pair: Literal["hi-en", "te-en"] = "hi-en"
    reference_date: str | None = None
    context: ConversationContext | None = None


class SimulateRequest(BaseModel):
    intent: str
    slots: dict[str, Any] = Field(default_factory=dict)
    confirmed: bool = False
    language_pair: Literal["hi-en", "te-en"] = "hi-en"


class SimulateResponse(BaseModel):
    simulated: bool = True
    label: str = "SIMULATED"
    receipt_id: str
    intent: str
    slots: dict[str, Any]
    summary: str
    disclaimer: str = "SIMULATED — Fictional public service action. No real payment or government API call occurred."


class TranslateTextRequest(BaseModel):
    text: str
    source_lang: Literal["auto", "hi", "te", "en"] = "auto"
    target_lang: Literal["hi", "te", "en"] = "en"


class TranslateResponse(BaseModel):
    schema_version: str = "1.0"
    request_id: str
    input_type: Literal["text", "microphone", "upload"]
    status: Literal["ok", "error"]
    original_text: str | None = None
    translated_text: str | None = None
    source_lang: str = "auto"
    detected_source_lang: str | None = None
    target_lang: str = "en"
    provider: str | None = None
    timings_ms: TimingsMs = Field(default_factory=TimingsMs)
    error: ErrorDetail | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    ready: bool
    asr_backend: str
    asr_model: str
    asr_revision: str | None = None
    intent_model_version: str | None = None
    two_witness_supported: bool = False
    device: str = "cpu"


class DatasetRecord(BaseModel):
    id: str
    audio: str | None = None
    speaker_id: str | None = None
    split: Literal["train", "dev", "test", "sample"]
    source: Literal["human", "template", "llm_draft"]
    scenario_id: str | None = None
    language_pair: Literal["hi-en", "te-en"]
    transcript: str
    intent: str
    slots: dict[str, Any] = Field(default_factory=dict)
    expected_status: StatusEnum
    negated_actions: list[str] = Field(default_factory=list)
    condition: str | None = None
    reference_date: str = "2026-12-23"
    consent_public: bool = False
    native_reviewed: bool = False
