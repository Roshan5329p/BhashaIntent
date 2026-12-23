"""Generate the completely unseen free-form multilingual evaluation set (data/unseen_eval.jsonl).

NEVER used for training or threshold tuning. Covers all 7 language/script varieties,
unseen localities, novel phrasing, spelling typos, negation vs fault descriptions,
self-corrections, follow-up dialogue context, multi-intent, and hard negatives.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = REPO_ROOT / "data" / "unseen_eval.jsonl"


def _rec(
    rid: str,
    text: str,
    language: str,
    intent: str,
    slots: dict[str, Any],
    span_specs: list[tuple[str, str]],
    expected_status: str,
    negated_actions: list[str] | None = None,
    dialogue_flags: dict[str, bool] | None = None,
    dialogue_context: dict[str, Any] | None = None,
    notes: str = "",
) -> dict[str, Any]:
    has_deva = any("\u0900" <= ch <= "\u097f" for ch in text)
    has_telu = any("\u0c00" <= ch <= "\u0c7f" for ch in text)
    has_latn = any(("a" <= ch.lower() <= "z") for ch in text)
    if (has_deva or has_telu) and has_latn:
        script = "mixed"
    elif has_deva:
        script = "devanagari"
    elif has_telu:
        script = "telugu"
    else:
        script = "latin"

    lp = "hi-en" if language in ("hi_devanagari", "hi_roman", "hinglish") else "te-en"
    entity_spans: list[dict[str, Any]] = []
    used: list[tuple[int, int]] = []
    for etype, sub in span_specs:
        idx = text.find(sub)
        while idx != -1:
            end = idx + len(sub)
            if not any(not (end <= us or idx >= ue) for us, ue in used):
                entity_spans.append({"type": etype, "start": idx, "end": end, "value": text[idx:end]})
                used.append((idx, end))
                break
            idx = text.find(sub, idx + 1)
    entity_spans.sort(key=lambda s: s["start"])
    for s in entity_spans:
        assert text[s["start"]:s["end"]] == s["value"], f"Span error in {rid}: {s} vs {text}"

    flags = {
        "has_negation": bool(negated_actions),
        "has_correction": False,
        "is_multi_intent": False,
        "needs_clarification": expected_status == "clarify",
    }
    if dialogue_flags:
        flags.update(dialogue_flags)

    return {
        "id": rid,
        "family_id": f"unseen_{rid}",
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
        "source": "unseen_manual_eval",
        "review_status": "needs_native_review",
        "notes": notes,
    }


def build_unseen_eval() -> list[dict[str, Any]]:
    # Unseen localities: Kondapur, Nallagandla, Himayatnagar, Tolichowki, Malakpet,
    # Baner, Whitefield, Dwarka, Kankarbagh, Hazratganj
    items: list[dict[str, Any]] = [
        # --- CHECK_BILL (7 varieties + typos) ---
        _rec("u01", "क्या आप बता सकते हैं कि मेरा गैस बिल अभी कितना बाकी है?", "hi_devanagari", "CHECK_BILL", {"service": "gas"}, [("service", "गैस")], "ready"),
        _rec("u02", "bhaisaab bijlee ka bil kitna bana hai is baar, no 006543", "hi_roman", "CHECK_BILL", {"service": "electricity", "consumer_id": "006543"}, [("service", "bijlee"), ("consumer_id", "006543")], "ready"),
        _rec("u03", "hey plz chek my pending house tax bill for consumer 90812", "hinglish", "CHECK_BILL", {"service": "property_tax", "consumer_id": "90812"}, [("service", "house tax"), ("consumer_id", "90812")], "ready"),
        _rec("u04", "నా ఇంటి పన్ను బిల్ ఇంకా ఎంత కట్టాలో చూపించగలరా?", "te_telugu", "CHECK_BILL", {"service": "property_tax"}, [("service", "ఇంటి పన్ను")], "ready"),
        _rec("u05", "ey anna ee month current bill entho cheptava id 002468", "te_roman", "CHECK_BILL", {"service": "electricity", "consumer_id": "002468"}, [("service", "current"), ("consumer_id", "002468")], "ready"),
        _rec("u06", "plz dont pay my water bill just show how much is due", "tenglish", "CHECK_BILL", {"service": "water"}, [("service", "water")], "ready", negated_actions=["PAY_BILL"]),
        _rec("u07", "mera neellu bill entha pending hai check cheyyi", "hi_te_en_mixed", "CHECK_BILL", {"service": "water"}, [("service", "neellu")], "ready"),
        _rec("u08", "bill pay mat karna yaar, bas gas ka amnt bata do", "hinglish", "CHECK_BILL", {"service": "gas"}, [("service", "gas")], "ready", negated_actions=["PAY_BILL"]),
        # --- PAY_BILL ---
        _rec("u09", "कृपया मेरे पानी के बिल का भुगतान तुरंत करें, ग्राहक संख्या 007711", "hi_devanagari", "PAY_BILL", {"service": "water", "consumer_id": "007711"}, [("service", "पानी"), ("consumer_id", "007711")], "confirm"),
        _rec("u10", "mujhe property tax jama karwana hai", "hi_roman", "PAY_BILL", {"service": "property_tax"}, [("service", "property tax")], "clarify"),
        _rec("u11", "clear my electricty dues for account 003344 right away", "hinglish", "PAY_BILL", {"service": "electricity", "consumer_id": "003344"}, [("service", "electricty"), ("consumer_id", "003344")], "confirm"),
        _rec("u12", "నా గ్యాస్ బిల్ కట్టాలి, నంబర్ 008899", "te_telugu", "PAY_BILL", {"service": "gas", "consumer_id": "008899"}, [("service", "గ్యాస్"), ("consumer_id", "008899")], "confirm"),
        _rec("u13", "na current bill katteyali bro", "te_roman", "PAY_BILL", {"service": "electricity"}, [("service", "current")], "clarify"),
        _rec("u14", "pay water bill consumer no zero zero six five four three", "tenglish", "PAY_BILL", {"service": "water", "consumer_id": "006543"}, [("service", "water"), ("consumer_id", "zero zero six five four three")], "confirm"),
        _rec("u15", "na electricity bill bharna hai consumer 001928", "hi_te_en_mixed", "PAY_BILL", {"service": "electricity", "consumer_id": "001928"}, [("service", "electricity"), ("consumer_id", "001928")], "confirm"),
        # --- CHECK_APPLICATION_STATUS ---
        _rec("u16", "मेरे आवेदन संख्या APP-4455 की ताज़ा स्थिति बताइए", "hi_devanagari", "CHECK_APPLICATION_STATUS", {"application_id": "APP-4455"}, [("application_id", "APP-4455")], "ready"),
        _rec("u17", "mera naya connection ka aavedan kahan tak pahuncha", "hi_roman", "CHECK_APPLICATION_STATUS", {}, [], "clarify"),
        _rec("u18", "can u track my aplicaton APP-0073 status plz", "hinglish", "CHECK_APPLICATION_STATUS", {"application_id": "APP-0073"}, [("application_id", "APP-0073")], "ready"),
        _rec("u19", "నా దరఖాస్తు APP-2090 ఏ దశలో ఉందో చెప్పండి", "te_telugu", "CHECK_APPLICATION_STATUS", {"application_id": "APP-2090"}, [("application_id", "APP-2090")], "ready"),
        _rec("u20", "na application status em ayindo cheppava", "te_roman", "CHECK_APPLICATION_STATUS", {}, [], "clarify"),
        _rec("u21", "any progress on APP-6612 cheppandi", "tenglish", "CHECK_APPLICATION_STATUS", {"application_id": "APP-6612"}, [("application_id", "APP-6612")], "ready"),
        _rec("u22", "mera application APP-0088 status enti cheppu", "hi_te_en_mixed", "CHECK_APPLICATION_STATUS", {"application_id": "APP-0088"}, [("application_id", "APP-0088")], "ready"),
        # --- REGISTER_COMPLAINT (faults with negation words!) ---
        _rec("u23", "द्वारका में रात से बिजली नहीं आ रही है, कृपया शिकायत दर्ज कीजिए", "hi_devanagari", "REGISTER_COMPLAINT", {"complaint_category": "power_outage", "location": "द्वारका"}, [("location", "द्वारका"), ("complaint_category", "बिजली नहीं आ रही")], "confirm"),
        _rec("u24", "hazratganj mein teen din se kachra nahi utha shikayat likho", "hi_roman", "REGISTER_COMPLAINT", {"complaint_category": "garbage", "location": "hazratganj"}, [("location", "hazratganj"), ("complaint_category", "kachra nahi utha")], "confirm"),
        _rec("u25", "pls file a complant, streetlight not working in Baner", "hinglish", "REGISTER_COMPLAINT", {"complaint_category": "streetlight", "location": "Baner"}, [("complaint_category", "streetlight not working"), ("location", "Baner")], "confirm"),
        _rec("u26", "కొండాపూర్ లో రెండు రోజుల నుండి నీళ్ళు రావట్లేదు, కంప్లైంట్ రాయండి", "te_telugu", "REGISTER_COMPLAINT", {"complaint_category": "water_supply", "location": "కొండాపూర్"}, [("location", "కొండాపూర్"), ("complaint_category", "నీళ్ళు రావట్లేదు")], "confirm"),
        _rec("u27", "Tolichowki lo current ravatledu complaint pettandi", "te_roman", "REGISTER_COMPLAINT", {"complaint_category": "power_outage", "location": "Tolichowki"}, [("location", "Tolichowki"), ("complaint_category", "current ravatledu")], "confirm"),
        _rec("u28", "drainage overflow avthundi Nallagandla lo raise a complaint", "tenglish", "REGISTER_COMPLAINT", {"complaint_category": "other", "location": "Nallagandla"}, [("complaint_category", "drainage overflow"), ("location", "Nallagandla")], "confirm"),
        _rec("u29", "Malakpet mein paani ravatledu complaint pettu", "hi_te_en_mixed", "REGISTER_COMPLAINT", {"complaint_category": "water_supply", "location": "Malakpet"}, [("location", "Malakpet"), ("complaint_category", "paani ravatledu")], "confirm"),
        # --- BOOK_APPOINTMENT (corrections & missing date) ---
        _rec("u30", "शुक्रवार के लिए बिजली ऑफिस में अपॉइंटमेंट बुक कर दीजिए", "hi_devanagari", "BOOK_APPOINTMENT", {"date": "2026-12-25", "service": "electricity"}, [("date", "शुक्रवार"), ("service", "बिजली")], "confirm"),
        _rec("u31", "somvar nahi nahi mangalvar ko milne ka slot book karo", "hi_roman", "BOOK_APPOINTMENT", {"date": "2026-12-29"}, [("date", "mangalvar")], "confirm", dialogue_flags={"has_correction": True, "has_negation": False, "is_multi_intent": False, "needs_clarification": False}),
        _rec("u32", "need to book an apointment for gas connection", "hinglish", "BOOK_APPOINTMENT", {"service": "gas"}, [("service", "gas")], "clarify"),
        _rec("u33", "గురువారం కాదు శనివారం కి అపాయింట్మెంట్ బుక్ చెయ్యండి", "te_telugu", "BOOK_APPOINTMENT", {"date": "2026-12-26"}, [("date", "శనివారం")], "confirm", dialogue_flags={"has_correction": True, "has_negation": False, "is_multi_intent": False, "needs_clarification": False}),
        _rec("u34", "naaku oka appointment kavali ee week lo", "te_roman", "BOOK_APPOINTMENT", {}, [], "clarify"),
        _rec("u35", "book water office appointment Friday actually Saturday ki", "tenglish", "BOOK_APPOINTMENT", {"service": "water", "date": "2026-12-26"}, [("service", "water"), ("date", "Saturday")], "confirm", dialogue_flags={"has_correction": True, "has_negation": False, "is_multi_intent": False, "needs_clarification": False}),
        _rec("u36", "next Monday water slot book cheyyi bhai", "hi_te_en_mixed", "BOOK_APPOINTMENT", {"date": "2026-12-28", "service": "water"}, [("date", "Monday"), ("service", "water")], "confirm"),
        # --- CANCEL_APPOINTMENT ---
        _rec("u37", "मेरा अपॉइंटमेंट APT-551 रद्द कर दीजिए", "hi_devanagari", "CANCEL_APPOINTMENT", {"appointment_id": "APT-551"}, [("appointment_id", "APT-551")], "confirm"),
        _rec("u38", "mujhe apna appointment cancel karwana hai", "hi_roman", "CANCEL_APPOINTMENT", {}, [], "clarify"),
        _rec("u39", "plz cancl my booking APT-0077", "hinglish", "CANCEL_APPOINTMENT", {"appointment_id": "APT-0077"}, [("appointment_id", "APT-0077")], "confirm"),
        _rec("u40", "నా APT-304 అపాయింట్మెంట్ క్యాన్సిల్ చెయ్యండి", "te_telugu", "CANCEL_APPOINTMENT", {"appointment_id": "APT-304"}, [("appointment_id", "APT-304")], "confirm"),
        _rec("u41", "appointment raddu cheyyali konchem", "te_roman", "CANCEL_APPOINTMENT", {}, [], "clarify"),
        _rec("u42", "cancel my Friday appointment cheyyandi", "tenglish", "CANCEL_APPOINTMENT", {"date": "2026-12-25"}, [("date", "Friday")], "confirm"),
        _rec("u43", "mera booking APT-990 cancel cheyyi", "hi_te_en_mixed", "CANCEL_APPOINTMENT", {"appointment_id": "APT-990"}, [("appointment_id", "APT-990")], "confirm"),
        # --- FIND_OFFICE ---
        _rec("u44", "कंकड़बाग में सबसे पास बिजली ऑफिस कहाँ है?", "hi_devanagari", "FIND_OFFICE", {"location": "कंकड़बाग", "service": "electricity"}, [("location", "कंकड़बाग"), ("service", "बिजली")], "ready"),
        _rec("u45", "Whitefield ke paas pani office kahan milega", "hi_roman", "FIND_OFFICE", {"location": "Whitefield", "service": "water"}, [("location", "Whitefield"), ("service", "pani")], "ready"),
        _rec("u46", "where is the nerest municipal service center", "hinglish", "FIND_OFFICE", {}, [], "clarify"),
        _rec("u47", "హిమాయత్ నగర్ దగ్గర గ్యాస్ ఆఫీస్ ఎక్కడ ఉంది?", "te_telugu", "FIND_OFFICE", {"location": "హిమాయత్ నగర్", "service": "gas"}, [("location", "హిమాయత్ నగర్"), ("service", "గ్యాస్")], "ready"),
        _rec("u48", "daggari service office ekkada cheppu", "te_roman", "FIND_OFFICE", {}, [], "clarify"),
        _rec("u49", "Himayatnagar lo nearest electricity office address cheppu", "tenglish", "FIND_OFFICE", {"location": "Himayatnagar", "service": "electricity"}, [("location", "Himayatnagar"), ("service", "electricity")], "ready"),
        _rec("u50", "Kondapur mein gas office ekkada undi", "hi_te_en_mixed", "FIND_OFFICE", {"location": "Kondapur", "service": "gas"}, [("location", "Kondapur"), ("service", "gas")], "ready"),
        # --- HELP ---
        _rec("u51", "यह सिस्टम कौन से कामों में मदद कर सकता है?", "hi_devanagari", "HELP", {}, [], "ready"),
        _rec("u52", "kaise use karein isko bata do", "hi_roman", "HELP", {}, [], "ready"),
        _rec("u53", "what tasks can this voice bot handle", "hinglish", "HELP", {}, [], "ready"),
        _rec("u54", "ఈ అసిస్టెంట్ నాకు ఎలా సహాయం చెయ్యగలదు?", "te_telugu", "HELP", {}, [], "ready"),
        _rec("u55", "em panulu cheyagalavo okasari cheppu", "te_roman", "HELP", {}, [], "ready"),
        _rec("u56", "list all supported services help plz", "tenglish", "HELP", {}, [], "ready"),
        # --- UNKNOWN (hard negatives + chitchat + out-of-scope) ---
        _rec("u57", "क्या आज हैदराबाद में बारिश होगी?", "hi_devanagari", "UNKNOWN", {}, [], "unknown"),
        _rec("u58", "kya electricity department mein job vacancy hai", "hi_roman", "UNKNOWN", {}, [], "unknown"),
        _rec("u59", "suggest a good biryani place near Kondapur", "hinglish", "UNKNOWN", {}, [], "unknown"),
        _rec("u60", "కరెంట్ వాడకం తగ్గించుకోవడానికి ఏం చిట్కాలు ఉన్నాయి?", "te_telugu", "UNKNOWN", {}, [], "unknown"),
        _rec("u61", "repu cinema tickets book cheyyi", "te_roman", "UNKNOWN", {}, [], "unknown"),
        _rec("u62", "why is my neighbor getting lower water bill than me", "tenglish", "UNKNOWN", {}, [], "unknown"),
        _rec("u63", "play some Telugu melody songs bhai", "hi_te_en_mixed", "UNKNOWN", {}, [], "unknown"),
        # --- Pure negation & Multi-intent ---
        _rec("u64", "बिल पे मत करो भाई, रहने दो", "hi_devanagari", "UNKNOWN", {}, [], "clarify", negated_actions=["PAY_BILL"], dialogue_flags={"has_negation": True, "has_correction": False, "is_multi_intent": False, "needs_clarification": True}),
        _rec("u65", "complaint register cheyyoddu please", "tenglish", "UNKNOWN", {}, [], "clarify", negated_actions=["REGISTER_COMPLAINT"], dialogue_flags={"has_negation": True, "has_correction": False, "is_multi_intent": False, "needs_clarification": True}),
        _rec("u66", "Check my water bill and also file a garbage complaint in Dwarka", "hinglish", "CHECK_BILL", {}, [], "clarify", dialogue_flags={"has_negation": False, "has_correction": False, "is_multi_intent": True, "needs_clarification": True}),
        _rec("u67", "Na gas bill check cheyyi mariyu Friday appointment book cheyyi", "tenglish", "CHECK_BILL", {}, [], "clarify", dialogue_flags={"has_negation": False, "has_correction": False, "is_multi_intent": True, "needs_clarification": True}),
        # --- Follow-up context turns ---
        _rec("u68", "005432", "hinglish", "PAY_BILL", {"consumer_id": "005432"}, [("consumer_id", "005432")], "confirm", dialogue_context={"prior_intent": "PAY_BILL", "prior_slots": {"service": "electricity"}, "awaiting_slot": "consumer_id"}),
        _rec("u69", "Kondapur", "tenglish", "FIND_OFFICE", {"location": "Kondapur"}, [("location", "Kondapur")], "ready", dialogue_context={"prior_intent": "FIND_OFFICE", "prior_slots": {"service": "water"}, "awaiting_slot": "location"}),
        _rec("u70", "Tuesday", "hi_roman", "BOOK_APPOINTMENT", {"date": "2026-12-29"}, [("date", "Tuesday")], "confirm", dialogue_context={"prior_intent": "BOOK_APPOINTMENT", "prior_slots": {}, "awaiting_slot": "date"}),
    ]
    return items


def main() -> int:
    items = build_unseen_eval()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", encoding="utf-8") as fh:
        for item in items:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"Wrote {len(items)} unseen evaluation records to {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
