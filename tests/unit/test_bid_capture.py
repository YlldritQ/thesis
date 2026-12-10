from __future__ import annotations

import hashlib
import io
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError

import pytest

from procurement_review import bid_capture as capture


class Reply(io.BytesIO):
    status = 200

    def __init__(self, body, url):
        super().__init__(body)
        self.url = url

    def geturl(self):
        return self.url


def response(body):
    return lambda request, **kwargs: Reply(body, request.full_url)


def observed(body=b'[{"tenderNumber":"x-25-1","id":"1"}]', endpoint="Bid"):
    return capture.fetch("x-25-1", endpoint, opener=response(body))


def test_empty_missing_malformed_and_wrong_tender_are_distinct():
    assert observed(b"[]")["status"] == "observed_empty"
    assert observed(b"[]")["record_count"] == 0
    malformed = observed(b'{"error":"unavailable"}')
    assert malformed["status"] == "source_error" and malformed["record_count"] is None
    assert malformed["body"] == b'{"error":"unavailable"}'
    mismatch = observed(b'[{"tenderNumber":"another"}]')
    assert mismatch["status"] == "source_error"
    assert "different procurement" in mismatch["detail"]
    conflict = observed(b'[{"tenderNumber":"x-25-1","tenderLot":{"tenderNumber":"different"}}]')
    assert conflict["status"] == "source_error"

    def failure(*args, **kwargs):
        raise URLError("timeout")

    missing = capture.fetch("x-25-1", "Bid", opener=failure)
    assert missing["body"] is None and missing["record_count"] is None
    assert missing["status"] == "source_error"


def test_truncated_http_response_is_recorded_without_losing_other_observations():
    class Truncated(Reply):
        def read(self, *args):
            raise IncompleteRead(b"[", 100)

    def fetcher(number, endpoint, **kwargs):
        if endpoint == "Bid":
            return capture.fetch(
                number, endpoint, opener=lambda req, **k: Truncated(b"", req.full_url)
            )
        return observed(b"[]", endpoint)

    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript(capture.SCHEMA)
        result = capture.capture_many(conn, ["x-25-1"], fetcher=fetcher, interval=0)
        # The broken transfer is requested once more; both attempts are kept.
        assert [(row["endpoint"], row["status"]) for row in result] == [
            ("Bid", "source_error"),
            ("Award", "observed_empty"),
            ("Bid", "source_error"),
        ]
        assert result[0]["response_sha256"] is None
        assert conn.execute("SELECT count(*) FROM bid_capture_check").fetchone()[0] == 3


def test_a_request_that_failed_in_transit_is_made_once_more_with_more_time():
    calls = []

    def slow_then_fine(request, *, timeout):
        calls.append(("Bid", timeout))
        if len(calls) == 1:
            raise TimeoutError("The read operation timed out")
        return Reply(b'[{"tenderNumber":"x-25-1","id":"1"}]', request.full_url)

    def server_error(request, *, timeout):
        calls.append(("Award", timeout))
        raise HTTPError(request.full_url, 500, "Internal Server Error", {}, io.BytesIO(b""))

    def fetcher(number, endpoint, *, timeout):
        opener = slow_then_fine if endpoint == "Bid" else server_error
        return capture.fetch(number, endpoint, timeout=timeout, opener=opener)

    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript(capture.SCHEMA)
        checks = capture.capture_many(conn, ["x-25-1"], workers=1, fetcher=fetcher, interval=0)
        assert [(row["endpoint"], row["status"]) for row in checks] == [
            ("Bid", "source_error"),
            ("Award", "source_error"),
            ("Bid", "observed"),
            ("Award", "source_error"),
        ]
        # The second attempt waits twice as long, and there is no third one.
        assert calls == [("Bid", 30), ("Award", 30), ("Bid", 60), ("Award", 60)]
        assert all("transient" not in row for row in checks)
        assert conn.execute("SELECT count(*) FROM bid_capture_check").fetchone()[0] == 4
        assert capture.latest(conn, "x-25-1")["Bid"]["status"] == "observed"
        assert capture.summarize(checks, jobs=2) == {
            "requested": 2,
            "unanswered": 1,
            "access_denied": 0,
            "not_requested": 0,
            "endpoints_without_answer": ["Award"],
        }
        # Twice the first waiting time, but never more than the longest one allowed.
        for first, second in ((20, 40), (45, capture.MAX_TIMEOUT)):
            calls.clear()
            capture.capture_many(
                conn, ["x-25-1"], workers=1, timeout=first, fetcher=fetcher, interval=0
            )
            assert [timeout for _, timeout in calls] == [first, first, second, second]


