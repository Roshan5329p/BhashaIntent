"""Real-time multilingual English translation for BhashaIntent.

Translation is intentionally decoupled from intent classification and slot extraction:
it never mutates the transcript passed to the NLU pipeline, never uses keyword
replacement, never returns canned translations, and never uses intent templates.

Provider hierarchy in ``auto`` mode (see reports/translation_eval.md):
  1. Optional configured providers via env vars:
       * ``GEMINI_API_KEY`` (with optional ``BHASHA_GEMINI_MODEL``)
       * ``LIBRETRANSLATE_URL`` (with optional ``LIBRETRANSLATE_API_KEY``)
  2. Default primary zero-key provider: Cloudflare Workers AI
       (``@cf/meta/llama-3.3-70b-instruct-fp8-fast`` via
       ``workers/translator/worker.js``) — zero Render RAM overhead and no
       shared-IP anonymous MT rate limiting. Override via
       ``BHASHA_TRANSLATE_WORKER_URL`` (empty string disables).
  3. Secondary zero-key fallback: MyMemory Neural MT (preferring the pure
       neural ``created-by == "MT!"`` match over crowdsourced TM entries).
  4. Final zero-key fallback: Google GTX with clause-level Input Tools
       transliteration that preserves IDs, numbers, and commas verbatim.
  - Disable explicitly with ``BHASHA_TRANSLATE_PROVIDER=off``.
"""

from __future__ import annotations

import html
import os
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")
# Standalone alphanumeric IDs/numbers and punctuation separators so clauses & IDs never merge or drop.
_ID_OR_NUMBER_RE = re.compile(r"\b(?:[A-Za-z]+-\d+|\d+)\b")
_CLAUSE_SEP_RE = re.compile(r"([,;:.!?।]+)")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।])\s+")

_DEFAULT_WORKER_URL = "https://bhashaintent-translator.dvroshan2007.workers.dev/translate"

_MYMEMORY_URL = "https://api.mymemory.translated.net/get"
_MYMEMORY_MAX_CHUNK_CHARS = 450

_GTX_URL = "https://translate.googleapis.com/translate_a/single"
_INPUTTOOLS_URL = "https://inputtools.google.com/request"

_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
_DEFAULT_GEMINI_MODEL = "gemini-2.5-flash-lite"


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


def _resolve_source_lang(text: str, language_pair: str) -> str:
    """Select 'hi' or 'te' based on script first, then the active language pair."""
    native = _detect_native_script(text)
    if native in {"hi", "te"}:
        return native
    return "hi" if language_pair == "hi-en" else "te"


def _chunk_text(text: str, max_chars: int = _MYMEMORY_MAX_CHUNK_CHARS) -> list[str]:
    """Split long text on sentence boundaries so each query stays under provider limits."""
    if len(text) <= max_chars:
        return [text]
    parts = _SENTENCE_SPLIT_RE.split(text)
    chunks: list[str] = []
    current = ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if len(current) + len(part) + 1 <= max_chars:
            current = f"{current} {part}".strip()
        else:
            if current:
                chunks.append(current)
            if len(part) <= max_chars:
                current = part
            else:
                words = part.split()
                buf = ""
                for w in words:
                    if len(buf) + len(w) + 1 <= max_chars:
                        buf = f"{buf} {w}".strip()
                    else:
                        if buf:
                            chunks.append(buf)
                        buf = w
                current = buf
    if current:
        chunks.append(current)
    return chunks or [text[:max_chars]]


def _worker_translate(
    client: httpx.Client,
    text: str,
    language_pair: str,
    worker_url: str,
) -> tuple[str | None, str]:
    """Translate via the Cloudflare Workers AI endpoint."""
    resp = client.post(
        worker_url,
        json={"text": text, "language_pair": language_pair},
    )
    resp.raise_for_status()
    data = resp.json()
    if not isinstance(data, dict):
        raise RuntimeError("Invalid Workers AI translator response payload.")
    out = str(data.get("english_translation") or "").strip()
    prov = str(data.get("provider") or "cf-workers-ai").strip()
    if not out:
        raise RuntimeError("Workers AI translator returned empty text.")
    return out, prov


