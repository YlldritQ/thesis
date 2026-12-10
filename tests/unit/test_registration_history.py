"""History features of the promoted registered-review ranker (v2)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from procurement_review.evaluation import load_registration_evaluation, load_registration_scores
from procurement_review.registration_history import (
    HISTORY_FEATURES,
    consortium_members,
    family_bidder,
    family_bidder2,
    family_sim,
    linked_cases,
    operator_key,
    universe,
)
from procurement_review.review_detection import (
    flag_metrics,
    hits_within,
    recall_band_workload,
    recall_operating_point,
)
from thesis.lineage import file_sha256


def _gold(rows):
    frame = pd.DataFrame(
        rows, columns=["ocid", "buyer", "title", "start", "end", "bidders", "value"]
    ).set_index("ocid")
    return pd.DataFrame(
        {
            "procuring_entity_id": frame.buyer,
            "procuring_entity_name": frame.buyer,
            "category": "goods",
            "procedure_subtype": "standard_open",
            "start_date": pd.to_datetime(frame.start, utc=True),
            "end_date": pd.to_datetime(frame.end, utc=True),
            "year": pd.to_datetime(frame.start).dt.year.astype("Int64"),
            "title": frame.title,
            "estimated_value_eur": frame.value,
            "num_bidders": frame.bidders.astype("Int64"),
            "bidder_data_observed": True,
        }
    )


def _cases(rows):
    cases = pd.DataFrame(rows, columns=["ocid", "filed", "complainant"])
    cases["filed"] = pd.to_datetime(cases.filed)
    return cases


GOLD = _gold(
    [
        ("a", "B1", "Furnizim me naftë", "2021-01-10", "2021-02-01", 2, 1000.0),
        ("b", "B1", "Furnizim me naftë", "2021-06-01", "2021-06-20", 2, 1200.0),
        ("c", "B2", "Sigurim fizik i objekteve", "2021-09-01", "2021-09-20", 1, 900.0),
        ("d", "B1", "Furnizim me naftë", "2022-03-01", "2022-03-20", 2, 1100.0),
    ]
)
BIDS = pd.DataFrame(
    [
        ("a", "1", '"ALFA" SH.P.K.'),
        ("a", "2", "Beta L.L.C."),
        ("b", "3", "Alfa Shpk"),
        ("b", "4", "Grup i Operatorëve Ekonomik: Beta LLC; N.T.P. Gama"),
        ("c", "5", "Beta L.L.C."),
        ("d", "6", "ALFA sh.p.k"),
        ("d", "7", "Delta SH.A."),
    ],
    columns=["ocid", "tenderer_id", "tenderer_name"],
)
AWARDS = pd.DataFrame(
    [("a", "w1", "2021-02-10T00:00:00", 900.0, "1", "ALFA SH.P.K.", "")],
    columns=[
        "ocid",
        "award_uid",
        "award_date",
        "amount",
        "supplier_id",
        "supplier_name",
        "business_id",
    ],
)
CASES = _cases(
    [
        ("a", "2021-02-15", "Beta L.L.C."),
        ("b", "2021-07-01", "ALFA SH.P.K."),
        (np.nan, "2021-08-01", "Alfa shpk"),
        ("d", "2022-04-01", "Delta SH.A."),
    ]
)


def test_operator_key_ignores_legal_form_spacing_and_case():
    assert operator_key('"ALFA" SH.P.K.') == operator_key("Alfa Shpk") == "alfa"
    assert operator_key("Nika ProIng SH.P.K.") == operator_key("NIKA PRO ING sh.p.k")
    assert consortium_members("Grup i Operatorëve Ekonomik: Beta LLC; N.T.P. Gama") == [
        "beta",
        "gama",
    ]


def test_bidder_history_counts_only_events_before_the_tender_start():
    u = universe(GOLD)
    f = family_bidder(u, BIDS, AWARDS, CASES)
    assert f.loc["a", "bd_cases_sum"] == 0 and f.loc["a", "bd_part_max"] == 0
    # b starts after Beta's complaint on a and after a closed; Alfa won a.
    assert f.loc["b", "bd_operators"] == 3
    assert f.loc["b", "bd_cases_sum"] == 1 and f.loc["b", "bd_wins_max"] == 1
    assert f.loc["b", "bd_consortium_bids"] == 1 and f.loc["b", "bd_newcomers"] == 1
    # d sees Alfa's two complaints (one unlinked) but not Delta's later complaint on d itself.
    assert f.loc["d", "bd_cases_max"] == 2 and f.loc["d", "bd_cases_second"] == 0
    assert f.loc["d", "bd_cases_buyer_sum"] == 1
    assert f.loc["c", "bd_cases_sum"] == 1 and f.loc["c", "bd_cases_buyer_sum"] == 0


def test_a_tender_never_sees_its_own_complaint_even_when_dated_before_its_start():
    early = pd.concat([CASES, _cases([("d", "2022-02-01", "ALFA SH.P.K.")])], ignore_index=True)
    u = universe(GOLD)
    with_own = pd.concat(
        [family_bidder(u, BIDS, AWARDS, early), family_bidder2(u, BIDS, early)], axis=1
    )
    without = pd.concat(
        [family_bidder(u, BIDS, AWARDS, CASES), family_bidder2(u, BIDS, CASES)], axis=1
    )
    pd.testing.assert_series_equal(with_own.loc["d"], without.loc["d"])


def test_history_is_unchanged_when_later_tenders_and_complaints_are_removed():
    cut = pd.Timestamp("2021-08-15")
    keep = GOLD.index[GOLD.start_date.dt.tz_localize(None) < cut]
    full_u, part_u = universe(GOLD), universe(GOLD.loc[keep])
    part_cases = CASES.loc[CASES.filed < cut]
    part_bids, part_awards = BIDS.loc[BIDS.ocid.isin(keep)], AWARDS.loc[AWARDS.ocid.isin(keep)]
    full = pd.concat(
        [family_bidder(full_u, BIDS, AWARDS, CASES), family_bidder2(full_u, BIDS, CASES)], axis=1
    )
    part = pd.concat(
        [
            family_bidder(part_u, part_bids, part_awards, part_cases),
            family_bidder2(part_u, part_bids, part_cases),
        ],
        axis=1,
    )
    pd.testing.assert_frame_equal(full.loc[keep], part.loc[keep])


def test_similar_tenders_use_only_earlier_starts_and_recorded_complaints():
    rows = [
        (
            f"h{i}",
            "B1",
            "Furnizim me naftë" if i in (1, 2) else "Mirëmbajtje e rrugëve lokale",
            f"2021-0{1 + i % 6}-05",
            "2021-07-01",
            2,
            1e3,
        )
        for i in range(120)
    ]
    rows.append(("t", "B1", "Furnizim me naftë", "2022-02-10", "2022-03-01", 2, 1e3))
    gold = _gold(rows)
    cases = _cases([("h1", "2021-09-01", "X"), ("h2", "2022-06-01", "X")])
    u = universe(gold)
    f = family_sim(u, gold, linked_cases(cases, u), range(2021, 2024))
    assert f.loc[["h0", "h6"], "sim_rate"].isna().all()  # nothing earlier to compare with
    assert f.loc["t", "sim_top1"] == pytest.approx(1.0)
    assert f.loc["t", "sim_reviewed"] == 1  # h2's complaint is filed after t starts
    assert set(f.columns).issubset(HISTORY_FEATURES)


def test_high_recall_workload_metrics():
    labels = pd.Series([1, 0, 0, 1, 0, 0, 0, 1, 0, 0], index=list("abcdefghij"))
    scores = pd.Series([0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.0], index=labels.index)
    point = recall_operating_point(labels, scores, 0.66)
    assert point["flagged_tenders"] == 4 and point["flagged_registered_reviews"] == 2
    assert point["registered_review_precision"] == 0.5 and point["workload_fraction"] == 0.4
    assert recall_operating_point(labels, scores, 1.0)["flagged_tenders"] == 8
    assert hits_within(labels, scores, 4) == 2
    assert recall_band_workload(labels, scores, (0.5, 1.0)) == pytest.approx((4 + 8) / 2 / 10)
    with pytest.raises(ValueError):
        recall_band_workload(labels * 0, scores)


def test_published_history_ranker_results_match_frozen_scores_and_demo():
    """Recompute the displayed v2 claims from frozen v1 and v2 score files."""
    root = Path(__file__).resolve().parents[2]
    v1 = root / "data/external/review_evaluation/registration"
    v2 = root / "data/external/review_evaluation/registration_v2"
    for name, digest in json.loads((v2 / "artifact-manifest.json").read_text()).items():
        assert file_sha256(v2 / name) == digest
    gold, awards = root / "data/gold/tender_summary.parquet", root / "data/silver/awards.parquet"
    report = load_registration_evaluation(
        root / "data/models/review_registration_v2_evaluation.json", gold, awards
    )
    assert report and report["selected_model"] == "history_d8_s5"
    results = json.loads((v2 / "results.json").read_text())
    assert report["results"] == results
    selection = json.loads((v2 / "selected-freeze.json").read_text())
    labels = pd.read_csv(v1 / "labels.csv").set_index("ocid", verify_integrity=True)
    old = pd.read_csv(v1 / "heldout-scores.csv", float_precision="round_trip").set_index("ocid")
    new = pd.read_csv(v2 / "confirmation-scores.csv", float_precision="round_trip").set_index(
        "ocid", verify_integrity=True
    )
    shown = {(row["year"], row["strategy"]): row["metrics"] for row in report["comparisons"]}
    for year in (2025, 2026):
        ids = labels.index[labels.year.eq(year) & labels.coverage_status.eq("covered")]
        assert set(ids) == set(new.index[new.year.eq(year)])
        truth = labels.loc[ids, "label_any_review"].astype(int)
        entry = results["years"][str(year)]
        for level in (80, 90, 95):
            v1_flag = old.loc[ids, f"flag_recall_{level}"]
            v2_flag = new.loc[ids, "score"].ge(
                selection["score_cutoffs_from_fold_2024"][str(level / 100)]
            )
            assert new.loc[ids, f"flag_recall{level}"].eq(v2_flag).all()
            assert shown[(year, f"v1_recall{level}")] == flag_metrics(truth, v1_flag)
            assert shown[(year, f"v2_recall{level}")] == flag_metrics(truth, v2_flag)
            same = entry["same_workload"][f"v1_recall{level}"]
            assert same["v2_found"] == hits_within(truth, new.loc[ids, "score"], int(v1_flag.sum()))
            assert (
                shown[(year, f"v2_same_size_as_v1_recall{level}")]["flagged_registered_reviews"]
                == same["v2_found"]
            )
        assert entry["ranking"]["v2"]["mean_workload_recall_80_95"] == recall_band_workload(
            truth, new.loc[ids, "score"]
        )
    # The confirmation did not make the earlier model look better than it is.
    y2025 = results["years"]["2025"]["same_workload"]
    assert all(row["v2_found"] >= row["v1_found"] for row in y2025.values())
    manifest, demo = load_registration_scores(
        root / "data/models/review_registration_v2", gold, awards
    )
    demo = demo.set_index("ocid", verify_integrity=True)
    assert manifest["model"] == "history_d8_s5" and len(demo) == manifest["scored_cases"]
    assert demo.loc[new.index, "review_score"].equals(new.score.rename("review_score"))
    for level in (80, 90, 95):
        assert demo.loc[new.index, f"flag_recall{level}"].eq(new[f"flag_recall{level}"]).all()
