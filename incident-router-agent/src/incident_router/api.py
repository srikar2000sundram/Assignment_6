"""FastAPI web layer. It only translates HTTP to the service and back; no business rules live here.

Endpoints
    POST /chat             the whole pipeline: a sentence in, the plain-language answer out
    POST /prepare          steps 1-2 only (redact, parse, enrich). Used by the n8n workflow
    POST /directory/lookup the Team Directory search. Used as the n8n agent's tool
    POST /finish           steps 4-6 for a decision made elsewhere (n8n agent). Used by the n8n workflow
    GET  /health           liveness check
    GET  /                 a tiny chat page
"""

from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .factory import build_service
from .formatter import format_reply
from .models import Incident
from .service import IncidentService

STATIC = Path(__file__).parent / "static"


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000, description="What the front desk knows, in one or two sentences")


class LookupRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)


class FinishRequest(BaseModel):
    incident: Incident
    agent_output: str = Field(description="The agent's answer text (a JSON object)")


def create_app(service: IncidentService | None = None) -> FastAPI:
    app = FastAPI(title="ShopNow Incident Router", version="0.1.0")
    holder: dict[str, IncidentService] = {}

    def get_service() -> IncidentService:
        if service is not None:
            return service
        if "s" not in holder:  # built on first use, so importing the module never needs a key
            holder["s"] = build_service()
        return holder["s"]

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/", response_class=HTMLResponse)
    def home() -> str:
        return (STATIC / "index.html").read_text(encoding="utf-8")

    @app.post("/chat")
    async def chat(body: ChatRequest, svc: IncidentService = Depends(get_service)) -> dict[str, object]:
        routed = await svc.handle(body.message)
        return {"reply": format_reply(routed), "severity": routed.incident.severity_hint, "urgency": routed.incident.urgency,
                "team": routed.decision.primary_team, "router": routed.router_used, "validation_ok": routed.validation.ok}

    @app.post("/prepare")
    def prepare(body: ChatRequest, svc: IncidentService = Depends(get_service)) -> dict[str, object]:
        from .routing import incident_prompt

        incident = svc.prepare(body.message)
        return {"incident": incident.model_dump(), "agent_prompt": incident_prompt(incident)}

    @app.post("/directory/lookup")
    def lookup(body: LookupRequest, svc: IncidentService = Depends(get_service)) -> dict[str, object]:
        matches = svc._directory.search(body.query, limit=3)  # noqa: SLF001 - same package
        return {"matches": [m.model_dump() for m in matches]}

    @app.post("/finish")
    async def finish(body: FinishRequest, svc: IncidentService = Depends(get_service)) -> dict[str, object]:
        routed = await svc.finish_from_agent_text(body.incident, body.agent_output)
        return {"reply": format_reply(routed), "validation_ok": routed.validation.ok, "router": routed.router_used}

    return app


app = create_app()
