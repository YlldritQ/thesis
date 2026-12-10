"""Capture current official releases and evaluate them without a dashboard.

KRPP's dated endpoint selects tender deadlines. Each request and each distinct
release are retained so consumers can see which windows succeeded and which
records were new or revised. This is a separate store from the thesis snapshot.

KRPP answers slowly and sometimes not at all. A request that fails in transit
or with a server error is made once more in the same run. A daily run fails
only when yesterday's, today's or tomorrow's window is still missing at its
end; a window or tender asked for by date or number must always be observed.
Without --skip-mirror a failed mirror check fails the run as well.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from thesis.config import settings
from thesis.domain.features import build_tender_features
from thesis.io.writers import write_csv, write_json
from thesis.lineage import file_sha256
from thesis.locking import pipeline_lock
from thesis.paths import BRONZE_RELEASE
from thesis.pipeline.silver import (
    _extract_awards,
    _extract_tender,
    dedup_award_list,
    parse_source_dates,
)
from thesis.provenance import implementation_fingerprint
from thesis.release import validate_canonical_release

from . import ReviewPolicy, evaluate_tenders, policy_fingerprint

OFFICIAL_RELEASE_URL = "https://ocdskrpp.rks-gov.net/krppAPI/TenderRelease"
OCID = re.compile(r"ocds-uhzcmx-[^\x00-\x1f\x7f]{1,200}", re.IGNORECASE)
TIMEOUT = (8, 35)
# Seconds to connect and to wait for data. A deadline window often takes half a
# minute before KRPP starts to answer, and some have taken more than a minute.
# The second number limits each wait for data, not the whole transfer.
RELEASE_TIMEOUT = (10, 90)
ATTEMPTS = 2
RETRY_PAUSE = 20
# Second attempts and older windows start only while a request that runs into
# both limits would still end within this many seconds; the Airflow task stops
# its subprocess after 25 minutes.
TIME_BUDGET = 15 * 60
# Older windows that never answered, tried again by each daily run.
OLDER_WINDOWS = 2
# A daily window observed this recently is not requested again, so that a
# repeated run of the task only asks for what is still missing.
REUSE_WITHIN = timedelta(minutes=60)
AWARD_COLUMNS = [
    "ocid",
    "award_id",
    "award_uid",
    "award_lot_title",
    "award_lot_match_status",
    "award_date",
    "awarded_value_eur",
    "awarded_currency",
    "supplier_party_id",
    "supplier_uid",
    "supplier_name",
    "supplier_business_id",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS source_check (
    id INTEGER PRIMARY KEY,
    checked_at TEXT NOT NULL,
    source_url TEXT NOT NULL,
    selector TEXT NOT NULL,
    status TEXT NOT NULL,
    response_sha256 TEXT,
    records INTEGER,
    detail TEXT
);
CREATE TABLE IF NOT EXISTS release_version (
    ocid TEXT NOT NULL,
    release_sha256 TEXT NOT NULL,
    source_date TEXT,
    first_check_id INTEGER NOT NULL REFERENCES source_check(id),
    release_json TEXT NOT NULL,
    PRIMARY KEY (ocid, release_sha256)
);
CREATE TABLE IF NOT EXISTS observed_in (
    check_id INTEGER NOT NULL REFERENCES source_check(id),
    ocid TEXT NOT NULL,
    release_sha256 TEXT NOT NULL,
    PRIMARY KEY (check_id, ocid, release_sha256),
    FOREIGN KEY (ocid, release_sha256) REFERENCES release_version(ocid, release_sha256)
);
CREATE TABLE IF NOT EXISTS screening (
    ocid TEXT NOT NULL,
    release_sha256 TEXT NOT NULL,
    policy_sha256 TEXT NOT NULL,
    policy_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    PRIMARY KEY (ocid, release_sha256, policy_sha256),
    FOREIGN KEY (ocid, release_sha256) REFERENCES release_version(ocid, release_sha256)
);
"""


def json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def digest(content: str | bytes) -> str:
    return hashlib.sha256(content.encode() if isinstance(content, str) else content).hexdigest()


