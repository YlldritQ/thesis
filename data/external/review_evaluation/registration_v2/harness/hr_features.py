"""Candidate feature families for protocol registration-high-recall-v2.

Time validity (protocol classes) is declared per family in FAMILY_TIMING.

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
so it never sees its own complaints, bidders or awards as history, even when a
compiled date was revised after a complaint. Features of a tender therefore
depend only on tenders that started before it and on complaints filed before
it (checked by truncation in hr_audit_asof.py).
"""

from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd
from hr_data import local_day

FAMILY_TIMING = {
    "ident": "notice",
    "lots": "notice",
    "calendar": "notice + history_as_of (cal_buyer_tenders_30)",
    "buyertype": "notice",
    "asof_buyer": "notice + history_as_of",
    "repeat": "notice + history_as_of",
    "bidder": "closing + history_as_of",
    "bidder2": "closing + history_as_of",
    "bidder_id": "closing + history_as_of (ordering only)",
    "sim": "notice + history_as_of (label rates); closing (sim_bidders_ratio only)",
    "field": "notice + history_as_of (fld_regular*, fld_rate_weighted); "
    "closing + history_as_of (fld_absent*, fld_present_share, fld_new_to_market)",
}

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
    u["buyer_name"] = gold.procuring_entity_name.fillna("").astype(str)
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
    u["tender_id"] = gold.tender_id.fillna("").astype(str)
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


def family_asof_buyer(u: pd.DataFrame, linked: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=u.index)
    first = first_filings(linked)
    bc = (u.buyer + "|" + u.category).to_numpy()
    cp = (u.category + "|" + u.procedure).to_numpy()
    starts = Events(u.buyer, u.start)
    case_buyer = Events(linked.t_buyer, linked.day)
    first_buyer = Events(first.t_buyer, first.day)
    for window in (365, 1095):
        tenders = starts.count(u.buyer, u.start, window)
        reviewed = first_buyer.count(u.buyer, u.start, window)
        f[f"ab_tenders_{window}"] = tenders
        f[f"ab_reviewed_{window}"] = reviewed
        f[f"ab_rate_{window}"] = (reviewed + 1.3) / (tenders + 20)
    f["ab_cases_365"] = case_buyer.count(u.buyer, u.start, 365)
    f["ab_cases_90"] = case_buyer.count(u.buyer, u.start, 90)
    f["ab_days_since_case"] = case_buyer.gap(u.buyer, u.start)
    tenders_bc = Events(bc, u.start).count(bc, u.start, 1095)
    reviewed_bc = Events(first.t_buyer + "|" + first.t_category, first.day).count(bc, u.start, 1095)
    f["ab_bc_tenders_1095"] = tenders_bc
    f["ab_bc_reviewed_1095"] = reviewed_bc
    f["ab_bc_rate_1095"] = (reviewed_bc + 1.3) / (tenders_bc + 20)
    tenders_cp = Events(cp, u.start).count(cp, u.start, 365)
    reviewed_cp = Events(first.t_category + "|" + first.t_procedure, first.day).count(
        cp, u.start, 365
    )
    f["ab_cp_rate_365"] = (reviewed_cp + 6.5) / (tenders_cp + 100)
    return f


def family_repeat(u: pd.DataFrame, linked: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=u.index)
    first = first_filings(linked)
    has_title = u.title_loose.ne("").to_numpy()
    for name, column in (("exact", "title_exact"), ("loose", "title_loose")):
        key = (u.buyer + "|" + u[column]).to_numpy()
        starts = Events(key, u.start)
        reviewed = Events(first.t_buyer + "|" + first["t_" + column], first.day)
        f[f"rep_{name}_prev_1095"] = starts.count(key, u.start, 1095)
        f[f"rep_{name}_reviewed_1095"] = reviewed.count(key, u.start, 1095)
        if name == "loose":
            f["rep_loose_days_since_prev"] = starts.gap(key, u.start)
            cases = Events(linked.t_buyer + "|" + linked["t_" + column], linked.day)
            f["rep_loose_cases_1095"] = cases.count(key, u.start, 1095)
    # The same subject at any buyer (e.g. recurring fuel or security tenders).
    tenders = Events(u.title_loose, u.start).count(u.title_loose, u.start, 1095)
    reviewed = Events(first.t_title_loose, first.day).count(u.title_loose, u.start, 1095)
    f["rep_title_prev_1095"] = tenders
    f["rep_title_reviewed_1095"] = reviewed
    f["rep_title_rate_1095"] = (reviewed + 0.65) / (tenders + 10)
    f.loc[~has_title, [c for c in f.columns if c.startswith("rep_")]] = np.nan
    return f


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


