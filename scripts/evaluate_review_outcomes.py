"""Evaluate frozen document judgments and match court cases to archived ranks."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import hypergeom

from procurement_review import evaluate_tenders
from procurement_review import policy as review_policy
from thesis.io.writers import write_csv, write_json
from thesis.lineage import file_sha256
from thesis.paths import GOLD_TENDERS, SILVER_AWARDS

JUDGMENTS = {"documented_concern", "no_issue_observed", "unresolved"}
REVIEW_FIELDS = [
    "review_id",
    "ocid",
    "evidence_urls",
    "access_scope",
    "verified_facts",
    "judgement",
    "rationale",
]
STRATA = ("shared", "baseline_only", "candidate_only", "neither")


def population_bounds(
    population: int, sample: int, confirmed: int, unknown: int
) -> tuple[int, int]:
    """Exact conservative bounds under stratified sampling without replacement."""
    possible = np.arange(population + 1)
    tail = 0.05 / (2 * len(STRATA))
    lower = hypergeom.sf(confirmed - 1, population, possible, sample) >= tail
    upper = hypergeom.cdf(confirmed + unknown, population, possible, sample) >= tail
    return int(possible[lower][0]), int(possible[upper][-1])


def freeze_reviews(packet: Path, shards: list[Path]) -> pd.DataFrame:
    reviewers = pd.read_csv(packet / "reviewer.csv", dtype=str, keep_default_na=False)
    identifiers = reviewers[["review_id", "ocid"]]
    reviews = pd.concat(
        [
            pd.read_csv(path, usecols=REVIEW_FIELDS, dtype=str, keep_default_na=False)
            for path in shards
        ],
        ignore_index=True,
    )
    if reviews["review_id"].duplicated().any() or not set(reviews["judgement"]).issubset(JUDGMENTS):
        raise ValueError("Reviews must have unique IDs and a recognized judgment.")
    if reviews.merge(identifiers, on=["review_id", "ocid"]).shape[0] != len(reviews):
        raise ValueError("Review identifiers do not match the original blinded packet.")
    decided = reviews["judgement"].ne("unresolved")
    if (
        reviews.loc[decided, ["evidence_urls", "rationale"]]
        .apply(lambda col: col.str.strip().eq(""))
        .any()
        .any()
    ):
        raise ValueError("Resolved judgments require evidence links and a rationale.")
    result = identifiers.merge(reviews, on=["review_id", "ocid"], how="left", validate="one_to_one")
    result["judgement"] = result["judgement"].fillna("unreviewed")
    return result


def blind(packet: Path, shards: list[Path], output: Path) -> None:
    study = json.loads((packet / "study.json").read_text())
    if study["initial_reviewer_csv_sha256"] != file_sha256(packet / "reviewer.csv"):
        raise ValueError("The blinded input changed after sampling.")
    membership_path = packet / "membership.csv"
    membership_hash = file_sha256(membership_path)
    if study.get("initial_membership_csv_sha256", membership_hash) != membership_hash:
        raise ValueError("The ranking membership changed after sampling.")
    frozen = freeze_reviews(packet, shards)
    output.mkdir(parents=True, exist_ok=False)
    freeze_path = output / "frozen-reviews.csv"
    write_csv(frozen, freeze_path)

    # The study analyst joins memberships only after judgments are written.
    membership = pd.read_csv(membership_path)
    joined = membership.merge(
        frozen, on=["review_id", "ocid"], how="outer", validate="one_to_one", indicator=True
    )
    if not joined["_merge"].eq("both").all() or not set(joined["stratum"]).issubset(STRATA):
        raise ValueError("The membership and review files do not describe the same sample.")
    summaries = {}
    for name in STRATA:
        subset = joined.loc[joined["stratum"].eq(name)]
        population = study["population_by_stratum"][name]
        sample = study["sample_count_by_stratum"][name]
        if len(subset) != sample or not subset["population_count"].eq(population).all():
            raise ValueError(f"Unexpected stratum size for {name}.")
        if not sample:
            if population and not (study.get("comparison_only") and name in {"shared", "neither"}):
                raise ValueError(f"No sample available for {name}.")
            summaries[name] = {
                "population": population,
                "sample": 0,
                "confirmed": 0,
                "no_issue": 0,
                "unknown": 0,
                "estimated_cases_range": None if population else [0.0, 0.0],
                "population_bounds_95": [0, population],
            }
            continue
        yes = int(subset["judgement"].eq("documented_concern").sum())
        no = int(subset["judgement"].eq("no_issue_observed").sum())
        unknown = sample - yes - no
        summaries[name] = {
            "population": population,
            "sample": sample,
            "confirmed": yes,
            "no_issue": no,
            "unknown": unknown,
            "unreviewed": int(subset["judgement"].eq("unreviewed").sum()),
            "estimated_cases_range": [
                population * yes / sample,
                population * (yes + unknown) / sample,
            ],
            "population_bounds_95": population_bounds(population, sample, yes, unknown),
        }
    endpoint = study.get("endpoint", "public_document_follow_up")
    result = {
        "baseline": study["baseline"],
        "candidate": study["candidate"],
        "budget": study["budget"],
        "endpoint": endpoint,
        "comparison_only": study.get("comparison_only", False),
        "frozen_reviews_sha256": file_sha256(freeze_path),
        "membership_sha256": membership_hash,
        "strata": summaries,
        "interpretation": (
            "Exact public OSHP corrective orders through the audit date. A negative judgment means "
            "a successful search and no qualifying order found in the reviewed public records."
            if endpoint == "official_corrective_action"
            else "Public-document follow-up findings. Negative judgments are limited to the "
            "reviewed criteria. Unknown and unreviewed records are not negatives."
        ),
    }
    for field in ("estimated_cases_range", "population_bounds_95"):
        shared = summaries["shared"][field]
        baseline = summaries["baseline_only"][field]
        candidate = summaries["candidate_only"][field]
        result[field] = {
            "baseline_queue": (
                [shared[0] + baseline[0], shared[1] + baseline[1]] if shared is not None else None
            ),
            "candidate_queue": (
                [shared[0] + candidate[0], shared[1] + candidate[1]] if shared is not None else None
            ),
            "candidate_minus_baseline": [candidate[0] - baseline[1], candidate[1] - baseline[0]],
        }
    write_csv(joined.drop(columns="_merge"), output / "reviews-with-membership.csv")
    write_json(result, output / "summary.json")


def documented(references: Path, output: Path) -> None:
    cases = pd.read_csv(references, dtype=str, keep_default_na=False).set_index(
        "ocid", verify_integrity=True
    )
    gold = pd.read_parquet(GOLD_TENDERS).set_index("ocid", verify_integrity=True)
    ordered = gold.sort_values(
        ["ensemble_score", "estimated_value_eur", "ocid"], ascending=[False, False, True]
    )
    annual_rank = ordered.groupby("year").cumcount().add(1)
    tenders = gold.loc[cases.index]
    awards = pd.read_parquet(SILVER_AWARDS)
    screen = evaluate_tenders(tenders.reset_index(), awards).set_axis(tenders.index)
    result = cases.join(
        tenders[
            [
                "tender_id",
                "title",
                "year",
                "estimated_value_eur",
                "total_awarded_eur",
                "was_awarded",
                "num_bidders",
                "days_tender_open",
                "rule_score",
                "ensemble_score",
                "model_agreement_count",
            ]
        ]
    ).join(screen[["screen_status", "review_priority_score"]])
    result["published_ensemble_rank_in_year"] = annual_rank.loc[result.index]
    result["published_ensemble_top_235_in_year"] = result["published_ensemble_rank_in_year"].le(235)
    result["published_rule_review"] = result["rule_score"].ge(0.50)
    result["published_model_agreement"] = tenders["high_confidence"].eq(1)
    result["current_evidence_priority"] = result["screen_status"].eq("review")
    output.mkdir(parents=True, exist_ok=False)
    write_csv(result.reset_index(), output / "documented-case-ranks.csv")
    write_json(
        {
            "references_sha256": file_sha256(references),
            "gold_sha256": file_sha256(GOLD_TENDERS),
            "awards_sha256": file_sha256(SILVER_AWARDS),
            "policy_sha256": review_policy.policy_fingerprint(),
            "annual_budget": 235,
            "scope": "Named historical case checks on archived scores. Rows in the same criminal case are related. This is not a representative estimate of fraud recall.",
        },
        output / "manifest.json",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    blind_parser = modes.add_parser("blind")
    blind_parser.add_argument("--packet", type=Path, required=True)
    blind_parser.add_argument("--reviews", type=Path, nargs="+", required=True)
    blind_parser.add_argument("--output", type=Path, required=True)
    documented_parser = modes.add_parser("documented")
    documented_parser.add_argument("--references", type=Path, required=True)
    documented_parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "blind":
        blind(args.packet, args.reviews, args.output)
    else:
        documented(args.references, args.output)
