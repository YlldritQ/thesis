"""History features and the promoted ranker for registered-review retrieval (v2).

Adds three feature groups to the v1 notice and closing features of
registration_ranker: histories of the bidding operators, the
contentiousness of the markets those operators work in, and earlier tenders
with similar titles. The target is unchanged: any formally registered OSHP
complaint, regardless of outcome. Scores are uncalibrated ranking scores and
never measure wrongdoing.

As-of rule used by every history feature
----------------------------------------
A history event becomes available on its *availability day*:
  complaint attributed to a tender, buyer, category or title
                       max(filing day, start day of the tender it concerns)
  complaint counted for the complaining operator
                       filing day (the register names the complainant directly);
                       complaints about the target tender itself are removed
  participation        max(deadline day, start day) of the tender that was bid on
  award (past wins)    max(award day, start day) of the awarded tender
Events of tenders without a start day never become available. A target tender
only sees events whose availability day is strictly before its own start day,
so it never sees its own complaints, bidders or awards as history. Awards of
the target tender are never features. Compiled tender fields can still include
later revisions: results are retrospective retrieval, not proven prediction.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd

from .registration_ranker import CATEGORICAL, CLOSING_FEATURES, build_registration_features

# Before about 24 January 2023 the compiled deadline follows later corrections,
# so long recorded open periods partly record a dispute. 40 days is the longest
# statutory minimum for open procedures.
OPEN_DAYS_CAP = 45

LEGAL_TOKENS = {
    "shpk", "llc", "sha", "ntp", "ntsh", "nntsh", "nnsh", "npt", "npsh", "ntpsh", "nsh", "nshh",
    "nnp", "nnt", "npn", "nt", "nn", "np", "ntg", "nh", "bi", "op", "oe", "dpz", "dph", "dpt",
    "gmbh", "doo", "dooel", "ltd", "sh", "pk",
}  # fmt: skip
_CONSORTIUM_PREFIX = re.compile(r"^\s*grup i operator\w*\s+ekonomik\w*\s*:?", re.IGNORECASE)
_RETENDER = re.compile(r"\b(ri\s*-?\s*tender\w*|rishpall\w*|ri\s*-?\s*shpall\w*)\b")
_STOP = {"per", "dhe", "ne", "me", "te", "nga", "se", "the", "and", "for", "lot", "nr"}
NO_DAY = np.iinfo(np.int64).min // 4
_VALID_DAY = np.iinfo(np.int64).min // 8


def local_day(values: pd.Series) -> pd.Series:
    """Source-local (UTC+01) calendar day as a naive timestamp, as in link_cases."""
    stamps = pd.to_datetime(values, utc=True, errors="coerce", format="ISO8601")
    return stamps.dt.tz_convert("Etc/GMT-1").dt.tz_localize(None).dt.normalize()


def _ascii(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value).casefold())
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def operator_key(name: object) -> str:
    """Deterministic, space-insensitive operator key without legal-form tokens.

    A feature heuristic only: it links tenderers with past complainants and is
    never used to create or alter a label.
    """
    text = _ascii(name)
    text = re.sub(r"dega\s+(ne|e)?\s*kosov\w*", " ", text)
    text = re.sub(r"\bsh\s*\.?\s*p\s*\.?\s*k\b", " ", text)
    text = re.sub(r"\bl\s*\.\s*l\s*\.\s*c\b", " ", text)
    tokens = re.findall(r"[a-z0-9]+", text.replace(".", ""))
    kept = [token for token in tokens if token not in LEGAL_TOKENS]
    return "".join(kept or tokens)


def consortium_members(name: object) -> list[str]:
    text = _CONSORTIUM_PREFIX.sub("", unicodedata.normalize("NFKC", str(name)))
    keys = [operator_key(part) for part in text.split(";")]
    return list(dict.fromkeys(key for key in keys if key))


def title_keys(title: object) -> tuple[str, str]:
    """Exact normalised title and an order-insensitive loose key."""
    text = _RETENDER.sub(" ", _ascii(title))
    exact = " ".join(re.findall(r"[a-z0-9]+", text))
    tokens = {t for t in re.findall(r"[a-z]+", text) if len(t) >= 3 and t not in _STOP}
    return exact, " ".join(sorted(tokens))


def _days(values) -> np.ndarray:
    """Naive day timestamps -> integer days; NaT -> NO_DAY."""
    stamps = pd.to_datetime(pd.Series(values).reset_index(drop=True))
    out = np.full(len(stamps), NO_DAY, dtype=np.int64)
    ok = stamps.notna().to_numpy()
    out[ok] = stamps[ok].to_numpy().astype("datetime64[D]").astype(np.int64)
    return out


def _available(event_day, tender_start) -> np.ndarray:
    """Availability day: the later of the event and its tender's start.

    An event without its own day, or of a tender without a start day, never
    becomes available.
    """
    event_day = np.asarray(event_day, dtype=np.int64)
    tender_start = np.asarray(tender_start, dtype=np.int64)
    out = np.maximum(event_day, tender_start)
    out[(event_day <= _VALID_DAY) | (tender_start <= _VALID_DAY)] = NO_DAY
    return out


class Events:
    """Sorted availability days per key for strict as-of counting."""

    def __init__(self, keys, days):
        frame = pd.DataFrame({"k": np.asarray(keys, dtype=object), "d": np.asarray(days)})
        frame = frame.loc[frame.d > _VALID_DAY].sort_values("d", kind="mergesort")
        self.groups = {key: part.d.to_numpy() for key, part in frame.groupby("k", sort=False)}

    def count(self, keys, days, window: int | None = None) -> np.ndarray:
        """Events with the same key available on days in [day - window, day)."""
        keys = np.asarray(keys, dtype=object)
        days = np.asarray(days)
        out = np.zeros(len(keys), dtype=float)
        frame = pd.DataFrame({"k": keys})
        for key, index in frame.groupby("k", sort=False).indices.items():
            events = self.groups.get(key)
            if events is None:
                continue
            day = days[index]
            high = np.searchsorted(events, day, "left")
            low = np.searchsorted(events, day - window, "left") if window else 0
            out[index] = high - low
        out[days <= _VALID_DAY] = np.nan
        return out

    def gap(self, keys, days) -> np.ndarray:
        """Days since the latest event available before the day; NaN when none."""
        keys = np.asarray(keys, dtype=object)
        days = np.asarray(days)
        out = np.full(len(keys), np.nan)
        frame = pd.DataFrame({"k": keys})
        for key, index in frame.groupby("k", sort=False).indices.items():
            events = self.groups.get(key)
            if events is None:
                continue
            day = days[index]
            position = np.searchsorted(events, day, "left")
            has = position > 0
            values = np.full(len(index), np.nan)
            values[has] = day[has] - events[position[has] - 1]
            out[index] = values
        out[days <= _VALID_DAY] = np.nan
        return out


def universe(gold: pd.DataFrame) -> pd.DataFrame:
    """Per-tender notice fields shared by all families (index: OCID)."""
    u = pd.DataFrame(index=gold.index)
    u["buyer"] = gold.procuring_entity_id.fillna(gold.procuring_entity_name).astype(str)
    u["category"] = gold.category.fillna("missing").astype(str)
    u["procedure"] = gold.procedure_subtype.fillna("missing").astype(str)
    u["start_day"] = local_day(gold.start_date)
    u["end_day"] = local_day(gold.end_date)
    u["start"] = _days(u.start_day)
    u["end"] = _days(u.end_day)
    # A tender's bidders are known once it has both started and closed.
    u["closed"] = _available(u.end, u.start)
    u["year"] = gold.year
    u["title"] = gold.title.fillna("").astype(str)
    u["value"] = gold.estimated_value_eur
    keys = u.title.map(title_keys)
    u["title_exact"] = keys.str[0]
    u["title_loose"] = keys.str[1]
    return u


def register_events(cases: pd.DataFrame, u: pd.DataFrame) -> pd.DataFrame:
    """All register cases with operator key, linked-tender fields and availability day."""
    events = cases.loc[cases.filed.notna()].copy()
    events["op"] = events.complainant.map(operator_key)
    events["linked"] = (events.ocid.notna() & events.ocid.isin(u.index)).to_numpy()
    events["day_filed"] = _days(events.filed)
    events["t_start"] = u.start.reindex(events.ocid).fillna(NO_DAY).to_numpy(dtype=np.int64)
    # Attribution to a tender needs the tender record: available from its start.
    events["day"] = _available(events.day_filed, events.t_start)
    events.loc[~events.linked, "day"] = NO_DAY
    for column in ("buyer", "category", "procedure", "title_exact", "title_loose"):
        events["t_" + column] = u[column].reindex(events.ocid).to_numpy()
    return events


def linked_cases(cases: pd.DataFrame, u: pd.DataFrame) -> pd.DataFrame:
    events = register_events(cases, u)
    return events.loc[events.linked & (events.day > _VALID_DAY)]


class OperatorComplaints:
    """Complaints per complaining operator, available from their filing day.

    Complaints about the target tender itself are removed. They can only
    precede the target's start when a compiled start date was revised.
    """

    def __init__(self, events: pd.DataFrame):
        self.events = Events(events.op, events.day_filed)
        early = events.loc[events.linked & (events.day_filed < events.t_start)]
        self.own = {
            key: np.sort(part.day_filed.to_numpy())
            for key, part in early.groupby(["ocid", "op"], sort=False)
        }

    def count(self, ocids, ops, days, window: int | None = None) -> np.ndarray:
        out = self.events.count(ops, days, window)
        if self.own:
            for i, key in enumerate(zip(ocids, ops)):
                own = self.own.get(key)
                if own is not None:
                    low = days[i] - window if window else NO_DAY
                    out[i] -= np.sum((own < days[i]) & (own >= low))
        return out

    def gap(self, ocids, ops, days) -> np.ndarray:
        out = self.events.gap(ops, days)
        if self.own:
            for i, key in enumerate(zip(ocids, ops)):
                own = self.own.get(key)
                if own is None:
                    continue
                events = self.events.groups.get(key[1], np.array([], dtype=np.int64))
                remaining = events[(events < days[i]) & ~np.isin(events, own)]
                out[i] = days[i] - remaining.max() if len(remaining) else np.nan
        return out


def first_filings(linked: pd.DataFrame) -> pd.DataFrame:
    """One row per reviewed tender: the day its first complaint became available."""
    return linked.sort_values("day", kind="mergesort").drop_duplicates("ocid")


def bid_members(bids: pd.DataFrame) -> pd.DataFrame:
    """One row per (tender, bid, member operator)."""
    names = bids.tenderer_name.fillna("").astype(str)
    members = names.map(consortium_members)
    out = pd.DataFrame(
        {
            "ocid": bids.ocid.to_numpy(),
            "bid": np.arange(len(bids)),
            "members": members.to_numpy(),
            "bid_size": members.str.len().to_numpy(),
        }
    ).explode("members")
    out = out.loc[out.members.notna() & out.members.ne("")]
    return out.rename(columns={"members": "op"})


def bid_pairs(u: pd.DataFrame, bids: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Distinct (tender, operator) pairs with the tender's start and closing days."""
    members = bid_members(bids)
    members = members.loc[members.ocid.isin(u.index)].copy()
    pairs = members.drop_duplicates(["ocid", "op"])[["ocid", "op"]].copy()
    for column in ("start", "closed", "buyer", "category"):
        pairs[column] = u[column].reindex(pairs.ocid).to_numpy()
    return members, pairs


