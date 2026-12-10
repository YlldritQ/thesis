"""The dashboard lists open tenders with one bidder awarded at the estimate, with their notices."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "streamlit_app"))

ARTIFACT = ROOT / "data/models/competition_review"


def test_no_competition_view_lists_cases_with_facts_and_official_notices() -> None:
    from streamlit.testing.v1 import AppTest

    cases = pd.read_csv(ARTIFACT / "cases.csv")
    summary = json.loads((ARTIFACT / "manifest.json").read_text())["summary"]
    at = AppTest.from_file(str(ROOT / "streamlit_app/pages/3_Anomalies.py"), default_timeout=300)
    at.run()
    assert not at.exception
    # The page opens on this list; no click is needed to reach it.
    assert at.selectbox(key="anomaly_review_view").value == "no_competition"

    # The default shows tenders of EUR 100,000 or more; every case in the file is on the list.
    assert at.selectbox(key="anomaly_no_competition_value").value == 100_000
    listed = {metric.label: metric.value for metric in at.metric}["Tenderë në listë"]
    assert int("".join(listed.split())) == int(cases["estimated_value_eur"].ge(100_000).sum())
    table = next(frame.value for frame in at.dataframe if "nc_notice_url" in frame.value)
    assert table["nc_notice_url"].str.startswith("https://e-prokurimi.rks-gov.net/").all()
    assert table["nc_price_percent"].between(98, 102).all()
    # Model and rule scores say nothing about this list and stay out of its table.
    assert not [column for column in table.columns if column.endswith("_score")]

    # The evidence beside the list: price falls as the number of bidders grows.
    evidence = next(frame.value for frame in at.dataframe if "Tenderë (punë)" in frame.value)
    assert list(evidence["Ofertues"]) == [
        row["bidders"] for row in summary["price_by_bidders_works"]
    ]
    # The list states facts and says plainly that it proves no violation.
    caption = next(c.value for c in at.caption if "Lista përfshin procedurat e hapura" in c.value)
    assert "nuk provon shkelje" in caption and "nuk tregon çmim të tepruar" in caption
    # The list is new and unvalidated, and the page says so.
    assert "nuk është vlerësuar ende me rezultate" in caption
    # The selected tender shows its facts and the link to the official notice.
    assert any("Një ofertues dhe çmim afër vlerës së parashikuar" in b.value for b in at.markdown)
    assert any("Njoftimi zyrtar i tenderit" in b.value for b in at.markdown)

    at.selectbox(key="anomaly_no_competition_value").set_value(1_000_000).run()
    assert not at.exception
    listed = {metric.label: metric.value for metric in at.metric}["Tenderë në listë"]
    assert int("".join(listed.split())) == int(cases["estimated_value_eur"].ge(1_000_000).sum())


def test_signals_page_works_without_the_case_list() -> None:
    """A missing or stale case list removes only this view; every other view stays."""
    from streamlit.testing.v1 import AppTest

    with patch(
        "procurement_review.competition.load_competition_cases",
        return_value=({}, pd.DataFrame()),
    ):
        at = AppTest.from_file(
            str(ROOT / "streamlit_app/pages/3_Anomalies.py"), default_timeout=300
        )
        at.run()
    assert not at.exception
    views = at.selectbox(key="anomaly_review_view").options
    assert "Një ofertues dhe çmim afër vlerës së parashikuar" not in views and len(views) >= 9
    # Without the list the page opens on the complaint model, as before.
    assert at.selectbox(key="anomaly_review_view").value == "complaint_model"
