"""Both tender views show the actual red flags alongside every model that selected it."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PAGES = Path(__file__).resolve().parents[1] / "streamlit_app" / "pages"
GUIDED = "0_Gjej_anomali.py"
DETAIL = "3_Anomalies.py"
MINISTRY = "203-25-8175-5-1-1"
SCHOOL = "635-21-983-5-2-1"
MEDICAL = "206-23-4215-1-1-1"


def _visible(block):
    """AppTest also returns content behind closed expanders. Ignore it here."""
    hidden = {id(node) for exp in block.expander if not exp.proto.expanded for node in exp}
    return [node for node in block if id(node) not in hidden]


def _key(block):
    # Streamlit exposes st.container keys at the end of the generated block id.
    return getattr(block.proto, "id", "").rsplit("-", 1)[-1]


def _text(block):
    kinds = {"markdown", "caption", "info", "warning", "success", "text", "subheader"}
    visible = " ".join(node.value for node in _visible(block) if node.type in kinds)
    return " ".join(visible.replace("*", "").split())


def _check_tender(app, code, expected):
    ocid = f"ocds-uhzcmx-{code}"
    assert not app.exception
    assert any(ocid in c.value for c in app.caption)
    results = [node for node in _visible(app.main) if _key(node) == "signal_results"]
    assert len(results) == 1, code
    result = results[0]
    shown = _text(result)
    assert f"Sinjalet e këtij tenderi ({len(expected)})" in shown
    blocks = {_key(node): node for node in _visible(result)}
    reasons = {k.removeprefix("reason_") for k in blocks if k.startswith("reason_")}
    assert reasons == expected, code
    votes = _text(blocks["vote_summary"])
    if "likely_complaint" in expected:
        assert "CatBoost" in shown
    if code == MINISTRY:
        # A missing decision is a separate data check, not a tenth published red flag.
        assert "pa vendim" in shown.lower() or "mungon vendimi" in shown.lower()
        assert "14 ofertues" in votes and "2 ofertues" in votes
        assert "3 nga 4" in votes and "Asnjë" in votes
    elif code == SCHOOL:
        rule = _text(blocks["reason_late_award"])
        assert "245" in rule and "119" in rule
        assert "14 ofertues" in votes and "5 ofertues" in votes
        assert "3 nga 4" in votes
    else:
        assert "200,0 mijë €" in _text(blocks["reason_expensive_bid_won"])
        assert "15 444" in _text(blocks["reason_identical_bids"])
        assert "%" in _text(blocks["reason_buyer_concentration"])
        assert "4 nga 4" in votes


@pytest.mark.parametrize("page", [GUIDED, DETAIL])
def test_tender_reasons_remain_visible_together_when_selection_changes(page):
    app = AppTest.from_file(str(PAGES / page), default_timeout=240)
    cases = {
        MINISTRY: {"likely_complaint", "unusual_for_models"},
        SCHOOL: {"late_award", "unusual_for_models"},
        MEDICAL: {
            "expensive_bid_won",
            "identical_bids",
            "buyer_concentration",
            "likely_complaint",
            "unusual_for_models",
        },
    }
    for code, expected in cases.items():
        if page == GUIDED:
            if code == MINISTRY:
                app.session_state["demo_query"] = code
            else:
                app.text_input(key="demo_query").input(code)
        else:
            app.session_state["review_ocid"] = f"ocds-uhzcmx-{code}"
            app.session_state["anomaly_review_view"] = "agreement"
        app.run()
        _check_tender(app, code, expected)


def test_direct_link_shows_the_case_first_and_can_be_cleared():
    app = AppTest.from_file(str(PAGES / GUIDED), default_timeout=180)
    app.query_params["tender"] = SCHOOL
    app.run()
    _check_tender(app, SCHOOL, {"late_award", "unusual_for_models"})
    assert "Poqestë" in app.header[0].value
    assert app.text_input(key="demo_query").value == SCHOOL
    next(b for b in app.button if b.label == "Pastro filtrat dhe kërkimin").click().run()
    assert not app.exception
    assert app.text_input(key="demo_query").value == ""
    assert "tender" not in app.query_params
    assert len(app.dataframe[0].value) > 1
