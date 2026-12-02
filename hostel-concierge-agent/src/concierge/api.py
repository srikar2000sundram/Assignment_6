"""The web app (FastAPI). It plays the role of "the app that knows who is logged in".

Login is mocked: ``POST /login`` with a guest id stands in for a real login. From then on the guest id and room
come from the *session*, never from the chat text. Run it with:

    uvicorn concierge.api:app --reload      # then open http://127.0.0.1:8000
"""

from __future__ import annotations

import json
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .agent import AgentReply, ConciergeAgent
from .llm import LLM, LiteLLMClient
from .settings import Settings, get_settings
from .toolbox import SessionContext, Toolbox

STATIC = Path(__file__).parent / "static"


class LoginRequest(BaseModel):
    guest_id: str = Field(examples=["g001"])


class MessageRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class ApprovalRequest(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")


def _reply_json(reply: AgentReply) -> dict[str, Any]:
    return {
        "status": reply.status,
        "text": reply.text,
        "pending": None if reply.pending is None else {"id": reply.pending.id, "tool": reply.pending.tool, "arguments": reply.pending.arguments, "summary": reply.pending.summary},
        "trace": reply.events,
    }


def create_app(llm: LLM | None = None, settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        secret = secrets.token_hex(32)  # shared by this app and its MCP server; the model never sees it
        toolbox = Toolbox(secret=secret, today=settings.hostel_today, data_file=settings.hostel_data)
        await toolbox.start()
        app.state.toolbox = toolbox
        app.state.llm = llm or LiteLLMClient(settings.llm_model)
        app.state.sessions = {}
        app.state.guests = {g["id"]: g for g in json.loads(Path(settings.hostel_data).read_text(encoding="utf-8"))["guests"]}
        try:
            yield
        finally:
            await toolbox.stop()

    app = FastAPI(title="Sunrise Hostel Concierge", version="0.1.0", lifespan=lifespan)

    def agent_for(session_id: str) -> ConciergeAgent:
        agent = app.state.sessions.get(session_id)
        if agent is None:
            raise HTTPException(404, "Unknown session. Log in again.")
        return agent

    @app.get("/", include_in_schema=False)
    async def home() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok", "tools": app.state.toolbox.tool_names, "model": settings.llm_model, "max_steps": settings.policy().max_steps}

    @app.get("/demo-guests")
    async def demo_guests() -> list[dict[str, str]]:
        """Only so the demo page can offer a 'log in as' list. A real app would not expose this."""
        return [{"id": g["id"], "name": g["name"], "room": g["room"], "status": g["status"]} for g in app.state.guests.values()]

    @app.post("/login")
    async def login(body: LoginRequest) -> dict[str, str]:
        guest = app.state.guests.get(body.guest_id)
        if guest is None:
            raise HTTPException(404, "No such guest.")
        session_id = secrets.token_urlsafe(12)
        app.state.sessions[session_id] = ConciergeAgent(
            llm=app.state.llm,
            toolbox=app.state.toolbox,
            policy=settings.policy(),
            context=SessionContext(guest_id=guest["id"], room=guest["room"]),
            today=settings.hostel_today,
            first_name=guest["name"].split()[0],
        )
        return {"session_id": session_id, "guest_name": guest["name"], "room": guest["room"]}

    @app.post("/sessions/{session_id}/messages")
    async def message(session_id: str, body: MessageRequest) -> dict[str, Any]:
        return _reply_json(await agent_for(session_id).send(body.text))

    @app.post("/sessions/{session_id}/approvals/{approval_id}")
    async def approval(session_id: str, approval_id: str, body: ApprovalRequest) -> dict[str, Any]:
        return _reply_json(await agent_for(session_id).resolve(approval_id, body.decision == "approve"))

    @app.get("/sessions/{session_id}/history")
    async def history(session_id: str) -> list[dict[str, Any]]:
        agent = agent_for(session_id)
        return [m for m in agent.messages if m["role"] in ("user", "assistant") and m.get("content")]

    return app


app = create_app()  # `uvicorn concierge.api:app`
