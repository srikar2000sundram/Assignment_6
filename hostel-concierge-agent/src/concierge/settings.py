"""Configuration read from environment variables (and an optional .env file)."""

from __future__ import annotations

import json
from datetime import date
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]

load_dotenv(ROOT / ".env", override=False)  # so the provider API key in .env reaches litellm too


class Policy(BaseModel):
    """What the agent may do. Loaded from config/policy.json."""

    max_steps: int = Field(6, ge=1, le=50)
    read_only_tools: list[str] = []
    approval_required_tools: list[str] = []

    def kind(self, tool: str) -> str:
        if tool in self.approval_required_tools:
            return "approval"
        if tool in self.read_only_tools:
            return "read_only"
        return "unknown"  # deny by default


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_prefix="", extra="ignore")

    llm_model: str = "openrouter/meta-llama/llama-3.3-70b-instruct:free"  # a FREE OpenRouter model; any litellm model works (ollama/llama3.1 is fully local)
    hostel_today: date = date(2026, 11, 27)  # the mock "today" so the data and the prompts stay valid
    hostel_data: Path = ROOT / "data" / "guests.json"
    policy_file: Path = ROOT / "config" / "policy.json"
    max_steps_override: int | None = None  # set MAX_STEPS_OVERRIDE=2 to demonstrate the step limit

    def policy(self) -> Policy:
        policy = Policy.model_validate(json.loads(self.policy_file.read_text(encoding="utf-8")))
        if self.max_steps_override:
            policy = policy.model_copy(update={"max_steps": self.max_steps_override})
        return policy


@lru_cache
def get_settings() -> Settings:
    return Settings()
