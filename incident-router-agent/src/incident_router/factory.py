"""Builds the real objects from the settings (the "composition root": the one place that knows every class)."""

from __future__ import annotations

from .directory import CsvTeamDirectory
from .llm import LiteLLMClient
from .routing import LlmRouter, RuleBasedRouter
from .service import IncidentService
from .settings import Settings, get_settings


def build_service(settings: Settings | None = None) -> IncidentService:
    settings = settings or get_settings()
    directory = CsvTeamDirectory(settings.team_directory)
    fallback = RuleBasedRouter(directory)
    primary = LlmRouter(LiteLLMClient(settings.llm_model), directory, settings.max_steps) if settings.use_llm else fallback
    return IncidentService(directory, primary, fallback)
