# Step by step: from nothing to a running incident router

Each step says **what to do**, **how**, **why**, and **what you should see**. Do them in order.
Commands are for Windows PowerShell or Git Bash; macOS/Linux differences are noted.

## Step 1. Install Python

* **What:** Python 3.11 or newer.
* **How:** download from <https://www.python.org/downloads/> (tick "Add python.exe to PATH"). Check:
  ```bash
  python --version
  ```
* **Why:** the whole program is Python.
* **Expect:** `Python 3.11.x` or higher (3.13 was used here).

## Step 2. Open the project folder

* **How:** `cd` into `ASSIGNMENT_6\incident-router-agent`.
* **Expect:** `dir` shows `pyproject.toml`, `src`, `tests`, `docs`, `data`, `n8n`.

## Step 3. Create a private Python environment

* **What:** a "virtual environment" is a folder holding this project's libraries so they do not mix with others.
* **How:**
  ```bash
  python -m venv .venv
  .venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
  ```
* **Expect:** your prompt starts with `(.venv)`.

## Step 4. Install the libraries

* **How:** `pip install -e ".[dev]"`
* **Why:** installs the project itself (the `-e` means "editable", so changes to the code take effect at once)
  plus FastAPI (web), uvicorn (web server), litellm (talks to AI models), pydantic (typed data), and pytest (tests).
* **Expect:** it ends with `Successfully installed ... incident-router-agent-0.1.0`.

## Step 5. Run the tests

* **How:** `pytest -q`
* **Why:** proves the program works before you add a model or a key.
* **Expect:** `78 passed`. No internet or key is needed because the AI is replaced by a scripted stand-in.

## Step 6. Try it with no AI at all

* **How:**
  ```bash
  incident-router --no-llm "Checkout fails with 'payment declined' for about 300 customers, started 45 minutes ago"
  ```
* **Why:** shows the pipeline (hide secrets, severity, directory) working by itself.
* **Expect:** a block starting `SEVERITY: MEDIUM`, `CONTACT: Payments backend`, with the e-mail and channel.

## Step 7. Get a free AI model (OpenRouter)

* **What:** OpenRouter is a service that lets you call many models with one key; some models are free.
* **How:**
  1. Go to <https://openrouter.ai> and sign up (no card needed).
  2. Open <https://openrouter.ai/keys> and create a key. Copy it.
  3. Open <https://openrouter.ai/models?q=free> and pick a free model that lists **tools** (tool calling). Note its name,
     for example `meta-llama/llama-3.3-70b-instruct:free`.
* **Why:** the "agent" needs a model that can decide to call the directory tool.
* **Expect:** a key that starts with `sk-or-`.
* **No account option:** install Ollama (<https://ollama.com>), run `ollama pull llama3.1`, and use `LLM_MODEL=ollama/llama3.1`.

## Step 8. Put the key in `.env`

* **How:**
  ```bash
  copy .env.example .env            # macOS/Linux: cp .env.example .env
  ```
  Open `.env` in a text editor and fill in:
  ```text
  LLM_MODEL=openrouter/meta-llama/llama-3.3-70b-instruct:free
  OPENROUTER_API_KEY=sk-or-...your key...
  ```
  The model name has the prefix `openrouter/` and then the model name from the website.
* **Why:** keys must never be in the code. `.env` is git-ignored so it is never uploaded.
* **Expect:** nothing printed. Do not share the file.

## Step 9. Run it with the AI agent

* **How:**
  ```bash
  incident-router "Customers cannot log in, error 503, thousands affected for 2 hours"
  ```
* **Expect:** `SEVERITY: HIGH`, `CONTACT: Accounts and login`, an action that says to call or page now.
  If you see `NOTE: The AI assistant was not available`, the model failed (see troubleshooting) and the
  keyword router answered instead. That is the safety net working, not a crash.

## Step 10. Save the reference outputs

* **How:** `incident-router --examples`
* **Why:** the submission needs sample outputs. This runs five incidents and writes `traces/reference-incidents.md`.
* **Expect:** five answers. The fifth (a coffee machine) correctly says no team matches.

## Step 11. Start the web page

* **How:** `uvicorn incident_router.api:app --port 8000`, then open <http://127.0.0.1:8000>.
* **Why:** a friendlier way for the front desk to use it, and the service the n8n workflow calls.
* **Expect:** a text box. Type a sentence and press the button. Also try <http://127.0.0.1:8000/docs> to see every endpoint.

## Step 12. (Brief deliverable) Use the n8n workflow

Follow [N8N-GUIDE.md](N8N-GUIDE.md). In short: run n8n for free, import
`n8n/incident-routing-workflow.json`, connect the OpenRouter credential, keep the Python service from step 11
running, open the chat and send the same sentence.

## Step 13. Record the demo

Follow [DEMO-SCRIPT.md](DEMO-SCRIPT.md).

## Changing things later

| I want to... | Do this |
| ------------ | ------- |
| Add or change a team | Edit `data/team_directory.csv` (keep the five column names). Restart the service. |
| Change what counts as "high" | Edit the constants at the top of `src/incident_router/enrichment.py`, then `pytest`. |
| Use another model | Change `LLM_MODEL` in `.env`. |
| Stop using any model | Set `USE_LLM=false` in `.env`. |
| Regenerate the n8n file after editing the prompt | `python scripts/make_n8n_workflow.py` |
