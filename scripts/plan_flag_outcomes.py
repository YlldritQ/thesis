"""Freeze the plan of the flag-first check: do flagged tenders' complaints succeed more often?

Written before any complaint decision of the sample is read. The sample has three
groups, all of them tenders with at least one complaint in the public register of
the Procurement Review Body (OSHP), within its covered years:

* ``flagged`` - every such tender with at least one red flag other than the late
  award (the late award follows the complaint, so it cannot select tenders here);
* ``control_general`` - a random sample of such tenders with no red flag, of the
  same size, matched to the flagged group by award year and value band;
* ``control_bid`` - a random sample of such tenders whose bids were compared but
  where the winning bid was not listed as much more expensive, matched by year to
  the listed ones, of the same size as the listed ones.

The output folder must be new.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from thesis.lineage import file_sha256  # noqa: E402

OCID_PREFIX = "ocds-uhzcmx-"
SEED = 20261201
SELECTION_FLAGS = (
    "expensive_bid_won",
    "short_period",
    "far_above_estimate",
    "no_public_call",
    "one_bidder_at_estimate",
    "split_below_threshold",
    "identical_bids",
    "buyer_concentration",
)
VALUE_BANDS = [0, 10_000, 100_000, 1_000_000, float("inf")]
VALUE_LABELS = ["under_10k", "10k_100k", "100k_1m", "1m_plus"]


def _band(estimate: pd.Series) -> pd.Series:
    band = pd.cut(estimate, VALUE_BANDS, right=False, labels=VALUE_LABELS).astype("string")
    return band.fillna("unknown")


def _matched(pool: pd.DataFrame, target: pd.DataFrame, keys: list[str], rng) -> pd.DataFrame:
    """As many tenders from the pool in each stratum as the target has there."""
    chosen = []
    for stratum, wanted in target.groupby(keys).size().items():
        stratum = stratum if isinstance(stratum, tuple) else (stratum,)
        mask = np.logical_and.reduce([pool[key].eq(value) for key, value in zip(keys, stratum)])
        candidates = pool.loc[mask].sort_values("ocid")
        take = min(int(wanted), len(candidates))
        if take:
            chosen.append(candidates.iloc[rng.choice(len(candidates), take, replace=False)])
    return pd.concat(chosen) if chosen else pool.iloc[0:0]


def frame(gold: Path, overview: Path, labels: Path, bid_cases: Path) -> tuple[pd.DataFrame, dict]:
    tenders = pd.read_parquet(gold, columns=["ocid", "year", "estimated_value_eur"])
    flags = pd.read_csv(overview, usecols=["ocid", *SELECTION_FLAGS, "late_award"])
    register = pd.read_csv(labels, usecols=["ocid", "coverage_status", "registry_case_count"])
    complained = register.loc[
        register["coverage_status"].eq("covered") & register["registry_case_count"].gt(0), ["ocid"]
    ]
    table = complained.merge(tenders, on="ocid", how="left").merge(flags, on="ocid", how="left")
    for column in (*SELECTION_FLAGS, "late_award"):
        table[column] = table[column].astype("boolean").fillna(False).astype(bool)
    table["band"] = _band(table["estimated_value_eur"])
    table["year"] = table["year"].astype("Int64")
    rng = np.random.default_rng(SEED)

    flagged = table.loc[table[list(SELECTION_FLAGS)].any(axis=1)]
    unflagged = table.loc[~table[list(SELECTION_FLAGS)].any(axis=1)]
    general = _matched(unflagged, flagged, ["year", "band"], rng)

    cases = pd.read_csv(bid_cases, usecols=["ocid", "status", "much_more_expensive"])
    compared = cases.loc[cases["status"].eq("compared")]
    listed = table.loc[table["ocid"].isin(compared.loc[compared["much_more_expensive"], "ocid"])]
    not_listed = table.loc[
        table["ocid"].isin(compared.loc[~compared["much_more_expensive"], "ocid"])
    ]
    bid = _matched(not_listed, listed, ["year"], rng)

    groups = (
        pd.concat(
            [
                flagged.assign(group="flagged"),
                general.assign(group="control_general"),
                bid.assign(group="control_bid"),
            ]
        )
        .groupby("ocid")["group"]
        .agg(lambda values: ";".join(sorted(set(values))))
    )
    sample = table.set_index("ocid").loc[groups.index].reset_index()
    sample["groups"] = sample["ocid"].map(groups)
    sample["procurement_number"] = sample["ocid"].str[len(OCID_PREFIX) :]
    sample = sample[
        ["ocid", "procurement_number", "groups", "year", "estimated_value_eur", "band"]
        + [*SELECTION_FLAGS, "late_award"]
    ].sort_values("ocid")
    counts = {
        "complained_tenders_in_coverage": len(table),
        "flagged": len(flagged),
        "flagged_by_flag": {flag: int(flagged[flag].sum()) for flag in SELECTION_FLAGS},
        "unflagged_pool": len(unflagged),
        "control_general": len(general),
        "listed_much_more_expensive": len(listed),
        "compared_not_listed_pool": len(not_listed),
        "control_bid": len(bid),
        "sample_tenders": len(sample),
    }
    return sample, counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gold", "overview", "labels", "bid-cases", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("Choose a new output folder; a frozen plan is never overwritten")
    sample, counts = frame(args.gold, args.overview, args.labels, args.bid_cases)
    args.output.mkdir(parents=True)
    sample.to_csv(args.output / "sample.csv", index=False)
    plan = {
        "schema_version": 1,
        "written_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "written_when": "before any complaint decision of the sample was downloaded or read",
        "question": "Among tenders with a complaint to the Procurement Review Body, do the "
        "complaints of tenders with a red flag succeed more often than those of comparable "
        "tenders without one?",
        "why": "The adjudicated studies of 2025 and 2026 held too few flagged tenders to test the "
        "red flags, and the late award followed the complaint rather than warned of it.",
        "groups": {
            "flagged": "every complained tender with a red flag other than late_award",
            "control_general": "random complained tenders without a red flag, matched by year "
            "and value band (under 10k, 10k-100k, 100k-1m, 1m plus, unknown)",
            "control_bid": "random complained tenders compared in the bid comparison but not "
            "listed as much more expensive, matched by year to the listed ones",
        },
        "selection_flags": list(SELECTION_FLAGS),
        "seed": SEED,
        "counts": counts,
        "source": "OSHP public register, search by exact procurement number; every decision "
        "PDF linked under 'Vendimet e PSH-së', kept as exact bytes with its hash",
        "outcomes": {
            "successful": "the Review Panel approved the complaint fully or in part, or the "
            "procedure ended by agreement after the review expert recommended approving it",
            "panel_order": "the Review Panel approved the complaint fully or in part",
            "not_successful": "rejected as unfounded, dismissed on procedural grounds, "
            "withdrawn, or ended by agreement without such a recommendation",
            "unresolved": "no decision linked, still in process, or no decision could be read; "
            "counted and left out of the shares",
            "unit": "a tender is successful when any of its complaints is",
        },
        "reading": "Decisions are classified automatically from their operative part "
        "(procurement_review.oshp_decisions); every decision the rules cannot read is read "
        "by a person or an assistant, and a random sample of the automatic readings is "
        "checked independently before the shares are computed.",
        "analysis": {
            "primary": "share successful among flagged vs control_general, with 95% Wilson "
            "intervals and Fisher's exact test",
            "secondary": [
                "the same for panel_order",
                "expensive_bid_won vs control_bid",
                "each selection flag vs control_general, descriptive only",
                "whether the decision came before or after the award in the archive",
            ],
        },
        "interpretation": "A successful complaint shows that the procedure had a defect a "
        "bidder could prove, not that a rule was broken on purpose. Complaints cannot reach "
        "tenders without a losing bidder, so the check says nothing about the flags' value "
        "where no complaint was made.",
        "inputs_sha256": {
            "gold": file_sha256(args.gold),
            "overview": file_sha256(args.overview),
            "labels": file_sha256(args.labels),
            "bid_cases": file_sha256(args.bid_cases),
            "sample": file_sha256(args.output / "sample.csv"),
            "script": file_sha256(Path(__file__)),
        },
    }
    with (args.output / "plan.json").open("x") as handle:
        json.dump(plan, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