def _extract_mymemory_text(data: dict[str, Any]) -> str | None:
    """Prefer the pure neural MT match ('created-by' == 'MT!') over crowdsourced TM."""
    matches = data.get("matches")
    if isinstance(matches, list):
        for entry in matches:
            if (
                isinstance(entry, dict)
                and str(entry.get("created-by", "")).strip() == "MT!"
                and entry.get("translation")
            ):
                return html.unescape(str(entry["translatedText" if False else "translation"])).strip()

    resp_data = data.get("responseData")
    if isinstance(resp_data, dict) and resp_data.get("translatedText"):
        return html.unescape(str(resp_data["translatedText"])).strip()
    return None


def _mymemory_translate(
    client: httpx.Client,
    text: str,
    language_pair: str,
) -> str:
    """Translate text via MyMemory Neural MT with strict status & quota validation."""
    src_lang = _resolve_source_lang(text, language_pair)
    email = (os.getenv("BHASHA_MYMEMORY_EMAIL") or "").strip()
    api_key = (os.getenv("BHASHA_MYMEMORY_KEY") or "").strip()

    translated_chunks: list[str] = []
    for chunk in _chunk_text(text, _MYMEMORY_MAX_CHUNK_CHARS):
        params: dict[str, Any] = {
            "q": chunk,
            "langpair": f"{src_lang}|en",
        }
        if email:
            params["de"] = email
        if api_key:
            params["key"] = api_key

        resp = client.get(_MYMEMORY_URL, params=params)
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, dict):
            raise RuntimeError("Invalid MyMemory response payload.")

        resp_status = data.get("responseStatus")
        if resp_status != 200:
            raise RuntimeError(f"MyMemory returned status {resp_status}.")

        out = _extract_mymemory_text(data)
        if not out:
            raise RuntimeError("MyMemory returned an empty translation.")
        if "MYMEMORY WARNING" in out.upper():
            raise RuntimeError("MyMemory quota warning received.")
        translated_chunks.append(out)

    return " ".join(translated_chunks).strip()


def _gtx_single(client: httpx.Client, q: str, sl: str) -> tuple[str | None, str | None]:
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


def _transliterate_clause_preserving_ids(
    client: httpx.Client, text: str, target_lang: str
) -> str:
    """Transliterate Roman text using clause-level space context while preserving IDs and punctuation.

    Splits on commas/punctuation as well as IDs/numbers so Google Input Tools
    (which splits comma-separated inputs into multiple segments) never drops clauses.
    """
    itc = f"{target_lang}-t-i0-und"
    segments: list[str] = []
    pos = 0
    for match in _ID_OR_NUMBER_RE.finditer(text):
        before = text[pos : match.start()]
        if before:
            segments.append(_transliterate_clauses(client, before, itc))
        segments.append(match.group(0))
        pos = match.end()
    tail = text[pos:]
    if tail:
        segments.append(_transliterate_clauses(client, tail, itc))
    return "".join(segments)


def _transliterate_clauses(client: httpx.Client, text: str, itc: str) -> str:
    """Split around commas/punctuation before calling Input Tools per clause."""
    parts = _CLAUSE_SEP_RE.split(text)
    out: list[str] = []
    for idx, part in enumerate(parts):
        if not part:
            continue
        if idx % 2 == 1:
            # Separator token (comma, semicolon, period, etc.)
            out.append(part)
        else:
            out.append(_transliterate_phrase(client, part, itc))
    return "".join(out)


