"""The FastAPI app end to end, with a scripted model instead of a real one."""

from fastapi.testclient import TestClient

from concierge.api import create_app
from concierge.llm import LLMReply, ScriptedLLM, tool_call


def client_with(script) -> TestClient:
    return TestClient(create_app(llm=ScriptedLLM(script)))


def test_health_and_demo_guests():
    with client_with([]) as client:
        health = client.get("/health").json()
        assert sorted(health["tools"]) == ["change_booking_status", "get_booking"]
        guests = client.get("/demo-guests").json()
        assert len(guests) == 6 and {g["status"] for g in guests} == {"booked", "checked-in", "checked-out"}


def test_login_unknown_guest_is_404():
    with client_with([]) as client:
        assert client.post("/login", json={"guest_id": "nope"}).status_code == 404


def test_full_checkout_flow_with_approval():
    script = [
        LLMReply(tool_calls=[tool_call("change_booking_status", action="checkout", when="2026-11-28T07:00")]),
        LLMReply(content="You are all set for checkout tomorrow at 7."),
        LLMReply(tool_calls=[tool_call("get_booking")]),
        LLMReply(content="Your status is checked-out."),
    ]
    with client_with(script) as client:
        session = client.post("/login", json={"guest_id": "g001"}).json()["session_id"]
        first = client.post(f"/sessions/{session}/messages", json={"text": "Check me out tomorrow at 7 am."}).json()
        assert first["status"] == "awaiting_approval" and first["pending"]["tool"] == "change_booking_status"

        done = client.post(f"/sessions/{session}/approvals/{first['pending']['id']}", json={"decision": "approve"}).json()
        assert done["status"] == "reply" and "7" in done["text"]

        again = client.post(f"/sessions/{session}/messages", json={"text": "What is my status?"}).json()
        assert any(e["type"] == "tool_result" and e["result"]["booking"]["status"] == "checked-out" for e in again["trace"])
        history = client.get(f"/sessions/{session}/history").json()
        assert history[0]["role"] == "user" and len(history) >= 4


def test_unknown_session_and_bad_decision():
    with client_with([]) as client:
        assert client.post("/sessions/nope/messages", json={"text": "hi"}).status_code == 404
        session = client.post("/login", json={"guest_id": "g002"}).json()["session_id"]
        assert client.post(f"/sessions/{session}/approvals/abc", json={"decision": "maybe"}).status_code == 422
        assert client.post(f"/sessions/{session}/messages", json={"text": ""}).status_code == 422


def test_two_guests_have_separate_sessions_and_contexts():
    script = lambda messages, tools: (  # noqa: E731
        LLMReply(content="done") if any(m["role"] == "tool" for m in messages[-1:]) else LLMReply(tool_calls=[tool_call("get_booking", id=f"c{len(messages)}")])
    )
    with client_with(script) as client:
        a = client.post("/login", json={"guest_id": "g001"}).json()["session_id"]
        b = client.post("/login", json={"guest_id": "g002"}).json()["session_id"]
        ra = client.post(f"/sessions/{a}/messages", json={"text": "my room?"}).json()
        rb = client.post(f"/sessions/{b}/messages", json={"text": "my room?"}).json()
        room = lambda r: next(e["result"]["booking"]["room"] for e in r["trace"] if e["type"] == "tool_result")  # noqa: E731
        assert (room(ra), room(rb)) == ("305", "204")
