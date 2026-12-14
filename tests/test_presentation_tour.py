"""Rehearse the actual tender selection, leaving normal dashboard views untouched."""

from __future__ import annotations

import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "streamlit_app"
STEPS = json.loads((APP / "tour/steps.json").read_text(encoding="utf-8"))


def _run(page, step, parameter="walkthrough"):
    app = AppTest.from_file(str(APP / "pages" / page), default_timeout=180)
    app.query_params[parameter] = step
    app.run()
    assert not app.exception
    return app


def test_tour_selects_one_real_tender_per_example():
    for step, ocid, flags in [
        ("liceu", "616-25-4150-5-1-1", 0),
        ("brezovica", "210-25-8078-1-2-1", 1),
    ]:
        app = _run("0_Gjej_anomali.py", step)
        assert len(app.get("component_instance")) == 1
        assert any(ocid in part.value for part in app.caption)
        table = app.dataframe[0].value
        assert len(table) == 1 and int(table.iloc[0]["Flamuj të kuq"]) == flags
        assert any("Ankesa të regjistruara në OSHP: **1**" in part.value for part in app.markdown)
        shown = " ".join(" ".join(part.value.split()) for part in app.markdown)
        if step == "brezovica":
            assert "16 500 €" in shown and "16 496,40 €" in shown
            assert "3,60 € nën vlerën e parashikuar" in shown
        else:
            assert "0,67" in shown and "0,53" in shown
            assert "score" in shown and "threshold" in shown


def test_lab_example_has_three_votes_without_a_red_flag_or_complaint():
    app = _run("0_Gjej_anomali.py", "laboratori")
    assert any("70433702-25-1642-1-2-1" in part.value for part in app.caption)
    table = app.dataframe[0].value
    assert len(table) == 1 and int(table.iloc[0]["Flamuj të kuq"]) == 0
    shown = " ".join(" ".join(part.value.split()) for part in app.markdown)
    assert "3 nga 4 modele" in shown and "43 000" in shown and "25 ofertues" in shown
    assert "Ankesa të regjistruara në OSHP: **0**" in shown


def test_speaker_cues_and_frozen_results_are_kept_separate():
    by_id = {s["id"]: s for s in STEPS}
    assert all(s["cue"].strip() and s["chapter"].strip() for s in STEPS)
    assert STEPS[0]["id"] == "fillimi" and STEPS[-1]["id"] == "diskutimi"
    groups = [s for i, s in enumerate(STEPS) if not i or s["chapter"] != STEPS[i - 1]["chapter"]]
    assert len(groups) == len({s["chapter"] for s in STEPS})
    assert groups[1]["id"] == "flamujt"
    base = APP.parent / "data/external/review_evaluation/anomaly_signals/results"
    year = json.loads((base / "results.json").read_text())["per_year"]["2025"]
    notes = by_id["kater"]["say"]
    for name in ("best_previous", "mean4", "vote4"):
        assert str(year[name]["flagged_tenders"]) in notes
        assert str(year[name]["true_positive"]) in notes
    assert "3 009" in by_id["krahasimi"]["say"]
    assert "453" in by_id["dallimi"]["say"]


def test_existing_presentation_links_still_work():
    app = _run("5_Methodology.py", "arkitektura", parameter="prova")
    assert len(app.get("component_instance")) == 1


def test_walkthrough_and_dashboard_agree_on_counts():
    app = _run("6_Validation.py", "ngarkesa")
    notes = next(step["say"] for step in STEPS if step["id"] == "ngarkesa").replace("\u00a0", " ")
    shown = " ".join(" ".join(part.value.split()) for part in [*app.markdown, *app.caption])
    for number in ("162", "99", "4 130", "689", "34"):
        assert number in shown and number in notes
    assert "99 nga 723" in shown and "689 nga 723" in shown


def test_model_step_selects_brezovica_despite_the_broadest_threshold():
    app = _run("3_Anomalies.py", "shap")
    assert app.selectbox(key="anomaly_registration_point").value == "recall95"
    assert "210-25-8078-1-2-1" in app.text_input(key="anomaly_manual_ocid").value
    assert any(m.value == "Jashtë pragut" for m in app.metric)
    assert any(m.value == "0,021" for m in app.metric)


def test_no_guide_for_unrecognized_or_mismatched_links():
    for key in ("", "unknown", "liceu"):
        app = _run("5_Methodology.py", key)
        assert not app.get("component_instance")
        assert not any("priced_open_awards" in code.value for code in app.code)


def test_tour_shows_all_diagrams_and_both_real_code_samples():
    app = _run("5_Methodology.py", "arkitektura")
    assert len({step["id"] for step in STEPS}) == len(STEPS)
    assert all(s["seconds"] > 0 and s["say"] for s in STEPS)
    assert 600 <= sum(s["seconds"] for s in STEPS) <= 900
    assert {s["tab"] for s in STEPS if "tab" in s} <= {tab.label for tab in app.tabs}
    assert any("priced_open_awards" in code.value for code in app.code)
    assert any("assert_series_equal" in code.value for code in app.code)
