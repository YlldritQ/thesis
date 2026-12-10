"""Experimental retrospective retrieval of published procurement remedies.

This ranker learns from reviewed outcomes. Its scores are not probabilities of
fraud or legal findings. Compiled source fields can reflect later revisions, so
this module does not claim to reconstruct predictions made before a decision.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from thesis.domain.features import normalise_supplier_business_id

CATEGORICAL = ["buyer", "category", "procedure_subtype", "award_criteria"]
NOTICE_FEATURES = [
    "log_estimated_eur",
    "num_lots",
    "title_words",
    "title_chars",
    "retender",
    "buyer_log_count",
    "buyer_log_mean_value",
    "buyer_value_percentile",
    "category_value_percentile",
    "buyer_log_corrective_count",
    "buyer_corrective_rate",
    "buyer_log_adjudicated_count",
    "buyer_adjudicated_corrective_rate",
]
RETROSPECTIVE_FEATURES = NOTICE_FEATURES + [
    "log_open_days",
    "log_bidders",
    "bidders_missing",
    "was_awarded",
    "log_n_awards",
    "log_award_delay",
    "log_awarded_eur",
    "same_scope_log_ratio",
    "strong_price_excess",
    "historical_pair_log_count",
    "historical_supplier_buyer_share",
    "historical_buyer_supplier_share",
    "historical_buyer_supplier_value_share",
]
MODEL_PARAMETERS = {
    "iterations": 250,
    "depth": 4,
    "learning_rate": 0.035,
    "l2_leaf_reg": 10,
    "boosting_type": "Ordered",
    "auto_class_weights": "SqrtBalanced",
    "thread_count": 2,
    "verbose": False,
    "allow_writing_files": False,
}
MODEL_SEEDS = (7, 19)
AUXILIARY_WEIGHT = 0.25


def _normalise_id(value: str) -> str:
    return "".join(unicodedata.normalize("NFKC", value).split()).casefold()


def exact_decisions(decisions: pd.DataFrame, tenders: pd.DataFrame) -> pd.DataFrame:
    """Match unique procurement IDs and keep dated, source-linked outcomes."""
    rows = decisions.copy()
    required = {"tender_id", "decision_date", "outcome", "evidence_url"}
    if missing := required.difference(rows.columns):
        raise ValueError(f"Missing decision columns: {sorted(missing)}")
    keys = tenders.tender_id.fillna("").map(_normalise_id)
    unique = keys.loc[keys.ne("") & ~keys.duplicated(keep=False)]
    mapping = pd.Series(unique.index, index=unique.to_numpy())
    matched = rows.tender_id.fillna("").map(_normalise_id).map(mapping)
    supplied = rows.get("ocid", pd.Series("", index=rows.index)).fillna("").astype(str).str.strip()
    conflicting_id = supplied.ne("") & supplied.ne(matched)
    rows["ocid"] = matched
    rows["label"] = rows.outcome.map({"corrective": 1, "no_corrective": 0})
    dates = pd.to_datetime(rows.decision_date, format="ISO8601", errors="coerce", utc=True)
    published = pd.to_datetime(
        rows.get("publication_date", pd.Series(pd.NaT, index=rows.index)),
        format="ISO8601",
        errors="coerce",
        utc=True,
    )
    rows["available"] = pd.concat([dates, published], axis=1).max(axis=1)
    eligible = (
        rows.ocid.notna()
        & rows.label.notna()
        & dates.notna()
        & published.notna()
        & published.ge(dates)
        & ~conflicting_id
        & rows.evidence_url.fillna("").str.startswith("https://")
    )
    return rows.loc[eligible]


def labels_before(decisions: pd.DataFrame, year: int) -> pd.Series:
    """Any recorded remedy before the cutoff; no label for unreviewed tenders."""
    cutoff = pd.Timestamp(year=year, month=1, day=1, tz="UTC")
    return decisions.loc[decisions.available.lt(cutoff)].groupby("ocid").label.max().astype(int)


def _group_percentile(
    query: pd.DataFrame, history: pd.DataFrame, field: str, group: str
) -> pd.Series:
    result = pd.Series(np.nan, index=query.index, dtype=float)
    references = {key: rows[field] for key, rows in history.groupby(group)}
    for key, rows in query.groupby(group):
        previous = references.get(key)
        if previous is None:
            continue
        values = np.sort(previous.dropna().to_numpy(dtype=float))
        if not len(values):
            continue
        observed = rows[field].dropna()
        lo = np.searchsorted(values, observed, side="left")
        hi = np.searchsorted(values, observed, side="right")
        result.loc[observed.index] = (lo + hi) / (2 * len(values))
    return result


def build_features(
    tenders: pd.DataFrame,
    awards: pd.DataFrame,
    historical_decisions: pd.DataFrame,
    years: Iterable[int],
) -> pd.DataFrame:
    """Use stable buyer IDs and strictly earlier calendar years for history.

    ``procuring_entity_uid`` is a release-specific UUID and must not be used as
    the buyer identity. Award-history rows additionally require a known final
    award date before January 1 of the target year. The current tender's
    compiled results remain retrospective inputs.
    """
    gold = tenders.copy()
    if "ocid" in gold:
        gold = gold.set_index("ocid", verify_integrity=True)
    if not gold.index.is_unique:
        raise ValueError("Tender OCIDs must be unique")
    gold["buyer"] = gold.procuring_entity_id.fillna(gold.procuring_entity_name).astype(str)
    gold["text"] = gold.title.fillna("").map(
        lambda value: "".join(
            char
            for char in unicodedata.normalize("NFKD", value.lower())
            if not unicodedata.combining(char)
        )
    )
    gold["log_estimated_eur"] = np.log1p(gold.estimated_value_eur.clip(lower=0))
    decisions = exact_decisions(historical_decisions, gold)
    suppliers = awards.copy()
    suppliers["supplier"] = suppliers.supplier_business_id.map(normalise_supplier_business_id)
    supplier_summary = suppliers.groupby("ocid").agg(
        supplier=("supplier", "first"),
        count=("supplier", "count"),
        size=("supplier", "size"),
        distinct=("supplier", "nunique"),
    )
    gold["supplier"] = supplier_summary.supplier.where(
        supplier_summary["count"].eq(supplier_summary["size"]) & supplier_summary.distinct.eq(1)
    )
    result = []
    for year in years:
        query = gold.loc[gold.year.eq(year)]
        history = gold.loc[gold.year.lt(year)]
        frame = query[CATEGORICAL + ["log_estimated_eur", "num_lots", "text"]].copy()
        for column in CATEGORICAL:
            frame[column] = frame[column].fillna("missing").astype(str)
        frame["title_words"] = query.text.str.split().str.len().clip(0, 100)
        frame["title_chars"] = query.text.str.len().clip(0, 1000)
        frame["retender"] = query.text.str.contains(
            r"ritender|ri-tender|ri tender|rishpall", regex=True
        ).astype(int)
        counts = history.buyer.value_counts()
        means = history.groupby("buyer").estimated_value_eur.mean()
        frame["buyer_log_count"] = np.log1p(query.buyer.map(counts).fillna(0))
        frame["buyer_log_mean_value"] = np.log1p(query.buyer.map(means).clip(lower=0))
        for group in ("buyer", "category"):
            frame[f"{group}_value_percentile"] = _group_percentile(
                query, history, "estimated_value_eur", group
            )
        labels = labels_before(decisions, year)
        labels = labels.loc[labels.index.intersection(history.index)]
        totals = labels.groupby(gold.loc[labels.index, "buyer"]).count()
        positives = labels.groupby(gold.loc[labels.index, "buyer"]).sum()
        n = query.buyer.map(counts).fillna(0)
        positive = query.buyer.map(positives).fillna(0)
        total = query.buyer.map(totals).fillna(0)
        prior = float(labels.sum() / len(history)) if len(history) else 0
        frame["buyer_log_corrective_count"] = np.log1p(positive)
        frame["buyer_corrective_rate"] = (positive + 50 * prior) / (n + 50)
        frame["buyer_log_adjudicated_count"] = np.log1p(total)
        frame["buyer_adjudicated_corrective_rate"] = (
            (positive + 20 * labels.mean()) / (total + 20) if len(labels) else 0.5
        )
        frame["log_open_days"] = np.log1p(
            query.days_tender_open.where(query.days_tender_open.between(0, 365))
        )
        frame["log_bidders"] = np.log1p(
            query.num_bidders.where(query.bidder_data_observed).astype(float)
        )
        frame["bidders_missing"] = query.bidder_data_missing.astype(float)
        frame["was_awarded"] = query.was_awarded.astype(float)
        frame["log_n_awards"] = np.log1p(query.n_awards.clip(lower=0))
        frame["log_award_delay"] = np.log1p(
            query.days_to_first_award.where(query.days_to_first_award.between(0, 730))
        )
        frame["log_awarded_eur"] = np.log1p(query.total_awarded_eur.clip(lower=0))
        ratio = query.awarded_value_ratio.where(
            query.num_lots.eq(1) & query.n_awards.eq(1) & query.awarded_value_ratio.between(0.01, 4)
        )
        frame["same_scope_log_ratio"] = np.log(ratio)
        frame["strong_price_excess"] = (
            (ratio - 1)
            .where(
                ratio.gt(1.05) & (query.total_awarded_eur - query.estimated_value_eur).gt(100), 0
            )
            .clip(0, 1)
        )
        cutoff = pd.Timestamp(year=year, month=1, day=1, tz="UTC")
        previous = gold.loc[
            gold.year.between(year - 3, year - 1)
            & gold.last_award_date.lt(cutoff)
            & gold.supplier.notna()
        ]
        buyer_counts = previous.groupby("buyer").size()
        pairs = previous.groupby(["buyer", "supplier"]).size()
        supplier_counts = previous.groupby("supplier").size()
        revenue = previous.groupby("supplier").total_awarded_eur.sum()
        pair_revenue = previous.groupby(["buyer", "supplier"]).total_awarded_eur.sum()
        keys = pd.MultiIndex.from_frame(query[["buyer", "supplier"]])
        pair_count = pd.Series(pairs.reindex(keys).to_numpy(), index=query.index).fillna(0)
        frame["historical_pair_log_count"] = np.log1p(pair_count)
        frame["historical_supplier_buyer_share"] = (pair_count + 1) / (
            query.buyer.map(buyer_counts) + 10
        )
        frame["historical_buyer_supplier_share"] = (pair_count + 1) / (
            query.supplier.map(supplier_counts) + 10
        )
        frame["historical_buyer_supplier_value_share"] = pd.Series(
            pair_revenue.reindex(keys).to_numpy(), index=query.index
        ) / query.supplier.map(revenue)
        result.append(frame)
    return pd.concat(result)


@dataclass
class ReviewRanker:
    """Frozen two-seed CatBoost retrieval model; no probability calibration."""

    models: list[Any]

    def score(self, features: pd.DataFrame) -> pd.Series:
        values = features[RETROSPECTIVE_FEATURES + CATEGORICAL]
        predictions = [model.predict_proba(values)[:, 1] for model in self.models]
        return pd.Series(np.mean(predictions, axis=0), index=features.index, name="review_score")


def fit_ranker(
    features: pd.DataFrame, labels: pd.Series, *, sample_weight: np.ndarray | None = None
) -> ReviewRanker:
    """Fit the fixed research configuration, without automatic model selection."""
    try:
        from catboost import CatBoostClassifier
    except ImportError as exc:
        raise RuntimeError(
            "Install the optional review-ranking dependencies to train this model"
        ) from exc
    if not labels.index.is_unique or not labels.isin([0, 1]).all() or labels.nunique() != 2:
        raise ValueError("Training requires unique tender labels containing both 0 and 1")
    values = features.loc[labels.index, RETROSPECTIVE_FEATURES + CATEGORICAL]
    models = []
    for seed in MODEL_SEEDS:
        model = CatBoostClassifier(**MODEL_PARAMETERS, random_seed=seed)
        model.fit(values, labels, cat_features=CATEGORICAL, sample_weight=sample_weight)
        models.append(model)
    return ReviewRanker(models)
