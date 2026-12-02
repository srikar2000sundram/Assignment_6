"""Step 6: the final answer, written for a non-technical front-desk agent (readable in under 30 seconds).

Plain text, short lines, no JSON. The most important thing (who to contact and what to do first) comes first.
"""

from __future__ import annotations

from .models import RoutedIncident, TeamEntry

_SEVERITY_LABEL = {"high": "HIGH", "medium": "MEDIUM", "low": "LOW"}
_URGENCY_TEXT = {"new": "just started", "ongoing": "has been going on for a while", "prolonged": "has been going on a long time"}


def _contact_lines(label: str, team: TeamEntry | None, name_if_missing: str) -> list[str]:
    if team is None:
        return [f"{label}: {name_if_missing} (not found in the Team Directory, ask your team lead)"]
    return [f"{label}: {team.team}", f"  On-call contact: {team.on_call_contact}", f"  Escalation channel: {team.escalation_channel}"]


def format_reply(routed: RoutedIncident) -> str:
    incident, decision = routed.incident, routed.decision
    lines = [
        f"SEVERITY: {_SEVERITY_LABEL[incident.severity_hint]}  ({_URGENCY_TEXT[incident.urgency]})",
        "",
        *_contact_lines("CONTACT", routed.primary, decision.primary_team),
    ]
    if decision.additional_team:
        lines += ["", *_contact_lines("ALSO TELL", routed.additional, decision.additional_team)]
    lines += ["", f"DO THIS FIRST: {decision.first_action}"]
    if decision.reason:
        lines.append(f"WHY: {decision.reason}")
    if incident.redacted_items:
        lines.append(f"PRIVACY: {incident.redacted_items} personal or secret item(s) were hidden before analysis.")
    for note in routed.notes:
        lines.append(f"NOTE: {note}")
    return "\n".join(lines)
