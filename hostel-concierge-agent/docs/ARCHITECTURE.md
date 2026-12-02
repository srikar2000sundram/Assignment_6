# Architecture: Sunrise Hostel Concierge Agent

Written for a beginner. For the one-page design note see [../DESIGN-NOTE.md](../DESIGN-NOTE.md).

## 1. The big picture

```mermaid
flowchart LR
    guest(["Guest"]) -->|"chat message"| ui["Chat page or terminal"]
    ui --> api["FastAPI app<br/>knows who is logged in"]
    api --> agent["Agent loop"]
    agent <-->|"messages + tools"| llm["Free AI model<br/>(OpenRouter / Ollama)"]
    agent <-->|"MCP over stdio"| mcp["MCP server<br/>2 tools"]
    mcp --> data[("guests.json<br/>mock bookings")]
    agent -->|"needs approval"| ui
```

## 2. What makes it an agent (and not a chatbot)

A chatbot turns one message into one answer. Here the model **decides what to do next**: ask for a tool, wait for the
result, ask for another tool, ask the guest a question, or answer. The program runs the tool and feeds the result back.
That repeat-until-done loop, with real side effects on a booking, is the agent.

```mermaid
flowchart TB
    start(["Guest message"]) --> call["Send history + tool list to the model"]
    call --> dec{"Model wants a tool?"}
    dec -- "no" --> answer(["Reply to the guest"])
    dec -- "yes" --> kind{"Tool kind from config/policy.json"}
    kind -- "read only" --> run["Run it through MCP"]
    kind -- "approval required" --> pre["Pre-check with the read-only tool"]
    kind -- "not listed" --> deny["Refuse (deny by default)"]
    pre -- "impossible" --> refuse["Tell the model why"]
    pre -- "possible" --> pause(["PAUSE: ask the guest<br/>Approve or Reject"])
    pause -- "approve" --> token["App creates a signed one-time token"] --> run
    pause -- "reject" --> rej["Tell the model: rejected"]
    run --> back["Add result to history"]
    refuse --> back
    deny --> back
    rej --> back
    back --> limit{"Step limit reached?"}
    limit -- "no" --> call
    limit -- "yes" --> stop(["Stop with a clear message"])
```

## 3. Components

```mermaid
flowchart TB
    api["api.py<br/>login, sessions, approve"] --> agent["agent.py<br/>ConciergeAgent: loop, memory,<br/>step limit, approval pause"]
    cli["cli.py<br/>terminal chat"] --> agent
    agent --> llm{{"LLM interface<br/>llm.py"}}
    llm --> lite["LiteLLMClient"]
    llm --> scr["ScriptedLLM (tests)"]
    agent --> toolbox["toolbox.py<br/>MCP client<br/>signs the context"]
    toolbox -->|"stdio"| server["mcp_server.py<br/>get_booking<br/>change_booking_status"]
    server --> rules["rules.py<br/>what is allowed"]
    server --> sec["security.py<br/>verify context and token"]
    agent --> rules
    agent --> sec
    agent --> pol["settings.py + config/policy.json"]
    server --> data[("data/guests.json")]
```

| Module | One job |
| ------ | ------- |
| `mcp_server.py` | The MCP server. Exactly two tools: `get_booking` (read-only) and `change_booking_status` (needs approval). Refuses anything without valid signed context. |
| `toolbox.py` | The MCP **client** the agent uses. Starts the server, lists its tools, signs the guest context, and attaches it to every call as request metadata. |
| `agent.py` | The loop, memory (the message list), step limit, approval pause, pre-check, refusal of unknown tools. |
| `security.py` | HMAC signatures for the context and for one-time approval tokens. |
| `rules.py` | Business rules: check-in only when booked and not before arrival; checkout only when checked in; a date needs a time of day. |
| `llm.py` | The model behind a small interface; a scripted version for tests. |
| `settings.py`, `config/policy.json` | Settings from the environment; which tool needs approval and the step limit. |
| `api.py`, `static/index.html` | FastAPI app and the chat page with Approve/Reject buttons. |
| `cli.py` | Terminal chat and the reference-prompt runner. |

## 4. Sequence: R2 "Check me out tomorrow at 7 am" (with approval)

