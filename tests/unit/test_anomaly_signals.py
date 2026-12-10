"""Anomaly signals judged against registered complaints, without look-ahead."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from procurement_review.anomaly_signals import (
    FAMILIES,
    NOTICE_RULES,
    NOTICE_TIME_FEATURES,
    OPEN_DAYS_CAP,
    PUBLISHED_RULE_WEIGHTS,
    context_score,
    contributions,
    feature_matrix,
    fit_signal_weights,
    paired_ap_difference,
    rolling_detector_scores,
    rule_score,
    signal_metrics,
    top_share_flags,
    unsupervised_combinations,
    within_year_rank,
)
from thesis.anomaly.rules import RULES

ROOT = Path(__file__).resolve().parents[2]


def _tenders(n_per_year: int = 120, years=(2019, 2020, 2021), seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for year in years:
        for i in range(n_per_year):
            rows.append(
                {
                    "ocid": f"t-{year}-{i:04d}",
                    "year": year,
                    "log_estimated_eur": rng.normal(10, 2),
                    "num_lots": int(rng.integers(1, 4)),
                    "num_bidders": float(rng.integers(1, 8)) if rng.random() > 0.1 else np.nan,
                    "is_single_bidder": 0,
                    "is_zero_bidder": 0,
                    "days_tender_open": float(rng.integers(5, 90)),
                    "value_rank_within_category": rng.random(),
                    "value_rank_within_method": rng.random(),
                    "value_rank_within_entity": rng.random(),
                    "entity_tender_count": float(rng.integers(1, 200)),
                    "lot_value_mismatch": 0,
                    "end_before_start": 0,
                }
            )
    return pd.DataFrame(rows).set_index("ocid")


def test_notice_time_inputs_cap_the_open_period_and_leave_award_fields_out():
    tenders = _tenders()
    matrix = feature_matrix(tenders, "notice_time")
    assert list(matrix.columns) == list(NOTICE_TIME_FEATURES)
    assert matrix["days_tender_open"].max() <= OPEN_DAYS_CAP
    assert matrix["num_bidders"].isna().any()  # missing stays missing, never zero
    award_fields = {"days_to_first_award", "awarded_value_ratio", "n_awards", "was_awarded"}
    assert not award_fields & set(matrix.columns)


def test_a_later_tender_never_changes_an_earlier_score():
    params = {"knn": {"n_neighbors": 5}, "lof": {"n_neighbors": 10}}
    tenders = _tenders()
    before = rolling_detector_scores(tenders, "notice_time", params, [2020], ("knn", "lof", "hbos"))
    changed = tenders.copy()
    changed.loc[changed.year.eq(2021), "log_estimated_eur"] = 99.0
    after = rolling_detector_scores(changed, "notice_time", params, [2020], ("knn", "lof", "hbos"))
    pd.testing.assert_frame_equal(before, after)
    # Tenders of the scored year are not part of the fit, so the first year is in-sample.
    first = rolling_detector_scores(tenders, "notice_time", params, [2019], ("hbos",))
    assert not first["fitted_on_earlier_years"].any()
    assert before["fitted_on_earlier_years"].all()


def test_ranks_combinations_and_flags():
    year = pd.Series([2020] * 4 + [2021] * 4, index=list("abcdefgh"))
    scores = pd.DataFrame(
        {f: np.linspace(0, 1, 8) for f in FAMILIES}, index=year.index
    )  # every detector agrees
    ranks = within_year_rank(scores, year)
    assert ranks.loc["d", "iso"] == 1.0 and ranks.loc["e", "iso"] == 0.25
    combos = unsupervised_combinations(
        ranks, pd.Series(0.0, index=year.index), pd.Series(0.0, index=year.index), year
    )
    assert combos["mean4"].equals(ranks["iso"]) and combos["mean8"].equals(ranks["iso"])
    assert combos.loc["d", "vote4_count"] == 4 and combos.loc["c", "vote4_count"] == 0
    flags = top_share_flags(pd.Series([0.9, 0.9, 0.1, 0.2], index=["b", "a", "c", "d"]), 0.25)
    assert flags.tolist() == [False, True, False, False]  # a tie goes to the first OCID


def test_metrics_and_weights_are_consistent():
    rng = np.random.default_rng(1)
    signal = pd.Series(rng.random(400), index=[f"t{i:03d}" for i in range(400)])
    labels = (signal + rng.normal(0, 0.3, 400) > 1.0).astype(int)
    metrics = signal_metrics(labels, signal, share=0.1)
    cells = ("true_positive", "false_positive", "false_negative", "true_negative")
    assert sum(metrics[c] for c in cells) == 400 and metrics["flagged_tenders"] == 40
    assert metrics["lift"] > 1 and 0.5 < metrics["roc_auc"] <= 1
    inputs = pd.DataFrame({"signal": signal, "noise": rng.random(400)})
    model = fit_signal_weights(inputs, labels)
    parts = contributions(model, inputs)
    logit = model.named_steps["logit"]
    expected = model.decision_function(inputs.to_numpy()) - logit.intercept_[0]
    np.testing.assert_allclose(parts.sum(axis=1).to_numpy(), expected, atol=1e-10)
    same = paired_ap_difference({1: labels}, {1: signal}, {1: signal}, draws=50)
    assert same["difference"] == same["low"] == same["high"] == 0.0
    with pytest.raises(ValueError):
        signal_metrics(labels, signal.iloc[:10])


def test_rule_and_context_scores_match_the_published_release():
    gold = pd.read_parquet(
        ROOT / "data/gold/tender_summary.parquet",
        columns=[
            "rule_score",
            *[rule.code for rule in RULES],
            "log_value_z_within_entity",
            "log_value_z_within_category",
            "log_value_z_within_method",
            "bidders_z_within_entity",
            "bidders_z_within_category",
            "awarded_ratio_z_within_category",
            "context_score",
        ],
    )
    assert {r.code: r.weight for r in RULES if r.score_enabled} == PUBLISHED_RULE_WEIGHTS
    every_rule = [r.code for r in RULES]
    np.testing.assert_allclose(rule_score(gold, every_rule), gold["rule_score"], atol=1e-12)
    # The notice-time rule set leaves out the one weighted rule that needs award data.
    assert set(PUBLISHED_RULE_WEIGHTS) - set(NOTICE_RULES) == {"WINNER_TAKES_ALL_LARGE"}
    published_columns = [
        "log_value_z_within_entity",
        "log_value_z_within_category",
        "log_value_z_within_method",
        "bidders_z_within_entity",
        "bidders_z_within_category",
        "awarded_ratio_z_within_category",
    ]
    np.testing.assert_allclose(
        context_score(gold, published_columns), gold["context_score"], atol=1e-12
    )
