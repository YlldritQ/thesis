"""Open tenders without competition whose price sits at the estimated value.

Recorded facts only, no model and no labels: an open procedure in which one
operator bid and the contract was awarded at the published estimate. Whoever
bids alone has no rival to undercut, so the price lands on the buyer's budget.
The pattern does not show a violation; it shows where competition did not set
the price. A complaint register cannot see these tenders, because complaints
come from bidders who lose and here nobody lost.

Prices are compared only where the review policy calls the recorded award
comparable with the estimate (lot scope and price basis match).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from procurement_review.policy import policy_fingerprint
from thesis.lineage import file_sha256

STANDARD_OPEN = "standard_open"
# A price counts as "at the estimate" within two percent either way.
AT_ESTIMATE = (0.98, 1.02)
COMPARABLE = ("comparable_at_or_below_estimate", "comparable_small_excess")
BIDDER_GROUPS = (("1", 1, 1), ("2", 2, 2), ("3", 3, 3), ("4-5", 4, 5), ("6+", 6, math.inf))
VALUE_BANDS = (0, 100_000, 500_000, 1_000_000)
STATUS = "recorded_facts_no_model"
SUMMARY_KEYS = (
    "single_bidder_share_in_open_tenders",
    "price_by_bidders_works",
    "complaint_register_view",
    "works_gap",
)
# Periods and value bands in which the price gap is reported separately.
PERIODS = ((2016, 2019), (2020, 2022), (2023, 2026))
MIN_BUYER_TENDERS, MIN_GROUP_TENDERS = 30, 3
CASE_COLUMNS = (
    "ocid",
    "year",
    "category",
    "estimated_value_eur",
    "awarded_eur",
    "price_share",
    "equals_estimate",
    "open_days",
    "reference_open_days",
    "timing_status",
    "buyer_open_tenders",
    "buyer_single_bidder_share",
    "same_winner_cases_at_buyer",
    "notice_url",
)


def open_tenders(tenders: pd.DataFrame) -> pd.DataFrame:
    """Standard open procedures with a published number of bidders."""
    keep = tenders["procedure_subtype"].eq(STANDARD_OPEN) & tenders["num_bidders"].ge(1)
    return tenders.loc[keep.fillna(False)]


def priced_open_awards(tenders: pd.DataFrame) -> pd.DataFrame:
    """Awarded open tenders whose recorded price is comparable with the estimate."""
    frame = open_tenders(tenders)
    keep = frame["value_status"].isin(COMPARABLE) & frame["comparable_award_ratio"].notna()
    frame = frame.loc[keep].copy()
    frame["price_share"] = frame["comparable_award_ratio"].astype(float)
    frame["at_estimate"] = frame["price_share"].between(*AT_ESTIMATE)
    return frame


def price_by_bidders(priced: pd.DataFrame) -> list[dict]:
    """Price as a share of the estimate for each number of bidders."""
    rows = []
    for label, low, high in BIDDER_GROUPS:
        group = priced.loc[priced["num_bidders"].between(low, high)]
        rows.append(
            {
                "bidders": label,
                "tenders": len(group),
                "median_price_share": float(group["price_share"].median()) if len(group) else None,
                "share_at_estimate": float(group["at_estimate"].mean()) if len(group) else None,
                "estimated_value_eur": float(group["estimated_value_eur"].sum()),
            }
        )
    return rows


def no_competition_cases(tenders: pd.DataFrame, awards: pd.DataFrame) -> pd.DataFrame:
    """One bidder in an open procedure, awarded at the estimate; one row per tender.

    ``tenders`` is the scored tender table joined with the review policy
    columns. Buyer context and repeated winners are counted over all listed
    years, so they describe the archive, not what was known on the tender date.
    """
    opened = open_tenders(tenders)
    single = opened["num_bidders"].eq(1)
    buyers = (
        pd.DataFrame({"buyer": opened["procuring_entity_id"], "single": single})
        .groupby("buyer")["single"]
        .agg(["size", "mean"])
    )
    priced = priced_open_awards(tenders)
    cases = priced.loc[priced["num_bidders"].eq(1) & priced["at_estimate"]].copy()

    # The winner of a one-bidder tender is its only supplier; with several award
    # rows (lots) the supplier with the largest recorded value stands for the tender.
    won = awards.loc[
        awards["ocid"].isin(cases["ocid"]), ["ocid", "supplier_uid", "awarded_value_eur"]
    ]
    won = won.dropna(subset=["supplier_uid"])
    winner = (
        won.groupby(["ocid", "supplier_uid"], as_index=False)["awarded_value_eur"]
        .sum()
        .sort_values(["ocid", "awarded_value_eur", "supplier_uid"], ascending=[True, False, True])
        .drop_duplicates("ocid")
        .set_index("ocid")["supplier_uid"]
    )
    cases["winner"] = cases["ocid"].map(winner)
    pair = cases.groupby(["procuring_entity_id", "winner"])["ocid"].transform("size")
    cases["same_winner_cases_at_buyer"] = pair.where(cases["winner"].notna()).astype("Int64")
    cases["buyer_open_tenders"] = cases["procuring_entity_id"].map(buyers["size"]).astype("Int64")
    cases["buyer_single_bidder_share"] = cases["procuring_entity_id"].map(buyers["mean"])
    # The amount the price share stands for: a published award total verified in an
    # official notice replaces the archive amount where the review policy used it.
    recorded = cases["recorded_award_eur"].astype(float)
    verified = pd.to_numeric(cases["verified_price_amount_eur"], errors="coerce").astype(float)
    cases["awarded_eur"] = verified.where(verified.notna(), recorded)
    cases["equals_estimate"] = (cases["price_share"] - 1.0).abs().lt(1e-6)
    cases["open_days"] = cases["observed_open_days"].astype(float)
    cases["reference_open_days"] = cases["ordinary_open_reference_days"].astype(float)
    cases["year"] = cases["year"].astype("Int64")
    cases["notice_url"] = ""
    return cases[list(CASE_COLUMNS)].sort_values("ocid").reset_index(drop=True)


def _gap(priced: pd.DataFrame) -> dict:
    """Median price share with one bidder against three or more bidders."""
    one = priced.loc[priced["num_bidders"].eq(1), "price_share"]
    several = priced.loc[priced["num_bidders"].ge(3), "price_share"]
    measured = len(one) > 0 and len(several) > 0
    return {
        "one_bidder_tenders": len(one),
        "three_or_more_tenders": len(several),
        "one_bidder_median": float(one.median()) if len(one) else None,
        "three_or_more_median": float(several.median()) if len(several) else None,
        "difference": float(one.median() - several.median()) if measured else None,
    }


def works_gap(works: pd.DataFrame) -> dict:
    """The one-bidder price gap in works within value bands, periods and buyers.

    A gap that came from large tenders, from one period or from a few buyers
    would shrink or change sign inside those groups.
    """
    bands = []
    for low, high in zip(VALUE_BANDS, (*VALUE_BANDS[1:], math.inf)):
        chosen = works.loc[
            works["estimated_value_eur"].ge(low) & works["estimated_value_eur"].lt(high)
        ]
        bands.append(
            {"from_eur": low, "to_eur": None if math.isinf(high) else high, **_gap(chosen)}
        )
    periods = [
        {"from_year": first, "to_year": last, **_gap(works.loc[works["year"].between(first, last)])}
        for first, last in PERIODS
    ]
    differences = []
    for _, group in works.groupby("procuring_entity_id"):
        gap = _gap(group)
        enough = min(gap["one_bidder_tenders"], gap["three_or_more_tenders"]) >= MIN_GROUP_TENDERS
        if len(group) >= MIN_BUYER_TENDERS and enough:
            differences.append(gap["difference"])
    return {
        "all": _gap(works),
        "by_value": bands,
        "by_period": periods,
        "within_buyers": {
            "rule": f"buyers with at least {MIN_BUYER_TENDERS} priced works tenders and at least "
            f"{MIN_GROUP_TENDERS} in each group",
            "buyers": len(differences),
            "buyers_with_positive_difference": int(sum(d > 0 for d in differences)),
            "median_difference": float(np.median(differences)) if differences else None,
        },
    }


def summary(tenders: pd.DataFrame, cases: pd.DataFrame) -> dict:
    """Figures a reader needs beside the list: the price gradient and what the list covers."""
    priced = priced_open_awards(tenders)
    opened = open_tenders(tenders)
    works = priced.loc[priced["category"].eq("works")]
    single_priced = int(priced["num_bidders"].eq(1).sum())
    exact = cases.loc[cases["equals_estimate"]]
    bands = []
    for low, high in zip(VALUE_BANDS, (*VALUE_BANDS[1:], math.inf)):
        chosen = cases.loc[
            cases["estimated_value_eur"].ge(low) & cases["estimated_value_eur"].lt(high)
        ]
        bands.append(
            {
                "from_eur": low,
                "to_eur": None if math.isinf(high) else high,
                "tenders": len(chosen),
                "estimated_value_eur": float(chosen["estimated_value_eur"].sum()),
            }
        )
    return {
        "open_tenders_with_bidder_count": len(opened),
        "single_bidder_share_in_open_tenders": float(opened["num_bidders"].eq(1).mean()),
        "priced_open_awards": len(priced),
        "price_by_bidders": price_by_bidders(priced),
        "price_by_bidders_works": price_by_bidders(works),
        "works_gap": works_gap(works),
        "share_of_one_bidder_priced_awards_listed": len(cases) / single_priced,
        "cases_equal_to_estimate": {
            "tenders": len(exact),
            "estimated_value_eur": float(exact["estimated_value_eur"].sum()),
            "by_category": {str(k): int(v) for k, v in exact["category"].value_counts().items()},
        },
        "cases": len(cases),
        "cases_estimated_value_eur": float(cases["estimated_value_eur"].sum()),
        "cases_by_value": bands,
        "cases_by_category": {
            str(key): int(value) for key, value in cases["category"].value_counts().items()
        },
        "cases_by_year": {
            **{
                str(int(key)): int(value)
                for key, value in cases["year"].value_counts().sort_index().items()
            },
            "unknown": int(cases["year"].isna().sum()),
        },
    }


def wilson_interval(hits: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    """95% Wilson interval of a share; a buyer with few tenders gets a wide one."""
    if n <= 0:
        raise ValueError("A share needs at least one tender")
    p = hits / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return float(centre - half), float(centre + half)


NOTICE_HOST = "https://e-prokurimi.rks-gov.net/"


def notice_links(raw: Path, wanted: set[str]) -> dict[str, str]:
    """Official tender notice of each wanted tender, from the source records."""
    links: dict[str, str] = {}
    with raw.open() as handle:
        for line in handle:
            record = json.loads(line)
            ocid = record.get("ocid")
            if ocid not in wanted:
                continue
            documents = (record.get("tender") or {}).get("documents") or []
            notices = [
                d.get("url", "")
                for d in documents
                if d.get("documentType") == "tenderNotice"
                and str(d.get("url", "")).startswith(NOTICE_HOST)
            ]
            if notices:
                links[ocid] = sorted(notices)[0]
    return links


def load_competition_cases(directory: Path, gold: Path, awards: Path) -> tuple[dict, pd.DataFrame]:
    """The published case list, only for the dataset and review policy it was built with."""
    manifest_path, cases_path = directory / "manifest.json", directory / "cases.csv"
    if not manifest_path.is_file() or not cases_path.is_file():
        return {}, pd.DataFrame()
    try:
        manifest = json.loads(manifest_path.read_text())
    except ValueError:
        return {}, pd.DataFrame()
    if not isinstance(manifest, dict):
        return {}, pd.DataFrame()
    for name, path in (("gold", gold), ("awards", awards), ("cases", cases_path)):
        if manifest.get(f"{name}_sha256") != file_sha256(path):
            return {}, pd.DataFrame()
    if manifest.get("schema_version") != 1 or manifest.get("status") != STATUS:
        return {}, pd.DataFrame()
    # The comparable-price columns come from the review policy; a changed policy makes
    # the stored list stale even when the data files are the same.
    if manifest.get("policy_fingerprint") != policy_fingerprint():
        return {}, pd.DataFrame()
    figures = manifest.get("summary")
    if not isinstance(figures, dict) or not set(SUMMARY_KEYS).issubset(figures):
        return {}, pd.DataFrame()
    cases = pd.read_csv(cases_path, keep_default_na=False, na_values=[""])
    if not set(CASE_COLUMNS).issubset(cases) or cases["ocid"].duplicated().any():
        raise ValueError("Invalid competition case list")
    if not cases["price_share"].between(*AT_ESTIMATE).all():
        raise ValueError("A listed case is not priced at the estimate")
    cases["notice_url"] = cases["notice_url"].fillna("")
    if not cases["notice_url"].map(lambda url: url == "" or url.startswith("https://")).all():
        raise ValueError("A notice link is not an https address")
    cases["equals_estimate"] = cases["equals_estimate"].astype(bool)
    return manifest, cases