def family_bidder_id(u: pd.DataFrame, bids: pd.DataFrame, cases: pd.DataFrame):
    """Identity of the most litigious and the most active bidding operators."""
    _, pairs = bid_pairs(u, bids)
    events = register_events(cases, u)
    day = pairs.start.to_numpy()
    pairs["cases"] = OperatorComplaints(events).count(
        pairs.ocid.to_numpy(), pairs.op.to_numpy(), day, 1095
    )
    pairs["part"] = Events(pairs.op, pairs.closed).count(pairs.op, day, 1095)
    litigious = pairs.sort_values(
        ["ocid", "cases", "part", "op"], ascending=[True, False, False, True], kind="mergesort"
    )
    litigious["position"] = litigious.groupby("ocid").cumcount()
    active = pairs.sort_values(
        ["ocid", "part", "op"], ascending=[True, False, True], kind="mergesort"
    )
    f = pd.DataFrame(index=u.index)
    f["bid_litigious_1"] = (
        litigious.loc[litigious.position.eq(0)].set_index("ocid").op.reindex(u.index)
    )
    f["bid_litigious_2"] = (
        litigious.loc[litigious.position.eq(1)].set_index("ocid").op.reindex(u.index)
    )
    f["bid_most_active"] = active.drop_duplicates("ocid").set_index("ocid").op.reindex(u.index)
    f = f.fillna("none").astype(str)
    f.loc[u.start_day.isna()] = "none"
    return f, list(f.columns)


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


