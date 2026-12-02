"""The concierge agent: a tool-calling loop with a step limit, enforced human approval and short-term memory.

Why this is an agent and not a chatbot: the model decides *which tool to call next*, the program runs it, the
result goes back to the model, and the loop repeats until the model has an answer (or the step limit stops it).

Where the rules live (all in code, none only in the prompt):
* the loop and its step limit ................ ``ConciergeAgent._loop``
* which tools need approval .................. ``Policy`` (config/policy.json), checked in ``_handle_call``
* the approval itself ........................ ``resolve`` issues a signed one-time token only after the guest approves;
                                              the MCP server refuses the change without it
* who the guest is ........................... ``SessionContext``, attached by the app to every tool call
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from . import rules, security
from .llm import LLM, LLMReply, ToolCall, assistant_message
from .settings import Policy
from .toolbox import SessionContext, Toolbox

STEP_LIMIT_MESSAGE = (
    "I stopped because this request needed more steps than I am allowed to take in one go. "
    "Nothing was changed. Please ask again in a simpler way, or speak to the front desk."
)


def build_system_prompt(today: date, first_name: str) -> str:
    return f"""You are the concierge assistant for Sunrise Hostel, talking to a guest named {first_name} who is already logged in.
Today is {today.strftime('%A')} {today.isoformat()}. All times are the hostel's local time.

What you can do:
- Show the guest's own booking (room, dates, status). Use the get_booking tool. Never ask for an id or a room number: the app already knows who the guest is.
- Request a check-in or a checkout. Use the change_booking_status tool. The app will ask the guest to approve or reject; wait for that result.

