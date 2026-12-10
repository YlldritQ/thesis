"""Experimental review ranking using historical product-market context.

Title similarity identifies observable peers, not interchangeable products or
legal competition. Recorded tenderer counts are not verified responsive bids.
The selected model excludes current-tender award/price/winner fields; compiled
notices and bidder lists still do not establish a prospective prediction.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn import config_context
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors
from threadpoolctl import threadpool_limits

from thesis.domain.features import normalise_supplier_business_id

from .ranking import CATEGORICAL, MODEL_PARAMETERS, MODEL_SEEDS, NOTICE_FEATURES, build_features

TITLE_STOP_WORDS = [
    "e",
    "i",
    "te",
    "per",
    "me",
    "ne",
    "dhe",
    "nga",
    "sipas",
    "nr",
    "viti",
    "vitin",
    "komuna",
    "komunes",
    "furnizim",
    "furnizimi",
    "sherbim",
    "sherbime",
    "sherbimeve",
    "punime",
    "punimet",
    "lot",
    "loti",
    "ritenderim",
    "tender",
    "ri",
]
MARKET_COLUMNS = [
    "market_peer_n",
    "market_title_based",
    "market_mean_similarity",
    "market_bid_observed_n",
    "market_single_bid_rate",
    "market_median_log_bidders",
    "market_current_bid_percentile",
    "market_single_bid_unusual",
    "market_open_days_percentile",
    "market_value_percentile",
    "market_price_ratio_percentile",
    "market_award_delay_percentile",
    "market_unique_suppliers",
    "market_hhi",
    "market_current_supplier_share",
    "minimum_archive_elapsed_log_days",
    "unawarded_elapsed_log_days",
]
EXCLUDED_CURRENT_OUTCOMES = {
    "market_price_ratio_percentile",
    "market_award_delay_percentile",
    "market_current_supplier_share",
    "unawarded_elapsed_log_days",
}
MARKET_CLOSE_FEATURES = (
    NOTICE_FEATURES
    + ["log_open_days", "log_bidders", "bidders_missing"]
    + [field for field in MARKET_COLUMNS if field not in EXCLUDED_CURRENT_OUTCOMES]
)
PEER_PARAMETERS = {
    "history_years": 3,
    "max_neighbors": 50,
    "preliminary_neighbors": 80,
    "min_title_cosine": 0.2,
    "max_value_factor": 10,
    "minimum_support": 5,
    "tfidf_min_df": 2,
    "tfidf_max_features": 12000,
    "tfidf_ngrams": [1, 2],
}


@dataclass
class MarketFeatureSet:
    frame: pd.DataFrame
    coverage: list[dict[str, int]]
    archive_reference_at: pd.Timestamp


def historical_market_rows(gold: pd.DataFrame, year: int) -> pd.DataFrame:
    """Exclude current/future years and unknown or late completed-award dates."""
    cutoff = pd.Timestamp(year=year, month=1, day=1, tz="UTC")
    return gold.loc[
        gold.year.between(year - 3, year - 1)
        & gold.was_awarded.eq(1)
        & gold.last_award_date.lt(cutoff)
        & gold.end_date.lt(cutoff)
    ].sort_index()


def _percentile(value: float, history: pd.Series | np.ndarray) -> float:
    values = np.asarray(history, dtype=float)
    values = values[np.isfinite(values)]
    if len(values) < 5 or not np.isfinite(value):
        return np.nan
    return float(((values < value).sum() + 0.5 * (values == value).sum()) / len(values))


def _semantic_neighbors(reference: pd.DataFrame, query: pd.DataFrame) -> dict:
    if len(reference) < 5:
        return {}
    vectorizer = TfidfVectorizer(
        stop_words=TITLE_STOP_WORDS,
        ngram_range=(1, 2),
        min_df=2,
        max_features=12000,
        sublinear_tf=True,
        dtype=np.float32,
    )
    try:
        vectors = vectorizer.fit_transform(reference.text)
        with config_context(working_memory=64), threadpool_limits(limits=2):
            model = NearestNeighbors(
                n_neighbors=min(80, len(reference)), metric="cosine", algorithm="brute", n_jobs=2
            ).fit(vectors)
            distances, neighbors = model.kneighbors(vectorizer.transform(query.text))
    except ValueError as exc:
        if "empty vocabulary" not in str(exc) and "After pruning" not in str(exc):
            raise
        return {}
    return {ocid: (1 - distances[i], neighbors[i]) for i, ocid in enumerate(query.index)}


def build_market_features(
    tenders: pd.DataFrame,
    awards: pd.DataFrame,
    historical_decisions: pd.DataFrame,
    years: Iterable[int],
    *,
    ocids: Iterable[str] | None = None,
    archive_reference_at: pd.Timestamp | None = None,
) -> MarketFeatureSet:
    """Build the frozen market feature definition without outcome-based tuning.

    Peers use only earlier calendar years and recorded awards completed before
    the target year. The default archive reference is the latest observed release
    or award event: a lower bound on capture time, not an invented timestamp for
    the original snapshot. An explicit reference permits reproducible replay.
    """
    gold = tenders.copy()
    if "ocid" in gold:
        gold = gold.set_index("ocid", verify_integrity=True)
    if not gold.index.is_unique:
        raise ValueError("Tender OCIDs must be unique")
    years = sorted({int(year) for year in years})
    needed = (
        gold.index[gold.year.isin(years)].sort_values()
        if ocids is None
        else pd.Index(sorted(ocids))
    )
    if not needed.is_unique or not needed.isin(gold.index).all():
        raise ValueError("Feature requests require unique OCIDs present in the source")
    if needed.empty:
        raise ValueError("At least one feature request is required")
    if not gold.loc[needed, "year"].isin(years).all():
        raise ValueError("Requested OCIDs fall outside the supplied feature years")
    base = build_features(gold, awards, historical_decisions, years).loc[needed]
    gold["buyer"] = gold.procuring_entity_id.fillna(gold.procuring_entity_name).astype(str)
    gold["text"] = gold.title.fillna("").map(
        lambda text: "".join(
            char
            for char in unicodedata.normalize("NFKD", text.lower())
            if not unicodedata.combining(char)
        )
    )
    gold["log_value"] = np.log1p(gold.estimated_value_eur.clip(lower=0))
    gold["observed_bids"] = gold.num_bidders.where(gold.bidder_data_observed).astype(float)
    gold["open_days"] = gold.days_tender_open.where(gold.days_tender_open.between(0, 365))
    gold["award_delay"] = gold.days_to_first_award.where(gold.days_to_first_award.between(0, 730))
    gold["same_ratio"] = gold.awarded_value_ratio.where(
        gold.num_lots.eq(1) & gold.n_awards.eq(1) & gold.awarded_value_ratio.between(0.01, 4)
    )
    source_awards = awards.copy()
    source_awards["supplier"] = source_awards.supplier_business_id.map(
        normalise_supplier_business_id
    )
    supplier = source_awards.groupby("ocid").agg(
        supplier=("supplier", "first"),
        n=("supplier", "count"),
        size=("supplier", "size"),
        unique=("supplier", "nunique"),
    )
    gold["supplier"] = supplier.supplier.where(
        supplier.n.eq(supplier["size"]) & supplier.unique.eq(1)
    )
    frames = []
    coverage = []
    for year in years:
        reference = historical_market_rows(gold, year)
        query = gold.loc[needed].loc[gold.loc[needed, "year"].eq(year)]
        if query.empty:
            continue
        outputs = []
        for key, group in query.groupby(["category", "procedure_subtype"], dropna=False):
            previous = reference.loc[
                reference.category.eq(key[0]) & reference.procedure_subtype.eq(key[1])
            ]
            neighbors = _semantic_neighbors(previous, group)
            values = previous.log_value.to_numpy(dtype=float)
            for ocid, row in group.iterrows():
                indices = np.array([], dtype=int)
                similarity = np.array([], dtype=float)
                semantic = 0
                if ocid in neighbors:
                    similarities, locations = neighbors[ocid]
                    valid = (similarities >= 0.2) & (
                        np.abs(values[locations] - float(row.log_value)) <= np.log(10)
                    )
                    indices = locations[valid][:50]
                    similarity = similarities[valid][:50]
                    semantic = int(len(indices) >= 5)
                if not semantic:
                    gap = np.abs(values - float(row.log_value))
                    indices = np.argsort(gap, kind="stable")
                    indices = indices[gap[indices] <= np.log(10)][:50]
                    similarity = np.array([], dtype=float)
                peers = previous.iloc[indices]
                count = len(peers)
                bids = peers.observed_bids.dropna().to_numpy(dtype=float)
                bid_count = len(bids)
                support = bid_count >= 5
                single_rate = (
                    float(((bids == 1).sum() + 1) / (bid_count + 2)) if support else np.nan
                )
                counts = peers.supplier.dropna().value_counts()
                supplier_count = int(counts.sum())
                current_share = (
                    (counts.get(row.supplier, 0) + 1) / (supplier_count + 2)
                    if supplier_count >= 5 and pd.notna(row.supplier)
                    else np.nan
                )
                outputs.append(
                    {
                        "ocid": ocid,
                        "market_peer_n": count,
                        "market_title_based": semantic,
                        "market_mean_similarity": float(similarity.mean())
                        if len(similarity)
                        else np.nan,
                        "market_bid_observed_n": bid_count,
                        "market_single_bid_rate": single_rate,
                        "market_median_log_bidders": float(np.median(np.log1p(bids)))
                        if support
                        else np.nan,
                        "market_current_bid_percentile": _percentile(row.observed_bids, bids),
                        "market_single_bid_unusual": (
                            1 - single_rate
                            if row.observed_bids == 1 and support
                            else (0 if pd.notna(row.observed_bids) and support else np.nan)
                        ),
                        "market_open_days_percentile": _percentile(row.open_days, peers.open_days),
                        "market_value_percentile": _percentile(row.log_value, peers.log_value),
                        "market_price_ratio_percentile": _percentile(
                            row.same_ratio, peers.same_ratio
                        ),
                        "market_award_delay_percentile": _percentile(
                            row.award_delay, peers.award_delay
                        ),
                        "market_unique_suppliers": len(counts) if count >= 5 else np.nan,
                        "market_hhi": float(((counts / supplier_count) ** 2).sum())
                        if supplier_count >= 5
                        else np.nan,
                        "market_current_supplier_share": current_share,
                    }
                )
        frame = pd.DataFrame(outputs).set_index("ocid")
        frames.append(frame)
        coverage.append(
            {
                "year": year,
                "queries": len(query),
                "reference": len(reference),
                "semantic_support": int(frame.market_title_based.sum()),
                "sufficient_support": int(frame.market_peer_n.ge(5).sum()),
            }
        )
    market = pd.concat(frames).reindex(needed)
    anchor = (
        pd.Timestamp(archive_reference_at)
        if archive_reference_at is not None
        else max(gold.release_date.max(), gold.last_award_date.max())
    )
    if pd.isna(anchor) or anchor.tzinfo is None:
        raise ValueError("Archive reference must be a known timestamp with timezone")
    age = ((anchor - gold.loc[needed, "end_date"]).dt.total_seconds() / 86400).clip(0, 3650)
    market["minimum_archive_elapsed_log_days"] = np.log1p(age)
    market["unawarded_elapsed_log_days"] = np.log1p(age).where(
        gold.loc[needed, "was_awarded"].eq(0), 0.0
    )
    return MarketFeatureSet(base.join(market), coverage, anchor)


@dataclass
class MarketReviewRanker:
    """Frozen experimental retrieval model; scores are not fraud probabilities."""

    models: list[Any]

    def score(self, features: pd.DataFrame) -> pd.Series:
        values = features[MARKET_CLOSE_FEATURES + CATEGORICAL]
        predictions = [model.predict_proba(values)[:, 1] for model in self.models]
        return pd.Series(np.mean(predictions, axis=0), index=features.index, name="review_score")


def fit_market_ranker(
    features: pd.DataFrame, labels: pd.Series, *, sample_weight: np.ndarray | None = None
) -> MarketReviewRanker:
    try:
        from catboost import CatBoostClassifier
    except ImportError as exc:
        raise RuntimeError(
            "Install optional review-ranking dependencies to train the model"
        ) from exc
    if not labels.index.is_unique or not labels.isin([0, 1]).all() or labels.nunique() != 2:
        raise ValueError("Training requires unique tender labels containing both 0 and 1")
    values = features.loc[labels.index, MARKET_CLOSE_FEATURES + CATEGORICAL]
    models = []
    for seed in MODEL_SEEDS:
        model = CatBoostClassifier(**MODEL_PARAMETERS, random_seed=seed)
        model.fit(values, labels, cat_features=CATEGORICAL, sample_weight=sample_weight)
        models.append(model)
    return MarketReviewRanker(models)
