"""The winning bid against the lowest bid: official bid records, no bidder named."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
import pytest

from procurement_review.bid_capture import SCHEMA, record
from procurement_review.lowest_bid import (
    CASE_COLUMNS,
    COMPARED,
    abnormally_low,
    compare_population,
    compare_tender,
    identical_prices,
    latest_bid_answers,
    load_lowest_bid_cases,
    parse_bids,
    summary,
)
from thesis.lineage import file_sha256

ROOT = Path(__file__).resolve().parents[2]
GOLD, AWARDS = ROOT / "data/gold/tender_summary.parquet", ROOT / "data/silver/awards.parquet"
ARTIFACT = ROOT / "data/models/lowest_bid_review"
PLAN = ROOT / "data/external/review_evaluation/lowest_bid/plan.json"
STORE = Path("/Users/ylldrit/Desktop/thesis-review-study/bid-capture-2026-11-27/bids.sqlite3")
RULE = {
    "winning_bid_above_lowest_share_at_least": 0.20,
    "winning_bid_above_lowest_eur_at_least": 20_000,
}


def _bid(uid: str, amount, lot: str = "Rruga", party_id: str = "") -> dict:
    """One bid record in the layout of the KRPP Bid endpoint."""
    return {
        "id": f"bid-{uid}-{amount}",
        "statusID": None,
        "value": {"uID": "v", "valueAmount": amount, "valueCurrency": "EUR"},
        "tenderer": {"party": {"uID": uid, "id": party_id, "name": f"Company {uid}"}},
        "tenderLot": {"lotTitle": lot, "tenderNumber": "OCDS-UHZCMX-1-23-1-1-1-1"},
    }


def _body(*bids: dict) -> bytes:
    return json.dumps(list(bids)).encode()


def _award(
    ocid: str = "ocds-uhzcmx-1-23-1-1-1-1",
    uid: str = "b",
    buyer: str = "deçan",
    value: float | None = None,
    lot: str = "Rruga",
) -> dict:
    return {
        "ocid": ocid,
        "supplier_uid": uid,
        "supplier_party_id": "",
        "procuring_entity_id": buyer,
        "awarded_value_eur": value,
        "award_lot_title": lot,
    }


def _compare(bids: bytes, awards: list[dict], estimate=500_000.0, criteria="priceOnly") -> dict:
    return compare_tender(parse_bids(bids), pd.DataFrame(awards), estimate, RULE, criteria)


def test_a_much_more_expensive_winner_is_listed_and_a_small_difference_is_not():
    # The example of the thesis author: the cheaper company met the terms, the dearer one won.
    row = _compare(
        _body(_bid("a", 400_000), _bid("b", 500_000), _bid("c", 520_000)),
        [_award(value=500_000)],
    )
    assert row["status"] == COMPARED and row["much_more_expensive"]
    assert row["bidders"] == 3 and row["winner_rank"] == 2
    assert row["lowest_bid_eur"] == 400_000 and row["second_lowest_bid_eur"] == 500_000
    assert row["winning_bid_eur"] == 500_000 and row["difference_eur"] == 100_000
    assert row["difference_share"] == pytest.approx(0.25)
    assert row["lowest_vs_estimate"] == pytest.approx(0.8)

    # 15% more is a difference that ordinary disqualifications can explain: compared, not listed.
    row = _compare(_body(_bid("a", 400_000), _bid("b", 460_000)), [_award()])
    assert row["status"] == COMPARED and not row["much_more_expensive"]
    # 25% of a small amount stays below EUR 20,000: not listed.
    row = _compare(_body(_bid("a", 40_000), _bid("b", 50_000)), [_award()], estimate=60_000)
    assert row["status"] == COMPARED and not row["much_more_expensive"]
    # The lowest bid won.
    row = _compare(_body(_bid("a", 400_000), _bid("b", 380_000)), [_award()])
    assert row["winner_rank"] == 1 and row["difference_eur"] == 0 and not row["much_more_expensive"]


def test_the_krpp_abnormally_low_test_needs_both_limits_and_three_bids():
    # KRPP Regulation 001/2022, Art. 41.3: under average / 1.3 and under second / 1.1.
    assert abnormally_low(pd.Series([60.0, 100.0, 110.0])) is True
    # Under the average limit but within 10% of the second-lowest bid: not abnormally low.
    assert abnormally_low(pd.Series([60.0, 65.0, 175.0])) is False
    # More than 10% under the second but not 30% under the average: not abnormally low.
    assert abnormally_low(pd.Series([85.0, 100.0, 105.0])) is False
    assert abnormally_low(pd.Series([10.0, 100.0])) is None
    row = _compare(
        _body(_bid("a", 300_000), _bid("b", 500_000), _bid("c", 520_000)),
        [_award(value=500_000)],
    )
    assert row["bids_mean_eur"] == pytest.approx(440_000)
    assert row["lowest_abnormally_low"] is True
    row = _compare(_body(_bid("a", 400_000), _bid("b", 500_000)), [_award(value=500_000)])
    assert row["lowest_abnormally_low"] is None


def test_identical_prices_count_lots_with_two_bidders_at_one_total_price():
    bids = parse_bids(
        _body(
            _bid("a", 50_000, lot="Pjesa 1"),
            _bid("b", 50_000, lot="Pjesa 1"),
            _bid("c", 61_000, lot="Pjesa 1"),
            _bid("a", 70_000, lot="Pjesa 2"),
            _bid("b", 70_000, lot="Pjesa 2"),
            # The same price in two lots is not a shared price.
            _bid("c", 80_000, lot="Pjesa 2"),
            _bid("d", 80_000, lot="Pjesa 3"),
            # Unit prices are left out.
            _bid("a", 2.5, lot="Pjesa 4"),
            _bid("b", 2.5, lot="Pjesa 4"),
            # One bidder repeated is not two bidders.
            _bid("e", 90_000, lot="Pjesa 5"),
            _bid("e", 90_000, lot="Pjesa 5"),
        )
    )
    assert identical_prices(bids) == (2, 70_000.0, 2)
    lots, price, bidders = identical_prices(parse_bids(_body(_bid("a", 50_000), _bid("b", 51_000))))
    assert lots == 0 and price != price and bidders == 0
    three = parse_bids(_body(_bid("a", 20_000), _bid("b", 20_000), _bid("c", 20_000)))
    assert identical_prices(three) == (1, 20_000.0, 3)


def test_the_rule_holds_exactly_at_its_boundaries():
    # Exactly 20% and exactly EUR 20,000, with cents that floating point could blur.
    row = _compare(_body(_bid("a", 100_000.10), _bid("b", 120_000.12)), [_award()], 150_000)
    assert row["much_more_expensive"]
    row = _compare(_body(_bid("a", 100_000), _bid("b", 119_999.99)), [_award()], 150_000)
    assert not row["much_more_expensive"]
    # Equal lowest bids share rank 1.
    row = _compare(_body(_bid("a", 400_000), _bid("b", 400_000), _bid("c", 450_000)), [_award()])
    assert row["winner_rank"] == 1 and row["difference_eur"] == 0


def test_a_best_value_award_is_never_compared():
    """In the most economically advantageous tender a dearer bid may win lawfully."""
    two = _body(_bid("a", 400_000), _bid("b", 500_000))
    assert _compare(two, [_award()], criteria="costOnly")["status"] == "best_value_criterion"
    assert _compare(two, [_award()], criteria=None)["status"] == "best_value_criterion"


def test_tenders_that_cannot_be_compared_say_why():
    two = _body(_bid("a", 400_000), _bid("b", 500_000))
    assert _compare(two, [])["status"] == "no_award"
    assert _compare(two, [_award(), _award(uid="a")])["status"] == "several_awards"
    assert _compare(_body(_bid("b", 500_000)), [_award()])["status"] == "one_priced_bidder"
    unpriced = _body(_bid("a", None), _bid("b", 500_000))
    assert _compare(unpriced, [_award()])["status"] == "one_priced_bidder"
    twice = _body(_bid("a", 400_000), _bid("a", 410_000), _bid("b", 500_000))
    assert _compare(twice, [_award()])["status"] == "two_amounts_for_one_bidder"
    assert _compare(two, [_award(uid="z")])["status"] == "winner_not_among_bids"
    # Bids without any id never count as bidders, and never match a winner without one.
    blank = _body(_bid("", 400_000), _bid("", 500_000))
    assert _compare(blank, [_award(uid="")])["status"] == "one_priced_bidder"
    assert _compare(two, [_award(uid="")])["status"] == "winner_not_among_bids"
    # Unit prices against a total estimate are not comparable.
    unit = _body(_bid("a", 12.5), _bid("b", 14.0))
    assert _compare(unit, [_award()])["status"] == "prices_not_comparable"
    assert _compare(two, [_award()], estimate=float("nan"))["status"] == "prices_not_comparable"
    # The archive's award must be the winning bid.
    assert _compare(two, [_award(value=650_000)])["status"] == "award_differs_from_bid"


def test_one_bid_on_another_price_basis_is_left_out_not_the_whole_tender():
    # A unit-price bid and an outlier among totals: the others are still compared.
    row = _compare(
        _body(_bid("x", 14.5), _bid("a", 400_000), _bid("b", 500_000), _bid("c", 9_000_000)),
        [_award()],
    )
    assert row["status"] == COMPARED and row["bids_left_out"] == 2
    assert row["lowest_bid_eur"] == 400_000 and row["much_more_expensive"]


def test_winner_found_by_upper_case_uid_or_by_party_id_and_duplicates_dropped():
    row = _compare(_body(_bid("a", 400_000), _bid("b", 500_000)), [_award(uid="  B ")])
    assert row["status"] == COMPARED and row["winner_rank"] == 2
    repeated = _body(_bid("a", 400_000), _bid("a", 400_000), _bid("", 500_000, party_id="77"))
    award = {**_award(uid=""), "supplier_party_id": "77"}
    row = _compare(repeated, [award])
    assert row["status"] == COMPARED and row["bidders"] == 2 and row["much_more_expensive"]


def test_a_tender_with_several_lots_is_compared_lot_by_lot():
    bids = _body(
        _bid("a", 100_000, lot="Loti 1"),
        _bid("b", 105_000, lot="Loti 1"),
        _bid("a", 200_000, lot=" LOTI  2 "),
        _bid("c", 300_000, lot="Loti 2"),
        _bid("d", 50_000, lot="Loti 3"),
    )
    awards = [
        _award(uid="b", lot="Loti 1", value=105_000),
        _award(uid="c", lot="loti 2", value=300_000),
        _award(uid="d", lot="Loti 3"),  # one bidder: not compared
        _award(uid="e", lot="Loti 4"),  # no bids for this lot
    ]
    row = _compare(bids, awards, estimate=1_000_000)
    assert row["status"] == COMPARED and row["much_more_expensive"]
    assert row["lots"] == 3 and row["lots_compared"] == 2 and row["lots_listed"] == 1
    # Shown with the lot of the largest difference; a lot has no estimate of its own.
    assert row["difference_eur"] == 100_000 and pd.isna(row["lowest_vs_estimate"])
    # No lot can be matched: the tender says why.
    other = _compare(bids, [_award(lot="Loti 9")], estimate=1_000_000)
    assert other["status"] == "lots_not_matched"
    # Within a lot, a winner priced on another basis than the lowest is not compared.
    spread = _body(_bid("a", 10_000, lot="L1"), _bid("b", 90_000, lot="L1"), _bid("c", 5, lot="L2"))
    row = _compare(spread, [_award(lot="L1")], estimate=1_000_000)
    assert row["status"] == "prices_not_comparable"


def _store(tmp_path: Path, answers: dict[str, bytes | None]) -> Path:
    path = tmp_path / "bids.sqlite3"
    with closing(sqlite3.connect(path)) as connection:
        connection.executescript(SCHEMA)
        for second, (number, body) in enumerate(answers.items()):
            record(
                connection,
                {
                    "tender_number": number,
                    "endpoint": "Bid",
                    "observed_at": f"2026-11-27T18:00:{second:02d}+00:00",
                    "source_url": f"https://ocdskrpp.rks-gov.net/krppAPI/Bid?tenderNumber={number}",
                    "http_status": 200,
                    "status": "observed" if body else "observed_empty",
                    "record_count": len(json.loads(body)) if body else 0,
                    "detail": None,
                    "body": body or b"[]",
                    "response_sha256": hashlib.sha256(body or b"[]").hexdigest(),
                },
            )
    return path


def test_population_rows_count_repeat_winners_and_name_no_bidder(tmp_path):
    numbers = ["1-23-1-1-1-1", "1-23-2-1-1-1", "1-23-3-1-1-1", "1-23-4-1-1-1"]
    store = _store(
        tmp_path,
        {
            numbers[0]: _body(_bid("a", 400_000), _bid("b", 500_000)),
            numbers[1]: None,  # answered, no bid records
            numbers[3]: _body(_bid("a", 400_000), _bid("b", 500_000)),
        },
    )
    tenders = pd.DataFrame(
        {
            "ocid": [f"ocds-uhzcmx-{n}" for n in numbers],
            "estimated_value_eur": 500_000.0,
            "award_criteria": ["priceOnly", "priceOnly", "priceOnly", "costOnly"],
        }
    )
    awards = pd.DataFrame(
        [
            _award(f"ocds-uhzcmx-{numbers[0]}"),
            _award("ocds-uhzcmx-old-1", buyer="deçan"),  # an earlier win at the same buyer
            _award("ocds-uhzcmx-old-2", buyer="deçan", uid="z"),
            _award("ocds-uhzcmx-old-3", buyer="pejë"),
            _award(f"ocds-uhzcmx-{numbers[3]}"),
        ]
    )
    cases = compare_population(numbers, latest_bid_answers(store), tenders, awards, RULE)
    assert list(cases.columns) == list(CASE_COLUMNS)
    assert cases["status"].tolist() == [
        COMPARED,
        "no_bid_records",
        "no_answer",
        "best_value_criterion",
    ]
    # Three tenders with this winner at this buyer (the last one is a best-value tender).
    assert cases.loc[0, "winner_wins_at_buyer"] == 3
    assert cases.loc[0, "buyer_awarded_tenders"] == 4
    assert cases.loc[0, "lots_listed"] == 1
    assert cases["much_more_expensive"].tolist() == [True, False, False, False]
    assert not [column for column in cases.columns if "name" in column or "party" in column]
    assert "winner_uid" not in cases
    figures = summary(cases)
    assert figures["population"] == 4 and figures["answered"] == 3 and figures["compared"] == 1
    assert figures["winner_not_lowest"] == 1 and figures["much_more_expensive"] == 1
    assert figures["by_status"]["best_value_criterion"] == 1


def _published(tmp_path: Path, cases: pd.DataFrame) -> dict:
    cases.to_csv(tmp_path / "cases.csv", index=False)
    manifest = {
        "status": "bid_comparisons_not_findings",
        "gold_sha256": file_sha256(GOLD),
        "awards_sha256": file_sha256(AWARDS),
        "cases_sha256": file_sha256(tmp_path / "cases.csv"),
        "summary": {},
        "rule": RULE,
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    return manifest


def test_comparison_is_shown_only_for_its_dataset(tmp_path):
    manifest, table = load_lowest_bid_cases(tmp_path, GOLD, AWARDS)
    assert manifest == {} and table.empty
    good = pd.DataFrame(
        [
            {
                "ocid": "x",
                "status": COMPARED,
                "award_criteria": "priceOnly",
                "much_more_expensive": True,
                "lowest_bid_eur": 1.0,
                "winning_bid_eur": 2.0,
                "winner_rank": 2,
                "difference_eur": 1.0,
            }
        ]
    ).reindex(columns=list(CASE_COLUMNS))
    manifest = _published(tmp_path, good)
    assert len(load_lowest_bid_cases(tmp_path, GOLD, AWARDS)[1]) == 1
    for damage in (
        lambda m: m.update(gold_sha256="0" * 64),
        lambda m: m.update(cases_sha256="0" * 64),
        lambda m: m.update(status="findings"),
        lambda m: m.pop("rule"),
    ):
        changed = dict(manifest)
        damage(changed)
        (tmp_path / "manifest.json").write_text(json.dumps(changed))
        assert load_lowest_bid_cases(tmp_path, GOLD, AWARDS)[0] == {}
    (tmp_path / "manifest.json").write_text("{")
    assert load_lowest_bid_cases(tmp_path, GOLD, AWARDS)[0] == {}
    # A listed tender that was not compared, lacks its figures or is a best-value award.
    for change in (
        {"status": "no_answer"},
        {"winner_rank": None},
        {"award_criteria": "costOnly"},
    ):
        _published(tmp_path, good.assign(**change))
        assert load_lowest_bid_cases(tmp_path, GOLD, AWARDS)[0] == {}, change


@pytest.mark.skipif(
    not (ARTIFACT / "manifest.json").is_file() or not STORE.is_file(),
    reason="the bid comparison or its capture store is not present",
)
def test_published_comparison_rebuilds_from_the_store(tmp_path):
    from scripts.build_lowest_bid_review import build

    manifest, cases = load_lowest_bid_cases(ARTIFACT, GOLD, AWARDS)
    assert manifest, "the published comparison does not match this dataset"
    plan = json.loads(PLAN.read_text())
    assert len(cases) == plan["population_size"]
    listed = cases.loc[cases["much_more_expensive"]]
    rule = plan["rule"]
    share = rule["winning_bid_above_lowest_share_at_least"]
    assert listed["difference_share"].round(6).ge(share).all()
    assert listed["difference_eur"].ge(rule["winning_bid_above_lowest_eur_at_least"]).all()
    assert listed["winner_rank"].ge(2).all() and listed["award_criteria"].eq("priceOnly").all()
    if file_sha256(STORE) != manifest["store_sha256"]:
        pytest.skip("the store has changed since the comparison was built")
    assert build(GOLD, AWARDS, PLAN, STORE, tmp_path / "out") == manifest
