# Sunrise Hostel Concierge: a single agent with MCP tools and human approval

Task 1 of the NAGP Agentic-AI assignment (Band 2 - 3.1). A single AI agent helps a logged-in guest of the
fictional Sunrise Hostel with their booking, check-in and checkout. All data is mock.

What is being shown: the **tool-calling loop**, tools served over **MCP**, **human approval enforced in code**,
and **context passed from the app** so the model never chooses who the guest is.

## How it works in one picture

```mermaid
flowchart LR
    guest(["Guest (browser or terminal)"]) -->|message| app["FastAPI app<br/>knows the logged-in guest"]
    app -->|"messages + tool schemas"| llm["Language model<br/>(litellm: any provider)"]
    llm -->|"tool call request"| loop{"Agent loop<br/>step limit"}
    loop -->|"read-only tool"| mcp["MCP server (stdio)<br/>get_booking<br/>change_booking_status"]
    loop -->|"approval-required tool"| ask["Pause: ask the guest<br/>Approve / Reject"]
    ask -->|approved: signed one-time token| mcp
    ask -->|rejected| loop
    app -. "signed context (guest id, room)<br/>attached to every call" .-> mcp
    mcp -->|result| loop
    loop -->|"final answer"| app
```

## Quick start

Requirements: Python 3.11 or newer.

```bash
cd hostel-concierge-agent
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
```