def family_field(
    u: pd.DataFrame, bids: pd.DataFrame, cases: pd.DataFrame, *, window: int = 1095
) -> pd.DataFrame:
    """The usual field of a buyer-category market and who is missing from it.

    Regular operators are those that bid in at least two tenders of the same
    buyer and category that closed in the three years before the target start.
    """
    from collections import Counter, deque

    members, _ = bid_pairs(u, bids)
    members = members.drop_duplicates(["ocid", "op"])
    ops_of = members.groupby("ocid").op.agg(list).to_dict()
    market = (u.buyer + "|" + u.category).to_numpy()
    start, closed = u.start.to_numpy(), u.closed.to_numpy()
    ocids = u.index.to_numpy()
    rows = []  # (target position, operator, participations, present)
    regular_count = np.full(len(u), np.nan)
    new_to_market = np.full(len(u), np.nan)
    frame = pd.DataFrame({"m": market})
    for _, positions in frame.groupby("m", sort=False).indices.items():
        valid = positions[start[positions] > _VALID_DAY]
        targets = valid[np.argsort(start[valid], kind="mergesort")]
        history = positions[closed[positions] > _VALID_DAY]
        history = history[np.argsort(closed[history], kind="mergesort")]
        counter, active, pointer = Counter(), deque(), 0
        for target in targets:
            day = start[target]
            while pointer < len(history) and closed[history[pointer]] < day:
                event = history[pointer]
                operators = ops_of.get(ocids[event], [])
                counter.update(operators)
                active.append((closed[event], operators))
                pointer += 1
            while active and active[0][0] < day - window:
                _, operators = active.popleft()
                counter.subtract(operators)
            present = set(ops_of.get(ocids[target], []))
            regulars = 0
            for operator, count in counter.items():
                if count >= 2:
                    regulars += 1
                    rows.append((target, operator, count, operator in present))
            regular_count[target] = regulars
            if ocids[target] in ops_of:
                new_to_market[target] = sum(counter.get(operator, 0) <= 0 for operator in present)
    f = pd.DataFrame(index=u.index)
    f["fld_regulars"] = regular_count
    f["fld_new_to_market"] = new_to_market
    table = pd.DataFrame(rows, columns=["target", "op", "n", "present"])
    events = register_events(cases, u)
    table["cases"] = OperatorComplaints(events).count(
        ocids[table.target.to_numpy()],
        table.op.to_numpy(),
        start[table.target.to_numpy()],
        window,
    )
    table["complainer"] = table.cases.gt(0).astype(float)
    table["weighted"] = table.n * (table.cases + 0.5) / (table.n + 10)
    grouped = table.groupby("target")
    aggregate = pd.DataFrame(
        {
            "fld_regular_cases": grouped.cases.sum(),
            "fld_regular_complainers": grouped.complainer.sum(),
            "fld_regular_cases_max": grouped.cases.max(),
            "fld_rate_weighted": grouped.weighted.sum() / grouped.n.sum(),
        }
    )
    absent = table.loc[~table.present].groupby("target")
    closing = pd.DataFrame(
        {
            "fld_absent_regulars": absent.size(),
            "fld_absent_cases": absent.cases.sum(),
            "fld_absent_complainers": absent.complainer.sum(),
        }
    )
    has_start = start > _VALID_DAY
    for name, values in aggregate.items():
        column = np.zeros(len(u))
        column[values.index.to_numpy()] = values.to_numpy()
        f[name] = np.where(has_start, column, np.nan)
    has_bids = np.array([ocid in ops_of for ocid in ocids]) & has_start
    for name, values in closing.items():
        column = np.zeros(len(u))
        column[values.index.to_numpy()] = values.to_numpy()
        f[name] = np.where(has_bids, column, np.nan)
    f["fld_present_share"] = np.where(
        has_bids, 1 - f.fld_absent_regulars.fillna(0) / f.fld_regulars.clip(lower=1), np.nan
    )
    return f


