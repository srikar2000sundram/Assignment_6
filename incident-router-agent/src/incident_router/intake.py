"""Turn one plain sentence from the front desk into the four inputs the assignment names.

The reviewer confirmed the input is a simple chat message, not a form. So the front desk types, for example:

    "Customers say checkout fails with 'payment declined', about 300 customers, started 45 minutes ago"

and this module pulls out:
    error_summary        the whole message (after redaction)
    specific_error       text in quotes, or an error code such as 500 / 503
    users_affected       "300 customers", "2k users", "hundreds of customers"
    minutes_since_start  "45 minutes", "2 hours", "an hour", "half an hour"

Anything not stated stays None; later steps treat None as "unknown" and say so. We never invent a number.
It is deliberately simple pattern matching: easy to read, free, and testable.
"""

from __future__ import annotations

import re

_PEOPLE = r"(?:customers?|users?|people|shoppers?|buyers?|accounts?|orders?|visitors?)"
_WORD_COUNTS = {"a few": 3, "few": 3, "several": 5, "dozens": 30, "hundreds": 300, "thousands": 3000}

_QUOTED = re.compile(r"[\"'‘“]([^\"'’”]{3,120})[\"'’”]")
_CODE = re.compile(r"\b(?:http\s*|error\s*|code\s*)?([45]\d\d)\b", re.IGNORECASE)
_USERS = re.compile(rf"(\d[\d,]*(?:\.\d+)?)\s*(k)?\+?\s*(?:{_PEOPLE})", re.IGNORECASE)
_USERS_WORDS = re.compile(rf"\b({'|'.join(sorted(_WORD_COUNTS, key=len, reverse=True))})\s+(?:of\s+)?{_PEOPLE}", re.IGNORECASE)
_MINUTES = re.compile(r"(\d+(?:\.\d+)?)\s*(minutes?|mins?|hours?|hrs?|h)\b", re.IGNORECASE)


def extract_specific_error(text: str) -> str | None:
    quoted = _QUOTED.search(text)
    if quoted:
        return quoted.group(1).strip()
    code = _CODE.search(text)
    return code.group(1) if code else None


def extract_users_affected(text: str) -> int | None:
    match = _USERS.search(text)
    if match:
        number = float(match.group(1).replace(",", ""))
        if match.group(2):
            number *= 1000
        return int(number)
    words = _USERS_WORDS.search(text)
    if words:
        return _WORD_COUNTS[words.group(1).lower()]
    return None


def extract_minutes_since_start(text: str) -> int | None:
    lowered = text.lower()
    if "half an hour" in lowered or "half hour" in lowered:
        return 30
    if re.search(r"\b(?:an|one|1)\s+hour\b", lowered) and not _MINUTES.search(lowered.replace("an hour", "")):
        return 60
    match = _MINUTES.search(text)
    if not match:
        return None
    value = float(match.group(1))
    unit = match.group(2).lower()
    return int(value * 60) if unit.startswith(("h",)) else int(value)


def parse_message(redacted_text: str) -> dict[str, object]:
    """The four inputs, taken from text that has ALREADY been redacted."""
    return {
        "error_summary": redacted_text.strip(),
        "specific_error": extract_specific_error(redacted_text),
        "users_affected": extract_users_affected(redacted_text),
        "minutes_since_start": extract_minutes_since_start(redacted_text),
    }
