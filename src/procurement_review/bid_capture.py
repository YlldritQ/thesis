"""Preserve public Bid/Award responses in the existing daily evidence store.

An empty response is not evidence that a tender received zero bids. Returned
records do not establish completeness, qualification, or an award's legal
status. Those questions belong to the evidence assessment layer.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import socket
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from http.client import HTTPException, HTTPSConnection
from itertools import repeat
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

API = "https://ocdskrpp.rks-gov.net/krppAPI"
ENDPOINTS = ("Bid", "Award")
MAX_BYTES = 8 * 1024 * 1024
# The source often needs ten to thirty seconds for one answer, sometimes more.
# The limit applies to each wait for data, not to the whole transfer.
TIMEOUT = 30
MAX_TIMEOUT = 60
# The daily worklist stops starting requests after 18 minutes; the Airflow task
# stops its subprocess after 25. A request that starts just before the limit
# and waits out a full time limit still ends before that.
PENDING_BUDGET = 18 * 60
# A daily run fails only if more than this share of its requests stays unanswered.
FAILED_SHARE_LIMIT = 0.5
ANSWERED = {"observed", "observed_empty"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS bid_response (
    sha256 TEXT PRIMARY KEY,
    body BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS bid_capture_check (
    id INTEGER PRIMARY KEY,
    tender_number TEXT NOT NULL,
    endpoint TEXT NOT NULL CHECK(endpoint IN ('Bid', 'Award')),
    observed_at TEXT NOT NULL,
    source_url TEXT NOT NULL,
    http_status INTEGER,
    status TEXT NOT NULL,
    response_sha256 TEXT REFERENCES bid_response(sha256),
    record_count INTEGER,
    detail TEXT
);
CREATE INDEX IF NOT EXISTS bid_capture_tender_time
    ON bid_capture_check(tender_number, endpoint, observed_at, id);
"""


