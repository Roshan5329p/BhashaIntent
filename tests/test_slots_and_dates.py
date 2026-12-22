"""Tests for slot extraction, date resolution, leading zeros, and corrections."""

from src.normalize import normalize_text
from src.slots import extract_slots

REF_WED = "2026-12-23"  # Wednesday


def test_weekday_next_occurrence_and_same_weekday():
    t1 = "Tuesday appointment book karo"
    r1 = extract_slots(t1, normalize_text(t1), reference_date=REF_WED, intent_hint="BOOK_APPOINTMENT")
    assert r1.slots.get("date") == "2026-12-29"

    t_same = "Wednesday appointment book karo"
    r_same = extract_slots(t_same, normalize_text(t_same), reference_date=REF_WED, intent_hint="BOOK_APPOINTMENT")
    assert r_same.ambiguous_date_reason == "AMBIGUOUS_DATE"


def test_past_date_and_kal_rules():
    t_past = "Yesterday appointment book karo"
    r_past = extract_slots(t_past, normalize_text(t_past), reference_date=REF_WED, intent_hint="BOOK_APPOINTMENT")
    assert r_past.ambiguous_date_reason == "PAST_DATE"

    t_kal_future = "Kal appointment book karo"
    r_kal_f = extract_slots(t_kal_future, normalize_text(t_kal_future), reference_date=REF_WED, intent_hint="BOOK_APPOINTMENT")
    assert r_kal_f.slots.get("date") == "2026-12-24"

    t_kal_nonfuture = "Kal mera electricity bill check karo"
    r_kal_nf = extract_slots(t_kal_nonfuture, normalize_text(t_kal_nonfuture), reference_date=REF_WED, intent_hint="CHECK_BILL")
    assert r_kal_nf.ambiguous_date_reason == "AMBIGUOUS_DATE"


def test_self_correction_vs_conflict():
    t_corr = "Monday... sorry Tuesday appointment book karo"
    r_corr = extract_slots(t_corr, normalize_text(t_corr), reference_date=REF_WED, intent_hint="BOOK_APPOINTMENT")
    assert r_corr.slots.get("date") == "2026-12-29"
    assert "date" not in r_corr.conflicting_slots
    assert "SELF_CORRECTED" in r_corr.reason_codes

    t_conf = "Monday Tuesday appointment book karo"
    r_conf = extract_slots(t_conf, normalize_text(t_conf), reference_date=REF_WED, intent_hint="BOOK_APPOINTMENT")
    assert "date" in r_conf.conflicting_slots


def test_three_script_services_and_leading_zeros():
    t_hi = "मेरा बिजली बिल चेक करो, consumer number 004521"
    r_hi = extract_slots(t_hi, normalize_text(t_hi), reference_date=REF_WED, intent_hint="CHECK_BILL")
    assert r_hi.slots.get("service") == "electricity"
    assert r_hi.slots.get("consumer_id") == "004521"

    t_te = "నా నీళ్ళు బిల్ చెక్ చెయ్యి, consumer number 007890"
    r_te = extract_slots(t_te, normalize_text(t_te), reference_date=REF_WED, intent_hint="CHECK_BILL")
    assert r_te.slots.get("service") == "water"
    assert r_te.slots.get("consumer_id") == "007890"


def test_invalid_consumer_id_length():
    t = "Water bill pay karna hai, consumer number 12"
    r = extract_slots(t, normalize_text(t), reference_date=REF_WED, intent_hint="PAY_BILL")
    assert "consumer_id" in r.invalid_slots


def test_nearest_service_office_not_treated_as_location():
    t = "Nearest service office ekkada?"
    r = extract_slots(t, normalize_text(t), reference_date=REF_WED, intent_hint="FIND_OFFICE")
    assert "location" not in r.slots
