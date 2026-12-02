"""Signatures that make the context and the approval impossible for the model to forge.

The app (never the model) signs two things:

* the *context*: which guest is logged in and which room is theirs;
* an *approval token*: "this guest approved exactly this action at this time", valid once.

The MCP server checks both signatures with a secret the model never sees.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets


def _mac(secret: str, *parts: str) -> str:
    return hmac.new(secret.encode(), "|".join(parts).encode(), hashlib.sha256).hexdigest()


def sign_context(secret: str, guest_id: str, room: str) -> str:
    return _mac(secret, "ctx", guest_id, room)


def verify_context(secret: str, guest_id: str | None, room: str | None, signature: str | None) -> bool:
    if not (guest_id and room and signature):
        return False
    return hmac.compare_digest(sign_context(secret, guest_id, room), signature)


def issue_approval_token(secret: str, guest_id: str, action: str, when_iso: str) -> str:
    """Called by the app only after the guest pressed Approve. Format: <nonce>.<signature>."""
    nonce = secrets.token_hex(8)
    return f"{nonce}.{_mac(secret, 'approve', guest_id, action, when_iso, nonce)}"


def verify_approval_token(secret: str, token: str | None, guest_id: str, action: str, when_iso: str, used: set[str]) -> tuple[bool, str]:
    """Returns (valid, reason). A token works once and only for the exact action it was issued for."""
    if not token or "." not in token:
        return False, "approval_required"
    nonce, signature = token.split(".", 1)
    if nonce in used:
        return False, "approval_already_used"
    expected = _mac(secret, "approve", guest_id, action, when_iso, nonce)
    if not hmac.compare_digest(expected, signature):
        return False, "approval_invalid"
    used.add(nonce)
    return True, ""