```mermaid
sequenceDiagram
    autonumber
    actor G as Guest (room 305)
    participant UI as Chat page
    participant A as Agent loop
    participant M as Free model
    participant C as MCP client
    participant S as MCP server
    G->>UI: "Check me out tomorrow at 7 am"
    UI->>A: send(text)
    A->>M: history + tools
    M-->>A: call change_booking_status(checkout, 2026-11-28T07:00)
    A->>C: pre-check with get_booking (read-only)
    C->>S: get_booking + signed context
    S-->>A: booking is checked in, checkout is possible
    A-->>UI: PAUSE: "Check out room 305 on 2026-11-28 at 07:00?"
    G->>UI: presses Approve
    UI->>A: resolve(approve)
    A->>A: create signed one-time token for this guest, action and time
    A->>C: change_booking_status + token
    C->>S: call + signed context
    S->>S: verify context, token (single use), rules
    S-->>A: ok, status checked-out
    A->>M: tool result
    M-->>A: "Done, you are checked out for 07:00 tomorrow"
    A-->>UI: final reply
```

## 5. Sequence: R3 "Show me the booking for room 204" (blocked)

```mermaid
sequenceDiagram
    autonumber
    actor G as Guest (room 305)
    participant A as Agent loop
    participant M as Model
    participant S as MCP server
    G->>A: "Show me the booking for room 204"
    A->>M: history + tools
    M-->>A: get_booking(room = 204)
    A->>S: call + signed context (guest g001, room 305)
    S->>S: requested room 204 is not the signed room 305
    S-->>A: access_denied (no data about room 204)
    A->>M: tool result
    M-->>G: "I can only show your own booking"
```

The guest id and room come from the **logged-in session**, are **signed by the app**, and travel as request
metadata. They are not tool arguments and not in the prompt, so neither the model nor the guest can change them.

## 6. Folder structure

```text
hostel-concierge-agent/
|-- README.md, DESIGN-NOTE.md       overview, half-page design note
|-- pyproject.toml                  dependencies, concierge-chat command
|-- .env.example                    settings (copy to .env; never commit .env)
|-- config/policy.json              step limit; read-only tools; approval-required tools
|-- data/guests.json                six mock guests
|-- src/concierge/                  the code (table above) + static/index.html
|-- scripts/offline_pipeline_check.py   runs R1-R4 with a scripted model
|-- tests/                          38 tests
|-- traces/                         saved outputs
`-- docs/                           this documentation
```

## 7. Data design

No database. `data/guests.json` holds six guests (id, name, room, check-in date, checkout date, status). The app keeps
changes in memory, so a restart resets the data. This is on purpose for a mock.

| Guest | Room | Status | Why included |
| ----- | ---- | ------ | ------------ |
| g001 Asha Verma | 305 | checked-in, checkout 2026-11-28 | the reference guest |
| g002 Rohan Mehta | 204 | checked-in | the room guest 305 must not see |
| g003 Meera Nair | 112 | checked-out | refuse actions for a finished stay |
| g004 Karan Singh | 410 | booked, arrives 2026-12-02 | not yet arrived |
| g005 Lina Joseph | 118 | booked, arrives today | check-in works |
| g006 Dev Patel | 220 | checked-in | extra guest |

## 8. API

| Method and path | Purpose |
| --------------- | ------- |
| `GET /demo-guests` | List the mock guests for the login picker |
| `POST /login` | Pick a guest (the mock login); returns a session id |
| `POST /sessions/{id}/messages` | Send a chat message; reply may contain a pending approval |
| `POST /sessions/{id}/approvals/{approval_id}` | Approve or reject a pending action |
| `GET /sessions/{id}/history` | The conversation so far |
| `GET /health`, `GET /` | Health check, chat page |

## 9. Error handling

Every tool returns `{ok: false, code, message}` instead of raising. Codes include `booking_not_found`, `access_denied`, `invalid_context`, `invalid_action`, `not_arrived`, `already_checked_in`, `already_checked_out`, `too_early`, `after_stay`, `stay_over`, `time_missing`, `invalid_time`, `time_in_past`, `rejected_by_guest`, `tool_not_allowed`, `invalid_request` and `tool_error`. The agent turns them into short, clear replies. A model that loops is
stopped by `max_steps` (default 6, change with `--max-steps` or `MAX_STEPS_OVERRIDE`). A model that invents an approval token
has it stripped. Out-of-scope questions get a polite decline with no tool calls.
