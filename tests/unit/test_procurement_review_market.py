"""Market peers require prior evidence and enough observed support."""

import numpy as np
import pandas as pd
import pytest

from procurement_review.market import (
    EXCLUDED_CURRENT_OUTCOMES,
    MARKET_CLOSE_FEATURES,
    MARKET_COLUMNS,
    build_market_features,
    historical_market_rows,
)

ANCHOR = pd.Timestamp("2026-03-01", tz="UTC")


def tender(ocid, year, **updates):
    row = {
        "ocid": ocid,
        "tender_id": ocid,
        "year": year,
        "procuring_entity_id": "buyer-1",
        "procuring_entity_name": "Institution",
        "title": "Pajisje kompjuterike",
        "category": "goods",
        "procedure_subtype": "open",
        "award_criteria": "price",
        "estimated_value_eur": 100.0,
        "num_lots": 1,
        "days_tender_open": 30.0,
        "num_bidders": 2,
        "bidder_data_observed": True,
        "bidder_data_missing": 0,
        "was_awarded": 1,
        "n_awards": 1,
        "days_to_first_award": 45.0,
        "total_awarded_eur": 90.0,
        "awarded_value_ratio": 0.9,
        "release_date": pd.Timestamp(f"{year}-01-02", tz="UTC"),
        "end_date": pd.Timestamp(f"{year}-02-01", tz="UTC"),
        "last_award_date": pd.Timestamp(f"{year}-03-01", tz="UTC"),
    }
    row.update(updates)
    return row


def features(rows, supplier="810123456"):
    gold = pd.DataFrame(rows)
    awards = pd.DataFrame({"ocid": gold.ocid, "supplier_business_id": supplier})
    decisions = pd.DataFrame(
        columns=["tender_id", "decision_date", "publication_date", "outcome", "evidence_url"]
    )
    return build_market_features(
        gold, awards, decisions, [2025], ocids=["current"], archive_reference_at=ANCHOR
    ).frame


def test_peers_require_prior_year_completed_awards_and_known_dates():
    rows = [
        tender("eligible", 2024),
        tender("too-old", 2021),
        tender("same-year", 2025),
        tender("future", 2026),
        tender("late-award", 2024, last_award_date=pd.Timestamp("2025-01-01", tz="UTC")),
        tender("late-end", 2024, end_date=pd.Timestamp("2025-01-01", tz="UTC")),
        tender("unknown-award", 2024, last_award_date=pd.NaT),
        tender("unknown-end", 2024, end_date=pd.NaT),
        tender("not-awarded", 2024, was_awarded=0),
    ]
    assert list(historical_market_rows(pd.DataFrame(rows).set_index("ocid"), 2025).index) == [
        "eligible"
    ]


def test_sparse_market_retains_support_and_abstains_on_competition_statistics():
    rows = [tender(f"prior-{i}", 2024) for i in range(4)] + [tender("current", 2025, num_bidders=1)]
    actual = features(rows).loc["current"]
    assert actual.market_peer_n == 4
    assert actual.market_bid_observed_n == 4
    for field in (
        "market_single_bid_rate",
        "market_median_log_bidders",
        "market_current_bid_percentile",
        "market_single_bid_unusual",
        "market_hhi",
    ):
        assert np.isnan(actual[field])


def test_same_year_future_and_late_awards_cannot_change_peer_statistics():
    rows = [tender(f"prior-{i}", 2024) for i in range(5)] + [tender("current", 2025, num_bidders=1)]
    initial = features(rows)
    changed = features(
        rows
        + [
            tender("same-year", 2025, num_bidders=1),
            tender("future", 2026, num_bidders=1),
            tender(
                "late-award",
                2024,
                num_bidders=1,
                last_award_date=pd.Timestamp("2025-02-01", tz="UTC"),
            ),
        ]
    )
    pd.testing.assert_frame_equal(initial[MARKET_COLUMNS], changed[MARKET_COLUMNS])
    assert initial.loc["current", "market_title_based"] == 1
    assert initial.loc["current", "market_single_bid_rate"] == pytest.approx(1 / 7)
    assert initial.loc["current", "market_single_bid_unusual"] == pytest.approx(6 / 7)


def test_selected_columns_do_not_use_current_award_outcomes_or_winner():
    rows = [tender(f"prior-{i}", 2024) for i in range(5)] + [tender("current", 2025)]
    initial = features(rows)
    changed_rows = rows[:-1] + [
        tender(
            "current",
            2025,
            was_awarded=0,
            n_awards=0,
            total_awarded_eur=0.0,
            awarded_value_ratio=0.0,
            days_to_first_award=700.0,
            last_award_date=pd.NaT,
        )
    ]
    # Changing all supplier identities keeps historical concentration unchanged;
    # current winner-dependent pair features may change but are not selected.
    changed = features(changed_rows, supplier="810999999")
    pd.testing.assert_frame_equal(initial[MARKET_CLOSE_FEATURES], changed[MARKET_CLOSE_FEATURES])
    assert not set(MARKET_CLOSE_FEATURES) & EXCLUDED_CURRENT_OUTCOMES
    assert "was_awarded" not in MARKET_CLOSE_FEATURES
    assert "same_scope_log_ratio" not in MARKET_CLOSE_FEATURES


def test_missing_bid_observations_do_not_invent_market_competition():
    rows = [tender(f"prior-{i}", 2024, bidder_data_observed=False) for i in range(5)] + [
        tender("current", 2025, num_bidders=1)
    ]
    actual = features(rows).loc["current"]
    assert actual.market_peer_n == 5
    assert actual.market_bid_observed_n == 0
    assert np.isnan(actual.market_single_bid_unusual)
