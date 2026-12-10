"""Daily Airflow ingestion and review pipeline for the two procurement sources."""

from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from airflow.sdk import DAG, Param, get_current_context, task
except ModuleNotFoundError as exc:  # The thesis environment does not require Airflow.
    if exc.name != "airflow":
        raise
    DAG = None
else:
    import pendulum


def _run_module(module: str, *args: str, mirror: bool = False, read_json: bool = False) -> dict:
    project = Path(os.environ.get("THESIS_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
    python = os.environ.get("THESIS_PYTHON", str(project / ".venv" / "bin" / "python"))
    state = Path(os.environ.get("THESIS_REVIEW_DIR", Path.home() / ".thesis-review"))
    mirror_data = state / "ocp-mirror"
    env = {**os.environ, "THESIS_LOG_FORMAT": "json"}
    if mirror:
        if mirror_data.resolve() == Path(env.get("THESIS_DATA_DIR", project / "data")).resolve():
            raise ValueError("The live mirror directory must differ from the thesis dataset")
        env["THESIS_DATA_DIR"] = str(mirror_data)
    if module in {"procurement_review.refresh", "procurement_review.bid_capture"}:
        args = ("--store", str(state / "krpp-evidence.sqlite3"), *args)
        if module == "procurement_review.refresh" and "--skip-mirror" not in args:
            args += ("--mirror-data", str(mirror_data))
        if module == "procurement_review.bid_capture":
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            args += ("--export-dir", str(state / "bid-cases" / stamp))
    result = subprocess.run(
        [python, "-m", module, *args],
        cwd=project,
        env=env,
        stdout=subprocess.PIPE if read_json else None,
        text=True,
        check=False,
        # Leave Airflow time to terminate the task cleanly if a child hangs.
        timeout=timedelta(minutes=25).total_seconds(),
    )
    if read_json:
        print(result.stdout, end="")
    result.check_returncode()
    return json.loads(result.stdout) if read_json else {}


if DAG is not None:
    with DAG(
        dag_id="kosovo_procurement_pipeline",
        description="Capture KRPP releases and build review data when the OCP mirror changes",
        start_date=pendulum.datetime(2026, 1, 1, tz="Europe/Berlin"),
        schedule="30 7 * * *",
        catchup=False,
        max_active_runs=1,
        default_args={
            "owner": "data-engineering",
            "retries": 1,
            "retry_delay": timedelta(minutes=5),
            "execution_timeout": timedelta(minutes=30),
        },
        params={
            "tender_number": Param(
                None,
                type=["null", "string"],
                minLength=1,
                description="Optional exact KRPP tender number for a manual recheck",
            )
        },
        tags=["ocds", "kosovo", "review"],
    ) as dag:

        @task
        def capture_krpp_releases() -> dict:
            context = get_current_context()
            tender_number = context["params"]["tender_number"]
            if tender_number is not None:
                selector = ("--tender-number", tender_number)
            else:
                anchor = context.get("data_interval_end") or context["dag_run"].run_after
                selector = (
                    "--as-of",
                    pendulum.instance(anchor).in_timezone("Europe/Berlin").to_date_string(),
                )
            return _run_module(
                "procurement_review.refresh", "--skip-mirror", *selector, read_json=True
            )

        @task(trigger_rule="all_done")
        def capture_bid_records() -> dict:
            # Bids and decisions can appear after the original tender deadline.
            # Revisit stored tenders even if today's release endpoint failed.
            context = get_current_context()
            number = context["params"]["tender_number"]
            selector = ("--tender-number", number) if number else ("--pending", "--limit", "50")
            return _run_module("procurement_review.bid_capture", *selector, read_json=True)

        @task(trigger_rule="none_failed_min_one_success")
        def complete_source_capture() -> None:
            # A successful all_done bid task must not mask a failed release task
            # when Airflow determines the DAG result from terminal task states.
            pass

        @task.branch
        def check_ocp_mirror() -> str | None:
            result = _run_module(
                "procurement_review.refresh", "--mirror-check-only", read_json=True
            )
            mirror = result["mirror"]
            if mirror["status"] == "verify_download":
                return "build_bronze"
            if mirror["review_priorities_stale"]:
                return "publish_review_priorities"
            return None

        @task
        def build_bronze() -> None:
            _run_module("thesis", "pipeline", "run", "--only", "bronze", mirror=True)

        @task
        def build_silver() -> None:
            _run_module("thesis", "pipeline", "run", "--only", "silver", mirror=True)

        @task
        def build_gold() -> None:
            _run_module("thesis", "pipeline", "run", "--only", "gold", mirror=True)

        @task(trigger_rule="none_failed_min_one_success")
        def publish_review_priorities() -> dict:
            return _run_module(
                "procurement_review.refresh", "--publish-mirror", mirror=True, read_json=True
            )

        releases = capture_krpp_releases()
        bids = capture_bid_records()
        captured = complete_source_capture()
        releases >> bids >> captured
        releases >> captured
        mirror_check = check_ocp_mirror()
        publish = publish_review_priorities()
        mirror_check >> build_bronze() >> build_silver() >> build_gold() >> publish
        mirror_check >> publish
