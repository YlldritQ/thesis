"""Retrospective retrieval of tenders with formally registered review requests.

A registered complaint is a positive target regardless of outcome. Scores do
not measure wrongdoing or the probability of fraud. Compiled tender metadata
can include later revisions; these features do not establish prospective
availability. Prior review history excludes the current tender/year and uses
only recorded filings dated before the target calendar year.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable

import numpy as np
import pandas as pd

CATEGORICAL = ["buyer", "category", "procedure_subtype", "award_criteria"]

NOTICE_FEATURES = [
    "log_estimated_eur",
    "num_lots",
    "title_words",
    "title_chars",
    "retender",
    "month_sin",
    "month_cos",
    "buyer_log_count",
    "buyer_log_mean_value",
    "buyer_value_percentile",
    "category_value_percentile",
    "buyer_review_rate",
    "category_review_rate",
    "procedure_review_rate",
    "buyer_log_review_count",
]

CLOSING_FEATURES = NOTICE_FEATURES + [
    "log_open_days",
    "open_days_missing",
    "log_bidders",
    "bidders_missing",
    "buyer_historical_single_share",
    "category_historical_single_share",
    "buyer_bidders_percentile",
    "category_bidders_percentile",
]

REVIEW_HISTORY_FEATURES = [
    "buyer_review_rate",
    "category_review_rate",
    "procedure_review_rate",
    "buyer_log_review_count",
]


def _normalise_text(value):
    return "".join(
        c for c in unicodedata.normalize("NFKD", str(value).lower()) if not unicodedata.combining(c)
    )


def _percentile(query, history, field, group):
    out = pd.Series(np.nan, index=query.index, dtype=float)
    for key, part in query.groupby(group):
        vals = np.sort(history.loc[history[group].eq(key), field].dropna().to_numpy(dtype=float))
        current = part[field].dropna()
        if len(vals) >= 5:
            out.loc[current.index] = (
                np.searchsorted(vals, current, "left") + np.searchsorted(vals, current, "right")
            ) / (2 * len(vals))
    return out


def build_registration_features(
    gold: pd.DataFrame,
    labels: pd.DataFrame,
    *,
    years: Iterable[int] | None = None,
    allow_uncovered_years: bool = False,
) -> pd.DataFrame:
    """Build prior-year context without the current procurement's review target.

    Years from2020 onward are supported by default. ``allow_uncovered_years``
    also builds descriptive features for older source records. It does not
    grant outcome coverage or make those rows eligible as negative labels;
    callers must retain their outside-evaluation status.
    """
    if "ocid" in gold:
        gold = gold.set_index("ocid", verify_integrity=True)
    if "ocid" in labels:
        labels = labels.set_index("ocid", verify_integrity=True)
    if not gold.index.is_unique or not labels.index.is_unique:
        raise ValueError("Source and review labels require unique OCIDs")
    if set(gold.index) != set(labels.index):
        raise ValueError("Review labels must cover the same source snapshot")
    if not labels.label_any_review.dropna().isin([0, 1]).all():
        raise ValueError("Review targets must be binary or explicitly unknown")
    g = gold.copy()
    g["buyer"] = g.procuring_entity_id.fillna(g.procuring_entity_name).astype(str)
    g["text"] = g.title.fillna("").map(_normalise_text)
    g["log_estimated_eur"] = np.log1p(g.estimated_value_eur.clip(lower=0))
    g["observed_bids"] = g.num_bidders.where(g.bidder_data_observed).astype(float)
    filed = pd.to_datetime(labels.first_filed_date, errors="coerce", utc=True)
    # Reviews of target/current-year OCIDs cannot contribute to their own history,
    # even when an old procedure received a newer compiled snapshot date.
    selected_years = sorted(
        {
            int(year)
            for year in (gold.year.dropna().unique() if years is None else years)
            if int(year) >= 2020 or allow_uncovered_years
        }
    )
    if not selected_years:
        raise ValueError("At least one supported scoring year from2020 is required")
    result = []
    for year in selected_years:
        q = g.loc[g.year.eq(year)].copy()
        if q.empty:
            continue
        h = g.loc[g.year.lt(year)].copy()
        cut = pd.Timestamp(year=year, month=1, day=1, tz="UTC")
        f = q[CATEGORICAL + ["text", "log_estimated_eur", "num_lots"]].copy()
        f[CATEGORICAL] = f[CATEGORICAL].fillna("missing").astype(str)
        f["title_words"] = q.text.str.split().str.len().clip(0, 100)
        f["title_chars"] = q.text.str.len().clip(0, 1000)
        f["retender"] = q.text.str.contains(
            "ritender|ri-tender|ri tender|rishpall", regex=True
        ).astype(float)
        month = q.start_date.dt.month.fillna(1)
        f["month_sin"] = np.sin(2 * np.pi * month / 12)
        f["month_cos"] = np.cos(2 * np.pi * month / 12)
        counts = h.buyer.value_counts()
        f["buyer_log_count"] = np.log1p(q.buyer.map(counts).fillna(0))
        f["buyer_log_mean_value"] = np.log1p(
            q.buyer.map(h.groupby("buyer").estimated_value_eur.mean()).clip(lower=0)
        )
        for group in ["buyer", "category"]:
            f[group + "_value_percentile"] = _percentile(q, h, "estimated_value_eur", group)
        eligible_history = h.loc[h.year.ge(2020)]
        earlier = labels.index[(labels.label_any_review.eq(1)) & filed.lt(cut)]
        reviewed = eligible_history.loc[eligible_history.index.intersection(earlier)]
        prior = len(reviewed) / len(eligible_history) if len(eligible_history) else 0
        for group in ["buyer", "category", "procedure_subtype"]:
            total = q[group].map(eligible_history[group].value_counts()).fillna(0)
            yes = q[group].map(reviewed[group].value_counts()).fillna(0)
            name = "procedure" if group == "procedure_subtype" else group
            f[name + "_review_rate"] = (yes + 50 * prior) / (total + 50)
            if group == "buyer":
                f["buyer_log_review_count"] = np.log1p(yes)
        f["log_open_days"] = np.log1p(q.days_tender_open.where(q.days_tender_open.between(0, 365)))
        f["open_days_missing"] = f.log_open_days.isna().astype(float)
        f["log_bidders"] = np.log1p(q.observed_bids)
        f["bidders_missing"] = q.bidder_data_missing.astype(float)
        bh = h.loc[h.end_date.lt(cut) & h.observed_bids.notna()].copy()
        bh["single"] = bh.observed_bids.eq(1).astype(float)
        for group in ["buyer", "category"]:
            f[group + "_historical_single_share"] = q[group].map(bh.groupby(group).single.mean())
            f[group + "_bidders_percentile"] = _percentile(q, bh, "observed_bids", group)
        result.append(f)
    if not result:
        raise ValueError("Requested scoring years contain no source tenders")
    return pd.concat(result).sort_index()


# Selected on2024 only from the predeclared20-configuration comparison.
# These settings are deliberately not tuned by the heldout2025 results.
MODEL_NAME = "cat_close_d6_unweighted"
MODEL_SEEDS = (7, 19)
MODEL_PARAMETERS = {
    "iterations": 450,
    "depth": 6,
    "learning_rate": 0.04,
    "l2_leaf_reg": 10,
    "auto_class_weights": None,
    "thread_count": 2,
    "verbose": False,
    "allow_writing_files": False,
}


class RegistrationRanker:
    """Fixed two-seed CatBoost ranker for formal review registration.

    The output is an uncalibrated ranking score. Review outcome and the current
    tender's own registration record never enter the model feature columns.
    """

    def __init__(self, models):
        if len(models) != len(MODEL_SEEDS):
            raise ValueError("Require both frozen-seed estimators")
        self.models = models

    def score(self, features: pd.DataFrame) -> pd.Series:
        if not features.index.is_unique:
            raise ValueError("Scoring requires unique OCIDs")
        values = features[CLOSING_FEATURES + CATEGORICAL]
        scores = np.mean([model.predict_proba(values)[:, 1] for model in self.models], axis=0)
        return pd.Series(scores, index=features.index, name="review_score")


def fit_registration_ranker(features: pd.DataFrame, labels: pd.Series) -> RegistrationRanker:
    """Fit only the selected configuration, preserving input row order."""
    from catboost import CatBoostClassifier

    if not features.index.is_unique or not labels.index.is_unique:
        raise ValueError("Training requires unique OCIDs")
    if set(features.index) != set(labels.index):
        raise ValueError("Training features and labels must cover identical OCIDs")
    if not labels.isin([0, 1]).all() or labels.nunique() != 2:
        raise ValueError("Training requires both binary registered-review outcomes")
    values = features[CLOSING_FEATURES + CATEGORICAL]
    target = labels.reindex(features.index).astype(int)
    models = []
    for seed in MODEL_SEEDS:
        model = CatBoostClassifier(**MODEL_PARAMETERS, random_seed=seed)
        model.fit(values, target, cat_features=CATEGORICAL)
        models.append(model)
    return RegistrationRanker(models)
