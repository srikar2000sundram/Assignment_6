# Decisions: what we used, why, and what else you could use

## Technologies

| Need | We chose | Why (in plain words) | Alternatives | Cost of our choice |
| ---- | -------- | -------------------- | ------------ | ------------------ |
| Language | **Python 3.11+** | You asked for Python; readable; best AI library support | JavaScript, Go | Slower than Go (irrelevant here) |
| Web service | **FastAPI** | Small, fast, checks inputs automatically, writes `/docs` for free | Flask (simpler, no auto-validation), Django (heavy) | Needs an async mindset |
| Web server | **uvicorn** | The standard server for FastAPI | gunicorn + uvicorn workers for production | Single process by default |
| Typed data | **pydantic v2** | Rejects bad data early; self-documenting models | dataclasses (no validation), attrs | An extra library |
| Settings | **pydantic-settings + python-dotenv** | Reads `.env` and environment variables safely | plain `os.environ`, Dynaconf | |
| Talking to AI models | **litellm** | One call style for 100+ providers incl. OpenRouter and Ollama | the OpenAI SDK (OpenAI-style APIs only), LangChain (bigger, more concepts) | Heavy import (we import it late) |
| Model host | **OpenRouter free models** | Free, no card, many models, what your classmates used | Ollama (local, private, needs a strong PC), Groq or Google AI Studio free tiers | Free models can be slow or rate limited; names change |
| Agent loop | **Our own small loop** (`LlmRouter`) | About 40 lines; you can read every step; step limit built in | LangGraph, CrewAI, AutoGen | We maintain it ourselves |
| Directory | **CSV file** | Free, no sign-in, opens in any spreadsheet tool, easy to test | Google Sheet (matches the brief, needs OAuth), SQLite (overkill) | No live editing by non-technical staff |
| Redaction | **Regular expressions** | Free, instant, fully testable, no model needed | Microsoft Presidio (free, smarter, big install), an LLM (leaks the data first!) | Can miss odd formats; over-masks on purpose |
| Parsing the sentence | **Regular expressions** | Predictable; never invents numbers | Ask the LLM to extract fields (flexible, but can guess) | Less flexible with unusual wording |
| Severity and urgency | **Plain rules with named thresholds** | Easy to explain to a reviewer | A trained model (needs data), the LLM (not repeatable) | Thresholds are judgement calls |
| Validation | **Rules + one retry + repair** | Repeatable; the brief allows "simple logic" | A second LLM as judge (costs calls, can be wrong too) | Rules only know what we wrote |
| Workflow tool | **n8n (self-hosted, free)** | The brief requires an n8n JSON export | Node-RED, Apache Airflow, Zapier (paid) | n8n's Community Edition has limits (no shared credentials) |
| Public tunnel | **ngrok free** (only if n8n is in the cloud and needs to reach your PC) | Classmates used it | cloudflared tunnel (free), localtunnel | Free URLs change on restart |
| Tests | **pytest** (+ FastAPI TestClient) | Standard, short tests | unittest | |
| Diagrams | **Mermaid** in Markdown | Renders on GitHub; diagrams stay next to the text | draw.io, PlantUML | |

## Design decisions

### 1. The agent chooses the team; our code owns the facts
The brief says contacts must come from the sheet, "not from the agent's imagination". So the model returns only a
**team name and two labels**. The e-mail and channel are looked up by code from the directory (`finish` in
`service.py`). Even a model that invents `evil@attacker.test` cannot get it into the reply (there is a test).

### 2. A fallback that needs no model
Free models fail more often than paid ones. `RuleBasedRouter` always answers (keyword match), and the reply says
the AI was unavailable. The front desk is never left with an error during an incident.

### 3. Redact before anything else
The text is cleaned in step 1, so the model, the logs and n8n only ever hold masked text. If we parsed first or asked
the model to clean it, the secret would already have left.

### 4. Parse the sentence with rules, not with the model
The reviewer said "keep it simple chat input". A sentence is parsed with patterns for numbers, hours and quoted
errors. Missing facts stay `None` and the prompt says "not stated". The program never fills in a number.

### 5. Validate, retry once, then repair
Order of attempts: accept; if wrong, give the model the exact reasons and let it try again once; if still wrong,
replace only the wrong labels with the safe defaults and tell the user. This is a bounded process (no endless loops).

### 6. Why two projects share a design but not code
Task 1 (hostel) and Task 2 (incidents) both have a tool-calling loop, a step limit and a fallback idea, but they are
different products with different tools. Sharing a library would couple them for no gain, so each folder is
self-contained and can be submitted alone.

### 7. n8n as a thin shell
n8n runs JavaScript in Code nodes, not Python. Rather than duplicate the rules in two languages, the workflow calls the
Python service over HTTP for the deterministic steps and keeps the **AI Agent node** (with its tool and chat model)
inside n8n, which is what the brief assesses.

## Swapping the Team Directory for a Google Sheet

Create `GoogleSheetTeamDirectory` with the same three methods as `CsvTeamDirectory` (`all_teams`, `search`, `find`),
reading the sheet (for example through the free `gspread` library and a free Google service account), reuse the
search scoring by moving it into a shared helper, and change one line in `factory.py`. Nothing else changes, because
the rest of the program depends on the `TeamDirectory` interface.
