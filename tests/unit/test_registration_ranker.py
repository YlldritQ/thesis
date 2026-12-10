"""Temporal and identity boundaries for the formal-review feature builder."""

import numpy as np
import pandas as pd
import pytest

from procurement_review.registration_ranker import build_registration_features


def snapshot():
    rows = []
    for year in range(2020, 2026):
        for item in range(6):
            rows.append(
                {
                    "ocid": f"case-{year}-{item}",
                    "year": year,
                    "start_date": pd.Timestamp(year=year, month=3, day=1, tz="UTC"),
                    "end_date": pd.Timestamp(year=year, month=4, day=1, tz="UTC"),
                    "title": "Furnizimi me pajisje",
                    "procuring_entity_id": "buyer-1",
                    "procuring_entity_name": "Authority",
                    "category": "goods",
                    "procedure_subtype": "standard_open",
                    "award_criteria": "lowest_price",
                    "estimated_value_eur": 1000 * (item + 1),
                    "num_lots": 1,
                    "num_bidders": item + 1,
                    "bidder_data_observed": True,
                    "bidder_data_missing": 0,
                    "days_tender_open": 31,
                }
            )
    gold = pd.DataFrame(rows).set_index("ocid")
    labels = pd.DataFrame({"label_any_review": 0.0, "first_filed_date": ""}, index=gold.index)
    return gold, labels


def test_current_year_target_cannot_change_current_year_features():
    gold, labels = snapshot()
    before = build_registration_features(gold, labels)
    target = gold.index[gold.year.eq(2025)]
    labels.loc[target, "label_any_review"] = 1
    # Even a source date earlier than the compiled tender year cannot make the
    # current procurement's own review a historical predictor of itself.
    labels.loc[target, "first_filed_date"] = "2023-03-01"
    after = build_registration_features(gold, labels)
    pd.testing.assert_frame_equal(before.loc[target], after.loc[target])


def test_review_history_requires_filing_strictly_before_year_start():
    gold, labels = snapshot()
    labels.loc["case-2020-0", ["label_any_review", "first_filed_date"]] = [
        1,
        "2021-01-01",
    ]
    result = build_registration_features(gold, labels)
    assert result.loc["case-2021-0", "buyer_log_review_count"] == 0
    assert result.loc["case-2022-0", "buyer_log_review_count"] == pytest.approx(np.log(2))


def test_unfinished_historical_bidding_does_not_enter_bid_context():
    gold, labels = snapshot()
    gold.loc[gold.year.eq(2020), "end_date"] = pd.Timestamp("2022-01-01", tz="UTC")
    result = build_registration_features(gold, labels)
    assert pd.isna(result.loc["case-2021-0", "buyer_historical_single_share"])
    assert pd.isna(result.loc["case-2020-0", "buyer_value_percentile"])


def test_source_identity_and_target_domain_are_checked():
    gold, labels = snapshot()
    with pytest.raises(ValueError, match="same source"):
        build_registration_features(gold, labels.iloc[1:])
    with pytest.raises(ValueError, match="unique OCIDs"):
        build_registration_features(pd.concat([gold, gold.iloc[:1]]), labels)
    labels.iloc[0, 0] = 2
    with pytest.raises(ValueError, match="binary"):
        build_registration_features(gold, labels)


def test_unknown_labels_are_preserved_and_current_outcomes_excluded():
    gold, labels = snapshot()
    labels.iloc[0, 0] = np.nan
    gold["was_awarded"] = 1
    gold["days_to_first_award"] = 99
    result = build_registration_features(gold, labels)
    assert pd.isna(labels.iloc[0, 0])
    assert not {
        "label_any_review",
        "first_filed_date",
        "was_awarded",
        "days_to_first_award",
        "minimum_archive_elapsed_log_days",
    }.intersection(result.columns)


def test_future_scoring_year_is_not_silently_dropped():
    gold, labels = snapshot()
    future = gold.iloc[:1].copy()
    future.index = pd.Index(["case-2027-0"], name="ocid")
    future["year"] = 2027
    future["start_date"] = pd.Timestamp("2027-03-01", tz="UTC")
    future["end_date"] = pd.Timestamp("2027-04-01", tz="UTC")
    gold = pd.concat([gold, future])
    labels = labels.reindex(gold.index)
    result = build_registration_features(gold, labels)
    assert "case-2027-0" in result.index
    with pytest.raises(ValueError, match="contain no source"):
        build_registration_features(gold, labels, years=[2028])


def test_older_scoring_is_explicit_and_does_not_change_covered_features():
    gold, labels = snapshot()
    old = gold.iloc[:1].copy()
    old.index = pd.Index(["case-2018-0"], name="ocid")
    old["year"] = 2018
    old["start_date"] = pd.Timestamp("2018-03-01", tz="UTC")
    old["end_date"] = pd.Timestamp("2018-04-01", tz="UTC")
    gold = pd.concat([gold, old])
    labels = labels.reindex(gold.index)
    covered = build_registration_features(gold, labels)
    all_dated = build_registration_features(gold, labels, allow_uncovered_years=True)
    assert "case-2018-0" not in covered.index
    assert "case-2018-0" in all_dated.index
    assert pd.isna(labels.loc["case-2018-0", "label_any_review"])
    pd.testing.assert_frame_equal(covered, all_dated.loc[covered.index])


def test_missing_source_year_is_not_invented_for_scoring():
    gold, labels = snapshot()
    gold.loc["case-2020-0", "year"] = np.nan
    features = build_registration_features(gold, labels, allow_uncovered_years=True)
    assert "case-2020-0" not in features.index
