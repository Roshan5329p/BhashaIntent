"""General-purpose Hindi, Telugu, and English translation (independent of intent NLU).

Supports all 6 translation directions:
  hi <-> en, te <-> en, hi <-> te
plus Hinglish, Tenglish, and English code-mixed input.

This module intentionally has ZERO imports from ``src.intent``, ``src.nlu_model``,
``src.slots``, or ``src.policy``.
"""

from __future__ import annotations

import html
import os
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx

from src.transliterate import transliterate_roman_preserving_english

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")

_DEFAULT_WORKER_URL = "https://bhashaintent-translator.dvroshan2007.workers.dev/translate"
_MYMEMORY_URL = "https://api.mymemory.translated.net/get"
_NLLB_MODEL_ID = "facebook/nllb-200-distilled-600M"
_NLLB_CODES = {
    "hi": "hin_Deva",
    "te": "tel_Telu",
    "en": "eng_Latn",
}

_VALID_SOURCES = {"auto", "hi", "te", "en"}
_VALID_TARGETS = {"hi", "te", "en"}

_nllb_cache: dict[str, Any] = {}


@dataclass
class GeneralTranslationResult:
    """Result returned by the general-purpose translator."""

    original_text: str
    translated_text: str | None
    source_lang: str
    detected_source_lang: str | None
    target_lang: str
    provider: str | None
    error: str | None
    latency_ms: float
    preserved_english_words: list[str] | None = None


def detect_language_hint(text: str, source_lang: str = "auto") -> str:
    """Detect script-level language when ``source_lang`` is 'auto'."""
    if source_lang in {"hi", "te", "en"}:
        return source_lang
    has_hi = bool(_DEVANAGARI_RE.search(text))
    has_te = bool(_TELUGU_RE.search(text))
    if has_te and not has_hi:
        return "te"
    if has_hi and not has_te:
        return "hi"
    return "auto"


def _load_nllb() -> tuple[Any, Any, str]:
    """Lazy-load facebook/nllb-200-distilled-600M on CUDA fp16 (or CPU fp32)."""
    if "model" in _nllb_cache:
        return _nllb_cache["tokenizer"], _nllb_cache["model"], _nllb_cache["device"]

    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    model_id = os.getenv("BHASHA_NLLB_MODEL", _NLLB_MODEL_ID).strip()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32

    tokenizer = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForSeq2SeqLM.from_pretrained(model_id, torch_dtype=dtype)
    model.to(device)
    model.eval()

    _nllb_cache["tokenizer"] = tokenizer
    _nllb_cache["model"] = model
    _nllb_cache["device"] = device
    return tokenizer, model, device


def _translate_nllb(text: str, src_lang: str, target_lang: str) -> tuple[str, list[str]]:
    """Run local NLLB-200-distilled-600M with selective Roman transliteration."""
    import torch

    effective_src = src_lang if src_lang in {"hi", "te", "en"} else "en"
    preserved: list[str] = []
    model_input = text

    if effective_src in {"hi", "te"} and not (
        _DEVANAGARI_RE.search(text) or _TELUGU_RE.search(text)
    ):
        xlit_text, preserved, _ = transliterate_roman_preserving_english(
            text, effective_src, use_remote_fallback=True
        )
        if xlit_text:
            model_input = xlit_text

    tokenizer, model, device = _load_nllb()
    tokenizer.src_lang = _NLLB_CODES[effective_src]
    encoded = tokenizer(
        model_input,
        return_tensors="pt",
        truncation=True,
        max_length=256,
    ).to(device)
    forced_bos_id = tokenizer.convert_tokens_to_ids(_NLLB_CODES[target_lang])

    with torch.no_grad():
        generated = model.generate(
            **encoded,
            forced_bos_token_id=forced_bos_id,
            max_new_tokens=200,
            num_beams=4,
        )
    out = tokenizer.batch_decode(generated, skip_special_tokens=True)[0].strip()
    return out, preserved


def _translate_worker(
    client: httpx.Client,
    text: str,
    source_lang: str,
    target_lang: str,
    worker_url: str,
) -> tuple[str, str | None, str]:
    resp = client.post(
        worker_url,
        json={
            "text": text,
            "source_lang": source_lang,
            "target_lang": target_lang,
        },
    )
    resp.raise_for_status()
    data = resp.json()
    translated = str(
        data.get("translated_text") or data.get("english_translation") or ""
    ).strip()
    if not translated:
        raise RuntimeError("Worker returned empty translation.")
    det = data.get("source_lang")
    prov = str(data.get("provider") or "cf-workers-ai")
    return translated, (str(det) if det else None), prov