def policy_record(policy: ReviewPolicy) -> tuple[str, str]:
    payload = json_text(
        {
            "parameters": asdict(policy),
            "policy_sha256": policy_fingerprint(),
            "adapter_sha256": file_sha256(Path(__file__)),
            "normalization_sha256": implementation_fingerprint(),
        }
    )
    return digest(payload), payload


def parse_packages(payload: object, tender_number: str | None = None) -> list[dict]:
    """Validate release-package shape and exclude envelope timestamps from identity."""
    packages = payload if isinstance(payload, list) else [payload]
    unique = {}
    for package in packages:
        if not isinstance(package, dict) or not isinstance(package.get("releases"), list):
            raise ValueError("Expected a KRPP OCDS release package")
        for release in package["releases"]:
            if not isinstance(release, dict):
                raise ValueError("Expected a KRPP OCDS release object")
            ocid = release.get("ocid")
            tender = release.get("tender")
            if (
                not isinstance(ocid, str)
                or not OCID.fullmatch(ocid)
                or not isinstance(tender, dict)
            ):
                raise ValueError("Expected an identifiable Kosovo tender release")
            if tender_number and str(tender.get("id", "")).casefold() != tender_number.casefold():
                raise ValueError("KRPP returned a different tender than requested")
            unique[(ocid, digest(json_text(release)))] = release
    return list(unique.values())


def screen_release_batch(releases: list[dict], policy: ReviewPolicy) -> list[dict]:
    if not releases:
        return []
    tenders, awards = [], []
    # Versions of the same OCID are independent observations in this batch.
    for index, release in enumerate(releases):
        row_id = str(index)
        prepared = {
            **release,
            "ocid": row_id,
            "award": dedup_award_list(release.get("award") or release.get("awards") or []),
        }
        tenders.append({**_extract_tender(prepared), "source_ocid": release["ocid"]})
        awards.extend(_extract_awards(prepared))
    tender_frame = pd.DataFrame(tenders)
    for column in ("release_date", "start_date", "end_date"):
        tender_frame[column] = parse_source_dates(tender_frame[column])
    tender_frame["num_bidders"] = pd.array(tender_frame["num_bidders"], dtype="Int64")
    tender_frame["duration_computed_days"] = (
        (tender_frame["end_date"] - tender_frame["start_date"]).dt.total_seconds() / 86400
    ).round(2)
    tender_frame["end_before_start"] = tender_frame["end_date"].lt(tender_frame["start_date"])
    award_frame = pd.DataFrame(awards, columns=AWARD_COLUMNS)
    award_frame["award_date"] = parse_source_dates(award_frame["award_date"])
    award_frame["awarded_value_eur"] = pd.to_numeric(
        award_frame["awarded_value_eur"], errors="coerce"
    )
    features = build_tender_features(tender_frame, award_frame)
    scores = evaluate_tenders(features, award_frame, policy=policy)
    return json.loads(scores.to_json(orient="records", date_format="iso"))


def record_check(
    connection: sqlite3.Connection,
    *,
    url: str,
    selector: str,
    status: str,
    body_hash: str | None = None,
    count: int | None = None,
    detail: str | None = None,
) -> int:
    cursor = connection.execute(
        "INSERT INTO source_check(checked_at, source_url, selector, status, response_sha256, "
        "records, detail) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (datetime.now(timezone.utc).isoformat(), url, selector, status, body_hash, count, detail),
    )
    return int(cursor.lastrowid)


def selector_of(*, deadline: date | None = None, tender_number: str | None = None) -> str:
    if (deadline is None) == (tender_number is None):
        raise ValueError("Choose exactly one deadline date or tender number")
    return f"deadline:{deadline.isoformat()}" if deadline is not None else f"tender:{tender_number}"


def _worth_repeating(exc: Exception) -> bool:
    """Whether a second request may succeed where this one failed.

    A request that failed in transit (no connection, a timeout, a transfer
    that broke off) or with a server error may pass. An answer that arrived
    and was refused, could not be read or was rejected would end the same way.
    """
    if isinstance(exc, requests.HTTPError):
        status = getattr(exc.response, "status_code", None)
        return status is not None and status >= 500
    return isinstance(
        exc,
        (
            requests.ConnectionError,
            requests.Timeout,
            requests.exceptions.ChunkedEncodingError,
            requests.exceptions.ContentDecodingError,
        ),
    )


