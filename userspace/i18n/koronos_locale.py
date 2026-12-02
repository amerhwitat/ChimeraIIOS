"""Shared, dependency-free locale policy for Koronos-family userlands.

This module resolves locale metadata only. UTF-8 decoding, Unicode BiDi ordering,
Arabic shaping, font fallback and keyboard input remain responsibilities of the
text stack/compositor; this module deliberately does not fake those features.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

RTL_LANGUAGES = frozenset({"ar", "he", "fa", "ur", "ps", "sd", "ug", "yi"})
RTL_SCRIPTS = frozenset({"Arab", "Hebr", "Thaa", "Nkoo", "Adlm", "Syrc"})
SCRIPT_BY_LANGUAGE = {
    "ar": "Arab", "fa": "Arab", "ur": "Arab", "ps": "Arab",
    "he": "Hebr", "yi": "Hebr", "dv": "Thaa",
}

@dataclass(frozen=True)
class LocaleProfile:
    tag: str
    language: str
    script: str
    region: str
    direction: str

    @property
    def is_rtl(self) -> bool:
        return self.direction == "rtl"


def resolve_locale(tag: str | None, direction: str | None = None) -> LocaleProfile:
    """Resolve a BCP-47-like tag, accepting common underscore separators."""
    raw = (tag or "en-US").strip().replace("_", "-")
    parts = [part for part in raw.split("-") if part]
    if not parts or not parts[0].isalpha() or len(parts[0]) not in (2, 3):
        parts = ["en", "US"]
    language = parts[0].lower()
    script = ""
    region = ""
    for part in parts[1:]:
        if len(part) == 4 and part.isalpha() and not script:
            script = part.title()
        elif (len(part) == 2 and part.isalpha()) or (len(part) == 3 and part.isdigit()):
            if not region:
                region = part.upper()
    script = script or SCRIPT_BY_LANGUAGE.get(language, "Latn")
    inferred = "rtl" if language in RTL_LANGUAGES or script in RTL_SCRIPTS else "ltr"
    chosen = (direction or inferred).lower()
    if chosen not in {"ltr", "rtl", "auto"}:
        raise ValueError("direction must be 'ltr', 'rtl', or 'auto'")
    return LocaleProfile(
        tag="-".join([language, *([script] if script else []), *([region] if region else [])]),
        language=language, script=script, region=region, direction=chosen,
    )


def load_utf8_json(path: str | Path) -> dict[str, Any]:
    """Load a UTF-8 JSON object; reject invalid encoding and non-object roots."""
    payload = Path(path).read_bytes()
    value = json.loads(payload.decode("utf-8", errors="strict"))
    if not isinstance(value, dict):
        raise ValueError("localization catalog root must be a JSON object")
    return value
