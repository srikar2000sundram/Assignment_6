# Assignment 6: NAGP Agentic-AI (Band 2 - 3.1)

Two tasks, each in its own self-contained folder. **Everything is free and open source and the logic is Python.**

| Task | Folder | What it is | Status |
| ---- | ------ | ---------- | ------ |
| 1. Hostel Concierge Agent | [`hostel-concierge-agent/`](hostel-concierge-agent/) | Single agent, MCP server with two tools, human approval enforced in code, context from the app | Built, 38 tests pass; real-model outputs and video are yours to produce |
| 2. Smart Incident Response Agent | [`incident-router-agent/`](incident-router-agent/) | Tells the front desk which team to contact and what to do first. Python service + n8n workflow | Built, 78 tests pass; n8n import and video are yours to do |

The brief is `Assignment Band 2 & 3.1.pdf`.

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

## Do these in order

1. **One free key:** <https://openrouter.ai/keys>. Put it in `.env` in each project (copy `.env.example`).
2. **Task 1:** `cd hostel-concierge-agent`, follow `docs/STEP-BY-STEP-AND-DECISIONS.md`, run `concierge-chat --reference --approve yes`, record the 2 to 3 minute video.
3. **Task 2:** `cd incident-router-agent`, follow `docs/STEP-BY-STEP.md`, then `docs/N8N-GUIDE.md`, export the workflow JSON from n8n, record the video using `docs/DEMO-SCRIPT.md`.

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
| n8n and demo | | `docs/N8N-GUIDE.md`, `docs/DEMO-SCRIPT.md` |