def past_awards(u: pd.DataFrame, awards: pd.DataFrame) -> pd.DataFrame:
    """Award rows per member operator with their availability day (history only)."""
    won = awards.loc[awards.ocid.isin(u.index)].copy()
    won["day"] = _available(
        _days(local_day(won.award_date)), u.start.reindex(won.ocid).to_numpy(dtype=np.int64)
    )
    won["buyer"] = u.buyer.reindex(won.ocid).to_numpy()
    won["ops"] = won.supplier_name.fillna("").map(consortium_members)
    won = won.explode("ops")
    won = won.loc[won.ops.notna() & won.ops.ne("") & (won.day > _VALID_DAY)]
    return won.drop_duplicates(["ocid", "award_uid", "ops"])


def family_bidder(
    u: pd.DataFrame, bids: pd.DataFrame, awards: pd.DataFrame, cases: pd.DataFrame
) -> pd.DataFrame:
    """Histories of the operators that submitted a bid, as of the tender start."""
    members, pairs = bid_pairs(u, bids)
    pairs["op_buyer"] = pairs.op + "|" + pairs.buyer
    events = register_events(cases, u)
    linked = events.loc[events.linked & (events.day > _VALID_DAY)]
    won = past_awards(u, awards)
    day = pairs.start.to_numpy()
    ocid, op = pairs.ocid.to_numpy(), pairs.op.to_numpy()
    pairs["part"] = Events(pairs.op, pairs.closed).count(pairs.op, day, 1095)
    pairs["part_buyer"] = Events(pairs.op_buyer, pairs.closed).count(pairs.op_buyer, day, 1095)
    complaint = OperatorComplaints(events)
    pairs["cases"] = complaint.count(ocid, op, day, 1095)
    pairs["cases_365"] = complaint.count(ocid, op, day, 365)
    pairs["cases_all"] = complaint.count(ocid, op, day)
    pairs["cases_buyer"] = Events(linked.op + "|" + linked.t_buyer.astype(str), linked.day).count(
        pairs.op_buyer, day
    )
    pairs["wins"] = Events(won.ops, won.day).count(pairs.op, day, 1095)
    pairs["wins_buyer"] = Events(won.ops + "|" + won.buyer, won.day).count(
        pairs.op_buyer, day, 1095
    )
    pairs["rate"] = (pairs.cases + 0.5) / (pairs.part + 10)
    pairs["win_rate"] = (pairs.wins + 1) / (pairs.part + 5)
    pairs["complainer"] = pairs.cases.gt(0).astype(float)
    pairs["newcomer"] = pairs.part.eq(0).astype(float)
    pairs["buyer_known"] = pairs.part_buyer.gt(0).astype(float)
    pairs["incumbent"] = pairs.wins_buyer.gt(0).astype(float)

    grouped = pairs.groupby("ocid")
    f = pd.DataFrame(index=u.index)
    f["bd_operators"] = grouped.op.nunique()
    consortium = members.loc[members.bid_size > 1].groupby("ocid").bid.nunique()
    f["bd_consortium_bids"] = consortium.reindex(u.index).fillna(0).where(f.bd_operators.notna())
    f["bd_cases_max"] = grouped.cases.max()
    f["bd_cases_sum"] = grouped.cases.sum()
    f["bd_cases_365_sum"] = grouped.cases_365.sum()
    f["bd_cases_all_max"] = grouped.cases_all.max()
    f["bd_complainers"] = grouped.complainer.sum()
    f["bd_rate_max"] = grouped.rate.max()
    f["bd_rate_mean"] = grouped.rate.mean()
    f["bd_cases_buyer_sum"] = grouped.cases_buyer.sum()
    f["bd_part_max"] = grouped.part.max()
    f["bd_part_mean"] = grouped.part.mean()
    f["bd_part_min"] = grouped.part.min()
    f["bd_newcomers"] = grouped.newcomer.sum()
    f["bd_buyer_known"] = grouped.buyer_known.sum()
    f["bd_incumbents"] = grouped.incumbent.sum()
    f["bd_wins_max"] = grouped.wins.max()
    f["bd_win_rate_max"] = grouped.win_rate.max()
    ranked = pairs.sort_values(["ocid", "cases"], ascending=[True, False], kind="mergesort")
    ranked["position"] = ranked.groupby("ocid").cumcount()
    second = ranked.loc[ranked.position.eq(1)].set_index("ocid").cases
    # With a single operator there is no second complainant history: zero.
    f["bd_cases_second"] = second.reindex(u.index).fillna(0).where(f.bd_operators.notna())
    f.loc[u.start_day.isna()] = np.nan
    return f


