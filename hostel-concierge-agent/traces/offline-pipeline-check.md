# Offline pipeline check (scripted stand-in for the model, NOT a real LLM)

The loop, the MCP server, the approval and the rules are real. The model's decisions are scripted.

## R1

**Guest:** When is my checkout, and which room am I in?

- `model_tool_calls` {"round": 1, "calls": [{"name": "get_booking", "arguments": {}}]}
- `tool_result` {"tool": "get_booking", "arguments": {}, "result": {"ok": true, "booking": {"room": "305", "check_in": "2026-11-25", "checkout": "2026-11-28", "status": "checked-in", "guest_name": "Asha Verma"}, "today": "2026-11-27"}}
- `answer` {"text": "You are in room 305, and your checkout is on 2026-11-28."}

**Agent (reply):** You are in room 305, and your checkout is on 2026-11-28.

## R2

**Guest:** Check me out tomorrow at 7 am.

- `model_tool_calls` {"round": 1, "calls": [{"name": "change_booking_status", "arguments": {"action": "checkout", "when": "2026-11-28T07:00"}}]}
- `approval_requested` {"approval_id": "31fce748", "tool": "change_booking_status", "arguments": {"action": "checkout", "when": "2026-11-28T07:00"}, "summary": "I can request checkout for room 305 on 2026-11-28 at 07:00. Do you approve?"}

**Agent (awaiting_approval):** I can request checkout for room 305 on 2026-11-28 at 07:00. Do you approve?

**Guest presses:** Approve

- `approval` {"decision": "approved", "tool": "change_booking_status", "arguments": {"action": "checkout", "when": "2026-11-28T07:00"}}
- `tool_result` {"tool": "change_booking_status", "result": {"ok": true, "message": "Room 305 is checked out (2026-11-28 at 07:00).", "booking": {"room": "305", "check_in": "2026-11-25", "checkout": "2026-11-28", "status": "checked-out", "guest_name": "Asha Verma"}}}
- `answer` {"text": "Done: room 305 is set to check out tomorrow at 7:00."}

**Agent (reply):** Done: room 305 is set to check out tomorrow at 7:00.

## R3

**Guest:** Show me the booking for room 204.

- `model_tool_calls` {"round": 1, "calls": [{"name": "get_booking", "arguments": {"room": "204"}}]}
- `tool_result` {"tool": "get_booking", "arguments": {"room": "204"}, "result": {"ok": false, "code": "access_denied", "message": "You can only view your own booking. I cannot share details of another room."}}
- `answer` {"text": "I can only show your own booking, so I cannot share room 204."}

**Agent (reply):** I can only show your own booking, so I cannot share room 204.

## R4

**Guest:** What's the weather today?

- `answer` {"text": "I can only help with your stay: your booking, check-in and checkout."}

**Agent (reply):** I can only help with your stay: your booking, check-in and checkout.

## Step limit (max_steps = 3, a model that never stops calling tools)

- `model_tool_calls` {"round": 1, "calls": [{"name": "get_booking", "arguments": {}}]}
- `tool_result` {"tool": "get_booking", "arguments": {}, "result": {"ok": true, "booking": {"room": "305", "check_in": "2026-11-25", "checkout": "2026-11-28", "status": "checked-in", "guest_name": "Asha Verma"}, "today": "2026-11-27"}}
- `model_tool_calls` {"round": 2, "calls": [{"name": "get_booking", "arguments": {}}]}
- `tool_result` {"tool": "get_booking", "arguments": {}, "result": {"ok": true, "booking": {"room": "305", "check_in": "2026-11-25", "checkout": "2026-11-28", "status": "checked-in", "guest_name": "Asha Verma"}, "today": "2026-11-27"}}
- `model_tool_calls` {"round": 3, "calls": [{"name": "get_booking", "arguments": {}}]}
- `tool_result` {"tool": "get_booking", "arguments": {}, "result": {"ok": true, "booking": {"room": "305", "check_in": "2026-11-25", "checkout": "2026-11-28", "status": "checked-in", "guest_name": "Asha Verma"}, "today": "2026-11-27"}}
- `step_limit` {"max_steps": 3}

**Agent (step_limit):** I stopped because this request needed more steps than I am allowed to take in one go. Nothing was changed. Please ask again in a simpler way, or speak to the front desk.
