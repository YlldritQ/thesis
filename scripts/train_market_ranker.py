"""Reproduce the rejected market challenger in a new research output folder.

Training is case-disjoint, not a temporal forecast: the frozen development set
includes earlier reviewed 2025 and 2026 cases. This never promotes a model or
changes the dashboard. Explicit inputs preserve the original experiment.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from procurement_review.market import (
    MARKET_CLOSE_FEATURES,
    PEER_PARAMETERS,
    build_market_features,
    fit_market_ranker,
)
from procurement_review.ranking import (
    AUXILIARY_WEIGHT,
    CATEGORICAL,
    MODEL_PARAMETERS,
    MODEL_SEEDS,
    exact_decisions,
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
    resolved = reviewed.loc[reviewed.label.notna()]
    expected = resolved.outcome.map(
        {"verified_remedy": 1, "corrective": 1, "no_found": 0, "no_order_found": 0}
    )
    if not resolved.label.isin([0, 1]).all() or not resolved.label.eq(expected).all():
        raise ValueError("Development labels must be 0/1 and match resolved outcome categories")
    modern = resolved.label.astype(int)
    historical = labels_before(exact_decisions(auxiliary, gold), 2024)
    historical = historical.loc[
        historical.index.intersection(gold.index[gold.year.between(2017, 2020)])
    ]
    labels = pd.concat([modern, historical])
    cohort = pd.read_csv(args.eligible).set_index("ocid", verify_integrity=True).index
    if cohort.empty or not cohort.isin(gold.index).all():
        raise ValueError("Eligible cohort must be nonempty and present in the source")
    if not gold.loc[cohort, "year"].eq(args.score_year).all():
        raise ValueError("Eligible cohort contains tenders outside the scoring year")
    if not labels.index.is_unique or labels.index.isin(cohort).any():
        raise ValueError("Training IDs must be unique and disjoint from the eligible cohort")
    if modern.empty or modern.nunique() != 2:
        raise ValueError("Resolved recent development reviews must contain both outcomes")
    needed = sorted(set(labels.index) | set(cohort))
    years = sorted(gold.loc[needed, "year"].astype(int).unique())
    built = build_market_features(gold, awards, feature_labels, years, ocids=needed)
    weights = np.r_[np.ones(len(modern)), np.full(len(historical), AUXILIARY_WEIGHT)]
    model = fit_market_ranker(built.frame, labels, sample_weight=weights)
    scores = model.score(built.frame.loc[cohort])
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
    built.frame.to_parquet(args.output / "features.parquet")
    joblib.dump(model, args.output / "market_ranker.joblib")
    manifest = {
        "status": "rejected_not_promoted",
        "method": "market_close_catboost",
        "target": "retrieval of documented official corrective orders",
        "score_interpretation": "uncalibrated retrospective retrieval score, not fraud probability",
        "parameters": MODEL_PARAMETERS,
        "seeds": MODEL_SEEDS,
        "features": MARKET_CLOSE_FEATURES,
        "categorical": CATEGORICAL,
        "peer_parameters": PEER_PARAMETERS,
        "peer_coverage": built.coverage,
        "archive_reference_at": str(built.archive_reference_at),
        "development_cases": len(modern),
        "development_positive": int(modern.sum()),
        "auxiliary_cases": len(historical),
        "auxiliary_positive": int(historical.sum()),
        "auxiliary_weight": AUXILIARY_WEIGHT,
        "score_year": args.score_year,
        "scored_cases": len(cohort),
        "limitations": [
            "This candidate lost the untouched comparison and is retained only for reproduction.",
            "Case-disjoint retrospective evaluation; development includes the scoring year and later cases.",
            "Selected prior reviews mix any-time and fixed 180-day endpoints; they are not a random sample.",
            "No-found labels are not proof of the absence of misconduct.",
            "Compiled fields and observed participants do not establish information available prospectively.",
            "Title peers do not certify product equivalence or complete bidder participation.",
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
                "eligible",
            )
        },
        "outputs": {
            name: file_sha256(args.output / name)
            for name in ("scores.csv", "market_ranker.joblib", "features.parquet")
        },
    }
    write_json(manifest, args.output / "manifest.json")
    print(
        f"Trained from {len(modern)} recent and {len(historical)} auxiliary cases; scored {len(cohort)} tenders."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "gold",
        "awards",
        "feature-decisions",
        "auxiliary-decisions",
        "development",
        "eligible",
        "output",
    ):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--score-year", type=int, default=2025)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
