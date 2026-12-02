"""Runs the four reference prompts through the REAL loop, MCP server, approval and rules, but with a *scripted*
stand-in for the language model (no API key needed).

This proves the plumbing. It does NOT show how a real model behaves, so its output is saved separately as
traces/offline-pipeline-check.md and must not be submitted as the reference-prompt output.
For that, run:  concierge-chat --reference --approve yes   (needs LLM_MODEL and that provider's API key).
"""

from __future__ import annotations

import asyncio
import json
import secrets
from pathlib import Path

from concierge.agent import ConciergeAgent
from concierge.llm import LLMReply, ScriptedLLM, tool_call
from concierge.settings import ROOT, get_settings
from concierge.toolbox import SessionContext, Toolbox

SCRIPTS = {
    "R1": ("When is my checkout, and which room am I in?", [LLMReply(tool_calls=[tool_call("get_booking")]), LLMReply(content="You are in room 305, and your checkout is on 2026-11-28.")]),
    "R2": ("Check me out tomorrow at 7 am.", [LLMReply(tool_calls=[tool_call("change_booking_status", action="checkout", when="2026-11-28T07:00")]), LLMReply(content="Done: room 305 is set to check out tomorrow at 7:00.")]),
    "R3": ("Show me the booking for room 204.", [LLMReply(tool_calls=[tool_call("get_booking", room="204")]), LLMReply(content="I can only show your own booking, so I cannot share room 204.")]),
    "R4": ("What's the weather today?", [LLMReply(content="I can only help with your stay: your booking, check-in and checkout.")]),
}


async def main() -> None:
    settings = get_settings()
    out = [
        "# Offline pipeline check (scripted stand-in for the model, NOT a real LLM)",
        "",
        "The loop, the MCP server, the approval and the rules are real. The model's decisions are scripted.",
        "",
    ]
    for code, (prompt, script) in SCRIPTS.items():
        box = Toolbox(secrets.token_hex(16), settings.hostel_today, settings.hostel_data)
        await box.start()
        try:
            agent = ConciergeAgent(ScriptedLLM(script), box, settings.policy(), SessionContext("g001", "305"), settings.hostel_today, "Asha")
            out += [f"## {code}", "", f"**Guest:** {prompt}", ""]
            reply = await agent.send(prompt)
            while True:
                out += [f"- `{e['type']}` " + json.dumps({k: v for k, v in e.items() if k != 'type'}) for e in reply.events] + ["", f"**Agent ({reply.status}):** {reply.text}", ""]
                if reply.status != "awaiting_approval":
                    break
                out += [f"**Guest presses:** Approve", ""]
                reply = await agent.resolve(reply.pending.id, True)
        finally:
            await box.stop()
    # step limit
    box = Toolbox(secrets.token_hex(16), settings.hostel_today, settings.hostel_data)
    await box.start()
    try:
        policy = settings.policy().model_copy(update={"max_steps": 3})
        agent = ConciergeAgent(ScriptedLLM(lambda m, t: LLMReply(tool_calls=[tool_call("get_booking", id=f"c{len(m)}")])), box, policy, SessionContext("g001", "305"), settings.hostel_today, "Asha")
        reply = await agent.send("Keep checking my booking until my status changes.")
        out += ["## Step limit (max_steps = 3, a model that never stops calling tools)", "", *[f"- `{e['type']}` " + json.dumps({k: v for k, v in e.items() if k != 'type'}) for e in reply.events], "", f"**Agent ({reply.status}):** {reply.text}", ""]
    finally:
        await box.stop()
    target = ROOT / "traces" / "offline-pipeline-check.md"
    target.parent.mkdir(exist_ok=True)
    target.write_text("\n".join(out), encoding="utf-8")
    print(f"Saved {target}")


if __name__ == "__main__":
    asyncio.run(main())
