"""Helpers for Dutch ↔ Italian vocabulary translation."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Conjugated / clearly-Italian endings. Used when nl→it leaves the word
# unchanged and we need a second signal that the input was Italian.
_ITALIAN_FORM_RE = re.compile(
    r"(?i)(?:"
    r"are|ere|ire|"
    r"arsi|ersi|irsi|"
    r"iamo|ate|ete|"
    r"ano|ono|"
    r"avo|ivo|"
    r"ato|uto|ito|"
    r"zione|mente|"
    r"[àèéìòù]"
    r")$"
)


@dataclass(frozen=True)
class TranslatedPair:
    dutch: str
    italian: str
    input_was_italian: bool = False


def _norm(text: str) -> str:
    return " ".join((text or "").strip().split()).casefold()


def _translate(text: str, source: str, target: str) -> str:
    from deep_translator import GoogleTranslator

    result = GoogleTranslator(source=source, target=target).translate(text)
    return (result or "").strip()


def _looks_italian(word: str) -> bool:
    return bool(word.strip() and _ITALIAN_FORM_RE.search(word.strip()))


def resolve_vocabulary_pair(user_word: str) -> TranslatedPair:
    """Resolve a user-entered word into a Dutch/Italian vocabulary pair.

    The word-adder asks for Dutch, but users sometimes paste Italian.
    Google's nl→it path often echoes Italian input unchanged, which used to
    be saved as identical dutch/italian pairs (e.g. Spostano → Spostano).

    Strategy:
    1. Prefer nl→it (UI expects Dutch input).
    2. If that changes the word, treat input as Dutch.
    3. If unchanged, try it→nl. Treat input as Italian only when the reverse
       translation differs AND one of:
         - reverse translation is a multi-word Dutch phrase, or
         - word looks morphologically Italian, or
         - round-trip nl→it(it→nl(word)) returns the original word
           (e.g. casa ↔ huis), which avoids breaking true cognates like
           programma/film where Google's reverse gloss is noisy.
    4. Otherwise keep as a cognate / loanword.
    """
    word = " ".join((user_word or "").strip().split())
    if not word:
        raise ValueError("Word is required")

    italian = _translate(word, "nl", "it")
    if not italian:
        raise ValueError("Translation failed")

    if _norm(italian) != _norm(word):
        return TranslatedPair(dutch=word, italian=italian, input_was_italian=False)

    dutch_from_italian = _translate(word, "it", "nl")
    if dutch_from_italian and _norm(dutch_from_italian) != _norm(word):
        reverse_is_phrase = " " in dutch_from_italian.strip()
        round_trip = _translate(dutch_from_italian, "nl", "it")
        round_trip_ok = bool(round_trip) and _norm(round_trip) == _norm(word)
        if reverse_is_phrase or _looks_italian(word) or round_trip_ok:
            return TranslatedPair(
                dutch=dutch_from_italian,
                italian=word,
                input_was_italian=True,
            )

    return TranslatedPair(dutch=word, italian=italian or word, input_was_italian=False)
