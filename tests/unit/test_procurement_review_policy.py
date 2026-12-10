import pandas as pd
import pytest

from procurement_review import ReviewPolicy, evaluate_tenders


def _tender(ocid: str, *, days: float = 20, estimate: float = 10_000, **fields) -> dict:
    start = pd.Timestamp("2025-01-02", tz="UTC")
    return {
        "ocid": ocid,
        "category": "goods",
        "currency": "EUR",
        "estimated_value_eur": estimate,
        "num_lots": 1,
        "num_awards": 1,
        "lots_value_sum": estimate,
        "num_bidders": 1,
        "bidder_data_observed": True,
        "procedure_subtype": "standard_open",
        "start_date": start,
        "end_date": start + pd.Timedelta(days=days),
        **fields,
    }


def _award(ocid: str, amount: float, **fields) -> dict:
    return {
        "ocid": ocid,
        "award_uid": "award-1",
        "award_lot_title": "Lot A",
        "award_lot_match_status": "exact_unique",
        "awarded_value_eur": amount,
        "awarded_currency": "EUR",
        "supplier_business_id": "example-business",
        **fields,
    }


def test_screen_distinguishes_context_short_timing_and_comparable_excess() -> None:
    tenders = pd.DataFrame(
        [
            _tender("ordinary"),
            _tender("five-percent"),
            _tender("material"),
            _tender("short", days=6, estimate=125_000),
            _tender("accelerated", days=13, estimate=125_000),
            _tender("negotiated", days=-5, procedure_subtype="negotiated_without_notice"),
            _tender("unawarded", num_awards=0),
            _tender("near-reference", days=14.5, estimate=125_000),
        ],
        index=pd.Index([19, 10, 12, 11, 8, 4, 2, 7], name="original_index"),
    )
    awards = pd.DataFrame(
        [
            _award("ordinary", 10_000),
            _award("five-percent", 10_500),
            _award("material", 10_500.01),
            _award("short", 125_000),
            _award("accelerated", 125_000),
            _award("negotiated", 9_000),
            _award("near-reference", 125_000),
        ]
    )
    result = evaluate_tenders(tenders, awards)
    pd.testing.assert_index_equal(result.index, tenders.index)
    assert result["screen_status"].tolist() == [
        "routine_screen",
        "source_check",
        "review",
        "review",
        "source_check",
        "source_check",
        "source_check",
        "source_check",
    ]
    assert result["review_priority_score"].tolist() == pytest.approx([0, 0, 0.5, 0.5, 0.4, 0, 0, 0])
    assert result.loc[11, "short_timing_points"] == pytest.approx(0.5)
    assert result.loc[4, "timing_status"] == "timing_not_comparable"
    assert "verify_negotiated_without_notice_exception" in result.loc[4, "screen_reasons"]
    assert result.loc[2, "value_status"] == "no_recorded_award"
    assert pd.isna(result.loc[2, "recorded_award_eur"])
    assert "within_timing_margin" in result.loc[7, "screen_reasons"]
    custom_policy = ReviewPolicy(single_bidder_weight=0.1, award_excess_weight=0.4)
    assert evaluate_tenders(tenders, awards, policy=custom_policy).loc[
        12, "review_priority_score"
    ] == pytest.approx(0.5)


def test_framework_mini_tender_preserves_reported_amount_for_source_check() -> None:
    tenders = pd.DataFrame(
        [
            _tender("mini-over", procedure_subtype="framework_mini_tender"),
            _tender("mini-under", procedure_subtype="framework_mini_tender", num_bidders=2),
            _tender("same-excess", num_bidders=2, title="Furnizim me korniza për syze"),
        ]
    )
    awards = pd.DataFrame(
        [_award("mini-over", 12_000), _award("mini-under", 8_000), _award("same-excess", 12_000)]
    )

    result = evaluate_tenders(tenders, awards)

    assert result["screen_status"].tolist() == ["source_check", "no_trigger", "review"]
    assert result["value_status"].tolist() == [
        "source_check_framework_price_basis",
        "framework_price_basis_not_verified",
        "comparable_material_excess",
    ]
    assert result["recorded_award_eur"].tolist() == [12_000, 8_000, 12_000]
    assert result["comparable_award_ratio"].iloc[:2].isna().all()
    assert "source_check_framework_price_basis" in result.loc[0, "screen_reasons"]


def test_documented_price_basis_only_reconciles_the_verified_release_values() -> None:
    ocid = "ocds-uhzcmx-krmc-25-4602-1-2-1"
    version = f"{ocid}-2025-05-27T00:40:41+01:00"
    tenders = pd.DataFrame(
        [
            _tender("verified", estimate=58_500, release_id=version, source_ocid=ocid),
            _tender("changed-value", estimate=58_500, release_id=version, source_ocid=ocid),
            _tender("later-version", estimate=58_500, release_id="later", source_ocid=ocid),
        ]
    )
    awards = pd.DataFrame(
        [
            _award("verified", 148_446.57),
            _award("changed-value", 148_446.58),
            _award("later-version", 148_446.57),
        ]
    )

    result = evaluate_tenders(tenders, awards)

    assert result["screen_status"].tolist() == ["routine_screen", "source_check", "review"]
    assert result.loc[0, "recorded_award_eur"] == 148_446.57
    assert result.loc[0, "comparable_award_ratio"] == 1.0
    assert result.loc[0, "verified_price_basis"] == "framework_execution_ceiling"
    assert result["verified_price_basis"].iloc[1:].isna().all()
    assert result.loc[1, "value_status"] == "source_check_framework_price_basis"


