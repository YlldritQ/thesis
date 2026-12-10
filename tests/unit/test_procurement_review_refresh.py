from __future__ import annotations

import json
import re
import sqlite3
import sys
from contextlib import closing
from datetime import date, datetime, timedelta, timezone

import pytest
import requests

from procurement_review import ReviewPolicy, refresh
from procurement_review.refresh import (
    SCHEMA,
    capture,
    capture_targets,
    observed_recently,
    parse_packages,
    recent_deadlines,
    record_check,
    rescreen,
    unobserved_deadlines,
)


def _release():
    return {
        "ocid": "ocds-uhzcmx-208/97800-26-9678-2-3-6",
        "id": "release-1",
        "date": "2026-10-10T10:00:00+01:00",
        "tender": {
            "id": "208/97800-26-9678-2-3-6",
            "title": "Example tender",
            "mainProcurementCategory": "services",
            "procurementMethod": "open",
            "tenderPeriod": {
                "startDate": "2026-10-10T10:00:00+01:00",
                "endDate": "2026-11-11T12:00:00+01:00",
            },
        },
    }


def test_capture_preserves_revisions_and_distinguishes_failed_checks():
    release = _release()

    class Source:
        def get(self, url, *, timeout):
            assert "endDateFrom=2026-11-11" in url and "endDateEnd=2026-11-12" in url
            reply = requests.Response()
            reply.status_code = 200
            reply._content = json.dumps({"publishedDate": self.now, "releases": [release]}).encode()
            return reply

    source = Source()
    source.now = "2026-11-11T13:00:00Z"
    deadline = date(2026, 11, 11)
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.executescript(SCHEMA)
        assert capture(connection, source, deadline=deadline)["new_versions"] == 1
        source.now = "2026-11-11T13:10:00Z"
        assert capture(connection, source, deadline=deadline)["new_versions"] == 0
        release["tender"]["title"] = "Corrected title"
        assert capture(connection, source, deadline=deadline)["new_versions"] == 1
        release["ocid"] = "unrelated"
        assert capture(connection, source, deadline=deadline)["status"] == "source_error"
        assert connection.execute("SELECT count(*) FROM release_version").fetchone() == (2,)
        assert connection.execute("SELECT count(*) FROM observed_in").fetchone() == (3,)
        assert connection.execute("SELECT count(*) FROM screening").fetchone() == (2,)
        assert rescreen(connection) == 0
        assert rescreen(connection, ReviewPolicy(single_bidder_weight=0.1)) == 2
        assert rescreen(connection, ReviewPolicy(single_bidder_weight=0.1)) == 0
        assert connection.execute("SELECT count(*) FROM release_version").fetchone() == (2,)
        assert connection.execute("SELECT count(*) FROM screening").fetchone() == (4,)
        assert date(2026, 11, 11) not in recent_deadlines(connection, date(2026, 11, 13))


def test_a_release_that_breaks_screening_is_a_failed_check_and_not_a_crash():
    broken = _release()
    broken["tender"]["tenderPeriod"] = "x"

    class Source:
        def get(self, url, *, timeout):
            response = requests.Response()
            response.status_code = 200
            response._content = json.dumps({"releases": [broken]}).encode()
            return response

    with closing(sqlite3.connect(":memory:")) as connection:
        connection.executescript(SCHEMA)
        check = capture(connection, Source(), deadline=date(2026, 11, 11))
        assert check["status"] == "source_error" and not check.get("retryable")
        assert check["detail"].startswith("Release processing failed")
        stored = connection.execute("SELECT status, detail FROM source_check").fetchall()
        assert stored == [("source_error", check["detail"])]
        assert connection.execute("SELECT count(*) FROM release_version").fetchone() == (0,)


def test_exact_query_rejects_unrelated_release():
    release = _release()
    assert parse_packages([{"releases": [release]}, {"releases": [release]}]) == [release]
    with pytest.raises(ValueError, match="different tender"):
        parse_packages({"releases": [release]}, tender_number="different-procurement")


