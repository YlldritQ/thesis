"""Hand-curated source facts exercise abstention, identity and time boundaries."""

import json
import subprocess
import sys
from dataclasses import asdict, replace
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256

import pytest

from procurement_review.bids import (
    AwardRecord,
    BidEvidenceCase,
    BidRecord,
    ComparablePrice,
    Evidence,
    PartyIdentity,
    assess_bid_evidence,
    case_from_dict,
)


def day(value):
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)


def evidence(name, observed="2025-03-01"):
    return Evidence(
        f"https://official.example/{name}", sha256(name.encode()).hexdigest(), day(observed)
    )


def party(identifier, scheme="XK-BUSINESS"):
    return PartyIdentity(scheme, identifier)


def price(amount, *, basis="total:EUR:ex-VAT:24-months:entire-lot", currency="EUR"):
    return ComparablePrice(Decimal(amount), currency, basis, evidence("price-schedule"))


def bid(record_id, identity, amount="80", eligibility="qualified"):
    return BidRecord(
        record_id,
        "TEST-25-100-1-1-1",
        "lot-1",
        (party(identity),),
        evidence(record_id),
        price(amount),
        eligibility,
        evidence("evaluation"),
        day("2025-01-15"),
        identity_verified=True,
        evaluation_id="evaluation-1",
    )


@pytest.fixture
def case():
    award = AwardRecord(
        "award-1",
        "TEST-25-100-1-1-1",
        "lot-1",
        (party("222"),),
        evidence("award"),
        price("100"),
        "active",
        evidence("award-status"),
        day("2025-02-01"),
        True,
        evaluation_id="evaluation-1",
    )
    return BidEvidenceCase(
        "TEST-25-100-1-1-1",
        "lot-1",
        (bid("winner-bid", "222", "100"), bid("alternative", "111")),
        (award,),
        evidence("scope"),
        award_criteria="lowest_price",
        criteria_evidence=evidence("criteria"),
        bids_complete=True,
        bid_count=2,
        completeness_evidence=evidence("complete-register"),
        evaluation_id="evaluation-1",
        evaluation_evidence=evidence("evaluation-round"),
    )


def codes(result):
    return {f.code for f in result.findings}


def test_verified_lower_qualified_bid_is_review_with_traceable_facts(case):
    result = assess_bid_evidence(case)
    assert result.screen_status == "review"
    (finding,) = result.findings
    assert finding.code == "cheaper_qualified_bid"
    assert finding.amount_difference == Decimal("20")
    assert finding.currency == "EUR"
    assert finding.bid_ids == ("alternative",)
    assert finding.award_ids == ("award-1",)
    assert case.criteria_evidence in finding.evidence
    assert all(e.sha256 and e.source_url and e.observed_at for e in finding.evidence)
    assert "not_a_fraud_or_unjustified_rejection_finding" in finding.reasons


@pytest.mark.parametrize("field", ["eligibility", "award_status", "criteria", "dates"])
def test_unknown_semantics_or_chronology_cannot_become_strong_review(case, field):
    if field == "eligibility":
        case = replace(
            case,
            bids=(
                case.bids[0],
                replace(case.bids[1], eligibility="unknown", eligibility_evidence=None),
            ),
        )
    elif field == "award_status":
        case = replace(
            case, awards=(replace(case.awards[0], status="unknown", status_evidence=None),)
        )
    elif field == "criteria":
        case = replace(case, award_criteria="unknown", criteria_evidence=None)
    else:
        case = replace(case, bids=(case.bids[0], replace(case.bids[1], submitted_at=None)))
    result = assess_bid_evidence(case)
    assert result.screen_status == "source_check"
    assert codes(result) == {"cheaper_observed_bid"}
    assert result.unresolved_reasons


def test_weighted_award_criteria_do_not_imply_lowest_price_should_win(case):
    result = assess_bid_evidence(replace(case, award_criteria="weighted"))
    assert result.screen_status == "source_check"
    assert codes(result) == {"cheaper_observed_bid"}


