"""Fit or reuse the promoted history ranker (v2) and score tenders in a new directory.

The configuration was selected on rolling folds 2022-2024 under protocol
registration-high-recall-v2 and confirmed once on 2025. This script fits it on
covered 2020-2024 cases and copies the cutoffs frozen from the 2024 fold; no
cutoff is learned from 2025/2026 outcomes. The v1 model and its results are
preserved and are not touched.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from procurement_review.registration_history import (
    CATEGORICAL,
    MODEL_NAME,
    MODEL_PARAMETERS,
    MODEL_SEEDS,
    NUMERIC_FEATURES,
    OPEN_DAYS_CAP,
    build_history_features,
    fit_history_ranker,
    read_bids_and_awards,
    read_register_cases,
)
from thesis.lineage import file_sha256

ENDPOINT = "documented_OSHP_complaint_registration_regardless_of_outcome"


def run(args: argparse.Namespace) -> dict:
    if args.output.exists():
        raise ValueError("Choose a new output directory; existing evidence is not overwritten")
    selection = json.loads(args.selection.read_text())
    if selection["winner_model"] != MODEL_NAME:
        raise ValueError("Selection does not name the promoted model")
    for name in ("labels", "gold", "raw", "cases"):
        if selection["inputs_sha256"][name] != file_sha256(getattr(args, name)):
            raise ValueError(f"The {name} snapshot differs from the frozen selection")
    thresholds = selection["score_cutoffs_from_fold_2024"]
    if set(thresholds) != {"0.8", "0.9", "0.95"}:
        raise ValueError("Require the three frozen development cutoffs")
    gold = pd.read_parquet(args.gold).set_index("ocid", verify_integrity=True)
    labels = pd.read_csv(args.labels).set_index("ocid", verify_integrity=True)
    cases = read_register_cases(args.cases)
    bids, awards = read_bids_and_awards(args.raw)
    features = build_history_features(
        gold, labels, cases, bids, awards, allow_uncovered_years=args.all_source
    )
    covered = features.index[labels.loc[features.index, "coverage_status"].eq("covered")]
    if not args.all_source:
        features = features.loc[covered]
    train = covered[gold.loc[covered, "year"].between(2020, 2024)]
    model = (
        joblib.load(args.model)
        if args.model is not None
        else fit_history_ranker(features.loc[train], labels.loc[train, "label_any_review"])
    )
    scores = model.score(features)
    years = gold.loc[scores.index, "year"]
    status = labels.loc[scores.index, "coverage_status"]
    result = pd.DataFrame(
        {
            "year": years,
            "review_score": scores,
            "coverage_status": status,
            "split": np.select(
                [
                    condition.to_numpy(dtype=bool, na_value=False)
                    for condition in [
                        status.eq("unresolved_identity"),
                        years.lt(2020),
                        years.le(2024),
                        years.eq(2025),
                        years.eq(2026),
                    ]
                ],
                [
                    "identity_unresolved",
                    "outside_evaluation",
                    "train",
                    "confirmation2025",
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
    unscored = gold.loc[gold.index.difference(scores.index), ["tender_id", "year", "title"]].copy()
    unscored["reason"] = np.where(
        unscored.year.isna(), "missing_source_year", "outside_selected_scoring_scope"
    )
    unscored.to_csv(args.output / "unscored.csv", index_label="ocid")
    joblib.dump(model, args.output / "model.joblib")
    manifest = {
        "schema_version": 1,
        "endpoint": ENDPOINT,
        "status": "validated_retrospective_demo" if args.all_source else "evaluation_reproduction",
        "model": MODEL_NAME,
        "loaded_frozen_model_sha256": file_sha256(args.model) if args.model is not None else None,
        "refitted": args.model is None,
        "target": "Any formally registered OSHP review regardless of its outcome",
        "score_interpretation": "Uncalibrated retrospective ranking score, not fraud probability",
        "parameters": MODEL_PARAMETERS,
        "seeds": MODEL_SEEDS,
        "features": NUMERIC_FEATURES,
        "categorical": CATEGORICAL,
        "open_days_cap": OPEN_DAYS_CAP,
        "thresholds": thresholds,
        "threshold_interpretation": "2024-fold cutoffs transferred unchanged after refit; their actual recall must be measured on each cohort",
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
            "Scores for 2020-2024 are in-sample after refit; 2025 was used once for confirmation and had been inspected before; 2026 is a short-follow-up audit.",
            "Bidder histories require the list of tenderers, which is known only after bid opening.",
            "Uncertain identities and periods without established register coverage are not negative labels.",
        ],
        "gold_sha256": file_sha256(args.gold),
        "awards_sha256": file_sha256(args.awards) if args.awards else None,
        "scores_sha256": file_sha256(args.output / "scores.csv"),
        "inputs": {
            name: {"path": str(getattr(args, name)), "sha256": file_sha256(getattr(args, name))}
            for name in ("gold", "raw", "labels", "cases", "selection")
        },
        "implementation": {
            name: file_sha256(path)
            for name, path in {
                "script": Path(__file__),
                "history_module": Path(__file__).resolve().parents[1]
                / "src/procurement_review/registration_history.py",
                "v1_module": Path(__file__).resolve().parents[1]
                / "src/procurement_review/registration_ranker.py",
            }.items()
        },
        "outputs": {
            name: file_sha256(args.output / name)
            for name in ("scores.csv", "model.joblib", "unscored.csv")
        },
    }
    (args.output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    print(f"{MODEL_NAME}: {len(train)} training and {len(scores)} scored cases")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gold", "raw", "labels", "cases", "selection", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--awards", type=Path, help="Silver awards table bound into the manifest")
    parser.add_argument(
        "--all-source",
        action="store_true",
        help="Also score dated older and identity-uncertain rows, retaining their outside-evaluation status",
    )
    parser.add_argument(
        "--model", type=Path, help="Reuse this trusted frozen model without fitting"
    )
    run(parser.parse_args())


if __name__ == "__main__":
    main()
