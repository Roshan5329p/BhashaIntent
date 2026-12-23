"""Regression & unit tests for BhashaIntent multilingual English translation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from src.pipeline import BhashaPipeline
from src.schemas import PredictResponse
from src.translate import (
    _ID_OR_NUMBER_RE,
    _extract_mymemory_text,
    _transliterate_clause_preserving_ids,
    translate_to_english,
)

EVAL_PATH = Path("data/translation_eval.jsonl")


def test_id_and_number_regex_preserves_codes():
    sample = "Check APP-0042, APT-0089, and consumer 004521 bill"
    found = _ID_OR_NUMBER_RE.findall(sample)
    assert found == ["APP-0042", "APT-0089", "004521"]


def test_mymemory_prefers_neural_mt_over_polluted_tm():
    """Crowd-TM returned 'Call it quits' for 'help', while MT! returned 'Help'."""
    payload: dict[str, Any] = {
        "responseStatus": 200,
        "responseData": {"translatedText": "Call it quits"},
        "matches": [
            {"created-by": "Public Web", "translation": "Call it quits"},
            {"created-by": "MT!", "translation": "Help"},
        ],
    }
    assert _extract_mymemory_text(payload) == "Help"


def test_inputtools_comma_splitting_preserves_all_clauses(monkeypatch: pytest.MonkeyPatch):
    """Ensure commas never cause words after ',' (like 'water bill') to be dropped."""
    seen_queries: list[str] = []

    class _FakeResp:
        def __init__(self, text: str) -> None:
            self._text = text

        def raise_for_status(self) -> None:
            return None

        def json(self) -> Any:
            return ["SUCCESS", [[self._text, [f"XLIT({self._text})"], [], {}]]]

    def _fake_get(self: httpx.Client, url: str, params: dict[str, Any] | None = None, **kwargs: Any):
        q = (params or {}).get("text", "")
        seen_queries.append(q)
        return _FakeResp(q)

    monkeypatch.setattr(httpx.Client, "get", _fake_get)
    with httpx.Client() as client:
        out = _transliterate_clause_preserving_ids(
            client,
            "Electricity kadu, na water bill 004521 check cheyyandi.",
            "te",
        )
    assert "004521" in out
    assert "water bill" in out
    assert "," in out
    assert all("," not in q for q in seen_queries)


def test_workers_ai_failure_falls_back_to_mymemory(monkeypatch: pytest.MonkeyPatch):
    """When Workers AI fails, auto mode falls back cleanly to MyMemory MT!."""

    class _FakeResp:
        def __init__(self, payload: Any) -> None:
            self._payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> Any:
            return self._payload

    def _fake_post(self: httpx.Client, url: str, **kwargs: Any):
        raise httpx.ConnectError("worker unreachable")

    def _fake_get(self: httpx.Client, url: str, params: dict[str, Any] | None = None, **kwargs: Any):
        if "mymemory" in url:
            return _FakeResp(
                {
                    "responseStatus": 200,
                    "responseData": {"translatedText": "Don't pay the bill, just tell me how much it is."},
                    "matches": [{"created-by": "MT!", "translation": "Don't pay the bill, just tell me how much it is."}],
                }
            )
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setenv("BHASHA_TRANSLATE_PROVIDER", "auto")
    monkeypatch.setattr(httpx.Client, "post", _fake_post)
    monkeypatch.setattr(httpx.Client, "get", _fake_get)
    res = translate_to_english("బిల్లు చెల్లించవద్దు, కేవలం ఎంత వచ్చిందో చెప్పండి.", language_pair="te-en")
    assert res.translation_error is None
    assert res.translation_provider == "mymemory-mt"
    assert res.english_translation == "Don't pay the bill, just tell me how much it is."


def test_mymemory_quota_warning_falls_back_to_gtx(monkeypatch: pytest.MonkeyPatch):
    """When MyMemory returns a quota warning, auto mode falls back cleanly to GTX."""

    class _FakeResp:
        def __init__(self, payload: Any) -> None:
            self._payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> Any:
            return self._payload

    def _fake_post(self: httpx.Client, url: str, **kwargs: Any):
        raise httpx.ConnectError("worker disabled")

    def _fake_get(self: httpx.Client, url: str, params: dict[str, Any] | None = None, **kwargs: Any):
        if "mymemory" in url:
            return _FakeResp(
                {
                    "responseStatus": 200,
                    "responseData": {"translatedText": "MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE TRANSLATIONS"},
                    "matches": [],
                }
            )
        if "translate.googleapis.com" in url:
            return _FakeResp([[["How much is my electricity bill?"]], None, "hi"])
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setenv("BHASHA_TRANSLATE_PROVIDER", "auto")
    monkeypatch.setattr(httpx.Client, "post", _fake_post)
    monkeypatch.setattr(httpx.Client, "get", _fake_get)
    res = translate_to_english("मेरा बिजली का बिल कितना आया है?", language_pair="hi-en")
    assert res.translation_error is None
    assert res.english_translation == "How much is my electricity bill?"
    assert res.translation_provider == "google-gtx"


def test_translation_failure_keeps_nlu_intact(monkeypatch: pytest.MonkeyPatch):
    def _boom(*args: Any, **kwargs: Any):
        raise httpx.ConnectError("network down")

    monkeypatch.setenv("BHASHA_TRANSLATE_PROVIDER", "auto")
    monkeypatch.setattr(httpx.Client, "post", _boom)
    monkeypatch.setattr(httpx.Client, "get", _boom)
    pipe = BhashaPipeline(nlu_backend="tfidf")
    resp = pipe.predict_text("Mera electricity bill 004521 pay karna hai", language_pair="hi-en")
    assert isinstance(resp, PredictResponse)
    assert resp.intent == "PAY_BILL"
    assert resp.slots.get("consumer_id") == "004521"
    assert resp.english_translation is None
    assert resp.translation_error is not None
    assert "unavailable" in resp.translation_error.lower()
    assert resp.timings_ms.translation is not None


def test_translation_disabled_via_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("BHASHA_TRANSLATE_PROVIDER", "off")
    res = translate_to_english("బిల్లు చెల్లించవద్దు, కేవలం ఎంత వచ్చిందో చెప్పండి.", language_pair="te-en")
    assert res.english_translation is None
    assert res.translation_error is not None


def test_exact_telugu_negation_and_perspective_example():
    """Required exact Telugu regression test."""
    text = "బిల్లు చెల్లించవద్దు, కేవలం ఎంత వచ్చిందో చెప్పండి."
    res = translate_to_english(text, language_pair="te-en")
    assert res.translation_error is None
    assert res.english_translation is not None
    low = res.english_translation.lower()
    assert any(neg in low for neg in ("don't", "do not")), f"Missing negation: {res.english_translation!r}"
    assert "pay" in low and "bill" in low
    assert "tell me" in low, f"Wrong speaker perspective: {res.english_translation!r}"
    assert "tell them" not in low
    assert "received" not in low
    assert "how much" in low


@pytest.mark.parametrize(
    "item",
    [
        json.loads(line)
        for line in EVAL_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ],
    ids=lambda x: x["id"],
)
def test_multilingual_eval_regression(item: dict[str, Any]):
    res = translate_to_english(item["text"], language_pair=item["language_pair"])
    assert res.translation_error is None, f"{item['id']} error: {res.translation_error}"
    assert res.english_translation is not None
    out = res.english_translation
    low = out.lower()
    for group in item.get("must_contain_any", []):
        assert any(t.lower() in low for t in group), f"{item['id']}: missing any of {group} in {out!r}"
    for bad in item.get("must_not_contain", []):
        assert bad.lower() not in low, f"{item['id']}: forbidden {bad!r} in {out!r}"
    for req_id in item.get("preserve_ids", []):
        assert req_id in out, f"{item['id']}: ID {req_id!r} lost in {out!r}"
