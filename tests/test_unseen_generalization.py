"""Tests for unseen multilingual generalization across all 7 language/script varieties."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.pipeline import BhashaPipeline
from src.schemas import ConversationContext

REF_WED = "2026-12-23"


@pytest.fixture(scope="module")
def pipe() -> BhashaPipeline:
    return BhashaPipeline()


def test_unseen_eval_file_integrity():
    path = Path("data/unseen_eval.jsonl")
    assert path.exists()
    records = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(records) >= 60

    langs = {r["language"] for r in records}
    scripts = {r["script"] for r in records}
    assert langs == {
        "hi_devanagari",
        "hi_roman",
        "hinglish",
        "te_telugu",
        "te_roman",
        "tenglish",
        "hi_te_en_mixed",
    }
    assert {"devanagari", "telugu", "latin"}.issubset(scripts)
    for rec in records:
        for span in rec.get("entity_spans") or []:
            assert rec["text"][span["start"]:span["end"]] == span["value"]


@pytest.mark.parametrize(
    "text,lp,exp_intent,exp_status",
    [
        ("क्या आप बता सकते हैं कि मेरा गैस बिल अभी कितना बाकी है?", "hi-en", "CHECK_BILL", "ready"),
        ("hey plz chek my pending house tax bill for consumer 90812", "hi-en", "CHECK_BILL", "ready"),
        ("నా గ్యాస్ బిల్ కట్టాలి, నంబర్ 008899", "te-en", "PAY_BILL", "confirm"),
        ("dwarka mein teen din se kachra nahi utha shikayat likho", "hi-en", "REGISTER_COMPLAINT", "confirm"),
        ("Tolichowki lo current ravatledu complaint pettandi", "te-en", "REGISTER_COMPLAINT", "confirm"),
        ("somvar nahi nahi mangalvar ko slot book karo", "hi-en", "BOOK_APPOINTMENT", "confirm"),
        ("repu cinema tickets book cheyyi", "te-en", "UNKNOWN", "unknown"),
        ("suggest a good biryani place near Kondapur", "hi-en", "UNKNOWN", "unknown"),
        ("बिल पे मत करो भाई, रहने दो", "hi-en", None, "clarify"),
        ("complaint register cheyyoddu please", "te-en", None, "clarify"),
    ],
)
def test_unseen_free_form_requests(
    pipe: BhashaPipeline,
    text: str,
    lp: str,
    exp_intent: str | None,
    exp_status: str,
):
    resp = pipe.predict_text(text, language_pair=lp, reference_date=REF_WED)
    if exp_intent is not None:
        assert resp.intent == exp_intent, f"text={text!r} got={resp.intent} status={resp.status}"
    assert resp.status.value == exp_status, f"text={text!r} got={resp.status} reasons={resp.reason_codes}"


def test_unseen_followup_turn_with_leading_zero(pipe: BhashaPipeline):
    ctx = ConversationContext(
        prior_intent="PAY_BILL",
        prior_slots={"service": "electricity"},
        awaiting_slot="consumer_id",
        turn_count=1,
    )
    resp = pipe.predict_text("005432", language_pair="hi-en", reference_date=REF_WED, context=ctx)
    assert resp.intent == "PAY_BILL"
    assert resp.slots.get("service") == "electricity"
    assert resp.slots.get("consumer_id") == "005432"
    assert resp.status.value == "confirm"
