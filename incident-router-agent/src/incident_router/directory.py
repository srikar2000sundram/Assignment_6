"""The Team Directory: who owns which kind of problem, and how to reach them.

The brief says the team and the contact details must come from the directory, "not from the agent's
imagination". So this module is the ONLY source of contact details in the whole system. The model may
choose a team, but the e-mail address and chat channel are always looked up here by code.

Design:
* ``TeamDirectory`` is a small interface (a Protocol). The rest of the program depends on it, not on a CSV.
* ``CsvTeamDirectory`` is the free implementation: a CSV file you can open in any spreadsheet tool.
  A Google Sheet version would be one more class with the same two methods (see docs, "Swapping the directory").
"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Protocol

from .models import TeamEntry

_STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "is", "are", "was", "were", "in", "on", "at", "for", "with",
    "from", "not", "no", "my", "our", "we", "they", "it", "this", "that", "customers", "customer", "users",
    "user", "report", "reported", "reports", "since", "about", "some", "says", "say", "saying", "get", "getting",
    "cannot", "cant", "can", "when", "after", "before", "have", "has", "been", "minutes", "hours",
    "broken", "wrong", "fails", "failing", "failed", "error", "issue", "problem", "working", "shows", "showing",
    "going", "started", "just", "maybe", "thousands", "hundreds", "many", "some", "few", "long", "time",
}


class TeamDirectory(Protocol):
    def all_teams(self) -> list[TeamEntry]: ...
    def search(self, query: str, limit: int = 3) -> list[TeamEntry]: ...
    def find(self, team_name: str) -> TeamEntry | None: ...


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in _STOPWORDS}


def _stem(word: str) -> str:
    """Very small plural and ending trimmer so 'payments' matches 'payment' and 'declined' matches 'decline'."""
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


class CsvTeamDirectory:
    """Reads the directory from a CSV file with the five headers of the assignment sheet."""

    REQUIRED = ("team", "owns", "typical_symptoms_reported", "on_call_contact", "escalation_channel")

    def __init__(self, path: Path) -> None:
        self._teams = self._load(path)

    def _load(self, path: Path) -> list[TeamEntry]:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            missing = [h for h in self.REQUIRED if h not in (reader.fieldnames or [])]
            if missing:
                raise ValueError(f"Team directory {path} is missing columns: {', '.join(missing)}")
            teams = [TeamEntry(**{k: (row[k] or "").strip() for k in self.REQUIRED}) for row in reader]
        if not teams:
            raise ValueError(f"Team directory {path} has no rows")
        return teams

    def all_teams(self) -> list[TeamEntry]:
        return list(self._teams)

    def find(self, team_name: str) -> TeamEntry | None:
        """Exact match ignoring case, then a looser match (so 'Payments' finds 'Payments backend')."""
        wanted = team_name.strip().lower()
        if not wanted:
            return None
        for team in self._teams:
            if team.team.lower() == wanted:
                return team
        for team in self._teams:
            if wanted in team.team.lower() or team.team.lower() in wanted:
                return team
        return None

    def search(self, query: str, limit: int = 3) -> list[TeamEntry]:
        """Rank teams by how many words of the query appear in their name, ownership and symptoms."""
        wanted = {_stem(w) for w in _words(query)}
        scored: list[tuple[int, TeamEntry]] = []
        for team in self._teams:
            text_words = {_stem(w) for w in _words(f"{team.team} {team.owns} {team.typical_symptoms_reported}")}
            score = len(wanted & text_words)
            if score:
                scored.append((score, team))
        scored.sort(key=lambda pair: -pair[0])  # stable: ties keep the directory order
        return [team for _, team in scored[:limit]]
