"""The hostel's MCP server. Exactly two tools:

1. ``get_booking``          read-only: the logged-in guest's own booking.
2. ``change_booking_status`` changes a booking (check-in or checkout) and needs the guest's approval.

Who the guest is comes from a *signed context* that the app attaches to every request (request metadata).
It is never a tool argument, so the model cannot choose it and the guest cannot type their way around it.

Run on its own for inspection:  HOSTEL_SECRET=x python -m concierge.mcp_server
Normally the agent starts it as a child process over stdio.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import date
from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import Context, FastMCP

from . import rules, security

DATA_FILE = Path(os.environ.get("HOSTEL_DATA", Path(__file__).resolve().parents[2] / "data" / "guests.json"))
SECRET = os.environ.get("HOSTEL_SECRET", "")
TODAY = date.fromisoformat(os.environ.get("HOSTEL_TODAY", "2026-11-27"))

if not SECRET:
    print("HOSTEL_SECRET is not set; refusing to start (the app generates it and passes it in).", file=sys.stderr)
    raise SystemExit(2)

# In-memory state: restarting the server resets the demo data to the file.
BOOKINGS: dict[str, dict[str, Any]] = {g["id"]: dict(g) for g in json.loads(DATA_FILE.read_text(encoding="utf-8"))["guests"]}
USED_APPROVALS: set[str] = set()

mcp = FastMCP("sunrise-hostel")


def _fail(code: str, message: str) -> dict[str, Any]:
    return {"ok": False, "code": code, "message": message}


def _context(ctx: Context) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Read and verify the app's signed context. Returns (context, error)."""
    meta = ctx.request_context.meta
    guest_id = getattr(meta, "guest_id", None) if meta else None
    room = getattr(meta, "room", None) if meta else None
    signature = getattr(meta, "sig", None) if meta else None
    if not security.verify_context(SECRET, guest_id, room, signature):
        return None, _fail("invalid_context", "No valid guest session is attached to this request.")
    booking = BOOKINGS.get(guest_id)
    if booking is None or booking["room"] != room:
        return None, _fail("booking_not_found", "I could not find a booking for this session.")
    return {"guest_id": guest_id, "room": room, "booking": booking}, None


def _public(booking: dict[str, Any]) -> dict[str, Any]:
    return {k: booking[k] for k in ("room", "check_in", "checkout", "status")} | {"guest_name": booking["name"]}


@mcp.tool()
def get_booking(ctx: Context, room: str | None = None) -> dict[str, Any]:
    """Look up the logged-in guest's own booking: room, check-in date, checkout date and status
    (booked, checked-in or checked-out). Read-only. You never need to ask the guest for an id or room
    number; the app already knows who they are. Only pass `room` if the guest named a specific room;
    the server will refuse any room that is not the guest's own."""
    context, error = _context(ctx)
    if error:
        return error
    asked = str(room).strip() if room is not None else ""
    if asked.lower() in {"none", "null", "n/a", "undefined"}:  # some models send the word instead of leaving the field out
        asked = ""
    if asked and asked != context["room"]:
        return _fail("access_denied", "You can only view your own booking. I cannot share details of another room.")
    return {"ok": True, "booking": _public(context["booking"]), "today": TODAY.isoformat()}


@mcp.tool()
def change_booking_status(
    ctx: Context,
    action: Literal["checkin", "checkout"],
    when: str | None = None,
    approval_token: str | None = None,
) -> dict[str, Any]:
    """Check the logged-in guest in or out. This changes the booking, so the guest must approve first:
    call it with the action and the time, and the app will ask the guest to approve or reject.
    `action` is "checkin" or "checkout". `when` is the requested time as ISO 8601 local date-time, for
    example 2026-11-28T07:00 (leave it out for "right now"). Never invent a time the guest did not give.
    Do not pass approval_token; the app adds it after the guest approves."""
    context, error = _context(ctx)
    if error:
        return error
    booking = context["booking"]

    verdict = rules.validate_action(booking, action, when, TODAY)
    if not verdict.ok:
        return _fail(verdict.code, verdict.message)

    valid, reason = security.verify_approval_token(SECRET, approval_token, context["guest_id"], action, verdict.when_iso, USED_APPROVALS)
    if not valid:
        return _fail(reason, "This change needs the guest's approval first, and it was not given.")

    booking["status"] = rules.NEW_STATUS[action]
    done = "checked in" if action == "checkin" else "checked out"
    when_text = "now" if verdict.when_iso == "now" else verdict.when_iso.replace("T", " at ")
    return {"ok": True, "message": f"Room {booking['room']} is {done} ({when_text}).", "booking": _public(booking)}


def main() -> None:
    mcp.run("stdio")


if __name__ == "__main__":
    main()