def test_mirror_check_returns_the_gate_result_without_ingesting(tmp_path, monkeypatch, capsys):
    mirror = tmp_path / "mirror"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "refresh",
            "--store",
            str(tmp_path / "evidence.sqlite3"),
            "--mirror-data",
            str(mirror),
            "--mirror-check-only",
        ],
    )

    def check(_connection, _session, marker):
        assert marker == mirror / "verified-bronze.json"
        return {"status": "verify_download"}

    def unexpected(*_args, **_kwargs):
        pytest.fail("A mirror check must leave ingestion to its downstream task")

    monkeypatch.setattr(refresh, "check_mirror", check)
    monkeypatch.setattr(refresh, "capture", unexpected)
    monkeypatch.setattr(refresh, "process_mirror", unexpected)
    refresh.main()
    assert json.loads(capsys.readouterr().out)["mirror"]["status"] == "verify_download"


def test_unchanged_mirror_requests_policy_export_only_for_verified_local_release(tmp_path):
    mirror = tmp_path / "mirror"
    mirror.mkdir()
    verified = mirror / "verified-bronze.json"
    modified = "Mon, 20 Apr 2026 10:00:00 GMT"
    bronze = {"metadata": {"acquisition": {"etag": '"archive"', "last_modified": modified}}}
    verified.write_text(json.dumps(bronze))

    class Source:
        etag = '"archive"'

        def head(self, url, *, allow_redirects, timeout):
            response = requests.Response()
            response.status_code = 200
            response.headers.update({"ETag": self.etag, "Last-Modified": modified})
            return response

    with closing(sqlite3.connect(":memory:")) as connection:
        connection.executescript(SCHEMA)
        source = Source()
        result = refresh.check_mirror(connection, source, verified)
        assert result["status"] == "same_metadata"
        assert result["review_priorities_stale"] is False

        for relative in (
            "raw/bronze.release.json",
            "gold/gold.release.json",
            "gold/tender_features.parquet",
            "silver/awards.parquet",
        ):
            artifact = mirror / relative
            artifact.parent.mkdir(exist_ok=True)
            artifact.touch()
        local_bronze = mirror / "raw" / "bronze.release.json"
        local_bronze.write_text(json.dumps(bronze))
        assert refresh.check_mirror(connection, source, verified)["review_priorities_stale"] is True

        (mirror / "review-priorities.csv").touch()
        report = mirror / "review-priorities.json"
        report.write_text(json.dumps({"policy_sha256": "old"}))
        assert refresh.check_mirror(connection, source, verified)["review_priorities_stale"] is True
        report.write_text(json.dumps({"policy_sha256": refresh.policy_fingerprint()}))
        assert (
            refresh.check_mirror(connection, source, verified)["review_priorities_stale"] is False
        )

        local_bronze.write_text(json.dumps({**bronze, "version": "unverified"}))
        report.unlink()
        assert (
            refresh.check_mirror(connection, source, verified)["review_priorities_stale"] is False
        )
        source.etag = '"updated-archive"'
        assert refresh.check_mirror(connection, source, verified)["status"] == "verify_download"


def test_daily_refresh_rescreens_old_versions_even_if_source_unavailable(
    tmp_path, monkeypatch, capsys
):
    class Source:
        def get(self, url, *, timeout):
            response = requests.Response()
            response.status_code = 200
            response._content = json.dumps({"releases": [_release()]}).encode()
            return response

    store = tmp_path / "evidence.sqlite3"
    with closing(sqlite3.connect(store)) as connection:
        connection.executescript(SCHEMA)
        capture(connection, Source(), deadline=date(2026, 11, 11))
        with connection:
            connection.execute("UPDATE screening SET policy_sha256 = 'old-policy'")

    monkeypatch.setattr(sys, "argv", ["refresh", "--store", str(store), "--skip-mirror"])
    monkeypatch.setattr(refresh, "capture", lambda *_args, **_kwargs: {"status": "source_error"})
    for expected in (1, 0):
        with pytest.raises(SystemExit, match="1"):
            refresh.main()
        assert json.loads(capsys.readouterr().out)["new_screenings"] == expected

    with closing(sqlite3.connect(store)) as connection:
        assert connection.execute("SELECT count(*) FROM release_version").fetchone() == (1,)
        assert connection.execute("SELECT count(*) FROM screening").fetchone() == (2,)


