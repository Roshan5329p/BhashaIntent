"""Tests for Unicode normalization, script digits, number words, and offsets."""

from src.normalize import normalize_text, parse_number_words_to_digits


def test_nfc_and_ascii_lowercase_only():
    raw = "Na Electricity Bill 4521\u0915\u094b \u0c1a\u0c42\u0c21\u0c41"
    res = normalize_text(raw)
    assert res.normalized_text.startswith("na electricity bill 4521")
    assert len(res.normalized_text) == len(res.raw_text)


def test_devanagari_and_telugu_digits_mapped():
    res_hi = normalize_text("Consumer number ०४५२१")
    assert "04521" in res_hi.normalized_text
    assert any(s.value == "04521" for s in res_hi.digit_spans)

    res_te = normalize_text("Consumer number ౦౦౪౫౨౧")
    assert "004521" in res_te.normalized_text
    assert any(s.value == "004521" for s in res_te.digit_spans)


def test_spoken_number_words_and_leading_zeros():
    res = normalize_text("Water bill pay karna hai, consumer number zero zero four five two one")
    values = [s.value for s in res.digit_spans]
    assert "004521" in values
    span = [s for s in res.digit_spans if s.value == "004521"][0]
    assert "zero" in res.raw_text[span.start:span.end].lower()


def test_double_triple_and_indic_words():
    assert parse_number_words_to_digits("double zero four five") == "0045"
    assert parse_number_words_to_digits("triple one two three") == "11123"
    assert parse_number_words_to_digits("shunya ek do teen char") == "01234"
    assert parse_number_words_to_digits("sunna rendu mudu nalugu") == "0234"
    assert parse_number_words_to_digits("शून्य चार पांच दो एक") == "04521"
    assert parse_number_words_to_digits("సున్నా నాలుగు ఐదు రెండు") == "0452"