def family_ident(u: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Structure of the official procurement number (buyer-yy-seq-type-value-proc)."""
    parts = u.tender_id.str.strip().str.split("-")
    ok = parts.str.len().ge(6)
    f = pd.DataFrame(index=u.index)
    f["id_contract_type"] = parts.str[-3].where(ok, "missing").fillna("missing").astype(str)
    f["id_value_class"] = parts.str[-2].where(ok, "missing").fillna("missing").astype(str)
    f.loc[~f.id_contract_type.str.fullmatch(r"\d"), "id_contract_type"] = "missing"
    f.loc[~f.id_value_class.str.fullmatch(r"\d"), "id_value_class"] = "missing"
    id_year = pd.to_numeric(parts.str[-5].where(ok), errors="coerce")
    f["id_year_gap"] = u.year.astype(float) - (2000 + id_year)
    f["id_sequence"] = pd.to_numeric(parts.str[-4].where(ok), errors="coerce")
    return f, ["id_contract_type", "id_value_class"]


def family_lots(u: pd.DataFrame, gold: pd.DataFrame, lots: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=u.index)
    part = lots.loc[lots.ocid.isin(u.index) & lots.lot_value.gt(0)]
    grouped = part.groupby("ocid").lot_value
    total = grouped.sum()
    f["lot_max_share"] = (grouped.max() / total).reindex(u.index)
    f["lot_value_cv"] = (grouped.std(ddof=0) / grouped.mean()).reindex(u.index)
    f["lot_log_min_value"] = np.log1p(grouped.min()).reindex(u.index)
    value = u.value
    f["lot_sum_ratio"] = (gold.lots_value_sum / value.where(value > 0)).clip(0, 10)
    f["value_round_1000"] = (value.gt(0) & (value % 1000 == 0)).astype(float)
    f["value_round_10000"] = (value.gt(0) & (value % 10000 == 0)).astype(float)
    f["log_value_per_lot"] = np.log1p(value.clip(lower=0) / gold.num_lots.clip(lower=1))
    titles = lots.loc[lots.ocid.isin(u.index)].assign(chars=lambda d: d.lot_title.str.len())
    f["lot_title_chars_mean"] = titles.groupby("ocid").chars.mean().reindex(u.index)
    return f


def family_calendar(u: pd.DataFrame, gold: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=u.index)
    f["cal_start_dow"] = u.start_day.dt.dayofweek.astype(float)
    f["cal_start_dom"] = u.start_day.dt.day.astype(float)
    f["cal_days_to_year_end"] = (
        pd.to_datetime(u.start_day.dt.year.astype("Int64").astype(str) + "-12-31", errors="coerce")
        - u.start_day
    ).dt.days.astype(float)
    f["cal_end_dow"] = u.end_day.dt.dayofweek.astype(float)
    f["cal_reported_days"] = gold.duration_reported_days.where(
        gold.duration_reported_days.between(0, 365)
    )
    f["cal_buyer_tenders_30"] = Events(u.buyer, u.start).count(u.buyer, u.start, 30)
    return f


_BUYER_TYPES = [
    ("municipality", r"\bkomun|\bkk\b|opstina|opcina"),
    ("ministry", r"ministri|zyra e kryeministrit|\bzkm\b"),
    ("health", r"spital|shskuk|qkuk|klinik|shendet|mjekes|qkmf|barnator|stomatolog"),
    ("education", r"universitet|fakultet|shkoll|kolegj|akademi|arsim|student"),
    ("enterprise", r"\bkek\b|kostt|trepc|telekom|posta|hekurudh|infrakos|trainkos|ujesjell|"
     r"mbeturin|pastrimi|hidro|ngrohtor|termokos|aeroport|\bkrm\b|\bkru\b|\bnp\b|\bnpl\b|\bnpb\b|"
     r"ndermarrj|korporat|sh\s*a\b|operator"),
    ("agency", r"agjenci|agjension|autoritet|komision|institut|zyra|inspektorat|fond"),
    ("justice_security", r"polici|\bfsk\b|dogan|gjyq|gjykat|prokuror|burg|sigurise|korrektues"),
]  # fmt: skip


def family_buyertype(u: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    name = u.buyer_name.map(_ascii)
    kind = pd.Series("other", index=u.index)
    for label, pattern in reversed(_BUYER_TYPES):
        kind = kind.mask(name.str.contains(pattern, regex=True), label)
    return pd.DataFrame({"buyer_type": kind}), ["buyer_type"]


FAMILY_TIMING["rival"] = (
    "closing + history_as_of; rv_buyer_complainants is notice + history_as_of"
)


def family_rival(
    u: pd.DataFrame, bids: pd.DataFrame, awards: pd.DataFrame, cases: pd.DataFrame, *, max_ops: int = 40
) -> pd.DataFrame:
    """Relations between the bidding operators, as of the tender start.

    A complaint by operator o on an earlier tender where operator p bid (or
    won) links the pair once that complaint is on record and that tender has
    closed (or was awarded). Co-bidding links a pair once the shared tender
    has closed. All events follow the availability rule of this module.
    """
    from collections import Counter, deque

    _, pairs = bid_pairs(u, bids)
    ops_of = pairs.groupby("ocid").op.agg(list).to_dict()
    events = register_events(cases, u)
    linked = events.loc[events.linked & (events.day > _VALID_DAY)]
    won = past_awards(u, awards)
    winners_of = won.groupby("ocid").ops.agg(set).to_dict()
    win_day = won.groupby("ocid").day.min().to_dict()
    closed = u.closed.to_dict()
    start = u.start.to_dict()

    bid_keys, bid_days, win_keys, win_days = [], [], [], []
    for ocid, op, day in zip(linked.ocid, linked.op, linked.day):
        others = ops_of.get(ocid, [])
        if closed.get(ocid, NO_DAY) > _VALID_DAY and len(others) <= max_ops:
            known = max(day, closed[ocid])
            for other in others:
                if other != op:
                    bid_keys.append(op + "|" + other)
                    bid_days.append(known)
        for other in winners_of.get(ocid, ()):
            if other != op:
                win_keys.append(op + "|" + other)
                win_days.append(max(day, win_day[ocid]))
    complained_where_bid = Events(bid_keys, np.array(bid_days, dtype=np.int64))
    complained_where_won = Events(win_keys, np.array(win_days, dtype=np.int64))
    co_keys, co_days = [], []
    for ocid, operators in ops_of.items():
        if 1 < len(operators) <= max_ops and closed.get(ocid, NO_DAY) > _VALID_DAY:
            for a in operators:
                for b in operators:
                    if a < b:
                        co_keys.append(a + "|" + b)
                        co_days.append(closed[ocid])
    co_bids = Events(co_keys, np.array(co_days, dtype=np.int64))

    target, ordered, unordered, days = [], [], [], []
    for ocid, operators in ops_of.items():
        if 1 < len(operators) <= max_ops and start.get(ocid, NO_DAY) > _VALID_DAY:
            for a in operators:
                for b in operators:
                    if a != b:
                        target.append(ocid)
                        ordered.append(a + "|" + b)
                        unordered.append(min(a, b) + "|" + max(a, b))
                        days.append(start[ocid])
    table = pd.DataFrame({"ocid": target, "pair": ordered})
    day = np.array(days, dtype=np.int64)
    table["bid"] = complained_where_bid.count(ordered, day, 1095)
    table["won"] = complained_where_won.count(ordered, day, 1095)
    table["co"] = co_bids.count(unordered, day, 1095)
    table["linked_pair"] = table.bid.gt(0).astype(float)
    table["stranger"] = table.co.eq(0).astype(float)
    grouped = table.groupby("ocid")
    f = pd.DataFrame(index=u.index)
    f["rv_pair_cases_sum"] = grouped.bid.sum()
    f["rv_pair_cases_max"] = grouped.bid.max()
    f["rv_pairs_with_history"] = grouped.linked_pair.sum()
    f["rv_vs_winner_cases_sum"] = grouped.won.sum()
    f["rv_cobid_mean"] = grouped.co.mean()
    f["rv_cobid_max"] = grouped.co.max()
    f["rv_stranger_share"] = grouped.stranger.mean()

    # Per operator: contested wins, complaints per loss, complaints as an outsider, value league.
    day = pairs.start.to_numpy()
    complaint = OperatorComplaints(events)
    ocid, op = pairs.ocid.to_numpy(), pairs.op.to_numpy()
    pairs["cases"] = complaint.count(ocid, op, day, 1095)
    pairs["part"] = Events(pairs.op, pairs.closed).count(pairs.op, day, 1095)
    pairs["wins"] = Events(won.ops, won.day).count(pairs.op, day, 1095)
    first = first_filings(linked).set_index("ocid").day.to_dict()
    contested = won.loc[won.ocid.isin(first)].copy()
    contested["known"] = np.maximum(contested.day.to_numpy(), contested.ocid.map(first).to_numpy(dtype=np.int64))
    pairs["contested"] = Events(contested.ops, contested.known).count(pairs.op, day, 1095)
    bidder_sets = {key: set(value) for key, value in ops_of.items()}
    inside = linked.loc[[o in bidder_sets.get(t, ()) for o, t in zip(linked.op, linked.ocid)]]
    pairs["inside"] = Events(inside.op, np.maximum(inside.day.to_numpy(), inside.ocid.map(closed).to_numpy(dtype=np.int64))).count(pairs.op, day, 1095)
    pairs["contested_rate"] = (pairs.contested + 0.5) / (pairs.wins + 5)
    pairs["per_loss"] = (pairs.cases + 0.5) / ((pairs.part - pairs.wins).clip(lower=0) + 5)
    pairs["outsider"] = (pairs.cases - pairs.inside).clip(lower=0)
    # Typical size of the tenders an operator has bid on before.
    log_value = np.log1p(u.value.clip(lower=0))
    history = pairs.assign(v=log_value.reindex(pairs.ocid).to_numpy())
    history = history.loc[(history.closed > _VALID_DAY) & history.v.notna()].sort_values("closed", kind="mergesort")
    league = np.full(len(pairs), np.nan)
    groups = {key: (part.closed.to_numpy(), np.cumsum(part.v.to_numpy())) for key, part in history.groupby("op", sort=False)}
    for key, index in pd.DataFrame({"k": op}).groupby("k", sort=False).indices.items():
        if key in groups:
            when, total = groups[key]
            n = np.searchsorted(when, day[index], "left")
            has = n > 0
            values = np.full(len(index), np.nan)
            values[has] = total[n[has] - 1] / n[has]
            league[index] = values
    pairs["above_league"] = log_value.reindex(pairs.ocid).to_numpy() - league
    per = pairs.groupby("ocid")
    f["rv_contested_win_rate_max"] = per.contested_rate.max()
    f["rv_contested_wins_sum"] = per.contested.sum()
    f["rv_cases_per_loss_max"] = per.per_loss.max()
    f["rv_outsider_cases_sum"] = per.outsider.sum()
    f["rv_above_league_max"] = per.above_league.max()
    f["rv_above_league_min"] = per.above_league.min()
    single = f.rv_pair_cases_sum.isna() & f.rv_contested_wins_sum.notna()
    for column in ("rv_pair_cases_sum", "rv_pair_cases_max", "rv_pairs_with_history", "rv_vs_winner_cases_sum"):
        f.loc[single, column] = 0.0

    # Distinct operators that complained against the buyer in the last three years.
    pool = np.full(len(u), np.nan)
    present = np.full(len(u), np.nan)
    position = {ocid: i for i, ocid in enumerate(u.index)}
    buyer_cases = {key: part.sort_values("day", kind="mergesort") for key, part in linked.groupby("t_buyer", sort=False)}
    for buyer, part in u.loc[u.start > _VALID_DAY].sort_values("start", kind="mergesort").groupby("buyer", sort=False):
        history = buyer_cases.get(buyer)
        counter, active, pointer = Counter(), deque(), 0
        when = history.day.to_numpy() if history is not None else np.array([], dtype=np.int64)
        who = history.op.to_numpy() if history is not None else np.array([], dtype=object)
        for ocid, begin in zip(part.index, part.start.to_numpy()):
            while pointer < len(when) and when[pointer] < begin:
                counter[who[pointer]] += 1
                active.append((when[pointer], who[pointer]))
                pointer += 1
            while active and active[0][0] < begin - 1095:
                _, gone = active.popleft()
                counter[gone] -= 1
                if counter[gone] <= 0:
                    del counter[gone]
            i = position[ocid]
            pool[i] = len(counter)
            if ocid in bidder_sets:
                present[i] = sum(1 for operator in bidder_sets[ocid] if operator in counter)
    f["rv_buyer_complainants"] = pool
    f["rv_buyer_complainants_present"] = present
    f.loc[u.start_day.isna()] = np.nan
    return f


FAMILY_TIMING["expected"] = (
    "notice + history_as_of (ex_field*, ex_prior_complainants); closing (ex_absent*, ex_returning*)"
)


def family_expected(
    u: pd.DataFrame, bids: pd.DataFrame, cases: pd.DataFrame, years, *, neighbours: int = 20
) -> pd.DataFrame:
    """Operators seen on similar earlier tenders: the expected field of a tender.

    Neighbours are the similar-title tenders of ``family_sim`` that had closed
    before the target start. Their bidders form the expected field; their
    complainants (complaints on record before the target start) are the
    operators most likely to contest the same subject again.
    """
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.neighbors import NearestNeighbors

    _, pairs = bid_pairs(u, bids)
    ops_of = pairs.groupby("ocid").op.agg(list).to_dict()
    events = register_events(cases, u)
    linked = events.loc[events.linked & (events.day > _VALID_DAY)]
    complained = {}
    for ocid, op, day in zip(linked.ocid, linked.op, linked.day):
        complained.setdefault(ocid, []).append((op, day))
    start, closed = u.start.to_numpy(), u.closed.to_numpy()
    buyer = u.buyer.to_numpy()
    ocids = u.index.to_numpy()
    has_title = u.title_exact.ne("").to_numpy()
    month = u.start_day.dt.to_period("M")
    rows = []  # (target position, operator, similarity weight, present)
    columns = ["ex_prior_complainants", "ex_returning_complainants", "ex_returning_same_buyer", "ex_neighbours_closed"]
    out = np.full((len(u), len(columns)), np.nan)
    for target_year in years:
        cut = pd.Timestamp(year=target_year, month=1, day=1)
        history = (u.start_day < cut).to_numpy() & has_title
        if history.sum() < 100:
            continue
        vectoriser = TfidfVectorizer(min_df=2, ngram_range=(1, 2), sublinear_tf=True, max_features=50000)
        vectoriser.fit(u.title_exact[history])
        in_year = (u.start_day.dt.year == target_year).to_numpy() & has_title
        for period in sorted(month[in_year].unique()):
            query = np.flatnonzero(in_year & (month == period).to_numpy())
            month_start = period.start_time.to_datetime64().astype("datetime64[D]").astype(np.int64)
            candidate = np.flatnonzero((start < month_start) & (start >= month_start - 1095) & (start > _VALID_DAY) & has_title)
            if len(candidate) < neighbours or not len(query):
                continue
            search = NearestNeighbors(n_neighbors=neighbours, metric="cosine", algorithm="brute")
            search.fit(vectoriser.transform(u.title_exact.iloc[candidate]))
            distance, index = search.kneighbors(vectoriser.transform(u.title_exact.iloc[query]))
            for row, q in enumerate(query):
                present = set(ops_of.get(ocids[q], ()))
                field, prior, returning, returning_buyer, usable = {}, set(), set(), set(), 0
                for d, n in zip(distance[row], candidate[index[row]]):
                    weight = 1 - d
                    if weight < 0.3:
                        continue
                    if closed[n] > _VALID_DAY and closed[n] < start[q]:
                        usable += 1
                        for operator in ops_of.get(ocids[n], ()):
                            field[operator] = field.get(operator, 0.0) + weight
                    for operator, day in complained.get(ocids[n], ()):
                        if day < start[q]:
                            prior.add(operator)
                            if operator in present:
                                returning.add(operator)
                                if buyer[n] == buyer[q]:
                                    returning_buyer.add(operator)
                has_bids = ocids[q] in ops_of
                out[q] = (len(prior), len(returning) if has_bids else np.nan, len(returning_buyer) if has_bids else np.nan, usable)
                for operator, weight in field.items():
                    rows.append((q, operator, weight, operator in present))
    f = pd.DataFrame(out, index=u.index, columns=columns)
    table = pd.DataFrame(rows, columns=["target", "op", "w", "present"])
    target = table.target.to_numpy()
    table["cases"] = OperatorComplaints(events).count(ocids[target], table.op.to_numpy(), start[target], 1095)
    table["complainer"] = table.cases.gt(0).astype(float)
    table["weighted"] = table.w * table.cases
    grouped = table.groupby("target")
    absent = table.loc[~table.present].groupby("target")
    aggregate = {
        "ex_field_operators": grouped.size(),
        "ex_field_complainers": grouped.complainer.sum(),
        "ex_field_cases_weighted": grouped.weighted.sum() / grouped.w.sum(),
        "ex_field_cases_max": grouped.cases.max(),
    }
    closing = {
        "ex_absent_operators": absent.size(),
        "ex_absent_complainers": absent.complainer.sum(),
        "ex_absent_cases_max": absent.cases.max(),
    }
    scored = f.ex_neighbours_closed.notna().to_numpy()
    has_bids = np.array([ocid in ops_of for ocid in ocids]) & scored
    for name, values in aggregate.items():
        column = np.zeros(len(u))
        column[values.index.to_numpy()] = values.to_numpy()
        f[name] = np.where(scored, column, np.nan)
    for name, values in closing.items():
        column = np.zeros(len(u))
        column[values.index.to_numpy()] = values.to_numpy()
        f[name] = np.where(has_bids, column, np.nan)
    return f
