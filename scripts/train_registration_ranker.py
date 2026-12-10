"""Reproduce the frozen formal-review registration model in a new directory.

This fits the preselected configuration on covered2020–2024 cases and scores
covered years from2020 onward. Earlier years and ambiguous identity labels
remain outside this experiment. Cutoffs are copied from the2024 selection
file; no cutoff is learned from heldout outcomes.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from procurement_review.registration_ranker import (
    CATEGORICAL,
    CLOSING_FEATURES,
    MODEL_NAME,
    MODEL_PARAMETERS,
    MODEL_SEEDS,
    build_registration_features,
    fit_registration_ranker,
)
from thesis.lineage import file_sha256


def run(args: argparse.Namespace) -> dict:
    if args.output.exists():
        raise ValueError("Choose a new output directory; existing evidence is not overwritten")
    gold = pd.read_parquet(args.gold).set_index("ocid", verify_integrity=True)
    labels = pd.read_csv(args.labels).set_index("ocid", verify_integrity=True)
    selection = json.loads(args.selection.read_text())
    if selection["selected"] != MODEL_NAME:
        raise ValueError("Selection does not name the frozen supported model")
    if selection["labels_sha256"] != file_sha256(args.labels):
        raise ValueError("Label snapshot differs from the frozen selection")
    if selection["gold_sha256"] != file_sha256(args.gold):
        raise ValueError("Tender snapshot differs from the frozen selection")
    thresholds = selection["thresholds"]
    if set(thresholds) != {"0.8", "0.9", "0.95"} or not all(
        isinstance(value, (int, float)) and 0 <= value <= 1 for value in thresholds.values()
    ):
        raise ValueError("Require the three frozen development cutoffs")
    features = build_registration_features(gold, labels, allow_uncovered_years=args.all_source)
    covered = features.index[labels.loc[features.index, "coverage_status"].eq("covered")]
    if not args.all_source:
        features = features.loc[covered]
    features = features.sort_index()
    train = covered[gold.loc[covered, "year"].between(2020, 2024)]
    model = (
        joblib.load(args.model)
        if args.model is not None
        else fit_registration_ranker(features.loc[train], labels.loc[train, "label_any_review"])
    )
    scores = model.score(features)
    years = gold.loc[scores.index, "year"]
    result = pd.DataFrame(
        {
            "year": years,
            "review_score": scores,
            "coverage_status": labels.loc[scores.index, "coverage_status"],
            "split": np.select(
                [
                    condition.to_numpy(dtype=bool, na_value=False)
                    for condition in [
                        labels.loc[scores.index, "coverage_status"].eq("unresolved_identity"),
                        years.lt(2020),
                        years.le(2023),
                        years.eq(2024),
                        years.eq(2025),
                        years.eq(2026),
                    ]
                ],
                [
                    "identity_unresolved",
                    "outside_evaluation",
                    "train",
                    "development",
                    "heldout2025",
                    "audit2026",
                ],
                default="outside_evaluation",
            ),
        },
        index=scores.index,
    )
    result["rank"] = 0
    for _year, group in result.groupby("year"):
        ordered = (
            group.reset_index().sort_values(["review_score", "ocid"], ascending=[False, True]).ocid
        )
        result.loc[ordered, "rank"] = np.arange(1, len(group) + 1)
    for target, cutoff in thresholds.items():
        result[f"flag_recall{int(float(target) * 100)}"] = scores.ge(cutoff)
    args.output.mkdir(parents=True)
    result.to_csv(args.output / "scores.csv", index_label="ocid")
    features.to_parquet(args.output / "features.parquet")
    unscored = gold.loc[gold.index.difference(scores.index), ["tender_id", "year", "title"]].copy()
    unscored["reason"] = np.where(
        unscored.year.isna(), "missing_source_year", "outside_selected_scoring_scope"
    )
    unscored.to_csv(args.output / "unscored.csv", index_label="ocid")
    joblib.dump(model, args.output / "model.joblib")
    manifest = {
        "model": MODEL_NAME,
        "loaded_frozen_model_sha256": file_sha256(args.model) if args.model is not None else None,
        "refitted": args.model is None,
        "target": "Any formally registered OSHP review regardless of its outcome",
        "score_interpretation": "Uncalibrated retrospective ranking score, not fraud probability",
        "parameters": MODEL_PARAMETERS,
        "seeds": MODEL_SEEDS,
        "features": CLOSING_FEATURES,
        "categorical": CATEGORICAL,
        "thresholds": thresholds,
        "threshold_interpretation": "2024 cutoffs transferred unchanged after refit; their actual recall must be measured on each test cohort",
        "train_years": [2020, 2021, 2022, 2023, 2024],
        "training_cases": len(train),
        "scored_cases": len(scores),
        "unscored_cases": len(unscored),
        "scope": "all_dated_source_demonstration"
        if args.all_source
        else "covered_evaluation_cohort",
        "split_counts": result.split.value_counts().to_dict(),
        "limitations": [
            "Compiled metadata may reflect later revisions; this is not prospective validation.",
            "No public registration found does not establish clean procurement.",
            "Scores for2020–2024 are in-sample after refit;2025 is held out in this experiment and2026 is a short-follow-up audit.",
            "The project had previously inspected some2025 cases under another outcome target.",
            "Uncertain identities and periods without established register coverage are not negative labels.",
        ],
        "inputs": {
            name: {
                "path": str(getattr(args, name).resolve()),
                "sha256": file_sha256(getattr(args, name)),
            }
            for name in ("gold", "labels", "selection")
        },
        "implementation": {
            name: file_sha256(path)
            for name, path in {
                "script": Path(__file__),
                "model_module": Path(__file__).resolve().parents[1]
                / "src/procurement_review/registration_ranker.py",
            }.items()
        },
        "outputs": {
            name: file_sha256(args.output / name)
            for name in ("scores.csv", "features.parquet", "model.joblib", "unscored.csv")
        },
    }
    (args.output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    print(f"Reproduced {MODEL_NAME}: {len(train)} training and {len(scores)} scored cases")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gold", "labels", "selection", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument(
        "--all-source",
        action="store_true",
        help="Also score dated older and identity-uncertain rows, retaining their outside-evaluation status",
    )
    parser.add_argument(
        "--model",
        type=Path,
        help="Reuse this trusted frozen model without fitting; useful for the full-archive demonstration",
    )
    run(parser.parse_args())


if __name__ == "__main__":
    main()