def _reply(payload=None, status=200):
    reply = requests.Response()
    reply.status_code = status
    reply._content = json.dumps({"releases": [_release()]} if payload is None else payload).encode()
    return reply


def _store():
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys=ON")
    connection.executescript(SCHEMA)
    return connection


def _day(url):
    return re.search(r"endDateFrom=([0-9-]+)", url).group(1)


def test_a_failed_window_is_requested_once_more_and_every_request_is_stored():
    answers = [requests.ReadTimeout("Read timed out."), _reply()]
    timeouts, slept = [], []

    class Source:
        def get(self, url, *, timeout):
            timeouts.append(timeout)
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

    with closing(_store()) as connection:
        checks = capture_targets(
            connection,
            Source(),
            [({"deadline": date(2026, 11, 11)}, True)],
            read_timeout=75,
            sleep=slept.append,
        )
        assert checks == [
            {
                "selector": "deadline:2026-11-11",
                "status": "observed",
                "records": 1,
                "new_versions": 1,
                "attempts": 2,
                "required": True,
            }
        ]
        # Both requests use the given waiting time, and the second follows a pause.
        assert timeouts == [(10, 75), (10, 75)] and slept == [refresh.RETRY_PAUSE]
        stored = connection.execute("SELECT status FROM source_check ORDER BY id").fetchall()
        assert stored == [("source_error",), ("observed",)]


def test_only_failures_that_may_pass_are_requested_again():
    unrelated = {**_release(), "ocid": "unrelated"}
    page = _reply()
    page._content = b"<html>maintenance</html>"  # an answer that arrived and is not JSON
    answers = {
        "2026-11-11": [_reply({"releases": [unrelated]})],  # an answer that is rejected
        "2026-11-12": [_reply(status=404)],
        "2026-11-13": [_reply(status=500), _reply(status=500)],
        "2026-11-14": [_reply(), _reply()],
        "2026-11-15": [page, _reply()],
        "2026-11-16": [requests.ConnectionError("Connection aborted."), _reply()],
        "2026-11-17": [requests.exceptions.ChunkedEncodingError("Connection broken"), _reply()],
    }

    class Source:
        def get(self, url, *, timeout):
            answer = answers[_day(url)].pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

    with closing(_store()) as connection:
        checks = capture_targets(
            connection,
            Source(),
            [({"deadline": date(2026, 11, day)}, True) for day in range(11, 18)],
            pause=0,
        )
        assert [(check["status"], check["attempts"]) for check in checks] == [
            ("source_error", 1),
            ("source_error", 1),
            ("source_error", 2),
            ("observed", 1),
            ("source_error", 1),
            ("observed", 2),
            ("observed", 2),
        ]
        assert all("retryable" not in check for check in checks)
        assert [len(left) for left in answers.values()] == [0, 0, 0, 1, 1, 0, 0]
        assert connection.execute("SELECT count(*) FROM source_check").fetchone() == (10,)
    with pytest.raises(ValueError, match="exactly one"):
        refresh.selector_of()


