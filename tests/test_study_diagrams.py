"""Check the study's comparison chart against the frozen 2025 cohort."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

from procurement_review.review_detection import hits_within

ROOT = Path(__file__).resolve().parents[1]
SVG = "{http://www.w3.org/2000/svg}"


def test_comparison_chart_matches_frozen_2025_rankings():
    data = ROOT / "data/external/review_evaluation"

    def read(path: str) -> pd.DataFrame:
        return pd.read_csv(data / path, float_precision="round_trip").set_index(
            "ocid", verify_integrity=True
        )

    labels = read("registration/labels.csv")
    cohort = labels.year.eq(2025) & labels.coverage_status.eq("covered")
    truth = labels.loc[cohort, "label_any_review"].astype(int)
    old = read("registration/operational-baselines.csv").loc[truth.index]
    v1 = read("registration/heldout-scores.csv").loc[truth.index]
    v2 = read("registration_v2/confirmation-scores.csv").loc[truth.index]
    size = int(old.ensemble_score.ge(0.5).sum())
    assert (len(truth), truth.sum(), size) == (9049, 723, 3009)

    chart = ET.parse(ROOT / "docs/diagrams/krahasimi.svg").getroot()
    text = " ".join("".join(node.itertext()) for node in chart.iter(f"{SVG}text"))
    assert "3 009" in " ".join(text.split())
    rankings = {
        "initial": old.ensemble_score,
        "value": v1.estimated_value,
        "v1": v1.candidate,
        "v2": v2.score,
    }
    for name, scores in rankings.items():
        hits = hits_within(truth, scores, size)
        recall = f"{hits / truth.sum():.1%}".replace(".", ",")
        row = chart.find(f".//{SVG}g[@id='{name}']")
        assert row is not None, name
        shown = {"".join(node.itertext()).strip() for node in row.iter(f"{SVG}text")}
        assert {str(hits), recall} <= shown, name
