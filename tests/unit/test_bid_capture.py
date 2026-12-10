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
        assert [row["status"] for row in result] == ["source_error", "observed_empty"]
        assert result[0]["response_sha256"] is None
        assert conn.execute("SELECT count(*) FROM bid_capture_check").fetchone()[0] == 2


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
