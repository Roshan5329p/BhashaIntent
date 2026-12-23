"""9-step NLU decision policy, negation/fault masking, and P1 checks for BhashaIntent."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from src.intent import IntentClassifier, IntentPrediction
from src.normalize import NormalizedText, normalize_text
from src.schemas import (
    ConversationContext,
    ErrorCode,
    ErrorDetail,
    EvidenceItem,
    LanguagePairInfo,
    ModelsInfo,
    PredictResponse,
    Scores,
    StatusEnum,
    TimingsMs,
)
from src.slots import (
    SlotExtractionResult,
    _BOUNDARY_LEFT,
    _BOUNDARY_RIGHT,
    _find_correction_markers,
    _find_phrase_matches,
    extract_slots,
    load_lexicon,
)

_ROOT_DIR = Path(__file__).resolve().parent.parent
_DEFAULT_SCHEMA_PATH = _ROOT_DIR / "config" / "schema.yaml"
_DEFAULT_THRESHOLDS_PATH = _ROOT_DIR / "config" / "thresholds.json"

_CLAUSE_SPLIT_RE = re.compile(
    r"(?:[,;.!?]+|\b(?:aur|lekin|par|magar|but|and|mariyu|kani|kaani)\b)",
    re.IGNORECASE,
)


def load_schema(path: Path | str = _DEFAULT_SCHEMA_PATH) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_thresholds(path: Path | str = _DEFAULT_THRESHOLDS_PATH) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _overlaps_any(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(not (end <= s or start >= e) for s, e in spans)


def _split_clauses(transcript: str) -> list[tuple[str, int, int]]:
    clauses: list[tuple[str, int, int]] = []
    last = 0
    for m in _CLAUSE_SPLIT_RE.finditer(transcript):
        chunk = transcript[last : m.start()]
        if chunk.strip():
            lead = len(chunk) - len(chunk.lstrip())
            trail = len(chunk) - len(chunk.rstrip())
            clauses.append((chunk.strip(), last + lead, m.start() - trail))
        last = m.end()
    tail = transcript[last:]
    if tail.strip():
        lead = len(tail) - len(tail.lstrip())
        trail = len(tail) - len(tail.rstrip())
        clauses.append((tail.strip(), last + lead, len(transcript) - trail))
    return clauses


def _detect_actions_and_negations(
    transcript: str,
    lexicon: dict[str, Any],
    fault_spans: list[tuple[int, int]],
    correction_spans: list[tuple[int, int]],
) -> tuple[
    dict[str, list[tuple[int, int]]],
    dict[str, list[tuple[int, int]]],
    list[tuple[int, int]],
    list[EvidenceItem],
]:
    """Return (positive_actions, negated_actions, negated_clause_spans, evidence)."""
    positive: dict[str, list[tuple[int, int]]] = {}
    negated: dict[str, list[tuple[int, int]]] = {}
    negated_clause_spans: list[tuple[int, int]] = []
    evidence: list[EvidenceItem] = []

    neg_groups = lexicon.get("negation_markers") or {}
    all_neg_markers: list[str] = []
    for lang_key in ("hindi", "telugu", "english"):
        all_neg_markers.extend(neg_groups.get(lang_key, []))

    actions_cfg: dict[str, list[str]] = lexicon.get("actions") or {}
    clauses = _split_clauses(transcript)

    for clause_text, c_start, c_end in clauses:
        # Find negation markers in this clause outside fault-masked & slot-correction spans.
        clause_negs: list[tuple[int, int]] = []
        for s, e, _ in _find_phrase_matches(clause_text, all_neg_markers):
            abs_s, abs_e = c_start + s, c_start + e
            if _overlaps_any(abs_s, abs_e, fault_spans):
                continue
            if _overlaps_any(abs_s, abs_e, correction_spans):
                continue
            clause_negs.append((abs_s, abs_e))

        # Find action phrases in this clause (longest match first across intents).
        raw_hits: list[tuple[int, int, str]] = []
        for intent_name, phrases in actions_cfg.items():
            for s, e, _ in _find_phrase_matches(clause_text, phrases):
                raw_hits.append((c_start + s, c_start + e, intent_name))

        # Deduplicate overlapping action hits (longest wins).
        raw_hits.sort(key=lambda x: (-(x[1] - x[0]), x[0]))
        kept_hits: list[tuple[int, int, str]] = []
        for abs_s, abs_e, intent_name in raw_hits:
            if any(not (abs_e <= ks or abs_s >= ke) for ks, ke, _ in kept_hits):
                continue
            kept_hits.append((abs_s, abs_e, intent_name))

        if clause_negs and kept_hits:
            negated_clause_spans.append((c_start, c_end))
            for abs_s, abs_e, intent_name in kept_hits:
                negated.setdefault(intent_name, []).append((abs_s, abs_e))
                evidence.append(EvidenceItem(type="negated_action", start=abs_s, end=abs_e))
        else:
            for abs_s, abs_e, intent_name in kept_hits:
                positive.setdefault(intent_name, []).append((abs_s, abs_e))
                evidence.append(EvidenceItem(type="action", start=abs_s, end=abs_e))

    return positive, negated, negated_clause_spans, evidence


def _strip_spans(text: str, spans: list[tuple[int, int]]) -> str:
    if not spans:
        return text
    chars = list(text)
    for s, e in spans:
        for i in range(max(0, s), min(len(chars), e)):
            chars[i] = " "
    return re.sub(r"\s+", " ", "".join(chars)).strip()


def _format_digit_by_digit(value: str) -> str:
    return " ".join(list(str(value)))


def _build_confirmation_prompt(
    intent: str,
    slots: dict[str, Any],
    language_pair: str,
) -> str:
    parts: list[str] = []
    if "service" in slots:
        parts.append(f"service={slots['service']}")
    if "consumer_id" in slots:
        parts.append(f"consumer number {_format_digit_by_digit(slots['consumer_id'])}")
    if "complaint_category" in slots:
        parts.append(f"complaint={slots['complaint_category']}")
    if "location" in slots:
        parts.append(f"location={slots['location']}")
    if "appointment_id" in slots:
        parts.append(f"appointment ID {_format_digit_by_digit(slots['appointment_id'])}")
    if "date" in slots:
        parts.append(f"date={slots['date']}")

    summary = ", ".join(parts) if parts else intent
    if language_pair == "te-en":
        return f"Dayachesi confirm cheyyandi: {intent} ({summary}). Proceed cheyyamantara?"
    return f"Kripya confirm karein: {intent} ({summary}). Kya main aage badhoon?"


def _has_cancel_marker(
    transcript: str,
    lexicon: dict[str, Any],
    prior_intent: str | None,
) -> bool:
    markers = lexicon.get("cancel_markers") or []
    for s, e, phrase in _find_phrase_matches(transcript, markers):
        if phrase.lower() == "cancel":
            # Do not treat "cancel appointment" or "cancel booking" as conversation reset.
            if prior_intent == "CANCEL_APPOINTMENT" or re.search(
                r"\b(appointment|booking|appt)\b", transcript, re.IGNORECASE
            ):
                continue
        return True
    return False


def check_two_witness_digits(
    mixed_id: str | None,
    native_transcript: str,
) -> tuple[bool, str | None]:
    """Compare mixed-ASR consumer_id against native-script ASR digits (P1 two-witness check)."""
    if not mixed_id:
        return True, None
    if not native_transcript or not native_transcript.strip():
        return False, None

    norm = normalize_text(native_transcript)
    native_digits = [str(span.value) for span in norm.digit_spans if len(str(span.value)) >= 4]
    if not native_digits:
        return False, None
    if mixed_id in native_digits:
        return True, mixed_id
    return False, native_digits[0]


def evaluate_policy(
    transcript: str,
    language_pair: str,
    classifier: IntentClassifier | None,
    *,
    request_id: str = "req_local",
    input_type: str = "text",
    language_source: str = "supplied",
    reference_date: str | None = None,
    context: ConversationContext | None = None,
    schema: dict[str, Any] | None = None,
    lexicon: dict[str, Any] | None = None,
    thresholds: dict[str, Any] | None = None,
    timings_ms: TimingsMs | None = None,
    models: ModelsInfo | None = None,
    neural_pred: Any | None = None,
) -> PredictResponse:
    """Execute the 9-step deterministic policy over transcript + ML classifier."""
    sch = schema if schema is not None else load_schema()
    lex = lexicon if lexicon is not None else load_lexicon()
    thresh = thresholds if thresholds is not None else load_thresholds()
    templates: dict[str, dict[str, str]] = sch.get("clarification_templates", {})
    intents_cfg: dict[str, dict[str, Any]] = sch.get("intents", {})
    lp_info = LanguagePairInfo(value=language_pair, source=language_source)  # type: ignore[arg-type]

    def _resp(
        status: StatusEnum,
        *,
        normalized_text: str | None = None,
        intent: str | None = None,
        slots: dict[str, Any] | None = None,
        missing_slots: list[str] | None = None,
        negated_actions: list[str] | None = None,
        clarification_question: str | None = None,
        reason_codes: list[str] | None = None,
        evidence: list[EvidenceItem] | None = None,
        scores: Scores | None = None,
        error: ErrorDetail | None = None,
    ) -> PredictResponse:
        return PredictResponse(
            request_id=request_id,
            input_type=input_type,  # type: ignore[arg-type]
            status=status,
            transcript=transcript,
            normalized_text=normalized_text,
            language_pair=lp_info,
            intent=intent,
            slots=slots or {},
            missing_slots=missing_slots or [],
            negated_actions=negated_actions or [],
            needs_clarification=(status == StatusEnum.CLARIFY),
            clarification_question=clarification_question,
            reason_codes=reason_codes or [],
            evidence=evidence or [],
            scores=scores or Scores(),
            timings_ms=timings_ms or TimingsMs(),
            models=models or ModelsInfo(),
            error=error,
        )

    # Step 1: Empty/whitespace transcript -> error
    if not transcript or not transcript.strip():
        return _resp(
            StatusEnum.ERROR,
            reason_codes=["ASR_FAILED"],
            error=ErrorDetail(code=ErrorCode.ASR_FAILED, message="Empty transcript."),
        )

    norm: NormalizedText = normalize_text(transcript)

    # Step 2: Fault-description masking BEFORE negation detection
    fault_spans = [
        (s, e)
        for s, e, _ in _find_phrase_matches(transcript, lex.get("fault_descriptions") or [])
    ]

    # Pre-extract slots so slot-correction spans (e.g. "Monday nahi, Tuesday") are excluded from action negation
    neural_entities = getattr(neural_pred, "entities", None) if neural_pred is not None else None
    slot_res: SlotExtractionResult = extract_slots(
        transcript,
        normalized=norm,
        reference_date=reference_date,
        lexicon=lex,
        intent_hint=context.prior_intent if context else None,
        neural_entities=neural_entities,
    )

    # Step 3: Clause-level action & negation detection (fused with neural negation head when fault-free)
    positive_actions, negated_actions_map, neg_clause_spans, action_evidence = (
        _detect_actions_and_negations(
            transcript, lex, fault_spans, slot_res.correction_spans
        )
    )
    if neural_pred is not None and not fault_spans and getattr(neural_pred, "negated_actions", None):
        for n_act in neural_pred.negated_actions:
            if n_act not in negated_actions_map and n_act not in positive_actions:
                negated_actions_map[n_act] = []
    negated_list = sorted(negated_actions_map.keys())
    all_evidence = list(action_evidence) + list(slot_res.evidence)

    # Step 4: Contradiction check (same intent both positive and negated without correction)
    contradicted = set(positive_actions.keys()) & set(negated_actions_map.keys())
    if contradicted:
        has_corr = False
        for intent_name in contradicted:
            pos_s = positive_actions[intent_name][0]
            neg_s = negated_actions_map[intent_name][0]
            lo_end = min(pos_s[1], neg_s[1])
            hi_start = max(pos_s[0], neg_s[0])
            if hi_start > lo_end and _find_correction_markers(
                transcript[lo_end:hi_start], lex.get("correction_markers") or []
            ):
                has_corr = True
        if not has_corr:
            return _resp(
                StatusEnum.CLARIFY,
                normalized_text=norm.normalized_text,
                negated_actions=negated_list,
                clarification_question=templates["action_conflict"][language_pair],
                reason_codes=["ACTION_CONFLICT"],
                evidence=all_evidence,
            )

    # Step 5: Multi-intent check (>= 2 distinct positive intents)
    if len(positive_actions) >= 2:
        return _resp(
            StatusEnum.CLARIFY,
            normalized_text=norm.normalized_text,
            slots=slot_res.slots,
            negated_actions=negated_list,
            clarification_question=templates["multiple_intents"][language_pair],
            reason_codes=["MULTIPLE_INTENTS"],
            evidence=all_evidence,
        )

    # Step 6: All-negated check
    if negated_actions_map and not positive_actions:
        return _resp(
            StatusEnum.CLARIFY,
            normalized_text=norm.normalized_text,
            slots=slot_res.slots,
            negated_actions=negated_list,
            clarification_question=templates["action_negated"][language_pair],
            reason_codes=["ACTION_NEGATED"],
            evidence=all_evidence,
        )

    # Step 8 (early cancel check for one-turn context)
    if context and context.prior_intent:
        if _has_cancel_marker(transcript, lex, context.prior_intent):
            return _resp(
                StatusEnum.CLARIFY,
                normalized_text=norm.normalized_text,
                slots={},
                negated_actions=negated_list,
                clarification_question=templates["cancelled"][language_pair],
                reason_codes=["CANCELLED"],
                evidence=all_evidence,
            )

    # Step 7: Intent Classification (neural multi-task model when active, else TF-IDF) + Thresholds
    positive_text = _strip_spans(transcript, neg_clause_spans) if neg_clause_spans else transcript
    positive_norm = normalize_text(positive_text) if positive_text != transcript else norm
    excluded_set = set(negated_actions_map.keys()) if negated_actions_map else None

    if neural_pred is not None:
        # Respect excluded negated intents if neural head didn't already zero them
        probs = dict(neural_pred.probs)
        if excluded_set:
            for ex in excluded_set:
                if ex in probs:
                    probs[ex] = 0.0
            tot = sum(probs.values())
            if tot > 0.0:
                probs = {k: v / tot for k, v in probs.items()}
            elif "UNKNOWN" in probs:
                probs = {k: (1.0 if k == "UNKNOWN" else 0.0) for k in probs}
        ranked = sorted(probs.items(), key=lambda kv: kv[1], reverse=True)
        top1_i, top1_p = ranked[0]
        top2_i = ranked[1][0] if len(ranked) > 1 else None
        mg = float(top1_p - (ranked[1][1] if len(ranked) > 1 else 0.0))
        pred = IntentPrediction(
            intent=top1_i,
            top1=float(top1_p),
            margin=mg,
            top2_intent=top2_i,
            probs=probs,
            model_version=str(getattr(neural_pred, "model_version", "multitask-nlu-v1")),
        )
    elif classifier is not None:
        pred = classifier.predict(
            positive_norm.normalized_text,
            language_pair,
            excluded_intents=excluded_set,
        )
    else:
        return _resp(
            StatusEnum.ERROR,
            normalized_text=norm.normalized_text,
            reason_codes=[ErrorCode.MODEL_MISSING.value],
            error=ErrorDetail(code=ErrorCode.MODEL_MISSING, message="No intent model loaded."),
        )
    scores = Scores(top1=round(float(pred.top1), 4), margin=round(float(pred.margin), 4))

    top1_thresh = float(thresh.get("top1", 0.55))
    margin_thresh = float(thresh.get("margin", 0.15))
    close_margin_thresh = float(thresh.get("close_intent_margin", 0.12))

    chosen_intent: str | None = None
    reason_codes: list[str] = list(slot_res.reason_codes)
    merged_slots = dict(slot_res.slots)

    # One-turn context merge if short slot reply
    is_short_reply = (
        context is not None
        and context.prior_intent is not None
        and not positive_actions
        and (bool(merged_slots) or slot_res.ambiguous_date_reason is not None or bool(slot_res.invalid_slots))
        and len(transcript.split()) <= 6
    )

    if is_short_reply and context is not None and context.prior_intent is not None:
        chosen_intent = context.prior_intent
        merged_slots = {**context.prior_slots, **merged_slots}
        # Re-run slot extraction with intent_hint if prior_intent changes ID/kal disambiguation
        if context.prior_intent in ("CHECK_APPLICATION_STATUS", "BOOK_APPOINTMENT", "CANCEL_APPOINTMENT"):
            hinted = extract_slots(
                transcript,
                normalized=norm,
                reference_date=reference_date,
                lexicon=lex,
                intent_hint=context.prior_intent,
            )
            slot_res = hinted
            merged_slots = {**context.prior_slots, **hinted.slots}
        reason_codes.append("CONTEXT_MERGED")
    else:
        if pred.intent == "UNKNOWN":
            if pred.top1 >= 0.35 and pred.margin < close_margin_thresh:
                return _resp(
                    StatusEnum.CLARIFY,
                    normalized_text=norm.normalized_text,
                    slots=merged_slots,
                    negated_actions=negated_list,
                    clarification_question=templates["ambiguous_intent"][language_pair],
                    reason_codes=reason_codes + ["AMBIGUOUS_INTENT"],
                    evidence=all_evidence,
                    scores=scores,
                )
            return _resp(
                StatusEnum.UNKNOWN,
                normalized_text=norm.normalized_text,
                intent="UNKNOWN",
                slots={},
                negated_actions=negated_list,
                reason_codes=reason_codes + ["OUT_OF_SCOPE"],
                evidence=[ev for ev in all_evidence if ev.type in ("action", "negated_action")],
                scores=scores,
            )

        if pred.top1 < top1_thresh:
            if pred.top1 >= 0.35 and pred.margin < close_margin_thresh:
                return _resp(
                    StatusEnum.CLARIFY,
                    normalized_text=norm.normalized_text,
                    slots=merged_slots,
                    negated_actions=negated_list,
                    clarification_question=templates["ambiguous_intent"][language_pair],
                    reason_codes=reason_codes + ["AMBIGUOUS_INTENT"],
                    evidence=all_evidence,
                    scores=scores,
                )
            explicit_intent = next(iter(positive_actions.keys())) if len(positive_actions) == 1 else None
            if explicit_intent == pred.intent and pred.top1 >= 0.35:
                chosen_intent = pred.intent
            else:
                return _resp(
                    StatusEnum.UNKNOWN,
                    normalized_text=norm.normalized_text,
                    intent="UNKNOWN",
                    slots={},
                    negated_actions=negated_list,
                    reason_codes=reason_codes + ["LOW_CONFIDENCE"],
                    evidence=[ev for ev in all_evidence if ev.type in ("action", "negated_action")],
                    scores=scores,
                )
        elif pred.margin < margin_thresh:
            return _resp(
                StatusEnum.CLARIFY,
                normalized_text=norm.normalized_text,
                slots=merged_slots,
                negated_actions=negated_list,
                clarification_question=templates["ambiguous_intent"][language_pair],
                reason_codes=reason_codes + ["AMBIGUOUS_INTENT"],
                evidence=all_evidence,
                scores=scores,
            )
        else:
            chosen_intent = pred.intent

    # Re-run slot extraction with chosen_intent hint if it affects kal or ID disambiguation
    if chosen_intent in ("BOOK_APPOINTMENT", "CANCEL_APPOINTMENT", "CHECK_APPLICATION_STATUS") and not is_short_reply:
        hinted_res = extract_slots(
            transcript,
            normalized=norm,
            reference_date=reference_date,
            lexicon=lex,
            intent_hint=chosen_intent,
            neural_entities=neural_entities,
        )
        slot_res = hinted_res
        merged_slots = dict(hinted_res.slots)
        all_evidence = list(action_evidence) + list(hinted_res.evidence)
        reason_codes = list(hinted_res.reason_codes)

    # Filter extracted slots and slot evidence to the resolved intent's schema.
    intent_spec = intents_cfg.get(chosen_intent or "", {})
    if chosen_intent in intents_cfg:
        allowed_slots: set[str] = set(intent_spec.get("required", [])) | set(
            intent_spec.get("optional", [])
        )
        for group in intent_spec.get("required_any_of", []):
            allowed_slots.update(group)
        merged_slots = {k: v for k, v in merged_slots.items() if k in allowed_slots}
        all_evidence = [
            ev
            for ev in all_evidence
            if ev.type in ("action", "negated_action") or ev.type in allowed_slots
        ]

    # Step 9: Slot validation & missing slots
    if slot_res.conflicting_slots:
        return _resp(
            StatusEnum.CLARIFY,
            normalized_text=norm.normalized_text,
            intent=chosen_intent,
            slots=merged_slots,
            negated_actions=negated_list,
            clarification_question=templates["slot_conflict"][language_pair],
            reason_codes=reason_codes,
            evidence=all_evidence,
            scores=scores,
        )

    if slot_res.ambiguous_date_reason in ("PAST_DATE", "AMBIGUOUS_DATE"):
        q_key = "past_date" if slot_res.ambiguous_date_reason == "PAST_DATE" else "ambiguous_date"
        if slot_res.ambiguous_date_reason not in reason_codes:
            reason_codes.append(slot_res.ambiguous_date_reason)
        return _resp(
            StatusEnum.CLARIFY,
            normalized_text=norm.normalized_text,
            intent=chosen_intent,
            slots=merged_slots,
            missing_slots=["date"],
            negated_actions=negated_list,
            clarification_question=templates[q_key][language_pair],
            reason_codes=reason_codes,
            evidence=all_evidence,
            scores=scores,
        )

    if slot_res.invalid_slots:
        bad_slot = slot_res.invalid_slots[0]
        q = templates.get(bad_slot, templates["consumer_id"])[language_pair]
        return _resp(
            StatusEnum.CLARIFY,
            normalized_text=norm.normalized_text,
            intent=chosen_intent,
            slots=merged_slots,
            missing_slots=list(slot_res.invalid_slots),
            negated_actions=negated_list,
            clarification_question=q,
            reason_codes=reason_codes + [f"INVALID_{bad_slot.upper()}"],
            evidence=all_evidence,
            scores=scores,
        )

    intent_spec = intents_cfg.get(chosen_intent or "", {})
    required_slots: list[str] = list(intent_spec.get("required", []))
    missing_slots = [s for s in required_slots if not merged_slots.get(s)]

    required_any_of: list[list[str]] = list(intent_spec.get("required_any_of", []))
    if required_any_of:
        satisfied = any(
            all(bool(merged_slots.get(s)) for s in group) for group in required_any_of
        )
        if not satisfied:
            missing_slots.append(required_any_of[0][0])

    if missing_slots:
        first_missing = missing_slots[0]
        q = templates.get(first_missing, templates["ambiguous_intent"])[language_pair]
        return _resp(
            StatusEnum.CLARIFY,
            normalized_text=norm.normalized_text,
            intent=chosen_intent,
            slots=merged_slots,
            missing_slots=missing_slots,
            negated_actions=negated_list,
            clarification_question=q,
            reason_codes=reason_codes + ["MISSING_SLOT"],
            evidence=all_evidence,
            scores=scores,
        )

    # Step 10: Consequential intent confirmation
    if intent_spec.get("needs_confirmation", False):
        if "NEEDS_CONFIRMATION" not in reason_codes:
            reason_codes.append("NEEDS_CONFIRMATION")
        return _resp(
            StatusEnum.CONFIRM,
            normalized_text=norm.normalized_text,
            intent=chosen_intent,
            slots=merged_slots,
            negated_actions=negated_list,
            clarification_question=_build_confirmation_prompt(
                chosen_intent or "", merged_slots, language_pair
            ),
            reason_codes=reason_codes,
            evidence=all_evidence,
            scores=scores,
        )

    # Step 11: Ready
    return _resp(
        StatusEnum.READY,
        normalized_text=norm.normalized_text,
        intent=chosen_intent,
        slots=merged_slots,
        negated_actions=negated_list,
        reason_codes=reason_codes,
        evidence=all_evidence,
        scores=scores,
    )
