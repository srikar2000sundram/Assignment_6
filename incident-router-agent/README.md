# ShopNow Incident Router: which team should handle it, and what do I do first?

Task 2 of the NAGP Agentic-AI assignment (Band 2 - 3.1). ShopNow is a fictional online shop. Its front desk
support staff are usually the first to hear about a production problem, but they are not engineers, so incidents
get passed to the wrong team. This tool takes **one plain sentence** from the front desk and answers in plain
words:

```text
SEVERITY: HIGH  (has been going on a long time)

CONTACT: Accounts and login
  On-call contact: accounts-oncall@shopnow.example
  Escalation channel: #accounts-identity

DO THIS FIRST: Call or page the on-call contact right now and give them the details below.
WHY: Customers cannot sign in, which blocks every purchase.
PRIVACY: 1 personal or secret item(s) were hidden before analysis.
```

Everything is **free and open source**, and the logic is written in **Python**.

## What you get

| Deliverable in the brief | Where it is |
| ------------------------ | ----------- |
| JSON export of the n8n workflow | [`n8n/incident-routing-workflow.json`](n8n/incident-routing-workflow.json) (see [the n8n guide](docs/N8N-GUIDE.md)) |
| Short demo video | You record it; the script is in [docs/DEMO-SCRIPT.md](docs/DEMO-SCRIPT.md) |
| The same agent in plain Python (the "twin") | `src/incident_router/`, with 78 tests |

**Why two versions?** The brief asks for an n8n workflow, and you asked for everything to be Python-centric.
So the real logic (hiding secrets, parsing, severity, directory lookup, safety checks, formatting) is Python and
fully tested. The n8n workflow is a thin shell around it: it provides the chat box and the AI Agent node, and
calls the Python service for each step. You can also use the Python service on its own.

## How the brief's six steps map to the code

| Brief step | What we do | File |
| ---------- | ---------- | ---- |
| 1. Input collection (a simple chat sentence, confirmed by the reviewer) | Pull `error_summary`, `specific_error`, `users_affected`, `minutes_since_start` out of the sentence | `intake.py` |
| 2. Redact sensitive text | Mask e-mails, phone numbers, card numbers and key-like strings **before** the agent | `redaction.py` |
| 3. Context enrichment | Derive `severity_hint` (low, medium, high) and `urgency` (new, ongoing, prolonged) | `enrichment.py` |
| 4. Agent with a Team Directory tool | A model calls `lookup_team_directory`; contacts always come from the directory | `routing.py`, `directory.py` |
| 5. Decision validation | Does the action fit the severity, does the tone fit the urgency; one retry, then repair | `validation.py` |
| 6. Final output | Short plain-text answer, not JSON | `formatter.py` |

## Quick start (about 5 minutes)

Requirements: Python 3.11 or newer. Nothing else.

```bash
cd incident-router-agent
python -m venv .venv
.venv\Scripts\activate                 # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
```

**Try it with no model and no key at all** (keyword router):

```bash
incident-router --no-llm "Checkout fails with 'payment declined' for about 300 customers, started 45 minutes ago"
```

**Use a free AI model** (this is what makes it an agent):

1. Make a free key at <https://openrouter.ai/keys> (no card).
2. Copy `.env.example` to `.env` and paste the key after `OPENROUTER_API_KEY=`.
3. Run it:

```bash
incident-router "Customers cannot log in, error 503, thousands affected for 2 hours"
incident-router --examples          # runs five reference incidents, saves traces/reference-incidents.md
uvicorn incident_router.api:app --port 8000     # then open http://127.0.0.1:8000
```

**Tests** (no key needed, about a second): `pytest -q`

## Documentation

| Read this | To learn |
| --------- | -------- |
| [docs/STEP-BY-STEP.md](docs/STEP-BY-STEP.md) | Setup to final run, each step with what, how, why and the expected result |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Architecture, components, data flow, sequence diagrams, folder structure, data design, API, errors |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Every tool and design choice, why, and the alternatives |
| [docs/N8N-GUIDE.md](docs/N8N-GUIDE.md) | Run free n8n, import the workflow, connect OpenRouter, use ngrok |
| [docs/TESTING-AND-TROUBLESHOOTING.md](docs/TESTING-AND-TROUBLESHOOTING.md) | The tests, deployment, and fixes for common problems |
| [docs/DEMO-SCRIPT.md](docs/DEMO-SCRIPT.md) | What to say and show in the video |

## Honest limits

* The Team Directory is a CSV file (free, no Google account). The brief names a Google Sheet; swapping it in is
  one small class (see the decisions document).
* Severity thresholds are simple explainable defaults, not statistics.
* Free models can be slow or rate limited. When the model fails, the tool says so and falls back to the
  keyword router rather than showing an error.
* The n8n workflow file could not be run inside this development environment (no n8n installed here). It was
  generated from the same code and checked as valid JSON; follow the n8n guide to import and test it, and expect
  to re-pick the OpenRouter credential.
