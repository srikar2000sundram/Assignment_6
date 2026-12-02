"""Derive two extra facts from the raw input: severity_hint and urgency.

This simulates how an agent enriches raw input with context before it reasons. The thresholds are
constants at the top so they are easy to explain and to change.

SEVERITY is a score, then a label:
    users affected   >= 1000 : 3 points      >= 100 : 2 points      >= 10 : 1 point      unknown or fewer : 0
    critical area    +1 if the text mentions money or access (payment, checkout, charged, login, outage, down...)
    long running     +1 if it has lasted 60 minutes or more
    score >= 4 -> high      score 2 or 3 -> medium      otherwise -> low

URGENCY depends only on how long it has been going on:
    under 15 minutes -> new        15 to 60 minutes -> ongoing        over 60 minutes -> prolonged
    unknown time -> new (we do not assume it has been going on a long time)

Why these numbers? They are simple, explainable defaults for a shop front desk, not statistics.
A payment problem hitting 100 customers for half an hour scores 2 + 1 = 3 -> medium; the same problem for
an hour scores 2 + 1 + 1 = 4 -> high. That matches how a real support lead would escalate.
"""

from __future__ import annotations

import re

from .models import Incident, Severity, Urgency

USERS_HIGH, USERS_MEDIUM, USERS_LOW = 1000, 100, 10
NEW_UNTIL_MINUTES, ONGOING_UNTIL_MINUTES = 15, 60
HIGH_SCORE, MEDIUM_SCORE = 4, 2

CRITICAL_WORDS = re.compile(
    r"\b(pay(?:ment|ments)?|checkout|check-out|charged|refund|card|login|log in|sign in|outage|down|"
    r"cannot order|can't order|unable to order|all customers|everyone)\b",
    re.IGNORECASE,
)


def severity_hint(text: str, users: int | None, minutes: int | None) -> Severity:
    score = 0
    if users is not None:
        score += 3 if users >= USERS_HIGH else 2 if users >= USERS_MEDIUM else 1 if users >= USERS_LOW else 0
    if CRITICAL_WORDS.search(text):
        score += 1
    if minutes is not None and minutes >= ONGOING_UNTIL_MINUTES:
        score += 1
    return "high" if score >= HIGH_SCORE else "medium" if score >= MEDIUM_SCORE else "low"


def urgency(minutes: int | None) -> Urgency:
    if minutes is None or minutes < NEW_UNTIL_MINUTES:
        return "new"
    return "ongoing" if minutes <= ONGOING_UNTIL_MINUTES else "prolonged"


def enrich(fields: dict[str, object], redacted_items: int = 0) -> Incident:
    """Build the Incident from the parsed fields and add the two derived values."""
    summary = str(fields["error_summary"])
    users = fields.get("users_affected")
    minutes = fields.get("minutes_since_start")
    return Incident(
        error_summary=summary,
        specific_error=fields.get("specific_error"),  # type: ignore[arg-type]
        users_affected=users,  # type: ignore[arg-type]
        minutes_since_start=minutes,  # type: ignore[arg-type]
        severity_hint=severity_hint(summary, users, minutes),  # type: ignore[arg-type]
        urgency=urgency(minutes),  # type: ignore[arg-type]
        redacted_items=redacted_items,
    )