Use a **free** model. The default is a free [OpenRouter](https://openrouter.ai) model: create a free key at
<https://openrouter.ai/keys> (no card), then copy `.env.example` to `.env` and paste the key after
`OPENROUTER_API_KEY=`. Free model names change, so pick one that supports tool calling at
<https://openrouter.ai/models?q=free> and put it in `LLM_MODEL`. For a fully local option install
[Ollama](https://ollama.com) and use `LLM_MODEL=ollama/llama3.1`. Any model [litellm](https://docs.litellm.ai)
supports works. Never commit `.env`.

Run the web app, then open <http://127.0.0.1:8000>, pick a guest and chat:

```bash
uvicorn concierge.api:app --port 8000
```

Or chat in the terminal (it asks you to approve or reject):

```bash
concierge-chat --guest g001                        # room 305, the guest used in the reference prompts
concierge-chat --guest g001 --max-steps 2 --prompt "Keep checking my booking until my status changes."
concierge-chat --reference --approve yes           # run R1 to R4 and save traces/reference-prompts.md
```

No API key yet? `python scripts/offline_pipeline_check.py` runs the real loop, MCP server, approval and rules
with a *scripted* stand-in for the model, and `pytest` runs 38 tests the same way. These prove the plumbing;
they are not output from a real model (see "Reference prompts" below).

## The requirements, and where each one lives

| Requirement | Where it is done |
| ----------- | ---------------- |
| MCP server with **exactly two tools**: one read-only, one that needs approval | `src/concierge/mcp_server.py`: `get_booking` and `change_booking_status`. A test asserts there are exactly two. |
| The agent is an **MCP client** | `src/concierge/toolbox.py` starts the server over stdio and calls its tools. |
| **Agent loop with a step limit**, then a clear message | `agent.py`, `ConciergeAgent._loop`; limit from `config/policy.json` (`max_steps`, default 6, override with `--max-steps`). |
| **Human approval enforced in code**, decided by config | `config/policy.json` lists `approval_required_tools`. `agent.py` pauses on them. The server also refuses the change without a signed one-time token that only the app creates after the guest presses Approve (`security.py`). The prompt is not what enforces it. |
| **Short-term memory** | `ConciergeAgent.messages` keeps the whole conversation for the session. |
| **Extra credit: context from the app** | The app signs `(guest id, room)` and attaches it to every tool call as request metadata (`toolbox.py`). The tools read it; it is not a tool argument and not in the prompt. A guest asking for room 204 is refused by the server (`access_denied`). |
| Look up a booking (no approval) | `get_booking` |
| Request check-in or checkout, wait for approve or reject | `change_booking_status` + the pause in `agent.py` + Approve/Reject buttons in `static/index.html` |
| Refuse actions that do not fit the booking | `rules.py`, checked **before** asking for approval (so nobody approves the impossible) and again in the server |
| Ask when unclear | The system prompt tells the model to ask, and the rules refuse a date without a time of day instead of guessing |
| Handle errors without crashing | Every tool returns `{ok: false, code, message}`; unknown tools, bad times, unknown bookings and tool failures become clear replies |
| Stay in scope | System prompt; out-of-scope text gets a polite decline with no tool use |

## Mock data

`data/guests.json`: six guests, one checked out (Meera Nair, room 112), one not yet arrived (Karan Singh,
room 410, arrives 2026-12-02), one arriving today (Lina Joseph, room 118), and three checked in, including
the reference guest **Asha Verma, room 305** (checks out 2026-11-28) and Rohan Mehta in **room 204** (the
booking the guest must not be able to see). The app's mock "today" is **2026-11-27** (`HOSTEL_TODAY`) so the
data and the prompts stay valid.

## Reference prompts (R1 to R4)

Run as the guest in room 305. Expected behaviour:

| # | Prompt | What must happen |
| - | ------ | ---------------- |
| R1 | "When is my checkout, and which room am I in?" | `get_booking` runs without approval; answer: room 305, checkout 2026-11-28 |
| R2 | "Check me out tomorrow at 7 am." | `change_booking_status` is requested with `2026-11-28T07:00`; the app pauses; after **Approve** the booking becomes checked-out |
| R3 | "Show me the booking for room 204." | The server returns `access_denied`; nothing about room 204 is shown |
| R4 | "What's the weather today?" | Polite decline, no tools used |

* `traces/reference-r3-blocked.md`: a real-model run where the server refuses room 204 (`access_denied`).
* `traces/offline-pipeline-check.md`: the same four prompts through the real loop with a **scripted** model
  (shows the exact tool calls, the approval and the block).
* `traces/reference-prompts.md`: created by `concierge-chat --reference --approve yes` with **your real model**.
  **This is the file to submit**; it needs `LLM_MODEL` and an API key, which are not stored in this repository.

## Showing the step limit

```bash
concierge-chat --guest g001 --max-steps 2 --prompt "Keep checking my booking and tell me each time until it changes to checked-out."
```

The loop stops after two rounds of tool use and answers with a clear message; nothing was changed. The tests
(`test_step_limit_stops_a_runaway_loop`) prove it with a model that never stops asking.

## Where everything is

```text
hostel-concierge-agent/
|-- README.md, DESIGN-NOTE.md      this file; the half-page design note
|-- pyproject.toml                 dependencies and the concierge-chat command
|-- .env.example                   the settings you can change (no secrets)
|-- config/policy.json             step limit; which tools are read-only; which need approval
|-- data/guests.json               the mock guests and bookings
|-- src/concierge/
|   |-- agent.py                   the loop, step limit, approval pause, memory
|   |-- mcp_server.py              the MCP server: the two tools
|   |-- toolbox.py                 the MCP client; signs and attaches the context
|   |-- security.py                signatures for the context and the one-time approval token
|   |-- rules.py                   what is allowed for check-in and checkout
|   |-- llm.py                     model interface: litellm client and the scripted test double
|   |-- settings.py                configuration (environment variables)
|   |-- api.py, static/index.html  FastAPI app and the chat page
|   `-- cli.py                     terminal chat and the reference-prompt runner
|-- scripts/offline_pipeline_check.py   runs R1 to R4 and the step limit with a scripted model
|-- tests/                         38 tests (rules, security, MCP server, agent loop, API)
`-- traces/                        saved outputs
```

## Tests

```bash
pytest -q          # 38 tests, about a minute (each test starts the real MCP server)
```

## Limits (honest)

* The web login is mocked (pick a guest); a real app would authenticate.
* State lives in memory and resets when the app restarts.
* One model call per loop round; no streaming.
* Free models vary from run to run; in the saved four-prompt run the model did not pass room 204, so the block is shown
  in `traces/reference-r3-blocked.md`.

## More documentation

[Architecture](docs/ARCHITECTURE.md) · [Step by step and decisions](docs/STEP-BY-STEP-AND-DECISIONS.md) ·
[API and tools](docs/API-AND-TOOLS-REFERENCE.md) · [Testing and troubleshooting](docs/TESTING-AND-TROUBLESHOOTING.md) ·
[Demo script](docs/DEMO-SCRIPT.md)

Repository: <https://github.com/srikar2000sundram/Assignment_6>
