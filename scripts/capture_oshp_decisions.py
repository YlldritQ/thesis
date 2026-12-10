"""Download the OSHP register entries and Review Panel decisions for a frozen sample.

For each procurement number of the sample's ``sample.csv``, the public register is
searched by exact number and every decision PDF linked to a matching complaint is
downloaded. Pages and documents are kept as exact bytes with their SHA-256 in a
SQLite store, which should live outside the repository. The capture is paced (one
request at a time), pauses when the service keeps failing, and can be run again to
continue where it stopped.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from procurement_review.oshp_decisions import (  # noqa: E402
    SEARCH_URL,
    number_key,
    parse_register,
)

USER_AGENT = "Mozilla/5.0 (compatible; procurement-review-research)"
SCHEMA = """
CREATE TABLE IF NOT EXISTS fetch (
    url TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    procurement_number TEXT,
    observed_at TEXT NOT NULL,
    http_status INTEGER,
    sha256 TEXT,
    body BLOB,
    error TEXT
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get(url: str, timeout: float) -> tuple[int, bytes]:
    """Status and body of a GET request. curl is used because Python's TLS stack on this
    machine (LibreSSL 2.8) stalls on the service."""
    with tempfile.NamedTemporaryFile() as body:
        done = subprocess.run(  # noqa: S603 - fixed program, URL built from the register
            [
                "curl",
                "--silent",
                "--location",
                "--max-time",
                str(int(timeout)),
                "--user-agent",
                USER_AGENT,
                "--output",
                body.name,
                "--write-out",
                "%{http_code}",
                url,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if done.returncode != 0:
            raise RuntimeError(f"curl exit {done.returncode}: {done.stderr.strip()[:200]}")
        return int(done.stdout.strip() or 0), Path(body.name).read_bytes()


def stored(db: sqlite3.Connection, url: str) -> bytes | None:
    row = db.execute(
        "SELECT body FROM fetch WHERE url = ? AND http_status = 200 AND body IS NOT NULL", (url,)
    ).fetchone()
    return gzip.decompress(row[0]) if row else None


def fetch(db: sqlite3.Connection, url: str, kind: str, number: str, timeout: float) -> bytes | None:
    """The body of a URL, from the store or the service; None after a failure."""
    known = stored(db, url)
    if known is not None:
        return known
    try:
        status, body = get(url, timeout)
        error = "" if status == 200 else f"HTTP {status}"
    except Exception as failure:  # noqa: BLE001 - every failure is recorded and retried later
        status, body, error = None, b"", str(failure)[:300]
    db.execute(
        "INSERT OR REPLACE INTO fetch VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            url,
            kind,
            number,
            _now(),
            status,
            hashlib.sha256(body).hexdigest() if status == 200 else None,
            gzip.compress(body) if status == 200 else None,
            error,
        ),
    )
    db.commit()
    return body if status == 200 else None


def _decided_on_or_after(record: dict, start: str | None) -> bool:
    """Whether the decision date (dd/mm/yyyy) is on or after ``start`` (yyyy-mm-dd)."""
    if not start:
        return True
    day, month, year = (record["decision_date"].split("/") + ["", "", ""])[:3]
    return f"{year}-{month}-{day}" >= start if year else True


def capture(
    sample: Path,
    store: Path,
    interval: float,
    timeout: float,
    passes: int,
    decided_from: str | None = None,
) -> dict:
    numbers = pd.read_csv(sample, usecols=["procurement_number"])["procurement_number"].tolist()
    db = sqlite3.connect(store)
    db.executescript(SCHEMA)
    summary = {}
    for attempt in range(1, passes + 1):
        failures_in_a_row, failed = 0, 0
        for done, number in enumerate(numbers, 1):
            url = SEARCH_URL.format(urllib.parse.quote(number, safe=""))
            fresh = stored(db, url) is None
            page = fetch(db, url, "search", number, timeout)
            if fresh:
                time.sleep(interval)
            if page is None:
                failed += 1
                failures_in_a_row += 1
                if failures_in_a_row >= 5:
                    print("5 failures in a row; pausing", flush=True)
                    time.sleep(300)
                    failures_in_a_row = 0
                continue
            failures_in_a_row = 0
            records = parse_register(page.decode("utf-8", errors="replace"))
            for record in records:
                if number_key(record["procurement_number"]) != number_key(number):
                    continue
                # The service no longer holds older decisions; asking for them is wasted load.
                if not _decided_on_or_after(record, decided_from):
                    continue
                for link, _ in record["decisions"]:
                    fresh = stored(db, link) is None
                    if fetch(db, link, "decision", number, timeout) is None:
                        failed += 1
                    if fresh:
                        time.sleep(interval)
            if done % 50 == 0:
                print(f"pass {attempt}: {done}/{len(numbers)}, failures {failed}", flush=True)
        summary[f"pass_{attempt}_failures"] = failed
        print(f"pass {attempt} done, failures {failed}", flush=True)
        if not failed:
            break
    summary["stored"] = db.execute(
        "SELECT kind, COUNT(*) FROM fetch WHERE http_status = 200 GROUP BY kind"
    ).fetchall()
    db.close()
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=Path, required=True)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--passes", type=int, default=3)
    parser.add_argument(
        "--decided-from", help="Request only decisions dated on or after this day (yyyy-mm-dd)"
    )
    args = parser.parse_args()
    print(
        capture(
            args.sample, args.store, args.interval, args.timeout, args.passes, args.decided_from
        )
    )


if __name__ == "__main__":
    main()
