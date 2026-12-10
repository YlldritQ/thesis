"""Join source observations and rerun transparent weights for every legacy flag."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pandas as pd

from procurement_review import ReviewPolicy, evaluate_tenders
from procurement_review import policy as review_policy_module
from thesis.io.writers import write_csv, write_json
from thesis.lineage import file_sha256
from thesis.paths import GOLD_TENDERS, SILVER_AWARDS

LEGACY_THRESHOLD = 0.50
DOCUMENTED = {
    "ocds-uhzcmx-214-22-13725-1-1-5": (
        "D+ documented changes to qualification requirements and discussed their effect on competition.",
        "https://dplus.org/wp-content/uploads/2024/09/03-09-2024_Monitorimi-i-prokurimit-publik-ne-nivel-ministror-dhe-lokal.pdf#page=25",
    ),
    "ocds-uhzcmx-kek-19-239-5-1-1": (
        "The National Audit Office documented an execution delay and late amendment, with pandemic and project dependency context.",
        "https://zka-rks.org/cms/uploads/2022/05/Raporti-auditimit-Prokurimi-ne-KEK-2018-2020-Shqip.pdf",
    ),
}


def count(series: pd.Series) -> dict[str, int]:
    return {str(key): int(value) for key, value in series.value_counts(dropna=False).items()}


def load_corroboration(path: Path, ids: pd.Index) -> pd.DataFrame:
    source = pd.read_csv(path, dtype={"ocid": str}).set_index("ocid", verify_integrity=True)
    missing = ids.difference(source.index)
    if len(missing):
        raise ValueError(
            f"{path.name} is missing {len(missing)} tenders from the historical queue."
        )
    return source.loc[ids]


def audit(output: Path, notice_path: Path, bids_path: Path, notes_path: Path | None) -> None:
    gold_hash = file_sha256(GOLD_TENDERS)
    for source, field in ((notice_path, "gold_sha256"), (bids_path, "snapshot_sha256")):
        manifest = json.loads(source.with_name("manifest.json").read_text())
        if manifest[field] != gold_hash:
            raise ValueError(f"{source} belongs to a different Gold snapshot.")
    tenders = pd.read_parquet(GOLD_TENDERS)
    awards = pd.read_parquet(SILVER_AWARDS)
    policy = ReviewPolicy()
    evaluated = evaluate_tenders(tenders, awards, policy=policy)
    legacy = tenders["rule_score"].ge(LEGACY_THRESHOLD)
    fields = [
        "ocid",
        "tender_id",
        "title",
        "procuring_entity_name",
        "release_date",
        "procedure_subtype",
        "category",
        "estimated_value_eur",
        "total_awarded_eur",
        "days_tender_open",
        "num_bidders",
        "num_lots",
        "was_awarded",
        "rule_score",
        "ensemble_score",
    ]
    queue = (
        tenders.loc[legacy, fields]
        .join(evaluated.loc[legacy])
        .set_index("ocid", verify_integrity=True)
    )
    notices = load_corroboration(notice_path, queue.index).drop(
        columns=["tender_id", "rule_score"], errors="ignore"
    )
    bids = load_corroboration(bids_path, queue.index).drop(
        columns=["tender_id", "title", "rule_score"], errors="ignore"
    )
    queue = queue.join(notices).join(bids)
    if notes_path is not None:
        notes = pd.read_csv(notes_path).set_index("ocid", verify_integrity=True)
        queue = queue.join(notes.add_prefix("second_pass_"))
    queue["reference_finding"] = queue.index.map(
        {key: finding for key, (finding, _) in DOCUMENTED.items()}
    )
    queue["reference_finding_url"] = queue.index.map(
        {key: url for key, (_, url) in DOCUMENTED.items()}
    )
    b08_offers = pd.to_numeric(queue["b08_offers_received_by_lot"], errors="coerce")
    b08_different_count = (
        queue["num_lots"].eq(1) & b08_offers.notna() & b08_offers.ne(queue["num_bidders"])
    )
    b08_missing_award = queue["was_awarded"].eq(0) & queue["b08_pdf_source_notice_url"].notna()
    queue["b08_single_lot_offer_count_differs"] = b08_different_count
    queue["b08_notice_without_snapshot_award"] = b08_missing_award
    different_bid_count = queue["bidder_count_mismatch"].eq(True) | b08_different_count
    discrepancy = different_bid_count | b08_missing_award
    lower_price = queue["lower_same_lot_observed_bid"].eq("yes")
    known = queue["reference_finding_url"].notna()
    source_match = queue["b05_status"].eq("matched")
    lower_priority = (
        queue["screen_status"].eq("routine_screen")
        & source_match
        & queue["lower_same_lot_observed_bid"].eq("no_observed")
    )
    queue["evidence_disposition"] = np.select(
        [
            known,
            lower_price,
            discrepancy,
            queue["screen_status"].eq("review"),
            lower_priority,
        ],
        [
            "documented_concern",
            "verify_lower_submitted_price_and_eligibility",
            "reconcile_notice_and_snapshot",
            "structured_followup",
            "lower_priority_in_available_records",
        ],
        default="insufficient_for_disposition",
    )
    queue["independent_outcome"] = np.where(known, "documented_concern", "unresolved")
    queue["screen_reasons"] = queue["screen_reasons"].map("|".join)
    summary = {
        "gold_sha256": gold_hash,
        "awards_sha256": file_sha256(SILVER_AWARDS),
        "notices_sha256": file_sha256(notice_path),
        "bids_sha256": file_sha256(bids_path),
        "notes_sha256": file_sha256(notes_path) if notes_path is not None else None,
        "policy_sha256": review_policy_module.policy_fingerprint(),
        "policy": asdict(policy),
        "legacy_threshold": LEGACY_THRESHOLD,
        "legacy_count": len(queue),
        "snapshot_screen_status": count(evaluated["screen_status"]),
        "legacy_screen_status": count(queue["screen_status"]),
        "legacy_timing_status": count(queue["timing_status"]),
        "legacy_value_status": count(queue["value_status"]),
        "evidence_dispositions": count(queue["evidence_disposition"]),
        "independent_outcomes": count(queue["independent_outcome"]),
        "notice_status": count(queue["b05_status"]),
        "bid_response_status": count(queue["official_bid_outcome"]),
        "award_response_status": count(queue["official_award_outcome"]),
        "lower_same_lot_observed_bid": count(queue["lower_same_lot_observed_bid"]),
        "bidder_count_mismatch": int(different_bid_count.sum()),
        "b08_single_lot_offer_count_differs": int(b08_different_count.sum()),
        "b08_notice_without_snapshot_award": int(b08_missing_award.sum()),
        "weights_sensitivity": {},
    }
    for single_weight in (0.0, 0.10, 0.20):
        score = (
            evaluated[
                ["award_excess_points", "short_timing_points", "multi_bidder_concentration_points"]
            ].sum(axis=1)
            + evaluated["has_observed_single_bidder"] * single_weight
        ).clip(upper=1)
        reaches_threshold = score.ge(policy.review_threshold)
        summary["weights_sensitivity"][str(single_weight)] = {
            "policy": asdict(replace(policy, single_bidder_weight=single_weight)),
            "review_all": int(reaches_threshold.sum()),
            "review_legacy": int(reaches_threshold.loc[legacy].sum()),
            "known_reference_cases_in_priority": tenders.loc[
                reaches_threshold & tenders["ocid"].isin(DOCUMENTED), "ocid"
            ].tolist(),
        }
    output.mkdir(parents=True, exist_ok=False)
    write_csv(queue.sort_index().reset_index(), output / "queue-review.csv")
    write_json(summary, output / "summary.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--notices", required=True, type=Path)
    parser.add_argument("--bids", required=True, type=Path)
    parser.add_argument("--notes", type=Path)
    args = parser.parse_args()
    audit(args.output, args.notices, args.bids, args.notes)
