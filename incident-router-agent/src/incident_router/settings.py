"""Configuration from environment variables or a .env file. Nothing secret is stored in the code."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]

load_dotenv(ROOT / ".env", override=False)  # so OPENROUTER_API_KEY reaches litellm too


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_prefix="", extra="ignore")

    # A free OpenRouter model that supports tool calling. Free model names change: check https://openrouter.ai/models?q=free
    llm_model: str = "openrouter/meta-llama/llama-3.3-70b-instruct:free"
    use_llm: bool = True  # USE_LLM=false runs the rule based router only (no model, no key, no internet)
    team_directory: Path = ROOT / "data" / "team_directory.csv"
    max_steps: int = 4  # most tool rounds the agent may use for one incident


@lru_cache
def get_settings() -> Settings:
    return Settings()
