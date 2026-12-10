"""Cut-offs of the frozen complaint ranking judged by plain accuracy."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.isotonic import IsotonicRegression

from procurement_review.operating_points import (
    break_even_cutoff,
    confusion,
    fewest_errors_cutoff,
    gain_interval,
    load_operating_points,
    select,
)
from thesis.lineage import file_sha256

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "data/external/review_evaluation/registration_v2_accuracy"
REPORT = ROOT / "data/models/review_registration_v2_operating_points.json"
MODEL = ROOT / "data/models/review_registration_v2"
GOLD, AWARDS = ROOT / "data/gold/tender_summary.parquet", ROOT / "data/silver/awards.parquet"
LABELS = ROOT / "data/external/review_evaluation/registration/labels.csv"
SELECTION = ROOT / "data/external/review_evaluation/registration_v2/selected-freeze.json"
CELLS = ("true_positive", "false_positive", "false_negative", "true_negative")


def test_confusion_counts_false_positives_and_false_negatives_as_errors():
    labels = pd.Series([1, 1, 0, 0, 0], index=list("abcde"))
    flags = pd.Series([True, False, True, False, False], index=labels.index)
    cells = confusion(labels, flags)
    assert tuple(cells[name] for name in CELLS) == (1, 1, 1, 2)
    assert cells["errors"] == 2 and cells["accuracy"] == 0.6
    nothing = confusion(labels, pd.Series(False, index=labels.index))
    # Selecting nothing is already right for every tender without a complaint.
    assert nothing["accuracy"] == cells["accuracy_without_selection"] == 0.6
    assert nothing["errors"] == 2 and nothing["registered_review_precision"] is None
    with pytest.raises(ValueError):
        confusion(labels, flags.iloc[:4])


def test_fewest_errors_cutoff_handles_ties_and_hopeless_rankings():
    labels = pd.Series([1, 1, 0, 1, 0, 0], index=list("abcdef"))
    scores = pd.Series([0.9, 0.8, 0.7, 0.6, 0.5, 0.4], index=labels.index)
    # TP - FP is 2 after two and after four tenders; the longer list is published.
    assert fewest_errors_cutoff(labels, scores) == 0.6
    assert fewest_errors_cutoff(labels, scores, longest=False) == 0.8
    assert break_even_cutoff(labels, scores) == 0.4
    assert select(scores, 0.6).sum() == 4
    # Tenders with one score are selected together, so a tie is never split.
    tied = pd.Series([0.9, 0.8, 0.8, 0.6, 0.5, 0.4], index=labels.index)
    assert fewest_errors_cutoff(labels, tied, longest=False) == 0.6
    # When no list beats selecting nothing there is no cut-off and nothing is selected.
    poor = pd.Series([0, 0, 1, 0], index=list("abcd"))
    ranking = pd.Series([4.0, 3.0, 2.0, 1.0], index=poor.index)
    assert fewest_errors_cutoff(poor, ranking) is None and break_even_cutoff(poor, ranking) is None
    assert not select(ranking, None).any()
    with pytest.raises(ValueError):
        fewest_errors_cutoff(labels, scores.iloc[:5])
    with pytest.raises(ValueError):
        fewest_errors_cutoff(pd.Series([], dtype=int), pd.Series([], dtype=float))


def test_gain_interval_counts_a_false_positive_against_the_list():
    labels = pd.Series([1] * 30 + [0] * 70, index=range(100))
    right = pd.Series([True] * 25 + [False] * 75, index=labels.index)
    first, second = gain_interval(labels, right, draws=500), gain_interval(labels, right, draws=500)
    assert first == second
    assert first["low"] < 0.25 < first["high"] and first["share_of_draws_above_zero"] == 1.0
    # 10 selected with a complaint and 30 without: accuracy falls by (10 - 30) / 100.
    wrong = pd.Series([True] * 10 + [False] * 20 + [True] * 30 + [False] * 40, index=labels.index)
    cells = confusion(labels, wrong)
    assert cells["accuracy"] - cells["accuracy_without_selection"] == pytest.approx(-0.2)
    interval = gain_interval(labels, wrong, draws=500)
    assert interval["low"] < -0.2 < interval["high"] < 0
    assert interval["share_of_draws_above_zero"] < 0.05
    # Resamples drawn in blocks are the ones a single large draw would give.
    assert gain_interval(labels, wrong, draws=600, seed=3)["low"] == float(
        np.percentile(
            np.where(wrong, np.where(labels == 1, 1, -1), 0)[
                np.random.default_rng(3).integers(0, 100, size=(600, 100))
            ].mean(axis=1),
            2.5,
        )
    )


def test_published_cutoff_is_the_isotonic_half_point_of_the_2024_fold():
    labels = pd.read_csv(LABELS).set_index("ocid", verify_integrity=True)
    scores = pd.read_csv(EVIDENCE / "folds/fold2024.csv", float_precision="round_trip").set_index(
        "ocid", verify_integrity=True
    )["score"]
    truth = labels.loc[scores.index, "label_any_review"].astype(int)
    fitted = IsotonicRegression(y_min=0, y_max=1, out_of_bounds="clip").fit_transform(
        scores.to_numpy(), truth.to_numpy()
    )
    cutoff = fewest_errors_cutoff(truth, scores)
    assert cutoff == float(scores.to_numpy()[fitted >= 0.5].min())
    published = {
        point["key"]: point["cutoff"] for point in json.loads(REPORT.read_text())["points"]
    }
    assert published["fewest_errors"] == cutoff
    assert published["break_even"] == break_even_cutoff(truth, scores)


def test_published_operating_points_match_frozen_scores(tmp_path):
    """Rerun the published evaluation and compare every displayed count."""
    from scripts.evaluate_registration_operating_points import evaluate

    for name, digest in json.loads((EVIDENCE / "artifact-manifest.json").read_text()).items():
        assert file_sha256(EVIDENCE / name) == digest
    report = load_operating_points(REPORT, GOLD, AWARDS, MODEL / "scores.csv")
    assert report and report["default_point"] == "fewest_errors"
    assert file_sha256(ROOT / report["results_path"]) == report["results_sha256"]
    results = evaluate(
        LABELS,
        EVIDENCE / "folds",
        SELECTION,
        MODEL,
        GOLD,
        AWARDS,
        tmp_path / "results.json",
        tmp_path / "report.json",
    )
    assert results == json.loads((EVIDENCE / "results.json").read_text())
    rerun = json.loads((tmp_path / "report.json").read_text())
    for key in ("points", "cohorts", "development", "selected_per_year_all_scored"):
        assert rerun[key] == report[key]

    y2025 = report["cohorts"]["2025"]["points"]
    assert tuple(y2025["fewest_errors"][name] for name in CELLS) == (99, 63, 624, 8263)
    assert y2025["none"]["errors"] == 723 and y2025["fewest_errors"]["errors"] == 687
    for year in ("2025", "2026"):
        for cells in report["cohorts"][year]["points"].values():
            assert sum(cells[name] for name in CELLS) == cells["population"]
            assert cells["accuracy"] == pytest.approx(1 - cells["errors"] / cells["population"])
    # Hindsight on 2025 itself cannot do much better than the cut-off carried over from 2024.
    assert report["cohorts"]["2025"]["best_cutoff_in_hindsight"]["errors"] == 686

    # The coverage presets are the frozen flags of the published confirmation.
    evaluation = json.loads(
        (ROOT / "data/models/review_registration_v2_evaluation.json").read_text()
    )
    shown = {(row["year"], row["strategy"]): row["metrics"] for row in evaluation["comparisons"]}
    for year in (2025, 2026):
        for level in (80, 90, 95):
            mine = report["cohorts"][str(year)]["points"][f"recall{level}"]
            frozen = shown[(year, f"v2_recall{level}")]
            assert mine["true_positive"] == frozen["flagged_registered_reviews"]
            assert mine["false_positive"] == frozen["flagged_without_registered_review"]
            assert mine["false_negative"] == frozen["missed_registered_reviews"]

    # Lists are nested: a broader cut-off never drops a tender of a narrower one.
    sizes = [
        report["selected_per_year_all_scored"][point["key"]]["all_years"]
        for point in report["points"]
    ]
    assert sizes == sorted(sizes) and sizes[0] == 1380


def test_operating_points_are_shown_only_for_their_dataset(tmp_path):
    scores = MODEL / "scores.csv"
    assert load_operating_points(tmp_path / "missing.json", GOLD, AWARDS, scores) == {}
    path = tmp_path / "report.json"
    stale = json.loads(REPORT.read_text())
    stale["scores_sha256"] = "0" * 64
    path.write_text(json.dumps(stale))
    assert load_operating_points(path, GOLD, AWARDS, scores) == {}
    # The earlier model has other scores, so these cut-offs are never applied to it.
    earlier = ROOT / "data/models/review_registration/scores.csv"
    assert load_operating_points(REPORT, GOLD, AWARDS, earlier) == {}
    for damage in (
        lambda report: report.update(points=list(reversed(report["points"]))),
        lambda report: report.update(points=["fewest_errors"]),
        lambda report: report.update(default_point="recall99"),
        lambda report: report["cohorts"]["2025"]["points"].pop("none"),
        lambda report: report["cohorts"].pop("2026"),
        lambda report: report["cohorts"]["2025"]["points"]["recall95"].pop("accuracy"),
        lambda report: report["cohorts"]["2025"]["points"]["recall95"].update(false_positive=1),
        lambda report: report["cohorts"]["2025"].pop("gain_interval95"),
        lambda report: report.pop("development"),
        lambda report: report.update(endpoint="official_corrective_order"),
    ):
        broken = json.loads(REPORT.read_text())
        damage(broken)
        path.write_text(json.dumps(broken))
        with pytest.raises(ValueError):
            load_operating_points(path, GOLD, AWARDS, scores)
