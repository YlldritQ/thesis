"""Explanations of the promoted registered-review ranker (v2)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from procurement_review.registration_explain import (
    BASE_COLUMN,
    FEATURE_GROUP,
    FEATURE_LABEL_SQ,
    GROUP_LABELS_SQ,
    MODEL_COLUMNS,
    by_group,
    by_label,
    global_importance,
    load_group_importance,
    load_registration_explanations,
)
from thesis.lineage import file_sha256

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "data/models/review_registration_v2"
EXPLANATIONS = ROOT / "data/models/review_registration_v2_explanations"


def test_every_model_feature_has_one_group_and_one_albanian_label():
    assert set(FEATURE_GROUP) == set(MODEL_COLUMNS) == set(FEATURE_LABEL_SQ)
    assert set(FEATURE_GROUP.values()) == set(GROUP_LABELS_SQ)
    assert all(label.strip() for label in FEATURE_LABEL_SQ.values())
    # Only the two month components share a label; they are shown as one bar.
    labels = pd.Series(FEATURE_LABEL_SQ)
    shared = labels[labels.duplicated(keep=False)]
    assert set(shared.index) == {"month_sin", "month_cos"}


def test_contributions_are_summed_by_label_and_group_without_the_base_value():
    row = pd.Series(0.0, index=MODEL_COLUMNS + [BASE_COLUMN])
    row["month_sin"], row["month_cos"], row["log_bidders"] = 0.25, -0.75, 0.4
    row["bd_cases_max"], row[BASE_COLUMN] = -0.1, -4.0
    shown = by_label(row)
    assert shown.index[0] == FEATURE_LABEL_SQ["month_sin"] and shown.iloc[0] == -0.5
    assert shown[FEATURE_LABEL_SQ["log_bidders"]] == 0.4
    assert BASE_COLUMN not in shown.index and len(shown) == len(MODEL_COLUMNS) - 1
    groups = by_group(pd.DataFrame([row]))
    assert list(groups.columns) == list(GROUP_LABELS_SQ)
    assert groups.loc[0, "tender"] == -0.5 and groups.loc[0, "competition"] == 0.4
    assert np.isclose(groups.loc[0].sum(), row.drop(BASE_COLUMN).sum())
    importance = global_importance(pd.DataFrame([row, -row]))
    assert np.isclose(importance.share.sum(), 1.0)
    assert importance.index[0] == "month_cos"


def test_published_explanations_match_the_published_scores():
    manifest, frame = load_registration_explanations(EXPLANATIONS, MODEL / "scores.csv")
    assert manifest and manifest["model"] == "history_d8_s5"
    scores = pd.read_csv(MODEL / "scores.csv", float_precision="round_trip").set_index(
        "ocid", verify_integrity=True
    )
    published = json.loads((MODEL / "manifest.json").read_text())
    assert manifest["scores_sha256"] == published["outputs"]["scores.csv"]
    assert manifest["model_sha256"] == published["outputs"]["model.joblib"]
    assert manifest["published_scores_reproduced"] == len(scores) == len(frame)
    assert set(frame.index) == set(scores.index)
    assert manifest["max_additivity_error"] < 1e-9
    assert np.isfinite(frame.to_numpy()).all()
    # Contributions rebuild the mean log-odds, which orders tenders like the score.
    log_odds = frame.sum(axis=1)
    cohort = scores.index[scores.split.eq("confirmation2025")]
    assert log_odds.loc[cohort].corr(scores.loc[cohort, "review_score"], method="spearman") > 0.999
    rebuilt = 1 / (1 + np.exp(-log_odds.loc[cohort]))
    assert (rebuilt - scores.loc[cohort, "review_score"]).abs().max() < 0.05
    groups = load_group_importance(EXPLANATIONS, MODEL / "scores.csv")
    assert set(groups.group) == set(GROUP_LABELS_SQ) and np.isclose(groups.share.sum(), 1.0)
    assert groups.features.sum() == len(MODEL_COLUMNS)
    recomputed = by_group(frame.loc[cohort]).abs().mean()
    stored = groups.set_index("group").mean_abs_contribution
    assert np.allclose(recomputed.loc[stored.index], stored, atol=2e-3)
    for name, digest in manifest["outputs"].items():
        assert file_sha256(EXPLANATIONS / name) == digest


def test_explanations_are_withheld_when_they_do_not_belong_to_the_scores(tmp_path):
    copy = tmp_path / "explanations"
    shutil.copytree(EXPLANATIONS, copy)
    other_scores = tmp_path / "scores.csv"
    other_scores.write_text((MODEL / "scores.csv").read_text() + "\n")
    manifest, frame = load_registration_explanations(copy, other_scores)
    assert manifest == {} and frame.empty
    assert load_group_importance(copy, other_scores).empty
    table = copy / "group-importance-2025.csv"
    table.write_text(table.read_text().replace("tender", "tender ", 1))
    assert load_group_importance(copy, MODEL / "scores.csv").empty
    assert load_registration_explanations(tmp_path / "missing", MODEL / "scores.csv")[1].empty


def test_feature_dictionary_in_the_study_document_matches_the_code():
    text = (ROOT / "docs/review-ranking-experiment.md").read_text()
    for feature, label in FEATURE_LABEL_SQ.items():
        assert f"| `{feature}` | {label} |" in text


def test_headline_figures_in_the_readme_and_methodology_are_the_stored_v2_results():
    """The first numbers a reader sees must be those of the promoted model."""
    from procurement_review.review_detection import hits_within

    v1 = ROOT / "data/external/review_evaluation/registration"
    v2 = ROOT / "data/external/review_evaluation/registration_v2"
    results = json.loads((v2 / "results.json").read_text())["years"]
    same = json.loads((v2 / "confirmation-results.json").read_text())
    labels = pd.read_csv(v1 / "labels.csv").set_index("ocid")
    scores = pd.read_csv(v2 / "confirmation-scores.csv", float_precision="round_trip").set_index(
        "ocid"
    )
    cohort = labels.index[labels.year.eq(2025) & labels.coverage_status.eq("covered")]
    truth = labels.loc[cohort, "label_any_review"].astype(int)
    at_3009 = hits_within(truth, scores.loc[cohort, "score"], 3009)
    preset = results["2025"]["flags"]["v2_recall95"]
    small = results["2026"]["flags"]["v2_recall95"]
    broad = results["2025"]["same_workload"]["v1_recall95"]

    def sq(number: int) -> str:
        return f"{number:,}".replace(",", " ")

    readme = " ".join((ROOT / "README.md").read_text().split())
    for expected in (
        f"| Raste të gjetura në 3 009 tenderë | 449 | 630 | **{at_3009}** |",
        f"| Raste të gjetura në {sq(broad['flagged_tenders'])} tenderë | — | "
        f"{broad['v1_found']} | **{broad['v2_found']}** |",
        f"përzgjedh {sq(preset['flagged_tenders'])} tenderë dhe gjen "
        f"{preset['flagged_registered_reviews']} nga {preset['registered_review_tenders']} raste",
        f"gjen {small['flagged_registered_reviews']} nga {small['registered_review_tenders']} "
        f"raste me {small['flagged_tenders']} tenderë",
    ):
        assert expected in readme, expected
    minimal = same["years"]["2025"]["same_hits"]["v1_preset95"]
    assert (
        minimal["hits"] == broad["v1_found"]
        and minimal["new_flags"] == broad["v2_flags_for_v1_found"]
    )
    assert (
        f"| Tenderë të nevojshëm për {minimal['hits']} raste (94,1%) | — | "
        f"{sq(minimal['v1_min_flags'])} | **{sq(minimal['new_flags'])}** |"
    ) in readme
    methodology = " ".join((ROOT / "docs/methodology.md").read_text().split())
    for expected in (
        f"retrieves {broad['v2_found']} with the same {broad['flagged_tenders']:,} flags",
        f"flags {preset['flagged_tenders']:,} tenders and retrieves "
        f"{preset['flagged_registered_reviews']}",
        f"v2 retrieves {small['flagged_registered_reviews']} with {small['flagged_tenders']} flags",
    ):
        assert expected in methodology, expected
