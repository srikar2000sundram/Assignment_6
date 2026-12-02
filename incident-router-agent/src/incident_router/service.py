"""The pipeline. This is the one place where the steps are put in order (a Facade over the small modules).

    message
      1. redact              hide emails, phones, tokens                    (redaction.py)
      2. parse + enrich      four inputs + severity_hint + urgency           (intake.py, enrichment.py)
      3. route               the agent (or the rule router) picks a team    (routing.py)
      4. ground              contacts come from the directory, never the model (directory.py)
      5. validate / repair   action fits severity, tone fits urgency        (validation.py)
      6. format              plain-language reply                            (formatter.py)

Every dependency (router, fallback, directory) is passed in, so tests can supply fakes (Dependency Inversion).
"""

from __future__ import annotations

import logging

from .directory import TeamDirectory
from .enrichment import enrich
from .formatter import format_reply
from .intake import parse_message
from .models import Decision, Incident, RoutedIncident
from .redaction import redact
from .routing import DecisionParseError, Router, parse_decision
from .validation import repair, validate

log = logging.getLogger("incident_router")


class IncidentService:
    def __init__(self, directory: TeamDirectory, primary_router: Router, fallback_router: Router) -> None:
        self._directory = directory
        self._primary = primary_router
        self._fallback = fallback_router

    # --- steps that do not need the model (also used by the n8n workflow) -------------------------------
    def prepare(self, message: str) -> Incident:
        """Steps 1 and 2: redact, parse and enrich. Nothing here can leak personal data onward."""
        cleaned = redact(message)
        return enrich(parse_message(cleaned.text), redacted_items=cleaned.count)

    def finish(self, incident: Incident, decision: Decision, router_used: str, notes: list[str] | None = None) -> RoutedIncident:
        """Steps 4 to 6 for a decision that already exists (from our router or from n8n's agent)."""
        notes = list(notes or [])
        report = validate(incident, decision)
        if not report.ok:
            decision = repair(incident, decision, report)
            notes.append("The first advice did not fit the severity or urgency, so it was adjusted by the safety check.")
        primary = self._directory.find(decision.primary_team)
        additional = self._directory.find(decision.additional_team) if decision.additional_team else None
        if primary is not None:
            decision = decision.model_copy(update={"primary_team": primary.team})
        if additional is not None:
            decision = decision.model_copy(update={"additional_team": additional.team})
        return RoutedIncident(
            incident=incident, decision=decision, primary=primary, additional=additional,
            validation=report, notes=notes, router_used=router_used,
        )

    async def finish_from_agent_text(self, incident: Incident, agent_text: str) -> RoutedIncident:
        """For callers that ran the agent elsewhere (n8n): read its JSON text, then finish. Falls back on bad text."""
        try:
            return self.finish(incident, parse_decision(agent_text), router_used="external-agent")
        except DecisionParseError as error:
            log.warning("external agent answer unreadable: %s", error)
            return await self._fallback_result(incident, "The assistant's answer could not be read, so a simple keyword match was used.")

    # --- the full run -------------------------------------------------------------------------------------
    async def handle(self, message: str) -> RoutedIncident:
        incident = self.prepare(message)
        try:
            decision = await self._primary.route(incident)
            routed = self.finish(incident, decision, self._primary.name)
            if not routed.validation.ok:  # one corrective retry with the reasons, then the repair already applied
                try:
                    retry = await self._primary.route(incident, feedback=" ".join(routed.validation.issues))
                    again = self.finish(incident, retry, self._primary.name)
                    if again.validation.ok:
                        return again
                except Exception as error:  # noqa: BLE001 - keep the repaired answer
                    log.warning("retry failed: %s", error)
            return routed
        except Exception as error:  # noqa: BLE001 - any model problem must not break the front desk
            log.warning("primary router failed (%s): %s", type(error).__name__, error)
            return await self._fallback_result(incident, "The AI assistant was not available, so a simple keyword match was used instead.")

    async def _fallback_result(self, incident: Incident, note: str) -> RoutedIncident:
        decision = await self._fallback.route(incident)
        return self.finish(incident, decision, self._fallback.name, notes=[note])

    async def reply(self, message: str) -> str:
        return format_reply(await self.handle(message))
