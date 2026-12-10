"""The dashboard shows the complaint model with false positives counted as errors."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "streamlit_app"))

REPORT = ROOT / "data/models/review_registration_v2_operating_points.json"
ANOMALIES = str(ROOT / "streamlit_app/pages/3_Anomalies.py")
OUTCOME_COLUMNS = (
    "Me ankesë (TP)",
    "Pa ankesë (FP)",
    "Jashtë, me ankesë (FN)",
    "Jashtë, pa ankesë (TN)",
)


def _number(text: str) -> int:
    return int("".join(text.split()))


def _listed(at) -> int:
    return _number({metric.label: metric.value for metric in at.metric}["Tenderë në listë"])


def test_complaint_view_defaults_to_the_cutoff_with_fewest_errors() -> None:
    from streamlit.testing.v1 import AppTest

    report = json.loads(REPORT.read_text())
    lengths = report["selected_per_year_all_scored"]
    at = AppTest.from_file(ANOMALIES, default_timeout=240)
    # A value left over from an older session must fall back to the default, not crash.
    at.session_state["anomaly_registration_point"] = "recall99"
    at.run()
    assert not at.exception
    at.selectbox(key="anomaly_review_view").set_value("complaint_model").run()
    assert not at.exception
    assert at.selectbox(key="anomaly_registration_point").value == "fewest_errors"
    assert _listed(at) == lengths["fewest_errors"]["all_years"]
    # The measured result names both kinds of error next to the baseline of selecting nothing.
    caption = next(c.value for c in at.caption if "Në vitin 2025 ky prag" in c.value)
    assert "63 pa ankesë" in caption and "624 tenderë me ankesë mbetën jashtë" in caption
    assert "92,4%" in caption and "pa asnjë përzgjedhje: 92,0%" in caption

    # The broad coverage preset stays available and shows its false positives as plainly.
    at.selectbox(key="anomaly_registration_point").set_value("recall95").run()
    assert not at.exception
    assert _listed(at) == lengths["recall95"]["all_years"]
    caption = next(c.value for c in at.caption if "Në vitin 2025 ky prag" in c.value)
    assert "3\u00a0441 pa ankesë" in caption and "61,6%" in caption


def test_complaint_view_keeps_the_coverage_presets_without_measured_cutoffs() -> None:
    """A missing or stale report must not apply cut-offs to scores they were not measured on."""
    from streamlit.testing.v1 import AppTest

    report = json.loads(REPORT.read_text())
    with patch("procurement_review.operating_points.load_operating_points", return_value={}):
        at = AppTest.from_file(ANOMALIES, default_timeout=240)
        at.run()
        assert not at.exception
        at.selectbox(key="anomaly_review_view").set_value("complaint_model").run()
    assert not at.exception
    point = at.selectbox(key="anomaly_registration_point")
    assert point.value == "recall95" and len(point.options) == 3
    assert _listed(at) == report["selected_per_year_all_scored"]["recall95"]["all_years"]
    assert not any("Në vitin 2025 ky prag" in c.value for c in at.caption)


def test_validation_page_reports_all_four_outcomes_for_every_cutoff() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "streamlit_app/pages/6_Validation.py"), default_timeout=240)
    at.run()
    assert not at.exception
    assert at.subheader[0].value == "Sa tenderë klasifikohen saktë?"
    table = next(
        frame.value
        for frame in at.dataframe
        if "Gabime (FP + FN)" in frame.value and "Viti i caktimit" not in frame.value
    )
    assert list(table["Pragu i përzgjedhjes"])[:2] == [
        "Asnjë tender i përzgjedhur",
        "Saktësia më e lartë (më pak gabime)",
    ]
    assert {*OUTCOME_COLUMNS, "Saktësia (%)"} <= set(table.columns)
    for _, row in table.iterrows():
        outcomes = [_number(row[column]) for column in OUTCOME_COLUMNS]
        assert sum(outcomes) == 9049
        assert _number(row["Gabime (FP + FN)"]) == outcomes[1] + outcomes[2]
    errors = [_number(value) for value in table["Gabime (FP + FN)"]]
    # The default cut-off makes the fewest wrong calls; the broadest preset makes the most.
    assert errors[1] == min(errors) < errors[0] and errors[-1] == max(errors)
    # 2025 is not a new test for the added cut-offs, and a missing complaint is not a finding.
    note = next(c.value for c in at.caption if "nuk është provë e re" in c.value)
    assert "nuk provon se tenderi ishte i rregullt" in note
    # The small 2026 group is shown with its accuracy, where the list does not help.
    later = next(c.value for c in at.caption if "Në grupin e vitit 2026" in c.value)
    assert "96,3% kundrejt 96,5% pa asnjë përzgjedhje" in later
