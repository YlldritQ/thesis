from dataclasses import replace
from datetime import date, datetime, timezone

import pytest

from procurement_review.exclusions import (
    ExclusionDecision,
    ProcurementParticipation,
    exclusion_candidates,
    operator_name_key,
)


@pytest.fixture
def decision():
    return ExclusionDecision(
        decision_id="example-1",
        operator_name="Example SH.P.K.",
        outcome="approved",
        decision_date=date(2025, 6, 19),
        valid_from=date(2025, 6, 19),
        valid_until=date(2026, 2, 18),
        source_url="https://example.org/decision.pdf",
        observed_at=datetime(2025, 6, 20, tzinfo=timezone.utc),
        dates_verified=True,
    )


@pytest.fixture
def participation():
    return ProcurementParticipation(
        ocid="ocds-test-tender",
        operator_name='"Example" shpk',
        procurement_start=date(2025, 8, 28),
        event_date=date(2025, 9, 23),
        event_kind="award",
        source_url="https://example.org/award.pdf",
        observed_at=datetime(2025, 9, 24, tzinfo=timezone.utc),
        dates_verified=True,
        business_id="123456789",
        identifier_scheme="XK",
    )


def test_name_only_lead_preserves_uncertainty_and_both_sources(decision, participation):
    matches = exclusion_candidates([participation], [decision])
    assert len(matches) == 1
    match = matches[0]
    assert match.screen_status == "source_check"
    assert match.matching_basis == "normalized_full_name"
    assert "operator_identity_requires_verification" in match.reasons
    assert "decision_suspension_status_unverified" in match.reasons
    assert match.decision_source_url == decision.source_url
    assert match.participation_source_url == participation.source_url
    assert match.evaluation_mode == "retrospective"


def test_exact_identifier_is_review_not_a_breach_finding(decision, participation):
    decision = replace(decision, business_id="123456789", identifier_scheme="XK")
    match = exclusion_candidates([participation], [decision])[0]
    assert match.screen_status == "review"
    assert match.matching_basis == "business_identifier"
    assert "verify_legal_applicability_and_later_decisions" in match.reasons
    assert "operator_identity_requires_verification" not in match.reasons
    assert exclusion_candidates([participation], [replace(decision, business_id="987654321")]) == []


def test_identical_id_in_different_schemes_is_not_verified_identity(decision, participation):
    decision = replace(decision, business_id="123456789", identifier_scheme="OTHER")
    assert exclusion_candidates([participation], [decision])[0].screen_status == "source_check"


@pytest.mark.parametrize("outcome", ["pending", "rejected", "", "approved_in_part"])
def test_unapproved_requests_cannot_trigger(decision, participation, outcome):
    assert exclusion_candidates([participation], [replace(decision, outcome=outcome)]) == []


def test_suspensions_unverified_dates_and_earlier_tenders_abstain(decision, participation):
    assert exclusion_candidates([participation], [replace(decision, suspended=True)]) == []
    assert exclusion_candidates([participation], [replace(decision, dates_verified=False)]) == []
    assert exclusion_candidates([replace(participation, dates_verified=False)], [decision]) == []
    earlier = replace(participation, procurement_start=date(2025, 6, 18))
    assert exclusion_candidates([earlier], [decision]) == []
    late_decision = replace(decision, decision_date=date(2025, 9, 1))
    assert exclusion_candidates([participation], [late_decision]) == []


def test_inclusive_interval_does_not_expand_to_other_historical_tenders(decision, participation):
    boundary = replace(participation, event_date=decision.valid_until)
    assert len(exclusion_candidates([boundary], [decision])) == 1
    expired = replace(participation, event_date=date(2026, 2, 19))
    assert exclusion_candidates([expired], [decision]) == []
    old = replace(participation, procurement_start=date(2024, 1, 1), event_date=date(2024, 2, 1))
    assert exclusion_candidates([old], [decision]) == []


def test_asof_requires_observation_not_just_backdated_publication(decision, participation):
    cutoff = datetime(2025, 9, 24, tzinfo=timezone.utc)
    assert len(exclusion_candidates([participation], [decision], as_of=cutoff)) == 1
    late = replace(decision, observed_at=datetime(2026, 11, 12, tzinfo=timezone.utc))
    assert exclusion_candidates([participation], [late], as_of=cutoff) == []
    late_event = replace(participation, observed_at=datetime(2026, 11, 12, tzinfo=timezone.utc))
    assert exclusion_candidates([late_event], [decision], as_of=cutoff) == []
    future_event = replace(participation, event_date=date(2025, 9, 25))
    assert exclusion_candidates([future_event], [decision], as_of=cutoff) == []


def test_no_fuzzy_substring_or_implicit_consortium_matching(decision, participation):
    for name in ["Example Two SHPK", "Exampl SHPK", "Group Example SHPK; Another SHPK", ""]:
        assert exclusion_candidates([replace(participation, operator_name=name)], [decision]) == []
    assert operator_name_key('"Ëxample" SH.P.K.') == operator_name_key("Example")


def test_repeated_input_does_not_duplicate_evidence(decision, participation):
    assert len(exclusion_candidates([participation] * 2, [decision] * 2)) == 1


@pytest.mark.parametrize("changes", [{"suspended": True}, {"outcome": "revoked"}])
def test_later_decision_state_supersedes_old_approval(decision, participation, changes):
    revised = replace(decision, observed_at=datetime(2025, 10, 1, tzinfo=timezone.utc), **changes)
    assert exclusion_candidates([participation], [decision, revised]) == []
    assert exclusion_candidates([participation], [revised, decision]) == []
    assert (
        len(
            exclusion_candidates(
                [participation],
                [revised, decision],
                as_of=datetime(2025, 9, 24, tzinfo=timezone.utc),
            )
        )
        == 1
    )


def test_conflicting_simultaneous_versions_abstain(decision, participation):
    assert (
        exclusion_candidates([participation], [decision, replace(decision, suspended=True)]) == []
    )


def test_invalid_source_chronology_and_naive_timestamps_are_rejected(decision, participation):
    with pytest.raises(ValueError, match="end before"):
        replace(decision, valid_until=date(2024, 1, 1))
    with pytest.raises(ValueError, match="precede"):
        replace(participation, event_date=date(2024, 1, 1))
    with pytest.raises(ValueError, match="timezone"):
        replace(decision, observed_at=datetime(2025, 1, 1))
    with pytest.raises(ValueError, match="HTTPS"):
        replace(decision, source_url="")
    with pytest.raises(ValueError, match="documented"):
        replace(participation, event_kind="deadline")
    with pytest.raises(ValueError, match="booleans"):
        replace(decision, dates_verified="false")
