# Assignment 6: NAGP Agentic-AI (Band 2 - 3.1)

**GitHub:** <https://github.com/srikar2000sundram/Assignment_6>

Two tasks, each in its own self-contained folder. **Everything is free and open source and the logic is Python.**

| Task | Folder | What it is | Status |
| ---- | ------ | ---------- | ------ |
| 1. Hostel Concierge Agent | [`hostel-concierge-agent/`](hostel-concierge-agent/) | Single agent, MCP server with two tools, human approval enforced in code, context from the app | Built; 38 tests; run with a real free model (see `traces/`) |
| 2. Smart Incident Response Agent | [`incident-router-agent/`](incident-router-agent/) | Tells the front desk which team to contact and what to do first. Python service + n8n workflow | Built; 78 tests; n8n workflow run end to end |

The brief is the NAGP Agentic-AI assignment PDF (not stored in this repository).

## The free stack

| Piece | Tool | Cost |
| ----- | ---- | ---- |
| Language and web | Python, FastAPI, uvicorn | free, open source |
| AI model | OpenRouter free model (or Ollama locally) via litellm | free |
| Tool protocol (Task 1) | MCP Python library | free, open source |
| Workflow tool (Task 2) | n8n self-hosted (Community Edition) | free |
| Tunnel, only if needed | ngrok free tier or cloudflared | free |
| Tests, diagrams | pytest, Mermaid | free |

No paid service, subscription or API is required. A free model can be slow or rate limited; both projects handle that
(Task 2 falls back to a keyword router, Task 1 reports a clear error).

## Get started

1. Create a free key at <https://openrouter.ai/keys> and put it in `.env` in each project (copy `.env.example`).
2. Task 1: `cd hostel-concierge-agent`, then follow its README.
3. Task 2: `cd incident-router-agent`, follow `docs/STEP-BY-STEP.md`, then `docs/N8N-GUIDE.md`.

## How the two tasks work

```mermaid
flowchart TB
    subgraph T1["Task 1: Hostel Concierge"]
        g["Guest"] --> a["Agent loop (FastAPI)"] --> m["MCP server: two tools"]
        a -->|risky action| ok["Guest approves"] --> m
    end
    subgraph T2["Task 2: Incident Router"]
        f["Front desk"] --> red["Redact and enrich"] --> ag["AI agent + Team Directory"] --> v["Validate and format"]
    end
```

## Repository layout

```text
hostel-concierge-agent/   src, tests, config, data, traces, docs, scripts, DESIGN-NOTE.md
incident-router-agent/    src, tests, data, n8n, traces, docs, scripts
README.md                 this file
```

## What to submit

| Task 1 | Task 2 |
| ------ | ------ |
| Code and README | JSON export of the workflow (`n8n/incident-routing-workflow.json`, or your exported copy) |
| `data/guests.json` | Short demo video |
| `traces/reference-prompts.md` (from your real model) | `traces/reference-incidents.md` (optional, supports the video) |
| `DESIGN-NOTE.md` (half page) | |
| 2 to 3 minute demo video | |

## Documentation map

| Topic | Task 1 | Task 2 |
| ----- | ------ | ------ |
| Overview and quick start | `hostel-concierge-agent/README.md` | `incident-router-agent/README.md` |
| Architecture, diagrams, data, API, errors | `docs/ARCHITECTURE.md` | `docs/ARCHITECTURE.md` |
| Step by step, decisions, troubleshooting | `docs/STEP-BY-STEP-AND-DECISIONS.md` | `docs/STEP-BY-STEP.md`, `docs/DECISIONS.md`, `docs/TESTING-AND-TROUBLESHOOTING.md` |
| API and tool reference | `docs/API-AND-TOOLS-REFERENCE.md` | `docs/ARCHITECTURE.md` (section 11) |
| Testing | `docs/TESTING-AND-TROUBLESHOOTING.md` | `docs/TESTING-AND-TROUBLESHOOTING.md` |
| n8n and demo | `docs/DEMO-SCRIPT.md` | `docs/N8N-GUIDE.md`, `docs/DEMO-SCRIPT.md` |