def capture(
    connection: sqlite3.Connection,
    session: requests.Session,
    *,
    deadline: date | None = None,
    tender_number: str | None = None,
    timeout: tuple[float, float] = RELEASE_TIMEOUT,
) -> dict:
    selector = selector_of(deadline=deadline, tender_number=tender_number)
    if deadline is not None:
        params = {
            "endDateFrom": deadline.isoformat(),
            "endDateEnd": (deadline + timedelta(days=1)).isoformat(),
        }
    else:
        params = {"tenderNumber": tender_number}
    url = requests.Request("GET", OFFICIAL_RELEASE_URL, params=params).prepare().url
    body_hash = None
    try:
        response = session.get(url, timeout=timeout)
        response.raise_for_status()
        body_hash = digest(response.content)
        releases = parse_packages(response.json(), tender_number)
    except (requests.RequestException, ValueError) as exc:
        with connection:
            record_check(
                connection,
                url=url,
                selector=selector,
                status="source_error",
                body_hash=body_hash,
                detail=str(exc),
            )
        return {
            "selector": selector,
            "status": "source_error",
            "detail": str(exc),
            "retryable": _worth_repeating(exc),
        }

    policy = ReviewPolicy()
    policy_hash, policy_json = policy_record(policy)
    try:
        scores = screen_release_batch(releases, policy)
    except (ValueError, TypeError, KeyError, OverflowError, AttributeError, IndexError) as exc:
        detail = f"Release processing failed: {exc}"
        with connection:
            record_check(
                connection,
                url=url,
                selector=selector,
                status="source_error",
                body_hash=body_hash,
                count=len(releases),
                detail=detail,
            )
        return {"selector": selector, "status": "source_error", "detail": detail}
    new = 0
    with connection:
        check_id = record_check(
            connection,
            url=url,
            selector=selector,
            status="observed",
            body_hash=body_hash,
            count=len(releases),
        )
        for release, score in zip(releases, scores):
            ocid = release["ocid"]
            payload = json_text(release)
            release_hash = digest(payload)
            result = connection.execute(
                "INSERT OR IGNORE INTO release_version VALUES (?, ?, ?, ?, ?)",
                (ocid, release_hash, release.get("date"), check_id, payload),
            )
            new += result.rowcount
            connection.execute(
                "INSERT INTO observed_in VALUES (?, ?, ?)", (check_id, ocid, release_hash)
            )
            connection.execute(
                "INSERT OR IGNORE INTO screening VALUES (?, ?, ?, ?, ?)",
                (ocid, release_hash, policy_hash, policy_json, json_text(score)),
            )
    return {
        "selector": selector,
        "status": "observed",
        "records": len(releases),
        "new_versions": new,
    }


def capture_targets(
    connection: sqlite3.Connection,
    session: requests.Session,
    targets: list[tuple[dict, bool]],
    *,
    read_timeout: float = RELEASE_TIMEOUT[1],
    time_budget: float = TIME_BUDGET,
    pause: float | None = None,
    clock=time.monotonic,
    sleep=time.sleep,
) -> list[dict]:
    """Request every target, and the failed ones once more, within a time budget.

    A target is the keyword arguments of one request (``deadline`` or
    ``tender_number``) and whether the run needs it. A needed target is always
    requested once. What the run needs comes first, with its second attempts;
    the other targets get the time that is left. Second attempts, and targets
    the run does not need, start only while a request that runs into both time
    limits would still end within ``time_budget`` seconds. The budget decides
    when a request may start; it does not cut one short. Every request made is
    stored as its own source check.
    """
    timeout = (RELEASE_TIMEOUT[0], read_timeout)
    pause = RETRY_PAUSE if pause is None else pause
    started = clock()

    def fits(delay: float = 0.0) -> bool:
        return clock() - started + delay + sum(timeout) <= time_budget

    results: list[dict | None] = [None] * len(targets)
    for wanted in (True, False):
        queue = [index for index, (_, needed) in enumerate(targets) if bool(needed) is wanted]
        for attempt in range(1, ATTEMPTS + 1):
            again = []
            for index in queue:
                request, needed = targets[index]
                if not (needed and attempt == 1) and not fits():
                    continue
                check = capture(connection, session, timeout=timeout, **request)
                if check.pop("retryable", False):
                    again.append(index)
                results[index] = {**check, "attempts": attempt, "required": needed}
            queue = again
            if not queue or attempt == ATTEMPTS or not fits(pause):
                break
            sleep(pause)
    return [
        result
        or {
            "selector": selector_of(**request),
            "status": "not_requested",
            "detail": "The time budget of this run was used up",
            "attempts": 0,
            "required": needed,
        }
        for result, (request, needed) in zip(results, targets)
    ]


