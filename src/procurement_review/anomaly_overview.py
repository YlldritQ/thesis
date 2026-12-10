"""One table of flagged tenders for a reader or a system that builds on the project.

Two kinds of signal are gathered here and none is fitted or re-scored:

* red flags (:mod:`procurement_review.red_flags`), recorded facts checked against a
  rule that a law, a regulator or an international body publishes; each flag
  names its sources. ``one_bidder_at_estimate`` comes from the one-bidder case
  list (:mod:`procurement_review.competition`), ``expensive_bid_won`` and
  ``identical_bids`` from the official bid records
  (:mod:`procurement_review.lowest_bid`); those two cover only the tenders whose
  bids were compared and are left out without that artifact;
* statistical signals: ``likely_complaint`` (the complaint ranker's list with the
  fewest errors) and ``unusual_for_models`` (enough unsupervised detectors place
  the tender among the most unusual). No published rule stands behind them.

A signal is a reason to open the tender file. It is never a finding.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from procurement_review import red_flags
from procurement_review.policy import policy_fingerprint
from thesis.lineage import file_sha256

RED_FLAGS = red_flags.RED_FLAGS
STATISTICAL = ("likely_complaint", "unusual_for_models")
SIGNALS = (*RED_FLAGS, *STATISTICAL)
# The bid comparison is its own artifact; every build can compute the other signals.
BID_SIGNALS = ("expensive_bid_won", "identical_bids")
ALWAYS_AVAILABLE = tuple(name for name in SIGNALS if name not in BID_SIGNALS)
STATUS = "signals_for_review_not_findings"
SCHEMA_VERSION = 3
FACTS = (
    "year",
    "estimated_value_eur",
    "awarded_eur",
    "price_share",
    "excess_eur",
    "num_bidders",
    "suppliers",
    "complaints_registered",
    "open_days",
    "legal_days",
    "shortest_legal_days",
    "days_to_award",
    "award_fence_days",
    "typical_award_days",
    "split_group",
    "split_group_size",
    "split_group_days",
    "split_group_value_eur",
    "split_threshold_eur",
    "concentration_share",
    "concentration_share_without_largest",
    "concentration_year",
    "concentration_supplier_tenders",
    "concentration_buyer_tenders",
    "complaint_score",
    "models_agreeing",
    "bids_compared",
    "lots_compared",
    "lowest_bid_eur",
    "second_lowest_bid_eur",
    "winning_bid_eur",
    "winner_rank",
    "bid_difference_eur",
    "bid_difference_share",
    "lowest_bid_vs_estimate",
    "bids_mean_eur",
    "bids_left_out",
    "lowest_abnormally_low",
    "winner_wins_at_buyer",
    "buyer_awarded_tenders",
    "identical_price_lots",
    "identical_price_eur",
    "identical_price_bidders",
)
BID_FACTS = {
    "bids_compared": "bidders",
    "lots_compared": "lots_compared",
    "lowest_bid_eur": "lowest_bid_eur",
    "second_lowest_bid_eur": "second_lowest_bid_eur",
    "winning_bid_eur": "winning_bid_eur",
    "winner_rank": "winner_rank",
    "bid_difference_eur": "difference_eur",
    "bid_difference_share": "difference_share",
    "lowest_bid_vs_estimate": "lowest_vs_estimate",
    "bids_mean_eur": "bids_mean_eur",
    "bids_left_out": "bids_left_out",
    "lowest_abnormally_low": "lowest_abnormally_low",
    "winner_wins_at_buyer": "winner_wins_at_buyer",
    "buyer_awarded_tenders": "buyer_awarded_tenders",
}
# Identical prices are found in every answered tender, compared or not.
ANY_BID_FACTS = {
    "identical_price_lots": "identical_price_lots",
    "identical_price_eur": "identical_price_eur",
    "identical_price_bidders": "identical_price_bidders",
}
COUNT_FACTS = (
    "year",
    "num_bidders",
    "suppliers",
    "complaints_registered",
    "split_group_size",
    "split_group_days",
    "concentration_year",
    "concentration_supplier_tenders",
    "concentration_buyer_tenders",
    "models_agreeing",
    "bids_compared",
    "lots_compared",
    "winner_rank",
    "winner_wins_at_buyer",
    "buyer_awarded_tenders",
    "bids_left_out",
    "identical_price_lots",
    "identical_price_bidders",
)
COLUMNS = ("ocid", *SIGNALS, "red_flags", "signals", *FACTS, "notice_url")
# The figures a tender with each signal must carry for the page to explain it.
NEEDED = {
    "expensive_bid_won": [
        "bids_compared",
        "lowest_bid_eur",
        "winning_bid_eur",
        "winner_rank",
        "bid_difference_eur",
        "bid_difference_share",
    ],
    "one_bidder_at_estimate": ["price_share"],
    "short_period": ["open_days", "shortest_legal_days"],
    "far_above_estimate": ["awarded_eur", "estimated_value_eur", "excess_eur"],
    "late_award": ["days_to_award", "award_fence_days", "typical_award_days"],
    "split_below_threshold": ["split_group_size", "split_group_value_eur", "split_threshold_eur"],
    "identical_bids": ["identical_price_lots", "identical_price_eur", "identical_price_bidders"],
    "buyer_concentration": [
        "concentration_share",
        "concentration_share_without_largest",
        "concentration_year",
    ],
}


def usable_notice(url: object) -> str:
    """The notice link, or "" when the archive gives no document number."""
    text = str(url or "").strip()
    return "" if not text.startswith("https://") or text.endswith("id=") else text


def tender_facts(
    tenders: pd.DataFrame,
    awards: pd.DataFrame,
    one_bidder_cases: pd.Index,
    complaint_scores: pd.Series,
    complaint_cutoff: float,
    bid_cases: pd.DataFrame | None = None,
    complaints: pd.Series | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Every tender's signals and facts, indexed by OCID, and the award-delay fences.

    ``tenders`` is the gold table joined with the review policy columns;
    ``complaint_scores`` is indexed by OCID; ``bid_cases`` is the bid comparison
    indexed by OCID, or None when it is not available; ``complaints`` counts the
    complaints registered at the review body per OCID, missing outside its coverage.
    """
    rows = tenders.set_index("ocid", verify_integrity=True)
    out = pd.DataFrame(index=rows.index)
    period = red_flags.short_period(rows)
    fences = red_flags.award_fences(rows)
    delay = red_flags.late_award(rows, fences)
    split = red_flags.split_groups(tenders).set_index("ocid")
    concentrated = red_flags.buyer_concentration(awards).set_index("ocid")
    compared = bid_cases.loc[bid_cases["status"].eq("compared")] if bid_cases is not None else None

    if compared is None:
        out["expensive_bid_won"] = False
    else:
        listed = compared.index[compared["much_more_expensive"].eq(True)]
        out["expensive_bid_won"] = out.index.isin(listed)
    out["short_period"] = period["short_period"]
    out["far_above_estimate"] = red_flags.far_above_estimate(rows)
    out["no_public_call"] = red_flags.no_public_call(rows)
    out["late_award"] = delay["late_award"]
    out["one_bidder_at_estimate"] = out.index.isin(one_bidder_cases)
    out["split_below_threshold"] = out.index.isin(split.index)
    if bid_cases is None:
        out["identical_bids"] = False
    else:
        lots = pd.to_numeric(bid_cases["identical_price_lots"], errors="coerce")
        out["identical_bids"] = out.index.isin(bid_cases.index[lots.gt(0)])
    out["buyer_concentration"] = out.index.isin(concentrated.index)
    # A tender without a model score is never on the complaint list.
    out["likely_complaint"] = complaint_scores.reindex(out.index).ge(complaint_cutoff)
    out["unusual_for_models"] = rows["high_confidence"].eq(1)
    out[list(SIGNALS)] = out[list(SIGNALS)].fillna(False).astype(bool)

    verified = pd.to_numeric(rows["verified_price_amount_eur"], errors="coerce").astype(float)
    out["year"] = rows["year"]
    out["estimated_value_eur"] = rows["estimated_value_eur"].astype(float)
    out["awarded_eur"] = verified.where(verified.notna(), rows["recorded_award_eur"].astype(float))
    out["price_share"] = rows["comparable_award_ratio"].astype(float)
    out["excess_eur"] = rows["comparable_award_excess_eur"].astype(float)
    out["num_bidders"] = rows["num_bidders"]
    out["suppliers"] = rows["n_supplier_identities"]
    out["complaints_registered"] = (
        complaints.reindex(out.index) if complaints is not None else pd.NA
    )
    for column in ("open_days", "legal_days", "shortest_legal_days"):
        out[column] = period[column].astype(float)
    for column in ("days_to_award", "award_fence_days", "typical_award_days"):
        out[column] = delay[column].astype(float)
    for column in split.columns:
        out[column] = split[column].reindex(out.index)
    for column in concentrated.columns:
        out[column] = concentrated[column].reindex(out.index)
    out["complaint_score"] = complaint_scores.reindex(out.index).astype(float)
    out["models_agreeing"] = rows["model_agreement_count"]
    # Bid figures only for compared tenders; the comparison names no bidder.
    for table, columns in ((compared, BID_FACTS), (bid_cases, ANY_BID_FACTS)):
        for column, source in columns.items():
            present = table is not None and source in table
            out[column] = table[source].reindex(out.index) if present else pd.NA
    for column in FACTS:
        if column in COUNT_FACTS:
            out[column] = pd.to_numeric(out[column], errors="coerce").round().astype("Int64")
        elif column == "lowest_abnormally_low":
            out[column] = out[column].astype("boolean")
        elif column != "split_group":
            out[column] = pd.to_numeric(out[column], errors="coerce").astype(float)
    out["split_group"] = out["split_group"].astype("string")
    out["red_flags"] = out[list(RED_FLAGS)].sum(axis=1).astype(int)
    out["signals"] = out[list(SIGNALS)].sum(axis=1).astype(int)
    return out, fences


