"""Municipal administrations as buyers and their comparison table."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from procurement_review.municipalities import (
    MUNICIPALITIES,
    MUNICIPALITY_NAMES,
    assign_municipalities,
    load_boundaries,
    load_population,
    load_registered_complaints,
    municipality_of,
    municipality_summary,
    wilson_interval,
)
from thesis.lineage import file_sha256

ROOT = Path(__file__).resolve().parents[2]
POPULATION = ROOT / "data/external/municipalities"
LABELS = ROOT / "data/external/review_evaluation/registration/labels.csv"


def test_only_the_municipal_administration_is_attributed_to_a_municipality():
    assert len(MUNICIPALITY_NAMES) == len({name for name, _ in MUNICIPALITIES}) == 38
    assert municipality_of("KUVENDI KOMUNAL I PRIZRENIT") == "Prizren"
    assert municipality_of("Komuna e Pejës") == "Pejë"
    assert municipality_of("K.K. SKENDERAJ") == "Skenderaj"
    assert municipality_of("SKUPSTINA OPSTINA GRACANICA") == "Graçanicë"
    assert municipality_of("KUVENDI KOMUNAL MITROVICË") == "Mitrovicë"
    assert municipality_of("OPŠTINA SEVERNA MITROVICA") == "Mitrovicë e Veriut"
    assert municipality_of("KUVENDI KOMUNAL VITI") == "Viti"
    for other in (
        "SPITALI I PËRGJITHSHËM GJAKOVË",
        "UNIVERSITETI I PRISHTINËS",
        "KUVENDI I KOSOVËS",
        "MINISTRIA PËR KOMUNITET DHE KTHIM",
        "JAVNO KOMUNALNO PRODUZECE EKOLOGIJA D.D.",
        "K.R.U. MITROVICA SH.A.",
        "KOMUNA E PANJOHUR",
        "",
        None,
        float("nan"),
    ):
        assert municipality_of(other) is None


def test_all_38_municipalities_buy_under_exactly_one_identifier_in_the_published_data():
    gold = pd.read_parquet(
        ROOT / "data/gold/tender_summary.parquet",
        columns=["procuring_entity_id", "procuring_entity_name"],
    )
    gold["municipality"] = assign_municipalities(gold["procuring_entity_name"])
    municipal = gold.dropna(subset=["municipality"])
    assert set(municipal.municipality) == set(MUNICIPALITY_NAMES)
    assert municipal.groupby("municipality").procuring_entity_id.nunique().eq(1).all()
    assert municipal.groupby("procuring_entity_id").municipality.nunique().eq(1).all()
    assert 0.35 < len(municipal) / len(gold) < 0.45


def test_wilson_interval_brackets_the_share_and_is_missing_without_observations():
    low, high = wilson_interval([0, 5, 50, 0], [10, 10, 100, 0])
    assert low[0] == 0 and 0.25 < high[0] < 0.31
    assert 0.23 < low[1] < 0.5 < high[1] < 0.77
    assert np.isclose(low[2], 0.4038, atol=1e-3) and np.isclose(high[2], 0.5962, atol=1e-3)
    assert np.isnan(low[3]) and np.isnan(high[3])


def test_summary_keeps_all_municipalities_and_never_counts_unknowns_as_negatives():
    tenders = pd.DataFrame(
        {
            "municipality": ["Prizren", "Prizren", "Prizren", "Pejë", None],
            "estimated_value_eur": [100.0, 300.0, np.nan, 50.0, 999.0],
            "procedure_subtype": ["standard_open", "standard_open", "price_quotation"]
            + ["standard_open"] * 2,
            "bidder_data_observed": [True, True, True, False, True],
            "num_bidders": [1, 3, 1, 1, 1],
            "registered_complaint": [1.0, 0.0, np.nan, np.nan, 1.0],
            "model_selected": [True, False, None, True, True],
        }
    )
    out = municipality_summary(tenders, pd.Series({"Prizren": 1000, "Pejë": 500}))
    assert list(out.index) == list(MUNICIPALITY_NAMES) and out.tenders.sum() == 4
    prizren = out.loc["Prizren"]
    assert (
        prizren.tenders == 3
        and prizren.estimated_value_eur == 400
        and prizren.median_value_eur == 200
    )
    # A price quotation and an unpublished bidder count are outside the single-bidder base.
    assert prizren.open_with_bidder_data == 2 and prizren.open_single_bidder_share == 0.5
    assert prizren.covered_tenders == 2 and prizren.complaint_share == 0.5
    assert prizren.scored_tenders == 2 and prizren.model_selected_share == 0.5
    assert (
        prizren.tenders_per_1000_residents == 3 and prizren.estimated_value_per_resident_eur == 0.4
    )
    peja = out.loc["Pejë"]
    assert peja.open_with_bidder_data == 0 and np.isnan(peja.open_single_bidder_share)
    assert peja.covered_tenders == 0 and np.isnan(peja.complaint_share)
    empty = out.loc["Zveçan"]
    assert empty.tenders == 0 and np.isnan(empty.estimated_value_eur) and np.isnan(empty.population)


def test_population_is_the_official_census_table_and_is_withheld_when_altered(tmp_path):
    population = load_population(POPULATION)
    source = json.loads((POPULATION / "source.json").read_text())
    assert list(population.index) == list(MUNICIPALITY_NAMES)
    assert population.population_counted_2024.sum() == source["checks"]["printed_total_tab_4_1"]
    assert population.population_2024.sum() == source["checks"]["printed_total_tab_5_1"] == 1602515
    estimated = population.index[population.includes_ask_estimate]
    assert set(estimated) == {"Leposaviq", "Mitrovicë e Veriut", "Zubin Potok", "Zveçan"}
    assert population.population_2024.ge(population.population_counted_2024).all()
    assert population.at["Prishtinë", "population_2024"] == 227466
    copy = tmp_path / "municipalities"
    shutil.copytree(POPULATION, copy)
    table = copy / "population-census-2024.csv"
    table.write_text(table.read_text().replace("227466", "227467"))
    assert load_population(copy).empty
    assert load_population(tmp_path / "missing").empty
    # A table that passes its hash but does not cover the 38 municipalities is an error.
    short = tmp_path / "short"
    shutil.copytree(POPULATION, short)
    table = short / "population-census-2024.csv"
    table.write_text("\n".join(table.read_text().splitlines()[:-1]) + "\n")
    record = json.loads((short / "source.json").read_text())
    record["outputs"][table.name] = file_sha256(table)
    (short / "source.json").write_text(json.dumps(record))
    with pytest.raises(ValueError):
        load_population(short)


def test_registered_complaints_are_bound_to_the_label_snapshot_of_the_published_model():
    manifest = json.loads((ROOT / "data/models/review_registration_v2/manifest.json").read_text())
    complaints = load_registered_complaints(LABELS, manifest["inputs"]["labels"]["sha256"])
    assert complaints.notna().sum() == 57558 and complaints.sum() == 3806
    assert complaints.isna().any()  # uncovered periods and unresolved identities stay unknown
    assert load_registered_complaints(LABELS, "0" * 64).empty
    assert load_registered_complaints(LABELS, None).empty


def test_boundaries_cover_the_38_municipalities_and_are_bound_to_their_source(tmp_path):
    shapes = load_boundaries(POPULATION)
    record = json.loads((POPULATION / "boundaries-source.json").read_text())
    assert set(shapes) == set(MUNICIPALITY_NAMES)
    assert set(record["name_crosswalk"]["names"].values()) == set(MUNICIPALITY_NAMES)
    assert int(record["metadata_record"]["admUnitCount"]) == 38
    assert "OpenStreetMap" in record["attribution"] and "MIT" in record["licence"]
    points = np.vstack([ring for rings in shapes.values() for ring in rings])
    # Kosovo lies between about 20-21.8 degrees east and 41.8-43.3 degrees north.
    assert points[:, 0].min() > 20.0 and points[:, 0].max() < 21.8
    assert points[:, 1].min() > 41.8 and points[:, 1].max() < 43.3
    centre = {name: np.vstack(rings).mean(axis=0) for name, rings in shapes.items()}
    assert (
        centre["Leposaviq"][1]
        > centre["Prishtinë"][1]
        > centre["Prizren"][1]
        > centre["Dragash"][1]
    )
    assert centre["Pejë"][0] < centre["Prishtinë"][0] < centre["Gjilan"][0]
    extents = [np.ptp(np.vstack(r)[:, 0]) * np.ptp(np.vstack(r)[:, 1]) for r in shapes.values()]
    assert extents == sorted(extents, reverse=True)  # small areas are drawn last
    copy = tmp_path / "municipalities"
    shutil.copytree(POPULATION, copy)
    name = next(iter(record["outputs"]))
    (copy / name).write_text((copy / name).read_text() + " ")
    assert load_boundaries(copy) == {}
    assert load_boundaries(tmp_path / "missing") == {}
