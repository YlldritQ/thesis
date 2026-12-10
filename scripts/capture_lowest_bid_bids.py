"""Capture the public KRPP bid records of the tenders named in a frozen plan.

Writes the plan first (it fixes the population and the rule before any bid of
the population is read), then asks the official Bid endpoint for each tender
and keeps the exact response bytes in a SQLite store. The store can sit
outside the repository; the capture can be stopped and started again and
only asks for tenders that have no answer yet. Requests are paced and at
most four run at the same time.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from procurement_review.bid_capture import SCHEMA, fetch, record, tender_number
from thesis.lineage import file_sha256

OCID_PREFIX = "ocds-uhzcmx-"
ANSWERED = ("observed", "observed_empty")

PLAN = {
    "schema_version": 1,
    "question": "In tenders of at least EUR 100,000 with two or more bidders, how often did a "
    "bid win that was much more expensive than the lowest bid?",
    "why": "Almost every tender of the archive is awarded on price alone (74,304 of 75,710 "
    "say priceOnly, the rest costOnly; none uses quality criteria). When a more expensive "
    "bid wins, the cheaper bids were set aside. That can be lawful (missing documents, an "
    "abnormally low price) or not; the evaluation report says which. A small difference "
    "can follow from ordinary disqualifications, so only a large one is listed.",
    "population": {
        "years": [2023, 2026],
        "estimated_value_eur_at_least": 100_000,
        "published_bidders_at_least": 2,
        "note": "Years and values as in the gold tender table; a tender without a published "
        "bidder count is not in the population.",
    },
    "source": "https://ocdskrpp.rks-gov.net/krppAPI/Bid?tenderNumber=<number>, one answer "
    "per tender, exact bytes kept; the winner is the supplier of the archive's award.",
    "comparison": {
        "unit": "one tender with one lot in the bid records and exactly one award in the "
        "archive; tenders with several lots or awards are counted and left out",
        "bidders": "distinct tenderer ids with a positive amount; exact duplicate records are "
        "dropped; a bidder with two different amounts makes the tender ambiguous and it is "
        "left out",
        "winner": "the bid whose tenderer id (uID, else party id) is the archive's supplier; "
        "if the winner is not among the bids the tender is left out",
        "comparable_prices": "lowest bid between 30% and 300% of the estimate and highest bid "
        "below five times the lowest (unit prices against a total estimate are not "
        "comparable)",
    },
    "rule": {
        "name": "much_more_expensive_bid_won",
        "winning_bid_above_lowest_share_at_least": 0.20,
        "winning_bid_above_lowest_eur_at_least": 20_000,
        "why_these_numbers": "Chosen before this capture from the 2022-2023 bid pilot "
        "(thesis-review-study/model-validation/high-recall-2026-11-12/bid-price-pilot): there "
        "the winning bid was not the lowest in 137 of 333 comparable tenders, with a median "
        "difference of 15%. A threshold of 20% and EUR 20,000 keeps the large differences "
        "only (16 of 90 pilot tenders of at least EUR 100,000), as the thesis author asked.",
    },
    "not_a_finding": "A listed tender is a reason to read the evaluation report, never a "
    "finding. The amounts are bids at opening; corrections during evaluation and payments "
    "are not known.",
}


def population(gold: Path) -> tuple[list[str], list[str]]:
    """Tender numbers to request, and identifiers the endpoint cannot be asked about."""
    tenders = pd.read_parquet(
        gold, columns=["ocid", "year", "estimated_value_eur", "num_bidders"]
    ).drop_duplicates("ocid")
    rule = PLAN["population"]
    chosen = tenders.loc[
        tenders["year"].between(*rule["years"])
        & tenders["estimated_value_eur"].ge(rule["estimated_value_eur_at_least"])
        & tenders["num_bidders"].ge(rule["published_bidders_at_least"])
    ]
    numbers, skipped = [], []
    for ocid in sorted(chosen["ocid"]):
        if not str(ocid).lower().startswith(OCID_PREFIX):
            raise ValueError(f"Unexpected identifier {ocid}")
        try:
            numbers.append(tender_number(str(ocid)[len(OCID_PREFIX) :]))
        except ValueError:  # a line break inside the identifier cannot be sent as a number
            skipped.append(str(ocid))
    return numbers, skipped


def write_plan(path: Path, gold: Path, numbers: list[str], skipped: list[str]) -> dict:
    plan = dict(
        PLAN,
        written_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        written_before="any bid of this population was requested",
        gold_sha256=file_sha256(gold),
        population_size=len(numbers),
        identifiers_not_requestable=skipped,
        script_sha256=file_sha256(Path(__file__)),
    )
    path.parent.mkdir(parents=True, exist_ok=False)
    with path.open("x") as handle:
        json.dump(plan, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    return plan


def unanswered(connection: sqlite3.Connection, numbers: list[str]) -> list[str]:
    done = {
        row[0]
        for row in connection.execute(
            "SELECT tender_number FROM bid_capture_check WHERE endpoint = 'Bid' AND status IN "
            "(?, ?)",
            ANSWERED,
        )
    }
    return [number for number in numbers if number not in done]


def capture(
    store: Path,
    numbers: list[str],
    workers: int,
    interval: float,
    timeout: float,
    pause_after: int = 5,
    pause_seconds: float = 300,
):
    """One round over the unanswered tenders; pauses when the service keeps failing."""
    lock = threading.Lock()
    next_start = 0.0
    failures_in_a_row = 0

    def run(number: str) -> dict:
        nonlocal next_start
        with lock:
            wait = max(0.0, next_start - time.monotonic())
            next_start = max(next_start, time.monotonic()) + interval
        if wait:
            time.sleep(wait)
        return fetch(number, "Bid", timeout=timeout)

    counts = {}
    with closing(sqlite3.connect(store, timeout=30)) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.executescript(SCHEMA)
        todo = unanswered(connection, numbers)
        print(f"{len(todo)} of {len(numbers)} tenders still need an answer", flush=True)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(run, number) for number in todo]
            for done, future in enumerate(as_completed(futures), 1):
                result = record(connection, future.result())  # one writer thread
                counts[result["status"]] = counts.get(result["status"], 0) + 1
                failures_in_a_row = 0 if result["status"] in ANSWERED else failures_in_a_row + 1
                if failures_in_a_row >= pause_after:
                    # Give an overloaded public service time to recover before the next request.
                    with lock:
                        next_start = max(next_start, time.monotonic() + pause_seconds)
                    print(f"{failures_in_a_row} failures in a row; pausing", flush=True)
                    failures_in_a_row = 0
                if done % 100 == 0 or done == len(todo):
                    print(f"{done}/{len(todo)} {counts}", flush=True)
        left = len(unanswered(connection, numbers))
    return counts, left


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--passes", type=int, default=3, help="Rounds over unanswered tenders")
    args = parser.parse_args()

    numbers, skipped = population(args.gold)
    if args.plan.exists():
        plan = json.loads(args.plan.read_text())
        if plan.get("gold_sha256") != file_sha256(args.gold) or plan.get("population_size") != len(
            numbers
        ):
            sys.exit("The plan was written for another dataset; choose a new plan path")
    else:
        if args.store.exists():
            sys.exit("A new plan needs a new store, so that no answer predates the plan")
        plan = write_plan(args.plan, args.gold, numbers, skipped)
        print(f"plan written: {args.plan} ({len(numbers)} tenders)", flush=True)
    args.store.parent.mkdir(parents=True, exist_ok=True)
    # Largest estimates first, so that a capture cut short still covers the biggest tenders.
    estimate = (
        pd.read_parquet(args.gold, columns=["ocid", "estimated_value_eur"])
        .drop_duplicates("ocid")
        .assign(
            number=lambda frame: frame["ocid"].str[len(OCID_PREFIX) :].str.strip().str.casefold()
        )
        .set_index("number")["estimated_value_eur"]
    )
    ordered = sorted(numbers, key=lambda number: (-estimate.get(number, 0.0), number))
    for round_number in range(1, args.passes + 1):
        counts, left = capture(args.store, ordered, args.workers, args.interval, args.timeout)
        print(f"pass {round_number}: {counts}; unanswered now {left}", flush=True)
        if not left:
            break
    print(json.dumps({"store": str(args.store), "tenders": len(numbers), "unanswered": left}))


if __name__ == "__main__":
    main()
