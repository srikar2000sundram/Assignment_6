# Demo video script (Task 2, short: about 3 to 4 minutes)

Record your screen. Have these ready before you press record: the Python service running, n8n open with the
workflow imported and the OpenRouter credential connected.

| Time | Show | Say |
| ---- | ---- | --- |
| 0:00 | The workflow canvas in n8n | "This is the ShopNow incident routing agent. The front desk types what they know; the agent says which team to contact and what to do first." |
| 0:20 | Point along the nodes left to right | "Chat input, then a Python step that hides personal data and works out severity and urgency, then the AI agent with a Team Directory tool, then a validation step, then a plain-language answer." |
| 0:50 | Open the chat and send: `Customers say checkout fails with 'payment declined', about 300 customers, started 45 minutes ago. One wrote from jane.doe@example.com and card 4111 1111 1111 1111` | "I type one sentence like a front desk agent would, including a customer's e-mail and card number." |
| 1:20 | Show the answer | "Severity medium, contact Payments backend with the on-call address and channel, and one clear first action. No JSON, readable in seconds." |
| 1:40 | Open the **Redact and enrich** node output | "The e-mail and card are already replaced by [EMAIL] and [NUMBER] before the agent sees anything. The severity and urgency were derived here: 300 customers plus a payment problem gives medium; after an hour it becomes high." |
| 2:10 | Open the agent node run: show the tool call | "The agent called lookup_team_directory. The team and contact come from the directory file, not from the model's imagination." |
| 2:30 | Send: `Thousands of customers cannot log in, error 503, going on for 2 hours` | "A bigger, longer problem." |
| 2:50 | Show the answer: HIGH, call or page now | "High severity, so the action is to page now, and the tone is apologetic because it has run long. The validation step enforces this: it checks the action fits the severity and the tone fits the urgency." |
| 3:15 | Send: `The cafeteria coffee machine is broken` | "If nothing matches, it says so instead of guessing." |
| 3:30 | (Optional) Terminal: `pytest -q` showing 78 passed, and `incident-router --no-llm "..."` | "The same logic is written in Python with 78 tests, and it keeps working even with no AI model, using a keyword fallback." |
| 3:50 | End | "Everything is free and open source: n8n, OpenRouter's free model, Python, FastAPI." |

Tips: zoom the browser to 125 percent; close tabs with anything personal; do not show your API key (the credential
screen hides it, but avoid opening `.env` on camera).
