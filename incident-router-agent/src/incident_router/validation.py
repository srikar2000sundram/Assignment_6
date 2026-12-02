"""Decision validation (step 5 of the assignment): is the advice sensible for this incident?

Two checks, both plain rules (the brief allows "another LLM node or simple logic"; rules are free,
repeatable and explainable):

1. Does the FIRST ACTION fit the SEVERITY?
       high   -> must be 'page_oncall_now'  (call or page the on-call person immediately)
       medium -> 'page_oncall_now' or 'message_oncall'
       low    -> 'message_oncall' or 'log_ticket'   (do not wake anyone up for a small problem)
2. Does the TONE fit the URGENCY?
       new       -> 'calm' or 'urgent'      (do not alarm people about something that just started)
       ongoing   -> 'urgent'
       prolonged -> 'urgent' or 'apologetic' (customers have waited a long time)

``repair`` is the safety net: if the model still gets it wrong after one retry, we replace the faulty
parts with the safe defaults instead of showing wrong advice. The reply tells the user that this happened.
"""

from __future__ import annotations

from .models import ActionType, Decision, Incident, Tone, ValidationReport

ALLOWED_ACTIONS: dict[str, tuple[ActionType, ...]] = {
    "high": ("page_oncall_now",),
    "medium": ("page_oncall_now", "message_oncall"),
    "low": ("message_oncall", "log_ticket"),
}
ALLOWED_TONES: dict[str, tuple[Tone, ...]] = {
    "new": ("calm", "urgent"),
    "ongoing": ("urgent",),
    "prolonged": ("urgent", "apologetic"),
}
DEFAULT_ACTION: dict[str, ActionType] = {"high": "page_oncall_now", "medium": "message_oncall", "low": "log_ticket"}
DEFAULT_TONE: dict[str, Tone] = {"new": "calm", "ongoing": "urgent", "prolonged": "apologetic"}

ACTION_TEXT: dict[str, str] = {
    "page_oncall_now": "Call or page the on-call contact right now and give them the details below.",
    "message_oncall": "Send the details to the on-call contact and the escalation channel, and ask for an answer soon.",
    "log_ticket": "Log a ticket for the team and tell the customer it has been passed on. No need to call anyone.",
}


def validate(incident: Incident, decision: Decision) -> ValidationReport:
    issues: list[str] = []
    if decision.action_type not in ALLOWED_ACTIONS[incident.severity_hint]:
        issues.append(
            f"Action '{decision.action_type}' does not fit {incident.severity_hint} severity "
            f"(expected one of: {', '.join(ALLOWED_ACTIONS[incident.severity_hint])})."
        )
    if decision.tone not in ALLOWED_TONES[incident.urgency]:
        issues.append(
            f"Tone '{decision.tone}' does not fit {incident.urgency} urgency "
            f"(expected one of: {', '.join(ALLOWED_TONES[incident.urgency])})."
        )
    return ValidationReport(ok=not issues, issues=issues)


def repair(incident: Incident, decision: Decision, report: ValidationReport) -> Decision:
    """Replace only what failed the check with the safe default; keep the model's team choice and reason."""
    fixed = decision.model_copy()
    if fixed.action_type not in ALLOWED_ACTIONS[incident.severity_hint]:
        fixed.action_type = DEFAULT_ACTION[incident.severity_hint]
        fixed.first_action = ACTION_TEXT[fixed.action_type]
    if fixed.tone not in ALLOWED_TONES[incident.urgency]:
        fixed.tone = DEFAULT_TONE[incident.urgency]
    return fixed
