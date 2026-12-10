"""Reproduce the frozen retrospective review ranker in a separate output folder.

This script does not publish to the dashboard or change the rule-based queue.
The historical feature labels and auxiliary training labels are explicit inputs:
the frozen experiment used the original dated archive for features and the
reconciled, conflict-excluded archive for auxiliary training.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from procurement_review.ranking import (
    AUXILIARY_WEIGHT,
    CATEGORICAL,
    MODEL_PARAMETERS,
    MODEL_SEEDS,
    RETROSPECTIVE_FEATURES,
    build_features,
    exact_decisions,
    fit_ranker,
    labels_before,
)
from thesis.io.writers import write_json
from thesis.lineage import file_sha256


def run(args: argparse.Namespace) -> None:
    if args.output.exists():
        raise ValueError("Choose a new output directory; existing results are never overwritten")
    gold = pd.read_parquet(args.gold).set_index("ocid", verify_integrity=True)
    awards = pd.read_parquet(args.awards)
    feature_labels = pd.read_csv(args.feature_decisions, dtype=str, keep_default_na=False)
    auxiliary = pd.read_csv(args.auxiliary_decisions, dtype=str, keep_default_na=False)
    reviewed = pd.read_csv(args.development).set_index("ocid", verify_integrity=True)
    selected = reviewed.label.notna() & reviewed.year.between(2024, args.score_year - 1)
    resolved = reviewed.loc[selected]
    expected = resolved.outcome.map({"verified_remedy": 1, "no_found": 0})
    if not resolved.label.isin([0, 1]).all() or not resolved.label.eq(expected).all():
        raise ValueError("Development labels must be 0/1 and match resolved outcome categories")
    modern = resolved.label.astype(int)
    if modern.empty or modern.nunique() != 2:
        raise ValueError("Resolved recent development reviews must contain both outcomes")
    if not gold.loc[modern.index, "year"].lt(args.score_year).all():
        raise ValueError("Development cases overlap the scoring year")
    historical = labels_before(exact_decisions(auxiliary, gold), 2024)
    historical = historical.loc[
        historical.index.intersection(gold.index[gold.year.between(2017, 2020)])
    ]
    years = sorted(
        set(gold.loc[modern.index, "year"].astype(int)) | {2017, 2018, 2019, 2020, args.score_year}
    )
    features = build_features(gold, awards, feature_labels, years)
    labels = pd.concat([modern, historical])
    weights = np.r_[np.ones(len(modern)), np.full(len(historical), AUXILIARY_WEIGHT)]
    model = fit_ranker(features, labels, sample_weight=weights)
    cohort = gold.index[gold.year.eq(args.score_year)]
    scores = model.score(features.loc[cohort])
    ranking = pd.DataFrame(
        {"review_score": scores, "estimated_value_eur": gold.loc[cohort, "estimated_value_eur"]}
    )
    ordered = (
        ranking.reset_index()
        .sort_values(
            ["review_score", "estimated_value_eur", "ocid"],
            ascending=[False, False, True],
            na_position="last",
        )
        .set_index("ocid")
    )
    ranking["rank"] = pd.Series(np.arange(1, len(ordered) + 1), index=ordered.index)
    args.output.mkdir(parents=True)
    ranking.to_csv(args.output / "scores.csv", index_label="ocid")
    joblib.dump(model, args.output / "review_ranker.joblib")
    manifest = {
        "status": "research_only",
        "target": "retrieval of documented official corrective orders",
        "score_interpretation": "uncalibrated retrospective retrieval score, not fraud probability",
        "parameters": MODEL_PARAMETERS,
        "seeds": MODEL_SEEDS,
        "features": RETROSPECTIVE_FEATURES,
        "categorical": CATEGORICAL,
        "development_cases": len(modern),
        "development_positive": int(modern.sum()),
        "auxiliary_cases": len(historical),
        "auxiliary_positive": int(historical.sum()),
        "auxiliary_weight": AUXILIARY_WEIGHT,
        "score_year": args.score_year,
        "scored_cases": len(cohort),
        "limitations": [
            "Development cases were selectively reviewed, not sampled from the population at random.",
            "No-found labels are not proof of the absence of misconduct.",
            "Training outcomes have an any-time audit horizon, unlike the 180-day heldout endpoint.",
            "Compiled current-tender fields can reflect changes after a remedy; this is not a prospective prediction.",
        ],
        "inputs": {
            name: {
                "path": str(getattr(args, name).resolve()),
                "sha256": file_sha256(getattr(args, name)),
            }
            for name in (
                "gold",
                "awards",
                "feature_decisions",
                "auxiliary_decisions",
                "development",
            )
        },
        "outputs": {
            name: file_sha256(args.output / name) for name in ("scores.csv", "review_ranker.joblib")
        },
    }
    write_json(manifest, args.output / "manifest.json")
    print(
        f"Trained from {len(modern)} recent and {len(historical)} auxiliary cases; scored {len(cohort)} tenders."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--awards", type=Path, required=True)
    parser.add_argument("--feature-decisions", type=Path, required=True)
    parser.add_argument("--auxiliary-decisions", type=Path, required=True)
    parser.add_argument("--development", type=Path, required=True)
    parser.add_argument("--score-year", type=int, default=2026)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