def observed_recently(
    connection: sqlite3.Connection,
    selector: str,
    *,
    now: datetime | None = None,
    within: timedelta = REUSE_WITHIN,
) -> dict | None:
    """The last successful check of a selector, if it is recent enough to stand for this run."""
    row = connection.execute(
        "SELECT checked_at, records FROM source_check WHERE selector = ? AND status = 'observed' "
        "ORDER BY id DESC LIMIT 1",
        (selector,),
    ).fetchone()
    if row is None:
        return None
    try:
        age = (now or datetime.now(timezone.utc)) - datetime.fromisoformat(row[0])
    except (TypeError, ValueError):  # a time this program did not write
        return None
    if not timedelta(0) <= age <= within:
        return None
    return {
        "selector": selector,
        "status": "observed_earlier",
        "checked_at": row[0],
        "records": row[1],
    }


def rescreen(connection: sqlite3.Connection, policy: ReviewPolicy = ReviewPolicy()) -> int:
    """Apply the current policy to archived releases without requesting them again."""
    policy_hash, policy_json = policy_record(policy)
    candidates = connection.execute(
        "SELECT v.ocid, v.release_sha256, v.release_json FROM release_version v "
        "WHERE NOT EXISTS (SELECT 1 FROM screening s WHERE s.ocid = v.ocid "
        "AND s.release_sha256 = v.release_sha256 AND s.policy_sha256 = ?) "
        "ORDER BY v.ocid, v.release_sha256",
        (policy_hash,),
    )
    total = 0
    with connection:
        while rows := candidates.fetchmany(500):
            scores = screen_release_batch([json.loads(row[2]) for row in rows], policy)
            result = connection.executemany(
                "INSERT OR IGNORE INTO screening VALUES (?, ?, ?, ?, ?)",
                [
                    (ocid, release_hash, policy_hash, policy_json, json_text(score))
                    for (ocid, release_hash, _), score in zip(rows, scores)
                ],
            )
            total += result.rowcount
    return total


def _verified_priorities_stale(verified_manifest: Path, verified_bronze: dict) -> bool:
    data_dir = verified_manifest.parent
    # The marker is written after publication, so an interrupted build can leave
    # a newer local bronze release than the one previously verified.
    try:
        bronze = json.loads((data_dir / "raw" / "bronze.release.json").read_text())
    except (OSError, ValueError):
        return False
    if bronze != verified_bronze or not all(
        (data_dir / relative).is_file()
        for relative in (
            "gold/gold.release.json",
            "gold/tender_features.parquet",
            "silver/awards.parquet",
        )
    ):
        return False
    if not (data_dir / "review-priorities.csv").is_file():
        return True
    try:
        report = json.loads((data_dir / "review-priorities.json").read_text())
    except (OSError, ValueError):
        return True
    return not isinstance(report, dict) or report.get("policy_sha256") != policy_fingerprint()