def utc_text(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Observation times must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def tender_number(value: str) -> str:
    value = value.strip()
    if not value or len(value) > 200 or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("Invalid procurement number")
    return value.casefold()


class _IPv4Connection(HTTPSConnection):
    """Keep default TLS hostname/certificate verification, using IPv4 transport."""

    def connect(self):
        self._create_connection = self._connect_ipv4
        super().connect()

    @staticmethod
    def _connect_ipv4(address, timeout, source_address=None):
        host, port = address
        addresses = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
        return socket.create_connection(addresses[0][4], timeout, source_address)


class _IPv4Handler(HTTPSHandler):
    def https_open(self, request):
        return self.do_open(_IPv4Connection, request)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def fetch(number: str, endpoint: str, *, timeout: float = TIMEOUT, opener=None) -> dict:
    """One bounded request, retaining actual bytes even for a malformed response.

    ``transient`` marks a failure in transit or a server error, which a second
    request may get past. An answer that arrived and was rejected is not
    transient: it would be rejected again.
    """
    number = tender_number(number)
    if endpoint not in ENDPOINTS or not 0 < timeout <= MAX_TIMEOUT:
        raise ValueError("Unsupported endpoint or timeout")
    url = f"{API}/{endpoint}?{urlencode({'tenderNumber': number})}"
    result = {
        "tender_number": number,
        "endpoint": endpoint,
        "source_url": url,
        "http_status": None,
        "status": "source_error",
        "record_count": None,
        "detail": None,
        "body": None,
        "transient": False,
    }
    request = Request(
        url, headers={"Accept": "application/json", "User-Agent": "Procurement-study/1.0"}
    )
    try:
        open_url = opener or build_opener(_IPv4Handler(), _NoRedirect()).open
        with open_url(request, timeout=timeout) as response:
            result["http_status"] = response.status
            if response.geturl() != url:
                raise ValueError("Redirect is not accepted as procurement data")
            body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("Response exceeds the byte limit; no partial body accepted")
        result["body"] = body
        rows = json.loads(body)
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError("Expected an array of public records")
        # A different explicit tender number invalidates the entire response.
        # Missing identifiers remain unverified for downstream assessment.
        for row in rows:
            lot = row.get("tenderLot") or {}
            identifiers = [row.get("tenderNumber")]
            if isinstance(lot, dict):
                identifiers.append(lot.get("tenderNumber"))
            for stated in identifiers:
                if stated and tender_number(str(stated)).removeprefix("ocds-uhzcmx-") != number:
                    raise ValueError("Response contains a different procurement number")
        result.update(status="observed" if rows else "observed_empty", record_count=len(rows))
    except HTTPError as exc:
        result.update(http_status=exc.code, detail=f"HTTP {exc.code}", transient=exc.code >= 500)
        if exc.code in (401, 403):
            result["status"] = "access_denied"
        try:
            with exc:
                body = exc.read(MAX_BYTES + 1)
            if len(body) <= MAX_BYTES:
                result["body"] = body
        except (OSError, HTTPException):
            result["detail"] += "; error response body unavailable"
    except ValueError as exc:
        result["detail"] = str(exc)
    except (URLError, TimeoutError, OSError, HTTPException) as exc:
        result.update(detail=str(exc), transient=True)
    # Time is when the response was actually observed, never a document's date.
    result["observed_at"] = utc_text(datetime.now(timezone.utc))
    result["response_sha256"] = (
        hashlib.sha256(result["body"]).hexdigest() if result["body"] is not None else None
    )
    return result


def record(connection: sqlite3.Connection, observation: dict) -> dict:
    body = observation["body"]
    expected = hashlib.sha256(body).hexdigest() if body is not None else None
    if expected != observation["response_sha256"]:
        raise ValueError("Response hash does not match its bytes")
    with connection:
        if body is not None:
            connection.execute("INSERT OR IGNORE INTO bid_response VALUES (?, ?)", (expected, body))
        cursor = connection.execute(
            "INSERT INTO bid_capture_check(tender_number, endpoint, observed_at, source_url, "
            "http_status, status, response_sha256, record_count, detail) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            tuple(
                observation[key]
                for key in (
                    "tender_number",
                    "endpoint",
                    "observed_at",
                    "source_url",
                    "http_status",
                    "status",
                    "response_sha256",
                    "record_count",
                    "detail",
                )
            ),
        )
    return {
        key: value
        for key, value in {**observation, "check_id": cursor.lastrowid}.items()
        if key != "body"
    }


def latest(connection: sqlite3.Connection, number: str, *, as_of: datetime | None = None) -> dict:
    """Never silently substitute an old success for a newer failed observation."""
    cutoff = utc_text(as_of or datetime.now(timezone.utc))
    result = {}
    for endpoint in ENDPOINTS:
        row = connection.execute(
            "SELECT c.observed_at, c.source_url, c.status, c.response_sha256, b.body, c.detail "
            "FROM bid_capture_check c LEFT JOIN bid_response b ON b.sha256 = c.response_sha256 "
            "WHERE tender_number = ? AND endpoint = ? AND observed_at <= ? "
            "ORDER BY observed_at DESC, c.id DESC LIMIT 1",
            (tender_number(number), endpoint, cutoff),
        ).fetchone()
        if row is None:
            continue
        observed_at, url, status, checksum, body, detail = row
        if body is not None and hashlib.sha256(body).hexdigest() != checksum:
            raise ValueError("Stored bid response failed integrity verification")
        if checksum is not None and body is None:
            raise ValueError("Stored bid response is missing")
        result[endpoint] = {
            "observed_at": observed_at,
            "source_url": url,
            "status": status,
            "response_sha256": checksum,
            "detail": detail,
            "records": json.loads(body) if status in {"observed", "observed_empty"} else None,
        }
    return result


