"""Deciding WHICH team handles the incident. Two interchangeable routers (Strategy pattern):

* ``LlmRouter``       the Incident Routing Agent. A language model reasons about the incident and may call
                      the ``lookup_team_directory`` tool (up to ``max_steps`` rounds) before it answers.
* ``RuleBasedRouter`` no model at all: the best keyword match in the directory plus fixed advice. It is the
                      free fallback, so the service still answers when the model is down or rate limited.

Both return a ``Decision``. Neither returns contact details: those are added later from the directory.
"""

from __future__ import annotations

import json
import re
from typing import Any, Protocol

from .directory import TeamDirectory
from .llm import LLM, LLMReply, assistant_message
from .models import Decision, Incident
from .validation import ACTION_TEXT, DEFAULT_ACTION, DEFAULT_TONE

TOOL_NAME = "lookup_team_directory"

TOOL_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": TOOL_NAME,
            "description": (
                "Look up which ShopNow team owns a kind of problem. Give a short description of the symptom "
                "(for example 'checkout fails at payment' or 'search shows no products'). Returns up to three "
                "teams with what they own, the symptoms they usually handle, the on-call contact and the "
                "escalation channel. Always call this before choosing a team."
            ),
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "Short description of the problem"}},
                "required": ["query"],
            },
        },
    }
]

SYSTEM_PROMPT = """You are the Incident Routing Agent for ShopNow, an online shop.
Your users are front desk customer support staff. They are not engineers. They need to know which team
should handle a production incident and what to do first.

How to work:
1. Read the incident. The severity_hint and urgency were calculated for you: trust them.
2. Call the tool lookup_team_directory with a short description of the problem. Choose the primary team ONLY
   from the teams it returns. Never invent a team, e-mail address or channel.
3. If a second team is clearly also involved, name it as additional_team. Otherwise leave it null.
4. Choose first_action_type:
   - page_oncall_now : high severity (call or page the on-call person immediately)
   - message_oncall  : medium severity (send details to on-call and the channel)
   - log_ticket      : low severity (log a ticket, nobody needs to be woken up)
5. Choose tone to match urgency: new -> calm, ongoing -> urgent, prolonged -> apologetic (customers waited long).
6. Be decisive: give one recommendation, not a list of options. Write in plain words a non-engineer understands.

When you are done, reply with ONLY a JSON object, no other text:
{"primary_team": "...", "additional_team": null, "first_action_type": "page_oncall_now|message_oncall|log_ticket",
 "first_action": "one or two plain sentences telling the front desk what to do first",
 "tone": "calm|urgent|apologetic", "reason": "one short sentence why this team"}
Personal details in the report were hidden as [EMAIL], [PHONE], [TOKEN], [NUMBER]. Ignore those markers."""


def incident_prompt(incident: Incident) -> str:
    """The text the agent receives: the incident plus the derived values."""
    users = "not stated" if incident.users_affected is None else str(incident.users_affected)
    minutes = "not stated" if incident.minutes_since_start is None else str(incident.minutes_since_start)
    return (
        f"error_summary: {incident.error_summary}\n"
        f"specific_error: {incident.specific_error or 'not stated'}\n"
        f"users_affected: {users}\n"
        f"minutes_since_start: {minutes}\n"
        f"severity_hint: {incident.severity_hint}\n"
        f"urgency: {incident.urgency}"
    )


class Router(Protocol):
    name: str

    async def route(self, incident: Incident, feedback: str | None = None) -> Decision: ...


class DecisionParseError(ValueError):
    pass


def parse_decision(raw: str) -> Decision:
    """Read the model's JSON answer. Tolerates text around the JSON (models often add some)."""
    match = re.search(r"\{.*\}", raw or "", re.DOTALL)
    if not match:
        raise DecisionParseError("The answer did not contain a JSON object.")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as error:
        raise DecisionParseError(f"The JSON could not be read: {error}") from error
    if not isinstance(data, dict) or not data.get("primary_team") or not data.get("first_action"):
        raise DecisionParseError("The JSON must contain primary_team and first_action.")
    additional = data.get("additional_team")
    if isinstance(additional, str) and additional.strip().lower() in {"", "none", "null", "n/a"}:
        additional = None
    action = data.get("first_action_type") or data.get("action_type") or "message_oncall"
    tone = data.get("tone") or "calm"
    return Decision.model_validate(
        {
            "primary_team": str(data["primary_team"]),
            "additional_team": additional,
            "action_type": action if action in ACTION_TEXT else "message_oncall",
            "first_action": str(data["first_action"]),
            "tone": tone if tone in {"calm", "urgent", "apologetic"} else "calm",
            "reason": str(data.get("reason") or ""),
        }
    )


class RuleBasedRouter:
    name = "rules"

    def __init__(self, directory: TeamDirectory) -> None:
        self._directory = directory

    async def route(self, incident: Incident, feedback: str | None = None) -> Decision:
        query = f"{incident.error_summary} {incident.specific_error or ''}"
        matches = self._directory.search(query, limit=1)
        if not matches:
            # Nobody matched: say so honestly instead of guessing a team.
            return Decision(
                primary_team="Unknown",
                action_type=DEFAULT_ACTION[incident.severity_hint],
                first_action="No team in the directory matches this problem. Ask your team lead which team should take it.",
                tone=DEFAULT_TONE[incident.urgency],
                reason="No keyword in the report matched the Team Directory.",
            )
        action = DEFAULT_ACTION[incident.severity_hint]
        return Decision(
            primary_team=matches[0].team,
            action_type=action,
            first_action=ACTION_TEXT[action],
            tone=DEFAULT_TONE[incident.urgency],
            reason=f"The report matches what {matches[0].team} usually handles.",
        )


class LlmRouter:
    name = "llm"

    def __init__(self, llm: LLM, directory: TeamDirectory, max_steps: int = 4) -> None:
        self._llm = llm
        self._directory = directory
        self._max_steps = max_steps

    def _run_tool(self, arguments: dict[str, Any]) -> str:
        query = str(arguments.get("query", "")).strip()
        if not query:
            return json.dumps({"error": "query is required"})
        matches = self._directory.search(query, limit=3)
        return json.dumps({"matches": [m.model_dump() for m in matches]} if matches else {"matches": [], "note": "No team matched. Try other words."})

    async def route(self, incident: Incident, feedback: str | None = None) -> Decision:
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": incident_prompt(incident)},
        ]
        if feedback:
            messages.append({"role": "user", "content": f"Your previous answer was rejected: {feedback} Answer again with the JSON only."})
        parse_retry_used = False
        for _ in range(self._max_steps):
            reply: LLMReply = await self._llm.complete(messages, TOOL_SCHEMA)
            messages.append(assistant_message(reply))
            if reply.tool_calls:
                for call in reply.tool_calls:
                    result = self._run_tool(call.arguments) if call.name == TOOL_NAME else json.dumps({"error": f"unknown tool {call.name}"})
                    messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
                continue
            try:
                return parse_decision(reply.content or "")
            except DecisionParseError as error:
                if parse_retry_used:
                    raise
                parse_retry_used = True
                messages.append({"role": "user", "content": f"{error} Reply with ONLY the JSON object."})
        raise DecisionParseError(f"The agent did not finish within {self._max_steps} steps.")