def check_mirror(
    connection: sqlite3.Connection,
    session: requests.Session,
    verified_manifest: Path | None = None,
) -> dict:
    url = settings().ocds_publication_url
    selector = "ocp_mirror_metadata"
    try:
        reference = (
            verified_manifest
            if verified_manifest is not None and verified_manifest.is_file()
            else BRONZE_RELEASE
        )
        bronze = json.loads(reference.read_text())
        acquisition = bronze["metadata"]["acquisition"]
        response = session.head(url, allow_redirects=True, timeout=TIMEOUT)
        response.raise_for_status()
        etag = response.headers.get("ETag")
        modified = response.headers.get("Last-Modified")
        unchanged = (
            etag is not None
            and not etag.startswith("W/")
            and etag == acquisition.get("etag")
            and modified == acquisition.get("last_modified")
        )
        result = {
            "status": "same_metadata" if unchanged else "verify_download",
            "etag": etag,
            "last_modified": modified,
            "review_priorities_stale": (
                unchanged
                and verified_manifest is not None
                and reference == verified_manifest
                and _verified_priorities_stale(verified_manifest, bronze)
            ),
        }
    except (requests.RequestException, OSError, ValueError, KeyError) as exc:
        result = {"status": "source_error", "detail": str(exc)}
    with connection:
        record_check(
            connection,
            url=url,
            selector=selector,
            status=result["status"],
            detail=json_text(result),
        )
    return result


def process_mirror(data_dir: Path, verified_manifest: Path) -> dict:
    """Process a changed mirror through the existing verified ETL in separate storage."""
    env = {**os.environ, "THESIS_DATA_DIR": str(data_dir)}
    # The DAG validates each requested stage and skips fresh downstream artifacts.
    subprocess.run(
        [sys.executable, "-m", "thesis", "pipeline", "run", "--only", "bronze,silver,gold"],
        env=env,
        check=True,
        stdout=sys.stderr,
    )
    return publish_mirror_screening(data_dir, verified_manifest)


def publish_mirror_screening(data_dir: Path, verified_manifest: Path) -> dict:
    """Export priorities and advance the verified marker after a successful build."""
    tenders_path = data_dir / "gold" / "tender_features.parquet"
    awards_path = data_dir / "silver" / "awards.parquet"
    tenders = pd.read_parquet(tenders_path)
    awards = pd.read_parquet(awards_path)
    evaluated = evaluate_tenders(tenders, awards)
    evaluated["screen_reasons"] = evaluated["screen_reasons"].map("|".join)
    report = {
        "tenders_sha256": file_sha256(tenders_path),
        "awards_sha256": file_sha256(awards_path),
        "policy_sha256": policy_fingerprint(),
        "counts": {
            key: int(value) for key, value in evaluated["screen_status"].value_counts().items()
        },
    }
    write_csv(tenders[["ocid"]].join(evaluated), data_dir / "review-priorities.csv")
    write_json(report, data_dir / "review-priorities.json")
    write_json(
        json.loads((data_dir / "raw" / "bronze.release.json").read_text()), verified_manifest
    )
    return report


def regular_deadlines(today: date) -> list[date]:
    """Yesterday's, today's and tomorrow's deadline windows, which every daily run needs."""
    return [today + timedelta(days=offset) for offset in (-1, 0, 1)]


def unobserved_deadlines(connection: sqlite3.Connection, today: date) -> list[date]:
    """Windows of the last two weeks, before yesterday's, that were never observed.

    A window that was never requested comes first, the oldest first. The others
    follow with the one whose last request is longest ago first, so that the
    few tried by each run are not always the same ones.
    """
    first, end = today - timedelta(days=14), regular_deadlines(today)[0]
    checked = {
        selector: (last, observed)
        for selector, last, observed in connection.execute(
            "SELECT selector, MAX(id), SUM(status = 'observed') FROM source_check "
            "WHERE selector >= ? AND selector < ? GROUP BY selector",
            (f"deadline:{first}", f"deadline:{end}"),
        )
    }
    gaps = []
    for offset in range((end - first).days):
        day = first + timedelta(days=offset)
        last, observed = checked.get(f"deadline:{day}", (0, 0))
        if not observed:
            gaps.append((last, day))
    return [day for _, day in sorted(gaps)]