def test_a_rejected_answer_or_a_refusal_is_not_requested_again():
    calls = []

    def fetcher(number, endpoint, *, timeout):
        calls.append(endpoint)
        if endpoint == "Bid":
            return observed(b'[{"tenderNumber":"another"}]', endpoint)

        def denied(request, **kwargs):
            raise HTTPError(request.full_url, 403, "Forbidden", {}, io.BytesIO(b"Sign in"))

        return capture.fetch(number, endpoint, opener=denied)

    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript(capture.SCHEMA)
        checks = capture.capture_many(conn, ["x-25-1"], workers=1, fetcher=fetcher, interval=0)
        assert calls == ["Bid", "Award"]
        assert [row["status"] for row in checks] == ["source_error", "access_denied"]
    assert capture.fetch("x-25-1", "Bid", opener=response(b"[]"))["transient"] is False
    with pytest.raises(ValueError, match="timeout"):
        capture.fetch("x-25-1", "Bid", timeout=61)


def test_no_request_starts_after_the_time_budget_and_the_worklist_order_is_kept():
    clock = [0.0]

    def fetcher(number, endpoint, *, timeout):
        clock[0] += 40  # every answer takes forty seconds
        return capture.fetch(number, endpoint, opener=response(b"[]"))

    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript(capture.SCHEMA)
        checks = capture.capture_many(
            conn,
            ["c-25-3", "a-25-1", "C-25-3", "b-25-2"],
            workers=1,
            fetcher=fetcher,
            interval=0,
            time_budget=100,
            clock=lambda: clock[0],
        )
        # Requests start at 0, 40 and 80 seconds; the fourth would start at 120.
        assert [(row["tender_number"], row["endpoint"]) for row in checks] == [
            ("c-25-3", "Bid"),
            ("c-25-3", "Award"),
            ("a-25-1", "Bid"),
        ]
        assert conn.execute("SELECT count(*) FROM bid_capture_check").fetchone()[0] == 3
        assert capture.summarize(checks, jobs=6) == {
            "requested": 3,
            "unanswered": 0,
            "access_denied": 0,
            "not_requested": 3,
            "endpoints_without_answer": [],
        }
        # What was not requested is not recorded, so it stays on the worklist.
        assert capture.latest(conn, "b-25-2") == {}
        with pytest.raises(ValueError, match="concurrency"):
            capture.capture_many(conn, ["a-25-1"], time_budget=0)
    # The Airflow task stops the program after 25 minutes; the last request ends before that.
    assert capture.PENDING_BUDGET + capture.MAX_TIMEOUT < 25 * 60


def test_second_attempts_stop_at_the_time_budget_too():
    clock, calls = [0.0], []

    def broken(request, **kwargs):
        raise TimeoutError("The read operation timed out")

    def fetcher(number, endpoint, *, timeout):
        calls.append((number, endpoint, timeout))
        clock[0] += 40  # every request fails after forty seconds
        return capture.fetch(number, endpoint, timeout=timeout, opener=broken)

    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript(capture.SCHEMA)
        checks = capture.capture_many(
            conn,
            ["a-25-1", "b-25-2"],
            workers=1,
            fetcher=fetcher,
            interval=0,
            time_budget=200,
            clock=lambda: clock[0],
        )
        # Four first attempts end at 160 seconds. One second attempt starts then; the next
        # would start at 200 seconds, exactly when the budget is used up, and is not made.
        assert calls == [
            ("a-25-1", "Bid", 30),
            ("a-25-1", "Award", 30),
            ("b-25-2", "Bid", 30),
            ("b-25-2", "Award", 30),
            ("a-25-1", "Bid", 60),
        ]
        assert len(checks) == 5
        assert conn.execute("SELECT count(*) FROM bid_capture_check").fetchone()[0] == 5
        summary = capture.summarize(checks, jobs=4)
        assert summary["requested"] == 4 and summary["unanswered"] == 4
        assert summary["endpoints_without_answer"] == ["Award", "Bid"]


def test_request_starts_are_spaced_and_a_start_past_the_budget_is_not_made():
    clock, starts = [0.0], []

    def fetcher(number, endpoint, *, timeout):
        starts.append(clock[0])  # the answer itself takes no time
        return capture.fetch(number, endpoint, opener=response(b"[]"))

    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript(capture.SCHEMA)
        checks = capture.capture_many(
            conn,
            ["a-25-1", "b-25-2", "c-25-3"],
            workers=1,
            fetcher=fetcher,
            interval=2,
            time_budget=7,
            clock=lambda: clock[0],
            sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds),
        )
        # One start every two seconds. The fifth would start at eight seconds, after the
        # budget of seven, although the clock still shows six when it is planned.
        assert starts == [0, 2, 4, 6] and len(checks) == 4