def _transliterate_phrase(client: httpx.Client, phrase: str, itc: str) -> str:
    """Transliterate a single comma-free Roman clause via Input Tools."""
    if not re.search(r"[A-Za-z]", phrase):
        return phrase
    lead = phrase[: len(phrase) - len(phrase.lstrip())]
    trail = phrase[len(phrase.rstrip()) :]
    core = phrase.strip()
    if not core:
        return phrase

    resp = client.get(
        _INPUTTOOLS_URL,
        params={"text": core, "itc": itc, "num": 1},
    )
    resp.raise_for_status()
    data = resp.json()
    if (
        isinstance(data, list)
        and len(data) >= 2
        and data[0] == "SUCCESS"
        and isinstance(data[1], list)
        and data[1]
    ):
        parts_out: list[str] = []
        for entry in data[1]:
            if (
                isinstance(entry, list)
                and len(entry) >= 2
                and isinstance(entry[1], list)
                and entry[1]
            ):
                parts_out.append(str(entry[1][0]).strip())
            elif isinstance(entry, list) and entry:
                parts_out.append(str(entry[0]).strip())
        if parts_out:
            return f"{lead}{' '.join(p for p in parts_out if p)}{trail}"
    return phrase


def _gtx_translate_with_context(
    client: httpx.Client, text: str, language_pair: str
) -> tuple[str | None, str]:
    """Translate via Google GTX with clause-level Input Tools transliteration for Romanized text."""
    native_lang = _detect_native_script(text)
    if native_lang:
        tr, _ = _gtx_single(client, text, native_lang)
        return tr, "google-gtx"

    tr_auto, det_lang = _gtx_single(client, text, "auto")
    same_as_input = bool(tr_auto and tr_auto.strip().lower() == text.lower())
    if det_lang == "en" and same_as_input:
        return text, "passthrough-en"

    if det_lang in {"hi", "te"} or same_as_input or not tr_auto:
        target_lang = (
            det_lang
            if det_lang in {"hi", "te"}
            else ("hi" if language_pair == "hi-en" else "te")
        )
        native_text = _transliterate_clause_preserving_ids(client, text, target_lang)
        if native_text and native_text.strip() != text:
            tr_native, _ = _gtx_single(client, native_text, target_lang)
            if tr_native:
                return tr_native, "google-inputtools+gtx"

    return tr_auto, "google-gtx"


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


def _gemini_translate(client: httpx.Client, text: str, api_key: str) -> str | None:
    model = (os.getenv("BHASHA_GEMINI_MODEL") or _DEFAULT_GEMINI_MODEL).strip()
    url = f"{_GEMINI_BASE_URL}/{model}:generateContent"
    prompt = (
        "Translate the following Hindi, Telugu, Hinglish, Tenglish, or mixed-language "
        "user request into a single natural English sentence. Preserve negation, speaker "
        "perspective (e.g., 'tell me' vs 'tell them'), dates, proper names, and exact "
        "account/reference IDs including leading zeros (e.g., 004521, APP-0042). "
        "Return ONLY the English translation with no commentary.\n\n"
        f"Input: {text}"
    )
    resp = client.post(
        url,
        params={"key": api_key},
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.0},
        },
    )
    resp.raise_for_status()
    data = resp.json()
    candidates = data.get("candidates") or []
    if candidates:
        parts = (candidates[0].get("content") or {}).get("parts") or []
        if parts and parts[0].get("text"):
            return str(parts[0]["text"]).strip()
    return None


