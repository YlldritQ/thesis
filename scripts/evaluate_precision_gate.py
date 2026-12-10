"""Measure documented review yield and loss from a nested priority cutoff."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

if __package__:
    from .evaluate_review_outcomes import freeze_reviews, population_bounds
else:
    from evaluate_review_outcomes import freeze_reviews, population_bounds

from thesis.io.writers import write_csv, write_json
from thesis.lineage import file_sha256


def evaluate(packet: Path, reviews: Path, prior: Path, output: Path) -> None:
    study = json.loads((packet / "study.json").read_text())
    if file_sha256(packet / "reviewer.csv") != study["reviewer_sha256"]:
        raise ValueError("The reviewer packet changed after sampling.")
    frozen = freeze_reviews(packet, [reviews])
    if frozen["judgement"].eq("unreviewed").any():
        raise ValueError("Every newly sampled tender needs a recorded judgment.")
    output.mkdir(parents=True, exist_ok=False)
    frozen_path = output / "frozen-new-reviews.csv"
    write_csv(frozen, frozen_path)

    membership = packet / "membership.csv"
    if file_sha256(membership) != study["membership_sha256"]:
        raise ValueError("The sampling assignments changed after sampling.")
    members = pd.read_csv(membership, usecols=["ocid", "review_id", "stratum"])
    new = frozen.merge(members, on=["ocid", "review_id"], how="left", validate="one_to_one")
    old = pd.read_csv(prior, dtype={"ocid": str})
    population = pd.read_csv(packet / "population.csv", dtype={"ocid": str})
    old = population.loc[population["prior_audit"], ["ocid", "stratum"]].merge(
        old.drop(columns="stratum", errors="ignore"), on="ocid", how="left", validate="one_to_one"
    )
    if old["ocid"].isin(new["ocid"]).any() or old["judgement"].isna().any():
        raise ValueError("Earlier and new reviews must cover their designated disjoint groups.")
    if len(population) != sum(study["population"].values()):
        raise ValueError("Unexpected size for the fixed original queue.")
    if new["stratum"].value_counts().to_dict() != study["sample"]:
        raise ValueError("The new judgments do not match the sampling strata.")

    groups = {}
    for name, total in study["population"].items():
        known = old.loc[old["stratum"].eq(name), "judgement"]
        sample = new.loc[new["stratum"].eq(name), "judgement"]
        remaining = total - len(known)
        if not 0 < len(sample) <= remaining:
            raise ValueError(f"Invalid new sample size for {name}.")
        found = int(sample.eq("documented_concern").sum())
        unknown = int(sample.eq("unresolved").sum())
        previously_found = int(known.eq("documented_concern").sum())
        previously_unknown = int(known.eq("unresolved").sum())
        lower, upper = population_bounds(remaining, len(sample), found, unknown)
        groups[name] = {
            "population": total,
            "previous_reviews": known.value_counts().to_dict(),
            "new_reviews": sample.value_counts().to_dict(),
            "still_unsampled": remaining - len(sample),
            "estimated_documented": previously_found + remaining * found / len(sample),
            "population_bounds_95": [
                previously_found + lower,
                previously_found + previously_unknown + upper,
            ],
        }
    retained, demoted = groups["retained"], groups["demoted"]
    # The same retained cases appear in both queues, so their uncertainty is shared.
    retained_size = retained["population"]
    all_size = retained_size + demoted["population"]
    found_retained = retained["estimated_documented"]
    found_demoted = demoted["estimated_documented"]
    kept_min, kept_max = retained["population_bounds_95"]
    removed_min, removed_max = demoted["population_bounds_95"]
    write_csv(pd.concat([old, new], ignore_index=True), output / "reviews-with-priority.csv")
    write_json(
        {
            "input": study,
            "prior_reviews_sha256": file_sha256(prior),
            "frozen_new_reviews_sha256": file_sha256(frozen_path),
            "strata": groups,
            "estimated_original_documented_rate": (found_retained + found_demoted) / all_size,
            "estimated_retained_documented_rate": found_retained / retained_size,
            "documented_rate_difference_bounds_95": [
                kept_min / retained_size - (kept_min + removed_max) / all_size,
                kept_max / retained_size - (kept_max + removed_min) / all_size,
            ],
            "scope": "Official corrective orders in the checked registry, not verified fraud or true negative labels.",
        },
        output / "summary.json",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    evaluate(**vars(parser.parse_args()))
