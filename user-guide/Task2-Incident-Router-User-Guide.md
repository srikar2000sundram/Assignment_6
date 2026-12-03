# User Guide: ShopNow Incident Router (Task 2)

For front-desk staff. Describe a problem in plain words and it tells you **which team to contact** and
**what to do first**. Teams and contacts are made-up demo data. It does not send any message for you.

## What you need

* Python 3.11 or newer
* Optional: a free OpenRouter key from <https://openrouter.ai/keys>. Without a model, simple keyword matching is used.

## Set up (first time only)

Open a terminal in this submission folder and run:

```
cd incident-router-agent
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
copy .env.example .env
```

On macOS or Linux use `source .venv/bin/activate` and `cp .env.example .env`.

Open `.env` and paste your key after `OPENROUTER_API_KEY=`. No key? Set `USE_LLM=false` instead. Do not share this file.

## Start

```
uvicorn incident_router.api:app --port 8000
```

Keep the terminal open and go to <http://127.0.0.1:8000>. Press `Ctrl+C` to stop.

## Use it

1. Type what was reported. Say **what** is failing, **how many customers**, and **for how long**.
2. Press **Which team should handle this?**
3. Read the answer and follow it.

Example:

> Customers say checkout fails with "payment declined", about 300 customers, started 45 minutes ago.

Write the number before the word "customers", for example "thousands of customers". "Thousands affected" is not counted.

| In the answer | Meaning |
| ------------- | ------- |
| SEVERITY | How serious it is: low, medium or high |
| CONTACT | The team, its on-call contact and escalation channel |
| DO THIS FIRST | Your next action |
| WHY | The reason for that team |
| PRIVACY | Shown when personal or secret details were hidden |

## Optional: use it through n8n

The same tool can run as an n8n chat workflow. Start the Python service with `--host 0.0.0.0` added to the command,
then follow [the n8n guide](../incident-router-agent/docs/N8N-GUIDE.md).

## If something goes wrong

| Problem | What to do |
| ------- | ---------- |
| "Could not reach the service" | Check the terminal is still running |
| Slow answer | Free models can be slow; wait |
| The team looks wrong | Add more detail about what the customer saw, and try again |
| Port 8000 already in use | Stop the other program (the Task 1 app uses the same port) |
