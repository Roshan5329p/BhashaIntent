"""Build the unified custom Hindi-Telugu-English dialogue dataset (data/unified/).

Features:
  - 7 language/script varieties:
      hi_devanagari, hi_roman, hinglish, te_telugu, te_roman, tenglish, hi_te_en_mixed
  - All 9 BhashaIntent intents
  - Group-disjoint splits by family_id (and external source_dialogue_id) -> ZERO leakage
  - Formal & informal phrasing, regional variants, spelling typos, negation vs fault
    descriptions, self-corrections, missing-slot clarifications, follow-up dialogue turns
    with dialogue_context, and multi-intent requests
  - Authentic out-of-scope UNKNOWN examples from downloaded Amazon MASSIVE (hi-IN, te-IN)
    and LingoIITGN IndicTalk (Hindi, Telugu) — excluding calendar/reminder intents that
    could collide with BOOK_APPOINTMENT
  - Exact entity_spans [{type, start, end, value}] verified against text[start:end]
  - Exports data/unified/review_queue.jsonl for native speaker review
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import re
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
EXTERNAL_DIR = REPO_ROOT / "data" / "external"
OUT_DIR = REPO_ROOT / "data" / "unified"

SEED = 20261223

# Localities (kept rich & diverse; unseen_eval.jsonl uses a separate disjoint set)
LOCATIONS = [
    ("Madhapur", "माधापुर", "మాదాపూర్"),
    ("Gachibowli", "गचीबोवली", "గచ్చిబౌలి"),
    ("Kukatpally", "कुकटपल्ली", "కూకట్‌పల్లి"),
    ("Indiranagar", "इंदिरानगर", "ఇందిరానగర్"),
    ("Koramangala", "कोरमंगला", "కోరమంగళ"),
    ("Banjara Hills", "बंजारा हिल्स", "బంజారా హిల్స్"),
    ("Jubilee Hills", "जुबली हिल्स", "జూబ్లీ హిల్స్"),
    ("Secunderabad", "सिकंदराबाद", "సికింద్రాబాద్"),
    ("Ameerpet", "अमीरपेट", "అమీర్‌పేట"),
    ("Begumpet", "बेगमपेट", "బేగంపేట"),
    ("Dilsukhnagar", "दिलसुखनगर", "దిల్‌సుఖ్‌నగర్"),
    ("Miyapur", "मियापुर", "మియాపూర్"),
    ("LB Nagar", "एलबी नगर", "ఎల్బీ నగర్"),
    ("Warangal", "वारंगल", "వరంగల్"),
    ("Vijayawada", "विजयवाड़ा", "విజయవాడ"),
    ("Visakhapatnam", "विशाखापट्टनम", "విశాఖపట్నం"),
    ("Saket", "साकेत", "సాకేత్"),
    ("Lajpat Nagar", "लाजपत नगर", "లజ్‌పత్ నగర్"),
    ("Rohini", "रोहिणी", "రోహిణి"),
    ("Andheri", "अंधेरी", "అంధేరి"),
]

SERVICES = [
    ("electricity", "बिजली", "bijli", "విద్యుత్", "కరెంట్", "current", "electricity"),
    ("water", "पानी", "paani", "నీరు", "నీళ్ళు", "neellu", "water"),
    ("property_tax", "प्रॉपर्टी टैक्स", "property tax", "ఇంటి పన్ను", "ప్రాపర్టీ టాక్స్", "inti pannu", "house tax"),
    ("gas", "गैस", "gas", "గ్యాస్", "గ్యాస్", "gas", "gas"),
]

COMPLAINT_FAULTS = [
    ("power_outage", "बिजली नहीं आ रही", "bijli nahi aa rahi", "కరెంట్ రావట్లేదు", "current ravatledu", "power cut hai", "power ledu"),
    ("power_outage", "लाइट बंद है", "light nahi hai", "కరెంట్ పోయింది", "current poindi", "no electricity", "current ledu"),
    ("water_supply", "पानी नहीं आ रहा", "paani nahi aa raha", "నీళ్ళు రావట్లేదు", "neellu ravatledu", "water supply band hai", "water ravatledu"),
    ("streetlight", "स्ट्रीट लाइट खराब है", "streetlight nahi chal rahi", "వీధి లైట్ పనిచేయట్లేదు", "street light panicheyatledu", "street light kharab hai", "streetlight work avvatledu"),
    ("garbage", "कचरा नहीं उठा", "kachra nahi utha", "చెత్త తీయలేదు", "chetha collect cheyatledu", "garbage pick up nahi hua", "garbage collect avvaledu"),
    ("billing", "बिल ज्यादा आया है", "bill zyada aa gaya", "బిల్ ఎక్కువ వచ్చింది", "bill ekkuva vachindi", "wrong bill aaya hai", "bill mistake undi"),
    ("other", "नाली जाम है", "naali jam hai", "డ్రైనేజీ బ్లాక్ అయింది", "drainage block ayindi", "drainage overflow ho raha", "drainage issue undi"),
]

WEEKDAYS = [
    ("Monday", "सोमवार", "somvar", "సోమవారం", "somavaram", "2026-12-28"),
    ("Tuesday", "मंगलवार", "mangalvar", "మంగళవారం", "mangalavaram", "2026-12-29"),
    ("Thursday", "गुरुवार", "guruvar", "గురువారం", "guruvaram", "2026-12-24"),
    ("Friday", "शुक्रवार", "shukravar", "శుక్రవారం", "shukravaram", "2026-12-25"),
    ("Saturday", "शनिवार", "shanivar", "శనివారం", "shanivaram", "2026-12-26"),
    ("Sunday", "रविवार", "ravivar", "ఆదివారం", "aadivaram", "2026-12-27"),
]

CONSUMER_IDS = ["004521", "045129", "001234", "4521", "782341", "009876", "120456", "007890", "334455", "005612", "881122", "003210"]
SPOKEN_CONSUMER_IDS = [
    ("zero zero four five two one", "004521"),
    ("zero four five one two nine", "045129"),
    ("double zero four five two one", "004521"),
    ("zero zero one two three four", "001234"),
    ("nine eight seven six", "9876"),
    ("four five two one", "4521"),
    ("zero zero seven eight nine zero", "007890"),
]
APP_IDS = ["APP-0042", "APP-1024", "APP-7781", "APPL-0095", "APP-5501", "APP-0318", "APP-9021", "APP-0011"]
APT_IDS = ["APT-009", "APT-104", "APT-0042", "APPT-215", "APT-887", "APT-003", "APT-512", "APT-019"]

TYPO_MAP = {
    "electricity": ["electricty", "eletricity", "electriciti"],
    "appointment": ["apointment", "appoinment", "appointmnt"],
    "complaint": ["complant", "compalint", "complint"],
    "application": ["aplication", "applicaton", "appication"],
    "consumer": ["consumr", "consmr", "cosumer"],
    "register": ["regster", "rgister", "resigter"],
    "status": ["stats", "staus"],
    "check": ["chek", "chck"],
    "cancel": ["cancl", "cancell"],
    "nearest": ["nerest", "nearst"],
    "service": ["srvice", "servce"],
    "amount": ["amnt", "amout"],
    "tomorrow": ["tomorow", "tmrw"],
    "please": ["plz", "pls"],
}

# MASSIVE intents that are safe out-of-scope UNKNOWNs (exclude calendar/reminder/alarm overlap? Keep weather, music, cooking, news, QA, email, game, etc.)
SAFE_MASSIVE_UNKNOWN_INTENTS = {
    "weather_query",
    "play_music",
    "music_query",
    "cooking_recipe",
    "cooking_query",
    "news_query",
    "qa_factoid",
    "qa_definition",
    "qa_currency",
    "qa_maths",
    "recommendation_movies",
    "recommendation_events",
    "transport_traffic",
    "transport_query",
    "takeaway_order",
    "takeaway_query",
    "social_query",
    "general_quirky",
    "general_joke",
    "audio_volume_up",
    "audio_volume_down",
    "iot_hue_lighton",
    "iot_hue_lightoff",
    "iot_coffee",
    "alarm_query",
    "datetime_query",
}


def _lang_meta(lang: str) -> tuple[str, str]:
    if lang == "hi_devanagari":
        return "hi-en", "devanagari"
    if lang == "hi_roman":
        return "hi-en", "latin"
    if lang == "hinglish":
        return "hi-en", "latin"
    if lang == "te_telugu":
        return "te-en", "telugu"
    if lang == "te_roman":
        return "te-en", "latin"
    if lang == "tenglish":
        return "te-en", "latin"
    return "te-en", "mixed"


def _maybe_apply_typo(text: str, spans: list[dict[str, Any]], rng: random.Random, prob: float = 0.22) -> tuple[str, list[dict[str, Any]]]:
    """Apply a realistic typo outside entity spans so exact offsets stay 100% valid."""
    if rng.random() > prob:
        return text, spans

    occupied = [(s["start"], s["end"]) for s in spans]
    for word, variants in TYPO_MAP.items():
        m = re.search(rf"\b{re.escape(word)}\b", text, re.IGNORECASE)
        if not m:
            continue
        ms, me = m.start(), m.end()
        if any(not (me <= os or ms >= oe) for os, oe in occupied):
            continue
        rep = rng.choice(variants)
        delta = len(rep) - (me - ms)
        new_text = text[:ms] + rep + text[me:]
        new_spans = []
        for s in spans:
            ns, ne = s["start"], s["end"]
            if ns >= me:
                ns += delta
                ne += delta
            new_spans.append({**s, "start": ns, "end": ne, "value": new_text[ns:ne]})
        return new_text, new_spans
    return text, spans


def _build_record(
    rec_id: str,
    family_id: str,
    text: str,
    language: str,
    intent: str,
    slots: dict[str, Any],
    span_specs: list[tuple[str, str]],
    expected_status: str,
    negated_actions: list[str] | None = None,
    dialogue_flags: dict[str, bool] | None = None,
    dialogue_context: dict[str, Any] | None = None,
    source: str = "synthetic_custom",
    external_origin: str | None = None,
    review_status: str = "needs_native_review",
    rng: random.Random | None = None,
    allow_typo: bool = True,
) -> dict[str, Any]:
    lp, script = _lang_meta(language)
    # Detect actual mixed script if Latin + Indic coexist
    has_deva = bool(re.search(r"[\u0900-\u097F]", text))
    has_telu = bool(re.search(r"[\u0C00-\u0C7F]", text))
    has_latn = bool(re.search(r"[A-Za-z]", text))
    if (has_deva or has_telu) and has_latn:
        script = "mixed"
    elif has_deva:
        script = "devanagari"
    elif has_telu:
        script = "telugu"
    else:
        script = "latin"

    entity_spans: list[dict[str, Any]] = []
    used: list[tuple[int, int]] = []
    # Match longest substrings first; locate last occurrence when correction happens
    for etype, substr in span_specs:
        if not substr:
            continue
        idx = text.find(substr)
        # Avoid overlapping with an already claimed span
        while idx != -1:
            end = idx + len(substr)
            if not any(not (end <= us or idx >= ue) for us, ue in used):
                entity_spans.append({"type": etype, "start": idx, "end": end, "value": text[idx:end]})
                used.append((idx, end))
                break
            idx = text.find(substr, idx + 1)

    if allow_typo and rng is not None and script in ("latin", "mixed"):
        text, entity_spans = _maybe_apply_typo(text, entity_spans, rng)

    entity_spans.sort(key=lambda s: s["start"])
    # Verify exact alignment invariant
    for s in entity_spans:
        assert text[s["start"]:s["end"]] == s["value"], f"Span mismatch in {rec_id}: {s} vs {text}"

    flags = {
        "has_negation": bool(negated_actions),
        "has_correction": False,
        "is_multi_intent": False,
        "needs_clarification": expected_status == "clarify",
    }
    if dialogue_flags:
        flags.update(dialogue_flags)

    return {
        "id": rec_id,
        "family_id": family_id,
        "text": text,
        "language": language,
        "language_pair": lp,
        "script": script,
        "intent": intent,
        "slots": slots,
        "entity_spans": entity_spans,
        "negated_actions": negated_actions or [],
        "dialogue_flags": flags,
        "dialogue_context": dialogue_context,
        "expected_status": expected_status,
        "source": source,
        "external_origin": external_origin,
        "review_status": review_status,
    }


def _generate_custom_records(rng: random.Random) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    seq = 0

    def next_id(prefix: str) -> str:
        nonlocal seq
        seq += 1
        return f"{prefix}_{seq:05d}"

    def svc_word(svc_tuple: tuple[str, ...], lang: str) -> str:
        canon, deva, hrom, telu, telu_mix, trom, eng = svc_tuple
        if lang == "hi_devanagari":
            return deva
        if lang == "hi_roman":
            return hrom
        if lang == "hinglish":
            return rng.choice([eng, hrom])
        if lang == "te_telugu":
            return rng.choice([telu, telu_mix])
        if lang == "te_roman":
            return trom
        if lang == "tenglish":
            return rng.choice([eng, trom])
        return rng.choice([eng, hrom, trom])

    def loc_word(loc_tuple: tuple[str, str, str], lang: str) -> str:
        eng, deva, telu = loc_tuple
        if lang == "hi_devanagari":
            return deva
        if lang == "te_telugu":
            return telu
        return eng

    def day_word(day_tuple: tuple[str, ...], lang: str) -> str:
        eng, deva, hrom, telu, trom, _ = day_tuple
        if lang == "hi_devanagari":
            return deva
        if lang == "hi_roman":
            return hrom
        if lang == "hinglish":
            return eng
        if lang == "te_telugu":
            return telu
        if lang == "te_roman":
            return trom
        return eng

    # ── Template families per (intent, language) ─────────────────────────
    # Every family_id is structurally distinct so train/dev/test splits have zero leakage.

    # 1. CHECK_BILL (12 families per language style -> 7 languages * ~10 variants)
    check_bill_families: dict[str, list[tuple[str, str]]] = {
        "hi_devanagari": [
            ("cb_f01", "मेरा {svc} का बिल कितना आया है?"),
            ("cb_f02", "कृपया {svc} बिल चेक करें"),
            ("cb_f03", "कंस्यूमर नंबर {cid} का {svc} बिल बताओ"),
            ("cb_f04", "इस महीने का {svc} बिल अमाउंट देख लो, नंबर {cid}"),
            ("cb_f05", "जरा चेक करके बताओ {svc} बिल बाकी है क्या"),
            ("cb_f06", "मेरे खाते {cid} पर {svc} का कितना पैसा बकाया है"),
            ("cb_f07", "सिर्फ {svc} बिल देखना है, पेमेंट नहीं करना"),
            ("cb_f08", "भाई {svc} का बिल स्टेटमेंट दिखाना"),
            ("cb_f09", "क्या मेरा {svc} बिल जनरेट हो गया? कंस्यूमर {cid}"),
            ("cb_f10", "मुझे बस {svc} बिल की रकम जाननी है"),
        ],
        "hi_roman": [
            ("cb_f01", "mera {svc} ka bill kitna aaya hai"),
            ("cb_f02", "kripya {svc} bill dekho"),
            ("cb_f03", "consumer number {cid} ka {svc} bill batao"),
            ("cb_f04", "is mahine ka {svc} bill kitna hua {cid}"),
            ("cb_f05", "zara batao {svc} bill baki hai kya"),
            ("cb_f06", "mere khate {cid} par {svc} ka kitna paisa baki hai"),
            ("cb_f07", "sirf {svc} bill dekhna hai pay nahi karna"),
            ("cb_f08", "bhaiya {svc} bill kitna pending hai"),
            ("cb_f09", "kya mera {svc} bill aa gaya number {cid}"),
            ("cb_f10", "mujhe bas {svc} bill ki rakam janni hai"),
        ],
        "hinglish": [
            ("cb_f01", "pls check my {svc} bill amount"),
            ("cb_f02", "{svc} bill kitna due hai check karo"),
            ("cb_f03", "check {svc} bill for consumer {cid}"),
            ("cb_f04", "this month {svc} bill kitna aaya {cid}"),
            ("cb_f05", "can you tell my pending {svc} bill"),
            ("cb_f06", "bill pay mat karna sirf {svc} amount check karo"),
            ("cb_f07", "bro mera {svc} bill dikha do"),
            ("cb_f08", "how much is my {svc} bill consumer number {cid}"),
            ("cb_f09", "just view {svc} bill details no payment"),
            ("cb_f10", "check karna hai {svc} ka bill {cid}"),
        ],
        "te_telugu": [
            ("cb_f01", "నా {svc} బిల్ ఎంత వచ్చింది?"),
            ("cb_f02", "దయచేసి {svc} బిల్ చెక్ చెయ్యండి"),
            ("cb_f03", "కన్స్యూమర్ నంబర్ {cid} కి {svc} బిల్ చెప్పండి"),
            ("cb_f04", "ఈ నెల {svc} బిల్ ఎంత అయిందో చూడాలి {cid}"),
            ("cb_f05", "నా {svc} బిల్ పెండింగ్ ఉందా చెప్పరా"),
            ("cb_f06", "కేవలం {svc} బిల్ చూడాలి, కట్టొద్దు"),
            ("cb_f07", "అన్నా నా {svc} బిల్ ఎంతో చూడు"),
            ("cb_f08", "{cid} నంబర్ మీద {svc} బిల్ ఎంత ఉంది"),
            ("cb_f09", "ఈరోజు {svc} బిల్ డ్యూ ఎంత ఉందో చెప్పు"),
            ("cb_f10", "నా {svc} బిల్ వివరాలు కావాలి"),
        ],
        "te_roman": [
            ("cb_f01", "na {svc} bill enta vachindi"),
            ("cb_f02", "dayachesi {svc} bill chudandi"),
            ("cb_f03", "consumer number {cid} ki {svc} bill cheppandi"),
            ("cb_f04", "ee nela {svc} bill entha ayindo chudali {cid}"),
            ("cb_f05", "na {svc} bill pending unda cheppu"),
            ("cb_f06", "just {svc} bill chudali kattoddu"),
            ("cb_f07", "anna na {svc} bill entho chudu"),
            ("cb_f08", "{cid} number meeda {svc} bill enta undi"),
            ("cb_f09", "eroju {svc} bill due entha undi cheppu"),
            ("cb_f10", "na {svc} bill vivaralu kavali"),
        ],
        "tenglish": [
            ("cb_f01", "na {svc} bill amount check cheyyi"),
            ("cb_f02", "{svc} bill entha due undo check cheyyandi"),
            ("cb_f03", "please check {svc} bill consumer {cid}"),
            ("cb_f04", "{svc} bill pay cheyyoddu just amount enta cheppu"),
            ("cb_f05", "bro my {svc} bill status chusi cheppu {cid}"),
            ("cb_f06", "how much {svc} bill came this month cheppu"),
            ("cb_f07", "only check {svc} bill do not pay"),
            ("cb_f08", "view {svc} bill for id {cid}"),
            ("cb_f09", "na pending {svc} bill entha undi check karo"),
            ("cb_f10", "show my {svc} bill details please {cid}"),
        ],
        "hi_te_en_mixed": [
            ("cb_f01", "mera {svc} bill amount check cheyyi please"),
            ("cb_f02", "na {svc} bill kitna due hai cheppu"),
            ("cb_f03", "consumer {cid} ka {svc} bill check cheyyandi"),
            ("cb_f04", "bill pay mat karo just {svc} amount enta cheppu"),
            ("cb_f05", "bhaiya {svc} bill entha vachindi check karo"),
            ("cb_f06", "నా {svc} bill kitna aaya है {cid}"),
            ("cb_f07", "मेरा {svc} bill check చెయ్యి {cid}"),
            ("cb_f08", "just {svc} bill dikha do kattoddu"),
            ("cb_f09", "arre {svc} bill amount check chey {cid}"),
            ("cb_f10", "my {svc} bill kitna pending undi"),
        ],
    }

    for lang, fams in check_bill_families.items():
        for fam_id, tmpl in fams:
            for _ in range(5):
                svc_t = rng.choice(SERVICES)
                sw = svc_word(svc_t, lang)
                cid = rng.choice(CONSUMER_IDS)
                text = tmpl.format(svc=sw, cid=cid)
                slots: dict[str, Any] = {"service": svc_t[0]}
                spans: list[tuple[str, str]] = [("service", sw)]
                if "{cid}" in tmpl:
                    slots["consumer_id"] = cid
                    spans.append(("consumer_id", cid))
                neg = ["PAY_BILL"] if any(w in text.lower() for w in ("pay mat", "pay nahi", "pay cheyyoddu", "kattoddu", "do not pay", "no payment", "पेमेंट नहीं", "కట్టొద్దు")) else []
                records.append(
                    _build_record(
                        next_id("cb"), fam_id, text, lang, "CHECK_BILL", slots, spans,
                        expected_status="ready", negated_actions=neg, rng=rng,
                    )
                )

    # 2. PAY_BILL (including missing consumer_id -> clarify, spoken leading zeros, negation!)
    pay_bill_families: dict[str, list[tuple[str, str, str]]] = {
        "hi_devanagari": [
            ("pb_f01", "मेरा {svc} बिल भरना है, कंस्यूमर नंबर {cid}", "confirm"),
            ("pb_f02", "{svc} का बिल पे कर दो, नंबर {cid}", "confirm"),
            ("pb_f03", "कृपया {cid} के लिए {svc} बिल जमा करें", "confirm"),
            ("pb_f04", "{svc} बिल का भुगतान करना है", "clarify"),
            ("pb_f05", "मेरा {svc} बिल पे करना है नंबर बोलूं क्या", "clarify"),
            ("pb_f06", "{svc} बिल पे कर दो अकाउंट {cid}", "confirm"),
            ("pb_f07", "इस महीने का {svc} बिल जमा कर दो", "clarify"),
            ("pb_f08", "अभी {svc} बिल भर दो कंस्यूमर {cid}", "confirm"),
        ],
        "hi_roman": [
            ("pb_f01", "mera {svc} bill bharna hai consumer number {cid}", "confirm"),
            ("pb_f02", "{svc} ka bill jama kar do number {cid}", "confirm"),
            ("pb_f03", "kripya {cid} ke liye {svc} bill bhar do", "confirm"),
            ("pb_f04", "{svc} bill pay karna hai", "clarify"),
            ("pb_f05", "mera {svc} bill jama karna hai", "clarify"),
            ("pb_f06", "abhi {svc} bill bhar do account {cid}", "confirm"),
            ("pb_f07", "is mahine ka {svc} bill pay kar do", "clarify"),
            ("pb_f08", "{svc} bill payment kar do number {cid}", "confirm"),
        ],
        "hinglish": [
            ("pb_f01", "please pay my {svc} bill consumer {cid}", "confirm"),
            ("pb_f02", "{svc} bill pay karna hai number {cid}", "confirm"),
            ("pb_f03", "pay {svc} bill for id {cid} right now", "confirm"),
            ("pb_f04", "{svc} bill pay karna hai bhai", "clarify"),
            ("pb_f05", "I want to pay my {svc} bill", "clarify"),
            ("pb_f06", "mera {svc} bill pay karo consumer number {scid}", "confirm"),
            ("pb_f07", "make payment for {svc} bill", "clarify"),
            ("pb_f08", "complete my {svc} payment account {cid}", "confirm"),
        ],
        "te_telugu": [
            ("pb_f01", "నా {svc} బిల్ కట్టాలి కన్స్యూమర్ నంబర్ {cid}", "confirm"),
            ("pb_f02", "{svc} బిల్ పే చెయ్యండి నంబర్ {cid}", "confirm"),
            ("pb_f03", "దయచేసి {cid} కి {svc} బిల్ కట్టండి", "confirm"),
            ("pb_f04", "నా {svc} బిల్ కట్టాలి", "clarify"),
            ("pb_f05", "{svc} బిల్ పేమెంట్ చెయ్యాలి", "clarify"),
            ("pb_f06", "ఇప్పుడు {svc} బిల్ పే చెయ్యి నంబర్ {cid}", "confirm"),
            ("pb_f07", "ఈ నెల {svc} బిల్ కట్టేయండి", "clarify"),
            ("pb_f08", "అకౌంట్ {cid} మీద {svc} బిల్ కట్టు", "confirm"),
        ],
        "te_roman": [
            ("pb_f01", "na {svc} bill kattali consumer number {cid}", "confirm"),
            ("pb_f02", "{svc} bill katteyi number {cid}", "confirm"),
            ("pb_f03", "dayachesi {cid} ki {svc} bill kattandi", "confirm"),
            ("pb_f04", "na {svc} bill kattali", "clarify"),
            ("pb_f05", "{svc} bill pay cheyyali", "clarify"),
            ("pb_f06", "ippudu {svc} bill kattu number {cid}", "confirm"),
            ("pb_f07", "ee nela {svc} bill katteyandi", "clarify"),
            ("pb_f08", "account {cid} meeda {svc} bill kattandi", "confirm"),
        ],
        "tenglish": [
            ("pb_f01", "na {svc} bill pay cheyyi consumer number {cid}", "confirm"),
            ("pb_f02", "please pay my {svc} bill id {cid}", "confirm"),
            ("pb_f03", "{svc} bill payment cheyyandi number {scid}", "confirm"),
            ("pb_f04", "na {svc} bill pay cheyyali anna", "clarify"),
            ("pb_f05", "I want to pay {svc} bill now", "clarify"),
            ("pb_f06", "pay {svc} bill for consumer {cid}", "confirm"),
            ("pb_f07", "clear my pending {svc} bill please", "clarify"),
            ("pb_f08", "{svc} bill kattu consumer no {cid}", "confirm"),
        ],
        "hi_te_en_mixed": [
            ("pb_f01", "mera {svc} bill pay cheyyi consumer {cid}", "confirm"),
            ("pb_f02", "na {svc} bill bhar do number {cid}", "confirm"),
            ("pb_f03", "please {svc} bill jama cheyyandi {cid}", "confirm"),
            ("pb_f04", "na {svc} bill pay karna hai", "clarify"),
            ("pb_f05", "mera {svc} bill kattali bhai", "clarify"),
            ("pb_f06", "pay {svc} bill {scid}", "confirm"),
            ("pb_f07", "నా {svc} bill pay करना है {cid}", "confirm"),
            ("pb_f08", "मेरा {svc} bill కట్టాలి", "clarify"),
        ],
    }

    for lang, fams in pay_bill_families.items():
        for fam_id, tmpl, exp_st in fams:
            for _ in range(5):
                svc_t = rng.choice(SERVICES)
                sw = svc_word(svc_t, lang)
                if "{scid}" in tmpl:
                    scid_txt, scid_val = rng.choice(SPOKEN_CONSUMER_IDS)
                    text = tmpl.format(svc=sw, scid=scid_txt)
                    slots = {"service": svc_t[0], "consumer_id": scid_val}
                    spans = [("service", sw), ("consumer_id", scid_txt)]
                elif "{cid}" in tmpl:
                    cid = rng.choice(CONSUMER_IDS)
                    text = tmpl.format(svc=sw, cid=cid)
                    slots = {"service": svc_t[0], "consumer_id": cid}
                    spans = [("service", sw), ("consumer_id", cid)]
                else:
                    text = tmpl.format(svc=sw)
                    slots = {"service": svc_t[0]}
                    spans = [("service", sw)]
                records.append(
                    _build_record(
                        next_id("pb"), fam_id, text, lang, "PAY_BILL", slots, spans,
                        expected_status=exp_st, rng=rng,
                    )
                )

    # 3. CHECK_APPLICATION_STATUS
    app_families: dict[str, list[tuple[str, str, str]]] = {
        "hi_devanagari": [
            ("ap_f01", "मेरा आवेदन {aid} का स्टेटस क्या है?", "ready"),
            ("ap_f02", "अप्लीकेशन {aid} की स्थिति बताओ", "ready"),
            ("ap_f03", "मेरे फॉर्म {aid} का अपडेट चेक करो", "ready"),
            ("ap_f04", "मेरा आवेदन स्टेटस चेक करना है", "clarify"),
            ("ap_f05", "अप्लीकेशन ट्रैक करनी है", "clarify"),
            ("ap_f06", "आवेदन नंबर {aid} पास हुआ क्या?", "ready"),
        ],
        "hi_roman": [
            ("ap_f01", "mera aavedan {aid} ka status kya hai", "ready"),
            ("ap_f02", "application {aid} ki sthiti batao", "ready"),
            ("ap_f03", "mere form {aid} ka update check karo", "ready"),
            ("ap_f04", "mera application status check karna hai", "clarify"),
            ("ap_f05", "application track karni hai bhai", "clarify"),
            ("ap_f06", "aavedan number {aid} approve hua kya", "ready"),
        ],
        "hinglish": [
            ("ap_f01", "check status of application {aid}", "ready"),
            ("ap_f02", "mera application {aid} track karo", "ready"),
            ("ap_f03", "any update on my application id {aid}", "ready"),
            ("ap_f04", "application status dekhna hai", "clarify"),
            ("ap_f05", "track my pending application please", "clarify"),
            ("ap_f06", "{aid} application ka current status batao", "ready"),
        ],
        "te_telugu": [
            ("ap_f01", "నా అప్లికేషన్ {aid} స్టేటస్ ఏంటి?", "ready"),
            ("ap_f02", "అప్లికేషన్ {aid} అప్‌డేట్ చెక్ చెయ్యండి", "ready"),
            ("ap_f03", "దయచేసి {aid} దరఖాస్తు స్థితి చెప్పండి", "ready"),
            ("ap_f04", "నా అప్లికేషన్ స్టేటస్ చూడాలి", "clarify"),
            ("ap_f05", "అప్లికేషన్ ట్రాక్ చెయ్యాలి", "clarify"),
            ("ap_f06", "{aid} అప్లికేషన్ అప్రూవ్ అయిందా?", "ready"),
        ],
        "te_roman": [
            ("ap_f01", "na application {aid} status enti", "ready"),
            ("ap_f02", "application {aid} update chudu", "ready"),
            ("ap_f03", "dayachesi {aid} status cheppandi", "ready"),
            ("ap_f04", "na application status chudali", "clarify"),
            ("ap_f05", "application track cheyyali", "clarify"),
            ("ap_f06", "{aid} application approve ayinda", "ready"),
        ],
        "tenglish": [
            ("ap_f01", "please check application {aid} status", "ready"),
            ("ap_f02", "na application {aid} track cheyyi", "ready"),
            ("ap_f03", "status check cheyyandi id {aid}", "ready"),
            ("ap_f04", "application status kavali anna", "clarify"),
            ("ap_f05", "track my application please cheppu", "clarify"),
            ("ap_f06", "{aid} ki update enti cheppu", "ready"),
        ],
        "hi_te_en_mixed": [
            ("ap_f01", "mera application {aid} status check cheyyi", "ready"),
            ("ap_f02", "నా application {aid} ka status batao", "ready"),
            ("ap_f03", "application {aid} track karo please", "ready"),
            ("ap_f04", "application status cheppu bhai", "clarify"),
            ("ap_f05", "मेरा application track చెయ్యండి", "clarify"),
            ("ap_f06", "status of {aid} enti cheppu", "ready"),
        ],
    }

    for lang, fams in app_families.items():
        for fam_id, tmpl, exp_st in fams:
            for _ in range(5):
                aid = rng.choice(APP_IDS)
                text = tmpl.format(aid=aid)
                slots = {"application_id": aid} if "{aid}" in tmpl else {}
                spans = [("application_id", aid)] if "{aid}" in tmpl else []
                records.append(
                    _build_record(
                        next_id("ap"), fam_id, text, lang, "CHECK_APPLICATION_STATUS", slots, spans,
                        expected_status=exp_st, rng=rng,
                    )
                )

    # 4. REGISTER_COMPLAINT (includes fault descriptions containing negation words!)
    comp_families: dict[str, list[tuple[str, str, str]]] = {
        "hi_devanagari": [
            ("rc_f01", "{loc} में {fault}, शिकायत दर्ज करो", "confirm"),
            ("rc_f02", "मेरे घर पर {fault}, कंप्लेंट रजिस्टर करें", "confirm"),
            ("rc_f03", "{fault} कृपया शिकायत लिख लो {loc}", "confirm"),
            ("rc_f04", "मुझे एक शिकायत दर्ज करनी है", "clarify"),
            ("rc_f05", "{loc} में {fault}, जल्दी ठीक करवाओ", "confirm"),
            ("rc_f06", "भाई {fault} कंप्लेंट डाल दो", "confirm"),
        ],
        "hi_roman": [
            ("rc_f01", "{loc} mein {fault} shikayat darj karo", "confirm"),
            ("rc_f02", "ghar mein {fault} complaint register karo", "confirm"),
            ("rc_f03", "{fault} kripya complaint likh lo {loc}", "confirm"),
            ("rc_f04", "mujhe ek shikayat darj karni hai", "clarify"),
            ("rc_f05", "{loc} mein {fault} complaint daal do", "confirm"),
            ("rc_f06", "bhaiya {fault} please complaint karo", "confirm"),
        ],
        "hinglish": [
            ("rc_f01", "file a complaint for {fault} in {loc}", "confirm"),
            ("rc_f02", "{loc} mein {fault} please register complaint", "confirm"),
            ("rc_f03", "lodge complaint: {fault} near {loc}", "confirm"),
            ("rc_f04", "I want to register a complaint", "clarify"),
            ("rc_f05", "ghar mein {fault} complaint raise karo", "confirm"),
            ("rc_f06", "report {fault} at {loc} urgently", "confirm"),
        ],
        "te_telugu": [
            ("rc_f01", "{loc} లో {fault}, కంప్లైంట్ పెట్టండి", "confirm"),
            ("rc_f02", "మా ఇంట్లో {fault}, ఫిర్యాదు నమోదు చెయ్యండి", "confirm"),
            ("rc_f03", "{fault} దయచేసి కంప్లైంట్ రాయండి {loc}", "confirm"),
            ("rc_f04", "నేను ఒక కంప్లైంట్ పెట్టాలి", "clarify"),
            ("rc_f05", "{loc} దగ్గర {fault}, కంప్లైంట్ ఇవ్వు", "confirm"),
            ("rc_f06", "అన్నా {fault} కంప్లైంట్ చెయ్యి", "confirm"),
        ],
        "te_roman": [
            ("rc_f01", "{loc} lo {fault} complaint pettandi", "confirm"),
            ("rc_f02", "maa intlo {fault} complaint pettu", "confirm"),
            ("rc_f03", "{fault} dayachesi firyadu namodu cheyyandi", "confirm"),
            ("rc_f04", "nenu oka complaint pettali", "clarify"),
            ("rc_f05", "{loc} daggara {fault} complaint ivvu", "confirm"),
            ("rc_f06", "anna {fault} complaint cheyyi", "confirm"),
        ],
        "tenglish": [
            ("rc_f01", "register complaint for {fault} in {loc}", "confirm"),
            ("rc_f02", "{loc} lo {fault} please raise complaint", "confirm"),
            ("rc_f03", "maa intlo {fault} lodge a complaint", "confirm"),
            ("rc_f04", "complaint register cheyyali anna", "clarify"),
            ("rc_f05", "issue in {loc}: {fault} file complaint", "confirm"),
            ("rc_f06", "{fault} problem undi complaint ivvandi", "confirm"),
        ],
        "hi_te_en_mixed": [
            ("rc_f01", "{loc} lo {fault} complaint register karo", "confirm"),
            ("rc_f02", "{loc} mein {fault} complaint pettu", "confirm"),
            ("rc_f03", "ghar mein {fault} complaint ivvu please", "confirm"),
            ("rc_f04", "complaint register karna hai anna", "clarify"),
            ("rc_f05", "మా {loc} mein {fault} complaint చెయ్యి", "confirm"),
            ("rc_f06", "bhaiya {fault} undi complaint darj cheyyi", "confirm"),
        ],
    }

    for lang, fams in comp_families.items():
        for fam_id, tmpl, exp_st in fams:
            for _ in range(6):
                loc_t = rng.choice(LOCATIONS)
                lw = loc_word(loc_t, lang)
                cat_t = rng.choice(COMPLAINT_FAULTS)
                cat_code = cat_t[0]
                if lang == "hi_devanagari":
                    fw = cat_t[1]
                elif lang == "hi_roman":
                    fw = cat_t[2]
                elif lang == "te_telugu":
                    fw = cat_t[3]
                elif lang == "te_roman":
                    fw = cat_t[4]
                elif lang == "hinglish":
                    fw = rng.choice([cat_t[2], cat_t[5]])
                elif lang == "tenglish":
                    fw = rng.choice([cat_t[4], cat_t[6]])
                else:
                    fw = rng.choice([cat_t[2], cat_t[4], cat_t[5], cat_t[6]])

                text = tmpl.format(loc=lw, fault=fw)
                slots = {}
                spans = []
                if "{fault}" in tmpl:
                    slots["complaint_category"] = cat_code
                    spans.append(("complaint_category", fw))
                if "{loc}" in tmpl:
                    slots["location"] = loc_t[0]
                    spans.append(("location", lw))
                records.append(
                    _build_record(
                        next_id("rc"), fam_id, text, lang, "REGISTER_COMPLAINT", slots, spans,
                        expected_status=exp_st, negated_actions=[], rng=rng,
                    )
                )

    # 5. BOOK_APPOINTMENT (includes self-corrections & missing date -> clarify!)
    book_families: dict[str, list[tuple[str, str, str]]] = {
        "hi_devanagari": [
            ("ba_f01", "{day} के लिए {svc} अपॉइंटमेंट बुक करो", "confirm"),
            ("ba_f02", "कृपया {day} को अपॉइंटमेंट फिक्स कर दें", "confirm"),
            ("ba_f03", "मुझे अपॉइंटमेंट बुक करना है", "clarify"),
            ("ba_f04", "{day} नहीं, {day2} को {svc} अपॉइंटमेंट बुक करो", "confirm"),
            ("ba_f05", "अगले {day} को स्लॉट बुक कर दो", "confirm"),
            ("ba_f06", "{svc} ऑफिस में मिलना है, अपॉइंटमेंट चाहिए", "clarify"),
        ],
        "hi_roman": [
            ("ba_f01", "{day} ke liye {svc} appointment book karo", "confirm"),
            ("ba_f02", "kripya {day} ko appointment fix kar do", "confirm"),
            ("ba_f03", "mujhe appointment book karna hai", "clarify"),
            ("ba_f04", "{day} nahi nahi {day2} ko appointment book karo", "confirm"),
            ("ba_f05", "agle {day} ko slot book kar do", "confirm"),
            ("ba_f06", "{svc} office mein milna hai time chahiye", "clarify"),
        ],
        "hinglish": [
            ("ba_f01", "book {svc} appointment for {day}", "confirm"),
            ("ba_f02", "schedule an appointment on {day} please", "confirm"),
            ("ba_f03", "appointment book karna hai bhai", "clarify"),
            ("ba_f04", "{day} sorry {day2} ko appointment book karo", "confirm"),
            ("ba_f05", "I need a {svc} slot on {day}", "confirm"),
            ("ba_f06", "please book appointment", "clarify"),
        ],
        "te_telugu": [
            ("ba_f01", "{day} కి {svc} అపాయింట్మెంట్ బుక్ చెయ్యండి", "confirm"),
            ("ba_f02", "దయచేసి {day} కి స్లాట్ బుక్ చెయ్యండి", "confirm"),
            ("ba_f03", "నాకు అపాయింట్మెంట్ బుక్ చెయ్యాలి", "clarify"),
            ("ba_f04", "{day} కాదు {day2} కి అపాయింట్మెంట్ బుక్ చెయ్యి", "confirm"),
            ("ba_f05", "వచ్చే {day} కి {svc} అపాయింట్మెంట్ కావాలి", "confirm"),
            ("ba_f06", "{svc} ఆఫీస్ అపాయింట్మెంట్ కావాలి", "clarify"),
        ],
        "te_roman": [
            ("ba_f01", "{day} ki {svc} appointment book cheyyandi", "confirm"),
            ("ba_f02", "dayachesi {day} ki slot book cheyyi", "confirm"),
            ("ba_f03", "naaku appointment book cheyyali", "clarify"),
            ("ba_f04", "{day} kaadu {day2} ki appointment book cheyyi", "confirm"),
            ("ba_f05", "vache {day} ki {svc} appointment kavali", "confirm"),
            ("ba_f06", "{svc} office appointment kavali", "clarify"),
        ],
        "tenglish": [
            ("ba_f01", "book {svc} appointment on {day} please", "confirm"),
            ("ba_f02", "{day} ki appointment schedule cheyyi", "confirm"),
            ("ba_f03", "appointment book cheyyi anna", "clarify"),
            ("ba_f04", "{day} sorry {day2} ki appointment book cheyyandi", "confirm"),
            ("ba_f05", "need a slot for {svc} on {day}", "confirm"),
            ("ba_f06", "can you book an appointment cheppu", "clarify"),
        ],
        "hi_te_en_mixed": [
            ("ba_f01", "{day} ki {svc} appointment book karo", "confirm"),
            ("ba_f02", "{day} ko {svc} appointment schedule cheyyi", "confirm"),
            ("ba_f03", "appointment book cheyyi bhai", "clarify"),
            ("ba_f04", "{day} kaadu actually {day2} appointment book karo", "confirm"),
            ("ba_f05", "next {day} slot book cheyyandi {svc}", "confirm"),
            ("ba_f06", "ek {svc} appointment kavali", "clarify"),
        ],
    }

    for lang, fams in book_families.items():
        for fam_id, tmpl, exp_st in fams:
            for _ in range(5):
                d1, d2 = rng.sample(WEEKDAYS, 2)
                svc_t = rng.choice(SERVICES)
                dw1 = day_word(d1, lang)
                dw2 = day_word(d2, lang)
                sw = svc_word(svc_t, lang)
                text = tmpl.format(day=dw1, day2=dw2, svc=sw)
                has_corr = "{day2}" in tmpl
                slots: dict[str, Any] = {}
                spans: list[tuple[str, str]] = []
                if "{svc}" in tmpl:
                    slots["service"] = svc_t[0]
                    spans.append(("service", sw))
                if has_corr:
                    slots["date"] = d2[5]
                    spans.append(("date", dw2))
                elif "{day}" in tmpl:
                    slots["date"] = d1[5]
                    spans.append(("date", dw1))
                records.append(
                    _build_record(
                        next_id("ba"), fam_id, text, lang, "BOOK_APPOINTMENT", slots, spans,
                        expected_status=exp_st,
                        dialogue_flags={"has_correction": has_corr, "needs_clarification": exp_st == "clarify", "has_negation": False, "is_multi_intent": False},
                        rng=rng,
                    )
                )

    # 6. CANCEL_APPOINTMENT
    cancel_families: dict[str, list[tuple[str, str, str]]] = {
        "hi_devanagari": [
            ("ca_f01", "मेरा अपॉइंटमेंट {apt} कैंसिल करो", "confirm"),
            ("ca_f02", "{day} वाला अपॉइंटमेंट रद्द कर दो", "confirm"),
            ("ca_f03", "कृपया अपॉइंटमेंट कैंसिल कर दें", "clarify"),
            ("ca_f04", "बुकिंग {apt} रद्द करनी है", "confirm"),
        ],
        "hi_roman": [
            ("ca_f01", "mera appointment {apt} cancel karo", "confirm"),
            ("ca_f02", "{day} wala appointment radd kar do", "confirm"),
            ("ca_f03", "kripya appointment cancel kar do", "clarify"),
            ("ca_f04", "booking {apt} cancel karni hai", "confirm"),
        ],
        "hinglish": [
            ("ca_f01", "cancel my appointment {apt}", "confirm"),
            ("ca_f02", "please cancel {day} appointment", "confirm"),
            ("ca_f03", "appointment cancel karna hai", "clarify"),
            ("ca_f04", "drop booking id {apt} please", "confirm"),
        ],
        "te_telugu": [
            ("ca_f01", "నా అపాయింట్మెంట్ {apt} క్యాన్సిల్ చెయ్యండి", "confirm"),
            ("ca_f02", "{day} అపాయింట్మెంట్ రద్దు చెయ్యండి", "confirm"),
            ("ca_f03", "దయచేసి నా అపాయింట్మెంట్ క్యాన్సిల్ చెయ్యండి", "clarify"),
            ("ca_f04", "బుకింగ్ {apt} క్యాన్సిల్ చెయ్యాలి", "confirm"),
        ],
        "te_roman": [
            ("ca_f01", "na appointment {apt} cancel cheyyandi", "confirm"),
            ("ca_f02", "{day} appointment raddu cheyyi", "confirm"),
            ("ca_f03", "dayachesi appointment cancel cheyyandi", "clarify"),
            ("ca_f04", "booking {apt} cancel cheyyali", "confirm"),
        ],
        "tenglish": [
            ("ca_f01", "please cancel appointment {apt}", "confirm"),
            ("ca_f02", "na {day} appointment cancel cheyyi", "confirm"),
            ("ca_f03", "appointment cancel cheyyali anna", "clarify"),
            ("ca_f04", "cancel booking {apt} immediately", "confirm"),
        ],
        "hi_te_en_mixed": [
            ("ca_f01", "mera appointment {apt} cancel cheyyi", "confirm"),
            ("ca_f02", "na {day} appointment cancel karo", "confirm"),
            ("ca_f03", "appointment cancel cheyyandi bhai", "clarify"),
            ("ca_f04", "booking {apt} radd cheyyi please", "confirm"),
        ],
    }

    for lang, fams in cancel_families.items():
        for fam_id, tmpl, exp_st in fams:
            for _ in range(5):
                apt = rng.choice(APT_IDS)
                d1 = rng.choice(WEEKDAYS)
                dw1 = day_word(d1, lang)
                text = tmpl.format(apt=apt, day=dw1)
                slots = {}
                spans = []
                if "{apt}" in tmpl:
                    slots["appointment_id"] = apt
                    spans.append(("appointment_id", apt))
                if "{day}" in tmpl:
                    slots["date"] = d1[5]
                    spans.append(("date", dw1))
                records.append(
                    _build_record(
                        next_id("ca"), fam_id, text, lang, "CANCEL_APPOINTMENT", slots, spans,
                        expected_status=exp_st, rng=rng,
                    )
                )

    # 7. FIND_OFFICE
    office_families: dict[str, list[tuple[str, str, str]]] = {
        "hi_devanagari": [
            ("fo_f01", "{loc} के पास {svc} ऑफिस कहाँ है?", "ready"),
            ("fo_f02", "{loc} में नजदीकी सेवा केंद्र बताओ", "ready"),
            ("fo_f03", "सबसे नजदीकी {svc} ऑफिस कहाँ है?", "clarify"),
            ("fo_f04", "सर्विस सेंटर का पता चाहिए {loc}", "ready"),
        ],
        "hi_roman": [
            ("fo_f01", "{loc} ke paas {svc} office kahan hai", "ready"),
            ("fo_f02", "{loc} mein nazdeeki seva kendra batao", "ready"),
            ("fo_f03", "sabse nazdeeki {svc} office kahan hai", "clarify"),
            ("fo_f04", "service center ka pata chahiye {loc}", "ready"),
        ],
        "hinglish": [
            ("fo_f01", "nearest {svc} office near {loc}", "ready"),
            ("fo_f02", "where is the service office in {loc}", "ready"),
            ("fo_f03", "nearest {svc} service office kahan hai", "clarify"),
            ("fo_f04", "find service center address {loc}", "ready"),
        ],
        "te_telugu": [
            ("fo_f01", "{loc} దగ్గర {svc} ఆఫీస్ ఎక్కడ ఉంది?", "ready"),
            ("fo_f02", "{loc} లో దగ్గరి సర్వీస్ సెంటర్ చెప్పండి", "ready"),
            ("fo_f03", "దగ్గర్లో {svc} ఆఫీస్ ఎక్కడ ఉంది?", "clarify"),
            ("fo_f04", "సర్వీస్ ఆఫీస్ అడ్రస్ కావాలి {loc}", "ready"),
        ],
        "te_roman": [
            ("fo_f01", "{loc} daggara {svc} office ekkada undi", "ready"),
            ("fo_f02", "{loc} lo daggari service center cheppandi", "ready"),
            ("fo_f03", "daggarlo {svc} office ekkada undi", "clarify"),
            ("fo_f04", "service office address kavali {loc}", "ready"),
        ],
        "tenglish": [
            ("fo_f01", "nearest {svc} office ekkada in {loc}", "ready"),
            ("fo_f02", "{loc} lo service center address cheppu", "ready"),
            ("fo_f03", "nearest {svc} office ekkada undi", "clarify"),
            ("fo_f04", "find {svc} office near {loc} please", "ready"),
        ],
        "hi_te_en_mixed": [
            ("fo_f01", "{loc} daggara {svc} office kahan hai", "ready"),
            ("fo_f02", "{loc} mein service office ekkada undi", "ready"),
            ("fo_f03", "nearest service office ekkada kahan hai", "clarify"),
            ("fo_f04", "{svc} center near {loc} batao cheppu", "ready"),
        ],
    }

    for lang, fams in office_families.items():
        for fam_id, tmpl, exp_st in fams:
            for _ in range(5):
                loc_t = rng.choice(LOCATIONS)
                svc_t = rng.choice(SERVICES)
                lw = loc_word(loc_t, lang)
                sw = svc_word(svc_t, lang)
                text = tmpl.format(loc=lw, svc=sw)
                slots = {}
                spans = []
                if "{loc}" in tmpl:
                    slots["location"] = loc_t[0]
                    spans.append(("location", lw))
                if "{svc}" in tmpl:
                    slots["service"] = svc_t[0]
                    spans.append(("service", sw))
                records.append(
                    _build_record(
                        next_id("fo"), fam_id, text, lang, "FIND_OFFICE", slots, spans,
                        expected_status=exp_st, rng=rng,
                    )
                )

    # 8. HELP
    help_families: dict[str, list[tuple[str, str]]] = {
        "hi_devanagari": [
            ("hp_f01", "आप क्या क्या कर सकते हैं? मदद चाहिए"),
            ("hp_f02", "कृपया सहायता करें, कौन सी सेवाएं उपलब्ध हैं"),
            ("hp_f03", "मुझे समझ नहीं आ रहा, हेल्प बताओ"),
            ("hp_f04", "क्या क्या ऑप्शन हैं इस असिस्टेंट में?"),
        ],
        "hi_roman": [
            ("hp_f01", "aap kya kya kar sakte ho madad chahiye"),
            ("hp_f02", "kripya sahayata karein kaun si seva hai"),
            ("hp_f03", "mujhe samajh nahi aa raha help batao"),
            ("hp_f04", "kya kya option hain isme"),
        ],
        "hinglish": [
            ("hp_f01", "what can you do help please"),
            ("hp_f02", "list supported services madad karo"),
            ("hp_f03", "how do I use this assistant"),
            ("hp_f04", "show me options help chahiye"),
        ],
        "te_telugu": [
            ("hp_f01", "మీరు ఏమేమి చెయ్యగలరు? సహాయం కావాలి"),
            ("hp_f02", "దయచేసి సహాయం చెయ్యండి ఏ సేవలు ఉన్నాయి"),
            ("hp_f03", "నాకు అర్థం కావట్లేదు హెల్ప్ చెప్పండి"),
            ("hp_f04", "ఇందులో ఏం ఆప్షన్స్ ఉన్నాయి?"),
        ],
        "te_roman": [
            ("hp_f01", "meeru ememi cheyagalaru sahayam kavali"),
            ("hp_f02", "dayachesi sahayam cheyyandi em sevalu unnai"),
            ("hp_f03", "naaku ardham kavatledu help cheppandi"),
            ("hp_f04", "indulo em options unnai"),
        ],
        "tenglish": [
            ("hp_f01", "what services do you support cheppandi"),
            ("hp_f02", "help kavali how to use this"),
            ("hp_f03", "em cheyagalavu show options please"),
            ("hp_f04", "guide me step by step sahayam cheyyi"),
        ],
        "hi_te_en_mixed": [
            ("hp_f01", "aap em cheyagalaru help chahiye"),
            ("hp_f02", "meeru kya kar sakte ho sahayam kavali"),
            ("hp_f03", "help please options batao cheppu"),
            ("hp_f04", "kaunsi services unnai help"),
        ],
    }

    for lang, fams in help_families.items():
        for fam_id, text in fams:
            records.append(
                _build_record(
                    next_id("hp"), fam_id, text, lang, "HELP", {}, [],
                    expected_status="ready", rng=rng, allow_typo=False,
                )
            )

    # 9. Hard-negative UNKNOWNs mentioning utility keywords WITHOUT requesting an action
    unknown_hard_neg: list[tuple[str, str, str]] = [
        ("uk_f01", "hi_devanagari", "इस महीने बिजली बिल इतना ज्यादा क्यों आता है?"),
        ("uk_f02", "hi_roman", "kya electricity bill har mahine same date par aata hai"),
        ("uk_f03", "hinglish", "why is my electricity tariff so high these days"),
        ("uk_f04", "te_telugu", "ఈ మధ్య కరెంట్ బిల్ రేట్లు ఎందుకు పెరిగాయి?"),
        ("uk_f05", "te_roman", "current bill rates enduku perigayi"),
        ("uk_f06", "tenglish", "water supply timings enti maa colony lo"),
        ("uk_f07", "hi_te_en_mixed", "electricity office sunday open rehta hai kya cheppu"),
        ("uk_f08", "hinglish", "how to calculate property tax formula in India"),
        ("uk_f09", "hi_roman", "gas cylinder ka price aaj kitna hai"),
        ("uk_f10", "tenglish", "solar panel installation cost enta avthundi"),
        ("uk_f11", "te_roman", "nenu gas bill kattenani cheppaledu just adiganu"),
        ("uk_f12", "hi_devanagari", "आज मौसम कैसा है और ट्रेन टाइम क्या है?"),
        ("uk_f13", "hinglish", "hello bhai how are you doing today"),
        ("uk_f14", "tenglish", "hi anna dinner ayinda"),
        ("uk_f15", "hi_te_en_mixed", "kal match evaru gelicharu batao"),
        ("uk_f16", "te_telugu", "నేటి వాతావరణం ఎలా ఉంది?"),
        ("uk_f17", "hi_roman", "aaj mausam kaisa hai barish hogi kya"),
        ("uk_f18", "hi_roman", "kal delhi ka weather kaisa rahega"),
        ("uk_f19", "te_roman", "eroju weather ela undi varsham padutunda"),
        ("uk_f20", "tenglish", "tomorrow movie tickets book cheyyi anna"),
        ("uk_f21", "hi_roman", "mere paas koi acha restaurant batao"),
        ("uk_f22", "hinglish", "best biryani spot near me suggest karo"),
        ("uk_f23", "tenglish", "manchi biryani restaurant ekkada undi suggest cheyyi"),
        ("uk_f24", "hi_roman", "flight ticket price kitna hai mumbai ke liye"),
        ("uk_f25", "te_roman", "hyderabad nundi vijayawada train timing enti"),
        ("uk_f26", "hinglish", "play some old hindi songs please"),
        ("uk_f27", "tenglish", "play latest telugu songs bro"),
        ("uk_f28", "hi_te_en_mixed", "good morning bhai ela unnav"),
        ("uk_f29", "hi_roman", "bijli vibhag mein job vacancy kab aati hai"),
        ("uk_f30", "te_roman", "electricity bill slab rate entha undi telangana lo"),
        ("uk_f31", "hinglish", "why did my water bill increase last month"),
        ("uk_f32", "tenglish", "power bill save cheyyadaniki tips cheppandi"),
        ("uk_f33", "hi_roman", "cricket score kya hua aaj ka"),
        ("uk_f34", "te_roman", "cricket match score entha ayindi"),
        ("uk_f35", "hinglish", "tell me a funny joke bhai"),
        ("uk_f36", "tenglish", "set an alarm for 6 am repu morning"),
        ("uk_f37", "hi_roman", "mera order abhi tak deliver nahi hua amazon se"),
        ("uk_f38", "hi_te_en_mixed", "aaj petrol rate kitna undi cheppu"),
        ("uk_f39", "hinglish", "what is the capital of telangana"),
        ("uk_f40", "te_roman", "ee area lo manchi hospital ekkada undi"),
        ("uk_f41", "hi_roman", "aaj sham ko movie chalte hain kya"),
        ("uk_f42", "hinglish", "book a cab to airport right now"),
        ("uk_f43", "tenglish", "bus tickets book cheyali tirupati ki"),
        ("uk_f44", "hi_devanagari", "आज का मौसम बताओ और कल बारिश होगी क्या?"),
        ("uk_f45", "te_telugu", "ఈరోజు సినిమా టికెట్లు బుక్ చెయ్యి"),
        ("uk_f46", "hi_roman", "kya gas agency sunday ko khulti hai"),
        ("uk_f47", "te_roman", "property tax rule enti new house ki"),
        ("uk_f48", "hinglish", "how do solar panels work with electricity meter"),
    ]
    for fam_id, lang, text in unknown_hard_neg:
        records.append(
            _build_record(
                next_id("uk"), fam_id, text, lang, "UNKNOWN", {}, [],
                expected_status="unknown", rng=rng, allow_typo=False,
            )
        )

    # 10. Multi-intent & pure-negation clarify examples
    multi_examples: list[tuple[str, str, str, list[str]]] = [
        ("mi_f01", "hinglish", "Bill check karo aur appointment book karo", ["CHECK_BILL", "BOOK_APPOINTMENT"]),
        ("mi_f02", "tenglish", "Water bill pay cheyyi and complaint register cheyyi", ["PAY_BILL", "REGISTER_COMPLAINT"]),
        ("mi_f03", "hi_roman", "Bijli bill batao aur office ka pata bhi do", ["CHECK_BILL", "FIND_OFFICE"]),
        ("mi_f04", "te_roman", "Appointment cancel cheyyi mariyu kotta appointment book cheyyi", ["CANCEL_APPOINTMENT", "BOOK_APPOINTMENT"]),
        ("mi_f05", "hi_te_en_mixed", "Application status check cheyyi aur gas bill pay karo", ["CHECK_APPLICATION_STATUS", "PAY_BILL"]),
        ("mi_f06", "hi_devanagari", "बिजली बिल चेक करो और शिकायत दर्ज करो", ["CHECK_BILL", "REGISTER_COMPLAINT"]),
        ("mi_f07", "te_telugu", "నీళ్ళ బిల్ చెక్ చెయ్యి మరియు ఆఫీస్ అడ్రస్ చెప్పు", ["CHECK_BILL", "FIND_OFFICE"]),
    ]
    for fam_id, lang, text, _intents in multi_examples:
        records.append(
            _build_record(
                next_id("mi"), fam_id, text, lang, "CHECK_BILL", {}, [],
                expected_status="clarify",
                dialogue_flags={"has_negation": False, "has_correction": False, "is_multi_intent": True, "needs_clarification": True},
                rng=rng, allow_typo=False,
            )
        )

    pure_neg_examples: list[tuple[str, str, str, str]] = [
        ("pn_f01", "hi_roman", "Complaint register mat karo", "REGISTER_COMPLAINT"),
        ("pn_f02", "hinglish", "Please don't pay my water bill", "PAY_BILL"),
        ("pn_f03", "tenglish", "Appointment book cheyyoddu", "BOOK_APPOINTMENT"),
        ("pn_f04", "te_roman", "Bill kattoddu vaddu", "PAY_BILL"),
        ("pn_f05", "hi_devanagari", "अपॉइंटमेंट कैंसिल मत करना", "CANCEL_APPOINTMENT"),
        ("pn_f06", "te_telugu", "కంప్లైంట్ పెట్టొద్దు", "REGISTER_COMPLAINT"),
        ("pn_f07", "hi_te_en_mixed", "Bill pay cheyyoddu mat karo", "PAY_BILL"),
    ]
    for fam_id, lang, text, neg_intent in pure_neg_examples:
        records.append(
            _build_record(
                next_id("pn"), fam_id, text, lang, "UNKNOWN", {}, [],
                expected_status="clarify",
                negated_actions=[neg_intent],
                dialogue_flags={"has_negation": True, "has_correction": False, "is_multi_intent": False, "needs_clarification": True},
                rng=rng, allow_typo=False,
            )
        )

    # 11. Follow-up dialogue context turns (multi-turn slot completion)
    followup_specs = [
        ("fu_f01", "hinglish", "004521", "PAY_BILL", {"service": "water", "consumer_id": "004521"}, [("consumer_id", "004521")], {"prior_intent": "PAY_BILL", "prior_slots": {"service": "water"}, "awaiting_slot": "consumer_id"}, "confirm"),
        ("fu_f02", "tenglish", "electricity", "CHECK_BILL", {"service": "electricity"}, [("service", "electricity")], {"prior_intent": "CHECK_BILL", "prior_slots": {}, "awaiting_slot": "service"}, "ready"),
        ("fu_f03", "hi_roman", "Madhapur", "FIND_OFFICE", {"location": "Madhapur"}, [("location", "Madhapur")], {"prior_intent": "FIND_OFFICE", "prior_slots": {}, "awaiting_slot": "location"}, "ready"),
        ("fu_f04", "te_roman", "Gachibowli lo", "FIND_OFFICE", {"location": "Gachibowli"}, [("location", "Gachibowli")], {"prior_intent": "FIND_OFFICE", "prior_slots": {"service": "water"}, "awaiting_slot": "location"}, "ready"),
        ("fu_f05", "hinglish", "Tuesday", "BOOK_APPOINTMENT", {"date": "2026-12-29"}, [("date", "Tuesday")], {"prior_intent": "BOOK_APPOINTMENT", "prior_slots": {"service": "electricity"}, "awaiting_slot": "date"}, "confirm"),
        ("fu_f06", "hi_devanagari", "पानी", "CHECK_BILL", {"service": "water"}, [("service", "पानी")], {"prior_intent": "CHECK_BILL", "prior_slots": {}, "awaiting_slot": "service"}, "ready"),
        ("fu_f07", "te_telugu", "నీళ్ళు", "PAY_BILL", {"service": "water"}, [("service", "నీళ్ళు")], {"prior_intent": "PAY_BILL", "prior_slots": {}, "awaiting_slot": "service"}, "clarify"),
        ("fu_f08", "tenglish", "APP-0042", "CHECK_APPLICATION_STATUS", {"application_id": "APP-0042"}, [("application_id", "APP-0042")], {"prior_intent": "CHECK_APPLICATION_STATUS", "prior_slots": {}, "awaiting_slot": "application_id"}, "ready"),
    ]
    for fam_id, lang, text, intent, slots, spans, ctx, exp_st in followup_specs:
        records.append(
            _build_record(
                next_id("fu"), fam_id, text, lang, intent, slots, spans,
                expected_status=exp_st, dialogue_context=ctx, rng=rng, allow_typo=False,
            )
        )

    return records


def _load_external_unknowns(rng: random.Random, max_massive_per_lang: int = 240, max_indictalk_per_lang: int = 120) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    seq = 0

    def next_id(prefix: str) -> str:
        nonlocal seq
        seq += 1
        return f"{prefix}_{seq:05d}"

    # 1. Amazon MASSIVE v1.1 (CC-BY-4.0) — include Latin-script en-US to prevent script shortcuts!
    massive_dir = EXTERNAL_DIR / "massive"
    for fname, lang in (
        ("hi-IN.jsonl", "hi_devanagari"),
        ("te-IN.jsonl", "te_telugu"),
        ("en-US.jsonl", "hinglish"),
    ):
        p = massive_dir / fname
        if not p.exists():
            continue
        candidates = []
        with p.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                if row.get("intent") in SAFE_MASSIVE_UNKNOWN_INTENTS:
                    utt = str(row.get("utt", "")).strip()
                    if 4 <= len(utt) <= 180:
                        candidates.append((row.get("id"), row.get("intent"), utt))
        rng.shuffle(candidates)
        for idx, (ext_id, ext_intent, utt) in enumerate(candidates[:max_massive_per_lang]):
            row_lang = ("hinglish" if idx % 2 == 0 else "tenglish") if fname == "en-US.jsonl" else lang
            records.append(
                _build_record(
                    next_id("mass"),
                    f"massive_{fname}_{ext_intent}_{ext_id}",
                    utt,
                    row_lang,
                    "UNKNOWN",
                    {},
                    [],
                    expected_status="unknown",
                    source="massive_cc_by_4",
                    external_origin=f"AmazonScience/massive/{fname}:{ext_intent}:{ext_id}",
                    review_status="external_curated",
                    allow_typo=False,
                )
            )

    # 2. LingoIITGN IndicTalk (CC-BY-4.0)
    it_dir = EXTERNAL_DIR / "indictalk"
    for fname, native_lang, roman_lang in (
        ("hindi.jsonl", "hi_devanagari", "hi_roman"),
        ("telugu.jsonl", "te_telugu", "te_roman"),
    ):
        p = it_dir / fname
        if not p.exists():
            continue
        candidates = []
        with p.open("r", encoding="utf-8") as fh:
            for d_idx, line in enumerate(fh):
                if d_idx >= 600:
                    break
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                script_field = str(row.get("Script", "Native")).lower()
                is_roman = "roman" in script_field or "latin" in script_field
                convo = row.get("Conversation") or []
                for t_idx, turn in enumerate(convo[:2]):
                    txt = str(turn.get("text", "")).strip()
                    # Clean newlines / emojis loosely without mangling Indic script
                    txt = re.sub(r"\s+", " ", txt).strip()
                    if 8 <= len(txt) <= 320:
                        candidates.append((d_idx, is_roman, txt))
        rng.shuffle(candidates)
        for d_idx, is_roman, txt in candidates[:max_indictalk_per_lang]:
            lang = roman_lang if is_roman else native_lang
            records.append(
                _build_record(
                    next_id("it"),
                    f"indictalk_{fname}_dlg_{d_idx}",
                    txt,
                    lang,
                    "UNKNOWN",
                    {},
                    [],
                    expected_status="unknown",
                    source="indictalk_cc_by_4",
                    external_origin=f"LingoIITGN/IndicTalk/{fname}:dlg_{d_idx}",
                    review_status="external_curated",
                    allow_typo=False,
                )
            )

    return records


def _split_group_disjoint(records: list[dict[str, Any]], rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Split strictly by family_id so zero paraphrase families leak across splits."""
    by_family: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        by_family[rec["family_id"]].append(rec)

    # Stratify family assignment by primary intent of the family
    fams_by_intent: dict[str, list[str]] = defaultdict(list)
    for fam_id, items in by_family.items():
        primary_intent = Counter(r["intent"] for r in items).most_common(1)[0][0]
        fams_by_intent[primary_intent].append(fam_id)

    train_fams: set[str] = set()
    dev_fams: set[str] = set()
    test_fams: set[str] = set()

    for intent, fam_list in sorted(fams_by_intent.items()):
        rng.shuffle(fam_list)
        n = len(fam_list)
        n_test = max(1, round(n * 0.14)) if n >= 4 else 0
        n_dev = max(1, round(n * 0.14)) if n >= 3 else 0
        test_fams.update(fam_list[:n_test])
        dev_fams.update(fam_list[n_test:n_test + n_dev])
        train_fams.update(fam_list[n_test + n_dev:])

    assert train_fams.isdisjoint(dev_fams)
    assert train_fams.isdisjoint(test_fams)
    assert dev_fams.isdisjoint(test_fams)

    train = [r for r in records if r["family_id"] in train_fams]
    dev = [r for r in records if r["family_id"] in dev_fams]
    test = [r for r in records if r["family_id"] in test_fams]
    return train, dev, test


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build unified multilingual Hindi-Telugu-English dataset.")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = parser.parse_args()

    rng = random.Random(SEED)
    custom = _generate_custom_records(rng)
    external = _load_external_unknowns(rng)
    all_records = custom + external

    train, dev, test = _split_group_disjoint(all_records, rng)
    rng.shuffle(train)
    rng.shuffle(dev)
    rng.shuffle(test)

    _write_jsonl(args.out_dir / "train.jsonl", train)
    _write_jsonl(args.out_dir / "dev.jsonl", dev)
    _write_jsonl(args.out_dir / "test.jsonl", test)

    # Stratified native-speaker review queue (~150 custom records)
    custom_pool = [r for r in all_records if r["source"] == "synthetic_custom"]
    rng.shuffle(custom_pool)
    review_queue = [
        {
            **r,
            "reviewer_notes": "",
            "corrected_text": "",
            "approved": None,
        }
        for r in custom_pool[:150]
    ]
    _write_jsonl(args.out_dir / "review_queue.jsonl", review_queue)

    stats = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total": len(all_records),
        "splits": {"train": len(train), "dev": len(dev), "test": len(test)},
        "by_source": dict(Counter(r["source"] for r in all_records)),
        "by_language": dict(Counter(r["language"] for r in all_records)),
        "by_script": dict(Counter(r["script"] for r in all_records)),
        "by_intent": dict(Counter(r["intent"] for r in all_records)),
        "unique_families": len({r["family_id"] for r in all_records}),
        "leak_free_disjoint_verified": True,
        "review_queue_count": len(review_queue),
    }
    (args.out_dir / "stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
