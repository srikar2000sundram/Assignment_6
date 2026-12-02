"""Business rules for check-in and checkout.

One module, used twice on purpose: the app checks a request *before* it asks the guest for approval (so
nobody is asked to approve something that cannot happen), and the MCP server checks it again *before* it
changes anything (the server never trusts its caller).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time

ACTIONS = ("checkin", "checkout")
STATUS_BOOKED = "booked"
STATUS_CHECKED_IN = "checked-in"
STATUS_CHECKED_OUT = "checked-out"
NEW_STATUS = {"checkin": STATUS_CHECKED_IN, "checkout": STATUS_CHECKED_OUT}


@dataclass(frozen=True)
class Verdict:
    ok: bool
    code: str = ""
    message: str = ""
    when_iso: str = "now"  # normalised time of the action, or "now"


def _refuse(code: str, message: str) -> Verdict:
    return Verdict(ok=False, code=code, message=message)


def parse_when(value: str | None, today: date) -> tuple[datetime | None, Verdict | None]:
    """Turn the model's ISO-8601 text into a datetime. None or 'now' means "right away"."""
    if value is None or not value.strip() or value.strip().lower() == "now":
        return None, None
    try:
        when = datetime.fromisoformat(value.strip())
    except ValueError:
        return None, _refuse("invalid_time", "I could not understand that time. Please give a date and a time, for example 'tomorrow at 7 am'.")
    if when.tzinfo is not None:  # the hostel works in one local time zone
        when = when.replace(tzinfo=None)
    if when.date() < today:
        return None, _refuse("time_in_past", "That time is in the past. Please choose a time from today onwards.")
    return when, None


def validate_action(booking: dict, action: str, when_text: str | None, today: date) -> Verdict:
    """Does this action fit this booking right now? Returns the reason in plain words when it does not."""
    if action not in ACTIONS:
        return _refuse("invalid_action", "I can only help with check-in or checkout.")

    when, problem = parse_when(when_text, today)
    if problem:
        return problem
    when_iso = when.isoformat(timespec="minutes") if when else "now"

    status = booking["status"]
    check_in = date.fromisoformat(booking["check_in"])
    checkout = date.fromisoformat(booking["checkout"])
    effective_day = when.date() if when else today

    if action == "checkin":
        if status == STATUS_CHECKED_IN:
            return _refuse("already_checked_in", "You are already checked in.")
        if status == STATUS_CHECKED_OUT:
            return _refuse("stay_over", "Your stay is already over, so there is nothing to check in to.")
        if effective_day < check_in:
            return _refuse("too_early", f"Check-in opens on {check_in.isoformat()}, the first day of your booking.")
        if effective_day > checkout:
            return _refuse("after_stay", f"That is after your booked checkout date ({checkout.isoformat()}).")
        return Verdict(ok=True, when_iso=when_iso)

    # checkout
    if status == STATUS_BOOKED:
        return _refuse("not_arrived", "You have not checked in yet, so I cannot check you out.")
    if status == STATUS_CHECKED_OUT:
        return _refuse("already_checked_out", "You have already checked out.")
    if effective_day > checkout:
        return _refuse(
            "after_booked_checkout",
            f"Your booking ends on {checkout.isoformat()}. For a later checkout please speak to the front desk about extending your stay.",
        )
    if when and when.time() == time(0, 0) and when_text and "T" not in when_text:
        # a bare date with no time of day: ask rather than guess
        return _refuse("time_missing", "What time would you like to check out?")
    return Verdict(ok=True, when_iso=when_iso)