def test_rejected_cheaper_bid_and_one_valid_bid_request_documents_only(case):
    rejected = replace(
        case.bids[1],
        eligibility="disqualified",
        rejection_reason="Required qualification certificate absent",
        rejection_evidence=evidence("evaluation-reasons"),
    )
    result = assess_bid_evidence(replace(case, bids=(case.bids[0], rejected)))
    assert result.screen_status == "source_check"
    assert codes(result) == {"rejected_cheaper_bid", "all_but_winner_disqualified"}
    assert all(f.screen_status == "source_check" for f in result.findings)
    assert any(rejected.rejection_evidence in f.evidence for f in result.findings)


@pytest.mark.parametrize(
    "change",
    ["incomplete", "count_mismatch", "unknown_status", "winner_mismatch", "duplicate_bidder"],
)
def test_all_but_winner_requires_complete_distinct_bids_with_explicit_statuses(case, change):
    rejected = replace(case.bids[1], eligibility="disqualified")
    case = replace(case, bids=(case.bids[0], rejected))
    if change == "incomplete":
        case = replace(case, bids_complete=False)
    elif change == "count_mismatch":
        case = replace(case, bid_count=3)
    elif change == "unknown_status":
        case = replace(case, bids=(case.bids[0], replace(rejected, eligibility="unknown")))
    elif change == "winner_mismatch":
        case = replace(case, bids=(replace(case.bids[0], parties=(party("333"),)), rejected))
    else:
        case = replace(case, bids=(*case.bids, replace(rejected, record_id="variant")), bid_count=3)
    assert "all_but_winner_disqualified" not in codes(assess_bid_evidence(case))


@pytest.mark.parametrize(
    "changes,reason",
    [
        ({"tender_id": "TEST-25-101-1-1-1"}, "tender_identity_mismatch"),
        ({"lot_id": "lot-2"}, "lot_scope_mismatch"),
        ({"lot_id": None}, "unverified_lot_scope"),
    ],
)
def test_different_or_missing_exact_identity_scope_abstains(case, changes, reason):
    result = assess_bid_evidence(
        replace(case, bids=(case.bids[0], replace(case.bids[1], **changes)))
    )
    assert not result.findings
    assert reason in result.unresolved_reasons


def test_documented_single_lot_fallback_does_not_override_conflicting_lot_ids(case):
    missing = replace(
        case,
        lot_id=None,
        single_lot_verified=True,
        bids=tuple(replace(b, lot_id=None) for b in case.bids),
        awards=(replace(case.awards[0], lot_id=None),),
    )
    assert assess_bid_evidence(missing).screen_status == "review"
    inconsistent = replace(
        missing, bids=(replace(missing.bids[0], lot_id="A"), replace(missing.bids[1], lot_id="B"))
    )
    assert not assess_bid_evidence(inconsistent).findings


@pytest.mark.parametrize(
    "alternative",
    [
        {"price": None},
        {"price": price("80", currency="USD")},
        {"price": price("80", basis="total:EUR:including-VAT:24-months:entire-lot")},
        {"price": price("80", basis="unit-price:EUR:ex-VAT")},
        {"identity_verified": False},
        {"parties": (party("111", "UNRELATED-REGISTER"),)},
    ],
)
def test_incomparable_prices_or_unestablished_identity_abstain(case, alternative):
    result = assess_bid_evidence(
        replace(case, bids=(case.bids[0], replace(case.bids[1], **alternative)))
    )
    assert not result.findings
    assert result.unresolved_reasons


def test_consortium_member_is_not_an_independent_cheaper_bidder(case):
    consortium = replace(case.awards[0], parties=(party("111"), party("222")))
    assert not assess_bid_evidence(replace(case, awards=(consortium,))).findings
    reversed_members = replace(case.bids[1], parties=(party("222"), party("111")))
    result = assess_bid_evidence(replace(case, awards=(consortium,), bids=(reversed_members,)))
    assert not result.findings


def test_future_evidence_and_events_do_not_leak_into_asof_assessment(case):
    cutoff = day("2025-03-02")
    assert assess_bid_evidence(case, as_of=cutoff).screen_status == "review"
    late = evidence("later-evaluation", "2025-04-01")
    changed = replace(case, bids=(case.bids[0], replace(case.bids[1], eligibility_evidence=late)))
    assert not assess_bid_evidence(changed, as_of=cutoff).findings
    changed = replace(case, criteria_evidence=late)
    assert assess_bid_evidence(changed, as_of=cutoff).screen_status == "source_check"
    changed = replace(case, scope_evidence=late)
    assert not assess_bid_evidence(changed, as_of=cutoff).findings
    changed = replace(case, awards=(replace(case.awards[0], awarded_at=day("2025-04-01")),))
    assert not assess_bid_evidence(changed, as_of=cutoff).findings
    changed = replace(
        case, bids=(case.bids[0], replace(case.bids[1], submitted_at=day("2025-02-02")))
    )
    assert not assess_bid_evidence(changed).findings


