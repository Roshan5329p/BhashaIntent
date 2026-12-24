"""Selective Roman-to-Indic transliteration preserving English words, IDs, and numbers.

Uses AI4Bharat IndicXlit (``ai4bharat-transliteration``) when installed locally,
otherwise falls back to Google Input Tools (``hi-t-i0-und`` / ``te-t-i0-und``).
English words inside Hinglish / Tenglish sentences (e.g., laptop, meeting, office,
project, train, discount, pizza) stay untouched in Latin script.
"""

from __future__ import annotations

import re
from typing import Any

import httpx

_INPUTTOOLS_URL = "https://inputtools.google.com/request"
_TOKEN_RE = re.compile(r"[A-Za-z]+-\d+|\d+|[A-Za-z]+|[^A-Za-z0-9]+")

# Curated everyday English vocabulary preserved in code-mixed Hinglish / Tenglish sentences.
_ENGLISH_PRESERVE = frozenset(
    {
        # Pronouns / function words / auxiliaries
        "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
        "am", "do", "does", "did", "done", "have", "has", "had", "will", "would",
        "can", "could", "should", "must", "may", "might", "not", "no", "yes",
        "and", "or", "but", "if", "so", "for", "with", "from", "to", "in", "on",
        "at", "by", "of", "about", "just", "only", "very", "also", "please",
        "sorry", "thanks", "thank", "you", "your", "me", "my", "we", "our",
        "they", "their", "he", "his", "she", "her", "it", "this", "that",
        "what", "when", "where", "why", "who", "how", "all", "some", "any",
        "more", "much", "many", "new", "old", "good", "bad", "big", "small",
        "ok", "okay", "hi", "hello", "bye", "hey", "bro", "sister", "brother",
        "mom", "dad", "friend", "friends", "family", "home", "house", "room",
        "time", "today", "tomorrow", "yesterday", "morning", "evening", "night",
        "week", "month", "year", "day", "days", "hour", "hours", "minute", "minutes",
        # Education
        "school", "college", "university", "class", "classes", "exam", "exams",
        "test", "notes", "assignment", "homework", "project", "semester", "result",
        "results", "marks", "grade", "teacher", "professor", "sir", "madam",
        "student", "library", "book", "books", "pen", "laptop", "online", "course",
        "lecture", "lab", "fee", "fees", "admission", "scholarship", "syllabus",
        "attendance", "certificate", "degree", "study", "revision", "chapter",
        # Travel
        "bus", "train", "metro", "flight", "ticket", "tickets", "cab", "uber", "ola",
        "auto", "bike", "car", "station", "airport", "stop", "route", "traffic",
        "signal", "delay", "delayed", "cancel", "cancelled", "booking", "seat",
        "platform", "bag", "luggage", "passport", "visa", "hotel", "map", "location",
        "address", "road", "bridge", "parking", "petrol", "diesel", "fare", "trip",
        # Shopping
        "shop", "store", "mall", "market", "order", "delivery", "refund", "return",
        "exchange", "price", "cost", "discount", "offer", "sale", "cash", "card",
        "upi", "online", "payment", "receipt", "bill", "size", "color", "colour",
        "brand", "quality", "stock", "available", "cart", "checkout", "coupon",
        "warranty", "repair", "phone", "charger", "shoes", "shirt", "dress", "jeans",
        # Food
        "food", "breakfast", "lunch", "dinner", "snack", "snacks", "tea", "coffee",
        "water", "juice", "milk", "rice", "biryani", "dosa", "idli", "pizza", "burger",
        "sandwich", "soup", "salad", "cake", "restaurant", "cafe", "menu", "table",
        "spicy", "sweet", "fresh", "hot", "cold", "salt", "sugar", "oil", "veg",
        "nonveg", "chicken", "paneer", "kitchen", "parcel", "takeaway",
        # Work & tech
        "work", "job", "office", "company", "team", "manager", "boss", "client",
        "meeting", "call", "email", "mail", "message", "zoom", "slack", "report",
        "presentation", "deadline", "salary", "leave", "holiday", "shift", "target",
        "interview", "resume", "update", "issue", "bug", "error", "freeze", "crash",
        "server", "network", "wifi", "internet", "password", "login", "account",
        "status", "submit", "upload", "download", "file", "pdf", "app", "website",
        "link", "screenshot", "backup", "system", "software", "screen", "battery",
        # Casual / health / services
        "movie", "music", "song", "game", "match", "cricket", "party", "plan",
        "weekend", "doctor", "hospital", "clinic", "medicine", "tablet", "checkup",
        "appointment", "complaint", "register", "balance", "consumer", "service",
        "application", "electricity", "gas", "number", "check", "pay", "amount",
        "timing", "open", "close", "ready", "wait", "waiting", "late", "early",
        "fast", "slow", "help", "problem", "fine", "nice", "great", "awesome",
        "busy", "free", "tired", "happy", "sad", "angry", "bored", "excited",
        "send", "share", "bring", "take", "buy", "sell", "book", "start", "stop",
        "watch", "play", "meet", "visit", "stay", "come", "going", "need", "want",
        "like", "love", "know", "think", "feel", "tell", "ask", "get", "give",
    }
)