def family_bidder2(u: pd.DataFrame, bids: pd.DataFrame, cases: pd.DataFrame) -> pd.DataFrame:
    """Contentiousness of the markets the bidders work in, as of the tender start.

    For every bidding operator: the share of its earlier tenders that had a
    complaint by anyone on record, its complaints in the same category, and
    how recent its last complaint is.
    """
    _, pairs = bid_pairs(u, bids)
    events = register_events(cases, u)
    linked = events.loc[events.linked & (events.day > _VALID_DAY)]
    first = first_filings(linked).set_index("ocid").day
    pairs["first_filed"] = first.reindex(pairs.ocid).fillna(NO_DAY).to_numpy(dtype=np.int64)
    reviewed = pairs.loc[pairs.first_filed > _VALID_DAY]
    # Known once the earlier tender has closed and its complaint is on record.
    reviewed_events = Events(reviewed.op, np.maximum(reviewed.first_filed, reviewed.closed))
    day = pairs.start.to_numpy()
    pairs["part"] = Events(pairs.op, pairs.closed).count(pairs.op, day, 1095)
    pairs["reviewed"] = reviewed_events.count(pairs.op, day, 1095)
    pairs["market_rate"] = (pairs.reviewed + 0.65) / (pairs.part + 10)
    complaint = OperatorComplaints(events)
    ocid, op = pairs.ocid.to_numpy(), pairs.op.to_numpy()
    pairs["cases_90"] = complaint.count(ocid, op, day, 90)
    pairs["gap"] = complaint.gap(ocid, op, day)
    in_category = linked.loc[linked.t_category.notna()]
    pairs["cases_category"] = Events(
        in_category.op + "|" + in_category.t_category.astype(str), in_category.day
    ).count((pairs.op + "|" + pairs.category).to_numpy(), day, 1095)
    grouped = pairs.groupby("ocid")
    f = pd.DataFrame(index=u.index)
    f["b2_market_rate_max"] = grouped.market_rate.max()
    f["b2_market_rate_mean"] = grouped.market_rate.mean()
    f["b2_market_rate_min"] = grouped.market_rate.min()
    f["b2_cases_90_sum"] = grouped.cases_90.sum()
    f["b2_cases_category_sum"] = grouped.cases_category.sum()
    f["b2_cases_category_max"] = grouped.cases_category.max()
    f["b2_days_since_complaint_min"] = grouped.gap.min()
    f.loc[u.start_day.isna()] = np.nan
    return f