def test_a_daily_run_fails_for_a_refusal_a_silent_endpoint_or_mostly_missing_answers():
    def summary(**changes):
        return {
            "requested": 10,
            "unanswered": 0,
            "access_denied": 0,
            "not_requested": 0,
            "endpoints_without_answer": [],
        } | changes

    # The daily worklist keeps unanswered requests for the next run.
    assert not capture.run_failed(summary(unanswered=5), strict=False)
    assert capture.run_failed(summary(unanswered=6), strict=False)
    assert capture.run_failed(summary(unanswered=1, access_denied=1), strict=False)
    # An endpoint that answered for no tender at all is an outage, not a slow day.
    silent_bid = capture.summarize(
        [
            {"tender_number": number, "endpoint": endpoint, "status": status}
            for number in ("a-25-1", "b-25-2", "c-25-3")
            for endpoint, status in (("Bid", "source_error"), ("Award", "observed_empty"))
        ],
        jobs=6,
    )
    assert silent_bid["unanswered"] == 3 and silent_bid["endpoints_without_answer"] == ["Bid"]
    assert capture.run_failed(silent_bid, strict=False)
    assert not capture.run_failed(summary(not_requested=40), strict=False)
    assert capture.run_failed(summary(requested=0, not_requested=4), strict=False)
    assert not capture.run_failed(summary(requested=0), strict=False)
    # A request for named tenders needs every answer.
    assert not capture.run_failed(summary(), strict=True)
    assert capture.run_failed(summary(unanswered=1), strict=True)
    assert capture.run_failed(summary(not_requested=1), strict=True)


def test_command_line_applies_the_daily_rule_and_the_strict_rule(tmp_path, monkeypatch, capsys):
    store = tmp_path / "evidence.sqlite3"
    seen = {}

    def one_of_four_unanswered(connection, numbers, **options):
        seen.update(options, numbers=list(numbers))
        return [
            {"tender_number": number, "endpoint": endpoint, "status": status}
            for number, endpoint, status in (
                ("a-25-1", "Bid", "source_error"),
                ("a-25-1", "Award", "observed_empty"),
                ("b-25-2", "Bid", "observed"),
                ("b-25-2", "Award", "observed_empty"),
            )
        ]

    monkeypatch.setattr(capture, "capture_many", one_of_four_unanswered)
    worklist = ["a-25-1", "b-25-2", "c-25-3", "C-25-3"]  # the third is never requested
    monkeypatch.setattr(capture, "pending", lambda *args, **kwargs: worklist)
    monkeypatch.setattr("sys.argv", ["bid_capture", "--store", str(store), "--pending"])
    capture.main()
    printed = json.loads(capsys.readouterr().out)
    assert printed["summary"] == {
        "requested": 4,
        "unanswered": 1,
        "access_denied": 0,
        "not_requested": 2,
        "endpoints_without_answer": [],
    }
    assert seen["time_budget"] == capture.PENDING_BUDGET and seen["timeout"] == capture.TIMEOUT
    assert capture.PENDING_BUDGET == 18 * 60
    monkeypatch.setattr(
        "sys.argv",
        [
            "bid_capture",
            "--store",
            str(store),
            "--pending",
            "--time-budget",
            "100",
            "--timeout",
            "45",
        ],
    )
    capture.main()
    assert seen["time_budget"] == 100 and seen["timeout"] == 45
    capsys.readouterr()
    monkeypatch.setattr(
        "sys.argv", ["bid_capture", "--store", str(store), "--pending", "--time-budget", "0"]
    )
    with pytest.raises(SystemExit, match="2"):
        capture.main()
    capsys.readouterr()

    monkeypatch.setattr(
        "sys.argv",
        [
            "bid_capture",
            "--store",
            str(store),
            "--tender-number",
            "a-25-1",
            "--tender-number",
            "b-25-2",
        ],
    )
    with pytest.raises(SystemExit, match="1"):
        capture.main()
    assert seen["time_budget"] is None and seen["numbers"] == ["a-25-1", "b-25-2"]
    capsys.readouterr()
    monkeypatch.setattr(
        "sys.argv", ["bid_capture", "--store", str(store), "--pending", "--timeout", "90"]
    )
    with pytest.raises(SystemExit, match="2"):
        capture.main()


