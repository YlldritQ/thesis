"""Red flags tied to published rules: each one follows its own rule and names its sources."""

from __future__ import annotations

import pandas as pd
import pytest

from procurement_review import red_flags as rf


def _tender(ocid: str, **changes) -> dict:
    row = {
        "ocid": ocid,
        "title": f"Furnizim me {ocid}",
        "procuring_entity_id": "buyer",
        "procuring_entity_name": "Komuna e Deçanit",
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
    }
    row.update(changes)
    return row


def test_value_classes_and_lawful_periods_follow_the_law():
    category = pd.Series(["goods", "services", "works", "works", "goods"])
    estimate = pd.Series([125_000.0, 124_999.0, 499_999.0, 500_000.0, 9_000.0])
    assert rf.large_value(category, estimate).tolist() == [True, False, False, True, False]
    assert rf.class_threshold(category, estimate).tolist() == [
        125_000,
        125_000,
        500_000,
        500_000,
        10_000,
    ]
    days = rf.legal_days(
        pd.Series(["standard_open", "standard_open", "price_quotation", "minimum_value"]),
        pd.Series([True, False, False, False]),
    )
    assert days["legal_days"].tolist()[:3] == [40, 20, 5]
    assert days["shortest_legal_days"].tolist()[:3] == [15, 10, 5]
    assert days.iloc[3].isna().all()


def test_short_period_needs_under_half_the_shortest_lawful_period_and_a_bid():
    tenders = pd.DataFrame(
        [
            _tender("open_short", days_tender_open=4.9, num_bidders=1),
            # Exactly half of ten days is not under half.
            _tender("open_half", days_tender_open=5.0),
            _tender("large_short", estimated_value_eur=200_000.0, days_tender_open=7.4),
            _tender("large_ok", estimated_value_eur=200_000.0, days_tender_open=7.5),
            _tender("quote_short", procedure_subtype="price_quotation", days_tender_open=2.4),
            _tender("quote_ok", procedure_subtype="price_quotation", days_tender_open=2.5),
            # Hours, not days: almost always a corrected notice; left to the source check.
            _tender("hours", days_tender_open=0.6),
            _tender("no_bid", days_tender_open=3.0, num_bidders=0, n_awards=0),
            _tender("reversed", days_tender_open=3.0, end_before_start=True),
            _tender(
                "negotiated", procedure_subtype="negotiated_without_notice", days_tender_open=1.5
            ),
        ]
    ).set_index("ocid")
    result = rf.short_period(tenders)
    assert sorted(result.index[result["short_period"]]) == [
        "large_short",
        "open_short",
        "quote_short",
    ]
    # The fact is kept for display even when the period is too short to flag.
    assert result.loc["hours", "open_days"] == pytest.approx(0.6)
    assert pd.isna(result.loc["reversed", "open_days"])


def test_far_above_estimate_needs_thirty_percent_and_ten_thousand_euro():
    reviewed = pd.DataFrame(
        {
            "comparable_award_ratio": [1.3, 1.29, 1.5, 2.0, None],
            "comparable_award_excess_eur": [15_000.0, 15_000.0, 9_999.0, 10_000.0, 50_000.0],
        }
    )
    assert rf.far_above_estimate(reviewed).tolist() == [True, False, False, True, False]


def test_no_public_call_is_a_large_negotiated_contract_without_notice():
    tenders = pd.DataFrame(
        [
            _tender(
                "big", procedure_subtype="negotiated_without_notice", estimated_value_eur=125_000
            ),
            _tender(
                "small", procedure_subtype="negotiated_without_notice", estimated_value_eur=124_999
            ),
            _tender(
                "works",
                procedure_subtype="negotiated_without_notice",
                category="works",
                estimated_value_eur=400_000,
            ),
            _tender("open", estimated_value_eur=900_000),
        ]
    ).set_index("ocid")
    assert rf.no_public_call(tenders).tolist() == [True, False, False, False]


def test_late_award_uses_the_fence_of_its_own_procedure_type():
    days = [10.0, 20.0, 30.0, 40.0, 71.0, 69.0]
    tenders = pd.DataFrame(
        [_tender(f"t{i}", days_to_first_award=d) for i, d in enumerate(days)]
        + [
            _tender("slow", days_to_first_award=300.0),
            # A period that ends before it starts makes the delay meaningless.
            _tender("reversed", days_to_first_award=400.0, end_before_start=True),
            _tender("small", days_to_first_award=200.0, estimated_value_eur=9_999.0),
            _tender("negative", days_to_first_award=-3.0),
            _tender("none", days_to_first_award=None),
            _tender("quote", procedure_subtype="price_quotation", days_to_first_award=5.0),
        ]
    ).set_index("ocid")
    fences = rf.award_fences(tenders)
    # The fence leaves out the period that ends before it starts.
    q1, q3 = pd.Series([*days, 300.0, 200.0]).quantile([0.25, 0.75])
    assert fences["standard_open"]["fence_days"] == pytest.approx(q3 + 1.5 * (q3 - q1))
    assert fences["price_quotation"]["awarded_tenders"] == 1
    result = rf.late_award(tenders, fences)
    late = sorted(result.index[result["late_award"]])
    # The small tender is over the fence but under the medium-value threshold.
    assert late == ["slow"]
    assert pd.isna(result.loc["reversed", "days_to_award"])
    assert result.loc["negative", "days_to_award"] != result.loc["negative", "days_to_award"]
    assert result.loc["t0", "typical_award_days"] == pytest.approx(
        fences["standard_open"]["median_days"]
    )


