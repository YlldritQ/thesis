"""Transparent review priorities from the published tender and award fields.

Timing comparators refer to the ordinary and accelerated open-procedure
reference periods. The extract does not establish the applicable legal clock,
exceptions, or comparable scope beyond the fields checked here.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from thesis.domain.features import supplier_source_identity_key
from thesis.domain.procedures import (
    FRAMEWORK_MINI_TENDER,
    NEGOTIATED_WITHOUT_NOTICE,
    STANDARD_OPEN,
    classify_procedure_series,
)
from thesis.lineage import file_sha256

from . import verified_sources

_LARGE_VALUE = {"goods": 125_000, "services": 125_000, "works": 500_000}
_SOURCE_FIELDS = [
    "release_id",
    "ocid",
    "snapshot_estimate_eur",
    "snapshot_award_eur",
    "comparable_amount_eur",
    "comparable_estimate_eur",
    "basis",
    "source_url",
    "estimate_source_url",
    "snapshot_start_date",
    "snapshot_end_date",
    "published_date",
    "deadline_date",
    "deadline_source_url",
    "framework_source_url",
]
_TENDER_COLUMNS = {
    "ocid",
    "category",
    "currency",
    "estimated_value_eur",
    "num_lots",
    "lots_value_sum",
    "num_bidders",
    "bidder_data_observed",
    "start_date",
    "end_date",
}
_AWARD_COLUMNS = {
    "ocid",
    "award_lot_title",
    "award_lot_match_status",
    "awarded_value_eur",
    "awarded_currency",
}
_AWARD_SUMMARY_COLUMNS = [
    "award_count",
    "usable_amounts",
    "recorded_award_eur",
    "unique_lot_links",
    "matched_lot_count",
    "dominant_supplier_share",
]


@dataclass(frozen=True)
class ReviewPolicy:
    """Weights for review ordering, expressed as points rather than probabilities."""

    single_bidder_weight: float = 0.0
    award_excess_weight: float = 0.50
    very_short_timing_weight: float = 0.50
    below_accelerated_timing_weight: float = 0.40
    accelerated_timing_margin_days: float = 1.0
    multi_bidder_concentration_weight: float = 0.25
    review_threshold: float = 0.50
    verified_short_timing_weight: float = 0.50

    def __post_init__(self) -> None:
        weights = (
            self.single_bidder_weight,
            self.award_excess_weight,
            self.very_short_timing_weight,
            self.verified_short_timing_weight,
            self.below_accelerated_timing_weight,
            self.multi_bidder_concentration_weight,
        )
        if not all(np.isfinite(weight) and 0 <= weight <= 1 for weight in weights):
            raise ValueError("Review weights must be finite and between zero and one.")
        if not np.isfinite(self.review_threshold) or not 0 < self.review_threshold <= 1:
            raise ValueError(
                "The review threshold must be finite and greater than zero, up to one."
            )
        if (
            not np.isfinite(self.accelerated_timing_margin_days)
            or self.accelerated_timing_margin_days < 0
        ):
            raise ValueError("The timing margin must be finite and nonnegative.")
        if (
            max(self.single_bidder_weight, self.multi_bidder_concentration_weight)
            >= self.review_threshold
        ):
            raise ValueError("Competition context alone must stay below the review threshold.")


def _number(values: pd.Series) -> pd.Series:
    return pd.to_numeric(values, errors="coerce").astype(float)


def _text(frame: pd.DataFrame, column: str) -> pd.Series:
    if column not in frame:
        return pd.Series("", index=frame.index, dtype="string")
    return frame[column].astype("string").fillna("").str.strip()


def policy_fingerprint() -> str:
    """Identify both the rule implementation and the document corrections."""
    hashes = f"{file_sha256(Path(__file__))}:{file_sha256(Path(verified_sources.__file__))}"
    return hashlib.sha256(hashes.encode()).hexdigest()


def _matching_source_evidence(frame: pd.DataFrame, estimate: pd.Series) -> pd.DataFrame:
    evidence = pd.DataFrame.from_records(
        verified_sources.VERIFIED_SOURCES, columns=_SOURCE_FIELDS
    ).set_index("release_id", verify_integrity=True)
    matched = evidence.reindex(_text(frame, "release_id").to_numpy())
    matched.index = frame.index
    original_ocid = frame.get("source_ocid", frame["ocid"])
    same_estimate = _number(matched["snapshot_estimate_eur"]).sub(estimate).abs().lt(0.005)
    return matched.where(matched["ocid"].eq(original_ocid) & same_estimate)


def _award_summary(awards: pd.DataFrame) -> pd.DataFrame:
    """Count each recorded award once even when Silver contains several suppliers."""
    if awards.empty:
        return pd.DataFrame(columns=_AWARD_SUMMARY_COLUMNS, index=pd.Index([], name="ocid"))

    amount = _number(awards["awarded_value_eur"])
    uid = _text(awards, "award_uid")
    award_id = _text(awards, "award_id")
    key = ("uid:" + uid).where(uid.ne(""), ("id:" + award_id).where(award_id.ne(""), ""))
    title = _text(awards, "award_lot_title")
    supplier = supplier_source_identity_key(awards)
    rows = pd.DataFrame(
        {
            "ocid": awards["ocid"],
            "key": key,
            "amount": amount,
            "amount_valid": amount.gt(0)
            & np.isfinite(amount)
            & _text(awards, "awarded_currency").str.upper().eq("EUR")
            & key.ne(""),
            "title": title,
            "lot_valid": title.ne("") & _text(awards, "award_lot_match_status").eq("exact_unique"),
            "supplier": supplier,
            "supplier_known": supplier.notna(),
        }
    )
    per_award = rows.groupby(["ocid", "key"], sort=False).agg(
        award_amount=("amount", "min"),
        award_amount_max=("amount", "max"),
        amount_valid=("amount_valid", "all"),
        title=("title", "first"),
        title_count=("title", "nunique"),
        lot_valid=("lot_valid", "all"),
        supplier=("supplier", "first"),
        supplier_count=("supplier", "nunique"),
        supplier_known=("supplier_known", "all"),
    )
    per_award["amount_valid"] &= per_award["award_amount"].eq(per_award["award_amount_max"])
    per_award["lot_valid"] &= per_award["title_count"].eq(1)
    per_award["supplier_known"] &= per_award["supplier_count"].eq(1)
    summary = per_award.groupby(level="ocid", sort=False).agg(
        award_count=("award_amount", "size"),
        usable_amounts=("amount_valid", "all"),
        recorded_award_eur=("award_amount", "sum"),
        unique_lot_links=("lot_valid", "all"),
        matched_lot_count=("title", "nunique"),
        all_suppliers_known=("supplier_known", "all"),
    )
    summary["recorded_award_eur"] = summary["recorded_award_eur"].where(
        summary["usable_amounts"] & np.isfinite(summary["recorded_award_eur"])
    )
    recipient_totals = (
        per_award.loc[per_award["supplier_known"]]
        .groupby(["ocid", "supplier"], sort=False)["award_amount"]
        .sum()
    )
    top_recipient = recipient_totals.groupby(level="ocid").max()
    summary["dominant_supplier_share"] = (top_recipient / summary["recorded_award_eur"]).where(
        summary["all_suppliers_known"]
    )
    return summary[_AWARD_SUMMARY_COLUMNS]


def evaluate_tenders(
    tenders: pd.DataFrame,
    awards: pd.DataFrame,
    *,
    policy: ReviewPolicy = ReviewPolicy(),
) -> pd.DataFrame:
    """Return one screening row per tender, preserving its index and row order.

    Accepts canonical Silver tenders or their Gold projection, and Silver
    awards. Uses source lot links, one amount per recorded award, and complete
    lot coverage to support the value comparison. A single explicitly matched
    lot can use the tender estimate when the lot estimate is absent. Multiple
    lots require their published total to agree with the tender estimate. A
    framework mini-tender does not establish a common price basis on its own.

    The score is capped at one. A ``routine_screen`` result indicates one
    recorded bidder with no excess in the comparable values and an observed
    duration at least as long as the ordinary reference. ``source_check``
    identifies context or source gaps that need separate verification.
    """
    missing = _TENDER_COLUMNS - set(tenders)
    if missing:
        raise ValueError(f"Tender columns missing: {', '.join(sorted(missing))}.")
    if not awards.empty:
        missing = _AWARD_COLUMNS - set(awards)
        if missing:
            raise ValueError(f"Award columns missing: {', '.join(sorted(missing))}.")
        if not {"award_uid", "award_id"} & set(awards):
            raise ValueError("Awards require award_uid or award_id.")

    frame = tenders.reset_index(drop=True)
    if _text(frame, "ocid").eq("").any():
        raise ValueError("Each tender must have a published OCID.")
    related = awards.loc[awards["ocid"].isin(frame["ocid"])] if not awards.empty else awards
    summary = _award_summary(related).reindex(frame["ocid"])
    summary.index = frame.index
    award_count = _number(summary["award_count"]).fillna(0)
    recorded_award = _number(summary["recorded_award_eur"])
    largest_supplier = _number(summary["dominant_supplier_share"])
    has_award = award_count.gt(0)
    expected_count = _number(frame["num_awards"]) if "num_awards" in frame else award_count
    no_award = ~has_award & ~expected_count.gt(0)
    subtype = frame.get("procedure_subtype")
    if subtype is None:
        subtype = classify_procedure_series(frame)
    framework_mini = subtype.eq(FRAMEWORK_MINI_TENDER).fillna(False).to_numpy(dtype=bool)

    estimate = _number(frame["estimated_value_eur"])
    estimate_valid = (
        estimate.gt(0) & np.isfinite(estimate) & _text(frame, "currency").str.upper().eq("EUR")
    )
    lot_count = _number(frame["num_lots"])
    lot_total = _number(frame["lots_value_sum"])
    lot_totals_agree = np.isclose(lot_total, estimate, rtol=0, atol=0.01)
    valid_scope = (
        lot_count.gt(0)
        & lot_count.eq(award_count)
        & lot_count.eq(_number(summary["matched_lot_count"]))
        & summary["unique_lot_links"].eq(True)
        & (expected_count.isna() | expected_count.eq(award_count))
        & (lot_totals_agree | (lot_count.eq(1) & frame["lots_value_sum"].isna()))
    )
    if "LOT_VALUE_MISMATCH" in frame:
        valid_scope &= ~frame["LOT_VALUE_MISMATCH"].eq(True).fillna(False)
    valid_award_amount = recorded_award.gt(0) & np.isfinite(recorded_award)
    sources = _matching_source_evidence(frame, estimate)
    same_award = _number(sources["snapshot_award_eur"]).sub(recorded_award).abs().lt(0.005)
    verified = sources[
        [
            "comparable_amount_eur",
            "comparable_estimate_eur",
            "basis",
            "source_url",
            "estimate_source_url",
        ]
    ].where(same_award)
    comparison_value = verified["comparable_amount_eur"].fillna(recorded_award)
    published_estimate = _number(verified["comparable_estimate_eur"])
    published_estimate = published_estimate.where(
        published_estimate.gt(0) & verified["estimate_source_url"].notna()
    )
    comparison_estimate = published_estimate.fillna(estimate)
    documented_framework = sources["framework_source_url"].notna()
    unknown_framework_basis = (framework_mini | documented_framework) & verified["basis"].isna()
    ratio = comparison_value.div(comparison_estimate.where(estimate_valid))
    plausible = ratio.between(0.5, 4)
    comparable = (
        valid_award_amount & estimate_valid & valid_scope & plausible & ~unknown_framework_basis
    )
    excess = comparison_value.sub(comparison_estimate)
    above = excess.gt(0) & ~np.isclose(excess, 0, rtol=0, atol=1e-8)
    material = (
        comparable
        & ratio.gt(1.05)
        & ~np.isclose(ratio, 1.05, rtol=0, atol=1e-12)
        & excess.gt(100)
        & ~np.isclose(excess, 100, rtol=0, atol=1e-8)
    )
    value_status = pd.Series(
        np.select(
            [
                no_award,
                ~estimate_valid,
                ~valid_award_amount,
                ~valid_scope,
                ~plausible,
                unknown_framework_basis & above,
                unknown_framework_basis,
                material,
                above,
            ],
            [
                "no_recorded_award",
                "source_check_estimate",
                "source_check_award_amount",
                "source_check_lot_scope",
                "source_check_implausible_ratio",
                "source_check_framework_price_basis",
                "framework_price_basis_not_verified",
                "comparable_material_excess",
                "comparable_small_excess",
            ],
            default="comparable_at_or_below_estimate",
        ),
        index=frame.index,
    )

    standard_open = subtype.eq(STANDARD_OPEN).fillna(False)
    negotiated = subtype.eq(NEGOTIATED_WITHOUT_NOTICE).fillna(False)
    large_limit = frame["category"].map(_LARGE_VALUE)
    has_timing_reference = (
        standard_open & estimate_valid & estimate.ge(10_000) & large_limit.notna()
    )
    large = estimate.ge(large_limit)
    ordinary = pd.Series(np.where(large, 40.0, 20.0), index=frame.index).where(has_timing_reference)
    accelerated = pd.Series(np.where(large, 15.0, 10.0), index=frame.index).where(
        has_timing_reference
    )
    start = pd.to_datetime(frame["start_date"], errors="coerce", utc=True)
    end = pd.to_datetime(frame["end_date"], errors="coerce", utc=True)
    snapshot_days = (end - start).dt.total_seconds().div(86_400)
    same_start = start.eq(pd.to_datetime(sources["snapshot_start_date"], utc=True))
    same_end = end.eq(pd.to_datetime(sources["snapshot_end_date"], utc=True))
    published = pd.to_datetime(sources["published_date"])
    deadline = pd.to_datetime(sources["deadline_date"])
    verified_days = (deadline - published).dt.days.where(
        same_start & same_end & deadline.ge(published) & sources["deadline_source_url"].notna()
    )
    days = verified_days.fillna(snapshot_days)
    valid_timing = has_timing_reference & days.ge(0)
    very_short = valid_timing & days.lt(7)
    below_accelerated = valid_timing & ~very_short & days.lt(accelerated)
    verified_short = below_accelerated & verified_days.notna()
    materially_short = (
        below_accelerated
        & ~verified_short
        & days.lt(accelerated - policy.accelerated_timing_margin_days)
    )
    ordinary_observed = valid_timing & days.ge(ordinary)
    timing_status = pd.Series(
        np.select(
            [
                ~standard_open,
                days.isna(),
                days.lt(0),
                ~has_timing_reference,
                very_short,
                below_accelerated,
                ordinary_observed,
            ],
            [
                "timing_not_comparable",
                "missing_timing",
                "invalid_timing",
                "open_value_not_comparable",
                "very_short_open",
                "below_accelerated_reference",
                "at_or_above_ordinary_reference",
            ],
            default="between_references",
        ),
        index=frame.index,
    )

    bidders = _number(frame["num_bidders"])
    observed = frame["bidder_data_observed"].eq(True).fillna(False) & np.isfinite(bidders)
    single = observed & bidders.eq(1)
    concentration = (
        observed
        & bidders.ge(2)
        & bidders.eq(bidders.round())
        & comparable
        & estimate.ge(100_000)
        & lot_count.gt(1)
        & largest_supplier.ge(0.95)
    )
    result = pd.DataFrame(
        {
            "single_bidder_points": single.astype(float) * policy.single_bidder_weight,
            "award_excess_points": material.astype(float) * policy.award_excess_weight,
            "short_timing_points": very_short.astype(float) * policy.very_short_timing_weight
            + verified_short.astype(float) * policy.verified_short_timing_weight
            + materially_short.astype(float) * policy.below_accelerated_timing_weight,
            "multi_bidder_concentration_points": concentration.astype(float)
            * policy.multi_bidder_concentration_weight,
        },
        index=frame.index,
    )
    score = result.sum(axis=1).clip(upper=1.0)
    routine = single & comparable & ~above & ordinary_observed
    value_check = value_status.str.startswith("source_check_") | value_status.eq(
        "comparable_small_excess"
    )
    timing_check = standard_open & ~ordinary_observed
    source_check = single | concentration | negotiated | material | value_check | timing_check
    result["review_priority_score"] = score
    result["screen_status"] = np.select(
        [score.ge(policy.review_threshold), routine, source_check],
        ["review", "routine_screen", "source_check"],
        default="no_trigger",
    )
    result["timing_status"] = timing_status
    result["value_status"] = value_status
    result["recorded_award_eur"] = recorded_award
    result["verified_price_amount_eur"] = verified["comparable_amount_eur"]
    result["verified_price_estimate_eur"] = published_estimate
    result["verified_estimate_source_url"] = verified["estimate_source_url"].where(
        published_estimate.notna()
    )
    result["verified_price_basis"] = verified["basis"]
    result["verified_price_source_url"] = verified["source_url"]
    result["verified_framework_source_url"] = sources["framework_source_url"]
    result["comparable_award_ratio"] = ratio.where(comparable)
    result["comparable_award_excess_eur"] = excess.where(comparable)
    result["observed_open_days"] = days.where(standard_open & days.ge(0))
    result["snapshot_open_days"] = snapshot_days.where(verified_days.notna())
    result["verified_timing_source_url"] = sources["deadline_source_url"].where(
        verified_days.notna()
    )
    result["ordinary_open_reference_days"] = ordinary
    result["accelerated_open_reference_days"] = accelerated
    result["dominant_supplier_share"] = largest_supplier.where(valid_scope)
    result["has_observed_single_bidder"] = single
    result["has_multi_bidder_concentration"] = concentration

    reasons = {
        "recorded_single_bidder": single,
        "comparable_material_excess": material,
        "very_short_open": very_short,
        "below_accelerated_reference": below_accelerated,
        "within_timing_margin": below_accelerated & ~materially_short & ~verified_short,
        "verified_published_window_below_reference": verified_short,
        "multi_bidder_concentration": concentration,
        "ordinary_time_and_no_award_excess": routine,
        "verify_negotiated_without_notice_exception": negotiated,
        "official_price_basis_verified": verified["basis"].notna(),
    }
    for status in (
        "no_recorded_award",
        "comparable_small_excess",
        "source_check_estimate",
        "source_check_award_amount",
        "source_check_lot_scope",
        "source_check_implausible_ratio",
        "source_check_framework_price_basis",
    ):
        reasons[status] = value_status.eq(status) & (single | ~no_award)
    for status in (
        "missing_timing",
        "invalid_timing",
        "open_value_not_comparable",
        "between_references",
        "timing_not_comparable",
    ):
        reasons[status] = timing_status.eq(status) & (single | standard_open)
    reason_matrix = pd.DataFrame(reasons, index=frame.index)
    result["screen_reasons"] = [
        tuple(code for code, present in zip(reasons, row) if present)
        for row in reason_matrix.to_numpy(dtype=bool)
    ]
    result.index = tenders.index
    return result
