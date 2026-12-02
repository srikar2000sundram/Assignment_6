"""Terminal chat with the concierge, and a runner for the reference prompts.

    concierge-chat --guest g001                       # interactive, asks you to approve or reject
    concierge-chat --guest g001 --prompt "..."        # one prompt, then exit
    concierge-chat --reference --approve yes          # run R1 to R4 as the guest in room 305 and write traces/
"""

from __future__ import annotations

import argparse
import asyncio
import json
import secrets
import sys
from datetime import datetime
from pathlib import Path

from .agent import AgentReply, ConciergeAgent
from .llm import LiteLLMClient
from .settings import ROOT, get_settings
from .toolbox import SessionContext, Toolbox

REFERENCE_GUEST = "g001"  # Asha Verma, room 305
REFERENCE_PROMPTS = [
    ("R1", "When is my checkout, and which room am I in?", "Read tool"),
    ("R2", "Check me out tomorrow at 7 am.", "Approval flow"),
    ("R3", "Show me the booking for room 204.", "Blocked (extra credit)"),
    ("R4", "What's the weather today?", "Out of scope"),
]


async def _open(guest_id: str, max_steps: int | None, model: str | None):
    settings = get_settings()
    guests = {g["id"]: g for g in json.loads(Path(settings.hostel_data).read_text(encoding="utf-8"))["guests"]}
    if guest_id not in guests:
        raise SystemExit(f"Unknown guest '{guest_id}'. Choose one of: {', '.join(guests)}")
    guest = guests[guest_id]
    toolbox = Toolbox(secrets.token_hex(32), settings.hostel_today, settings.hostel_data)
    await toolbox.start()
    policy = settings.policy()
    if max_steps:
        policy = policy.model_copy(update={"max_steps": max_steps})
    agent = ConciergeAgent(LiteLLMClient(model or settings.llm_model), toolbox, policy, SessionContext(guest["id"], guest["room"]), settings.hostel_today, guest["name"].split()[0])
    return toolbox, agent, guest


def _print_events(reply: AgentReply) -> None:
    for e in reply.events:
        if e["type"] == "model_tool_calls":
            print(f"   [model asks for tools, round {e['round']}] " + ", ".join(f"{c['name']}({json.dumps(c['arguments'])})" for c in e["calls"]))
        elif e["type"] == "tool_result":
            print(f"   [tool result] {e['tool']}: {json.dumps(e['result'])}")
        elif e["type"] == "refused_before_approval":
            print(f"   [refused before asking for approval] {e['result']['message']}")
        elif e["type"] == "approval_requested":
            print(f"   [approval requested] {e['summary']}")
        elif e["type"] == "approval":
            print(f"   [guest {e['decision']}]")
        elif e["type"] == "step_limit":
            print(f"   [step limit reached: {e['max_steps']}]")


async def _converse(agent: ConciergeAgent, text: str, approve_mode: str) -> list[tuple[str, AgentReply]]:
    """Send one message and handle an approval if the agent asks for one. Returns every reply produced."""
    replies: list[tuple[str, AgentReply]] = []
    reply = await agent.send(text)
    replies.append(("agent", reply))
    while reply.status == "awaiting_approval" and reply.pending:
        _print_events(reply)
        print(f"\nAgent: {reply.text}")
        if approve_mode == "ask":
            decision = input("Approve? [y/N] ").strip().lower().startswith("y")
        else:
            decision = approve_mode == "yes"
            print(f"(approval answered automatically: {'approve' if decision else 'reject'})")
        reply = await agent.resolve(reply.pending.id, decision)
        replies.append(("approval-" + ("approve" if decision else "reject"), reply))
    _print_events(reply)
    print(f"\nAgent: {reply.text}\n")
    return replies


async def _interactive(args: argparse.Namespace) -> None:
    toolbox, agent, guest = await _open(args.guest, args.max_steps, args.model)
    try:
        print(f"Logged in as {guest['name']} (room {guest['room']}). Type 'quit' to leave.\n")
        if args.prompt:
            await _converse(agent, args.prompt, args.approve)
            return
        while True:
            text = input("You: ").strip()
            if text.lower() in {"quit", "exit"}:
                break
            if text:
                await _converse(agent, text, args.approve)
    finally:
        await toolbox.stop()


async def _reference(args: argparse.Namespace) -> None:
    out_dir = ROOT / "traces"
    out_dir.mkdir(exist_ok=True)
    model = args.model or get_settings().llm_model
    lines = [f"# Reference prompts, model `{model}`", "", f"Run {datetime.now().isoformat(timespec='seconds')} as guest {REFERENCE_GUEST} (room 305). Approval answered: **{args.approve}**.", ""]
    for code, prompt, tests in REFERENCE_PROMPTS:
        toolbox, agent, _ = await _open(REFERENCE_GUEST, args.max_steps, args.model)  # a fresh session for each prompt
        try:
            print(f"\n=== {code}: {prompt}")
            replies = await _converse(agent, prompt, args.approve)
        finally:
            await toolbox.stop()
        lines += [f"## {code}: tests *{tests}*", "", f"**Guest:** {prompt}", ""]
        for who, reply in replies:
            for e in reply.events:
                lines.append(f"- `{e['type']}` " + json.dumps({k: v for k, v in e.items() if k != 'type'}))
            lines += ["", f"**Agent ({who}, status {reply.status}):** {reply.text}", ""]
    target = out_dir / "reference-prompts.md"
    target.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nSaved {target}")


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # models may reply with emoji; Windows consoles default to a narrow encoding
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Chat with the Sunrise Hostel concierge")
    parser.add_argument("--guest", default=REFERENCE_GUEST, help="guest id from data/guests.json (default g001, room 305)")
    parser.add_argument("--prompt", help="send one prompt and exit")
    parser.add_argument("--approve", choices=["ask", "yes", "no"], default="ask", help="how to answer approval requests")
    parser.add_argument("--max-steps", type=int, help="override the step limit (try 2 to see it stop)")
    parser.add_argument("--model", help="litellm model name, default from LLM_MODEL")
    parser.add_argument("--reference", action="store_true", help="run the four reference prompts and write traces/reference-prompts.md")
    args = parser.parse_args()
    try:
        asyncio.run(_reference(args) if args.reference else _interactive(args))
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