def test_split_groups_take_similar_titles_of_one_buyer_just_below_a_threshold():
    tenders = pd.DataFrame(
        [
            _tender("a1", title="Furnizim me bulona dhe tehe prerëse", estimated_value_eur=9_999.0),
            _tender(
                "a2",
                title="Furnizim me  bulona dhe tehe prerese",
                estimated_value_eur=9_850.0,
                start_date="2024-02-15T00:00:00+01:00",
            ),
            # Too late after the first tender of the group.
            _tender(
                "a3",
                title="Furnizim me bulona dhe tehe prerëse",
                estimated_value_eur=9_900.0,
                start_date="2024-04-15T00:00:00+01:00",
            ),
            # Another subject.
            _tender(
                "b1",
                title="Furnizim me material zyrtar",
                estimated_value_eur=9_950.0,
                start_date="2024-01-10T00:00:00+01:00",
            ),
            # Another buyer.
            _tender(
                "c1",
                title="Furnizim me bulona dhe tehe prerëse",
                procuring_entity_id="other",
                estimated_value_eur=9_990.0,
            ),
            # More than 2% below the threshold.
            _tender(
                "d1",
                title="Furnizim me bulona dhe tehe prerëse",
                estimated_value_eur=9_700.0,
                start_date="2024-01-05T00:00:00+01:00",
            ),
            # Republished without a bid: no contract was split.
            _tender(
                "e1",
                title="Furnizim me bulona dhe tehe prerëse",
                estimated_value_eur=9_990.0,
                start_date="2024-01-20T00:00:00+01:00",
                n_awards=0,
            ),
            # Titles alike only through the buyer's name and generic words.
            _tender(
                "f1",
                title="Nabavka telefona za potrebe Opštine Deçan",
                procuring_entity_id="north",
                procuring_entity_name="Opština Deçan",
                estimated_value_eur=9_990.0,
            ),
            _tender(
                "f2",
                title="Nabavka tonera za potrebe Opštine Deçan",
                procuring_entity_id="north",
                procuring_entity_name="Opština Deçan",
                estimated_value_eur=9_990.0,
                start_date="2024-01-03T00:00:00+01:00",
            ),
        ]
    )
    groups = rf.split_groups(tenders).set_index("ocid")
    assert sorted(groups.index) == ["a1", "a2"]
    assert groups["split_group"].eq("a1").all()
    assert groups.loc["a1", "split_group_size"] == 2
    assert groups.loc["a1", "split_group_days"] == 45
    assert groups.loc["a1", "split_group_value_eur"] == pytest.approx(19_849.0)
    assert groups.loc["a1", "split_threshold_eur"] == 10_000


def test_buyer_concentration_needs_over_forty_percent_five_tenders_and_two_wins():
    def award(ocid, supplier, value, buyer="b", date="2024-05-01"):
        return {
            "ocid": ocid,
            "procuring_entity_id": buyer,
            "supplier_uid": supplier,
            "supplier_party_id": None,
            "awarded_value_eur": value,
            "award_date": date,
        }

    awards = pd.DataFrame(
        [
            award("t1", "big", 50.0),
            award("t2", "big", 40.0),
            award("t3", "x", 5.0),
            award("t4", "y", 5.0),
            award("t5", "z", 5.0),
            # One win only, though above 40% of its buyer's value.
            award("s1", "solo", 90.0, buyer="small"),
            award("s2", "a", 2.0, buyer="small"),
            award("s3", "b", 2.0, buyer="small"),
            award("s4", "c", 2.0, buyer="small"),
            award("s5", "d", 2.0, buyer="small"),
            # Four tenders only in that year.
            award("f1", "big", 50.0, buyer="few"),
            award("f2", "big", 50.0, buyer="few"),
            award("f3", "e", 1.0, buyer="few"),
            award("f4", "g", 1.0, buyer="few"),
            # One large contract and a token second one: dominant only through the first.
            award("h1", "one", 100.0, buyer="huge"),
            award("h2", "one", 1.0, buyer="huge"),
            award("h3", "p", 10.0, buyer="huge"),
            award("h4", "q", 10.0, buyer="huge"),
            award("h5", "r", 10.0, buyer="huge"),
        ]
    )
    result = rf.buyer_concentration(awards).set_index("ocid")
    assert sorted(result.index) == ["t1", "t2"]
    assert result.loc["t1", "concentration_share"] == pytest.approx(90 / 105)
    assert result.loc["t1", "concentration_share_without_largest"] == pytest.approx(40 / 55)
    assert result.loc["t1", "concentration_year"] == 2024
    assert result.loc["t1", "concentration_supplier_tenders"] == 2
    assert result.loc["t1", "concentration_buyer_tenders"] == 5


def test_every_red_flag_names_published_sources_with_their_place():
    assert set(rf.RED_FLAGS) == set(rf.FLAG_SOURCES)
    for name, places in rf.FLAG_SOURCES.items():
        assert places, name
        for source, where in places:
            assert source in rf.SOURCES and where.strip()
    for source in rf.SOURCES.values():
        assert source["url"].startswith("https://")
        assert {"label", "title", "publisher", "year", "kind"} <= set(source)
    rules = rf.rules()
    assert rules["far_above_estimate"] == {"share_at_least": 0.3, "eur_at_least": 10_000}
    assert rules["short_period"]["open_accelerated_days"] == [10, 15]
