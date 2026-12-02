# Design note: Hostel Concierge Agent

**Why this is an agent and not a chatbot.** A chatbot turns one message into one answer. Here the model
chooses what to do next: it can ask for a tool (`get_booking`, `change_booking_status`), the program runs it,
the result goes back to the model, and the model decides whether to call another tool, ask the guest a
question or answer. That repeat-until-done cycle, driven by the model's own decisions and by real
side-effects on a booking, is what makes it an agent.

**Where the loop runs.** In the FastAPI app (`agent.py`, `ConciergeAgent._loop`), not in the model. The app
sends the conversation and the tool descriptions to the model, runs any tool the model asks for by calling the
MCP server as a client (`toolbox.py`), appends the result and calls the model again. A configured maximum
number of tool rounds per request (`max_steps`, default 6) ends the loop with a clear message, so a confused
model cannot loop forever or change anything on the way.

**How approval is enforced in code.** `config/policy.json` lists which tool needs approval. When the model
asks for such a tool, the loop does not run it: it first checks, using only the read-only tool, that the
request fits the booking (so nobody is asked to approve something impossible), then stores a pending request
and returns it to the guest. Only when the guest presses **Approve** does the app create a signed, one-time
token for exactly that guest, action and time, and pass it to the tool. The MCP server independently refuses
the change without a valid token. The model never sees the token (it is hidden from the tool schema and any
token the model invents is discarded), and the system prompt is not what protects the booking. A tool that is
in neither list is refused by default.

**Context from the app.** The guest id and room come from the logged-in session. The app signs them and
attaches them to every tool call as request metadata; they are not tool arguments and not in the prompt. If a
guest asks for room 204, the model may try, but the server compares the room with the signed context and
answers `access_denied`, with no data about the other room.

**Memory.** The full message history of the session is sent on every turn, so follow-ups such as "and what is
my room again?" work without any extra storage.
