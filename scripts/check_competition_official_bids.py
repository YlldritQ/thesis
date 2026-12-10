"""Check the largest no-competition cases against the official KRPP bid records.

The case list takes the number of bidders from the compiled archive. This check
asks the public KRPP service for the bids of each of the largest listed tenders
and counts the distinct bidders, so a reader can see whether "one bidder" also
holds in the official records. Read-only requests, one tender at a time; the
service is slow, so the default sample is the 40 largest cases. The output file
must be new.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from procurement_review.bid_capture import fetch
from procurement_review.competition import AT_ESTIMATE
from thesis.lineage import file_sha256

OCID_PREFIX = "ocds-uhzcmx-"


def check(ocid: str, estimate: float, awarded: float, *, attempts: int = 3) -> dict:
    out = {"ocid": ocid, "estimated_value_eur": estimate, "awarded_eur": awarded}
    for _ in range(attempts):
        response = fetch(ocid.removeprefix(OCID_PREFIX), "Bid", timeout=60)
        out.update(
            status=response["status"],
            observed_at=response["observed_at"],
            source_url=response["source_url"],
            response_sha256=response["response_sha256"],
            bid_records=response["record_count"],
            detail=response["detail"],
        )
        if response["body"] and response["status"].startswith("observed"):
            bids = json.loads(response["body"])
            bidders = {((bid.get("tenderer") or {}).get("party") or {}).get("uID") for bid in bids}
            bidders.discard(None)
            amounts = [(bid.get("value") or {}).get("valueAmount") or 0 for bid in bids]
            out["distinct_bidders"] = len(bidders)
            out["bid_total_eur"] = float(sum(amounts))
            # A bid can be stored twice; the distinct amounts guard against double counting.
            out["distinct_bid_total_eur"] = float(sum(set(amounts)))
            break
    return out


def run(cases: Path, output: Path, limit: int, workers: int) -> dict:
    if output.exists():
        raise ValueError("Choose a new output file; published results are never overwritten")
    listed = pd.read_csv(cases).sort_values(
        ["estimated_value_eur", "ocid"], ascending=[False, True]
    )
    sample = listed.head(limit)
    with ThreadPoolExecutor(workers) as pool:
        rows = list(
            pool.map(
                lambda row: check(row.ocid, row.estimated_value_eur, row.awarded_eur),
                sample.itertuples(index=False),
            )
        )
    answered = [row for row in rows if "distinct_bidders" in row]
    low, high = AT_ESTIMATE
    result = {
        "question": "Do the official bid records also show one bidder for the largest listed "
        "tenders?",
        "sample": f"the {limit} listed tenders with the highest estimated value",
        "cases_sha256": file_sha256(cases),
        "checked": len(rows),
        "answered": len(answered),
        "distinct_bidders": dict(
            sorted(Counter(str(row["distinct_bidders"]) for row in answered).items())
        ),
        "bids_within_2_percent_of_estimate": sum(
            low <= row["distinct_bid_total_eur"] / row["estimated_value_eur"] <= high
            for row in answered
        ),
        "estimated_value_eur_of_answered": float(
            sum(row["estimated_value_eur"] for row in answered)
        ),
        "rows": rows,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=40)
    parser.add_argument("--workers", type=int, default=3, choices=range(1, 5))
    args = parser.parse_args()
    result = run(args.cases, args.output, args.limit, args.workers)
    print(
        f"{result['answered']} of {result['checked']} answered; distinct bidders "
        f"{result['distinct_bidders']}; within 2% of the estimate "
        f"{result['bids_within_2_percent_of_estimate']}"
    )


if __name__ == "__main__":
    main()
