"""Tests for all Section 6 decision policy behaviors, paraphrases, and two-witness check."""

import pytest

from src.pipeline import BhashaPipeline
from src.policy import check_two_witness_digits
from src.schemas import ConversationContext

REF_WED = "2026-12-23"


@pytest.fixture(scope="module")
def pipe() -> BhashaPipeline:
    return BhashaPipeline()


def test_section6_required_behaviors(pipe: BhashaPipeline):
    # 1. CHECK_BILL ready
    r1 = pipe.predict_text("Na electricity bill amount check cheyyi, consumer number 4521", "te-en", REF_WED)
    assert r1.intent == "CHECK_BILL"
    assert r1.slots.get("service") == "electricity"
    assert r1.slots.get("consumer_id") == "4521"
    assert r1.status.value == "ready"
    assert r1.needs_clarification is False

    # 2. Negated PAY_BILL + CHECK_BILL, clarify service
    r2 = pipe.predict_text("Bill pay mat karna, sirf amount check karo", "hi-en", REF_WED)
    assert r2.intent == "CHECK_BILL"
    assert "PAY_BILL" in r2.negated_actions
    assert r2.status.value == "clarify"
    assert "service" in r2.missing_slots

    # 3. BOOK_APPOINTMENT clarify date
    r3 = pipe.predict_text("Appointment book cheyyi", "te-en", REF_WED)
    assert r3.intent == "BOOK_APPOINTMENT"
    assert r3.status.value == "clarify"
    assert "date" in r3.missing_slots

    # 4. PAY_BILL clarify consumer_id
    r4 = pipe.predict_text("Water bill pay karna hai", "hi-en", REF_WED)
    assert r4.intent == "PAY_BILL"
    assert r4.slots.get("service") == "water"
    assert r4.status.value == "clarify"
    assert "consumer_id" in r4.missing_slots

    # 5. PAY_BILL spoken leading-zero consumer_id -> confirm
    r5 = pipe.predict_text(
        "Water bill pay karna hai, consumer number zero zero four five two one",
        "hi-en",
        REF_WED,
    )
    assert r5.intent == "PAY_BILL"
    assert r5.slots.get("consumer_id") == "004521"
    assert r5.status.value == "confirm"
    assert r5.needs_clarification is False

    # 6. Self-correction Monday -> Tuesday -> 2026-12-29 confirm
    r6 = pipe.predict_text("Monday... sorry Tuesday appointment book karo", "hi-en", REF_WED)
    assert r6.intent == "BOOK_APPOINTMENT"
    assert r6.slots.get("date") == "2026-12-29"
    assert r6.status.value == "confirm"

    # 7. Fault description with "nahi" must NOT negate complaint
    r7 = pipe.predict_text("Ghar mein bijli nahi aa rahi, complaint register karo", "hi-en", REF_WED)
    assert r7.intent == "REGISTER_COMPLAINT"
    assert r7.slots.get("complaint_category") == "power_outage"
    assert "REGISTER_COMPLAINT" not in r7.negated_actions
    assert r7.status.value == "confirm"

    # 8. Pure negated action -> no action, clarify
    r8 = pipe.predict_text("Complaint register mat karo", "hi-en", REF_WED)
    assert r8.intent is None
    assert "REGISTER_COMPLAINT" in r8.negated_actions
    assert r8.status.value == "clarify"

    # 9. FIND_OFFICE missing location -> clarify
    r9 = pipe.predict_text("Nearest service office ekkada?", "te-en", REF_WED)
    assert r9.intent == "FIND_OFFICE"
    assert r9.status.value == "clarify"
    assert "location" in r9.missing_slots

    # 10. UNKNOWN
    r10 = pipe.predict_text("Aaj mausam kaisa hai?", "hi-en", REF_WED)
    assert r10.intent == "UNKNOWN"
    assert r10.status.value == "unknown"

    # 11. Multi-intent -> clarify which one
    r11 = pipe.predict_text("Bill check karo aur appointment book karo", "hi-en", REF_WED)
    assert r11.status.value == "clarify"
    assert "MULTIPLE_INTENTS" in r11.reason_codes


def test_unseen_paraphrases_both_language_pairs(pipe: BhashaPipeline):
    # Telugu fault description with "ledu" must not negate complaint
    rt = pipe.predict_text("Maa intlo current ravatledu, complaint pettu", "te-en", REF_WED)
    assert rt.intent == "REGISTER_COMPLAINT"
    assert rt.slots.get("complaint_category") == "power_outage"
    assert rt.status.value == "confirm"

    # Telugu negation + positive action
    rt_neg = pipe.predict_text("Gas bill pay cheyyoddu, just amount enta cheppu", "te-en", REF_WED)
    assert rt_neg.intent == "CHECK_BILL"
    assert "PAY_BILL" in rt_neg.negated_actions
    assert rt_neg.slots.get("service") == "gas"
    assert rt_neg.status.value == "ready"

    # Hindi self-correction with "nahi"
    rh_corr = pipe.predict_text("Electricity nahi, water bill check karo consumer number 0123", "hi-en", REF_WED)
    assert rh_corr.intent == "CHECK_BILL"
    assert rh_corr.slots.get("service") == "water"
    assert rh_corr.slots.get("consumer_id") == "0123"
    assert rh_corr.status.value == "ready"

    # Hindi hard negative mentioning bill without action
    rh_unk = pipe.predict_text("Kya electricity bill har mahine aata hai?", "hi-en", REF_WED)
    assert rh_unk.intent == "UNKNOWN"
    assert rh_unk.status.value == "unknown"


def test_one_turn_clarification_and_cancel(pipe: BhashaPipeline):
    ctx = ConversationContext(prior_intent="PAY_BILL", prior_slots={"service": "water"}, awaiting_slot="consumer_id")
    r_reply = pipe.predict_text("004521", "hi-en", REF_WED, context=ctx)
    assert r_reply.intent == "PAY_BILL"
    assert r_reply.slots.get("service") == "water"
    assert r_reply.slots.get("consumer_id") == "004521"
    assert r_reply.status.value == "confirm"

    r_cancel = pipe.predict_text("cancel", "hi-en", REF_WED, context=ctx)
    assert r_cancel.status.value == "clarify"
    assert "CANCELLED" in r_cancel.reason_codes


def test_two_witness_digit_check():
    ok, nat = check_two_witness_digits("004521", "zero zero four five two one")
    assert ok is True and nat == "004521"

    bad_len, nat2 = check_two_witness_digits("004521", "four five two one")
    assert bad_len is False and nat2 == "4521"

    bad_missing, nat3 = check_two_witness_digits("4521", "bill check karo")
    assert bad_missing is False and nat3 is None


def test_all_sample_jsonl_examples(pipe: BhashaPipeline):
    import json
    from pathlib import Path

    sample_path = Path("data/sample.jsonl")
    records = [
        json.loads(line)
        for line in sample_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(records) == 10
    for rec in records:
        res = pipe.predict_text(
            rec["transcript"],
            rec["language_pair"],
            rec.get("reference_date", REF_WED),
        )
        assert res.intent == rec["intent"], f"{rec['id']}: intent {res.intent} != {rec['intent']}"
        assert res.status.value == rec["expected_status"], (
            f"{rec['id']}: status {res.status.value} != {rec['expected_status']}"
        )
        assert res.slots == rec["slots"], f"{rec['id']}: slots {res.slots} != {rec['slots']}"
        assert set(rec.get("negated_actions", [])).issubset(set(res.negated_actions)), (
            f"{rec['id']}: negated {res.negated_actions} missing {rec.get('negated_actions')}"
        )
