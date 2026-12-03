# User Guide: Sunrise Hostel Concierge (Task 1)

A chat assistant for hostel guests. It shows your booking and can check you in or out, **only after you approve**.
All guests and bookings are made-up demo data.

## What you need

* Python 3.11 or newer
* A free OpenRouter key from <https://openrouter.ai/keys>

## Set up (first time only)

Open a terminal in this submission folder and run:

```
cd hostel-concierge-agent
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
copy .env.example .env
```

On macOS or Linux use `source .venv/bin/activate` and `cp .env.example .env`.

Open `.env` in a text editor and paste your key after `OPENROUTER_API_KEY=`. Do not share this file.

## Start

```
uvicorn concierge.api:app --port 8000
```

Keep the terminal open and go to <http://127.0.0.1:8000>. Next time, only `cd`, activate and this command are needed.
Press `Ctrl+C` to stop.

## Use it

1. Pick a guest from the list and press **Log in**. Start with Asha Verma, room 305.
2. Type a message and press **Send**.
3. For a check-in or checkout, an **Approval needed** box appears. Read it, then press **Approve** or **Reject**.
   Nothing changes unless you approve.
4. The panel **What the agent did** shows the steps behind the last answer.

## Things to try

| Type this | What should happen |
| --------- | ------------------ |
| When is my checkout, and which room am I in? | Shows your room and checkout date |
| Check me out tomorrow at 7 am. | Asks for your approval first |
| Show me the booking for room 204. | You cannot see another guest's booking |
| What's the weather today? | Politely declines |

The free model can word answers differently, or not attempt the room 204 lookup at all.

## If something goes wrong

| Problem | What to do |
| ------- | ---------- |
| An error about the model or key | Check the key in `.env`, then restart |
| Slow, or "rate limit" | Wait and try again; free models have limits |
| Port 8000 already in use | Stop the other program (the Task 2 service uses the same port) or use `--port 8001` |
| Booking is back to its old state | Normal: data resets when the app restarts |
