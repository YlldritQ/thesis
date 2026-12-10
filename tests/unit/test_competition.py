"""Open tenders with one bidder awarded at the estimate: recorded facts, no model."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from procurement_review.competition import (
    AT_ESTIMATE,
    CASE_COLUMNS,
    load_competition_cases,
    no_competition_cases,
    price_by_bidders,
    priced_open_awards,
    wilson_interval,
)
from thesis.lineage import file_sha256

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = ROOT / "data/models/competition_review"
GOLD, AWARDS = ROOT / "data/gold/tender_summary.parquet", ROOT / "data/silver/awards.parquet"
RAW = ROOT / "data/raw/kosovo_ocds.jsonl"
LABELS = ROOT / "data/external/review_evaluation/registration/labels.csv"


def _tender(ocid, bidders, ratio, **changes) -> dict:
    row = {
        "ocid": ocid,
        "year": 2024,
        "category": "works",
        "procedure_subtype": "standard_open",
        "procuring_entity_id": "buyer-a",
        "num_bidders": bidders,
        "estimated_value_eur": 200_000.0,
        "value_status": "comparable_at_or_below_estimate",
        "comparable_award_ratio": ratio,
        "recorded_award_eur": None if ratio is None else 200_000.0 * ratio,
        "verified_price_amount_eur": None,
        "observed_open_days": 21.0,
        "ordinary_open_reference_days": 20.0,
        "timing_status": "at_or_above_ordinary_reference",
    }
    row.update(changes)
    return row


def _award(ocid, supplier, value=1.0) -> dict:
    return {"ocid": ocid, "supplier_uid": supplier, "awarded_value_eur": value}


def test_only_one_bidder_open_tenders_awarded_at_the_estimate_are_listed():
    tenders = pd.DataFrame(
        [
            _tender("a", 1, 0.995),
            _tender("b", 1, 1.000),
            _tender("c", 1, 0.90),  # one bidder, but the price fell well below the estimate
            _tender("d", 3, 0.995),  # at the estimate, but three bidders competed
            _tender("e", 1, 0.995, procedure_subtype="price_quotation"),
            _tender("f", 1, 0.995, value_status="source_check_lot_scope"),  # price not comparable
            _tender("g", 1, None),  # not awarded
            _tender("h", None, 0.995),  # number of bidders not published: never counted as one
            _tender("i", 1, 0.999, procuring_entity_id="buyer-b"),
        ]
    )
    awards = pd.DataFrame(
        [_award("a", "s1"), _award("b", "s1"), _award("i", "s1"), _award("c", "s2")]
    )
    cases = no_competition_cases(tenders, awards)
    assert list(cases.columns) == list(CASE_COLUMNS)
    assert cases["ocid"].tolist() == ["a", "b", "i"]
    assert cases["price_share"].between(*AT_ESTIMATE).all()
    listed = cases.set_index("ocid")
    # The same winner twice at buyer-a, once at buyer-b.
    assert listed["same_winner_cases_at_buyer"].to_dict() == {"a": 2, "b": 2, "i": 1}
    # buyer-a has six open tenders with a published bidder count, five of them with one bidder.
    assert listed.loc["a", "buyer_open_tenders"] == 6
    assert listed.loc["a", "buyer_single_bidder_share"] == pytest.approx(5 / 6)
    assert listed.loc["a", "awarded_eur"] == pytest.approx(199_000.0)
    # Only an award exactly equal to the estimate carries the exact flag.
    assert listed["equals_estimate"].to_dict() == {"a": False, "b": True, "i": False}


def test_a_verified_award_total_replaces_the_archive_amount():
    tenders = pd.DataFrame(
        [_tender("v", 1, 0.9997, recorded_award_eur=236_000.0, verified_price_amount_eur=199_940.0)]
    )
    cases = no_competition_cases(tenders, pd.DataFrame([_award("v", "s1")]))
    assert cases.loc[0, "awarded_eur"] == pytest.approx(199_940.0)


def test_price_by_bidders_and_interval():
    tenders = pd.DataFrame(
        [
            _tender(f"t{i}", bidders, ratio)
            for i, (bidders, ratio) in enumerate(
                [(1, 1.0), (1, 0.99), (2, 0.95), (2, 0.99), (4, 0.80), (7, 0.70), (9, 0.75)]
            )
        ]
    )
    rows = {row["bidders"]: row for row in price_by_bidders(priced_open_awards(tenders))}
    assert rows["1"]["tenders"] == 2 and rows["1"]["share_at_estimate"] == 1.0
    assert rows["2"]["median_price_share"] == pytest.approx(0.97)
    assert rows["3"]["tenders"] == 0 and rows["3"]["median_price_share"] is None
    assert rows["6+"]["tenders"] == 2 and rows["6+"]["share_at_estimate"] == 0.0
    low, high = wilson_interval(42, 74)
    assert low < 42 / 74 < high and low > 0.45 and high < 0.68
    with pytest.raises(ValueError):
        wilson_interval(0, 0)


@pytest.mark.skipif(not RAW.is_file(), reason="the extracted source archive is not present")
def test_published_case_list_rebuilds_from_the_dataset(tmp_path):
    from scripts.build_competition_review import build

    manifest, cases = load_competition_cases(ARTIFACT, GOLD, AWARDS)
    assert manifest and len(cases) == manifest["summary"]["cases"]
    rebuilt = build(GOLD, AWARDS, RAW, LABELS, tmp_path / "out")
    assert rebuilt["summary"] == manifest["summary"]
    assert file_sha256(tmp_path / "out" / "cases.csv") == manifest["cases_sha256"]

    # Every listed case links to its official notice and is priced at the estimate.
    assert cases["notice_url"].str.startswith("https://e-prokurimi.rks-gov.net/").all()
    assert cases["price_share"].between(*AT_ESTIMATE).all()
    gold = pd.read_parquet(
        GOLD, columns=["ocid", "procedure_subtype", "num_bidders", "estimated_value_eur"]
    ).set_index("ocid")
    listed = gold.loc[cases["ocid"]]
    assert listed["procedure_subtype"].eq("standard_open").all()
    assert listed["num_bidders"].eq(1).all()

    # The amount shown always agrees with the price share it is listed for.
    assert (cases["awarded_eur"] / cases["estimated_value_eur"]).between(*AT_ESTIMATE).all()
    assert (
        int(cases["equals_estimate"].sum())
        == (manifest["summary"]["cases_equal_to_estimate"]["tenders"])
    )
    years = manifest["summary"]["cases_by_year"]
    assert sum(years.values()) == len(cases)

    # The gap is not carried by large tenders, one period or a few buyers.
    gap = manifest["summary"]["works_gap"]
    assert all(band["difference"] > 0.1 for band in gap["by_value"])
    assert all(period["difference"] > 0.1 for period in gap["by_period"])
    within = gap["within_buyers"]
    assert within["buyers"] >= 40
    assert within["buyers_with_positive_difference"] == within["buyers"]

    # The reason the pattern matters: in works the price falls as bidders are added.
    works = manifest["summary"]["price_by_bidders_works"]
    medians = [row["median_price_share"] for row in works]
    shares = [row["share_at_estimate"] for row in works]
    assert medians == sorted(medians, reverse=True) and shares == sorted(shares, reverse=True)
    assert medians[0] > 0.98 and medians[-1] < 0.80

    # Complaints rarely reach these tenders, so a complaint-based list cannot stand in for this one.
    register = manifest["summary"]["complaint_register_view"]
    assert (
        register["with_registered_complaint"] / register["tenders"]
        < (register["complaint_rate_all_covered_tenders"])
    )


def test_case_list_is_shown_only_for_its_dataset_and_policy(tmp_path):
    assert load_competition_cases(tmp_path, GOLD, AWARDS)[0] == {}
    (tmp_path / "cases.csv").write_bytes((ARTIFACT / "cases.csv").read_bytes())
    published = json.loads((ARTIFACT / "manifest.json").read_text())
    for damage in (
        lambda m: m.update(gold_sha256="0" * 64),
        lambda m: m.update(policy_fingerprint="another policy"),
        lambda m: m.update(summary={}),
        lambda m: m["summary"].pop("works_gap"),
    ):
        changed = json.loads(json.dumps(published))
        damage(changed)
        (tmp_path / "manifest.json").write_text(json.dumps(changed))
        manifest, cases = load_competition_cases(tmp_path, GOLD, AWARDS)
        assert manifest == {} and cases.empty
    # A truncated or malformed manifest falls back the same way instead of stopping the page.
    for text in ("{", "[]"):
        (tmp_path / "manifest.json").write_text(text)
        assert load_competition_cases(tmp_path, GOLD, AWARDS)[0] == {}
    (tmp_path / "manifest.json").write_text(json.dumps(published))
    assert len(load_competition_cases(tmp_path, GOLD, AWARDS)[1]) == published["summary"]["cases"]


BID_CHECK = ROOT / "data/external/review_evaluation/competition_review/official-bid-check.json"


@pytest.mark.skipif(not BID_CHECK.is_file(), reason="the official bid check has not been stored")
def test_official_bid_records_show_one_bidder_for_the_largest_cases():
    """The stored check covers the largest listed tenders of exactly this case list."""
    check = json.loads(BID_CHECK.read_text())
    assert check["cases_sha256"] == file_sha256(ARTIFACT / "cases.csv")
    cases = pd.read_csv(ARTIFACT / "cases.csv")
    largest = cases.sort_values(["estimated_value_eur", "ocid"], ascending=[False, True])
    assert [row["ocid"] for row in check["rows"]] == largest["ocid"].head(check["checked"]).tolist()
    answered = [row for row in check["rows"] if "distinct_bidders" in row]
    assert check["answered"] == len(answered) >= 30
    # Every answered request is kept with its address and the hash of the response.
    assert all(
        row["source_url"].startswith("https://") and row["response_sha256"] for row in answered
    )
    assert all(row["distinct_bidders"] == 1 for row in answered)