def test_the_time_budget_limits_second_attempts_and_older_windows_only():
    needed = [({"deadline": date(2026, 11, day)}, True) for day in (10, 11, 12)]
    older = [({"deadline": date(2026, 11, day)}, False) for day in (3, 4)]

    def run(time_budget):
        clock, requested = [0.0], []

        class Source:
            def get(self, url, *, timeout):
                requested.append(_day(url)[-2:])
                clock[0] += sum(timeout)  # every request runs into its time limit
                raise requests.ReadTimeout("Read timed out.")

        with closing(_store()) as connection:
            checks = capture_targets(
                connection,
                Source(),
                [older[0], *needed, older[1]],
                time_budget=time_budget,
                clock=lambda: clock[0],
                sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds),
            )
            stored = connection.execute("SELECT count(*) FROM source_check").fetchone()[0]
        assert stored == len(requested)
        return requested, [(check["status"], check["attempts"]) for check in checks], clock[0]

    failed, skipped = "source_error", ("not_requested", 0)
    # One request can take 100 seconds. What the run needs is requested first and then once
    # more; the older windows get the time that is left.
    requested, outcome, seconds = run(refresh.TIME_BUDGET)
    assert requested == ["10", "11", "12", "10", "11", "12", "03", "04"] and seconds == 820
    assert outcome == [(failed, 1), *[(failed, 2)] * 3, (failed, 1)]
    # A second attempt starts only while a whole request can still end in time.
    requested, outcome, seconds = run(450)
    assert requested == ["10", "11", "12", "10"] and seconds == 420
    assert outcome == [skipped, (failed, 2), (failed, 1), (failed, 1), skipped]
    # The pause counts as well: 300 seconds used, 20 of pause and 100 for the request.
    # One second less leaves no room for that, but room for the first try of an older window.
    assert run(420)[0] == ["10", "11", "12", "10"]
    requested, _, seconds = run(419)
    assert requested == ["10", "11", "12", "03"] and seconds == 400
    # With time to spare the older windows are tried a second time too, after a pause.
    requested, _, seconds = run(2000)
    assert requested == ["10", "11", "12", "10", "11", "12", "03", "04", "03", "04"]
    assert seconds == 1040
    # Even a budget that is already used up does not skip what the run needs.
    requested, outcome, _ = run(1)
    assert requested == ["10", "11", "12"]
    assert [status for status, _ in outcome] == ["not_requested", *[failed] * 3, "not_requested"]
    # The Airflow task stops the program after 25 minutes; the budget stays well below.
    assert refresh.TIME_BUDGET + sum(refresh.RELEASE_TIMEOUT) < 25 * 60


def test_only_a_recent_successful_check_stands_for_a_window():
    now = datetime.now(timezone.utc)
    with closing(_store()) as connection:
        with connection:
            for selector, status, age in (
                ("deadline:2026-11-13", "source_error", timedelta(minutes=5)),
                ("deadline:2026-11-14", "observed", timedelta(hours=3)),
                ("deadline:2026-11-14", "observed", timedelta(minutes=10)),
                ("deadline:2026-11-15", "observed", timedelta(hours=3)),
                ("deadline:2026-11-15", "source_error", timedelta(minutes=5)),
                ("deadline:2026-11-16", "observed", timedelta(minutes=10)),
                ("deadline:2026-11-16", "source_error", timedelta(minutes=5)),
            ):
                connection.execute(
                    "INSERT INTO source_check(checked_at, source_url, selector, status, records) "
                    "VALUES (?, 'https://example.invalid', ?, ?, 7)",
                    ((now - age).isoformat(), selector, status),
                )
            connection.execute(
                "INSERT INTO source_check(checked_at, source_url, selector, status) "
                "VALUES ('yesterday', 'https://example.invalid', 'deadline:2026-11-17', 'observed')"
            )
        # A failed check a few minutes ago is what a repeated run must ask for again.
        assert observed_recently(connection, "deadline:2026-11-13") is None
        newest = observed_recently(connection, "deadline:2026-11-14")
        assert newest["checked_at"] == (now - timedelta(minutes=10)).isoformat()
        assert newest["status"] == "observed_earlier"
        assert observed_recently(connection, "deadline:2026-11-15") is None
        # A later failure does not undo a capture that succeeded within the hour.
        assert observed_recently(connection, "deadline:2026-11-16") is not None
        assert observed_recently(connection, "deadline:2026-11-17") is None  # unreadable time
        assert observed_recently(connection, "deadline:2026-11-18") is None  # never checked