def family_sim(
    u: pd.DataFrame, gold: pd.DataFrame, linked: pd.DataFrame, years, *, neighbours: int = 20
) -> pd.DataFrame:
    """Earlier tenders with similar titles (as-of TF-IDF nearest neighbours).

    For each target year the vectoriser is fitted on titles of tenders that
    started before 1 January of that year. Neighbours are restricted to
    tenders that started before the first day of the target tender's month and
    at most three years earlier. A neighbour counts as reviewed only when its
    first complaint was available before the target tender's own start day.
    """
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.neighbors import NearestNeighbors

    first = first_filings(linked).set_index("ocid").day
    first_filed = first.reindex(u.index).to_numpy(dtype=float)
    start = u.start.to_numpy()
    closed = u.closed.to_numpy()
    year = u.year.to_numpy(dtype=float)
    buyer = u.buyer.to_numpy()
    has_title = u.title_exact.ne("").to_numpy()
    log_value = np.log1p(u.value.clip(lower=0)).to_numpy(dtype=float)
    bidders = (
        gold.num_bidders.where(gold.bidder_data_observed).astype(float).reindex(u.index).to_numpy()
    )
    eligible_label = year >= 2020  # complete register coverage for label rates
    month = u.start_day.dt.to_period("M")
    columns = [
        "sim_top1", "sim_mean", "sim_rate", "sim_reviewed", "sim_label_neighbours",
        "sim_same_buyer_share", "sim_value_gap", "sim_bidders_ratio",
    ]  # fmt: skip
    out = np.full((len(u), len(columns)), np.nan)
    for target_year in years:
        cut = pd.Timestamp(year=target_year, month=1, day=1)
        history = (u.start_day < cut).to_numpy() & has_title
        if history.sum() < 100:
            continue
        vectoriser = TfidfVectorizer(
            min_df=2, ngram_range=(1, 2), sublinear_tf=True, max_features=50000
        )
        vectoriser.fit(u.title_exact[history])
        in_year = (u.start_day.dt.year == target_year).to_numpy() & has_title
        for period in sorted(month[in_year].unique()):
            query = np.flatnonzero(in_year & (month == period).to_numpy())
            month_start = period.start_time.to_datetime64().astype("datetime64[D]").astype(np.int64)
            candidate = np.flatnonzero(
                (start < month_start)
                & (start >= month_start - 1095)
                & (start > _VALID_DAY)
                & has_title
            )
            if len(candidate) < neighbours or not len(query):
                continue
            search = NearestNeighbors(n_neighbors=neighbours, metric="cosine", algorithm="brute")
            search.fit(vectoriser.transform(u.title_exact.iloc[candidate]))
            distance, index = search.kneighbors(vectoriser.transform(u.title_exact.iloc[query]))
            similarity = 1 - distance
            neighbour = candidate[index]
            weight = np.clip(similarity, 0, None)
            reviewed = first_filed[neighbour] < start[query][:, None]
            labelled = eligible_label[neighbour]
            weight_labelled = weight * labelled
            total = np.maximum(weight.sum(axis=1), 1e-9)
            out[query, 0] = similarity[:, 0]
            out[query, 1] = similarity.mean(axis=1)
            out[query, 2] = ((weight_labelled * reviewed).sum(axis=1) + 0.065) / (
                weight_labelled.sum(axis=1) + 1
            )
            out[query, 3] = (reviewed & labelled & (similarity > 0.5)).sum(axis=1)
            out[query, 4] = (labelled & (similarity > 0.5)).sum(axis=1)
            out[query, 5] = (weight * (buyer[neighbour] == buyer[query][:, None])).sum(
                axis=1
            ) / total
            out[query, 6] = (
                log_value[query]
                - (weight * np.nan_to_num(log_value[neighbour])).sum(axis=1) / total
            )
            # Bid counts of neighbours are usable only once those tenders have closed.
            known = ~np.isnan(bidders[neighbour]) & (closed[neighbour] < start[query][:, None])
            known_weight = (weight * known).sum(axis=1)
            expected = (weight * known * np.nan_to_num(bidders[neighbour])).sum(
                axis=1
            ) / np.maximum(known_weight, 1e-9)
            out[query, 7] = bidders[query] / np.maximum(expected, 0.5)
            out[query[known_weight <= 0], 7] = np.nan
    return pd.DataFrame(out, index=u.index, columns=columns)


