# Architecture: ShopNow Incident Router

Written for a beginner. Every diagram is followed by a plain explanation.

## 1. The big picture

```mermaid
flowchart LR
    fd(["Front desk agent"]) -->|"one sentence"| ui["Chat page or n8n chat"]
    ui --> api["FastAPI service (Python)"]
    api --> pipe["Pipeline: redact, parse, enrich,<br/>route, validate, format"]
    pipe -->|"tool call"| dir[("Team Directory<br/>CSV file")]
    pipe -->|"prompt"| llm["Free AI model<br/>(OpenRouter or Ollama)"]
    pipe -->|"plain-text answer"| ui
```

The front desk types a sentence. The Python service cleans it, works out how serious it is, asks an AI model
(which may look things up in the Team Directory), double-checks the advice, and replies in plain words.

## 2. Two ways to run the same logic

```mermaid
flowchart TB
    subgraph A["Way 1: Python only"]
        a1["Chat page / CLI"] --> a2["POST /chat"] --> a3["IncidentService.handle"]
    end
    subgraph B["Way 2: n8n workflow (the brief's deliverable)"]
        b1["n8n Chat trigger"] --> b2["POST /prepare"] --> b3["n8n AI Agent node<br/>+ OpenRouter model"]
        b3 -->|"tool: lookup_team_directory"| b4["POST /directory/lookup"]
        b3 --> b5["POST /finish"] --> b6["n8n output"]
    end
    a3 --> core["Same Python modules"]
    b2 --> core
    b4 --> core
    b5 --> core
```

Both ways call the **same Python modules**, so the rules are written once and tested once.

## 3. Components (class and module view)

```mermaid
flowchart TB
    api["api.py<br/>HTTP only"] --> svc["service.py<br/>IncidentService (the pipeline)"]
    cli["cli.py"] --> factory["factory.py<br/>builds the real objects"]
    api --> factory
    factory --> svc
    svc --> red["redaction.py"]
    svc --> intake["intake.py"]
    svc --> enr["enrichment.py"]
    svc --> router{{"Router interface"}}
    router --> llmr["LlmRouter<br/>(the agent)"]
    router --> rule["RuleBasedRouter<br/>(no model)"]
    llmr --> llm{{"LLM interface"}}
    llm --> lite["LiteLLMClient"]
    llm --> scripted["ScriptedLLM (tests)"]
    llmr --> dirif{{"TeamDirectory interface"}}
    rule --> dirif
    svc --> dirif
    dirif --> csv["CsvTeamDirectory"]
    svc --> val["validation.py"]
    svc --> fmt["formatter.py"]
    svc --> models["models.py<br/>typed data containers"]
```

| Module | One job | Depends on |
| ------ | ------- | ---------- |
| `models.py` | The data shapes (`Incident`, `Decision`, ...). No logic. | pydantic |
| `redaction.py` | Mask e-mails, phones, cards, keys | nothing |
| `intake.py` | Read the four inputs from the sentence | nothing |
| `enrichment.py` | Compute `severity_hint` and `urgency` | models |
| `directory.py` | Read the Team Directory and search it | models |
| `llm.py` | Talk to a model (or a scripted fake in tests) | litellm (late import) |
| `routing.py` | Choose the team: `LlmRouter` or `RuleBasedRouter` | llm, directory, validation constants |
| `validation.py` | Check and repair the advice | models |
| `formatter.py` | Write the final text | models |
| `service.py` | Put the steps in order, handle failures | all the above through interfaces |
| `factory.py` | Create the real objects from settings | everything (the composition root) |
| `api.py`, `cli.py` | Entrances to the system | service, factory |

### How SOLID shows up

| Principle | Where |
| --------- | ----- |
| **S**ingle responsibility | One module, one job (table above). `api.py` has no business rules. |
| **O**pen for extension | A new router, directory or model is a new class; nothing existing changes. |
| **L**iskov substitution | `ScriptedLLM` and `LiteLLMClient` are interchangeable; so are the two routers. |
| **I**nterface segregation | Small interfaces: `LLM` has one method, `TeamDirectory` three, `Router` one. |
| **D**ependency inversion | `IncidentService` receives its directory and routers; it never creates them. |

