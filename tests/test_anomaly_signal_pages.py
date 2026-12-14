"""The dashboard shows anomaly signals weighted by complaints, with reasons a reviewer can read."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "streamlit_app"))

SCORES = ROOT / "data/models/anomaly_signals/scores.csv"


def test_weighted_anomaly_view_lists_the_top_five_percent_with_present_reasons() -> None:
    from streamlit.testing.v1 import AppTest

    scores = pd.read_csv(SCORES, keep_default_na=False)
    at = AppTest.from_file(str(ROOT / "streamlit_app/pages/3_Anomalies.py"), default_timeout=240)
    at.run()
    assert not at.exception
    at.selectbox(key="anomaly_review_view").set_value("weighted_anomaly").run()
    assert not at.exception
    listed = {metric.label: metric.value for metric in at.metric}["Tenderë në listë"]
    assert int("".join(listed.split())) == int(scores["flag_top5"].sum())
    assert any(
        expander.label == "Cilat sinjale e ngritën ose e ulën këtë vlerësim?"
        for expander in at.expander
    )
    # The single-bidder blind spot is stated where the reasons are read.
    assert any("ofertues që humb" in block.value for block in at.markdown)
    table = next(frame.value for frame in at.dataframe if "weighted_reasons" in frame.value)
    reasons = [r for cell in table["weighted_reasons"].astype(str) for r in cell.split("; ") if r]
    # A listed reason is always a strong anomaly the tender has, never one it lacks; a tender
    # selected without any strong one says so instead of leaving the cell empty.
    assert reasons and all(
        r.endswith("ndër 10% më të pazakontët e vitit")
        or r.startswith("Plotësohet: ")
        or r == "Vlera ose ofertuesit larg tenderëve të krahasueshëm"
        or r == "Kombinim sinjalesh të vogla"
        for r in reasons
    )
    caption = next(c.value for c in at.caption if "Lista përfshin 5% e parë" in c.value)
    assert "nuk është provë shkeljeje" in caption and "Me një ofertues janë" in caption


def test_validation_page_answers_whether_an_ensemble_beats_one_detector() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "streamlit_app/pages/6_Validation.py"), default_timeout=240)
    at.run()
    assert not at.exception
    assert "A përputhen anomalitë me ankesat?" in [s.value for s in at.subheader]
    table = next(frame.value for frame in at.dataframe if "AP, mesatarja 2022–2024" in frame.value)
    methods = list(table["Metoda"])
    assert "Renditja sipas sinjaleve të lidhura me ankesa" in methods
    assert not any(method.startswith("Gjasa për ankesë") for method in methods)
    assert "Ensembli i katër detektorëve, mesatarja" in methods
    # The plain value ranking is shown, so nobody reads the anomaly score as the best finder.
    assert "Vetëm vlera e parashikuar, pa anomali (pas planit)" in methods
    answer = next(i.value for i in at.info if "nuk e kalon detektorin e veçantë" in i.value)
    assert "intervali 95%: −" in answer or "intervali 95%: -" in answer
    # The verdict names its metric: the ensemble loses on AP but leads in the top 5%.
    assert "Përfundimi varet nga matja" in answer
    note = next(c.value for c in at.caption if "fusha që njihen pas dhënies" in c.value)
    assert "nuk e parashikojnë" in note
