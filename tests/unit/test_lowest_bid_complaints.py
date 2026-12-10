from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from procurement_review.lowest_bid_complaints import (
    GROUPS,
    complaint_comparison,
    mantel_haenszel,
    outcome_groups,
)


def _cases() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ocid": ["a", "b", "c", "d", "e", "f"],
            "status": ["compared"] * 5 + ["no_award"],
            "winner_rank": [1, 2, 3, 1, 2, None],
            "much_more_expensive": [False, False, True, False, True, False],
        }
    )


def test_outcome_groups_cover_only_compared_tenders():
    groups = outcome_groups(_cases())
    assert groups.to_dict() == {
        "a": GROUPS[0],
        "b": GROUPS[1],
        "c": GROUPS[2],
        "d": GROUPS[0],
        "e": GROUPS[2],
    }


def test_mantel_haenszel_with_one_stratum_is_the_plain_odds_ratio():
    listed = np.array([True] * 10 + [False] * 20)
    complaint = np.array([True] * 6 + [False] * 4 + [True] * 5 + [False] * 15)
    value = mantel_haenszel(listed, complaint, np.zeros(30))
    assert value == pytest.approx((6 * 15) / (4 * 5))


def test_mantel_haenszel_without_discordant_cells_is_missing():
    listed = np.array([True, False])
    complaint = np.array([True, False])
    assert mantel_haenszel(listed, complaint, np.zeros(2)) is None


def test_complaint_comparison_counts_covered_tenders_and_the_out_of_sample_year():
    complaints = pd.Series({"a": 0.0, "b": 1.0, "c": 1.0, "d": np.nan, "e": 0.0, "f": 1.0})
    scores = pd.DataFrame(
        {
            "ocid": ["a", "b", "c", "d", "e", "f"],
            "review_score": [0.1, 0.2, 0.3, 0.4, 0.5, 0.6],
            "split": ["train", "train", "confirmation2025", "train", "confirmation2025", "train"],
        }
    )
    result = complaint_comparison(
        _cases(), complaints, scores, strata=2, out_of_sample_strata=1, draws=20
    )
    assert result["compared"] == 5
    assert result["with_label"] == 4
    assert result["by_outcome"][GROUPS[2]]["tenders"] == 2
    assert result["by_outcome"][GROUPS[2]]["with_complaint"] == 1
    assert result["by_outcome"][GROUPS[0]]["tenders"] == 1
    assert result["out_of_sample_year"]["by_outcome"][GROUPS[2]]["tenders"] == 2
    assert result["out_of_sample_year"]["by_outcome"][GROUPS[0]]["tenders"] == 0
    assert result["out_of_sample_year"]["by_outcome"][GROUPS[0]]["share"] is None


def test_identical_scores_form_one_stratum_and_no_complaints_give_no_ratio():
    cases = pd.DataFrame(
        {
            "ocid": [f"t{i}" for i in range(8)],
            "status": ["compared"] * 8,
            "winner_rank": [1, 2, 3, 1, 2, 4, 1, 1],
            "much_more_expensive": [False, False, True, False, False, True, False, False],
        }
    )
    scores = pd.DataFrame(
        {"ocid": cases["ocid"], "review_score": [0.5] * 8, "split": ["confirmation2025"] * 8}
    )
    complaints = pd.Series(0.0, index=cases["ocid"])
    result = complaint_comparison(cases, complaints, scores, draws=10)
    adjusted = result["within_model_score_strata"]
    assert adjusted["score_strata"] == 1
    assert adjusted["odds_ratio"] is None and adjusted["odds_ratio_low"] is None
    assert result["out_of_sample_year"]["within_model_score_strata"]["score_strata"] == 1