def test_cancellation_supersedes_old_active_award_and_historical_view_is_preserved(case):
    cancelled = replace(
        case.awards[0],
        status="cancelled",
        source=evidence("cancel", "2025-04-01"),
        status_evidence=evidence("cancel", "2025-04-01"),
    )
    for awards in [(case.awards[0], cancelled), (cancelled, case.awards[0])]:
        changed = replace(case, awards=awards)
        assert not assess_bid_evidence(changed).findings
        assert assess_bid_evidence(changed, as_of=day("2025-03-02")).screen_status == "review"


def test_late_enrichment_of_old_award_cannot_override_new_cancellation(case):
    old_enriched = replace(
        case.awards[0],
        price=replace(
            case.awards[0].price, evidence=evidence("old-price-read-later", "2025-06-01")
        ),
    )
    cancelled = replace(
        case.awards[0],
        status="cancelled",
        source=evidence("cancel", "2025-04-01"),
        status_evidence=evidence("cancel", "2025-04-01"),
    )
    assert not assess_bid_evidence(replace(case, awards=(old_enriched, cancelled))).findings


def test_overlapping_consortia_cannot_count_as_independent_disqualified_bidders(case):
    rejected = replace(
        case.bids[1], eligibility="disqualified", parties=(party("111"), party("333"))
    )
    other = replace(rejected, record_id="other-group", parties=(party("111"), party("444")))
    result = assess_bid_evidence(replace(case, bids=(case.bids[0], rejected, other), bid_count=3))
    assert "all_but_winner_disqualified" not in codes(result)


def test_conflicting_versions_duplicate_rows_and_multiple_active_awards(case):
    conflict = replace(case.awards[0], status="cancelled")
    assert not assess_bid_evidence(replace(case, awards=(*case.awards, conflict))).findings
    duplicate = replace(case, bids=(*case.bids, case.bids[1]), awards=case.awards * 2)
    assert assess_bid_evidence(duplicate) == assess_bid_evidence(case)
    other = replace(case.awards[0], record_id="award-2")
    assert not assess_bid_evidence(replace(case, awards=(*case.awards, other))).findings


@pytest.mark.parametrize("status", ["cancelled", "pending", "suspended"])
def test_explicit_nonactive_award_does_not_generate_price_findings(case, status):
    assert not assess_bid_evidence(
        replace(case, awards=(replace(case.awards[0], status=status),))
    ).findings


def test_validation_rejects_guessed_statuses_unlinked_facts_and_malformed_sources(case):
    with pytest.raises(ValueError, match="status ID"):
        replace(case.bids[0], eligibility="1")
    with pytest.raises(ValueError, match="status ID"):
        replace(case.awards[0], status="1d013804-opaque-guid")
    with pytest.raises(ValueError, match="source evidence"):
        replace(case.bids[0], eligibility_evidence=None)
    with pytest.raises(ValueError, match="source evidence"):
        replace(case.awards[0], status_evidence=None)
    with pytest.raises(ValueError, match="timezone"):
        assess_bid_evidence(case, as_of=datetime(2025, 3, 1))
    with pytest.raises(ValueError, match="SHA-256"):
        replace(case.scope_evidence, sha256="")
    with pytest.raises(ValueError, match="HTTPS"):
        replace(case.scope_evidence, source_url="http://example.org")
    with pytest.raises(ValueError, match="Decimal"):
        replace(case.bids[0].price, amount=Decimal("NaN"))
    with pytest.raises(ValueError, match="expected bid count"):
        replace(case, bid_count=None)


def test_price_advantage_alone_and_unknowns_are_not_clean_or_fraud_labels(case):
    expensive = replace(case.bids[1], price=price("120"))
    result = assess_bid_evidence(replace(case, bids=(case.bids[0], expensive)))
    assert result.screen_status == "no_trigger"
    absent = assess_bid_evidence(replace(case, bids=()))
    assert absent.screen_status == "unresolved"
    assert not absent.findings