def recent_deadlines(connection: sqlite3.Connection, today: date) -> list[date]:
    older = unobserved_deadlines(connection, today)[:OLDER_WINDOWS]
    return [*regular_deadlines(today), *older]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True, help="Local SQLite evidence store")
    selectors = parser.add_mutually_exclusive_group()
    selectors.add_argument("--deadline", type=date.fromisoformat, action="append")
    selectors.add_argument("--tender-number", action="append")
    selectors.add_argument("--rescreen-only", action="store_true")
    selectors.add_argument("--mirror-check-only", action="store_true")
    selectors.add_argument("--publish-mirror", action="store_true")
    parser.add_argument("--as-of", type=date.fromisoformat, help="Anchor the daily KRPP windows")
    parser.add_argument("--skip-mirror", action="store_true")
    parser.add_argument(
        "--mirror-data", type=Path, help="Process changed mirror data in this separate directory"
    )
    parser.add_argument(
        "--read-timeout",
        type=float,
        default=RELEASE_TIMEOUT[1],
        help="Seconds to wait each time for KRPP to send data",
    )
    parser.add_argument(
        "--time-budget",
        type=float,
        default=TIME_BUDGET,
        help="Seconds within which a second attempt or an older window must be able to end",
    )
    args = parser.parse_args()
    if args.read_timeout <= 0 or args.time_budget <= 0:
        parser.error("--read-timeout and --time-budget must be above 0 seconds")
    mirror_data = args.mirror_data.resolve() if args.mirror_data else None
    verified_manifest = mirror_data / "verified-bronze.json" if mirror_data is not None else None
    if args.publish_mirror:
        if mirror_data is None or mirror_data != settings().data_dir.resolve():
            parser.error("--publish-mirror requires THESIS_DATA_DIR to match --mirror-data")
        with pipeline_lock():
            validate_canonical_release(
                "gold", require_current_provenance=True, require_current_runtime=True
            )
            print(json.dumps(publish_mirror_screening(mirror_data, verified_manifest), indent=2))
        return
    if mirror_data is not None and mirror_data == settings().data_dir.resolve():
        parser.error("--mirror-data must differ from the thesis dataset directory")
    if args.mirror_check_only and args.skip_mirror:
        parser.error("--mirror-check-only requires the mirror check")
    args.store.parent.mkdir(parents=True, exist_ok=True)
    with (
        closing(sqlite3.connect(args.store, timeout=20)) as connection,
        requests.Session() as session,
    ):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.executescript(SCHEMA)
        if args.rescreen_only:
            print(json.dumps({"store": str(args.store), "new_screenings": rescreen(connection)}))
            return
        result = {"store": str(args.store), "checks": []}
        if not args.skip_mirror:
            result["mirror"] = check_mirror(connection, session, verified_manifest)
        if args.mirror_check_only:
            print(json.dumps(result, indent=2, ensure_ascii=False))
            if result["mirror"]["status"] == "source_error":
                raise SystemExit(1)
            return
        # What was asked for by date or number is needed and always requested.
        if args.tender_number:
            targets = [
                ({"tender_number": number}, True) for number in dict.fromkeys(args.tender_number)
            ]
        elif args.deadline:
            targets = [({"deadline": deadline}, True) for deadline in dict.fromkeys(args.deadline)]
        else:
            today = args.as_of or datetime.now(ZoneInfo("Europe/Belgrade")).date()
            regular = regular_deadlines(today)
            targets = []
            # Older windows that never answered are tried again without deciding the result.
            for deadline in dict.fromkeys(recent_deadlines(connection, today)):
                needed = deadline in regular
                earlier = observed_recently(connection, selector_of(deadline=deadline))
                if earlier is None:
                    targets.append(({"deadline": deadline}, needed))
                else:
                    result["checks"].append({**earlier, "attempts": 0, "required": needed})
        result["checks"] += capture_targets(
            connection,
            session,
            targets,
            read_timeout=args.read_timeout,
            time_budget=args.time_budget,
        )
        if not (args.tender_number or args.deadline):
            # Older windows do not decide the result; the gaps that remain are listed.
            result["unobserved_older"] = [
                deadline.isoformat() for deadline in unobserved_deadlines(connection, today)
            ]
        result["new_screenings"] = rescreen(connection)
        if mirror_data is not None and result.get("mirror", {}).get("status") == "verify_download":
            result["mirror"]["processed"] = process_mirror(mirror_data, verified_manifest)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if (
        any(
            check["required"] and check["status"] not in {"observed", "observed_earlier"}
            for check in result["checks"]
        )
        or result.get("mirror", {}).get("status") == "source_error"
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
