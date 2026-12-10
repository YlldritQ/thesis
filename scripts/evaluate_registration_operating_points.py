"""Measure the frozen complaint ranking (v2) by plain accuracy.

No model is fitted. A registered OSHP complaint is the positive class; a
selected tender without one and an unselected tender with one are both errors.
Two cut-offs are set on the 2024 fold's out-of-sample scores (model fitted on
2020-2023) and applied unchanged to the published scores of the refitted
model, exactly as the 80/90/95% presets were made:

* ``fewest_errors``: the cut-off with the fewest wrong calls (FP + FN);
* ``break_even``: the lowest cut-off whose list is no worse than selecting nothing.

Both were defined after the 2025 confirmation had been read. 2025 is therefore
a re-used year for them and its figures are descriptive, not a new test.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import pandas as pd

from procurement_review.evaluation import load_registration_scores
from procurement_review.operating_points import (
    ACCURACY_POINTS,
    ENDPOINT,
    NO_SELECTION,
    RECALL_PRESETS,
    break_even_cutoff,
    confusion,
    fewest_errors_cutoff,
    gain_interval,
    select,
    validate_cutoff_order,
)
from procurement_review.review_detection import recall_operating_point
from thesis.lineage import file_sha256

FOLD_YEARS = (2021, 2022, 2023, 2024)
COHORT_YEARS = (2025, 2026)
RULES = {"fewest_errors": fewest_errors_cutoff, "break_even": break_even_cutoff}
LIMITATIONS = [
    "The two accuracy cut-offs were defined after the 2025 confirmation results had been read; "
    "2025 is a re-used year for them and no untouched cohort exists.",
    "Accuracy is dominated by tenders without a complaint: selecting nothing is already correct "
    "for every tender without one.",
    "A registered complaint is the positive class regardless of its outcome; no recorded "
    "complaint is not proof of clean procurement.",
    "The interval holds the cut-off fixed and leaves out the uncertainty of choosing it on "
    "another year.",
    "The 2026 cohort has 20 registered complaints and a short follow-up; its counts are "
    "descriptive only.",
    "Scores for 2020-2024 are in-sample after the refit; list lengths for those years are not "
    "out-of-sample results.",
]


def _fold(folder: Path, year: int, labels: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    scores = pd.read_csv(folder / f"fold{year}.csv", float_precision="round_trip").set_index(
        "ocid", verify_integrity=True
    )["score"]
    ids = labels.index[labels.year.eq(year) & labels.coverage_status.eq("covered")]
    if set(ids) != set(scores.index):
        raise ValueError(f"Fold {year} does not cover the exact development cohort")
    return labels.loc[scores.index, "label_any_review"].astype(int), scores


def _recall_cutoff(truth: pd.Series, scores: pd.Series, target: float) -> float:
    """Score of the last tender in the shortest list reaching ``target`` of the complaints."""
    ordered = pd.DataFrame({"score": scores.to_numpy(), "ocid": scores.index.to_numpy()})
    ordered = ordered.sort_values(["score", "ocid"], ascending=[False, True], kind="mergesort")
    size = recall_operating_point(truth, scores, target)["flagged_tenders"]
    return float(ordered.score.iloc[size - 1])


def _check_frozen_record(development: dict, selection: dict) -> None:
    """The fold files must be the ones behind the frozen presets and their transfer study."""
    truth, scores = development[2024]
    for level, cutoff in selection["score_cutoffs_from_fold_2024"].items():
        if _recall_cutoff(truth, scores, float(level)) != cutoff or (
            scores.ge(cutoff).mean() != selection["flagged_share_on_fold_2024"][level]
        ):
            raise ValueError("The 2024 fold does not reproduce the frozen preset cut-offs")
    for row in selection["cutoff_transfer"]["table"]:
        moved = _recall_cutoff(*development[row["from"]], row["target"])
        later_truth, later_scores = development[row["to"]]
        selected = later_scores.ge(moved)
        recall = float(later_truth[selected].sum() / later_truth.sum())
        if not (
            math.isclose(recall, row["raw_recall"], rel_tol=1e-12)
            and math.isclose(float(selected.mean()), row["raw_workload"], rel_tol=1e-12)
        ):
            raise ValueError("The fold scores do not reproduce the frozen transfer study")


def evaluate(
    labels: Path,
    folds: Path,
    selection: Path,
    model: Path,
    gold: Path,
    awards: Path,
    output: Path,
    report: Path,
) -> dict:
    if output.exists() or report.exists():
        raise ValueError("Choose new output files; published results are never overwritten")
    truth = pd.read_csv(labels).set_index("ocid", verify_integrity=True)
    frozen = json.loads(selection.read_text())
    development = {year: _fold(folds, year, truth) for year in FOLD_YEARS}
    _check_frozen_record(development, frozen)

    cutoffs = {name: rule(*development[2024]) for name, rule in RULES.items()}
    if any(value is None for value in cutoffs.values()):
        raise ValueError("No list beats selecting nothing on the 2024 fold")
    shortest_tie = fewest_errors_cutoff(*development[2024], longest=False)
    presets = {
        f"recall{round(float(level) * 100)}": cutoff
        for level, cutoff in frozen["score_cutoffs_from_fold_2024"].items()
    }
    if tuple(presets) != RECALL_PRESETS:
        raise ValueError("Unexpected preset levels in the frozen selection")
    # The dashboard nests the lists, so a report with another order must never be written.
    validate_cutoff_order([*cutoffs.values(), *presets.values()])

    manifest, published = load_registration_scores(model, gold, awards)
    if published.empty:
        raise ValueError("The published scores do not match this dataset")
    frozen_cutoffs = frozen["score_cutoffs_from_fold_2024"]
    if manifest["model"] != frozen["winner_model"] or manifest["thresholds"] != frozen_cutoffs:
        raise ValueError("The published model is not the frozen selection")
    published = published.set_index("ocid", verify_integrity=True)

    result = {
        "endpoint": ENDPOINT,
        "model": manifest["model"],
        "status": "post_confirmation_addendum",
        "cutoffs_from_fold_2024": {**cutoffs, **presets},
        "fewest_errors_tie": {
            "rule": "Equally good cut-offs on the 2024 fold go to the lowest one (longest list).",
            "longest": cutoffs["fewest_errors"],
            "shortest": shortest_tie,
        },
        "development": {
            "fold_2024_where_cutoffs_were_set": {
                NO_SELECTION: confusion(*_selected(development[2024], None)),
                **{
                    name: confusion(*_selected(development[2024], cutoff))
                    for name, cutoff in cutoffs.items()
                },
            },
            "transfer_to_next_year": [],
        },
        "cohorts": {},
        "selected_per_year_all_scored": {},
        "inputs_sha256": {
            "labels": file_sha256(labels),
            "selection": file_sha256(selection),
            "scores": file_sha256(model / "scores.csv"),
            **{f"fold{year}": file_sha256(folds / f"fold{year}.csv") for year in FOLD_YEARS},
        },
        "limitations": LIMITATIONS,
    }
    for earlier, later in zip(FOLD_YEARS, FOLD_YEARS[1:]):
        moved = {name: rule(*development[earlier]) for name, rule in RULES.items()}
        result["development"]["transfer_to_next_year"].append(
            {
                "set_on": earlier,
                "applied_to": later,
                "cutoffs": moved,
                "points": {
                    NO_SELECTION: confusion(*_selected(development[later], None)),
                    **{
                        name: confusion(*_selected(development[later], cutoff))
                        for name, cutoff in moved.items()
                    },
                },
            }
        )

    for year in COHORT_YEARS:
        rows = published.loc[published.year.eq(year) & published.coverage_status.eq("covered")]
        ids = truth.index[truth.year.eq(year) & truth.coverage_status.eq("covered")]
        if set(ids) != set(rows.index):
            raise ValueError(f"Published scores do not cover the exact {year} cohort")
        target = truth.loc[rows.index, "label_any_review"].astype(int)
        flags = {name: select(rows.review_score, cutoff) for name, cutoff in cutoffs.items()}
        for name, cutoff in presets.items():
            flags[name] = rows[f"flag_{name}"]
            if not flags[name].eq(rows.review_score.ge(cutoff)).all():
                raise ValueError("Published preset flags disagree with the frozen cut-offs")
        entry = {
            "points": {
                NO_SELECTION: confusion(target, pd.Series(False, index=target.index)),
                **{name: confusion(target, flag) for name, flag in flags.items()},
            },
            "gain_interval95": {name: gain_interval(target, flags[name]) for name in cutoffs},
            "shortest_tie": confusion(target, select(rows.review_score, shortest_tie)),
        }
        hindsight = fewest_errors_cutoff(target, rows.review_score)
        entry["best_cutoff_in_hindsight"] = {
            "cutoff": hindsight,
            **confusion(target, select(rows.review_score, hindsight)),
        }
        result["cohorts"][str(year)] = entry

    for name, cutoff in {**cutoffs, **presets}.items():
        counts = published.loc[published.review_score.ge(cutoff)].groupby("year").size()
        result["selected_per_year_all_scored"][name] = {
            **{str(int(year)): int(count) for year, count in counts.items()},
            "all_years": int(counts.sum()),
        }

    payload = {
        "schema_version": 1,
        "endpoint": ENDPOINT,
        "model": manifest["model"],
        "gold_sha256": file_sha256(gold),
        "awards_sha256": file_sha256(awards),
        "scores_sha256": file_sha256(model / "scores.csv"),
        "default_point": "fewest_errors",
        "points": [
            {"key": name, "cutoff": cutoffs[name], "set_on": "fold_2024_out_of_sample"}
            for name in ACCURACY_POINTS
        ]
        + [
            {"key": name, "cutoff": cutoff, "set_on": "fold_2024_out_of_sample"}
            for name, cutoff in presets.items()
        ],
        "cohorts": result["cohorts"],
        "development": result["development"],
        "selected_per_year_all_scored": result["selected_per_year_all_scored"],
        "limitations": LIMITATIONS,
        "results_path": output.as_posix(),
        "results_sha256": None,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    payload["results_sha256"] = file_sha256(output)
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open("x") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    return result


def _selected(fold: tuple[pd.Series, pd.Series], cutoff: float | None):
    truth, scores = fold
    return truth, select(scores, cutoff)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("labels", "folds", "selection", "model", "gold", "awards", "output", "report"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(
        args.labels,
        args.folds,
        args.selection,
        args.model,
        args.gold,
        args.awards,
        args.output,
        args.report,
    )
    point = result["cohorts"]["2025"]["points"]["fewest_errors"]
    print(
        f"2025, fewest errors: {point['flagged_tenders']} selected, "
        f"{point['true_positive']} with a complaint, {point['false_positive']} without, "
        f"{point['false_negative']} missed; accuracy {point['accuracy']:.4f} against "
        f"{point['accuracy_without_selection']:.4f} without selection. Saved {args.output}"
    )


if __name__ == "__main__":
    main()
