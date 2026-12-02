from datetime import date

from concierge import rules, security

TODAY = date(2026, 11, 27)


def booking(status: str, check_in: str = "2026-11-25", checkout: str = "2026-11-28") -> dict:
    return {"status": status, "check_in": check_in, "checkout": checkout, "room": "305"}


def test_checkout_of_a_checked_in_guest_is_allowed():
    verdict = rules.validate_action(booking("checked-in"), "checkout", "2026-11-28T07:00", TODAY)
    assert verdict.ok and verdict.when_iso == "2026-11-28T07:00"


def test_checkout_for_a_guest_who_has_not_arrived_is_refused():
    verdict = rules.validate_action(booking("booked", "2026-12-02", "2026-12-05"), "checkout", None, TODAY)
    assert not verdict.ok and verdict.code == "not_arrived"


def test_checkout_twice_is_refused():
    assert rules.validate_action(booking("checked-out"), "checkout", None, TODAY).code == "already_checked_out"


def test_checkin_before_the_first_night_is_refused():
    verdict = rules.validate_action(booking("booked", "2026-12-02", "2026-12-05"), "checkin", None, TODAY)
    assert verdict.code == "too_early" and "2026-12-02" in verdict.message


def test_checkin_on_arrival_day_is_allowed():
    assert rules.validate_action(booking("booked", "2026-11-27", "2026-11-29"), "checkin", None, TODAY).ok


def test_checkin_when_already_checked_in_or_out_is_refused():
    assert rules.validate_action(booking("checked-in"), "checkin", None, TODAY).code == "already_checked_in"
    assert rules.validate_action(booking("checked-out"), "checkin", None, TODAY).code == "stay_over"


def test_checkout_after_the_booked_date_is_refused():
    verdict = rules.validate_action(booking("checked-in"), "checkout", "2026-11-29T07:00", TODAY)
    assert verdict.code == "after_booked_checkout"


def test_time_in_the_past_or_unreadable_is_refused():
    assert rules.validate_action(booking("checked-in"), "checkout", "2026-11-20T07:00", TODAY).code == "time_in_past"
    assert rules.validate_action(booking("checked-in"), "checkout", "tomorrow-ish", TODAY).code == "invalid_time"


def test_a_date_without_a_time_of_day_is_a_question_not_a_guess():
    assert rules.validate_action(booking("checked-in"), "checkout", "2026-11-28", TODAY).code == "time_missing"


def test_unknown_action_is_refused():
    assert rules.validate_action(booking("checked-in"), "extend", None, TODAY).code == "invalid_action"


def test_context_signature_cannot_be_forged():
    sig = security.sign_context("secret", "g001", "305")
    assert security.verify_context("secret", "g001", "305", sig)
    assert not security.verify_context("secret", "g001", "204", sig)  # another room
    assert not security.verify_context("secret", "g002", "305", sig)  # another guest
    assert not security.verify_context("other-secret", "g001", "305", sig)
    assert not security.verify_context("secret", "g001", "305", None)


def test_approval_token_is_single_use_and_bound_to_the_action():
    used: set[str] = set()
    token = security.issue_approval_token("s", "g001", "checkout", "2026-11-28T07:00")
    assert security.verify_approval_token("s", token, "g001", "checkout", "2026-11-28T07:00", used) == (True, "")
    assert security.verify_approval_token("s", token, "g001", "checkout", "2026-11-28T07:00", used)[1] == "approval_already_used"
    other = security.issue_approval_token("s", "g001", "checkout", "2026-11-28T07:00")
    assert security.verify_approval_token("s", other, "g001", "checkin", "2026-11-28T07:00", set())[1] == "approval_invalid"
    assert security.verify_approval_token("s", other, "g002", "checkout", "2026-11-28T07:00", set())[1] == "approval_invalid"
    assert security.verify_approval_token("s", None, "g001", "checkout", "now", set())[1] == "approval_required"
