# Testing and troubleshooting

## Tests (no API key needed)

```bash
pytest -q        # 38 tests; about a minute because each starts the real MCP server
```

| File | What it covers |
| ---- | -------------- |
| `tests/test_rules_and_security.py` | Booking rules, signatures and approval tokens |
| `tests/test_mcp_server.py` | The two tools, access control, approval token checks |
| `tests/test_agent.py` | The loop, step limit, approval pause, memory |
| `tests/test_api.py` | The web API |

`python scripts/offline_pipeline_check.py` runs R1 to R4 with a scripted model. It proves the plumbing, not
the model's behaviour.

## Troubleshooting

| Problem | Cause | Fix |
| ------- | ----- | --- |
| `429 ... free-models-per-day` | OpenRouter free daily limit reached | Wait for the daily reset |
| Authentication error | Key missing or wrong | Put the key in `.env` (never commit it) |
| Model does not call tools | The model lacks tool calling | Choose a model that supports tools in `LLM_MODEL` |
| Answers differ between runs | Free models vary | Check the tool trace; the rules are enforced by code either way |
| Booking changed after an earlier run | State is in memory | Restart the app |