Rules:
- If the guest has not said whether they want check-in or checkout, ask which one. If they want a specific time and did not give a time of day, ask for it. Do not guess.
- Turn times such as "tomorrow at 7 am" into an ISO 8601 date-time using today's date, for example 2026-11-28T07:00.
- Only talk about the guest's own booking. If they ask about another room or another guest, say you can only help with their own booking.
- If something is refused or fails, explain it in one or two plain sentences and say what they can do instead.
- Anything not about their booking, check-in or checkout (weather, news, general questions): politely say you can only help with their stay and offer what you can do.
- Keep answers short and friendly. Use the earlier messages in this chat for follow-up questions."""


@dataclass
class PendingApproval:
    id: str
    tool: str
    arguments: dict[str, Any]
    summary: str
    when_iso: str
    call_id: str


@dataclass
class AgentReply:
    status: str  # "reply" | "awaiting_approval" | "step_limit"
    text: str
    pending: PendingApproval | None = None
    events: list[dict[str, Any]] = field(default_factory=list)


class ConciergeAgent:
    def __init__(self, llm: LLM, toolbox: Toolbox, policy: Policy, context: SessionContext, today: date, first_name: str) -> None:
        self.llm = llm
        self.toolbox = toolbox
        self.policy = policy
        self.context = context
        self.today = today
        self.messages: list[dict[str, Any]] = [{"role": "system", "content": build_system_prompt(today, first_name)}]  # short-term memory
        self.pending: PendingApproval | None = None
        self._queued_calls: list[ToolCall] = []  # tool calls of the same model turn still to run after an approval
        self._rounds = 0
        self._events: list[dict[str, Any]] = []

    # ------------------------------------------------------------------ public API
    async def send(self, text: str) -> AgentReply:
        if self.pending is not None:
            return AgentReply("awaiting_approval", "Please approve or reject the request above first.", self.pending, [])
        self.messages.append({"role": "user", "content": text})
        self._rounds = 0
        self._events = []
        return await self._loop()

    async def resolve(self, approval_id: str, approve: bool) -> AgentReply:
        pending = self.pending
        if pending is None or pending.id != approval_id:
            return AgentReply("reply", "There is no such request waiting for approval.", None, [])
        self.pending = None
        self._events = []
        if approve:
            token = security.issue_approval_token(self.toolbox.secret, self.context.guest_id, pending.arguments["action"], pending.when_iso)
            self._event("approval", decision="approved", tool=pending.tool, arguments=pending.arguments)
            result = await self.toolbox.call(pending.tool, {**pending.arguments, "approval_token": token}, self.context)
        else:
            self._event("approval", decision="rejected", tool=pending.tool, arguments=pending.arguments)
            result = {"ok": False, "code": "rejected_by_guest", "message": "The guest rejected this request. Nothing was changed."}
        self._event("tool_result", tool=pending.tool, result=result)
        self._add_tool_message(pending.call_id, result)
        queued, self._queued_calls = self._queued_calls, []
        early = await self._run_calls(queued)
        return early or await self._loop()

    # ------------------------------------------------------------------ the loop
    async def _loop(self) -> AgentReply:
        while True:
            if self._rounds >= self.policy.max_steps:
                self._event("step_limit", max_steps=self.policy.max_steps)
                self.messages.append({"role": "assistant", "content": STEP_LIMIT_MESSAGE})
                return AgentReply("step_limit", STEP_LIMIT_MESSAGE, None, self._events)

            reply = await self.llm.complete(self.messages, self.toolbox.tools_for_model())
            self.messages.append(assistant_message(reply))
            if not reply.tool_calls:
                text = reply.content or "Sorry, I could not come up with an answer."
                self._event("answer", text=text)
                return AgentReply("reply", text, None, self._events)

            self._rounds += 1
            self._event("model_tool_calls", round=self._rounds, calls=[{"name": c.name, "arguments": c.arguments} for c in reply.tool_calls])
            early = await self._run_calls(list(reply.tool_calls))
            if early:
                return early

    async def _run_calls(self, calls: list[ToolCall]) -> AgentReply | None:
        for index, call in enumerate(calls):
            paused = await self._handle_call(call)
            if paused:
                self._queued_calls = calls[index + 1 :]
                return paused
        return None

    async def _handle_call(self, call: ToolCall) -> AgentReply | None:
        kind = self.policy.kind(call.name)
        arguments = {k: v for k, v in call.arguments.items() if k != "approval_token"}  # the model may never supply the token

        if kind == "unknown" or call.name not in self.toolbox.tool_names:
            result = {"ok": False, "code": "tool_not_allowed", "message": f"The tool '{call.name}' is not available."}
            self._event("tool_result", tool=call.name, result=result)
            self._add_tool_message(call.id, result)
            return None

        if kind == "read_only":
            result = await self.toolbox.call(call.name, arguments, self.context)
            self._event("tool_result", tool=call.name, arguments=arguments, result=result)
            self._add_tool_message(call.id, result)
            return None

        # approval required: check that the request can possibly work, then pause for the guest
        problem, verdict = await self._precheck(arguments)
        if problem is not None or verdict is None:
            problem = problem or {"ok": False, "code": "invalid_request", "message": "That request cannot be made."}
            self._event("refused_before_approval", tool=call.name, arguments=arguments, result=problem)
            self._add_tool_message(call.id, problem)
            return None
        summary = self._summary(arguments, verdict.when_iso)
        self.pending = PendingApproval(id=uuid.uuid4().hex[:8], tool=call.name, arguments=arguments, summary=summary, when_iso=verdict.when_iso, call_id=call.id)
        self._event("approval_requested", approval_id=self.pending.id, tool=call.name, arguments=arguments, summary=summary)
        return AgentReply("awaiting_approval", summary, self.pending, self._events)

    # ------------------------------------------------------------------ helpers
    async def _my_booking(self) -> dict[str, Any]:
        result = await self.toolbox.call("get_booking", {}, self.context)
        return result.get("booking", {}) if result.get("ok") else {}

    async def _precheck(self, arguments: dict[str, Any]) -> tuple[dict[str, Any] | None, rules.Verdict | None]:
        """Would this request work? Uses only the read-only tool, so nothing is asked of the guest if it cannot."""
        booking = await self._my_booking()
        if not booking:
            return {"ok": False, "code": "booking_not_found", "message": "I could not find your booking."}, None
        verdict = rules.validate_action(booking, str(arguments.get("action")), arguments.get("when"), self.today)
        if verdict.ok:
            return None, verdict
        return {"ok": False, "code": verdict.code, "message": verdict.message}, None

    def _summary(self, arguments: dict[str, Any], when_iso: str) -> str:
        action = "check-in" if arguments.get("action") == "checkin" else "checkout"
        when = "right now" if when_iso == "now" else "on " + when_iso.replace("T", " at ")
        return f"I can request {action} for room {self.context.room} {when}. Do you approve?"

    def _add_tool_message(self, call_id: str, result: dict[str, Any]) -> None:
        self.messages.append({"role": "tool", "tool_call_id": call_id, "content": json.dumps(result)})

    def _event(self, kind: str, **data: Any) -> None:
        self._events.append({"type": kind, **data})
