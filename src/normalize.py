"""Unicode-safe text normalization and spoken/script digit span extraction."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import re
import unicodedata
from typing import Any

import yaml

_REPO_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_LEXICON_PATH = _REPO_ROOT / "config" / "lexicon.yaml"

# Ambiguous single-letter or English/Hindi/Telugu function words that should only
# be treated as digits when they appear inside a multi-digit sequence or after a
# multiplier (e.g. "double o", "four o five", "do teen char").
_AMBIGUOUS_SINGLE_DIGIT_WORDS = frozenset({"o", "do", "no"})

_TOKEN_RE = re.compile(r"[^\s,;:.!?()\[\]{}\"'/|\\-]+")
_ASCII_DIGIT_SPAN_RE = re.compile(r"[0-9]+")


@dataclass
class DigitSpan:
    value: str
    start: int
    end: int
    raw: str
    from_words: bool


@dataclass
class NormalizedText:
    raw_text: str
    normalized_text: str
    digit_spans: list[DigitSpan]


@lru_cache(maxsize=4)
def _load_number_lexicon(
    lexicon_path: Path = _DEFAULT_LEXICON_PATH,
) -> tuple[dict[str, str], dict[str, int], dict[str, str]]:
    with lexicon_path.open("r", encoding="utf-8") as fh:
        data: dict[str, Any] = yaml.safe_load(fh) or {}

    nw = data.get("number_words", {})
    word_to_digit: dict[str, str] = {}
    for digit_char, words in (nw.get("digits") or {}).items():
        for w in words:
            key = _normalize_chars_only(unicodedata.normalize("NFC", str(w)))
            word_to_digit[key] = str(digit_char)

    multipliers: dict[str, int] = {}
    for mult_word, count in (nw.get("multipliers") or {}).items():
        key = _normalize_chars_only(unicodedata.normalize("NFC", str(mult_word)))
        multipliers[key] = int(count)

    script_digit_map: dict[str, str] = {}
    for zero_to_nine in (
        nw.get("devanagari_digits", "०१२३४५६७८९"),
        nw.get("telugu_digits", "౦౧౨౩౪౫౬౭౮౯"),
    ):
        for idx, ch in enumerate(str(zero_to_nine)):
            script_digit_map[ch] = str(idx)

    return word_to_digit, multipliers, script_digit_map


def _normalize_chars_only(text: str, script_digit_map: dict[str, str] | None = None) -> str:
    """Lowercase ASCII A-Z and map Indic digits to ASCII 0-9, 1-to-1 length preserving."""
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if 65 <= code <= 90:  # ASCII A-Z
            out.append(chr(code + 32))
        elif script_digit_map and ch in script_digit_map:
            out.append(script_digit_map[ch])
        else:
            out.append(ch)
    return "".join(out)


def _extract_word_digit_spans(
    nfc_text: str,
    normalized_text: str,
    word_to_digit: dict[str, str],
    multipliers: dict[str, int],
) -> list[DigitSpan]:
    tokens = list(_TOKEN_RE.finditer(normalized_text))
    spans: list[DigitSpan] = []

    n = len(tokens)
    i = 0
    while i < n:
        seq_digits: list[str] = []
        seq_tokens: list[re.Match[str]] = []
        has_multiplier = False

        j = i
        while j < n:
            if seq_tokens:
                gap = normalized_text[seq_tokens[-1].end() : tokens[j].start()]
                if not re.fullmatch(r"[\s-]+", gap):
                    break
            tok_text = tokens[j].group(0)
            if tok_text in multipliers and j + 1 < n:
                gap_mult = normalized_text[tokens[j].end() : tokens[j + 1].start()]
                next_text = tokens[j + 1].group(0)
                if re.fullmatch(r"[\s-]+", gap_mult) and next_text in word_to_digit:
                    mult = multipliers[tok_text]
                    seq_digits.append(word_to_digit[next_text] * mult)
                    seq_tokens.append(tokens[j])
                    seq_tokens.append(tokens[j + 1])
                    has_multiplier = True
                    j += 2
                    continue
                break
            elif tok_text in word_to_digit:
                seq_digits.append(word_to_digit[tok_text])
                seq_tokens.append(tokens[j])
                j += 1
            else:
                break

        if seq_tokens:
            # Guard against isolated ambiguous words ("do", "no", "o") in prose.
            if not has_multiplier and all(
                t.group(0) in _AMBIGUOUS_SINGLE_DIGIT_WORDS for t in seq_tokens
            ):
                i = j
                continue

            start = seq_tokens[0].start()
            end = seq_tokens[-1].end()
            spans.append(
                DigitSpan(
                    value="".join(seq_digits),
                    start=start,
                    end=end,
                    raw=nfc_text[start:end],
                    from_words=True,
                )
            )
            i = j
        else:
            i += 1

    return spans


def normalize_text(raw_text: str) -> NormalizedText:
    """Normalize text with NFC, ASCII-only lowercasing, Indic digit mapping, and digit span extraction."""
    nfc_text = unicodedata.normalize("NFC", raw_text)
    word_to_digit, multipliers, script_digit_map = _load_number_lexicon()
    normalized_text = _normalize_chars_only(nfc_text, script_digit_map)

    digit_spans: list[DigitSpan] = []
    for match in _ASCII_DIGIT_SPAN_RE.finditer(normalized_text):
        start, end = match.start(), match.end()
        digit_spans.append(
            DigitSpan(
                value=match.group(0),
                start=start,
                end=end,
                raw=nfc_text[start:end],
                from_words=False,
            )
        )

    digit_spans.extend(
        _extract_word_digit_spans(nfc_text, normalized_text, word_to_digit, multipliers)
    )
    digit_spans.sort(key=lambda sp: (sp.start, sp.end))

    return NormalizedText(
        raw_text=nfc_text,
        normalized_text=normalized_text,
        digit_spans=digit_spans,
    )


def parse_number_words_to_digits(text: str) -> str | None:
    """Extract concatenated digit string preserving leading zeros, or None if none found."""
    norm = normalize_text(text)
    if not norm.digit_spans:
        return None
    return "".join(span.value for span in norm.digit_spans)
