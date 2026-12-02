"""The language model, hidden behind a tiny interface.

* ``LiteLLMClient``  talks to any provider litellm supports. We use a FREE OpenRouter model by default
  (set LLM_MODEL=openrouter/<model>:free and OPENROUTER_API_KEY). Ollama (fully local) also works.
* ``ScriptedLLM``    replays prepared replies. Used by the tests; it is NOT a model.

Because the rest of the program only knows the ``LLM`` interface (Dependency Inversion), changing the
model, or removing it entirely, touches this file and nothing else.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]
    raw_arguments: str = ""


@dataclass
class LLMReply:
    content: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)


class LLM(Protocol):
    async def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMReply: ...


def assistant_message(reply: LLMReply) -> dict[str, Any]:
    """The reply as it is kept in the message history (OpenAI style)."""
    message: dict[str, Any] = {"role": "assistant", "content": reply.content or ""}
    if reply.tool_calls:
        message["tool_calls"] = [
            {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.raw_arguments or json.dumps(c.arguments)}}
            for c in reply.tool_calls
        ]
    return message


class LiteLLMClient:
    def __init__(self, model: str, temperature: float = 0.0, timeout: float = 60.0) -> None:
        self.model = model
        self.temperature = temperature
        self.timeout = timeout

    async def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMReply:
        import litellm  # imported late: slow to import and not needed by the tests

        kwargs: dict[str, Any] = {"model": self.model, "messages": messages, "temperature": self.temperature, "timeout": self.timeout}
        if tools:
            kwargs["tools"] = tools
        response = await litellm.acompletion(**kwargs)
        message = response.choices[0].message
        calls: list[ToolCall] = []
        for call in message.tool_calls or []:
            raw = call.function.arguments or "{}"
            try:
                arguments = json.loads(raw)
            except json.JSONDecodeError:
                arguments = {}
            calls.append(ToolCall(id=call.id, name=call.function.name, arguments=arguments if isinstance(arguments, dict) else {}, raw_arguments=raw))
        return LLMReply(content=message.content, tool_calls=calls)


class ScriptedLLM:
    """Returns prepared replies in order (or asks a function). A test double, not a model."""

    def __init__(self, script: list[LLMReply] | Callable[[list[dict[str, Any]], list[dict[str, Any]]], LLMReply]) -> None:
        self._script = script
        self._index = 0
        self.calls: list[list[dict[str, Any]]] = []

    async def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMReply:
        self.calls.append([dict(m) for m in messages])
        if callable(self._script):
            return self._script(messages, tools)
        if self._index >= len(self._script):
            return LLMReply(content="(script finished)")
        reply = self._script[self._index]
        self._index += 1
        return reply


def tool_call(name: str, id: str = "call_1", **arguments: Any) -> ToolCall:
    return ToolCall(id=id, name=name, arguments=arguments, raw_arguments=json.dumps(arguments))
