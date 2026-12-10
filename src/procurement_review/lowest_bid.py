"""Did a much more expensive bid win? The winning bid against the lowest one.

Most tenders in the archive are awarded to the responsive bid with the lowest
price (``priceOnly``); the rest to the most economically advantageous tender
(``costOnly`` in the archive), where a dearer bid may win lawfully and which is
therefore never listed. When a dearer bid wins a lowest-price award, the
cheaper bids were not chosen. That can be lawful (a missing document, an
abnormally low price) or not; the evaluation report says why.

The comparison uses the public bid records of the procurement agency (KRPP),
kept as exact bytes, and the winner of the archive's award. A tender with
several lots is compared lot by lot: bids are matched to the lot's award by
lot title. No bidder is named. A listed tender is a reason to read the
evaluation report, never a finding.

Shown beside the comparison, without changing what is listed: whether the
lowest bid meets the KRPP trigger for an abnormally low tender (Regulation No.
001/2022 on Public Procurement, Art. 41.3), and whether two bidders offered the
same price for the same lot (Open Contracting Partnership indicator R028).
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd

from thesis.lineage import file_sha256

STATUS = "bid_comparisons_not_findings"
OCID_PREFIX = "ocds-uhzcmx-"
COMPARED = "compared"
LOWEST_PRICE = "priceOnly"
# Why a tender could not be compared.
REASONS = (
    "no_answer",
    "no_bid_records",
    "best_value_criterion",
    "no_award",
    "several_awards",
    "lots_not_matched",
    "one_priced_bidder",
    "two_amounts_for_one_bidder",
    "winner_not_among_bids",
    "prices_not_comparable",
    "award_differs_from_bid",
)
CASE_COLUMNS = (
    "ocid",
    "status",
    "award_criteria",
    "lots",
    "lots_compared",
    "lots_listed",
    "bidders",
    "bids_left_out",
    "lowest_bid_eur",
    "second_lowest_bid_eur",
    "winning_bid_eur",
    "winner_rank",
    "difference_eur",
    "difference_share",
    "lowest_vs_estimate",
    "bids_mean_eur",
    "lowest_abnormally_low",
    "much_more_expensive",
    "winner_wins_at_buyer",
    "buyer_awarded_tenders",
    "identical_price_lots",
    "identical_price_eur",
    "identical_price_bidders",
    "response_sha256",
)
DEFAULT_RULE = {
    "winning_bid_above_lowest_share_at_least": 0.20,
    "winning_bid_above_lowest_eur_at_least": 20_000,
}
# A bid outside this share of the estimate is priced on another basis (often a unit price).
BID_VS_ESTIMATE = (0.3, 3.0)
# Within a lot of a multi-lot tender there is no lot estimate; the winning bid must stay
# below this multiple of the lowest for the two to be on the same basis.
MAX_SPREAD = 5.0
# The archive's award value must equal the winning bid; otherwise the match is in doubt.
AWARD_TOLERANCE = 0.02
# KRPP Regulation No. 001/2022, Art. 41.3: with at least three tenders, a tender is
# abnormally low when it is more than 30% below their average (below average / 1.3) and
# more than 10% below the second-lowest (below second / 1.1).
ABNORMALLY_LOW = {"bids_at_least": 3, "average_divisor": 1.3, "second_divisor": 1.1}
# Identical prices count only for amounts of at least this much, so that unit prices
# (often fixed by the buyer) are not taken for total bids.
IDENTICAL_PRICE_EUR_AT_LEAST = 10_000


def _key(value: object) -> str:
    if value is None or (isinstance(value, float) and value != value):
        return ""
    return " ".join(str(value).split()).casefold()


def parse_bids(body: bytes) -> pd.DataFrame:
    """One row per bid record: tenderer ids, amount and lot title, without names."""
    rows = []
    for record in json.loads(body):
        party = (record.get("tenderer") or {}).get("party") or {}
        amount = (record.get("value") or {}).get("valueAmount")
        rows.append(
            {
                "party_uid": _key(party.get("uID")),
                "party_id": str(party.get("id") or "").strip(),
                # Cents: amounts with cents compare exactly at the rule's boundaries.
                "amount": round(float(amount), 2)
                if isinstance(amount, (int, float))
                else float("nan"),
                "lot": _key((record.get("tenderLot") or {}).get("lotTitle")),
            }
        )
    return pd.DataFrame(rows, columns=["party_uid", "party_id", "amount", "lot"])


def abnormally_low(amounts: pd.Series) -> bool | None:
    """Whether the lowest of the compared bids meets the KRPP trigger; None below three bids."""
    prices = amounts.sort_values()
    if len(prices) < ABNORMALLY_LOW["bids_at_least"]:
        return None
    lowest = prices.iloc[0]
    return bool(
        lowest < prices.mean() / ABNORMALLY_LOW["average_divisor"]
        and lowest < prices.iloc[1] / ABNORMALLY_LOW["second_divisor"]
    )


def identical_prices(bids: pd.DataFrame) -> tuple[int, float, int]:
    """Lots in which two bidders offered the same price, the largest such price and how
    many bidders offered it."""
    priced = bids.loc[bids["amount"].ge(IDENTICAL_PRICE_EUR_AT_LEAST)]
    bidder = priced["party_uid"].where(priced["party_uid"].ne(""), priced["party_id"])
    priced = priced.assign(bidder=bidder).loc[bidder.ne("")]
    shared = priced.groupby(["lot", "amount"])["bidder"].nunique()
    shared = shared.loc[shared.ge(2)]
    if shared.empty:
        return 0, float("nan"), 0
    largest = shared.index.get_level_values("amount").max()
    at_largest = shared.loc[shared.index.get_level_values("amount") == largest]
    return (
        int(shared.index.get_level_values("lot").nunique()),
        float(largest),
        int(at_largest.max()),
    )


def compare_lot(bids: pd.DataFrame, award: pd.Series, estimate: float | None, rule: dict) -> dict:
    """The winning bid against the lowest bid of one lot with exactly one award.

    ``estimate`` is the tender's estimate for a single-lot tender and None for a
    lot of a multi-lot tender, whose own estimate is not published.
    """
    priced = bids.loc[bids["amount"].gt(0)].drop_duplicates()
    bidder = priced["party_uid"].where(priced["party_uid"].ne(""), priced["party_id"])
    priced = priced.assign(bidder=bidder).loc[bidder.ne("")]
    if priced["bidder"].nunique() < 2:
        return {"status": "one_priced_bidder"}
    if priced.groupby("bidder")["amount"].nunique().gt(1).any():
        return {"status": "two_amounts_for_one_bidder"}
    winner_uid = _key(award.get("supplier_uid"))
    winner_id = str(award.get("supplier_party_id") or "").strip()
    is_winner = (priced["party_uid"].ne("") & priced["party_uid"].eq(winner_uid)) | (
        priced["party_id"].ne("") & priced["party_id"].eq(winner_id)
    )
    if not is_winner.any():
        return {"status": "winner_not_among_bids"}
    per_bidder = priced.assign(winner=is_winner).drop_duplicates("bidder")
    left_out = 0
    if estimate is not None:
        if pd.isna(estimate) or estimate <= 0:
            return {"status": "prices_not_comparable", "bidders": len(per_bidder)}
        comparable = (per_bidder["amount"] / estimate).between(*BID_VS_ESTIMATE)
        left_out = int((~comparable).sum())
        per_bidder = per_bidder.loc[comparable]
    if len(per_bidder) < 2 or not per_bidder["winner"].any():
        return {"status": "prices_not_comparable", "bidders": int(priced["bidder"].nunique())}
    amounts = per_bidder["amount"].sort_values()
    lowest = float(amounts.iloc[0])
    winning = float(per_bidder.loc[per_bidder["winner"], "amount"].min())
    if winning >= MAX_SPREAD * lowest:
        return {"status": "prices_not_comparable", "bidders": len(per_bidder)}
    awarded = pd.to_numeric(pd.Series([award.get("awarded_value_eur")]), errors="coerce").iloc[0]
    if pd.notna(awarded) and abs(awarded - winning) > AWARD_TOLERANCE * winning:
        return {"status": "award_differs_from_bid", "bidders": len(per_bidder)}
    difference = round(winning - lowest, 2)
    share = difference / lowest
    return {
        "status": COMPARED,
        "bidders": len(per_bidder),
        "bids_left_out": left_out,
        "lowest_bid_eur": lowest,
        "second_lowest_bid_eur": float(amounts.iloc[1]),
        "winning_bid_eur": winning,
        # 1 is the lowest bid; equal bids share a rank.
        "winner_rank": int(amounts.lt(winning).sum()) + 1,
        "difference_eur": difference,
        "difference_share": share,
        "lowest_vs_estimate": lowest / estimate if estimate else float("nan"),
        "bids_mean_eur": round(float(amounts.mean()), 2),
        "lowest_abnormally_low": abnormally_low(amounts),
        "much_more_expensive": bool(
            round(share, 6) >= rule["winning_bid_above_lowest_share_at_least"]
            and difference >= rule["winning_bid_above_lowest_eur_at_least"]
        ),
        "winner_uid": winner_uid,
    }


def compare_tender(
    bids: pd.DataFrame,
    awards: pd.DataFrame,
    estimate: float | None,
    rule: dict | None = None,
    criteria: str | None = LOWEST_PRICE,
) -> dict:
    """The winning bid against the lowest bid of one tender, lot by lot."""
    rule = rule or DEFAULT_RULE
    if criteria != LOWEST_PRICE:
        return {"status": "best_value_criterion"}
    if awards.empty:
        return {"status": "no_award"}
    lots = bids["lot"].unique()
    if len(lots) == 1:
        if len(awards) != 1:
            return {"status": "several_awards", "lots": 1}
        result = compare_lot(bids, awards.iloc[0], estimate, rule)
        return {**result, "lots": 1, "lots_compared": int(result["status"] == COMPARED)}
    results = []
    for key, rows in awards.groupby(awards["award_lot_title"].map(_key)):
        lot_bids = bids.loc[bids["lot"].eq(key)]
        if lot_bids.empty:
            results.append({"status": "lots_not_matched"})
        elif len(rows) != 1:
            results.append({"status": "several_awards"})
        else:
            results.append(compare_lot(lot_bids, rows.iloc[0], None, rule))
    compared = [row for row in results if row["status"] == COMPARED]
    counts = {"lots": len(lots), "lots_compared": len(compared)}
    if not compared:
        return {**results[0], **counts}
    # The tender is shown with its lot of the largest difference; any listed lot lists it.
    listed = [row for row in compared if row["much_more_expensive"]]
    chosen = max(listed or compared, key=lambda row: row["difference_eur"])
    return {**chosen, **counts, "lots_listed": len(listed), "much_more_expensive": bool(listed)}


def latest_bid_answers(store: Path) -> dict[str, tuple[str, bytes | None, str | None]]:
    """The last answered Bid request per tender number: (status, body, sha256)."""
    connection = sqlite3.connect(f"file:{store}?mode=ro", uri=True)
    try:
        rows = connection.execute(
            """SELECT c.tender_number, c.status, r.body, c.response_sha256
               FROM bid_capture_check c LEFT JOIN bid_response r ON r.sha256 = c.response_sha256
               WHERE c.endpoint = 'Bid' AND c.status IN ('observed', 'observed_empty')
               ORDER BY c.observed_at, c.id"""
        ).fetchall()
    finally:
        connection.close()
    return {number: (status, body, digest) for number, status, body, digest in rows}


def compare_population(
    numbers: list[str],
    answers: dict[str, tuple[str, bytes | None, str | None]],
    tenders: pd.DataFrame,
    awards: pd.DataFrame,
    rule: dict | None = None,
) -> pd.DataFrame:
    """One row per tender of the plan's population, compared or with the reason it is not.

    ``tenders`` needs ``ocid``, ``estimated_value_eur`` and ``award_criteria``.
    """
    rule = rule or DEFAULT_RULE
    facts = tenders.drop_duplicates("ocid").set_index("ocid")
    by_tender = dict(list(awards.groupby("ocid")))
    empty = awards.iloc[0:0]
    # How many tenders of the archive each winner won at each buyer, all years.
    known = awards.loc[awards["supplier_uid"].notna() & awards["procuring_entity_id"].notna()]
    supplier = known["supplier_uid"].map(_key)
    wins = known.groupby([known["procuring_entity_id"], supplier])["ocid"].nunique()
    awarded_at_buyer = known.groupby("procuring_entity_id")["ocid"].nunique()
    rows = []
    for number in numbers:
        ocid = OCID_PREFIX + number
        status, body, digest = answers.get(number, ("missing", None, None))
        criteria = facts["award_criteria"].get(ocid)
        row = {"award_criteria": criteria}
        if status == "missing":
            row["status"] = "no_answer"
        elif status == "observed_empty" or body is None:
            row["status"] = "no_bid_records"
        else:
            won = by_tender.get(ocid, empty)
            estimate = facts["estimated_value_eur"].get(ocid)
            bids = parse_bids(body)
            row.update(compare_tender(bids, won, estimate, rule, criteria))
            (
                row["identical_price_lots"],
                row["identical_price_eur"],
                row["identical_price_bidders"],
            ) = identical_prices(bids)
            if row["status"] == COMPARED:
                buyer = won["procuring_entity_id"].iloc[0]
                row["winner_wins_at_buyer"] = int(wins.get((buyer, row["winner_uid"]), 1))
                row["buyer_awarded_tenders"] = int(awarded_at_buyer.get(buyer, 1))
        row.pop("winner_uid", None)  # never published
        rows.append({"ocid": ocid, **row, "response_sha256": digest})
    table = pd.DataFrame(rows).reindex(columns=list(CASE_COLUMNS))
    table["much_more_expensive"] = table["much_more_expensive"].eq(True)
    for column in (
        "lots",
        "lots_compared",
        "lots_listed",
        "bidders",
        "bids_left_out",
        "winner_rank",
        "winner_wins_at_buyer",
        "buyer_awarded_tenders",
        "identical_price_lots",
        "identical_price_bidders",
    ):
        table[column] = pd.to_numeric(table[column], errors="coerce").astype("Int64")
    table["lowest_abnormally_low"] = table["lowest_abnormally_low"].astype("boolean")
    single = table["status"].eq(COMPARED) & table["lots_listed"].isna()
    table.loc[single, "lots_listed"] = table.loc[single, "much_more_expensive"].astype(int)
    return table


def summary(cases: pd.DataFrame) -> dict:
    compared = cases.loc[cases["status"].eq(COMPARED)]
    not_lowest = compared.loc[compared["winner_rank"].gt(1)]
    listed = compared.loc[compared["much_more_expensive"]]
    return {
        "population": len(cases),
        "answered": int(cases["status"].ne("no_answer").sum()),
        "by_status": {
            status: int(count) for status, count in cases["status"].value_counts().items()
        },
        "compared": len(compared),
        "compared_with_several_lots": int(compared["lots"].gt(1).sum()),
        "winner_not_lowest": len(not_lowest),
        "much_more_expensive": len(listed),
        "difference_eur_of_listed": round(float(listed["difference_eur"].sum()), 2),
        "median_difference_share_when_not_lowest": (
            float(not_lowest["difference_share"].median()) if len(not_lowest) else None
        ),
        # The KRPP trigger for the lowest bid of each listed tender (None: under three bids).
        "listed_lowest_abnormally_low": int(listed["lowest_abnormally_low"].eq(True).sum()),
        "listed_lowest_not_abnormally_low": int(listed["lowest_abnormally_low"].eq(False).sum()),
        "listed_fewer_than_three_bids": int(listed["lowest_abnormally_low"].isna().sum()),
        "tenders_with_identical_prices": int(cases["identical_price_lots"].gt(0).sum()),
    }


def load_lowest_bid_cases(directory: Path, gold: Path, awards: Path) -> tuple[dict, pd.DataFrame]:
    """The published comparison, only for the dataset it was built from."""
    manifest_path, table_path = directory / "manifest.json", directory / "cases.csv"
    if not manifest_path.is_file() or not table_path.is_file():
        return {}, pd.DataFrame()
    try:
        manifest = json.loads(manifest_path.read_text())
    except ValueError:
        return {}, pd.DataFrame()
    if not isinstance(manifest, dict) or manifest.get("status") != STATUS:
        return {}, pd.DataFrame()
    for name, path in (("gold", gold), ("awards", awards), ("cases", table_path)):
        if manifest.get(f"{name}_sha256") != file_sha256(path):
            return {}, pd.DataFrame()
    if not isinstance(manifest.get("summary"), dict) or not isinstance(manifest.get("rule"), dict):
        return {}, pd.DataFrame()
    table = pd.read_csv(table_path, keep_default_na=False, na_values=[""])
    if not set(CASE_COLUMNS).issubset(table) or table["ocid"].duplicated().any():
        return {}, pd.DataFrame()
    if not table["much_more_expensive"].isin([True, False]).all():
        return {}, pd.DataFrame()
    table["much_more_expensive"] = table["much_more_expensive"].astype(bool)
    if not table["lowest_abnormally_low"].dropna().isin([True, False]).all():
        return {}, pd.DataFrame()
    table["lowest_abnormally_low"] = table["lowest_abnormally_low"].astype("boolean")
    for column in ("identical_price_lots", "identical_price_bidders"):
        table[column] = table[column].astype("Int64")
    listed = table.loc[table["much_more_expensive"]]
    figures = ["lowest_bid_eur", "winning_bid_eur", "winner_rank", "difference_eur"]
    if listed["status"].ne(COMPARED).any() or listed[figures].isna().any(axis=None):
        return {}, pd.DataFrame()
    if listed["award_criteria"].ne(LOWEST_PRICE).any():
        return {}, pd.DataFrame()
    return manifest, table
