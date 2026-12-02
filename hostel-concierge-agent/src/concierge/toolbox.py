"""The MCP *client* side: starts the hostel MCP server, lists its tools for the model, and calls them.

The app attaches the signed guest context to every call (as request metadata). The model sees the tools'
schemas, but never the context and never the approval token.
"""

from __future__ import annotations

import copy
import json
import os
import sys
from contextlib import AsyncExitStack
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from . import security

HIDDEN_FROM_MODEL = {"approval_token"}  # parameters only the app may fill in


@dataclass(frozen=True)
class SessionContext:
    """Who is logged in. Created by the app from the session, never from anything the guest types."""

    guest_id: str
    room: str

    def meta(self, secret: str) -> dict[str, str]:
        return {"guest_id": self.guest_id, "room": self.room, "sig": security.sign_context(secret, self.guest_id, self.room)}


class Toolbox:
    def __init__(self, secret: str, today: date, data_file: Path) -> None:
        self.secret = secret
        self._today = today
        self._data_file = data_file
        self._stack = AsyncExitStack()
        self._session: ClientSession | None = None
        self._model_tools: list[dict[str, Any]] = []

    async def start(self) -> None:
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "concierge.mcp_server"],
            # only what the server needs; the model API keys are NOT passed to it
            env={
                "HOSTEL_SECRET": self.secret,
                "HOSTEL_TODAY": self._today.isoformat(),
                "HOSTEL_DATA": str(self._data_file),
                "PYTHONPATH": os.pathsep.join(p for p in sys.path if p),
            },
        )
        read, write = await self._stack.enter_async_context(stdio_client(params))
        self._session = await self._stack.enter_async_context(ClientSession(read, write))
        await self._session.initialize()
        listed = await self._session.list_tools()
        self._model_tools = [self._to_model_tool(tool) for tool in listed.tools]

    async def stop(self) -> None:
        await self._stack.aclose()

    @staticmethod
    def _to_model_tool(tool: Any) -> dict[str, Any]:
        schema = copy.deepcopy(tool.inputSchema)
        for hidden in HIDDEN_FROM_MODEL:
            schema.get("properties", {}).pop(hidden, None)
            if hidden in schema.get("required", []):
                schema["required"].remove(hidden)
        schema.pop("title", None)
        return {"type": "function", "function": {"name": tool.name, "description": (tool.description or "").strip(), "parameters": schema}}

    def tools_for_model(self) -> list[dict[str, Any]]:
        return self._model_tools

    @property
    def tool_names(self) -> list[str]:
        return [t["function"]["name"] for t in self._model_tools]

    async def call(self, name: str, arguments: dict[str, Any], context: SessionContext) -> dict[str, Any]:
        assert self._session is not None, "Toolbox.start() was not called"
        result = await self._session.call_tool(name, arguments, meta=context.meta(self.secret))
        text = "".join(part.text for part in result.content if getattr(part, "type", "") == "text")
        if result.isError:
            return {"ok": False, "code": "tool_error", "message": text or "The tool failed."}
        try:
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else {"ok": True, "result": parsed}
        except json.JSONDecodeError:
            return {"ok": True, "result": text}
