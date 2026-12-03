# Demo video script (2 to 3 minutes)

| Time | Do | Say |
| ---- | -- | --- |
| 0:00 | Open the web app, log in as Asha Verma (room 305) | "The app knows who the guest is; they never type an id or room." |
| 0:20 | Ask: "When is my checkout, and which room am I in?" | "A read-only tool runs with no approval." |
| 0:50 | Ask: "Check me out tomorrow at 7 am." | "The risky tool pauses. Nothing has changed yet." |
| 1:20 | Press Approve | "Only now the app creates a one-time token and the server makes the change." |
| 1:50 | In a terminal: `concierge-chat --guest g001 --max-steps 1 --prompt "When is my checkout, and which room am I in?"` | "The step limit stops the loop with a clear message." |
| 2:20 | Optional: ask for room 204 | "The server refuses another guest's room." |

Never open `.env` on camera.