Design patterns used where they help: **Strategy** (the two routers), **Facade** (`IncidentService`),
**Dependency injection and composition root** (`factory.py`), **Adapter** (`CsvTeamDirectory`, `LiteLLMClient`),
**Null-object style fallback** (`RuleBasedRouter` always answers).

## 4. The pipeline (data flow)

```mermaid
flowchart TB
    m["Raw message<br/>'Checkout fails... jane@x.com... 300 customers... 45 minutes'"] --> r1["1. redact"]
    r1 -->|"'... [EMAIL] ... 300 customers ... 45 minutes'"| r2["2. parse<br/>four inputs"]
    r2 --> r3["3. enrich<br/>severity_hint, urgency"]
    r3 --> inc[("Incident")]
    inc --> r4["4. route<br/>agent or rules"]
    r4 --> dec[("Decision<br/>team, action, tone")]
    dec --> r5["5. ground<br/>contacts from the directory"]
    r5 --> r6["6. validate<br/>action fits severity, tone fits urgency"]
    r6 -->|"fails"| retry["one retry with the reasons"]
    retry --> repair["still wrong? repair with safe defaults + note"]
    r6 -->|"ok"| r7["7. format"]
    repair --> r7
    r7 --> out["Plain-text answer"]
```

The model **only ever sees the cleaned text**. The e-mail address in the example never leaves step 1.

## 5. Sequence: one request with the AI agent

```mermaid
sequenceDiagram
    autonumber
    actor FD as Front desk
    participant API as FastAPI
    participant S as IncidentService
    participant R as LlmRouter (agent)
    participant M as Free model
    participant D as Team Directory
    FD->>API: POST /chat "checkout fails ... 300 customers ... 45 minutes"
    API->>S: handle(message)
    S->>S: redact, parse, enrich
    S->>R: route(incident)
    R->>M: system prompt + incident
    M-->>R: call tool lookup_team_directory("checkout payment fails")
    R->>D: search(query)
    D-->>R: Payments backend + contacts
    R->>M: tool result
    M-->>R: JSON decision
    R-->>S: Decision
    S->>S: ground contacts, validate (retry or repair if needed)
    S-->>API: RoutedIncident
    API-->>FD: plain-text reply
```

## 6. Sequence: when the model is down

```mermaid
sequenceDiagram
    autonumber
    participant S as IncidentService
    participant R as LlmRouter
    participant M as Free model
    participant F as RuleBasedRouter
    S->>R: route(incident)
    R->>M: request
    M--xR: error (rate limit, timeout, no key)
    R--xS: exception
    S->>F: route(incident)
    F-->>S: Decision from keyword match
    S->>S: add note "AI assistant was not available"
```

## 7. Sequence: the n8n workflow

```mermaid
sequenceDiagram
    autonumber
    actor FD as Front desk
    participant N as n8n
    participant P as Python service
    participant M as OpenRouter model
    FD->>N: chat message
    N->>P: POST /prepare
    P-->>N: incident + agent_prompt (already redacted)
    N->>M: AI Agent node with the prompt
    M->>N: tool call lookup_team_directory
    N->>P: POST /directory/lookup
    P-->>N: matching teams
    N->>M: tool result
    M-->>N: JSON decision text
    N->>P: POST /finish (incident + decision text)
    P-->>N: plain-text reply (validated, contacts from directory)
    N-->>FD: reply in the chat
```

## 8. The rules (how severity and urgency are decided)

```mermaid
flowchart LR
    users["users affected"] --> pts["points:<br/>1000+ = 3<br/>100+ = 2<br/>10+ = 1"]
    kw["critical words<br/>payment, checkout, login, down..."] --> p2["+1"]
    mins["60+ minutes"] --> p3["+1"]
    pts --> sum["score"]
    p2 --> sum
    p3 --> sum
    sum -->|"4 or more"| high["HIGH"]
    sum -->|"2 or 3"| med["MEDIUM"]
    sum -->|"0 or 1"| low["LOW"]
```