_xlit_engines: dict[str, Any] = {}


def _try_indicxlit(word: str, target_lang: str) -> str | None:
    """Use AI4Bharat IndicXlit if ``ai4bharat-transliteration`` is installed."""
    try:
        if target_lang not in _xlit_engines:
            from ai4bharat.transliteration import XlitEngine

            _xlit_engines[target_lang] = XlitEngine(
                target_lang, beam_width=4, rescore=False
            )
        engine = _xlit_engines[target_lang]
        out = engine.translit_word(word, topk=1)
        if isinstance(out, dict) and out.get(target_lang):
            return str(out[target_lang][0]).strip()
    except Exception:
        return None
    return None


def _inputtools_batch(words: list[str], target_lang: str, timeout_s: float = 8.0) -> dict[str, str]:
    """Batch-transliterate Roman words via Google Input Tools."""
    if not words:
        return {}
    itc = f"{target_lang}-t-i0-und"
    mapping: dict[str, str] = {}
    with httpx.Client(timeout=timeout_s) as client:
        for i in range(0, len(words), 25):
            chunk = words[i : i + 25]
            resp = client.get(
                _INPUTTOOLS_URL,
                params={"text": ",".join(chunk), "itc": itc, "num": 1},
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
                        mapping[str(entry[0]).lower()] = str(entry[1][0]).strip()
    return mapping


def _is_preserved_english_or_code(token: str) -> bool:
    if not token.isalpha():
        return True
    # Preserve all-caps acronyms (e.g., UPI, PDF, WiFi, OTP) and curated English words
    if len(token) >= 2 and token.isupper():
        return True
    return token.lower() in _ENGLISH_PRESERVE


def transliterate_roman_preserving_english(
    text: str,
    target_lang: str,
    use_remote_fallback: bool = True,
) -> tuple[str, list[str], str]:
    """Transliterate Romanized Hindi/Telugu tokens while keeping English words and IDs verbatim.

    Returns ``(transliterated_text, preserved_english_words, backend_name)``.
    """
    if target_lang not in {"hi", "te"}:
        return text, [], "none"

    tokens = _TOKEN_RE.findall(text)
    candidates: list[str] = []
    seen: set[str] = set()
    preserved: list[str] = []

    for tok in tokens:
        if re.fullmatch(r"[A-Za-z]+", tok):
            if _is_preserved_english_or_code(tok):
                if tok.lower() not in {p.lower() for p in preserved}:
                    preserved.append(tok)
            else:
                lw = tok.lower()
                if lw not in seen:
                    seen.add(lw)
                    candidates.append(tok)

    if not candidates:
        return text, preserved, "none"

    mapping: dict[str, str] = {}
    backend = "none"

    # Try local AI4Bharat IndicXlit first if installed
    xlit_hits = 0
    for w in candidates:
        res = _try_indicxlit(w, target_lang)
        if res:
            mapping[w.lower()] = res
            xlit_hits += 1
    if xlit_hits > 0:
        backend = "indicxlit"

    missing = [w for w in candidates if w.lower() not in mapping]
    if missing and use_remote_fallback:
        try:
            remote_map = _inputtools_batch(missing, target_lang)
            mapping.update(remote_map)
            backend = "indicxlit+inputtools" if backend == "indicxlit" else "inputtools"
        except Exception:
            pass

    if not mapping:
        return text, preserved, "none"

    rebuilt: list[str] = []
    for tok in tokens:
        if re.fullmatch(r"[A-Za-z]+", tok) and not _is_preserved_english_or_code(tok):
            rebuilt.append(mapping.get(tok.lower(), tok))
        else:
            rebuilt.append(tok)

    return "".join(rebuilt), preserved, backend
