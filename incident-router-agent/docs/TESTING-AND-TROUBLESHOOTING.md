# Testing, deployment and troubleshooting

## What the tests cover (78 tests, about one second, no key or internet)

| File | What it proves |
| ---- | -------------- |
| `tests/test_pure_steps.py` | Redaction (10 secret shapes plus harmless numbers kept), parsing of users and minutes, the exact severity and urgency thresholds, directory search for each of the 6 teams, an unrelated problem matches no team, a bad CSV is rejected, validation rules and repair |
| `tests/test_agent_service_api.py` | The agent calls the directory then answers; the model never sees `jane@example.com`; an invented contact is ignored; unknown team is reported honestly; one retry on wrong advice; repair when the retry fails; step limit then fallback; model error then fallback; garbage answer then fallback; unknown tool refused; the web endpoints including the n8n ones |

Run them: `pytest -q`. One file: `pytest tests/test_pure_steps.py -q`. One test: `pytest -k severity -q`.

**What the tests cannot prove:** that a real free model chooses well. For that, run `incident-router --examples`
with your key and read `traces/reference-incidents.md`. The scripted tests prove the plumbing around the model.

### Why a scripted model?
A real model gives slightly different answers each time and needs internet. `ScriptedLLM` returns prepared answers,
so tests are fast and never flaky, and we can force failures (timeouts, loops, garbage) that a real model rarely produces.

## Deployment (free options)

| Where | How | Notes |
| ----- | --- | ----- |
| Your laptop (demo) | `uvicorn incident_router.api:app --port 8000` | Enough for the assignment |
| Docker | Write a 6 line Dockerfile: `FROM python:3.12-slim`, `COPY . /app`, `RUN pip install /app`, `CMD uvicorn incident_router.api:app --host 0.0.0.0 --port 8000` | Pass the key with `-e OPENROUTER_API_KEY=...`, never bake it in |
| Free cloud tiers | Render or Hugging Face Spaces can host a small FastAPI app free (with sleeping and limits) | Set the key as a secret in their dashboard |

Production hardening list (not needed for the assignment): put it behind HTTPS, add a login to `/chat`, rate limit,
log incident ids (not text), run several workers, load the directory from the shared team sheet.

## Configuration reference

| Setting | Default | Meaning |
| ------- | ------- | ------- |
| `LLM_MODEL` | `openrouter/meta-llama/llama-3.3-70b-instruct:free` | Any litellm model name |
| `OPENROUTER_API_KEY` | (empty) | Your free key |
| `USE_LLM` | `true` | `false` runs the keyword router only |
| `TEAM_DIRECTORY` | `data/team_directory.csv` | Path to the directory CSV |
| `MAX_STEPS` | `4` | Most tool rounds the agent may use |

## Troubleshooting

| Symptom | Likely cause | Fix |
| ------- | ------------ | --- |
| `incident-router: command not found` | The environment is not active or install skipped | Activate `.venv`, run `pip install -e ".[dev]"` |
| `ModuleNotFoundError: incident_router` when running pytest | Not installed | `pip install -e ".[dev]"` (tests also work with `PYTHONPATH=src`) |
| Reply says "AI assistant was not available" | Missing or wrong key, rate limit, model name changed or has no tool support | Check `.env`; run with `LLM_MODEL=openrouter/openai/gpt-oss-20b:free` or another free model that lists tools; read the server log line `primary router failed (...)` for the reason |
| `AuthenticationError` / 401 | Key wrong or has spaces | Re-copy it, no quotes |
| `RateLimitError` / 429 | Free tier limit | Wait a minute, try another free model |
| `litellm.BadRequestError ... tools` | The model does not support tool calling | Choose a model whose page lists "tools" |
| Answers are right but always "keyword" style | `USE_LLM=false` is set, or the model keeps failing | Check `.env` |
| `ValueError: Team directory ... missing columns` | CSV headers edited | Restore the 5 headers exactly: team, owns, typical_symptoms_reported, on_call_contact, escalation_channel |
| A real problem maps to "Unknown" | The directory has no words that match | Add words to that team's `typical_symptoms_reported` |
| A phone number or ID was not masked | Unusual format | Add a pattern in `redaction.py` and a test (the rules are in one short file) |
| Port 8000 busy | Another program | Use `--port 8001` and change the URL in n8n |
| Windows: `.venv\Scripts\activate` blocked | PowerShell policy | Use `.venv\Scripts\activate.bat` in cmd, or `Set-ExecutionPolicy -Scope Process RemoteSigned` |
| Mermaid diagrams show as code | Viewer does not render Mermaid | View on GitHub, or use VS Code with a Mermaid preview extension |
