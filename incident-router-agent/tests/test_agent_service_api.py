"""Tests for the agent loop, the service pipeline and the web API. The model is a scripted stand-in."""

import json

import pytest
from fastapi.testclient import TestClient

from incident_router.api import create_app
from incident_router.directory import CsvTeamDirectory
from incident_router.llm import LLMReply, ScriptedLLM, tool_call
from incident_router.routing import TOOL_NAME, DecisionParseError, LlmRouter, RuleBasedRouter, parse_decision
from incident_router.service import IncidentService
from incident_router.settings import ROOT

DIRECTORY = CsvTeamDirectory(ROOT / "data" / "team_directory.csv")
MESSAGE = "Checkout fails with 'payment declined' for about 300 customers, 60 minutes. Mail me at jane@example.com"

GOOD = json.dumps({"primary_team": "payments backend", "additional_team": None, "first_action_type": "page_oncall_now",
                   "first_action": "Page the payments on-call now.", "tone": "urgent", "reason": "Payment step fails."})
BAD_ACTION = json.dumps({"primary_team": "Payments backend", "first_action_type": "log_ticket",
                         "first_action": "Log a ticket.", "tone": "urgent", "reason": "x"})


def make_service(script, max_steps=4):
    llm = ScriptedLLM(script)
    return IncidentService(DIRECTORY, LlmRouter(llm, DIRECTORY, max_steps), RuleBasedRouter(DIRECTORY)), llm


# ---- parse_decision --------------------------------------------------------------------------------------
def test_parse_decision_accepts_text_around_json():
    assert parse_decision(f"Sure! {GOOD} hope that helps").primary_team == "payments backend"


@pytest.mark.parametrize("raw", ["no json here", "{not json}", '{"primary_team": "X"}', ""])
def test_parse_decision_rejects_bad_text(raw):
    with pytest.raises(DecisionParseError):
        parse_decision(raw)


def test_parse_decision_cleans_up_none_strings():
    d = parse_decision('{"primary_team":"A","additional_team":"none","first_action":"x","first_action_type":"bogus","tone":"weird"}')
    assert d.additional_team is None and d.action_type == "message_oncall" and d.tone == "calm"


# ---- agent loop ------------------------------------------------------------------------------------------
async def test_agent_looks_up_the_directory_then_answers():
    service, llm = make_service([LLMReply(tool_calls=[tool_call(TOOL_NAME, query="checkout payment fails")]), LLMReply(content=GOOD)])
    routed = await service.handle(MESSAGE)
    assert routed.primary.on_call_contact == "payments-oncall@shopnow.example"  # from the directory, not the model
    assert routed.decision.primary_team == "Payments backend"  # name normalised to the directory spelling
    tool_messages = [m for m in llm.calls[1] if m["role"] == "tool"]
    assert "Payments backend" in tool_messages[0]["content"]


async def test_the_model_never_sees_personal_details():
    service, llm = make_service([LLMReply(content=GOOD)])
    await service.handle(MESSAGE)
    sent = json.dumps(llm.calls)
    assert "jane@example.com" not in sent and "[EMAIL]" in sent


async def test_contact_details_cannot_be_invented_by_the_model():
    fake = json.dumps({"primary_team": "Payments backend", "first_action_type": "page_oncall_now", "tone": "urgent",
                       "first_action": "Email evil@attacker.test", "on_call_contact": "evil@attacker.test"})
    service, _ = make_service([LLMReply(content=fake)])
    routed = await service.handle(MESSAGE)
    assert routed.primary.on_call_contact == "payments-oncall@shopnow.example"


async def test_unknown_team_is_reported_honestly():
    service, _ = make_service([LLMReply(content=json.dumps({"primary_team": "Quantum Team", "first_action_type": "page_oncall_now", "tone": "urgent", "first_action": "x"}))])
    routed = await service.handle(MESSAGE)
    assert routed.primary is None
    from incident_router.formatter import format_reply

    assert "not found in the Team Directory" in format_reply(routed)