def test_older_windows_take_turns_and_the_remaining_gaps_are_listed():
    today = date(2026, 12, 10)
    with closing(_store()) as connection:

        def check(day, status="source_error"):
            with connection:
                record_check(
                    connection,
                    url="https://example.invalid",
                    selector=f"deadline:2026-{day}",
                    status=status,
                )

        # A store without any check: every window from two weeks ago up to the
        # day before yesterday is a gap, the oldest first.
        fortnight = [date(2026, 11, 26) + timedelta(days=offset) for offset in range(13)]
        assert unobserved_deadlines(connection, today) == fortnight
        assert fortnight[-1] == date(2026, 12, 8)

        for day in ("12-07", "12-06", "12-02", "11-20", "12-09"):
            check(day)
        for day in ("11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-05", "12-08"):
            check(day, "observed")
        check("12-04", "observed")
        check("12-04")  # a later failure does not make an observed window a gap
        # Yesterday's window and windows older than two weeks are not older gaps.
        # 3 December was never requested, so it comes before the failed ones.
        gaps = [date(2026, 12, day) for day in (3, 7, 6, 2)]
        assert unobserved_deadlines(connection, today) == gaps
        regular = [date(2026, 12, day) for day in (9, 10, 11)]
        assert recent_deadlines(connection, today) == [*regular, *gaps[:2]]
        assert refresh.OLDER_WINDOWS == 2
        # The two that were tried move to the back, so the others get their turn next.
        check("12-03")
        check("12-07")
        assert recent_deadlines(connection, today)[3:] == [date(2026, 12, 6), date(2026, 12, 2)]
        check("12-02", "observed")
        assert unobserved_deadlines(connection, today) == [date(2026, 12, day) for day in (6, 3, 7)]


def test_daily_run_reuses_fresh_windows_and_fails_only_for_a_needed_one(
    tmp_path, monkeypatch, capsys
):
    store = tmp_path / "evidence.sqlite3"
    now = datetime.now(timezone.utc)
    with closing(sqlite3.connect(store)) as connection:
        connection.executescript(SCHEMA)
        with connection:
            for selector, status, age in (
                ("deadline:2026-11-11", "observed", timedelta(minutes=10)),
                ("deadline:2026-11-12", "observed", timedelta(hours=3)),
                ("deadline:2026-11-05", "source_error", timedelta(days=5)),
            ):
                connection.execute(
                    "INSERT INTO source_check(checked_at, source_url, selector, status, records) "
                    "VALUES (?, 'https://example.invalid', ?, ?, 7)",
                    ((now - age).isoformat(), selector, status),
                )
            # Every other older window of the two weeks was observed at some time.
            for offset in range(13):
                day = date(2026, 10, 28) + timedelta(days=offset)
                if day != date(2026, 11, 5):
                    record_check(
                        connection,
                        url="https://example.invalid",
                        selector=f"deadline:{day}",
                        status="observed",
                    )
        assert observed_recently(connection, "deadline:2026-11-11")["records"] == 7
        assert observed_recently(connection, "deadline:2026-11-12") is None
        assert observed_recently(connection, "deadline:2026-11-05") is None
        # A check dated in the future is not trusted.
        earlier = now - timedelta(minutes=30)
        assert observed_recently(connection, "deadline:2026-11-11", now=earlier) is None

    failing, calls = {"deadline:2026-11-05"}, []

    def answer(_connection, _session, *, timeout, deadline=None, tender_number=None):
        selector = refresh.selector_of(deadline=deadline, tender_number=tender_number)
        calls.append(selector)
        if selector in failing:
            return {"selector": selector, "status": "source_error", "retryable": True}
        return {"selector": selector, "status": "observed", "records": 1, "new_versions": 0}

    monkeypatch.setattr(refresh, "capture", answer)
    monkeypatch.setattr(refresh, "RETRY_PAUSE", 0)
    daily = ["refresh", "--store", str(store), "--skip-mirror", "--as-of", "2026-11-11"]
    monkeypatch.setattr(sys, "argv", daily)
    refresh.main()  # the older window failed twice; the run still succeeds
    printed = json.loads(capsys.readouterr().out)
    assert printed["unobserved_older"] == ["2026-11-05"]
    checks = {check["selector"]: check for check in printed["checks"]}
    assert calls == [
        "deadline:2026-11-10",
        "deadline:2026-11-12",
        "deadline:2026-11-05",
        "deadline:2026-11-05",
    ]
    assert checks["deadline:2026-11-11"]["status"] == "observed_earlier"
    assert checks["deadline:2026-11-11"]["attempts"] == 0
    assert checks["deadline:2026-11-05"] == {
        "selector": "deadline:2026-11-05",
        "status": "source_error",
        "attempts": 2,
        "required": False,
    }
    assert [checks[f"deadline:2026-11-{day}"]["required"] for day in (10, 11, 12)] == [True] * 3

    failing.add("deadline:2026-11-12")
    calls.clear()
    with pytest.raises(SystemExit, match="1"):
        refresh.main()
    assert calls.count("deadline:2026-11-12") == 2
    capsys.readouterr()

    # A window asked for by date is always requested, however fresh the stored one is.
    failing.clear()
    calls.clear()
    monkeypatch.setattr(
        sys, "argv", ["refresh", "--store", str(store), "--skip-mirror", "--deadline", "2026-11-11"]
    )
    refresh.main()
    assert calls == ["deadline:2026-11-11"]
    printed = json.loads(capsys.readouterr().out)
    assert printed["checks"][0]["status"] == "observed" and "unobserved_older" not in printed
    monkeypatch.setattr(sys, "argv", [*daily, "--read-timeout", "0"])
    with pytest.raises(SystemExit, match="2"):
        refresh.main()