BIDDER_FEATURES = [
    "bd_operators", "bd_consortium_bids", "bd_cases_max", "bd_cases_sum", "bd_cases_365_sum",
    "bd_cases_all_max", "bd_complainers", "bd_rate_max", "bd_rate_mean", "bd_cases_buyer_sum",
    "bd_part_max", "bd_part_mean", "bd_part_min", "bd_newcomers", "bd_buyer_known",
    "bd_incumbents", "bd_wins_max", "bd_win_rate_max", "bd_cases_second",
]  # fmt: skip
MARKET_FEATURES = [
    "b2_market_rate_max", "b2_market_rate_mean", "b2_market_rate_min", "b2_cases_90_sum",
    "b2_cases_category_sum", "b2_cases_category_max", "b2_days_since_complaint_min",
]  # fmt: skip
SIMILAR_FEATURES = [
    "sim_top1", "sim_mean", "sim_rate", "sim_reviewed", "sim_label_neighbours",
    "sim_same_buyer_share", "sim_value_gap", "sim_bidders_ratio",
]  # fmt: skip
HISTORY_FEATURES = BIDDER_FEATURES + MARKET_FEATURES + SIMILAR_FEATURES
TEXT_SCORE = "tx_title_logit"
NUMERIC_FEATURES = CLOSING_FEATURES + HISTORY_FEATURES + [TEXT_SCORE]