def translate_to_english(
    text: str,
    language_pair: str = "hi-en",
    timeout_s: float = 12.0,
) -> TranslationResult:
    """Translate arbitrary Hindi, Telugu, Hinglish, Tenglish, or mixed-script text to English.

    Respects:
      - ``BHASHA_TRANSLATE_PROVIDER``: ``"auto"`` (default), ``"workers-ai"``,
        ``"mymemory"``, ``"gemini"``, ``"libretranslate"``, ``"gtx"``, or ``"off"``.
      - ``BHASHA_TRANSLATE_WORKER_URL``: Cloudflare Workers AI endpoint URL.
      - ``GEMINI_API_KEY`` / ``BHASHA_GEMINI_MODEL`` for optional Gemini translation.
      - ``LIBRETRANSLATE_URL`` / ``LIBRETRANSLATE_API_KEY`` for self-hosted LibreTranslate.
      - ``BHASHA_MYMEMORY_EMAIL`` / ``BHASHA_MYMEMORY_KEY`` for higher MyMemory quota.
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

    gemini_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    libre_url = (os.getenv("LIBRETRANSLATE_URL") or "").strip()
    libre_key = (os.getenv("LIBRETRANSLATE_API_KEY") or "").strip() or None
    worker_url = os.getenv("BHASHA_TRANSLATE_WORKER_URL", _DEFAULT_WORKER_URL).strip()

    with httpx.Client(timeout=timeout_s) as client:
        # 1. Explicit or auto-configured Gemini provider
        if provider == "gemini" or (provider == "auto" and gemini_key):
            try:
                if not gemini_key:
                    raise ValueError("GEMINI_API_KEY is not configured.")
                tr = _gemini_translate(client, clean, gemini_key)
                if tr:
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    return TranslationResult(tr, "gemini", None, ms)
                raise RuntimeError("Gemini returned empty text.")
            except Exception:
                if provider == "gemini":
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    return TranslationResult(
                        None,
                        "gemini",
                        "English translation is temporarily unavailable. Showing original input.",
                        ms,
                    )

        # 2. Explicit or auto-configured LibreTranslate provider
        if provider == "libretranslate" or (provider == "auto" and libre_url):
            try:
                if not libre_url:
                    raise ValueError("LIBRETRANSLATE_URL is not configured.")
                tr = _libretranslate(client, clean, libre_url, libre_key)
                if tr:
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    return TranslationResult(tr, "libretranslate", None, ms)
                raise RuntimeError("LibreTranslate returned empty text.")
            except Exception:
                if provider == "libretranslate":
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    return TranslationResult(
                        None,
                        "libretranslate",
                        "English translation is temporarily unavailable. Showing original input.",
                        ms,
                    )

        # 3. Primary zero-key provider: Cloudflare Workers AI (Llama 3.3 70B FP8)
        if provider in {"auto", "workers-ai"} and worker_url:
            try:
                tr, used_prov = _worker_translate(client, clean, language_pair, worker_url)
                if tr:
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    return TranslationResult(tr, used_prov, None, ms)
                raise RuntimeError("Workers AI returned empty text.")
            except Exception:
                if provider == "workers-ai":
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    return TranslationResult(
                        None,
                        "cf-workers-ai",
                        "English translation is temporarily unavailable. Showing original input.",
                        ms,
                    )

        # 4. Secondary zero-key fallback: MyMemory Neural MT (MT! match preferred over TM)
        if provider in {"auto", "mymemory"}:
            try:
                tr = _mymemory_translate(client, clean, language_pair)
                if tr:
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    return TranslationResult(tr, "mymemory-mt", None, ms)
                raise RuntimeError("MyMemory returned empty text.")
            except Exception:
                if provider == "mymemory":
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    return TranslationResult(
                        None,
                        "mymemory-mt",
                        "English translation is temporarily unavailable. Showing original input.",
                        ms,
                    )

        # 5. Final zero-key fallback: Google GTX with comma-safe clause Input Tools
        if provider in {"auto", "gtx"}:
            try:
                tr, used_provider = _gtx_translate_with_context(
                    client, clean, language_pair
                )
                if tr:
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    return TranslationResult(tr, used_provider, None, ms)
                raise RuntimeError("GTX returned empty text.")
            except Exception:
                pass

    ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return TranslationResult(
        english_translation=None,
        translation_provider=None,
        translation_error="English translation is temporarily unavailable. Showing original input.",
        latency_ms=ms,
    )