def pending(
    connection: sqlite3.Connection, *, now: datetime, limit: int, refresh_hours: float
) -> list[str]:
    """Fair bounded daily worklist from releases already captured by Airflow."""
    if limit < 1 or refresh_hours < 0:
        raise ValueError("Invalid capture worklist limits")
    if (
        connection.execute("SELECT 1 FROM sqlite_master WHERE name = 'release_version'").fetchone()
        is None
    ):
        return []
    numbers = set()
    for (payload,) in connection.execute("SELECT release_json FROM release_version"):
        release = json.loads(payload)
        number = tender_number(release["tender"]["id"])
        if str(release["ocid"]).casefold() == f"ocds-uhzcmx-{number}":
            numbers.add(number)
    cutoff = utc_text(now - timedelta(hours=refresh_hours))
    candidates = []
    for number in numbers:
        observations = latest(connection, number, as_of=now)
        if len(observations) < 2 or any(
            row["status"] not in {"observed", "observed_empty"} or row["observed_at"] < cutoff
            for row in observations.values()
        ):
            candidates.append(
                (max((r["observed_at"] for r in observations.values()), default=""), number)
            )
    return [number for _, number in sorted(candidates)[:limit]]


def capture_many(
    connection: sqlite3.Connection,
    numbers: list[str],
    *,
    workers: int = 2,
    timeout: float = TIMEOUT,
    fetcher=fetch,
    interval: float = 0.5,
    time_budget: float | None = None,
    clock=time.monotonic,
    sleep=time.sleep,
) -> list[dict]:
    """Fetch concurrently, rate-limit request starts, write SQLite in one thread.

    Tenders are taken in the order given. A request that failed in transit or
    with a server error is made once more, with twice the waiting time (at
    most ``MAX_TIMEOUT``), after every other request has had its turn. No
    request starts once ``time_budget`` seconds have passed; a request that
    never started is not recorded and stays on the worklist. Every request
    made is recorded, so a retried one appears twice.
    """
    if not 1 <= workers <= 4 or interval < 0 or (time_budget is not None and time_budget <= 0):
        raise ValueError("Invalid request concurrency")
    jobs = [
        (number, endpoint)
        for number in dict.fromkeys(tender_number(n) for n in numbers)
        for endpoint in ENDPOINTS
    ]
    lock = threading.Lock()
    next_start = 0.0
    stop_at = None if time_budget is None else clock() + time_budget

    def run(job, waiting_time):
        nonlocal next_start
        with lock:
            now = clock()
            start = max(next_start, now)
            if stop_at is not None and start >= stop_at:
                return None
            next_start = start + interval
        if start > now:
            sleep(start - now)
        return fetcher(*job, timeout=waiting_time)

    checks = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for waiting_time in (timeout, min(2 * timeout, MAX_TIMEOUT)):
            again = []
            for job, result in zip(jobs, pool.map(run, jobs, repeat(waiting_time))):
                if result is None:
                    continue
                if result.pop("transient", False):
                    again.append(job)
                checks.append(record(connection, result))
            jobs = again
    return checks


def summarize(checks: list[dict], jobs: int) -> dict:
    """Where each requested tender and endpoint stands after its last attempt."""
    final = {(row["tender_number"], row["endpoint"]): row["status"] for row in checks}
    answered = {endpoint for (_, endpoint), status in final.items() if status in ANSWERED}
    return {
        "requested": len(final),
        "unanswered": sum(status not in ANSWERED for status in final.values()),
        "access_denied": sum(status == "access_denied" for status in final.values()),
        "not_requested": max(0, jobs - len(final)),
        "endpoints_without_answer": sorted({endpoint for _, endpoint in final} - answered),
    }


def run_failed(summary: dict, *, strict: bool) -> bool:
    """Whether the run ends as failed.

    A request for named tenders is strict: every answer must be there. The
    daily worklist keeps unanswered requests for the next run, so it fails only
    when access is refused, when nothing at all could be requested, when one
    of the two endpoints gave no answer at all, or when more than half of the
    requested answers are missing.
    """
    if strict:
        return summary["unanswered"] > 0 or summary["not_requested"] > 0
    if summary["access_denied"] or summary["endpoints_without_answer"]:
        return True
    if summary["not_requested"] and not summary["requested"]:
        return True
    return summary["unanswered"] > FAILED_SHARE_LIMIT * summary["requested"]


