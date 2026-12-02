"""Writes n8n/incident-routing-workflow.json. The agent prompt is imported from the Python code, so the
n8n agent and the Python agent always use the SAME instructions.  Run:  python scripts/make_n8n_workflow.py"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from incident_router.routing import SYSTEM_PROMPT  # noqa: E402

API = "http://host.docker.internal:8000"  # n8n in Docker reaching the Python service on your PC. Use http://localhost:8000 if n8n is not in Docker.
PREP, AGENT, TOOL, MODEL, FINISH, OUT = (
    "Redact and enrich (Python)", "Incident Routing Agent", "lookup_team_directory",
    "OpenRouter Chat Model", "Validate and format (Python)", "Final answer",
)

nodes = [
    {"parameters": {"options": {}}, "id": "n1", "name": "Chat input", "type": "@n8n/n8n-nodes-langchain.chatTrigger",
     "typeVersion": 1.1, "position": [0, 0], "webhookId": "incident-router-chat"},
    {"parameters": {"method": "POST", "url": f"{API}/prepare", "sendBody": True, "specifyBody": "json",
                    "jsonBody": "={{ JSON.stringify({ message: $json.chatInput }) }}", "options": {}},
     "id": "n2", "name": PREP, "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2, "position": [260, 0],
     "notes": "Step 2 and 3 of the brief: hides emails, phones and tokens, then works out severity_hint and urgency."},
    {"parameters": {"promptType": "define", "text": "={{ $json.agent_prompt }}", "options": {"systemMessage": SYSTEM_PROMPT, "maxIterations": 4}},
     "id": "n3", "name": AGENT, "type": "@n8n/n8n-nodes-langchain.agent", "typeVersion": 1.7, "position": [540, 0]},
    {"parameters": {"model": "meta-llama/llama-3.3-70b-instruct:free", "options": {"temperature": 0}},
     "id": "n4", "name": MODEL, "type": "@n8n/n8n-nodes-langchain.lmChatOpenRouter", "typeVersion": 1, "position": [500, 240],
     "credentials": {"openRouterApi": {"id": "REPLACE_ME", "name": "OpenRouter account"}}},
    {"parameters": {"toolDescription": "Look up which ShopNow team owns a kind of problem. Give a short description of the symptom, for example 'checkout fails at payment' or 'search shows no products'. Returns up to three teams with what they own, typical symptoms, the on-call contact and the escalation channel. Always call this before choosing a team.",
                    "method": "POST", "url": f"{API}/directory/lookup", "sendBody": True, "specifyBody": "json",
                    "jsonBody": "={ \"query\": \"{query}\" }",
                    "placeholderDefinitions": {"values": [{"name": "query", "description": "Short description of the problem", "type": "string"}]}},
     "id": "n5", "name": TOOL, "type": "@n8n/n8n-nodes-langchain.toolHttpRequest", "typeVersion": 1.1, "position": [700, 240]},
    {"parameters": {"method": "POST", "url": f"{API}/finish", "sendBody": True, "specifyBody": "json",
                    "jsonBody": f"={{{{ JSON.stringify({{ incident: $('{PREP}').item.json.incident, agent_output: $json.output }}) }}}}", "options": {}},
     "id": "n6", "name": FINISH, "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2, "position": [880, 0],
     "notes": "Step 5 and 6: checks the advice fits severity and urgency, takes contacts from the directory, writes the plain-language answer."},
    {"parameters": {"assignments": {"assignments": [{"id": "a1", "name": "output", "value": "={{ $json.reply }}", "type": "string"}]}, "options": {}},
     "id": "n7", "name": OUT, "type": "n8n-nodes-base.set", "typeVersion": 3.4, "position": [1140, 0]},
]
connections = {
    "Chat input": {"main": [[{"node": PREP, "type": "main", "index": 0}]]},
    PREP: {"main": [[{"node": AGENT, "type": "main", "index": 0}]]},
    MODEL: {"ai_languageModel": [[{"node": AGENT, "type": "ai_languageModel", "index": 0}]]},
    TOOL: {"ai_tool": [[{"node": AGENT, "type": "ai_tool", "index": 0}]]},
    AGENT: {"main": [[{"node": FINISH, "type": "main", "index": 0}]]},
    FINISH: {"main": [[{"node": OUT, "type": "main", "index": 0}]]},
}
workflow = {"name": "ShopNow Incident Routing Agent", "nodes": nodes, "connections": connections,
            "active": False, "settings": {"executionOrder": "v1"}, "pinData": {}}
out = ROOT / "n8n" / "incident-routing-workflow.json"
out.write_text(json.dumps(workflow, indent=2), encoding="utf-8")
print("wrote", out)
