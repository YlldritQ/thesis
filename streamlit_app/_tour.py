"""Opt-in rehearsal of the study on the actual pages, in a separate browser session."""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

ASSETS = Path(__file__).parent / "tour"
ROUTES = {
    "ballina": "",
    "lista": "Gjej_anomali",
    "laboratori": "Gjej_anomali",
    "istog": "Gjej_anomali",
    "liceu": "Gjej_anomali",
    "brezovica": "Gjej_anomali",
    "modeli": "Anomalies",
    "diagramet": "Methodology",
    "matja": "Validation",
}
PAGES = {
    "": "Home.py",
    "Gjej_anomali": "pages/0_Gjej_anomali.py",
    "Anomalies": "pages/3_Anomalies.py",
    "Methodology": "pages/5_Methodology.py",
    "Validation": "pages/6_Validation.py",
}
SEARCHES = {
    "lista": "",
    "laboratori": "Renovimi i zyreve të laboratorit",
    "istog": "Internet neper shkolla te komunes se Istogut",
    "liceu": "Liceut Artistik",
    "brezovica": "Transformatorit për furnizim",
}
TRANSFORMER = "ocds-uhzcmx-210-25-8078-1-2-1"


def start_tour(route: str) -> bool:
    """Seed the selected demo before its widgets are created. Ignore other links."""
    # Streamlit clears query parameters on a native page change.
    pending = st.session_state.pop("_tour_destination", None)
    if pending is not None:
        st.query_params.from_dict(pending)
    step_id = st.query_params.get("walkthrough") or st.query_params.get("prova")
    if not step_id:
        return False
    steps = json.loads((ASSETS / "steps.json").read_text(encoding="utf-8"))
    step = next((s for s in steps if s["id"] == step_id), None)
    if not step or ROUTES[step["view"]] != route:
        return False

    view = step["view"]
    if view in SEARCHES:
        st.session_state.update(
            demo_signal="all",
            demo_query=SEARCHES[view],
            demo_year="Të gjitha vitet",
            demo_value=0,
        )
    elif view == "modeli":
        st.session_state.update(
            review_ocid=TRANSFORMER,
            anomaly_review_view="complaint_model",
            anomaly_registration_point="recall95",
        )

    player = components.declare_component("prova", path=str(ASSETS / "player"))
    st.markdown(
        "<style>" + (ASSETS / "focus.css").read_text(encoding="utf-8") + "</style>",
        unsafe_allow_html=True,
    )
    nonce = st.session_state.get("_tour_nonce", 0)
    with st.container(key="prova_panel"):
        action = player(
            steps=steps,
            start=steps.index(step),
            play=st.query_params.get("auto") == "1",
            nonce=nonce,
            key=f"prova_{nonce}",
        )
    if not isinstance(action, dict):
        return True

    # Only the predefined destinations are valid. Widget selections and navigation
    # stay with Streamlit, just as when following a tender from the normal list.
    target = action.get("step")
    destination = next((s for s in steps if s["id"] == target), None)
    if target == "exit":
        st.query_params.clear()
        st.rerun()
    if destination:
        st.session_state["_tour_nonce"] = nonce + 1
        params = {"walkthrough": target}
        if action.get("auto") is True:
            params["auto"] = "1"
        st.session_state["_tour_destination"] = params
        new_route = ROUTES[destination["view"]]
        if route != new_route:
            st.switch_page(PAGES[new_route])
        else:
            st.rerun()
    return True
