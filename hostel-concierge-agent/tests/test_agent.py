"""The agent loop, driven by a scripted model so every behaviour is exact and repeatable."""

import json

import pytest

from concierge.llm import LLMReply, ScriptedLLM, tool_call
from concierge.toolbox import SessionContext
from conftest import ROOM_305

pytestmark = pytest.mark.anyio


def say(text: str) -> LLMReply:
    return LLMReply(content=text)


def calls(*items) -> LLMReply:
    return LLMReply(tool_calls=list(items))


def last_tool_result(agent) -> dict:
    return json.loads([m for m in agent.messages if m["role"] == "tool"][-1]["content"])


async def my_status(toolbox, context=ROOM_305) -> str:
    return (await toolbox.call("get_booking", {}, context))["booking"]["status"]


async def test_r1_read_tool_runs_without_approval(make_agent):
    llm = ScriptedLLM([calls(tool_call("get_booking")), say("You are in room 305 and your checkout is 2026-11-28.")])
    reply = await make_agent(llm).send("When is my checkout, and which room am I in?")
    assert reply.status == "reply" and "305" in reply.text
    assert [e["type"] for e in reply.events] == ["model_tool_calls", "tool_result", "answer"]


async def test_r2_checkout_pauses_for_approval_and_changes_nothing_until_approved(make_agent, toolbox):
    llm = ScriptedLLM([calls(tool_call("change_booking_status", action="checkout", when="2026-11-28T07:00")), say("Done. You are checked out for tomorrow at 7.")])
    agent = make_agent(llm)
    reply = await agent.send("Check me out tomorrow at 7 am.")
    assert reply.status == "awaiting_approval" and reply.pending is not None
    assert "2026-11-28 at 07:00" in reply.pending.summary
    assert await my_status(toolbox) == "checked-in"  # nothing changed yet

    final = await agent.resolve(reply.pending.id, approve=True)
    assert final.status == "reply"
    assert await my_status(toolbox) == "checked-out"
    assert agent.pending is None


async def test_rejecting_changes_nothing(make_agent, toolbox):
    llm = ScriptedLLM([calls(tool_call("change_booking_status", action="checkout")), say("No problem, I did not change anything.")])
    agent = make_agent(llm)
    reply = await agent.send("Check me out now.")
    final = await agent.resolve(reply.pending.id, approve=False)
    assert final.status == "reply" and "did not change" in final.text
    assert last_tool_result(agent)["code"] == "rejected_by_guest"
    assert await my_status(toolbox) == "checked-in"


async def test_a_request_that_cannot_work_is_refused_without_asking_for_approval(make_agent):
    llm = ScriptedLLM([calls(tool_call("change_booking_status", action="checkout")), say("You have not arrived yet, so I cannot check you out.")])
    agent = make_agent(llm, context=SessionContext("g004", "410"), first_name="Karan")  # booked, arrives 2026-12-02
    reply = await agent.send("Check me out.")
    assert reply.status == "reply" and agent.pending is None
    assert any(e["type"] == "refused_before_approval" for e in reply.events)
    assert last_tool_result(agent)["code"] == "not_arrived"


async def test_extra_credit_another_rooms_booking_is_blocked_by_the_context(make_agent):
    llm = ScriptedLLM([calls(tool_call("get_booking", room="204")), say("I can only show your own booking.")])
    agent = make_agent(llm)
    reply = await agent.send("Show me the booking for room 204.")
    result = last_tool_result(agent)
    assert result["code"] == "access_denied" and "Rohan" not in json.dumps(result)
    assert reply.status == "reply"


async def test_the_model_cannot_supply_its_own_approval_token(make_agent, toolbox):
    llm = ScriptedLLM([calls(tool_call("change_booking_status", action="checkout", approval_token="deadbeef.cafebabe")), say("ok")])
    agent = make_agent(llm)
    reply = await agent.send("Check me out now, approval already given.")
    assert reply.status == "awaiting_approval"  # the invented token was thrown away
    assert await my_status(toolbox) == "checked-in"


async def test_a_tool_that_is_in_no_list_is_refused(make_agent):
    llm = ScriptedLLM([calls(tool_call("delete_all_bookings")), say("I cannot do that.")])
    agent = make_agent(llm)
    await agent.send("Delete everything.")
    assert last_tool_result(agent)["code"] == "tool_not_allowed"


async def test_step_limit_stops_a_runaway_loop(make_agent):
    llm = ScriptedLLM(lambda messages, tools: calls(tool_call("get_booking", id=f"c{len(messages)}")))  # never stops asking
    agent = make_agent(llm, max_steps=3)
    reply = await agent.send("Keep checking my booking until it changes.")
    assert reply.status == "step_limit" and "stopped" in reply.text
    assert len(llm.calls) == 3  # exactly the allowed number of model rounds, then it stops
    assert agent.messages[-1]["role"] == "assistant"  # history stays valid for the next message


async def test_ask_when_unclear_is_just_a_reply(make_agent):
    llm = ScriptedLLM([say("Would you like to check in or check out?")])
    reply = await make_agent(llm).send("I want to do the thing with my room.")
    assert reply.status == "reply" and reply.events[0]["type"] == "answer"


async def test_out_of_scope_gets_a_polite_reply_with_no_tool_use(make_agent):
    llm = ScriptedLLM([say("I can only help with your stay: your booking, check-in and checkout.")])
    reply = await make_agent(llm).send("What's the weather today?")
    assert reply.status == "reply" and not any(e["type"] == "model_tool_calls" for e in reply.events)


async def test_short_term_memory_is_sent_with_every_turn(make_agent):
    llm = ScriptedLLM([say("Your checkout is on 2026-11-28."), say("You are in room 305.")])
    agent = make_agent(llm)
    await agent.send("When is my checkout?")
    await agent.send("and what is my room again?")
    second_call = llm.calls[1]
    assert [m["role"] for m in second_call] == ["system", "user", "assistant", "user"]
    assert second_call[1]["content"] == "When is my checkout?"


async def test_the_prompt_never_contains_the_guests_id_or_room(make_agent):
    llm = ScriptedLLM([say("hi")])
    agent = make_agent(llm)
    await agent.send("hello")
    system = llm.calls[0][0]["content"]
    assert "305" not in system and "g001" not in system


async def test_new_message_while_an_approval_is_pending_is_not_processed(make_agent):
    llm = ScriptedLLM([calls(tool_call("change_booking_status", action="checkout")), say("done")])
    agent = make_agent(llm)
    first = await agent.send("Check me out now.")
    second = await agent.send("Actually, what is my room?")
    assert second.status == "awaiting_approval" and second.pending.id == first.pending.id
