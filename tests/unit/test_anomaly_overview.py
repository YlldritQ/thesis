"""One table of flagged tenders: red flags and statistical signals gathered, nothing fitted."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from procurement_review import red_flags
from procurement_review.anomaly_overview import (
    BID_SIGNALS,
    COLUMNS,
    RED_FLAGS,
    SIGNALS,
    STATISTICAL,
    build_overview,
    counts,
    load_anomaly_overview,
    tender_facts,
    usable_notice,
)
from thesis.lineage import file_sha256

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = ROOT / "data/models/anomaly_overview"
GOLD, AWARDS = ROOT / "data/gold/tender_summary.parquet", ROOT / "data/silver/awards.parquet"
RAW = ROOT / "data/raw/kosovo_ocds.jsonl"
COMPETITION = ROOT / "data/models/competition_review"
MODEL = ROOT / "data/models/review_registration_v2"
POINTS = ROOT / "data/models/review_registration_v2_operating_points.json"
CHAMPIONS = ROOT / "data/models/benchmark/champions.json"
BIDS = ROOT / "data/models/lowest_bid_review"
LABELS = ROOT / "data/external/review_evaluation/registration/labels.csv"


def _tender(ocid, **changes) -> dict:
    row = {
        "ocid": ocid,
        "year": 2024,
        "title": f"Punë për {ocid}",
        "procuring_entity_id": f"buyer-{ocid}",
        "procuring_entity_name": f"Autoriteti {ocid}",
        "n_supplier_identities": 1,
        "category": "goods",
        "procedure_subtype": "standard_open",
        "estimated_value_eur": 50_000.0,
        "start_date": "2024-01-01T00:00:00+01:00",
        "days_tender_open": 21.0,
        "end_before_start": False,
        "num_bidders": 3,
        "n_awards": 1,
        "days_to_first_award": 30.0,
        "comparable_award_ratio": 0.9,
        "comparable_award_excess_eur": 0.0,
        "recorded_award_eur": 45_000.0,
        "verified_price_amount_eur": None,
        "high_confidence": 0,
        "model_agreement_count": 0,
    }
    row.update(changes)
    return row


def _example() -> tuple[pd.DataFrame, pd.DataFrame, pd.Index, pd.Series]:
    ordinary = [_tender(f"plain{i}", days_to_first_award=20.0 + i) for i in range(8)]
    tenders = pd.DataFrame(
        [
            *ordinary,
            _tender("short", days_tender_open=3.0, num_bidders=1),
            _tender(
                "above",
                comparable_award_ratio=1.4,
                comparable_award_excess_eur=20_000.0,
                recorded_award_eur=70_000.0,
                verified_price_amount_eur=71_000.0,
            ),
            _tender(
                "nocall",
                procedure_subtype="negotiated_without_notice",
                estimated_value_eur=300_000.0,
            ),
            _tender("late", days_to_first_award=400.0),
            _tender("one", num_bidders=1, comparable_award_ratio=0.995),
            _tender(
                "split1",
                title="Furnizim me kabllo optike",
                procuring_entity_id="b",
                estimated_value_eur=9_990.0,
            ),
            _tender(
                "split2",
                title="Furnizim me kabllo optike",
                procuring_entity_id="b",
                estimated_value_eur=9_950.0,
                start_date="2024-02-01T00:00:00+01:00",
            ),
            _tender("complaint"),
            _tender("unusual", high_confidence=1, model_agreement_count=3),
            _tender("unscored"),
        ]
    )
    awards = pd.DataFrame(
        {
            "ocid": ["plain0", "plain1", "plain2", "plain3", "plain4"],
            "procuring_entity_id": ["c"] * 5,
            "supplier_uid": ["big", "big", "x", "y", "z"],
            "supplier_party_id": [None] * 5,
            "awarded_value_eur": [50.0, 40.0, 5.0, 5.0, 5.0],
            "award_date": ["2024-05-01"] * 5,
        }
    )
    scores = pd.Series({"plain5": 0.1, "one": 0.2, "complaint": 0.53, "elsewhere": 0.99})
    return tenders, awards, pd.Index(["one"]), scores


def _bid_cases() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "ocid": "plain6",
                "status": "compared",
                "bidders": 4,
                "lowest_bid_eur": 30_000.0,
                "second_lowest_bid_eur": 33_000.0,
                "winning_bid_eur": 45_000.0,
                "winner_rank": 3,
                "difference_eur": 15_000.0,
                "difference_share": 0.5,
                "bids_mean_eur": 36_000.0,
                "lowest_abnormally_low": False,
                "much_more_expensive": True,
                "winner_wins_at_buyer": 5,
                "identical_price_lots": 0,
            },
            {
                "ocid": "plain7",
                "status": "compared",
                "bidders": 2,
                "lowest_bid_eur": 45_000.0,
                "winning_bid_eur": 45_000.0,
                "winner_rank": 1,
                "difference_eur": 0.0,
                "difference_share": 0.0,
                "lowest_abnormally_low": None,
                "much_more_expensive": False,
                "identical_price_lots": 1,
                "identical_price_eur": 45_000.0,
            },
            {"ocid": "short", "status": "no_award", "much_more_expensive": False},
        ]
    ).set_index("ocid")


def test_each_signal_follows_its_own_rule():
    tenders, awards, cases, scores = _example()
    facts, fences = tender_facts(tenders, awards, cases, scores, 0.53)
    assert facts[list(SIGNALS)].dtypes.eq(bool).all()
    listed = {name: sorted(facts.index[facts[name]]) for name in SIGNALS}
    assert listed == {
        "expensive_bid_won": [],
        "short_period": ["short"],
        "far_above_estimate": ["above"],
        "no_public_call": ["nocall"],
        "late_award": ["late"],
        "one_bidder_at_estimate": ["one"],
        "split_below_threshold": ["split1", "split2"],
        "identical_bids": [],
        "buyer_concentration": ["plain0", "plain1"],
        # At the cut-off counts; just below it does not; a tender without a score never does.
        "likely_complaint": ["complaint"],
        "unusual_for_models": ["unusual"],
    }
    assert facts.loc["late", "days_to_award"] == pytest.approx(400.0)
    assert facts.loc["late", "award_fence_days"] == pytest.approx(
        fences["standard_open"]["fence_days"]
    )
    assert facts.loc["split1", "split_group_size"] == 2
    assert facts["red_flags"].to_dict()["plain0"] == 1
    assert facts.loc["unusual", "red_flags"] == 0 and facts.loc["unusual", "signals"] == 1


def test_the_bid_signals_come_only_from_the_bid_comparison():
    tenders, awards, cases, scores = _example()
    facts, _ = tender_facts(tenders, awards, cases, scores, 0.53, _bid_cases())
    assert sorted(facts.index[facts["expensive_bid_won"]]) == ["plain6"]
    assert sorted(facts.index[facts["identical_bids"]]) == ["plain7"]
    assert facts.loc["plain6", "bid_difference_eur"] == pytest.approx(15_000.0)
    assert facts.loc["plain6", "bids_mean_eur"] == pytest.approx(36_000.0)
    assert not facts.loc["plain6", "lowest_abnormally_low"]
    assert pd.isna(facts.loc["plain7", "lowest_abnormally_low"])
    assert facts.loc["plain7", "identical_price_eur"] == pytest.approx(45_000.0)
    # Not compared: no bid figures.
    assert pd.isna(facts.loc["short", "bid_difference_eur"])


def test_overview_lists_only_flagged_tenders_with_their_facts():
    tenders, awards, cases, scores = _example()
    overview, fences = build_overview(tenders, awards, cases, scores, 0.53)
    assert list(overview.columns) == list(COLUMNS)
    assert set(overview["ocid"]) == {
        "short",
        "above",
        "nocall",
        "late",
        "one",
        "split1",
        "split2",
        "plain0",
        "plain1",
        "complaint",
        "unusual",
    }
    rows = overview.set_index("ocid")
    # A verified award total replaces the archive amount.
    assert rows.loc["above", "awarded_eur"] == pytest.approx(71_000.0)
    assert rows.loc["above", "excess_eur"] == pytest.approx(20_000.0)
    assert rows.loc["short", "open_days"] == pytest.approx(3.0)
    assert rows.loc["short", "shortest_legal_days"] == 10
    assert rows.loc["complaint", "complaint_score"] == pytest.approx(0.53)
    assert pd.isna(rows.loc["unusual", "complaint_score"])
    assert rows.loc["unusual", "models_agreeing"] == 3
    assert "standard_open" in fences

    figures = counts(overview)
    assert figures["split_below_threshold"]["tenders"] == 2
    assert figures["any"]["tenders"] == 11
    assert figures["any_red_flag"]["tenders"] == 9
    assert figures["any_red_flag"]["by_number_of_red_flags"] == {"1": 9}


def test_a_repeated_tender_is_refused():
    tenders, awards, cases, scores = _example()
    twice = pd.concat([tenders, tenders.head(1)], ignore_index=True)
    with pytest.raises(ValueError):
        tender_facts(twice, awards, cases, scores, 0.53)


def test_a_notice_link_without_a_document_number_is_dropped():
    base = "https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/"
    assert usable_notice(base + "DokumentPodaciFrm.aspx?id=2506298").endswith("2506298")
    assert usable_notice(base + "DokumentPodaciFrm.aspx?id=") == ""
    assert usable_notice(None) == "" and usable_notice("http://example.org") == ""


def _assert_same_table(rebuilt: Path, published: Path) -> None:
    """Every cell is the published text; a number may differ after its fifteenth digit.

    The two bid ratios are read from a CSV file. The fast number reader of
    pandas may be off by one unit in the last digit, and it is off for
    different numbers on Apple and on Intel or AMD processors: the text
    ``2.9403610223642174`` is read as ``2.940361022364218`` on the machine that
    published the table and as written on GitHub's. The table therefore
    rebuilds byte for byte where it was published, and with the last digit of
    a few ratios changed elsewhere.
    """
    ours = pd.read_csv(rebuilt, dtype=str, keep_default_na=False)
    theirs = pd.read_csv(published, dtype=str, keep_default_na=False)
    assert list(ours.columns) == list(theirs.columns) and len(ours) == len(theirs)
    differs = ours.ne(theirs)
    for column in ours.columns[differs.any()]:
        rows = differs[column]
        # Text that is not a number cannot be converted and fails here.
        np.testing.assert_allclose(
            ours.loc[rows, column].astype(float),
            theirs.loc[rows, column].astype(float),
            rtol=1e-12,
            atol=0,
            err_msg=column,
        )


@pytest.mark.skipif(not RAW.is_file(), reason="the extracted source archive is not present")
def test_published_overview_rebuilds_from_the_dataset(tmp_path):
    from scripts.build_anomaly_overview import build

    manifest, overview = load_anomaly_overview(ARTIFACT, GOLD, AWARDS)
    assert manifest and len(overview) == manifest["counts"]["any"]["tenders"]
    bids = BIDS if set(BID_SIGNALS) <= set(manifest["available_signals"]) else None
    labels = LABELS if "complaint_register" in manifest["inputs_sha256"] else None
    rebuilt = build(
        GOLD, AWARDS, RAW, COMPETITION, MODEL, POINTS, CHAMPIONS, tmp_path / "out", bids, labels
    )
    table = tmp_path / "out" / "tenders.csv"
    # The rebuilt record names the rebuilt table and is otherwise the published record.
    assert rebuilt["tenders_sha256"] == file_sha256(table)
    assert {**rebuilt, "tenders_sha256": manifest["tenders_sha256"]} == manifest
    _assert_same_table(table, ARTIFACT / "tenders.csv")
    with pytest.raises(ValueError, match="never overwritten"):
        build(GOLD, AWARDS, RAW, COMPETITION, MODEL, POINTS, CHAMPIONS, tmp_path / "out", bids)

    # The counts shown on the pages are the counts of the table.
    for name in SIGNALS:
        assert int(overview[name].sum()) == manifest["counts"][name]["tenders"]
    assert overview["signals"].eq(overview[list(SIGNALS)].sum(axis=1)).all()
    assert overview["red_flags"].eq(overview[list(RED_FLAGS)].sum(axis=1)).all()
    links = overview["notice_url"].loc[overview["notice_url"].ne("")]
    assert links.str.startswith("https://e-prokurimi.rks-gov.net/").all()
    assert not links.str.endswith("id=").any()
    assert manifest["red_flags"] == list(RED_FLAGS)
    assert manifest["statistical_signals"] == list(STATISTICAL)
    assert manifest["sources"] == red_flags.SOURCES

    # Each signal agrees with the rule or artifact it is taken from.
    rows = overview.set_index("ocid")
    cases = pd.read_csv(COMPETITION / "cases.csv")
    assert set(overview.loc[overview["one_bidder_at_estimate"], "ocid"]) == set(cases["ocid"])
    scores = pd.read_csv(MODEL / "scores.csv").set_index("ocid")["review_score"]
    on_list = set(scores.index[scores.ge(manifest["complaint_cutoff"])])
    assert set(overview.loc[overview["likely_complaint"], "ocid"]) == on_list
    gold = pd.read_parquet(GOLD).set_index("ocid")
    unusual = set(gold.index[gold["high_confidence"].eq(1)])
    assert set(overview.loc[overview["unusual_for_models"], "ocid"]) == unusual
    short = rows.loc[rows["short_period"]]
    assert (short["open_days"] < short["shortest_legal_days"] / 2).all()
    assert short["open_days"].ge(1).all()
    above = rows.loc[rows["far_above_estimate"]]
    assert above["price_share"].ge(1.3).all() and above["excess_eur"].ge(10_000).all()
    nocall = gold.loc[rows.index[rows["no_public_call"]]]
    assert nocall["procedure_subtype"].eq("negotiated_without_notice").all()
    late = rows.loc[rows["late_award"]]
    assert (late["days_to_award"] > late["award_fence_days"]).all()
    assert late["estimated_value_eur"].ge(10_000).all()
    split = rows.loc[rows["split_below_threshold"]]
    assert split["split_group_size"].ge(2).all()
    below = split["estimated_value_eur"] / split["split_threshold_eur"]
    assert below.ge(0.98).all() and below.lt(1).all()
    assert rows.loc[rows["identical_bids"], "identical_price_eur"].ge(10_000).all()
    concentrated = rows.loc[rows["buyer_concentration"]]
    assert concentrated["concentration_share"].gt(0.4).all()
    assert concentrated["concentration_share_without_largest"].gt(0.4).all()
    assert rows.loc[rows["split_below_threshold"], "split_group"].notna().all()
    if bids is not None:
        listed = pd.read_csv(BIDS / "cases.csv")
        listed = set(listed.loc[listed["much_more_expensive"], "ocid"])
        assert set(overview.loc[overview["expensive_bid_won"], "ocid"]) == listed

    # The figures quoted beside the signals are the stored results they are copied from.
    points = json.loads(POINTS.read_text())
    chosen = next(p for p in points["points"] if p["key"] == points["default_point"])
    assert manifest["complaint_cutoff"] == chosen["cutoff"]
    measured = points["cohorts"]["2025"]["points"][points["default_point"]]
    quoted = manifest["evidence"]["complaint_list_2025"]
    assert quoted["selected"] == measured["flagged_tenders"]
    assert quoted["share_with_complaint"] == pytest.approx(
        measured["true_positive"] / measured["flagged_tenders"]
    )
    works = json.loads((COMPETITION / "manifest.json").read_text())["summary"]
    works = works["price_by_bidders_works"]
    assert manifest["evidence"]["works_price_share_one_bidder"] == works[0]["median_price_share"]
    assert manifest["evidence"]["works_price_share_six_or_more"] == works[-1]["median_price_share"]


def test_overview_is_shown_only_for_its_dataset_and_policy(tmp_path):
    assert load_anomaly_overview(tmp_path, GOLD, AWARDS)[0] == {}
    (tmp_path / "tenders.csv").write_bytes((ARTIFACT / "tenders.csv").read_bytes())
    published = json.loads((ARTIFACT / "manifest.json").read_text())
    for damage in (
        lambda m: m.update(gold_sha256="0" * 64),
        lambda m: m.update(awards_sha256="0" * 64),
        lambda m: m.update(tenders_sha256="0" * 64),
        lambda m: m.update(policy_fingerprint="another policy"),
        lambda m: m.update(status="findings"),
        lambda m: m.update(counts=3),
        lambda m: m["counts"].pop("short_period"),
        lambda m: m["counts"].pop("any_red_flag"),
        lambda m: m.update(evidence={}),
        lambda m: m["evidence"].pop("award_fences"),
        lambda m: m["evidence"]["award_fences"]["standard_open"].pop("fence_days"),
        lambda m: m["evidence"]["complaint_list_2025"].pop("share_with_complaint"),
        lambda m: m.update(detector_families=[]),
        lambda m: m.pop("complaint_cutoff"),
        lambda m: m.update(schema_version=2),
        lambda m: m.pop("available_signals"),
        lambda m: m.update(available_signals=["one_bidder_at_estimate"]),
        lambda m: m.update(
            available_signals=[*m["available_signals"], "a_signal_of_another_build"]
        ),
        # The bid signals need their own figures.
        lambda m: m.update(
            available_signals=sorted({*m["available_signals"], *BID_SIGNALS}),
            evidence={k: v for k, v in m["evidence"].items() if k != "bid_comparison"},
        ),
    ):
        changed = json.loads(json.dumps(published))
        damage(changed)
        (tmp_path / "manifest.json").write_text(json.dumps(changed))
        manifest, overview = load_anomaly_overview(tmp_path, GOLD, AWARDS)
        assert manifest == {} and overview.empty
    for text in ("{", "[]"):
        (tmp_path / "manifest.json").write_text(text)
        assert load_anomaly_overview(tmp_path, GOLD, AWARDS)[0] == {}
    (tmp_path / "manifest.json").write_text(json.dumps(published))
    manifest, overview = load_anomaly_overview(tmp_path, GOLD, AWARDS)
    assert manifest == published and len(overview) == published["counts"]["any"]["tenders"]
