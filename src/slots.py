"""Multilingual slot extraction with exact raw-transcript offsets for BhashaIntent."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml

from src.normalize import NormalizedText, normalize_text
from src.schemas import EvidenceItem

_ROOT_DIR = Path(__file__).resolve().parent.parent
_DEFAULT_LEXICON_PATH = _ROOT_DIR / "config" / "lexicon.yaml"
_IST = ZoneInfo("Asia/Kolkata")

# Punctuation/whitespace boundary that works reliably with Devanagari & Telugu combining marks.
_BOUNDARY_LEFT = r"(?<![^\s,.;:!?()\[\]{}\"'/-])"
_BOUNDARY_RIGHT = r"(?![^\s,.;:!?()\[\]{}\"'/-])"

_SERVICE_Office_STOPLIST = {
    "office",
    "service office",
    "nearest office",
    "nearest service office",
    "center",
    "service center",
    "nearest center",
    "nearest service center",
    "bill",
    "complaint",
    "appointment",
    "electricity",
    "water",
    "gas",
    "property tax",
    "status",
    "application",
    "booking",
    "number",
    "id",
    "consumer",
}

_FUTURE_CUES = (
    "book",
    "schedule",
    "appointment",
    "cancel",
    "chahiye",
    "chahte",
    "lena",
    "cheyyali",
    "cheyali",
    "kavali",
    "kaavali",
    "बुक",
    "अपॉइंटमेंट",
    "अपाइंटमेंट",
    "कैंसिल",
    "करना",
    "चाहिए",
    "బుక్",
    "అపాయింట్మెంట్",
    "క్యాన్సిల్",
    "చేయాలి",
    "కావాలి",
)

_FAULT_TO_CATEGORY: list[tuple[str, str]] = [
    ("bijli", "power_outage"),
    ("light", "power_outage"),
    ("current", "power_outage"),
    ("power", "power_outage"),
    ("बिजली", "power_outage"),
    ("लाइट", "power_outage"),
    ("करंट", "power_outage"),
    ("కరెంట్", "power_outage"),
    ("పవర్", "power_outage"),
    ("paani", "water_supply"),
    ("pani", "water_supply"),
    ("neellu", "water_supply"),
    ("water", "water_supply"),
    ("पानी", "water_supply"),
    ("నీళ్ళు", "water_supply"),
    ("నీళ్లు", "water_supply"),
    ("streetlight", "streetlight"),
    ("street light", "streetlight"),
    ("स्ट्रीट लाइट", "streetlight"),
    ("వీధి లైట్", "streetlight"),
    ("kachra", "garbage"),
    ("garbage", "garbage"),
    ("कचरा", "garbage"),
    ("చెత్త", "garbage"),
]


@dataclass
class _Candidate:
    value: Any
    start: int
    end: int
    source: str = "lexicon"


@dataclass
class SlotExtractionResult:
    slots: dict[str, Any] = field(default_factory=dict)
    evidence: list[EvidenceItem] = field(default_factory=list)
    reason_codes: list[str] = field(default_factory=list)
    invalid_slots: list[str] = field(default_factory=list)
    conflicting_slots: list[str] = field(default_factory=list)
    ambiguous_date_reason: str | None = None
    correction_spans: list[tuple[int, int]] = field(default_factory=list)


def load_lexicon(path: Path | str = _DEFAULT_LEXICON_PATH) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _compile_phrase_pattern(phrase: str) -> re.Pattern[str]:
    escaped = re.escape(phrase.strip())
    return re.compile(f"{_BOUNDARY_LEFT}{escaped}{_BOUNDARY_RIGHT}", re.IGNORECASE)


def _find_phrase_matches(
    text: str,
    phrases: list[str],
) -> list[tuple[int, int, str]]:
    matches: list[tuple[int, int, str]] = []
    for phrase in sorted(phrases, key=len, reverse=True):
        if not phrase or not phrase.strip():
            continue
        pat = _compile_phrase_pattern(phrase)
        for m in pat.finditer(text):
            matches.append((m.start(), m.end(), phrase))
    return matches


def _dedupe_overlapping(candidates: list[_Candidate]) -> list[_Candidate]:
    """Keep longest non-overlapping candidates; break ties by earliest start."""
    ordered = sorted(candidates, key=lambda c: (-(c.end - c.start), c.start))
    kept: list[_Candidate] = []
    for cand in ordered:
        if any(not (cand.end <= k.start or cand.start >= k.end) for k in kept):
            continue
        kept.append(cand)
    kept.sort(key=lambda c: c.start)
    return kept


def _find_correction_markers(text: str, markers: list[str]) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for marker in sorted(markers, key=len, reverse=True):
        pat = _compile_phrase_pattern(marker)
        for m in pat.finditer(text):
            spans.append((m.start(), m.end()))
    return spans


def _resolve_candidates(
    slot_name: str,
    candidates: list[_Candidate],
    transcript: str,
    correction_markers: list[str],
    result: SlotExtractionResult,
) -> None:
    if not candidates:
        return
    clean = _dedupe_overlapping(candidates)
    if not clean:
        return

    # Collapse consecutive identical values.
    distinct: list[_Candidate] = [clean[0]]
    for cand in clean[1:]:
        if cand.value != distinct[-1].value:
            distinct.append(cand)

    if len(distinct) == 1:
        winner = distinct[0]
        result.slots[slot_name] = winner.value
        result.evidence.append(EvidenceItem(type=slot_name, start=winner.start, end=winner.end))
        return

    # Multiple distinct candidate values: check for correction markers between spans.
    all_corrected = True
    for prev, curr in zip(distinct, distinct[1:]):
        between = transcript[prev.end : curr.start]
        markers_found = _find_correction_markers(between, correction_markers)
        if not markers_found:
            all_corrected = False
            break
        for ms, me in markers_found:
            result.correction_spans.append((prev.end + ms, prev.end + me))

    if all_corrected:
        winner = distinct[-1]
        result.slots[slot_name] = winner.value
        result.evidence.append(EvidenceItem(type=slot_name, start=winner.start, end=winner.end))
        if "SELF_CORRECTED" not in result.reason_codes:
            result.reason_codes.append("SELF_CORRECTED")
    else:
        if slot_name not in result.conflicting_slots:
            result.conflicting_slots.append(slot_name)
        if "SLOT_CONFLICT" not in result.reason_codes:
            result.reason_codes.append("SLOT_CONFLICT")


def _parse_reference_date(reference_date: str | dt.date | None) -> dt.date:
    if reference_date is None:
        return dt.datetime.now(_IST).date()
    if isinstance(reference_date, dt.date):
        return reference_date
    return dt.date.fromisoformat(reference_date)


def _extract_dates(
    transcript: str,
    ref_date: dt.date,
    lexicon: dict[str, Any],
    intent_hint: str | None,
) -> tuple[list[_Candidate], str | None, list[tuple[int, int]], bool]:
    """Return (date_candidates, ambiguous_or_past_reason, all_date_spans, invalid_date)."""
    candidates: list[_Candidate] = []
    all_spans: list[tuple[int, int]] = []
    reason: str | None = None
    invalid_date = False

    # 1. Explicit ISO YYYY-MM-DD
    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", transcript):
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        all_spans.append((m.start(), m.end()))
        try:
            parsed = dt.date(y, mo, d)
            candidates.append(_Candidate(value=parsed, start=m.start(), end=m.end(), source="iso"))
        except ValueError:
            invalid_date = True

    # 2. DD/MM/YYYY or DD-MM-YYYY
    for m in re.finditer(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", transcript):
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        all_spans.append((m.start(), m.end()))
        try:
            parsed = dt.date(y, mo, d)
            candidates.append(_Candidate(value=parsed, start=m.start(), end=m.end(), source="dmy"))
        except ValueError:
            invalid_date = True

    date_terms = lexicon.get("date_terms", {})

    # 3. Relative terms (day_after before tomorrow)
    for key, delta in (("day_after", 2), ("tomorrow", 1), ("today", 0), ("yesterday", -1)):
        for s, e, _ in _find_phrase_matches(transcript, date_terms.get(key, [])):
            all_spans.append((s, e))
            candidates.append(
                _Candidate(value=ref_date + dt.timedelta(days=delta), start=s, end=e, source=key)
            )

    # 4. Ambiguous "kal" / "कल"
    future_facing = intent_hint in ("BOOK_APPOINTMENT", "CANCEL_APPOINTMENT") or any(
        _compile_phrase_pattern(cue).search(transcript) for cue in _FUTURE_CUES
    )
    for s, e, _ in _find_phrase_matches(transcript, date_terms.get("ambiguous_kal", [])):
        all_spans.append((s, e))
        if future_facing:
            candidates.append(
                _Candidate(
                    value=ref_date + dt.timedelta(days=1),
                    start=s,
                    end=e,
                    source="kal_future",
                )
            )
        else:
            reason = "AMBIGUOUS_DATE"

    # 5. Weekdays
    weekdays_map = date_terms.get("weekdays", {})
    for wd_key, phrases in weekdays_map.items():
        wd = int(wd_key)
        for s, e, _ in _find_phrase_matches(transcript, phrases):
            all_spans.append((s, e))
            if wd == ref_date.weekday():
                reason = "AMBIGUOUS_DATE"
            else:
                days_ahead = (wd - ref_date.weekday()) % 7
                candidates.append(
                    _Candidate(
                        value=ref_date + dt.timedelta(days=days_ahead),
                        start=s,
                        end=e,
                        source="weekday",
                    )
                )

    return candidates, reason, all_spans, invalid_date


def _extract_ids(
    transcript: str,
    normalized: NormalizedText,
    date_spans: list[tuple[int, int]],
    intent_hint: str | None,
    correction_markers: list[str],
    result: SlotExtractionResult,
) -> None:
    app_cands: list[_Candidate] = []
    apt_cands: list[_Candidate] = []
    con_cands: list[_Candidate] = []

    occupied_spans: list[tuple[int, int]] = list(date_spans)

    # 1. Explicit prefixed alphanumeric IDs (APP-1024, APT-009); suffix must contain at least one digit.
    for m in re.finditer(r"\b(APP|APPL)[- ]?((?=[A-Za-z0-9]*\d)[A-Za-z0-9]{2,12})\b", transcript, re.IGNORECASE):
        val = f"{m.group(1).upper()}-{m.group(2)}" if "-" in m.group(0) or " " in m.group(0) else m.group(0).upper()
        app_cands.append(_Candidate(value=val, start=m.start(), end=m.end(), source="prefix"))
        occupied_spans.append((m.start(), m.end()))

    for m in re.finditer(r"\b(APT|APPT)[- ]?((?=[A-Za-z0-9]*\d)[A-Za-z0-9]{2,12})\b", transcript, re.IGNORECASE):
        val = f"{m.group(1).upper()}-{m.group(2)}" if "-" in m.group(0) or " " in m.group(0) else m.group(0).upper()
        apt_cands.append(_Candidate(value=val, start=m.start(), end=m.end(), source="prefix"))
        occupied_spans.append((m.start(), m.end()))

    # 2. Digit spans from NormalizedText (raw digits + number words)
    app_cue_re = re.compile(
        r"(application|apply|आवेदन|अप्लीकेशन|అప్లికేషన్)", re.IGNORECASE
    )
    apt_cue_re = re.compile(
        r"(appointment|booking|appt|अपॉइंटमेंट|अपाइंटमेंट|అపాయింట్మెంట్|బుకింగ్)",
        re.IGNORECASE,
    )
    con_cue_re = re.compile(
        r"(consumer|account|meter|number|no\.?|id|उपभोक्ता|नंबर|कंस्यूमर|కన్స్యూమర్|నంబర్)",
        re.IGNORECASE,
    )

    for span in normalized.digit_spans:
        if any(not (span.end <= os or span.start >= oe) for os, oe in occupied_spans):
            continue

        val = str(span.value)
        win_start = max(0, span.start - 45)
        win_end = min(len(transcript), span.end + 25)
        context_win = transcript[win_start:win_end]

        has_app_cue = bool(app_cue_re.search(context_win))
        has_apt_cue = bool(apt_cue_re.search(context_win))
        has_con_cue = bool(con_cue_re.search(context_win))

        if has_app_cue or (intent_hint == "CHECK_APPLICATION_STATUS" and not has_apt_cue and not has_con_cue):
            if 4 <= len(val) <= 16:
                app_cands.append(_Candidate(value=val, start=span.start, end=span.end, source="digits"))
            else:
                if "application_id" not in result.invalid_slots:
                    result.invalid_slots.append("application_id")
        elif has_apt_cue or (intent_hint in ("BOOK_APPOINTMENT", "CANCEL_APPOINTMENT") and not has_con_cue):
            if 3 <= len(val) <= 16:
                apt_cands.append(_Candidate(value=val, start=span.start, end=span.end, source="digits"))
            else:
                if "appointment_id" not in result.invalid_slots:
                    result.invalid_slots.append("appointment_id")
        else:
            if 4 <= len(val) <= 12:
                con_cands.append(_Candidate(value=val, start=span.start, end=span.end, source="digits"))
            elif has_con_cue:
                if "consumer_id" not in result.invalid_slots:
                    result.invalid_slots.append("consumer_id")

    _resolve_candidates("application_id", app_cands, transcript, correction_markers, result)
    _resolve_candidates("appointment_id", apt_cands, transcript, correction_markers, result)
    _resolve_candidates("consumer_id", con_cands, transcript, correction_markers, result)


def _extract_locations(
    transcript: str,
    date_spans: list[tuple[int, int]],
    correction_markers: list[str],
    result: SlotExtractionResult,
) -> None:
    loc_cands: list[_Candidate] = []

    stop_words = (
        r"(?=,|\.|!|\?|;|$|\b(?:and|or|aur|mariyu|ka|ki|ke|for|to|from|check|pay|book|cancel|"
        r"register|file|lodge|find|nearest|office|service|center|bill|complaint|appointment|"
        r"status|kahan|ekkada|hai|undi|karo|karna|cheyyi|cheyali|today|tomorrow|yesterday|"
        r"aaj|kal|repu|eroju)\b)"
    )

    # Pattern A: preposition + locality name (e.g. "in Madhapur", "near Gachibowli", "Hitech City lo")
    prep_after = re.compile(
        r"(?:^|[\s,])(?:in|at|near|around|mein|me|ke paas|paas|में|के पास|पास)\s+"
        rf"([A-Za-z0-9\u0900-\u097F\u0C00-\u0C7F][A-Za-z0-9\u0900-\u097F\u0C00-\u0C7F\s\-]{{1,45}}?)"
        rf"{stop_words}",
        re.IGNORECASE,
    )
    for m in prep_after.finditer(transcript):
        raw_loc = m.group(1).strip(" ,.-")
        if not raw_loc or raw_loc.lower() in _SERVICE_Office_STOPLIST:
            continue
        if raw_loc.lower() in {"ghar", "mere ghar", "home", "house", "intlo", "maa intlo"}:
            continue
        if any(kw in raw_loc.lower() for kw in ("bijli", "paani", "pani", "current", "neellu", "nahi", "ledu", "ravatledu", "aa rahi", "aa raha", "office", "service", "bill", "complaint")):
            continue
        if any(not (m.end(1) <= ds or m.start(1) >= de) for ds, de in date_spans):
            continue
        if 2 <= len(raw_loc) <= 80:
            loc_cands.append(_Candidate(value=raw_loc, start=m.start(1), end=m.end(1), source="prep"))

    # Pattern B: postposition (Telugu "lo"/"daggara", Hindi "mein") after locality name
    post_prep = re.compile(
        r"([A-Za-z0-9\u0900-\u097F\u0C00-\u0C7F][A-Za-z0-9\u0900-\u097F\u0C00-\u0C7F\s\-]{1,40}?)"
        r"\s+(?:lo|daggara|deggara|mein|ke paas|లో|దగ్గర|में|के पास)\b",
        re.IGNORECASE,
    )
    for m in post_prep.finditer(transcript):
        raw_loc = m.group(1).strip(" ,.-")
        # Trim leading action/service words if captured
        raw_loc_tokens = raw_loc.split()
        if len(raw_loc_tokens) > 3:
            raw_loc_tokens = raw_loc_tokens[-3:]
        trimmed = " ".join(raw_loc_tokens)
        if not trimmed or trimmed.lower() in _SERVICE_Office_STOPLIST:
            continue
        if trimmed.lower() in {"ghar", "mere ghar", "home", "house", "intlo", "maa intlo"}:
            continue
        if any(kw in trimmed.lower() for kw in ("office", "service", "bill", "complaint", "appointment", "water", "electricity", "bijli", "paani", "current", "neellu")):
            continue
        start_idx = m.start(1) + (len(m.group(1)) - len(trimmed))
        if 2 <= len(trimmed) <= 80:
            loc_cands.append(_Candidate(value=trimmed, start=start_idx, end=start_idx + len(trimmed), source="post"))

    # Pattern C: explicit locality suffix (e.g. "Banjara Hills", "Madhapur", "Jubilee Hills", "Kukatpally", "Indira Nagar")
    suffix_pat = re.compile(
        r"\b([A-Za-z\u0900-\u097F\u0C00-\u0C7F]+(?:\s+[A-Za-z0-9\u0900-\u097F\u0C00-\u0C7F]+){0,2}\s+"
        r"(?:nagar|colony|road|ward|puram|guda|pet|palli|basti|chowk|sector|layout|enclave|vihar|hills|park|garden))\b",
        re.IGNORECASE,
    )
    for m in suffix_pat.finditer(transcript):
        raw_loc = m.group(1).strip(" ,.-")
        if raw_loc.lower() in _SERVICE_Office_STOPLIST:
            continue
        if 2 <= len(raw_loc) <= 80:
            loc_cands.append(_Candidate(value=raw_loc, start=m.start(1), end=m.end(1), source="suffix"))

    _resolve_candidates("location", loc_cands, transcript, correction_markers, result)


def extract_slots(
    transcript: str,
    normalized: NormalizedText | None = None,
    reference_date: str | dt.date | None = None,
    lexicon: dict[str, Any] | None = None,
    intent_hint: str | None = None,
    neural_entities: list[dict[str, Any]] | None = None,
) -> SlotExtractionResult:
    """Extract all supported slots with exact raw-transcript offsets."""
    result = SlotExtractionResult()
    if not transcript or not transcript.strip():
        return result

    lex = lexicon if lexicon is not None else load_lexicon()
    norm = normalized if normalized is not None else normalize_text(transcript)
    ref_date = _parse_reference_date(reference_date)
    correction_markers: list[str] = lex.get("correction_markers", [])

    # 1. Service
    service_cands: list[_Candidate] = []
    for svc, phrases in (lex.get("services") or {}).items():
        for s, e, _ in _find_phrase_matches(transcript, phrases):
            service_cands.append(_Candidate(value=svc, start=s, end=e))
    _resolve_candidates("service", service_cands, transcript, correction_markers, result)

    # 2. Complaint category
    cat_cands: list[_Candidate] = []
    for cat, phrases in (lex.get("complaint_categories") or {}).items():
        for s, e, _ in _find_phrase_matches(transcript, phrases):
            cat_cands.append(_Candidate(value=cat, start=s, end=e))
    # Also map fault_descriptions that indicate a complaint category
    for s, e, phrase in _find_phrase_matches(transcript, lex.get("fault_descriptions") or []):
        low = phrase.lower()
        for key, cat in _FAULT_TO_CATEGORY:
            if key in low:
                cat_cands.append(_Candidate(value=cat, start=s, end=e, source="fault"))
                break
    _resolve_candidates("complaint_category", cat_cands, transcript, correction_markers, result)

    # 3. Dates
    date_cands, date_reason, date_spans, invalid_date = _extract_dates(
        transcript, ref_date, lex, intent_hint
    )
    if invalid_date:
        result.invalid_slots.append("date")
    if date_cands:
        _resolve_candidates("date", date_cands, transcript, correction_markers, result)
        if "date" in result.slots:
            resolved_dt = result.slots["date"]
            if isinstance(resolved_dt, dt.date):
                if resolved_dt < ref_date:
                    del result.slots["date"]
                    result.ambiguous_date_reason = "PAST_DATE"
                else:
                    result.slots["date"] = resolved_dt.isoformat()
    elif date_reason is not None:
        result.ambiguous_date_reason = date_reason

    # 4. IDs (consumer_id, application_id, appointment_id)
    _extract_ids(transcript, norm, date_spans, intent_hint, correction_markers, result)

    # 5. Location
    _extract_locations(transcript, date_spans, correction_markers, result)

    # 6. Fuse contextual neural BIO entity spans (fills missing slots & catches unseen localities/typos)
    if neural_entities:
        for ent in neural_entities:
            etype = str(ent.get("type", "")).lower()
            es = int(ent.get("start", 0))
            ee = int(ent.get("end", 0))
            raw_val = str(ent.get("value") or transcript[es:ee]).strip(" ,.?!;:-")
            if not raw_val or ee <= es:
                continue
            if etype == "location" and "location" not in result.slots and "location" not in result.conflicting_slots:
                low = raw_val.lower()
                if low not in _SERVICE_Office_STOPLIST and low not in {"ghar", "mere ghar", "home", "house", "intlo", "maa intlo"}:
                    if not any(not (ee <= ds or es >= de) for ds, de in date_spans) and 2 <= len(raw_val) <= 80:
                        result.slots["location"] = raw_val
                        result.evidence.append(EvidenceItem(type="location", start=es, end=ee))
            elif etype == "service" and "service" not in result.slots:
                # Fuzzy map via lexicon substrings
                low = raw_val.lower()
                for svc, phrases in (lex.get("services") or {}).items():
                    if any(ph.lower() in low or low in ph.lower() for ph in phrases):
                        result.slots["service"] = svc
                        result.evidence.append(EvidenceItem(type="service", start=es, end=ee))
                        break
            elif etype == "complaint_category" and "complaint_category" not in result.slots:
                low = raw_val.lower()
                for cat, phrases in (lex.get("complaint_categories") or {}).items():
                    if any(ph.lower() in low or low in ph.lower() for ph in phrases):
                        result.slots["complaint_category"] = cat
                        result.evidence.append(EvidenceItem(type="complaint_category", start=es, end=ee))
                        break
            elif etype in ("consumer_id", "application_id", "appointment_id") and etype not in result.slots:
                sub_norm = normalize_text(raw_val)
                if sub_norm.digit_spans:
                    val = str(sub_norm.digit_spans[0].value)
                    if etype == "consumer_id" and 4 <= len(val) <= 12:
                        result.slots[etype] = val
                        result.evidence.append(EvidenceItem(type=etype, start=es, end=ee))
                    elif etype in ("application_id", "appointment_id") and re.match(r"^[A-Za-z0-9-]{3,16}$", raw_val):
                        result.slots[etype] = raw_val.upper() if raw_val.upper().startswith(("APP", "APT")) else val
                        result.evidence.append(EvidenceItem(type=etype, start=es, end=ee))
            elif etype == "date" and "date" not in result.slots and result.ambiguous_date_reason is None:
                dc, dr, _, _ = _extract_dates(raw_val, ref_date, lex, intent_hint)
                if dc:
                    resolved = dc[-1].value
                    if isinstance(resolved, dt.date) and resolved >= ref_date:
                        result.slots["date"] = resolved.isoformat()
                        result.evidence.append(EvidenceItem(type="date", start=es, end=ee))
                elif dr:
                    result.ambiguous_date_reason = dr

    return result