def _translate_mymemory(
    client: httpx.Client,
    text: str,
    src_lang: str,
    target_lang: str,
) -> str:
    pair_src = src_lang if src_lang in {"hi", "te", "en"} else "en"
    if pair_src == target_lang:
        return text
    resp = client.get(
        _MYMEMORY_URL,
        params={"q": text[:450], "langpair": f"{pair_src}|{target_lang}"},
    )
    resp.raise_for_status()
    data = resp.json()
    if data.get("responseStatus") != 200:
        raise RuntimeError(f"MyMemory HTTP {data.get('responseStatus')}")

    out = ""
    for entry in data.get("matches") or []:
        if str(entry.get("created-by", "")).strip() == "MT!" and entry.get("translation"):
            out = html.unescape(str(entry["translation"])).strip()
            break
    if not out and (data.get("responseData") or {}).get("translatedText"):
        out = html.unescape(str(data["responseData"]["translatedText"])).strip()
    if not out or "MYMEMORY WARNING" in out.upper():
        raise RuntimeError("MyMemory empty or quota warning")
    return out


def translate_general(
    text: str,
    source_lang: str = "auto",
    target_lang: str = "en",
    backend: str | None = None,
    timeout_s: float = 15.0,
) -> GeneralTranslationResult:
    """Translate arbitrary everyday text between Hindi, Telugu, and English."""
    t0 = time.perf_counter()
    clean = (text or "").strip()
    src = source_lang.lower().strip() if source_lang else "auto"
    tgt = target_lang.lower().strip() if target_lang else "en"
    if src not in _VALID_SOURCES:
        src = "auto"
    if tgt not in _VALID_TARGETS:
        tgt = "en"

    if not clean:
        return GeneralTranslationResult(
            original_text=clean,
            translated_text=None,
            source_lang=src,
            detected_source_lang=None,
            target_lang=tgt,
            provider=None,
            error="Please enter text or record audio to translate.",
            latency_ms=0.0,
        )

    detected = detect_language_hint(clean, src)

    # Passthrough when source script clearly matches the requested target language
    if src == tgt and (
        (tgt == "hi" and _DEVANAGARI_RE.search(clean))
        or (tgt == "te" and _TELUGU_RE.search(clean))
        or (tgt == "en" and not (_DEVANAGARI_RE.search(clean) or _TELUGU_RE.search(clean)))
    ):
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return GeneralTranslationResult(
            original_text=clean,
            translated_text=clean,
            source_lang=src,
            detected_source_lang=tgt,
            target_lang=tgt,
            provider="passthrough",
            error=None,
            latency_ms=ms,
        )

    chosen = (backend or os.getenv("BHASHA_GENERAL_MT_BACKEND", "auto")).strip().lower()
    worker_url = os.getenv("BHASHA_TRANSLATE_WORKER_URL", _DEFAULT_WORKER_URL).strip()

    if chosen == "nllb":
        try:
            out, preserved = _translate_nllb(clean, detected, tgt)
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return GeneralTranslationResult(
                original_text=clean,
                translated_text=out,
                source_lang=src,
                detected_source_lang=detected,
                target_lang=tgt,
                provider="nllb-200-distilled-600M",
                error=None,
                latency_ms=ms,
                preserved_english_words=preserved or None,
            )
        except Exception as exc:
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return GeneralTranslationResult(
                original_text=clean,
                translated_text=None,
                source_lang=src,
                detected_source_lang=detected,
                target_lang=tgt,
                provider="nllb-200-distilled-600M",
                error=f"Local NLLB translation failed: {exc}",
                latency_ms=ms,
            )

    with httpx.Client(timeout=timeout_s) as client:
        if chosen in {"auto", "workers-ai"} and worker_url:
            try:
                out, det_srv, prov = _translate_worker(client, clean, src, tgt, worker_url)
                ms = round((time.perf_counter() - t0) * 1000.0, 2)
                return GeneralTranslationResult(
                    original_text=clean,
                    translated_text=out,
                    source_lang=src,
                    detected_source_lang=det_srv or detected,
                    target_lang=tgt,
                    provider=prov,
                    error=None,
                    latency_ms=ms,
                )
            except Exception:
                if chosen == "workers-ai":
                    ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    return GeneralTranslationResult(
                        original_text=clean,
                        translated_text=None,
                        source_lang=src,
                        detected_source_lang=detected,
                        target_lang=tgt,
                        provider="cf-workers-ai",
                        error="Translation service is temporarily unavailable. Please retry.",
                        latency_ms=ms,
                    )

        if chosen in {"auto", "mymemory"} and detected in {"hi", "te", "en"}:
            try:
                out = _translate_mymemory(client, clean, detected, tgt)
                ms = round((time.perf_counter() - t0) * 1000.0, 2)
                return GeneralTranslationResult(
                    original_text=clean,
                    translated_text=out,
                    source_lang=src,
                    detected_source_lang=detected,
                    target_lang=tgt,
                    provider="mymemory-mt",
                    error=None,
                    latency_ms=ms,
                )
            except Exception:
                pass

    ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return GeneralTranslationResult(
        original_text=clean,
        translated_text=None,
        source_lang=src,
        detected_source_lang=detected,
        target_lang=tgt,
        provider=None,
        error="Translation is temporarily unavailable. Please retry.",
        latency_ms=ms,
    )
