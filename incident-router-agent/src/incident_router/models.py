"""The data that moves through the pipeline. Plain, typed containers: no logic lives here.

Reading order of a request:  text  ->  Incident  ->  Decision  ->  Team contact + ValidationReport  ->  reply text
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["low", "medium", "high"]
Urgency = Literal["new", "ongoing", "prolonged"]
ActionType = Literal["page_oncall_now", "message_oncall", "log_ticket"]
Tone = Literal["calm", "urgent", "apologetic"]


class Incident(BaseModel):
    """What the front desk told us, after personal details were hidden, plus what we worked out from it."""

    error_summary: str = Field(description="The report in plain language (already redacted)")
    specific_error: str | None = Field(None, description="Exact error text customers see, if any")
    users_affected: int | None = Field(None, description="Rough number of customers affected; None = not stated")
    minutes_since_start: int | None = Field(None, description="Minutes since the first report; None = not stated")
    severity_hint: Severity = "low"
    urgency: Urgency = "new"
    redacted_items: int = Field(0, description="How many personal or secret items were masked")


class TeamEntry(BaseModel):
    """One row of the Team Directory."""

    team: str
    owns: str
    typical_symptoms_reported: str
    on_call_contact: str
    escalation_channel: str


class Decision(BaseModel):
    """What the routing step decided. Contact details are NOT here: they are always read from the directory."""

    primary_team: str
    additional_team: str | None = None
    action_type: ActionType = "message_oncall"
    first_action: str
    tone: Tone = "calm"
    reason: str = ""


class ValidationReport(BaseModel):
    ok: bool
    issues: list[str] = Field(default_factory=list)


class RoutedIncident(BaseModel):
    """Everything the final answer is built from."""

    incident: Incident
    decision: Decision
    primary: TeamEntry | None
    additional: TeamEntry | None
    validation: ValidationReport
    notes: list[str] = Field(default_factory=list)
    router_used: str = "llm"
