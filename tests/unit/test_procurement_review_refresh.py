from __future__ import annotations

import json
import sqlite3
import sys
from contextlib import closing
from datetime import date

import pytest
import requests

from procurement_review import ReviewPolicy, refresh
from procurement_review.refresh import SCHEMA, capture, parse_packages, recent_deadlines, rescreen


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