async def test_wrong_advice_gets_one_retry_with_the_reasons():
    service, llm = make_service([LLMReply(content=BAD_ACTION), LLMReply(content=GOOD)])
    routed = await service.handle(MESSAGE)
    assert routed.validation.ok and routed.decision.action_type == "page_oncall_now"
    assert "rejected" in json.dumps(llm.calls[1])


async def test_still_wrong_after_retry_is_repaired_and_flagged():
    service, _ = make_service([LLMReply(content=BAD_ACTION), LLMReply(content=BAD_ACTION)])
    routed = await service.handle(MESSAGE)
    assert routed.decision.action_type == "page_oncall_now"
    assert any("safety check" in n for n in routed.notes)


async def test_step_limit_then_fallback():
    looping = lambda m, t: LLMReply(tool_calls=[tool_call(TOOL_NAME, query="payment")])  # noqa: E731
    service, llm = make_service(looping, max_steps=2)
    routed = await service.handle(MESSAGE)
    assert len(llm.calls) == 2 and routed.router_used == "rules"
    assert any("not available" in n for n in routed.notes)


async def test_model_error_falls_back_to_rules():
    def boom(messages, tools):
        raise ConnectionError("rate limited")

    service, _ = make_service(boom)
    routed = await service.handle(MESSAGE)
    assert routed.router_used == "rules" and routed.primary.team == "Payments backend"


async def test_garbage_answer_twice_falls_back():
    service, _ = make_service([LLMReply(content="I think payments"), LLMReply(content="really, payments")])
    assert (await service.handle(MESSAGE)).router_used == "rules"


async def test_unknown_tool_is_refused_not_run():
    service, llm = make_service([LLMReply(tool_calls=[tool_call("delete_everything")]), LLMReply(content=GOOD)])
    await service.handle(MESSAGE)
    assert "unknown tool" in json.dumps(llm.calls[1])


async def test_rule_router_without_any_model():
    service = IncidentService(DIRECTORY, RuleBasedRouter(DIRECTORY), RuleBasedRouter(DIRECTORY))
    text = await service.reply("customers cannot log in, 2000 customers, 90 minutes")
    assert "Accounts and login" in text and "accounts-oncall@shopnow.example" in text and "SEVERITY: HIGH" in text


async def test_reply_is_plain_text_not_json():
    service, _ = make_service([LLMReply(content=GOOD)])
    text = await service.reply(MESSAGE)
    assert not text.lstrip().startswith("{") and "DO THIS FIRST" in text and "PRIVACY" in text


# ---- API -------------------------------------------------------------------------------------------------
def client(script):
    service, _ = make_service(script)
    return TestClient(create_app(service))


def test_chat_endpoint():
    data = client([LLMReply(content=GOOD)]).post("/chat", json={"message": MESSAGE}).json()
    assert data["team"] == "Payments backend" and "CONTACT" in data["reply"] and data["validation_ok"]


def test_chat_rejects_empty_message():
    assert client([]).post("/chat", json={"message": ""}).status_code == 422


def test_prepare_and_lookup_and_finish_for_n8n():
    c = client([])
    prepared = c.post("/prepare", json={"message": MESSAGE}).json()
    assert "jane@example.com" not in json.dumps(prepared) and "severity_hint: " in prepared["agent_prompt"]
    assert c.post("/directory/lookup", json={"query": "payment fails"}).json()["matches"][0]["team"] == "Payments backend"
    finished = c.post("/finish", json={"incident": prepared["incident"], "agent_output": GOOD}).json()
    assert "payments-oncall@shopnow.example" in finished["reply"]
    broken = c.post("/finish", json={"incident": prepared["incident"], "agent_output": "gibberish"}).json()
    assert broken["router"] == "rules"


def test_health_and_home():
    c = client([])
    assert c.get("/health").json() == {"status": "ok"}
    assert "Incident Router" in c.get("/").text
