"""Sample equal-budget queues for a blinded tender document review.

The rankings CSV has one row per OCID and positive numeric ranks (lower is
better). A blank or NaN rank makes a tender ineligible for that strategy.
Use reviewer.csv for review and keep membership.csv with the study analyst.
"""

from __future__ import annotations

import argparse
import math
import random
from pathlib import Path

import pandas as pd

from thesis.audit import _EMPTY_LABEL_COLUMNS, _document_url_status, _source_document_urls
from thesis.io.writers import write_csv, write_json
from thesis.lineage import file_sha256
from thesis.paths import RAW_JSONL


def read_rankings(path: Path, baseline: str, candidate: str) -> pd.DataFrame:
    if baseline == candidate or "ocid" in (baseline, candidate):
        raise ValueError("Choose two distinct strategy columns, separate from ocid.")

    frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    required = ["ocid", baseline, candidate]
    missing = [column for column in required if column not in frame]
    if missing:
        raise ValueError(f"Missing columns in rankings CSV: {', '.join(missing)}")
    frame = frame[required].copy()
    frame["ocid"] = frame["ocid"].str.strip()
    if frame["ocid"].eq("").any() or frame["ocid"].str.casefold().eq("nan").any():
        raise ValueError("Every ranking row must have an OCID.")
    if frame["ocid"].duplicated().any():
        raise ValueError("Ranking OCIDs must be unique.")

    for column in (baseline, candidate):
        values = frame[column].str.strip()
        ineligible = values.str.casefold().isin(["", "nan"])
        ranks = pd.to_numeric(values.mask(ineligible), errors="coerce")
        invalid = ~ineligible & ~(ranks.map(math.isfinite) & ranks.gt(0))
        if invalid.any():
            raise ValueError(f"{column!r} contains a rank that is not finite and positive.")
        frame[column] = ranks.astype("Float64")
    return frame


def top_queue(frame: pd.DataFrame, strategy: str, budget: int) -> set[str]:
    eligible = frame.dropna(subset=[strategy])
    if len(eligible) < budget:
        raise ValueError(
            f"{strategy!r} has {len(eligible)} eligible tenders for a budget of {budget}."
        )
    ordered = eligible.sort_values([strategy, "ocid"])
    return set(ordered.head(budget)["ocid"])


def build_review(
    rankings: Path,
    baseline: str,
    candidate: str,
    budget: int,
    per_stratum: int,
    seed: int,
    output: Path,
    comparison_only: bool = False,
    endpoint: str = "public_document_follow_up",
    shared_sample: int = 0,
) -> None:
    if budget <= 0 or per_stratum <= 0:
        raise ValueError("Budget and sample size per stratum must be positive.")
    if shared_sample < 0 or (shared_sample and not comparison_only):
        raise ValueError(
            "A separate shared sample must be nonnegative and used with comparison-only."
        )
    if output.exists():
        raise ValueError("Choose a new output directory for the review packet.")

    frame = read_rankings(rankings, baseline, candidate)
    baseline_queue = top_queue(frame, baseline, budget)
    candidate_queue = top_queue(frame, candidate, budget)
    strata = {
        "shared": baseline_queue & candidate_queue,
        "baseline_only": baseline_queue - candidate_queue,
        "candidate_only": candidate_queue - baseline_queue,
        "neither": set(frame["ocid"]) - baseline_queue - candidate_queue,
    }

    sample_counts = {name: min(len(ids), per_stratum) for name, ids in strata.items()}
    if comparison_only:
        sample_counts["neither"] = 0
        sample_counts["shared"] = min(len(strata["shared"]), shared_sample)
    if not any(sample_counts.values()):
        raise ValueError("The ranking queues have no distinct tenders to compare.")
    sample = []
    for stratum, ocids in strata.items():
        size = sample_counts[stratum]
        rng = random.Random(f"blind-review-sampling:{seed}:{stratum}")
        for ocid in rng.sample(sorted(ocids), size):
            sample.append(
                {
                    "ocid": ocid,
                    "stratum": stratum,
                    "population_count": len(ocids),
                    "sample_count": size,
                    "inclusion_probability": size / len(ocids),
                }
            )

    # Independent ordering before assigning IDs keeps the stratum out of both
    # the reviewer row order and the identifier itself.
    random.Random(f"blind-review-presentation:{seed}").shuffle(sample)
    if not RAW_JSONL.is_file():
        raise ValueError("Restore the bundled raw OCDS snapshot before resolving document links.")
    urls = _source_document_urls({row["ocid"] for row in sample})
    ranks = frame.set_index("ocid")
    membership = []
    reviewer = []
    for number, row in enumerate(sample, 1):
        review_id = f"R{number:04d}"
        ocid = row["ocid"]
        membership.append(
            {
                "review_id": review_id,
                **row,
                "baseline_rank": ranks.at[ocid, baseline],
                "candidate_rank": ranks.at[ocid, candidate],
            }
        )
        url = urls.get(ocid, "")
        status, note = _document_url_status(url)
        if ocid not in urls:
            note = "No matching OCID was found in the bundled OCDS snapshot."
        reviewer.append(
            {
                "review_id": review_id,
                "ocid": ocid,
                "source_document_url": url,
                "source_document_url_status": status,
                "source_document_url_note": note,
                **dict.fromkeys(_EMPTY_LABEL_COLUMNS, ""),
            }
        )

    output.mkdir(parents=True, exist_ok=False)
    membership_path = output / "membership.csv"
    write_csv(pd.DataFrame(membership), membership_path)
    reviewer_path = output / "reviewer.csv"
    write_csv(pd.DataFrame(reviewer), reviewer_path)
    write_json(
        {
            "rankings_sha256": file_sha256(rankings),
            "raw_sha256": file_sha256(RAW_JSONL),
            "initial_membership_csv_sha256": file_sha256(membership_path),
            "initial_reviewer_csv_sha256": file_sha256(reviewer_path),
            "baseline": baseline,
            "candidate": candidate,
            "budget": budget,
            "seed": seed,
            "endpoint": endpoint,
            "comparison_only": comparison_only,
            "population_by_stratum": {name: len(ids) for name, ids in strata.items()},
            "sample_count_by_stratum": sample_counts,
        },
        output / "study.json",
    )
    print(f"Queues contain {budget} tenders each. Sampled / eligible by stratum:")
    for stratum, ocids in strata.items():
        print(f"  {stratum}: {sample_counts[stratum]} / {len(ocids)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rankings", type=Path, required=True)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--budget", type=int, required=True)
    parser.add_argument("--per-stratum", type=int, default=50)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument(
        "--comparison-only", action="store_true", help="Sample only tenders unique to each queue."
    )
    parser.add_argument(
        "--shared-sample",
        type=int,
        default=0,
        help="Optionally sample this many shared cases as part of a comparison-only review.",
    )
    parser.add_argument(
        "--endpoint",
        choices=["public_document_follow_up", "official_corrective_action"],
        default="public_document_follow_up",
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        build_review(**vars(args))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