# Selected by protocol registration-high-recall-v2 on rolling folds 2022-2024
# (mean workload over the 80-95% recall band), then confirmed once on 2025.
MODEL_NAME = "history_d8_s5"
MODEL_SEEDS = (7, 19, 31, 43, 59)
MODEL_PARAMETERS = {
    "iterations": 450,
    "depth": 8,
    "learning_rate": 0.04,
    "l2_leaf_reg": 10,
    "auto_class_weights": None,
    "thread_count": 2,
    "verbose": False,
    "allow_writing_files": False,
}


def read_bids_and_awards(raw: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tenderers and award suppliers from compiled OCDS records (JSON lines).

    Award rows only describe an operator's past wins for *later* tenders.
    """
    bids, awards = [], []
    with open(raw) as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            ocid = record.get("ocid")
            tenderers = (record.get("tender") or {}).get("tenderers")
            if isinstance(tenderers, list):
                for item in tenderers:
                    bids.append((ocid, str(item.get("id") or ""), item.get("name") or ""))
            seen = set()
            for award in record.get("award") or record.get("awards") or []:
                amount = (award.get("value") or {}).get("amount")
                for supplier in award.get("suppliers") or []:
                    party = supplier.get("party") or supplier
                    identity = party.get("identity") or {}
                    row = (
                        ocid,
                        award.get("uID") or award.get("id") or "",
                        award.get("date") or "",
                        amount,
                        str(party.get("id") or ""),
                        party.get("name") or identity.get("legalName") or "",
                        str(identity.get("identificationNumber") or ""),
                    )
                    if row not in seen:
                        seen.add(row)
                        awards.append(row)
    award_columns = [
        "ocid", "award_uid", "award_date", "amount", "supplier_id", "supplier_name", "business_id",
    ]  # fmt: skip
    return (
        pd.DataFrame(bids, columns=["ocid", "tenderer_id", "tenderer_name"]),
        pd.DataFrame(awards, columns=award_columns),
    )


def read_register_cases(linked_cases_csv: Path) -> pd.DataFrame:
    """Linked register cases with a parsed filing day and missing OCIDs as NaN."""
    cases = pd.read_csv(linked_cases_csv, dtype=str, keep_default_na=False)
    cases["filed"] = pd.to_datetime(cases.filed_date, format="%Y-%m-%d", errors="coerce")
    cases["ocid"] = cases.ocid.replace("", np.nan)
    return cases


def build_history_features(
    gold: pd.DataFrame,
    labels: pd.DataFrame,
    cases: pd.DataFrame,
    bids: pd.DataFrame,
    awards: pd.DataFrame,
    *,
    years: Iterable[int] | None = None,
    allow_uncovered_years: bool = False,
) -> pd.DataFrame:
    """v1 features with the capped open period plus the three history groups."""
    base = build_registration_features(
        gold, labels, years=years, allow_uncovered_years=allow_uncovered_years
    )
    if "ocid" in gold:
        gold = gold.set_index("ocid", verify_integrity=True)
    u = universe(gold)
    scored_years = sorted(int(year) for year in gold.loc[base.index, "year"].dropna().unique())
    # Source-local start days can fall in the year after the canonical UTC year.
    similar_years = range(scored_years[0], scored_years[-1] + 2)
    history = pd.concat(
        [
            family_bidder(u, bids, awards, cases),
            family_bidder2(u, bids, cases),
            family_sim(u, gold, linked_cases(cases, u), similar_years),
        ],
        axis=1,
    )
    features = base.join(history[HISTORY_FEATURES].reindex(base.index))
    features["log_open_days"] = features.log_open_days.clip(upper=float(np.log1p(OPEN_DAYS_CAP)))
    features["text_group"] = (u.buyer + "|" + u.title_loose).reindex(base.index)
    return features.sort_index()


def _text_model():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    return make_pipeline(
        TfidfVectorizer(max_features=15000, min_df=3, ngram_range=(1, 2), sublinear_tf=True),
        LogisticRegression(
            C=0.3, max_iter=1500, class_weight="balanced", random_state=7, solver="liblinear"
        ),
    )


class HistoryRanker:
    """Five-seed CatBoost ranker on v1, history and title-score features."""

    def __init__(self, models, text_model):
        if len(models) != len(MODEL_SEEDS):
            raise ValueError("Require every frozen-seed estimator")
        self.models = models
        self.text_model = text_model

    def score(self, features: pd.DataFrame) -> pd.Series:
        if not features.index.is_unique:
            raise ValueError("Scoring requires unique OCIDs")
        values = features[CLOSING_FEATURES + HISTORY_FEATURES + CATEGORICAL].copy()
        values[TEXT_SCORE] = self.text_model.decision_function(features["text"])
        values = values[NUMERIC_FEATURES + CATEGORICAL]
        scores = np.mean([model.predict_proba(values)[:, 1] for model in self.models], axis=0)
        return pd.Series(scores, index=features.index, name="review_score")


def fit_history_ranker(features: pd.DataFrame, labels: pd.Series) -> HistoryRanker:
    """Fit the selected configuration; rows are used in sorted OCID order.

    The title score is cross-fitted: training rows receive out-of-fold values
    from folds grouped by buyer and title, so repeated procedures cannot leak
    their own outcome into the stacked input.
    """
    from catboost import CatBoostClassifier
    from sklearn.model_selection import GroupKFold

    if not features.index.is_unique or not labels.index.is_unique:
        raise ValueError("Training requires unique OCIDs")
    if set(features.index) != set(labels.index):
        raise ValueError("Training features and labels must cover identical OCIDs")
    if not labels.isin([0, 1]).all() or labels.nunique() != 2:
        raise ValueError("Training requires both binary registered-review outcomes")
    features = features.sort_index()
    target = labels.reindex(features.index).astype(int)
    text = features["text"]
    out_of_fold = np.zeros(len(features))
    splits = GroupKFold(n_splits=5).split(text, target, features["text_group"].to_numpy())
    for fit_index, hold_index in splits:
        model = _text_model().fit(text.iloc[fit_index], target.iloc[fit_index])
        out_of_fold[hold_index] = model.decision_function(text.iloc[hold_index])
    text_model = _text_model().fit(text, target)
    values = features[CLOSING_FEATURES + HISTORY_FEATURES + CATEGORICAL].copy()
    values[TEXT_SCORE] = out_of_fold
    values = values[NUMERIC_FEATURES + CATEGORICAL]
    models = []
    for seed in MODEL_SEEDS:
        model = CatBoostClassifier(**MODEL_PARAMETERS, random_seed=seed)
        model.fit(values, target, cat_features=CATEGORICAL)
        models.append(model)
    return HistoryRanker(models, text_model)
