"""Compare the winning bid with the lowest bid for the tenders of the frozen plan.

Reads the plan written by ``capture_lowest_bid_bids.py`` (population and rule),
the exact bid responses in its store and the winner of the archive's award.
Writes one row per tender of the population: compared, or the reason it could
not be. No bidder is named. The output folder must be new.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.capture_lowest_bid_bids import population  # noqa: E402

from procurement_review.lowest_bid import (  # noqa: E402
    STATUS,
    compare_population,
    latest_bid_answers,
    summary,
)
from thesis.lineage import file_sha256  # noqa: E402

# Dated addenda to the frozen plan, oldest first; each names the plan it amends.
ADDENDA = ("addendum-2026-11-27.json", "addendum-2026-11-30.json")


def build(gold: Path, awards: Path, plan_path: Path, store: Path, output: Path) -> dict:
    if output.exists():
        raise ValueError("Choose a new output folder; published results are never overwritten")
    plan = json.loads(plan_path.read_text())
    addenda = {}
    for name in ADDENDA:
        addendum = json.loads(plan_path.with_name(name).read_text())
        if addendum.get("plan_sha256") != file_sha256(plan_path):
            raise ValueError(f"{name} belongs to another plan")
        addenda[name] = addendum
    if plan.get("gold_sha256") != file_sha256(gold):
        raise ValueError("The plan was written for another version of the tender table")
    numbers, skipped = population(gold)
    if len(numbers) != plan["population_size"] or skipped != plan["identifiers_not_requestable"]:
        raise ValueError("The population differs from the one fixed in the plan")
    rule = {
        key: plan["rule"][key]
        for key in (
            "winning_bid_above_lowest_share_at_least",
            "winning_bid_above_lowest_eur_at_least",
        )
    }
    cases = compare_population(
        numbers,
        latest_bid_answers(store),
        pd.read_parquet(gold, columns=["ocid", "estimated_value_eur", "award_criteria"]),
        pd.read_parquet(awards),
        rule,
    )
    output.mkdir(parents=True)
    cases.to_csv(output / "cases.csv", index=False)
    manifest = {
        "schema_version": 1,
        "status": STATUS,
        "question": plan["question"],
        "rule": rule,
        "comparison": plan["comparison"],
        "method_changes": addenda[ADDENDA[0]]["method_changes"],
        "display_only_additions": addenda[ADDENDA[1]]["display_only_additions"],
        "interpretation": "A listed tender is a reason to read the evaluation report: why were "
        "the cheaper bids not chosen? The cheaper bid may have been rejected lawfully, for "
        "example as abnormally low. Amounts are published bids; corrections during evaluation "
        "and payments are not known. A tender without the signal was either not compared or "
        "not above the thresholds; that is not proof that the lowest bid won.",
        "summary": summary(cases),
        "plan_sha256": file_sha256(plan_path),
        "addenda_sha256": {name: file_sha256(plan_path.with_name(name)) for name in ADDENDA},
        "store_sha256": file_sha256(store),
        "store_name": store.name,
        "gold_sha256": file_sha256(gold),
        "awards_sha256": file_sha256(awards),
        "cases_sha256": file_sha256(output / "cases.csv"),
    }
    with (output / "manifest.json").open("x") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gold", "awards", "plan", "store", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    figures = build(args.gold, args.awards, args.plan, args.store, args.output)["summary"]
    print(json.dumps(figures, indent=2))


if __name__ == "__main__":
    main()
