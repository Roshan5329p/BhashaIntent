"""Real-time English translation for arbitrary Hindi, Telugu, Hinglish, and Tenglish input.

Translation is intentionally decoupled from intent classification and slot extraction:
it never mutates the transcript passed to the NLU pipeline and never substitutes
predefined example translations.
"""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")
# Standalone alphabetic words NOT adjacent to digits or hyphens so IDs like APP-0042 / 004521 stay verbatim.
_ROMAN_WORD_RE = re.compile(r"(?<![A-Za-z0-9-])([A-Za-z]+)(?![A-Za-z0-9-])")

_GTX_URL = "https://translate.googleapis.com/translate_a/single"
_INPUTTOOLS_URL = "https://inputtools.google.com/request"
_INPUTTOOLS_BATCH_SIZE = 25


@dataclass
class TranslationResult:
    """Structured result of translating user input into natural English."""

    english_translation: str | None
    translation_provider: str | None
    translation_error: str | None
    latency_ms: float


def _detect_native_script(text: str) -> str | None:
    """Return 'hi' or 'te' when text contains Devanagari or Telugu script."""
    has_hi = bool(_DEVANAGARI_RE.search(text))
    has_te = bool(_TELUGU_RE.search(text))
    if has_te and not has_hi:
        return "te"
    if has_hi and not has_te:
        return "hi"
    if has_hi and has_te:
        return "auto"
    return None


def _gtx_translate(client: httpx.Client, q: str, sl: str) -> tuple[str | None, str | None]:
    """Translate text to English using Google Translate's public GTX endpoint."""
    resp = client.get(
        _GTX_URL,
        params={"client": "gtx", "sl": sl, "tl": "en", "dt": "t", "q": q},
    )
    resp.raise_for_status()
    data: Any = resp.json()
    if not isinstance(data, list) or not data or not isinstance(data[0], list):
        return None, None
    translated = "".join(
        str(seg[0]) for seg in data[0] if isinstance(seg, list) and seg and seg[0]
    ).strip()
    detected = str(data[2]).strip() if len(data) > 2 and data[2] else None
    return (translated or None), detected


def _transliterate_roman(client: httpx.Client, text: str, target_lang: str) -> str:
    """Transliterate standalone Roman words into Devanagari/Telugu while preserving IDs and numbers."""
    matches = list(_ROMAN_WORD_RE.finditer(text))
    if not matches:
        return text

    unique_words: list[str] = []
    seen: set[str] = set()
    for m in matches:
        w = m.group(1)
        lw = w.lower()
        if lw not in seen:
            seen.add(lw)
            unique_words.append(w)

    itc = f"{target_lang}-t-i0-und"
    word_map: dict[str, str] = {}
    for start in range(0, len(unique_words), _INPUTTOOLS_BATCH_SIZE):
        batch = unique_words[start : start + _INPUTTOOLS_BATCH_SIZE]
        resp = client.get(
            _INPUTTOOLS_URL,
            params={"text": ",".join(batch), "itc": itc, "num": 1},
        )
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list) and len(data) >= 2 and data[0] == "SUCCESS":
            for entry in data[1]:
                if (
                    isinstance(entry, list)
                    and len(entry) >= 2
                    and isinstance(entry[1], list)
                    and entry[1]
                ):
                    orig = str(entry[0])
                    cand = str(entry[1][0]).strip()
                    if cand:
                        word_map[orig.lower()] = cand

    if not word_map:
        return text

    def _replace(match: re.Match[str]) -> str:
        word = match.group(1)
        return word_map.get(word.lower(), word)

    return _ROMAN_WORD_RE.sub(_replace, text)


def _libretranslate(
    client: httpx.Client, text: str, base_url: str, api_key: str | None
) -> str | None:
    payload: dict[str, Any] = {
        "q": text,
        "source": "auto",
        "target": "en",
        "format": "text",
    }
    if api_key:
        payload["api_key"] = api_key
    resp = client.post(f"{base_url.rstrip('/')}/translate", json=payload)
    resp.raise_for_status()
    data = resp.json()
    if isinstance(data, dict) and data.get("translatedText"):
        return str(data["translatedText"]).strip()
    return None