def test_access_denied_redirect_and_oversize_do_not_become_bid_data(monkeypatch):
    def denied(request, **kwargs):
        raise HTTPError(request.full_url, 403, "Forbidden", {}, io.BytesIO(b"Sign in"))

    result = capture.fetch("x-25-1", "Bid", opener=denied)
    assert result["status"] == "access_denied" and result["body"] == b"Sign in"
    redirect = capture.fetch(
        "x-25-1", "Bid", opener=lambda *a, **k: Reply(b"[]", "https://other.example")
    )
    assert redirect["status"] == "source_error"
    monkeypatch.setattr(capture, "MAX_BYTES", 8)
    assert observed()["body"] is None


def test_versioned_raw_bytes_and_as_of_observation_gate():
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.executescript(capture.SCHEMA)
        original = observed()
        original["observed_at"] = "2026-11-01T12:00:00.000000+00:00"
        capture.record(conn, original)
        repeat = {**original, "observed_at": "2026-11-02T12:00:00.000000+00:00"}
        capture.record(conn, repeat)
        assert conn.execute("SELECT count(*) FROM bid_response").fetchone()[0] == 1
        before = datetime(2026, 11, 1, 11, tzinfo=timezone.utc)
        assert capture.latest(conn, "x-25-1", as_of=before) == {}
        at = before + timedelta(hours=1)
        assert capture.latest(conn, "x-25-1", as_of=at)["Bid"]["records"][0]["id"] == "1"
        failed = {
            **repeat,
            "status": "source_error",
            "detail": "timeout",
            "body": None,
            "response_sha256": None,
            "record_count": None,
            "observed_at": "2026-11-03T12:00:00.000000+00:00",
        }
        capture.record(conn, failed)
        assert (
            capture.latest(conn, "x-25-1", as_of=at + timedelta(days=3))["Bid"]["records"] is None
        )
        conn.execute("UPDATE bid_response SET body = ?", (b"[]",))
        with pytest.raises(ValueError, match="integrity"):
            capture.latest(conn, "x-25-1", as_of=at)


def test_pending_keeps_failed_checks_retryable_and_successes_throttled():
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript(capture.SCHEMA)
        conn.execute("CREATE TABLE release_version(release_json TEXT)")
        conn.execute(
            "INSERT INTO release_version VALUES (?)",
            (json.dumps({"ocid": "ocds-uhzcmx-x-25-1", "tender": {"id": "x-25-1"}}),),
        )
        now = datetime.now(timezone.utc)
        assert capture.pending(conn, now=now, limit=1, refresh_hours=24) == ["x-25-1"]
        for endpoint in capture.ENDPOINTS:
            row = observed(b"[]", endpoint)
            row["observed_at"] = capture.utc_text(now)
            capture.record(conn, row)
        assert capture.pending(conn, now=now, limit=1, refresh_hours=24) == []
        row.update(status="source_error", observed_at=capture.utc_text(now + timedelta(seconds=1)))
        capture.record(conn, row)
        assert capture.pending(conn, now=now + timedelta(seconds=2), limit=1, refresh_hours=24) == [
            "x-25-1"
        ]


def test_concurrent_capture_records_each_endpoint_and_rejects_tampered_bytes():
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript(capture.SCHEMA)
        checks = capture.capture_many(
            conn,
            ["X-25-1", "x-25-1"],
            interval=0,
            fetcher=lambda n, e, **k: observed(b"[]", e),
        )
        assert len(checks) == 2
        assert {r["endpoint"] for r in checks} == set(capture.ENDPOINTS)
        row = observed()
        row["response_sha256"] = hashlib.sha256(b"tampered").hexdigest()
        with pytest.raises(ValueError, match="does not match"):
            capture.record(conn, row)
    with pytest.raises(ValueError, match="timezone"):
        capture.utc_text(datetime(2026, 1, 1))


def test_case_packet_preserves_bytes_without_inventing_eligibility(tmp_path):
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript(capture.SCHEMA)
        source = observed()
        capture.record(conn, source)
        out = tmp_path / "packet"
        metadata = capture.export_cases(conn, ["x-25-1"], out)
        payload = json.loads((out / "cases.json").read_text())
        case = payload["cases"][0]
        assert case["reviewed_facts"] is None
        assert case["assessment_status"] == "source_review_required"
        assert "Award" not in case["observations"]
        archived = out / case["observations"]["Bid"]["captured_file"]
        assert archived.read_bytes() == source["body"]
        assert hashlib.sha256(archived.read_bytes()).hexdigest() == source["response_sha256"]
        assert hashlib.sha256((out / "cases.json").read_bytes()).hexdigest() == metadata["sha256"]
        with pytest.raises(FileExistsError):
            capture.export_cases(conn, ["x-25-1"], out)