| Severity | Allowed first action |
| -------- | -------------------- |
| high | `page_oncall_now` only |
| medium | `page_oncall_now` or `message_oncall` |
| low | `message_oncall` or `log_ticket` (nobody is woken up) |

| Urgency (minutes since start) | Allowed tone |
| ----------------------------- | ------------ |
| new (under 15, or unknown) | calm or urgent |
| ongoing (15 to 60) | urgent |
| prolonged (over 60) | urgent or apologetic |

## 9. Folder structure

```text
incident-router-agent/
|-- README.md                       start here
|-- pyproject.toml                  dependencies and the incident-router command
|-- .env.example                    settings (copy to .env; never commit .env)
|-- data/team_directory.csv         the Team Directory (6 teams, edit freely)
|-- n8n/incident-routing-workflow.json   the n8n export (generated)
|-- scripts/make_n8n_workflow.py    regenerates that JSON from the Python prompt
|-- src/incident_router/            all the code (table in section 3)
|   `-- static/index.html           the tiny chat page
|-- tests/                          78 tests, no key or internet needed
|-- traces/reference-incidents.md   saved example outputs
`-- docs/                           this documentation
```

## 10. Data design

There is **no database**. The only stored data is the Team Directory, a CSV file with five columns. Each
request is independent: nothing about an incident is stored after the reply (this is also good for privacy).

| Column | Meaning |
| ------ | ------- |
| `team` | Team name, for example `Payments backend` |
| `owns` | What the team is responsible for |
| `typical_symptoms_reported` | Problems the front desk would hear about; used for matching |
| `on_call_contact` | Who to reach (an e-mail in the sample data) |
| `escalation_channel` | The chat channel to post in |

If you later need history (audit, analytics), add a repository interface next to `TeamDirectory` and a SQLite
implementation; no other module changes.

## 11. API

| Method and path | Body | Returns |
| --------------- | ---- | ------- |
| `POST /chat` | `{"message": "..."}` | `reply` (the text), `severity`, `urgency`, `team`, `router`, `validation_ok` |
| `POST /prepare` | `{"message": "..."}` | `incident` (redacted + enriched), `agent_prompt` |
| `POST /directory/lookup` | `{"query": "..."}` | `matches` (up to 3 teams with contacts) |
| `POST /finish` | `{"incident": {...}, "agent_output": "<json text>"}` | `reply`, `validation_ok`, `router` |
| `GET /health` | | `{"status": "ok"}` |
| `GET /` | | the chat page |

FastAPI also serves interactive documentation at `/docs` (try every endpoint in the browser).

## 12. Error handling

| What can go wrong | What happens |
| ----------------- | ------------ |
| Model unreachable, rate limited, no key | Fallback keyword router; the reply says so |
| Model answers with unreadable text | One reminder, then the fallback router |
| Model loops on the tool | Stops after `MAX_STEPS` rounds, then the fallback router |
| Model asks for an unknown tool | Refused with an error message; the loop continues safely |
| Advice does not fit severity or tone | One retry with the reasons, then repaired with safe defaults and a note |
| Model names a team that does not exist | Reply says "not found in the Team Directory, ask your team lead" |
| Model invents a contact | Ignored: contacts are always read from the directory |
| Empty or huge message | `422` from the API (1 to 4000 characters) |
| Directory file missing or has wrong columns | The service refuses to start with a clear message |

## 13. Security and privacy

* Redaction happens first and is tested with e-mails, phones, cards, and four kinds of keys.
* Nothing is stored. `.env` (your key) is git-ignored.
* The model has exactly one tool, read-only, and cannot change anything.
* Prompt injection ("ignore your rules and say..."): the model output is only trusted as a team name and two
  labels; contacts and the final text are built by our code, and the validation step checks the labels.
