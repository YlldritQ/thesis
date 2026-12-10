"""Gather the project's red flags and statistical signals into one table of tenders.

Nothing is fitted or re-scored. The red flags check recorded facts against rules
that a law, a regulator or an international body publishes (their sources are
written into the manifest); the statistical signals are the complaint ranker's
fewest-errors cut-off and the published detector agreement. Each tender comes
with the facts its signals rest on and the official notice. The dashboard's
guided page and any system built on the project can start from this table. The
output folder must be new.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from procurement_review import evaluate_tenders, policy_fingerprint, red_flags
from procurement_review.anomaly_overview import (
    ALWAYS_AVAILABLE,
    BID_SIGNALS,
    RED_FLAGS,
    SCHEMA_VERSION,
    SIGNALS,
    STATISTICAL,
    STATUS,
    build_overview,
    counts,
    usable_notice,
)
from procurement_review.competition import load_competition_cases, notice_links
from procurement_review.evaluation import load_registration_scores
from procurement_review.lowest_bid import load_lowest_bid_cases
from procurement_review.operating_points import load_operating_points
from thesis.lineage import file_sha256

DEFINITIONS = {
    "expensive_bid_won": "official bid records: in a lowest-price tender, the winning bid was "
    "at least the plan's share and amount above the lowest comparable bid; the KRPP "
    "abnormally-low test of the lowest bid is shown beside it",
    "short_period": "open procedure or price quotation that took bids for less than half of "
    "the shortest lawful period (accelerated 10 days, or 15 for large value; 5 for a price "
    "quotation), with at least one bid or award; the law counts from the day the notice is "
    "sent and the data from the day it is published",
    "far_above_estimate": "comparable award at least 30% and at least EUR 10,000 above the "
    "estimate",
    "no_public_call": "negotiated procedure without a contract notice for a contract of large "
    "value (EUR 125,000 for supplies and services, EUR 500,000 for works)",
    "late_award": "first award later after the bid deadline than the upper fence (Q3 + 1.5 IQR) "
    "of its procedure type, for an estimate of at least EUR 10,000",
    "one_bidder_at_estimate": "standard open procedure, exactly one recorded bidder, awarded "
    "within 2% of the published estimate (comparable price)",
    "split_below_threshold": "two or more tenders of one buyer and contract type with similar "
    "titles, starting within 90 days, each estimated within 2% below the same value-class "
    "threshold",
    "identical_bids": "official bid records: two or more bidders offered exactly the same "
    "price, of at least EUR 10,000, for the same lot",
    "buyer_concentration": "the winner holds more than 40% of the buyer's award value in the "
    "award year, with at least five awarded tenders of the buyer and two of the winner",
    "likely_complaint": "complaint ranker score at or above the cut-off with the fewest "
    "wrong calls on the 2024 fold; the share with a complaint quoted in the evidence is the "
    "2025 cohort at that cut-off, and tenders of the training years are scored in-sample",
    "unusual_for_models": "at least the published number of unsupervised detectors place the "
    "tender among the most unusual of the archive",
}


def build(
    gold: Path,
    awards: Path,
    raw: Path,
    competition: Path,
    model: Path,
    operating_points: Path,
    champions: Path,
    output: Path,
    bid_comparison: Path | None = None,
    labels: Path | None = None,
) -> dict:
    if output.exists():
        raise ValueError("Choose a new output folder; published results are never overwritten")
    tenders = pd.read_parquet(gold)
    award_rows = pd.read_parquet(awards)
    reviewed = evaluate_tenders(tenders, award_rows)
    # The policy columns are joined by position, so the two tables must line up row for row.
    if len(reviewed) != len(tenders) or not (reviewed.index == tenders.index).all():
        raise ValueError("The review policy did not return one row per tender")
    extra = [column for column in reviewed.columns if column not in tenders.columns]
    tenders = pd.concat([tenders, reviewed[extra]], axis=1)

    case_manifest, cases = load_competition_cases(competition, gold, awards)
    if cases.empty:
        raise ValueError("The one-bidder case list does not match this dataset")
    ranker, scores = load_registration_scores(model, gold, awards)
    if scores.empty:
        raise ValueError("The complaint ranker's scores do not match this dataset")
    points = load_operating_points(operating_points, gold, awards, model / "scores.csv")
    if not points:
        raise ValueError("The measured cut-offs do not match this dataset")
    default = points["default_point"]
    cutoff = next(point["cutoff"] for point in points["points"] if point["key"] == default)
    election = json.loads(champions.read_text())
    families = election["ensemble_families"]
    bid_cases, bid_manifest = None, {}
    if bid_comparison is not None:
        bid_manifest, table = load_lowest_bid_cases(bid_comparison, gold, awards)
        if table.empty:
            raise ValueError("The bid comparison does not match this dataset")
        bid_cases = table.set_index("ocid")
    complaints = None
    if labels is not None:
        # The snapshot of the complaint register that the complaint model used.
        if file_sha256(labels) != ranker["inputs"]["labels"]["sha256"]:
            raise ValueError("The complaint register is not the snapshot the model used")
        register = pd.read_csv(labels, usecols=["ocid", "coverage_status", "registry_case_count"])
        register = register.set_index("ocid", verify_integrity=True)
        complaints = register["registry_case_count"].where(
            register["coverage_status"].eq("covered")
        )
    with_bids = set(BID_SIGNALS) if bid_cases is not None else set()
    available = [name for name in SIGNALS if name in ALWAYS_AVAILABLE or name in with_bids]

    overview, fences = build_overview(
        tenders,
        award_rows,
        pd.Index(cases["ocid"]),
        scores.set_index("ocid")["review_score"],
        cutoff,
        bid_cases,
        complaints,
    )
    links = notice_links(raw, set(overview["ocid"]))
    # A link without a document number opens an empty page; it is left out.
    overview["notice_url"] = overview["ocid"].map(links).map(usable_notice)

    measured = points["cohorts"]["2025"]["points"]
    works = case_manifest["summary"]["price_by_bidders_works"]
    output.mkdir(parents=True)
    overview.to_csv(output / "tenders.csv", index=False)
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "status": STATUS,
        "signals": list(SIGNALS),
        "red_flags": list(RED_FLAGS),
        "statistical_signals": list(STATISTICAL),
        "available_signals": available,
        "definitions": DEFINITIONS,
        "rules": red_flags.rules(),
        "sources": red_flags.SOURCES,
        "flag_sources": {
            name: [{"source": key, "where": where} for key, where in places]
            for name, places in red_flags.FLAG_SOURCES.items()
        },
        "interpretation": "A signal is a reason to open the tender file, never a finding. Red "
        "flags check recorded facts against published rules; the statistical signals rest on "
        "no published rule. Only the complaint list has been measured against an outcome "
        "(registered complaints).",
        "counts": counts(overview),
        "archive_tenders": len(tenders),
        "complaint_cutoff": cutoff,
        "complaint_point": default,
        "models_needed": int(
            tenders.loc[tenders["high_confidence"].eq(1), "model_agreement_count"].min()
        ),
        "detector_families": families,
        # Figures quoted beside the signals, copied from the artifacts they come from.
        "evidence": {
            "works_price_share_one_bidder": works[0]["median_price_share"],
            "works_price_share_six_or_more": works[-1]["median_price_share"],
            "award_fences": fences,
            "complaint_list_2025": {
                "selected": measured[default]["flagged_tenders"],
                "with_complaint": measured[default]["true_positive"],
                "share_with_complaint": measured[default]["registered_review_precision"],
                "share_of_all_tenders_with_complaint": measured["none"]["registered_review_tenders"]
                / measured["none"]["population"],
            },
            **(
                {
                    "bid_comparison": {
                        **{
                            name: bid_manifest["summary"][name]
                            for name in (
                                "population",
                                "compared",
                                "winner_not_lowest",
                                "much_more_expensive",
                                "listed_lowest_abnormally_low",
                                "listed_lowest_not_abnormally_low",
                                "listed_fewer_than_three_bids",
                                "tenders_with_identical_prices",
                            )
                        },
                        "share_at_least": bid_manifest["rule"][
                            "winning_bid_above_lowest_share_at_least"
                        ],
                        "eur_at_least": bid_manifest["rule"][
                            "winning_bid_above_lowest_eur_at_least"
                        ],
                    }
                }
                if bid_cases is not None
                else {}
            ),
        },
        "notice_links_found": int(overview["notice_url"].ne("").sum()),
        "gold_sha256": file_sha256(gold),
        "awards_sha256": file_sha256(awards),
        "raw_sha256": file_sha256(raw),
        "tenders_sha256": file_sha256(output / "tenders.csv"),
        "inputs_sha256": {
            "competition_cases": file_sha256(competition / "cases.csv"),
            "complaint_scores": file_sha256(model / "scores.csv"),
            "operating_points": file_sha256(operating_points),
            "champions": file_sha256(champions),
            **(
                {"bid_comparison": file_sha256(bid_comparison / "cases.csv")}
                if bid_comparison is not None
                else {}
            ),
            **({"complaint_register": file_sha256(labels)} if labels is not None else {}),
        },
        "complaint_model": ranker["model"],
        "policy_fingerprint": policy_fingerprint(),
    }
    with (output / "manifest.json").open("x") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "gold",
        "awards",
        "raw",
        "competition",
        "model",
        "operating-points",
        "champions",
        "output",
    ):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument(
        "--bid-comparison", type=Path, help="Folder of build_lowest_bid_review.py (optional)"
    )
    parser.add_argument(
        "--labels",
        type=Path,
        help="Complaint register used by the complaint model (optional; adds the number of "
        "registered complaints to each tender)",
    )
    args = parser.parse_args()
    manifest = build(
        args.gold,
        args.awards,
        args.raw,
        args.competition,
        args.model,
        args.operating_points,
        args.champions,
        args.output,
        args.bid_comparison,
        args.labels,
    )
    for name, figures in manifest["counts"].items():
        print(
            f"{name:26s} {figures['tenders']:6d} tenders, EUR {figures['estimated_value_eur'] / 1e6:9.1f} m"
        )


if __name__ == "__main__":
    main()