def export_cases(connection: sqlite3.Connection, numbers: list[str], output: Path) -> dict:
    """Export exact bytes and unanswered questions, without inferring misconduct.

    Reviewed facts can subsequently be passed to the pure bid assessment module.
    """
    output.mkdir(parents=True, exist_ok=False)
    sources = output / "sources"
    sources.mkdir()
    cases = []
    for number in sorted({tender_number(n) for n in numbers}):
        exported = {}
        for endpoint, observation in latest(connection, number).items():
            checksum = observation["response_sha256"]
            if checksum:
                (body,) = connection.execute(
                    "SELECT body FROM bid_response WHERE sha256 = ?", (checksum,)
                ).fetchone()
                path = sources / f"{checksum}.bin"
                if not path.exists():
                    path.write_bytes(body)
            exported[endpoint] = {
                **observation,
                "captured_file": f"sources/{checksum}.bin" if checksum else None,
            }
        cases.append(
            {
                "tender_id": number,
                "assessment_status": "source_review_required",
                "observations": exported,
                "unverified_facts": [
                    "Exact procurement, evaluation round and lot identity",
                    "Whether all received bids are present",
                    "Comparable quantity, term, tax and unit/total price basis",
                    "Award criteria, bidder eligibility and reasons for rejection",
                    "Active/cancelled award status and bid/award chronology",
                ],
                "reviewed_facts": None,
            }
        )
    payload = {
        "schema_version": 1,
        "exported_at": utc_text(datetime.now(timezone.utc)),
        "interpretation": "Observed public responses only. Empty, failed or incomplete records do not establish clean procurement or zero bids. Source facts have not been independently certified.",
        "cases": cases,
    }
    packet = output / "cases.json"
    packet.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return {
        "directory": str(output),
        "cases": len(cases),
        "sha256": hashlib.sha256(packet.read_bytes()).hexdigest(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True)
    selector = parser.add_mutually_exclusive_group(required=True)
    selector.add_argument("--tender-number", action="append")
    selector.add_argument("--pending", action="store_true")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--refresh-hours", type=float, default=24)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    parser.add_argument(
        "--timeout",
        type=float,
        default=TIMEOUT,
        help=f"Seconds to wait each time for data, at most {MAX_TIMEOUT}; "
        "a second attempt waits twice as long, within the same limit",
    )
    parser.add_argument(
        "--time-budget",
        type=float,
        help="Seconds after which no further request starts "
        f"(default: {PENDING_BUDGET} with --pending, no limit with --tender-number)",
    )
    parser.add_argument(
        "--export-dir", type=Path, help="New directory for source packets and exact bytes"
    )
    args = parser.parse_args()
    if not 0 < args.timeout <= MAX_TIMEOUT:
        parser.error(f"--timeout must be above 0 and at most {MAX_TIMEOUT} seconds")
    if args.time_budget is not None and args.time_budget <= 0:
        parser.error("--time-budget must be above 0 seconds")
    time_budget = args.time_budget or (PENDING_BUDGET if args.pending else None)
    args.store.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(args.store, timeout=20)) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.executescript(SCHEMA)
        numbers = args.tender_number or pending(
            connection,
            now=datetime.now(timezone.utc),
            limit=args.limit,
            refresh_hours=args.refresh_hours,
        )
        checks = capture_many(
            connection,
            numbers,
            workers=args.workers,
            timeout=args.timeout,
            time_budget=time_budget,
        )
        packet = export_cases(connection, numbers, args.export_dir) if args.export_dir else None
    summary = summarize(checks, len(ENDPOINTS) * len({tender_number(n) for n in numbers}))
    print(
        json.dumps(
            {
                "store": str(args.store),
                "tenders": len(numbers),
                "summary": summary,
                "checks": checks,
                "case_packet": packet,
            },
            indent=2,
        )
    )
    if run_failed(summary, strict=not args.pending):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