def translate_to_english(
    text: str,
    language_pair: str = "hi-en",
    timeout_s: float = 8.0,
) -> TranslationResult:
    """Translate arbitrary Hindi, Telugu, Hinglish, or Tenglish text to English.

    Respects:
      - ``BHASHA_TRANSLATE_PROVIDER``: ``"auto"`` (default), ``"gtx"``, ``"libretranslate"``, or ``"off"``.
      - ``LIBRETRANSLATE_URL`` / ``LIBRETRANSLATE_API_KEY`` when using LibreTranslate.
    """
    t0 = time.perf_counter()
    clean = (text or "").strip()
    if not clean:
        return TranslationResult(None, None, None, 0.0)

    provider = os.getenv("BHASHA_TRANSLATE_PROVIDER", "auto").strip().lower()
    if provider in {"off", "disabled", "none"}:
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return TranslationResult(
            english_translation=None,
            translation_provider=None,
            translation_error="English translation is disabled by configuration.",
            latency_ms=ms,
        )

    libre_url = (os.getenv("LIBRETRANSLATE_URL") or "").strip()
    libre_key = (os.getenv("LIBRETRANSLATE_API_KEY") or "").strip() or None

    try:
        with httpx.Client(timeout=timeout_s) as client:
            if provider == "libretranslate" or (provider == "auto" and libre_url):
                if not libre_url:
                    raise ValueError("LIBRETRANSLATE_URL is not configured.")
                tr = _libretranslate(client, clean, libre_url, libre_key)
                ms = round((time.perf_counter() - t0) * 1000.0, 2)
                if tr:
                    return TranslationResult(tr, "libretranslate", None, ms)
                return TranslationResult(
                    None,
                    "libretranslate",
                    "English translation could not be fetched right now. Showing original input.",
                    ms,
                )

            native_lang = _detect_native_script(clean)
            if native_lang:
                tr, _ = _gtx_translate(client, clean, native_lang)
                ms = round((time.perf_counter() - t0) * 1000.0, 2)
                if tr:
                    return TranslationResult(tr, "google-gtx", None, ms)
                return TranslationResult(
                    None,
                    "google-gtx",
                    "English translation could not be fetched right now. Showing original input.",
                    ms,
                )

            # Latin script: Hinglish, Tenglish, or plain English
            tr_auto, det_lang = _gtx_translate(client, clean, "auto")
            same_as_input = bool(tr_auto and tr_auto.strip().lower() == clean.lower())

            if det_lang == "en" and same_as_input:
                ms = round((time.perf_counter() - t0) * 1000.0, 2)
                return TranslationResult(clean, "passthrough-en", None, ms)

            if det_lang in {"hi", "te"} or same_as_input or not tr_auto:
                target_lang = (
                    det_lang
                    if det_lang in {"hi", "te"}
                    else ("hi" if language_pair == "hi-en" else "te")
                )
                native_text = _transliterate_roman(client, clean, target_lang)
                if native_text and native_text.strip() != clean:
                    tr_native, _ = _gtx_translate(client, native_text, target_lang)
                    if tr_native:
                        ms = round((time.perf_counter() - t0) * 1000.0, 2)
                        return TranslationResult(
                            tr_native, "google-inputtools+gtx", None, ms
                        )

            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            if tr_auto:
                return TranslationResult(tr_auto, "google-gtx", None, ms)
            return TranslationResult(
                None,
                "google-gtx",
                "English translation could not be fetched right now. Showing original input.",
                ms,
            )
    except Exception:
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return TranslationResult(
            english_translation=None,
            translation_provider=None,
            translation_error="English translation could not be fetched right now. Showing original input.",
            latency_ms=ms,
        )
