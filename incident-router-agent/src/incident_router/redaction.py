"""Guardrail: hide personal and secret details BEFORE anything reaches the language model.

Front-desk agents paste customer messages straight into the form, so the text can hold e-mail addresses,
phone numbers, card numbers or access keys. This module masks them. It is pure text in, text out
(no network, no model), so it can be tested completely.

The order matters. We mask from the most specific to the least specific so that, for example, a 16 digit
card number is not mistaken for a phone number:

    1. e-mail address        ->  [EMAIL]
    2. token or key          ->  [TOKEN]    (long mix of letters and digits, or a known key prefix)
    3. long number           ->  [NUMBER]   (13 to 19 digits, spaces or dashes allowed: card numbers)
    4. phone number          ->  [PHONE]    (9 to 12 digits, spaces dashes brackets and a leading + allowed)

Trade-off (said openly): a rule based masker can miss unusual formats and can mask a harmless number. We
prefer to over-mask: hiding too much costs a little detail, leaking costs trust.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")

# Known key shapes first (AWS, OpenAI/Stripe style, GitHub, Slack), then any long string that mixes letters and digits.
KNOWN_KEYS = re.compile(r"\b(?:AKIA[0-9A-Z]{12,}|sk-[A-Za-z0-9_\-]{10,}|ghp_[A-Za-z0-9]{20,}|xox[abp]-[A-Za-z0-9\-]{10,})\b")
LONG_MIXED = re.compile(r"\b(?=[A-Za-z0-9_\-]*\d)(?=[A-Za-z0-9_\-]*[A-Za-z])[A-Za-z0-9_\-]{20,}\b")

# A run of digits that may contain single spaces or dashes between digits. We decide by counting the digits.
DIGIT_RUN = re.compile(r"(?<![\w])\+?\(?\d[\d \-().]{6,}\d(?![\w])")


@dataclass(frozen=True)
class RedactionResult:
    text: str
    count: int


def _digit_count(value: str) -> int:
    return sum(ch.isdigit() for ch in value)


def redact(text: str) -> RedactionResult:
    """Return the text with sensitive items replaced by labels, and how many items were replaced."""
    count = 0

    def sub(pattern: re.Pattern[str], label: str, value: str) -> str:
        nonlocal count
        value, n = pattern.subn(label, value)
        count += n
        return value

    text = sub(EMAIL, "[EMAIL]", text)
    text = sub(KNOWN_KEYS, "[TOKEN]", text)
    text = sub(LONG_MIXED, "[TOKEN]", text)

    def digits(match: re.Match[str]) -> str:
        nonlocal count
        found = _digit_count(match.group(0))
        if 13 <= found <= 19:
            count += 1
            return "[NUMBER]"
        if 9 <= found <= 12:
            count += 1
            return "[PHONE]"
        return match.group(0)  # a short number such as an error code or a count of users

    text = DIGIT_RUN.sub(digits, text)
    return RedactionResult(text=text, count=count)
