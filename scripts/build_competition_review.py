"""List open tenders with one bidder that were awarded at the estimated value.

No model and no labels: the list states recorded facts and links each tender
to its official notice. It also stores how the price relates to the number of
bidders, which is the reason the pattern deserves a reader's attention.
Complaint labels are read only for a descriptive count in the summary.
The output folder must be new.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from procurement_review import evaluate_tenders, policy_fingerprint
from procurement_review.competition import (
    AT_ESTIMATE,
    COMPARABLE,
    STATUS,
    no_competition_cases,
    notice_links,
    summary,
)
from thesis.lineage import file_sha256


def build(gold: Path, awards: Path, raw: Path, labels: Path, output: Path) -> dict:
    if output.exists():
        raise ValueError("Choose a new output folder; published results are never overwritten")
    tenders = pd.read_parquet(gold)
    award_rows = pd.read_parquet(awards)
    reviewed = evaluate_tenders(tenders, award_rows)
    if len(reviewed) != len(tenders) or not (reviewed.index == tenders.index).all():
        raise ValueError("The review policy did not return one row per tender")
    extra = [column for column in reviewed.columns if column not in tenders.columns]
    tenders = pd.concat([tenders, reviewed[extra]], axis=1)
    cases = no_competition_cases(tenders, award_rows)
    links = notice_links(raw, set(cases["ocid"]))
    cases["notice_url"] = cases["ocid"].map(links).fillna("")

    figures = summary(tenders, cases)
    truth = pd.read_csv(labels).set_index("ocid", verify_integrity=True)
    covered = truth.loc[truth.coverage_status.eq("covered"), "label_any_review"].astype(int)
    large = cases.loc[cases["estimated_value_eur"].ge(100_000) & cases["ocid"].isin(covered.index)]
    figures["complaint_register_view"] = {
        "note": "Descriptive only: tenders of 2020-2026 with register coverage and an estimate "
        "of at least EUR 100,000. Complaints come from losing bidders, so they rarely "
        "reach a tender with one bidder.",
        "tenders": len(large),
        "estimated_value_eur": float(large["estimated_value_eur"].sum()),
        "with_registered_complaint": int(covered.loc[large["ocid"]].sum()),
        "complaint_rate_all_covered_tenders": float(covered.mean()),
    }
    figures["notice_links_found"] = int(cases["notice_url"].ne("").sum())

    output.mkdir(parents=True)
    cases.to_csv(output / "cases.csv", index=False)
    manifest = {
        "schema_version": 1,
        "status": STATUS,
        "definition": {
            "procedure": "standard open procedure",
            "bidders": "exactly one published bidder",
            "price": f"recorded award between {AT_ESTIMATE[0]:.0%} and {AT_ESTIMATE[1]:.0%} of "
            "the published estimate",
            "comparable_price_statuses": list(COMPARABLE),
            "buyer_context": "share of the buyer's open procedures with one bidder, all years",
            "same_winner": "listed tenders with the same winner at the same buyer, all years",
        },
        "interpretation": "A recorded pattern that deserves a look at the tender file; not a "
        "finding of a violation. A specialised market can have one qualified bidder.",
        "summary": figures,
        "gold_sha256": file_sha256(gold),
        "awards_sha256": file_sha256(awards),
        "raw_sha256": file_sha256(raw),
        "labels_sha256": file_sha256(labels),
        "cases_sha256": file_sha256(output / "cases.csv"),
        "policy_fingerprint": policy_fingerprint(),
    }
    with (output / "manifest.json").open("x") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gold", "awards", "raw", "labels", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    figures = build(args.gold, args.awards, args.raw, args.labels, args.output)["summary"]
    print(
        f"{figures['cases']} tenders, EUR {figures['cases_estimated_value_eur'] / 1e6:.1f} m; "
        f"notice links for {figures['notice_links_found']}"
    )
    for row in figures["price_by_bidders_works"]:
        print(
            f"  works, {row['bidders']:>3} bidders: {row['tenders']:5d} tenders, median price "
            f"{row['median_price_share']:.3f} of the estimate, at the estimate "
            f"{row['share_at_estimate']:.1%}"
        )


if __name__ == "__main__":
    main()
