"""The MCP server on its own: it must be safe even if the app (or a model) misbehaves."""

import pytest

from concierge import security
from concierge.toolbox import SessionContext
from conftest import ROOM_305

pytestmark = pytest.mark.anyio


async def test_exactly_two_tools_and_the_token_is_hidden_from_the_model(toolbox):
    assert sorted(toolbox.tool_names) == ["change_booking_status", "get_booking"]
    change = next(t for t in toolbox.tools_for_model() if t["function"]["name"] == "change_booking_status")
    assert "approval_token" not in change["function"]["parameters"]["properties"]


async def test_get_booking_returns_only_my_booking(toolbox):
    result = await toolbox.call("get_booking", {}, ROOM_305)
    assert result["ok"] and result["booking"]["room"] == "305" and result["booking"]["status"] == "checked-in"


async def test_asking_for_another_room_is_blocked_by_the_context(toolbox):
    result = await toolbox.call("get_booking", {"room": "204"}, ROOM_305)
    assert not result["ok"] and result["code"] == "access_denied"
    assert "Rohan" not in str(result) and "204" not in result["message"]


async def test_a_forged_context_is_rejected(toolbox):
    bad = await toolbox._session.call_tool("get_booking", {}, meta={"guest_id": "g002", "room": "204", "sig": "forged"})
    assert "invalid_context" in bad.content[0].text
    missing = await toolbox._session.call_tool("get_booking", {})
    assert "invalid_context" in missing.content[0].text


async def test_changing_a_booking_needs_the_approval_token(toolbox):
    result = await toolbox.call("change_booking_status", {"action": "checkout", "when": "2026-11-28T07:00"}, ROOM_305)
    assert not result["ok"] and result["code"] == "approval_required"
    assert (await toolbox.call("get_booking", {}, ROOM_305))["booking"]["status"] == "checked-in"


async def test_a_valid_token_changes_the_booking_once(toolbox):
    token = security.issue_approval_token(toolbox.secret, "g001", "checkout", "2026-11-28T07:00")
    args = {"action": "checkout", "when": "2026-11-28T07:00", "approval_token": token}
    first = await toolbox.call("change_booking_status", args, ROOM_305)
    assert first["ok"] and first["booking"]["status"] == "checked-out"
    replay = await toolbox.call("change_booking_status", args, ROOM_305)
    assert not replay["ok"]  # now checked out, so the rule refuses before the token is even looked at


async def test_a_token_for_a_different_action_is_refused(toolbox):
    token = security.issue_approval_token(toolbox.secret, "g001", "checkin", "now")
    result = await toolbox.call("change_booking_status", {"action": "checkout", "approval_token": token}, ROOM_305)
    assert not result["ok"] and result["code"] == "approval_invalid"


async def test_the_server_refuses_what_does_not_fit_even_with_a_token(toolbox):
    not_arrived = SessionContext("g004", "410")
    token = security.issue_approval_token(toolbox.secret, "g004", "checkout", "now")
    result = await toolbox.call("change_booking_status", {"action": "checkout", "approval_token": token}, not_arrived)
    assert not result["ok"] and result["code"] == "not_arrived"