def build_overview(
    tenders: pd.DataFrame,
    awards: pd.DataFrame,
    one_bidder_cases: pd.Index,
    complaint_scores: pd.Series,
    complaint_cutoff: float,
    bid_cases: pd.DataFrame | None = None,
    complaints: pd.Series | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Every tender with at least one signal, with its facts, and the award-delay fences."""
    facts, fences = tender_facts(
        tenders, awards, one_bidder_cases, complaint_scores, complaint_cutoff, bid_cases, complaints
    )
    out = facts.loc[facts["signals"].gt(0)].copy()
    out["notice_url"] = ""
    table = out.reset_index()[list(COLUMNS)].sort_values("ocid").reset_index(drop=True)
    return table, fences


def counts(overview: pd.DataFrame) -> dict:
    """How many tenders and how much estimated value each signal covers."""
    result = {}
    for name in SIGNALS:
        chosen = overview.loc[overview[name]]
        result[name] = {
            "tenders": len(chosen),
            "estimated_value_eur": float(chosen["estimated_value_eur"].sum()),
        }
    flagged = overview.loc[overview["red_flags"].gt(0)]
    result["any_red_flag"] = {
        "tenders": len(flagged),
        "estimated_value_eur": float(flagged["estimated_value_eur"].sum()),
        "by_number_of_red_flags": {
            str(int(k)): int(v) for k, v in flagged["red_flags"].value_counts().sort_index().items()
        },
    }
    result["any"] = {
        "tenders": len(overview),
        "estimated_value_eur": float(overview["estimated_value_eur"].sum()),
        "by_number_of_signals": {
            str(int(k)): int(v) for k, v in overview["signals"].value_counts().sort_index().items()
        },
    }
    return result


def _number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value


def _numbers(record: object, names: tuple[str, ...]) -> bool:
    return isinstance(record, dict) and all(_number(record.get(name)) for name in names)


def _has_page_figures(manifest: dict) -> bool:
    """Whether the manifest carries every figure the pages quote beside the signals."""
    figures, evidence = manifest.get("counts"), manifest.get("evidence")
    if not isinstance(figures, dict) or not isinstance(evidence, dict):
        return False
    if not all(_numbers(figures.get(name), ("tenders",)) for name in (*SIGNALS, "any")):
        return False
    if not _numbers(figures.get("any_red_flag"), ("tenders",)):
        return False
    available = manifest.get("available_signals")
    if (
        not isinstance(available, list)
        or not set(ALWAYS_AVAILABLE).issubset(available)
        or not set(available).issubset(SIGNALS)
    ):
        return False
    if set(BID_SIGNALS) & set(available) and not _numbers(
        evidence.get("bid_comparison"),
        (
            "population",
            "compared",
            "winner_not_lowest",
            "much_more_expensive",
            "share_at_least",
            "eur_at_least",
            "listed_lowest_not_abnormally_low",
            "listed_lowest_abnormally_low",
            "listed_fewer_than_three_bids",
            "tenders_with_identical_prices",
        ),
    ):
        return False
    fences = evidence.get("award_fences")
    if not isinstance(fences, dict) or not all(
        _numbers(fence, ("fence_days", "median_days", "awarded_tenders"))
        for fence in fences.values()
    ):
        return False
    if not _numbers(
        evidence.get("complaint_list_2025"),
        (
            "selected",
            "with_complaint",
            "share_with_complaint",
            "share_of_all_tenders_with_complaint",
        ),
    ) or not _numbers(evidence, ("works_price_share_one_bidder", "works_price_share_six_or_more")):
        return False
    families = manifest.get("detector_families")
    return (
        isinstance(families, list)
        and bool(families)
        and _number(manifest.get("complaint_cutoff"))
        and isinstance(manifest.get("models_needed"), int)
    )


def load_anomaly_overview(directory: Path, gold: Path, awards: Path) -> tuple[dict, pd.DataFrame]:
    """The published overview, only for the dataset and review policy it was built with."""
    manifest_path, table_path = directory / "manifest.json", directory / "tenders.csv"
    if not manifest_path.is_file() or not table_path.is_file():
        return {}, pd.DataFrame()
    try:
        manifest = json.loads(manifest_path.read_text())
    except ValueError:
        return {}, pd.DataFrame()
    if not isinstance(manifest, dict):
        return {}, pd.DataFrame()
    for name, path in (("gold", gold), ("awards", awards), ("tenders", table_path)):
        if manifest.get(f"{name}_sha256") != file_sha256(path):
            return {}, pd.DataFrame()
    if manifest.get("schema_version") != SCHEMA_VERSION or manifest.get("status") != STATUS:
        return {}, pd.DataFrame()
    if manifest.get("policy_fingerprint") != policy_fingerprint():
        return {}, pd.DataFrame()
    if not _has_page_figures(manifest):
        return {}, pd.DataFrame()
    table = pd.read_csv(
        table_path, keep_default_na=False, na_values=[""], dtype={"split_group": "string"}
    )
    if not set(COLUMNS).issubset(table) or table["ocid"].duplicated().any():
        raise ValueError("Invalid anomaly overview")
    for name in SIGNALS:
        if not table[name].isin([True, False]).all():
            raise ValueError("Signals must be explicit booleans")
        table[name] = table[name].astype(bool)
    if not table[list(SIGNALS)].any(axis=1).all():
        raise ValueError("Every listed tender needs at least one signal")
    if not table["red_flags"].eq(table[list(RED_FLAGS)].sum(axis=1)).all():
        raise ValueError("The red-flag count disagrees with the flags")
    for name in set(SIGNALS) - set(manifest["available_signals"]):
        if table[name].any():
            raise ValueError("A signal the build could not compute is set")
    for name, columns in NEEDED.items():
        if table.loc[table[name], columns].isna().any(axis=None):
            raise ValueError(f"A tender with {name} lacks its figures")
    if not table["lowest_abnormally_low"].dropna().isin([True, False]).all():
        raise ValueError("The abnormally-low test must be a boolean")
    table["lowest_abnormally_low"] = table["lowest_abnormally_low"].astype("boolean")
    for column in COUNT_FACTS:
        table[column] = pd.to_numeric(table[column], errors="coerce").astype("Int64")
    table["notice_url"] = table["notice_url"].fillna("")
    if not table["notice_url"].map(lambda url: url == "" or url == usable_notice(url)).all():
        raise ValueError("A notice link is not a usable https address")
    return manifest, table
