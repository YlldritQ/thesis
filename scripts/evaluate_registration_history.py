"""Recompute the 2025/2026 confirmation of the history ranker (v2) against v1.

No model is fitted. Both score files are frozen artifacts: v1 heldout scores
and the v2 confirmation scores written before 2025/2026 labels were joined.
2025 had been inspected before this round, so it is a non-independent
confirmation; the 2026 archive cohort has only 20 registered reviews.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from procurement_review.review_detection import (
    flag_metrics,
    hits_within,
    recall_band_workload,
    recall_operating_point,
)
from thesis.lineage import file_sha256

YEARS = (2025, 2026)


def evaluate(labels: Path, v1_scores: Path, v2_scores: Path, selection: Path, output: Path) -> dict:
    if output.exists():
        raise ValueError("Choose a new output file; published results are never overwritten")
    truth = pd.read_csv(labels).set_index("ocid", verify_integrity=True)
    old = pd.read_csv(v1_scores, float_precision="round_trip").set_index(
        "ocid", verify_integrity=True
    )
    new = pd.read_csv(v2_scores, float_precision="round_trip").set_index(
        "ocid", verify_integrity=True
    )
    cutoffs = json.loads(selection.read_text())["score_cutoffs_from_fold_2024"]
    result = {
        "endpoint": "documented_OSHP_complaint_registration_regardless_of_outcome",
        "selected": "history_d8_s5",
        "reference": "cat_close_d6_unweighted",
        "years": {},
        "inputs_sha256": {
            name: file_sha256(path)
            for name, path in (
                ("labels", labels),
                ("v1_scores", v1_scores),
                ("v2_scores", v2_scores),
                ("selection", selection),
            )
        },
    }
    for year in YEARS:
        ids = truth.index[truth.year.eq(year) & truth.coverage_status.eq("covered")]
        if set(ids) != set(old.index[old.year.eq(year)]) or set(ids) != set(
            new.index[new.year.eq(year)]
        ):
            raise ValueError(f"Scores do not cover the exact {year} cohort")
        target = truth.loc[ids, "label_any_review"].astype(int)
        scores = {"v1": old.loc[ids, "candidate"], "v2": new.loc[ids, "score"]}
        entry = {
            "n": len(ids),
            "positive": int(target.sum()),
            "ranking": {},
            "flags": {},
            "same_workload": {},
        }
        for name, values in scores.items():
            entry["ranking"][name] = {
                "mean_workload_recall_80_95": recall_band_workload(target, values),
                **{
                    f"recall{int(r * 100)}": recall_operating_point(target, values, r)
                    for r in (0.80, 0.90, 0.95)
                },
            }
        for level in (80, 90, 95):
            v1_flag = old.loc[ids, f"flag_recall_{level}"]
            v2_flag = scores["v2"].ge(cutoffs[str(level / 100)])
            entry["flags"][f"v1_recall{level}"] = flag_metrics(target, v1_flag)
            entry["flags"][f"v2_recall{level}"] = flag_metrics(target, v2_flag)
            size, found = int(v1_flag.sum()), int(target[v1_flag].sum())
            row = {
                "flagged_tenders": size,
                "v1_found": found,
                "v2_found": hits_within(target, scores["v2"], size),
            }
            if found:
                point = recall_operating_point(target, scores["v2"], found / int(target.sum()))
                row["v2_flags_for_v1_found"] = point["flagged_tenders"]
            entry["same_workload"][f"v1_recall{level}"] = row
        result["years"][str(year)] = entry
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("labels", "v1-scores", "v2-scores", "selection", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(args.labels, args.v1_scores, args.v2_scores, args.selection, args.output)
    print(f"Evaluated {sum(y['n'] for y in result['years'].values())} tenders; saved {args.output}")


if __name__ == "__main__":
    main()
