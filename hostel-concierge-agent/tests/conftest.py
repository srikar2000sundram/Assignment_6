from __future__ import annotations

import secrets
from datetime import date

import pytest

from concierge.agent import ConciergeAgent
from concierge.llm import LLM
from concierge.settings import Policy, get_settings
from concierge.toolbox import SessionContext, Toolbox

TODAY = date(2026, 11, 27)
ROOM_305 = SessionContext(guest_id="g001", room="305")  # Asha Verma, checked in, checks out 2026-11-28


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def toolbox():
    settings = get_settings()
    box = Toolbox(secrets.token_hex(16), TODAY, settings.hostel_data)
    await box.start()
    try:
        yield box
    finally:
        await box.stop()


@pytest.fixture
def make_agent(toolbox):
    def build(llm: LLM, context: SessionContext = ROOM_305, max_steps: int = 6, first_name: str = "Asha") -> ConciergeAgent:
        policy = get_settings().policy().model_copy(update={"max_steps": max_steps})
        assert isinstance(policy, Policy)
        return ConciergeAgent(llm, toolbox, policy, context, TODAY, first_name)

    return build
