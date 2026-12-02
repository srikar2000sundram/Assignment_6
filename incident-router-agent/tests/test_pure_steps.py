"""Tests for the steps that need no model: redaction, parsing, enrichment, directory, validation."""

import pytest

from incident_router.directory import CsvTeamDirectory
from incident_router.enrichment import enrich, severity_hint, urgency
from incident_router.intake import extract_minutes_since_start, extract_specific_error, extract_users_affected, parse_message
from incident_router.models import Decision, Incident
from incident_router.redaction import redact
from incident_router.settings import ROOT
from incident_router.validation import repair, validate

DIRECTORY = CsvTeamDirectory(ROOT / "data" / "team_directory.csv")


# ---- redaction -------------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text, secret",
    [
        ("mail jane.doe@example.com now", "jane.doe@example.com"),
        ("call +91 98765 43210 please", "98765"),
        ("call (555) 123-4567 please", "123-4567"),
        ("call 555-123-4567 please", "123-4567"),
        ("card 4111 1111 1111 1111 declined", "4111"),
        ("card 4111-1111-1111-1111 declined", "4111"),
        ("key AKIAIOSFODNN7EXAMPLE leaked", "AKIAIOSFODNN7EXAMPLE"),
        ("token sk-abcdefghijklmnop1234 used", "sk-abcdefghijklmnop1234"),
        ("secret a1b2c3d4e5f6g7h8i9j0k1l2 here", "a1b2c3d4e5f6g7h8i9j0k1l2"),
        ("github ghp_abcdefghijklmnopqrstuvwxyz0123 pasted", "ghp_abcdefghijklmnopqrstuvwxyz0123"),
    ],
)
def test_secrets_never_survive(text, secret):
    result = redact(text)
    assert secret not in result.text
    assert result.count >= 1


def test_harmless_numbers_are_kept():
    result = redact("error 503 for 300 customers since 45 minutes, order 12345")
    assert result.text == "error 503 for 300 customers since 45 minutes, order 12345"
    assert result.count == 0


def test_card_is_number_and_phone_is_phone():
    assert "[NUMBER]" in redact("4111 1111 1111 1111").text
    assert "[PHONE]" in redact("+91 98765 43210").text


def test_counts_each_item():
    assert redact("a@b.com and c@d.org").count == 2


# ---- intake ----------------------------------------------------------------------------------------------
def test_specific_error_prefers_quotes_then_codes():
    assert extract_specific_error("it says 'payment declined' with 500") == "payment declined"
    assert extract_specific_error("customers see error 503") == "503"
    assert extract_specific_error("things are slow") is None


@pytest.mark.parametrize(
    "text, expected",
    [("about 300 customers", 300), ("2k users affected", 2000), ("1,500 customers", 1500), ("hundreds of customers", 300),
     ("a few users", 3), ("some people", None), ("the site is slow", None)],
)
def test_users_affected(text, expected):
    assert extract_users_affected(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [("started 45 minutes ago", 45), ("for 2 hours", 120), ("since an hour", 60), ("about half an hour", 30),
     ("1.5 hours", 90), ("10 mins", 10), ("just now", None)],
)
def test_minutes(text, expected):
    assert extract_minutes_since_start(text) == expected


def test_parse_message_keeps_the_whole_text_as_summary():
    fields = parse_message("Checkout fails 'payment declined' 300 customers 45 minutes")
    assert fields["users_affected"] == 300 and fields["minutes_since_start"] == 45
    assert fields["specific_error"] == "payment declined"


# ---- enrichment ------------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "text, users, minutes, expected",
    [
        ("checkout fails", 300, 45, "medium"),
        ("checkout fails", 300, 60, "high"),
        ("checkout fails", 5000, None, "high"),
        ("search shows nothing", 20, 5, "low"),
        ("search shows nothing", None, None, "low"),
        ("pages slow", 150, 30, "medium"),
    ],
)
def test_severity_thresholds(text, users, minutes, expected):
    assert severity_hint(text, users, minutes) == expected


@pytest.mark.parametrize("minutes, expected", [(None, "new"), (0, "new"), (14, "new"), (15, "ongoing"), (60, "ongoing"), (61, "prolonged")])
def test_urgency_thresholds(minutes, expected):
    assert urgency(minutes) == expected


def test_enrich_builds_incident():
    incident = enrich(parse_message("checkout fails for 300 customers for 45 minutes"), redacted_items=2)
    assert (incident.severity_hint, incident.urgency, incident.redacted_items) == ("medium", "ongoing", 2)


# ---- directory -------------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "query, team",
    [("checkout fails at the payment step", "Payments backend"),
     ("search returns nothing", "Catalog and search"),
     ("customers cannot log in", "Accounts and login"),
     ("tracking page shows no updates", "Orders and delivery"),
     ("mobile app crashes on start", "Web and mobile apps"),
     ("order e-mails not arriving", "Notifications")],
)
def test_search_finds_the_owner(query, team):
    assert DIRECTORY.search(query)[0].team == team


def test_search_returns_nothing_for_unrelated_text():
    assert DIRECTORY.search("the cafeteria coffee machine is broken") == []


def test_find_is_forgiving_about_names():
    assert DIRECTORY.find("payments").team == "Payments backend"
    assert DIRECTORY.find("PAYMENTS BACKEND").team == "Payments backend"
    assert DIRECTORY.find("Quantum Team") is None


def test_directory_rejects_a_file_with_missing_columns(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("team,owns\nX,Y\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing columns"):
        CsvTeamDirectory(bad)


# ---- validation ------------------------------------------------------------------------------------------
def incident(severity="high", urgency_="ongoing"):
    return Incident(error_summary="x", severity_hint=severity, urgency=urgency_)


def decision(action="page_oncall_now", tone="urgent"):
    return Decision(primary_team="Payments backend", action_type=action, first_action="do it", tone=tone)


def test_good_decision_passes():
    assert validate(incident(), decision()).ok


def test_high_severity_needs_an_immediate_page():
    report = validate(incident("high"), decision("log_ticket", "urgent"))
    assert not report.ok and "severity" in report.issues[0]


def test_low_severity_must_not_wake_anyone():
    assert not validate(incident("low", "new"), decision("page_oncall_now", "calm")).ok


def test_tone_must_match_urgency():
    assert not validate(incident("high", "ongoing"), decision("page_oncall_now", "calm")).ok
    assert validate(incident("high", "prolonged"), decision("page_oncall_now", "apologetic")).ok


def test_repair_fixes_only_what_failed():
    bad = decision("log_ticket", "calm")
    fixed = repair(incident("high", "ongoing"), bad, validate(incident("high", "ongoing"), bad))
    assert fixed.action_type == "page_oncall_now" and fixed.tone == "urgent"
    assert fixed.primary_team == bad.primary_team
    assert validate(incident("high", "ongoing"), fixed).ok