def test_command_line_passes_the_limits_and_explicit_requests_must_be_observed(
    tmp_path, monkeypatch, capsys
):
    store = tmp_path / "evidence.sqlite3"
    failing, timeouts, seen = set(), [], {}
    real = refresh.capture_targets

    def answer(_connection, _session, *, timeout, deadline=None, tender_number=None):
        selector = refresh.selector_of(deadline=deadline, tender_number=tender_number)
        timeouts.append(timeout)
        if selector in failing:
            return {"selector": selector, "status": "source_error", "retryable": True}
        return {"selector": selector, "status": "observed", "records": 1, "new_versions": 0}

    def targets_spy(connection, session, targets, **limits):
        seen.update(limits, targets=targets)
        return real(connection, session, targets, **limits)

    monkeypatch.setattr(refresh, "capture", answer)
    monkeypatch.setattr(refresh, "capture_targets", targets_spy)
    monkeypatch.setattr(refresh, "RETRY_PAUSE", 0)
    base = ["refresh", "--store", str(store), "--skip-mirror"]

    def run(*options):
        monkeypatch.setattr(sys, "argv", [*base, *options])
        try:
            refresh.main()
            code = 0
        except SystemExit as stop:
            code = stop.code
        capsys.readouterr()
        return code

    dates = ["--deadline", "2026-11-11", "--deadline", "2026-11-12"]
    assert run(*dates, "--read-timeout", "75", "--time-budget", "500") == 0
    assert seen["read_timeout"] == 75 and seen["time_budget"] == 500
    assert set(timeouts) == {(refresh.RELEASE_TIMEOUT[0], 75)}
    assert [needed for _, needed in seen["targets"]] == [True, True]
    # What is asked for by date or by number must be observed, whatever else succeeds.
    failing.add("deadline:2026-11-12")
    assert run(*dates) == 1
    assert seen["read_timeout"] == refresh.RELEASE_TIMEOUT[1]
    assert seen["time_budget"] == refresh.TIME_BUDGET
    failing.add("tender:KS-26-1")
    assert run("--tender-number", "KS-26-1") == 1
    assert seen["targets"] == [({"tender_number": "KS-26-1"}, True)]
    failing.clear()
    assert run("--tender-number", "KS-26-1") == 0
    for option in ("--read-timeout", "--time-budget"):
        assert run("--as-of", "2026-11-11", option, "0") == 2

    # A failed mirror check fails the run even when every window answered.
    monkeypatch.setattr(refresh, "check_mirror", lambda *_: {"status": "source_error"})
    monkeypatch.setattr(sys, "argv", ["refresh", "--store", str(store), "--as-of", "2026-11-11"])
    with pytest.raises(SystemExit, match="1"):
        refresh.main()
    assert json.loads(capsys.readouterr().out)["mirror"] == {"status": "source_error"}
