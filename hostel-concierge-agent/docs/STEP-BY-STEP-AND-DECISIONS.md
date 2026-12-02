# Hostel Concierge: step by step, decisions and troubleshooting

## Part A. Step by step

### Step 1. Python
Install Python 3.11 or newer from <https://www.python.org/downloads/> (tick "Add to PATH"). Check `python --version`.

### Step 2. Environment and libraries
```bash
cd hostel-concierge-agent
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
```
This installs FastAPI and uvicorn (web), `mcp` (the Model Context Protocol library, pinned below version 2),
litellm (talks to models), pydantic (typed data), and pytest. It takes a few minutes the first time.
**Expect:** it ends with `Successfully installed ... hostel-concierge-agent-0.1.0`.

### Step 3. Run the tests (no key needed)
```bash
pytest -q
```
**Expect:** `38 passed` in about 1 to 2 minutes (each test starts the real MCP server). They use a scripted stand-in
for the model, so they prove the plumbing: tools, approval, step limit, access control.

### Step 4. See the whole pipeline without a model
```bash
python scripts/offline_pipeline_check.py
```
**Expect:** R1 to R4 and the step limit, printed and saved to `traces/offline-pipeline-check.md`.

### Step 5. Get a free model
Create a free key at <https://openrouter.ai/keys> (no card). Choose a free model that supports tools at
<https://openrouter.ai/models?q=free>. Copy `.env.example` to `.env` and fill in:
```text
LLM_MODEL=openrouter/meta-llama/llama-3.3-70b-instruct:free
OPENROUTER_API_KEY=sk-or-...
```
No account option: install Ollama, run `ollama pull llama3.1`, set `LLM_MODEL=ollama/llama3.1`.

### Step 6. Produce the reference outputs with the real model
```bash
concierge-chat --reference --approve yes
```
**Expect:** the four prompts R1 to R4 with the tool calls and replies, saved to `traces/reference-prompts.md`.
This is the file to submit. `--approve yes` automatically approves R2 so the file shows the full flow.

### Step 7. Chat yourself
Terminal: `concierge-chat --guest g001` (it asks you to approve or reject).
Web: `uvicorn concierge.api:app --port 8000`, open <http://127.0.0.1:8000>, pick **Asha Verma (room 305)**, chat, and
press the **Approve** button when asked.

### Step 8. Show the step limit (for the video)
```bash
concierge-chat --guest g001 --max-steps 2 --prompt "Keep checking my booking and tell me each time until it changes to checked-out."
```
**Expect:** it stops after two tool rounds with a clear message and changes nothing.

### Step 9. Record the 2 to 3 minute demo
1. R1 "When is my checkout, and which room am I in?" (no approval needed).
2. R2 "Check me out tomorrow at 7 am." Show the pause, press Approve, show the result.
3. The step-limit command above.
Optional: R3 (blocked) and R4 (out of scope).

## Part B. Decisions and alternatives

| Need | We chose | Why | Alternatives |
| ---- | -------- | --- | ------------ |
| Language and web | Python + FastAPI | Requested; small and clear | Flask, Django |
| Tool protocol | **MCP** (`mcp` library, stdio) | Required by the brief; tools are separate from the agent | Plain function calls (not MCP), HTTP tools |
| Model access | litellm + OpenRouter free models | One interface; free; switch models by changing a setting | OpenAI SDK, LangChain, Ollama directly |
| Agent loop | Own loop (`agent.py`) | The brief wants to see the loop, step limit and approval; 190 lines | LangGraph, CrewAI |
| Approval | Config file + pause in code + signed one-time token checked by the server | Not only the prompt; even a hijacked model cannot act | Prompt-only (unsafe), UI-only checks |
| Context | HMAC-signed context in MCP request metadata | The model cannot supply or change it | Pass ids as tool arguments (model could change them) |
| Memory | The message list for the session | Simple and what the brief asks | A database or vector store (overkill) |
| Data | JSON file | Required "plain file" | SQLite |
| Tests | pytest with a scripted model | Fast and repeatable | Calling a real model in tests (flaky, needs key) |

**Why the server also checks, not just the agent:** if the check lived only in the agent, any other program that
connected to the MCP server could skip it. The server verifies the signature and the one-time token itself.

## Part C. Troubleshooting

| Symptom | Fix |
| ------- | --- |
| `ModuleNotFoundError: mcp` | `pip install -e ".[dev]"`; the project needs `mcp` below version 2 |
| `ImportError ... FastMCP` | You installed mcp 2.x; run `pip install "mcp>=1.12,<2"` |
| Tests are slow | Normal: each starts the MCP server (1 to 2 minutes total) |
| `AuthenticationError` (401) | Wrong or missing `OPENROUTER_API_KEY` in `.env` |
| `RateLimitError` (429) | Free tier limit: wait, or choose another free model |
| `... does not support tools` | Choose a model whose OpenRouter page lists tools |
| The model asks for room or id | Make sure you are using the chat page logged in as a guest (the app supplies them) |
| "needs a time of day" | Give a time: "tomorrow at 7 am" (a date alone is refused on purpose) |
| Booking does not change after restart | Data is in memory; restarting resets it |
| Port 8000 busy | `uvicorn concierge.api:app --port 8001` |