def test_missing_evaluation_round_cannot_promote_descriptive_price_lead(case):
    unknown = replace(
        case,
        evaluation_id=None,
        evaluation_evidence=None,
        bids=tuple(replace(b, evaluation_id=None) for b in case.bids),
        awards=tuple(replace(a, evaluation_id=None) for a in case.awards),
    )
    result = assess_bid_evidence(unknown)
    assert result.screen_status == "source_check"
    assert codes(result) == {"cheaper_observed_bid"}
    assert "evaluation_round_unverified" in result.unresolved_reasons
    late = replace(case, evaluation_evidence=evidence("later-round-link", "2025-04-01"))
    assert assess_bid_evidence(late, as_of=day("2025-03-02")).screen_status == "source_check"


def test_prior_round_qualified_offer_cannot_be_compared_to_later_award(case):
    prior = replace(case.bids[1], evaluation_id="earlier-evaluation")
    result = assess_bid_evidence(replace(case, bids=(case.bids[0], prior)))
    assert not result.findings
    assert "evaluation_scope_mismatch" in result.unresolved_reasons


def reviewed_json(case, folder):
    payload = json.loads(
        json.dumps(
            asdict(case),
            default=lambda value: value.isoformat() if isinstance(value, datetime) else str(value),
        )
    )

    def attach(value):
        if isinstance(value, dict):
            if set(value) == {"source_url", "sha256", "observed_at"}:
                relative = "sources/" + value["sha256"] + ".txt"
                path = folder / relative
                path.parent.mkdir(exist_ok=True)
                path.write_text(value["source_url"].rsplit("/", 1)[-1])
                value["local_path"] = relative
            else:
                for item in value.values():
                    attach(item)
        elif isinstance(value, list):
            for item in value:
                attach(item)

    attach(payload)
    return payload


def test_json_loader_verifies_real_bytes_relative_to_case_directory(case, tmp_path):
    payload = reviewed_json(case, tmp_path)
    loaded = case_from_dict(payload, base_path=tmp_path)
    assert loaded == case
    path = tmp_path / payload["scope_evidence"]["local_path"]
    path.write_text("changed document")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        case_from_dict(payload, base_path=tmp_path)
    path.unlink()
    with pytest.raises(ValueError, match="file is missing"):
        case_from_dict(payload, base_path=tmp_path)


def test_json_loader_rejects_asserted_hash_without_file_and_naive_time(case, tmp_path):
    payload = reviewed_json(case, tmp_path)
    payload["scope_evidence"].pop("local_path")
    with pytest.raises(ValueError, match="local_path"):
        case_from_dict(payload, base_path=tmp_path)
    payload = reviewed_json(case, tmp_path)
    payload["bids"][0]["eligibility_evidence"]["observed_at"] = "2025-03-01"
    with pytest.raises(ValueError, match="timezone"):
        case_from_dict(payload, base_path=tmp_path)
    payload = reviewed_json(case, tmp_path)
    payload["bids"][0]["price"]["amount"] = 100.0
    with pytest.raises(ValueError, match="decimal string"):
        case_from_dict(payload, base_path=tmp_path)


def test_cli_writes_traceable_assessment_and_never_overwrites(case, tmp_path):
    path = tmp_path / "case.json"
    path.write_text(json.dumps(reviewed_json(case, tmp_path)))
    output = tmp_path / "assessment.json"
    command = [
        sys.executable,
        "-m",
        "procurement_review.bids",
        "--case",
        str(path),
        "--as-of",
        "2025-03-02T00:00:00+00:00",
        "--output",
        str(output),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    report = json.loads(output.read_text())
    assert report["case_sha256"] == sha256(path.read_bytes()).hexdigest()
    assert report["assessment"]["screen_status"] == "review"
    assert report["assessment"]["findings"][0]["amount_difference"] == "20"
    assert report["assessment"]["evaluation_mode"] == "as_observed"
    assert report["input_evidence"]
    original = output.read_bytes()
    assert subprocess.run(command, capture_output=True).returncode != 0
    assert output.read_bytes() == original
