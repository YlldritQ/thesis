"""Collect the Review Panel's decision category of every complaint in the OSHP register.

The public register can be searched by decision category ("Vendimi i PSH-së").
For each category, every result page is downloaded (one request at a time) and
kept as exact bytes with its SHA-256 in a SQLite store outside the repository.
The table written to ``--output`` has one row per complaint and category: the
case number, the procurement number, the decision date and the category. The
number of results the register reports for each category is checked against
the rows collected. The output file must be new; the capture can be rerun to
continue from the store.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import math
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.capture_oshp_decisions import SCHEMA, get  # noqa: E402

from procurement_review.oshp_decisions import parse_register  # noqa: E402

CATEGORY_URL = (
    "https://oshp.rks-gov.net/sq/ProcurementActivities/Search?SelectedDepositTypes={}&page={}"
)
CATEGORIES = {
    1: "Aprovim i ankesës",
    2: "Aprovim i pjesërishëm",
    3: "Rivlerësimi",
    4: "Vërtetim i vendimit të AK",
    5: "Flakje",
    6: "Riternderim",
    7: "Refuzim - e pabazuar",
    8: "Zgjatje e afatit për ofertim",
    9: "Urdhëresë për zbatim të vendimit",
    10: "Anulim i anulimit të aktivitetit",
    12: "Anulim i AP",
    14: "Ndryshime ne D.Tenderit",
    15: "Gjobë",
    16: "Anulim I njoftimit për kontratë",
}
PAGE_SIZE = 10


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def page_body(db: sqlite3.Connection, url: str, timeout: float, interval: float) -> bytes | None:
    row = db.execute(
        "SELECT body FROM fetch WHERE url = ? AND http_status = 200", (url,)
    ).fetchone()
    if row:
        return gzip.decompress(row[0])
    for wait in (0, 10, 30, 60):
        time.sleep(wait)
        try:
            status, body = get(url, timeout)
        except Exception as failure:  # noqa: BLE001 - recorded, then retried
            status, body, error = None, b"", str(failure)[:300]
        else:
            error = "" if status == 200 else f"HTTP {status}"
        db.execute(
            "INSERT OR REPLACE INTO fetch VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                url,
                "category",
                None,
                _now(),
                status,
                hashlib.sha256(body).hexdigest() if status == 200 else None,
                gzip.compress(body) if status == 200 else None,
                error,
            ),
        )
        db.commit()
        time.sleep(interval)
        if status == 200:
            return body
    return None


def reported_total(page: str) -> int | None:
    found = re.findall(r"(\d+)\s*rezultat", html.unescape(page))
    return int(found[0]) if found else None


def capture(store: Path, timeout: float, interval: float) -> tuple[pd.DataFrame, dict]:
    db = sqlite3.connect(store)
    db.executescript(SCHEMA)
    rows, totals = [], {}
    for category, name in CATEGORIES.items():
        first = page_body(db, CATEGORY_URL.format(category, 1), timeout, interval)
        if first is None:
            raise RuntimeError(f"Category {category} could not be read")
        total = reported_total(first.decode("utf-8", errors="replace")) or 0
        pages = max(1, math.ceil(total / PAGE_SIZE))
        collected = 0
        for page in range(1, pages + 1):
            url = CATEGORY_URL.format(category, page)
            body = first if page == 1 else page_body(db, url, timeout, interval)
            if body is None:
                raise RuntimeError(f"Category {category}, page {page} could not be read")
            digest = hashlib.sha256(body).hexdigest()
            for record in parse_register(body.decode("utf-8", errors="replace")):
                collected += 1
                rows.append(
                    {
                        "case_number": record["case_number"],
                        "procurement_number": record["procurement_number"],
                        "filed": record["filed"],
                        "decision_date": record["decision_date"],
                        "category_id": category,
                        "category": name,
                        "source_url": url,
                        "source_sha256": digest,
                    }
                )
        totals[str(category)] = {"name": name, "reported": total, "collected": collected}
        print(f"{category:2d} {name:35s} reported {total:5d} collected {collected:5d}", flush=True)
    db.close()
    return pd.DataFrame(rows), totals


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--interval", type=float, default=1.0)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("Choose a new output file; collected results are never overwritten")
    table, totals = capture(args.store, args.timeout, args.interval)
    mismatched = {k: v for k, v in totals.items() if v["reported"] != v["collected"]}
    table.to_csv(args.output, index=False)
    print({"rows": len(table), "mismatched_categories": mismatched})


if __name__ == "__main__":
    main()
