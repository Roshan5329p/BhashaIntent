"""Tests for real-time English translation across Hindi, Telugu, Hinglish, and Tenglish."""

from __future__ import annotations

import httpx
import pytest

from src.pipeline import BhashaPipeline
from src.schemas import PredictResponse
from src.translate import _ROMAN_WORD_RE, translate_to_english


def test_roman_regex_preserves_ids_and_numbers():
    sample = "Check APP-0042 and APT-109 for consumer 004521 bill"
    matched = [m.group(1) for m in _ROMAN_WORD_RE.finditer(sample)]
    assert matched == ["Check", "and", "for", "consumer", "bill"]
    assert "APP" not in matched
    assert "APT" not in matched


def test_translation_failure_is_graceful(monkeypatch: pytest.MonkeyPatch):
    def _boom(*args, **kwargs):
        raise httpx.ConnectError("network down")

    monkeypatch.setattr(httpx.Client, "get", _boom)
    pipe = BhashaPipeline(nlu_backend="tfidf")
    resp = pipe.predict_text("Mera electricity bill 004521 pay karna hai", language_pair="hi-en")
    assert isinstance(resp, PredictResponse)
    assert resp.intent == "PAY_BILL"
    assert resp.slots.get("consumer_id") == "004521"
    assert resp.english_translation is None
    assert resp.translation_error is not None
    assert "could not be fetched" in resp.translation_error.lower()
    assert resp.timings_ms.translation is not None


def test_translation_disabled_via_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("BHASHA_TRANSLATE_PROVIDER", "off")
    res = translate_to_english("मेरा बिजली का बिल कितना आया है?", language_pair="hi-en")
    assert res.english_translation is None
    assert res.translation_error is not None


@pytest.mark.parametrize(
    "text,lp,expected_terms",
    [
        ("मेरा बिजली का बिल कितना आया है?", "hi-en", ["electricity", "bill"]),
        ("నా కరెంట్ బిల్లు ఎంత వచ్చింది?", "te-en", ["bill"]),
        ("Na current bill entha vachindi?", "te-en", ["bill"]),
        ("Bill pay mat karna, sirf consumer 004521 ka balance check karo", "hi-en", ["004521", "balance"]),
    ],
)
def test_live_translation_preserves_meaning_and_ids(text: str, lp: str, expected_terms: list[str]):
    res = translate_to_english(text, language_pair=lp)
    assert res.translation_error is None
    assert res.english_translation is not None
    lower = res.english_translation.lower()
    for term in expected_terms:
        assert term.lower() in lower, f"Expected {term!r} in {res.english_translation!r}"
    if "mat karna" in text.lower():
        assert any(neg in lower for neg in ("don't", "do not", "not")), f"Negation lost in {res.english_translation!r}"
