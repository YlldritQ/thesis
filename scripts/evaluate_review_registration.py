"""Recompute the frozen 2025/2026 formal-review registration evaluation.

The target is any documented OSHP complaint, regardless of its outcome.
The 100/235 and 5/10/20% reporting budgets were declared in the model protocol.
The 85-case reference and each year's original-ensemble workload are descriptive
workload comparisons; they do not select or tune a model. This script performs
no training and requires the exact frozen heldout score population.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from procurement_review.review_detection import flag_metrics, ranking_metrics
from thesis.lineage import file_sha256

YEARS = (2025, 2026)


def _read(path: Path, required: set[str]) -> pd.DataFrame:
    # Exact score round-tripping protects rankings at near-equal boundaries.
    frame = pd.read_csv(path, float_precision="round_trip")
    if missing := ({"ocid"} | required).difference(frame.columns):
        raise ValueError(f"{path.name} is missing columns: {sorted(missing)}")
    if frame.ocid.isna().any() or frame.ocid.astype(str).str.strip().eq("").any():
        raise ValueError(f"{path.name} requires nonempty OCIDs")
    return frame.set_index("ocid", verify_integrity=True)


def evaluate(labels: Path, scores: Path, baselines: Path, freeze: Path, output: Path) -> dict:
    if output.exists():
        raise ValueError("Choose a new output file; published results are never overwritten")
    metadata = json.loads(freeze.read_text())
    if file_sha256(scores) != metadata.get("scores_sha256"):
        raise ValueError("Scores differ from the frozen heldout artifact")
    truth_table = _read(labels, {"year", "coverage_status", "label_any_review"})
    score_table = _read(
        scores,
        {
            "year",
            "candidate",
            "estimated_value",
            "recorded_bidders",
            "flag_recall_80",
            "flag_recall_90",
            "flag_recall_95",
        },
    )
    baseline_table = _read(baselines, {"year", "screen_status", "rule_score", "ensemble_score"})
    eligible = truth_table.index[
        truth_table.year.isin(YEARS) & truth_table.coverage_status.eq("covered")
    ]
    if set(eligible) != set(score_table.index):
        raise ValueError("Scores must cover exactly the covered 2025/2026 evaluation cohort")
    if not eligible.isin(baseline_table.index).all():
        raise ValueError("Baselines do not cover every evaluation tender")
    if not truth_table.loc[eligible, "label_any_review"].isin([0, 1]).all():
        raise ValueError("Covered evaluation targets must be explicit binary registry labels")
    if baseline_table.loc[eligible, "screen_status"].isna().any():
        raise ValueError("Baseline screening statuses must not be missing")
    if not np.isfinite(baseline_table.loc[eligible, ["rule_score", "ensemble_score"]]).all().all():
        raise ValueError("Baseline scores must be finite for every evaluation tender")
    result = {
        "endpoint": "documented_OSHP_complaint_registration_regardless_of_outcome",
        "selected": "cat_close_d6_unweighted",
        "years": {},
        "inputs_sha256": {
            name: file_sha256(path)
            for name, path in (
                ("labels", labels),
                ("scores", scores),
                ("baselines", baselines),
                ("freeze", freeze),
            )
        },
    }
    for year in YEARS:
        ids = truth_table.index[
            truth_table.year.eq(year) & truth_table.coverage_status.eq("covered")
        ]
        if not len(ids) or set(ids) != set(score_table.index[score_table.year.eq(year)]):
            raise ValueError(f"Scores do not cover the exact nonempty {year} cohort")
        if not baseline_table.loc[ids, "year"].eq(year).all():
            raise ValueError(f"Baseline year differs from the frozen {year} cohort")
        target = truth_table.loc[ids, "label_any_review"].astype(int)
        candidate = score_table.loc[ids]
        reference = baseline_table.loc[ids]
        original_workload = int(reference.ensemble_score.ge(0.5).sum())
        if original_workload < 1:
            raise ValueError("The frozen workload comparison requires a nonempty reference queue")
        strategies = {
            "new_candidate": candidate.candidate,
            "estimated_value": candidate.estimated_value.fillna(-1),
            "recorded_bidders": candidate.recorded_bidders.fillna(-1),
            "original_ensemble": reference.ensemble_score,
        }
        year_result = {
            "n": len(ids),
            "positive": int(target.sum()),
            "rankings": {
                name: ranking_metrics(target, values, budgets=(85, 100, 235, original_workload))
                for name, values in strategies.items()
            },
            "flags": {},
        }
        flags = {
            "strict_priority": reference.screen_status.eq("review"),
            "priority_or_source_check": reference.screen_status.isin(["review", "source_check"]),
            "original_rules": reference.rule_score.ge(0.5),
            "original_ensemble": reference.ensemble_score.ge(0.5),
            **{
                f"candidate_recall{target_recall}": candidate[f"flag_recall_{target_recall}"]
                for target_recall in (80, 90, 95)
            },
        }
        year_result["flags"] = {
            name: flag_metrics(target, selected) for name, selected in flags.items()
        }
        result["years"][str(year)] = year_result
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("labels", "scores", "baselines", "freeze", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(**vars(args))
    total = sum(year["n"] for year in result["years"].values())
    print(f"Evaluated {total} tenders across 2025 and 2026; saved {args.output}")


if __name__ == "__main__":
    main()
