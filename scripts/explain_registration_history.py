"""Compute per-tender explanations of the promoted history ranker (v2) in a new directory.

The frozen model is loaded, never refitted. The script first checks that the
rebuilt features reproduce the published scores exactly, then stores the mean
TreeSHAP contribution of every feature for every scored tender, a global
importance table for the 2025 confirmation cohort and a manifest that binds
the output to the model, the scores and the input snapshots.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from procurement_review.registration_explain import (
    BASE_COLUMN,
    FEATURE_GROUP,
    GROUP_LABELS_SQ,
    MODEL_COLUMNS,
    by_group,
    contributions,
    global_importance,
    mean_log_odds,
)
from procurement_review.registration_history import (
    MODEL_NAME,
    build_history_features,
    read_bids_and_awards,
    read_register_cases,
)
from thesis.lineage import file_sha256


def run(args: argparse.Namespace) -> dict:
    if args.output.exists():
        raise ValueError("Choose a new output directory; existing evidence is not overwritten")
    published = json.loads((args.model_dir / "manifest.json").read_text())
    if published["model"] != MODEL_NAME:
        raise ValueError("The model directory does not hold the promoted model")
    for name in ("gold", "raw", "labels", "cases"):
        if published["inputs"][name]["sha256"] != file_sha256(getattr(args, name)):
            raise ValueError(f"The {name} snapshot differs from the one the model scored")
    for name in ("scores.csv", "model.joblib"):
        if published["outputs"][name] != file_sha256(args.model_dir / name):
            raise ValueError(f"{name} differs from the published manifest")
    scores = pd.read_csv(args.model_dir / "scores.csv", float_precision="round_trip").set_index(
        "ocid", verify_integrity=True
    )
    gold = pd.read_parquet(args.gold).set_index("ocid", verify_integrity=True)
    labels = pd.read_csv(args.labels).set_index("ocid", verify_integrity=True)
    bids, awards = read_bids_and_awards(args.raw)
    features = build_history_features(
        gold, labels, read_register_cases(args.cases), bids, awards, allow_uncovered_years=True
    )
    if set(features.index) != set(scores.index):
        raise ValueError("Rebuilt features and published scores cover different tenders")
    features = features.loc[scores.index]
    model = joblib.load(args.model_dir / "model.joblib")
    rescored = model.score(features)
    if not rescored.eq(scores.review_score).all():
        raise ValueError("The rebuilt features do not reproduce the published scores")
    frame = contributions(model, features)
    raw = mean_log_odds(model, features)
    additivity = float((frame.sum(axis=1) - raw).abs().max())
    if additivity > 1e-6:
        raise ValueError("Contributions do not add up to the mean log-odds")
    args.output.mkdir(parents=True)
    # Three decimals of log-odds are ample for reading and keep the file small.
    stored = frame.round(3).astype(np.float32)
    stored.to_parquet(args.output / "contributions.parquet", compression="zstd")
    confirmation = scores.index[scores.split.eq("confirmation2025")]
    importance = global_importance(frame.loc[confirmation])
    importance.to_csv(args.output / "global-importance-2025.csv")
    groups = by_group(frame.loc[confirmation]).abs().mean()
    group_table = pd.DataFrame(
        {
            "label_sq": pd.Series(GROUP_LABELS_SQ),
            "features": pd.Series(FEATURE_GROUP).value_counts(),
            "mean_abs_contribution": groups,
            "share": groups / groups.sum(),
        }
    ).sort_values("mean_abs_contribution", ascending=False)
    group_table.to_csv(args.output / "group-importance-2025.csv", index_label="group")
    by_year = scores.groupby("year")
    spearman = float(
        np.mean(
            [
                raw.loc[group.index].corr(group.review_score, method="spearman")
                for _, group in by_year
                if len(group) > 1
            ]
        )
    )
    manifest = {
        "schema_version": 1,
        "model": MODEL_NAME,
        "method": "CatBoost TreeSHAP (ShapValues) of each of the five frozen fits, averaged",
        "unit": "log-odds of a registered complaint (mean raw output of the five fits)",
        "interpretation": "A contribution shows how a feature moved this model's ranking of a tender relative to the base value. It is not a cause of a complaint and not evidence about the tender.",
        "limits": [
            "The published score is the mean of five probabilities; contributions add up exactly to the mean log-odds, which orders tenders almost identically (see mean_spearman_with_score_by_year).",
            "The title contribution is the effect of one stacked input, the score of a separate text model; the words behind it are not decomposed.",
            "Correlated history features share credit; a single feature's contribution should be read with its group.",
            "Scores of 2020-2024 are in-sample after the refit.",
        ],
        "scored_tenders": len(frame),
        "features": MODEL_COLUMNS,
        "base_column": BASE_COLUMN,
        "base_value": float(frame[BASE_COLUMN].iloc[0]),
        "max_additivity_error": additivity,
        "mean_spearman_with_score_by_year": spearman,
        "published_scores_reproduced": int(rescored.eq(scores.review_score).sum()),
        "stored_precision": "rounded to 0.001 log-odds; the additivity check above uses the unrounded values",
        "global_importance_cohort": "confirmation2025",
        "global_importance_tenders": len(confirmation),
        "model_sha256": published["outputs"]["model.joblib"],
        "scores_sha256": published["outputs"]["scores.csv"],
        "inputs": {
            name: {"path": str(getattr(args, name)), "sha256": file_sha256(getattr(args, name))}
            for name in ("gold", "raw", "labels", "cases")
        },
        "implementation": {
            "script": file_sha256(Path(__file__)),
            "explain_module": file_sha256(
                Path(__file__).resolve().parents[1]
                / "src/procurement_review/registration_explain.py"
            ),
            "history_module": file_sha256(
                Path(__file__).resolve().parents[1]
                / "src/procurement_review/registration_history.py"
            ),
        },
        "outputs": {
            name: file_sha256(args.output / name)
            for name in (
                "contributions.parquet",
                "global-importance-2025.csv",
                "group-importance-2025.csv",
            )
        },
    }
    (args.output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    print(
        f"{MODEL_NAME}: contributions for {len(frame)} tenders; additivity error {additivity:.2e}"
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gold", "raw", "labels", "cases", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument(
        "--model-dir",
        type=Path,
        required=True,
        help="Published model directory (manifest, model, scores)",
    )
    run(parser.parse_args())


if __name__ == "__main__":
    main()
