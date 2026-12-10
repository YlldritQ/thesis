"""History must use real buyer identity and exclude unavailable future facts."""

import numpy as np
import pandas as pd
import pytest

from procurement_review.ranking import build_features, exact_decisions, labels_before


def tender(ocid, year, buyer="buyer-1", *, last_award=None, value=100.0):
    return {
        "ocid": ocid,
        "tender_id": ocid,
        "year": year,
        "procuring_entity_id": buyer,
        "procuring_entity_uid": f"release-uuid-{ocid}",
        "procuring_entity_name": f"Institution {buyer}",
        "title": "Furnizim me pajisje",
        "category": "goods",
        "procedure_subtype": "open",
        "award_criteria": "price",
        "estimated_value_eur": value,
        "num_lots": 1,
        "days_tender_open": 30.0,
        "num_bidders": 2,
        "bidder_data_observed": True,
        "bidder_data_missing": 0,
        "was_awarded": 1,
        "n_awards": 1,
        "days_to_first_award": 45.0,
        "total_awarded_eur": value * 0.9,
        "awarded_value_ratio": 0.9,
        "last_award_date": pd.Timestamp(last_award or f"{year}-06-01", tz="UTC"),
    }


def decisions(*rows):
    return pd.DataFrame(
        rows, columns=["tender_id", "decision_date", "publication_date", "outcome", "evidence_url"]
    )


def awards(rows):
    return pd.DataFrame(
        {"ocid": [row["ocid"] for row in rows], "supplier_business_id": "810123456"}
    )


def test_history_uses_stable_buyer_id_and_strict_prior_calendar_year():
    rows = [
        tender("prior", 2024),
        tender("current", 2025),
        tender("same-year", 2025, value=10000),
        tender("future", 2026, value=100000),
    ]
    features = build_features(pd.DataFrame(rows), awards(rows), decisions(), [2025])
    assert features.loc["current", "buyer_log_count"] == pytest.approx(np.log1p(1))
    assert features.loc["current", "buyer_log_mean_value"] == pytest.approx(np.log1p(100))
    assert features.loc["current", "historical_pair_log_count"] == pytest.approx(np.log1p(1))
    assert features.loc["current", "historical_buyer_supplier_value_share"] == 1
    # Changing release UUIDs cannot change identity, grouping, or historical features.
    changed = pd.DataFrame(rows).assign(procuring_entity_uid="another UUID")
    pd.testing.assert_frame_equal(
        features, build_features(changed, awards(rows), decisions(), [2025])
    )


def test_future_publication_and_late_award_are_excluded_from_history():
    rows = [
        tender("prior", 2024),
        tender("late-award", 2024, last_award="2025-02-01"),
        tender("current", 2025),
    ]
    labels = decisions(
        ("prior", "2024-12-10", "2025-01-02", "corrective", "https://official.example/decision"),
    )
    features = build_features(pd.DataFrame(rows), awards(rows), labels, [2025])
    assert features.loc["current", "buyer_log_corrective_count"] == 0
    assert features.loc["current", "historical_pair_log_count"] == pytest.approx(np.log1p(1))
    labels["publication_date"] = "2024-12-20"
    available = build_features(pd.DataFrame(rows), awards(rows), labels, [2025])
    assert available.loc["current", "buyer_log_corrective_count"] == pytest.approx(np.log1p(1))


def test_exact_decisions_reject_ambiguous_tender_ids_and_unlinked_outcomes():
    gold = pd.DataFrame(
        [
            tender("first", 2024),
            tender("second", 2024),
            tender("unlinked", 2024),
        ]
    ).set_index("ocid")
    gold.loc[["first", "second"], "tender_id"] = "same-id"
    rows = decisions(
        ("same-id", "2024-03-01", "2024-03-02", "corrective", "https://official.example/a"),
        ("unlinked", "2024-03-01", "2024-03-02", "corrective", ""),
    )
    matched = exact_decisions(rows, gold)
    assert matched.empty
    assert labels_before(matched, 2025).empty


def test_missing_publication_and_conflicting_supplied_ocid_are_rejected():
    gold = pd.DataFrame([tender("one", 2024), tender("two", 2024)]).set_index("ocid")
    rows = decisions(
        ("one", "2024-03-01", "", "corrective", "https://official.example/a"),
        ("two", "2024-03-01", "2024-03-02", "corrective", "https://official.example/b"),
        ("one", "2024-03-01", "2024-02-29", "corrective", "https://official.example/c"),
    )
    rows["ocid"] = ["one", "wrong-ocid", "one"]
    assert exact_decisions(rows, gold).empty