def test_official_framework_notice_takes_precedence_over_open_procedure_code() -> None:
    ocid = "ocds-uhzcmx-642-25-7252-2-2-1"
    tenders = pd.DataFrame(
        [_tender(ocid, estimate=38_000, release_id=f"{ocid}-2025-08-12T00:40:56+01:00")]
    )
    result = evaluate_tenders(tenders, pd.DataFrame([_award(ocid, 52_855.08)]))

    assert result.loc[0, "screen_status"] == "source_check"
    assert result.loc[0, "value_status"] == "source_check_framework_price_basis"
    assert result.loc[0, "verified_framework_source_url"].endswith("id=3760001")


def test_verified_estimate_revision_changes_only_the_matching_price_comparison() -> None:
    ocid = "ocds-uhzcmx-208/90500-25-8748-1-2-1"
    version = f"{ocid}-2025-09-26T00:11:47+01:00"
    tenders = pd.DataFrame(
        [
            _tender("archived", estimate=42_000, release_id=version, source_ocid=ocid),
            _tender("changed", estimate=41_000, release_id=version, source_ocid=ocid),
        ]
    )
    awards = pd.DataFrame([_award("archived", 47_500), _award("changed", 47_500)])

    result = evaluate_tenders(tenders, awards)

    assert result["screen_status"].tolist() == ["routine_screen", "review"]
    assert result.loc[0, "verified_price_estimate_eur"] == 52_000
    assert result.loc[0, "comparable_award_excess_eur"] == -4500
    assert result.loc[0, "verified_estimate_source_url"].endswith("id=3843428")
    assert pd.isna(result.loc[1, "verified_price_estimate_eur"])


def test_official_deadline_can_refute_or_confirm_the_short_window() -> None:
    extended = "ocds-uhzcmx-208/97400-25-10015-1-2-1"
    short = "ocds-uhzcmx-70030-25-3266-2-2-1"
    extension = _tender(
        extended,
        estimate=40_000,
        num_awards=0,
        release_id=f"{extended}-2025-11-03T00:42:33+01:00",
        start_date=pd.Timestamp("2025-11-02T23:42:33Z"),
        end_date=pd.Timestamp("2025-11-11T13:00:00Z"),
    )
    verified_short = _tender(
        short,
        estimate=37_000,
        num_awards=0,
        release_id=f"{short}-2025-04-21T00:36:44+01:00",
        start_date=pd.Timestamp("2025-04-20T23:36:44Z"),
        end_date=pd.Timestamp("2025-04-29T09:00:00Z"),
    )
    revised = {**verified_short, "end_date": pd.Timestamp("2025-05-01T09:00:00Z")}

    result = evaluate_tenders(pd.DataFrame([extension, verified_short, revised]), pd.DataFrame())

    assert result["screen_status"].tolist() == ["source_check", "review", "source_check"]
    assert result["observed_open_days"].iloc[:2].tolist() == [10, 8]
    assert "verified_published_window_below_reference" in result.loc[1, "screen_reasons"]
    assert pd.isna(result.loc[2, "verified_timing_source_url"])


def test_award_amount_counts_once_and_scope_must_cover_distinct_lots() -> None:
    tenders = pd.DataFrame(
        [
            _tender("consortium"),
            _tender("ambiguous"),
            _tender("partial", num_lots=2),
            _tender(
                "concentrated", estimate=125_000, days=40, num_lots=2, num_awards=2, num_bidders=3
            ),
            _tender("one-bidder", estimate=125_000, days=40, num_lots=2, num_awards=2),
        ]
    )
    awards = pd.DataFrame(
        [
            _award("consortium", 9_000),
            _award("consortium", 9_000, supplier_business_id="partner-business"),
            _award("ambiguous", 15_000, award_lot_match_status="exact_ambiguous"),
            _award("partial", 15_000),
            _award("concentrated", 45_000),
            _award("concentrated", 65_000, award_uid="award-2", award_lot_title="Lot B"),
            _award("one-bidder", 45_000),
            _award("one-bidder", 65_000, award_uid="award-2", award_lot_title="Lot B"),
        ]
    )
    result = evaluate_tenders(tenders, awards)
    assert result["recorded_award_eur"].tolist() == [9_000, 15_000, 15_000, 110_000, 110_000]
    assert result["value_status"].tolist() == [
        "comparable_at_or_below_estimate",
        "source_check_lot_scope",
        "source_check_lot_scope",
        "comparable_at_or_below_estimate",
        "comparable_at_or_below_estimate",
    ]
    assert result["multi_bidder_concentration_points"].tolist() == [0, 0, 0, 0.25, 0]
    assert result["screen_status"].tolist() == [
        "routine_screen",
        "source_check",
        "source_check",
        "source_check",
        "routine_screen",
    ]
