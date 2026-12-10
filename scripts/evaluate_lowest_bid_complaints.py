"""Registered complaints by bid outcome, for the published bid comparison.

An exploratory check, not part of the frozen plan of the bid comparison. It
counts how often the compared tenders received a registered OSHP complaint:
when the lowest bid won, when a dearer bid won by less than the rule, and when
the tender is listed. It also gives the odds ratio for listed tenders within
strata of the complaint model's score, over all years and for the model's
out-of-sample year 2025. A complaint is filed after the award, possibly by
the cheaper bidder that lost, so the check is no forecast and no finding of
wrongdoing. The output file must be new.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from procurement_review.evaluation import load_registration_scores  # noqa: E402
from procurement_review.lowest_bid import load_lowest_bid_cases  # noqa: E402
from procurement_review.lowest_bid_complaints import (  # noqa: E402
    STATUS,
    complaint_comparison,
)
from procurement_review.municipalities import load_registered_complaints  # noqa: E402
from thesis.lineage import file_sha256  # noqa: E402

CAVEAT = (
    "Not in the frozen plan. A complaint is filed after the award decision, possibly by "
    "a cheaper bidder that lost; who filed it is not recorded here. More complaints among "
    "listed tenders show which tenders bidders contest, not that a rule was broken. Model scores "
    "of 2023 and 2024 come from the years the model was trained on; 2025 is its "
    "out-of-sample year."
)


def evaluate(
    comparison: Path, gold: Path, awards: Path, model: Path, labels: Path, output: Path
) -> dict:
    if output.exists():
        raise ValueError("Choose a new output file; published results are never overwritten")
    manifest, cases = load_lowest_bid_cases(comparison, gold, awards)
    if cases.empty:
        raise ValueError("The bid comparison does not belong to this dataset")
    model_manifest, scores = load_registration_scores(model, gold, awards)
    if scores.empty:
        raise ValueError("The complaint model does not belong to this dataset")
    labels_sha = (model_manifest.get("inputs") or {}).get("labels", {}).get("sha256")
    complaints = load_registered_complaints(labels, labels_sha)
    if complaints.empty:
        raise ValueError("The labels are not the snapshot the complaint model used")
    result = {
        "schema_version": 1,
        "status": STATUS,
        "question": "Do bidders contest the listed tenders more often than other compared "
        "tenders, also among tenders that the complaint model scores alike?",
        "endpoint": model_manifest["endpoint"],
        "caveat": CAVEAT,
        "rule": manifest["rule"],
        **complaint_comparison(cases, complaints, scores),
        "comparison_cases_sha256": manifest["cases_sha256"],
        "labels_sha256": file_sha256(labels),
        "model_scores_sha256": model_manifest["scores_sha256"],
        "gold_sha256": file_sha256(gold),
        "awards_sha256": file_sha256(awards),
    }
    with output.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("comparison", "gold", "awards", "model", "labels", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(args.comparison, args.gold, args.awards, args.model, args.labels, args.output)
    adjusted = result["within_model_score_strata"]
    low, point, high = (
        "n/a" if adjusted[key] is None else f"{adjusted[key]:.2f}"
        for key in ("odds_ratio_low", "odds_ratio", "odds_ratio_high")
    )
    print(json.dumps(result["by_outcome"], indent=2))
    print(f"odds ratio within score strata {point} [{low}, {high}]")


if __name__ == "__main__":
    main()
