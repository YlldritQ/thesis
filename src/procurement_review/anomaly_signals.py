"""Anomaly signals of the project judged against registered OSHP complaints.

The unsupervised detectors of the published release are refitted year by year:
the detectors for year Y learn what a normal tender looks like from the tenders
of earlier years only and then score the tenders of year Y. No label enters a
detector. Complaints of earlier years are used in one place only: to learn how
much weight each anomaly signal deserves (``fit_signal_weights``).

Two feature sets are kept apart. ``NOTICE_TIME_FEATURES`` holds what is known
at the notice or at bid opening. ``AFTER_AWARD_FEATURES`` is the published
matrix, which also holds award fields that a complaint itself changes (a
complaint delays the award), so agreement found with it is not a forecast.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Sequence
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from procurement_review.operating_points import confusion
from thesis.anomaly.detectors import build_scorer
from thesis.domain.features import ML_FEATURES
from thesis.lineage import file_sha256

OPEN_DAYS_CAP = 45
NOTICE_TIME_FEATURES = (
    "log_estimated_eur",
    "num_lots",
    "num_bidders",
    "is_single_bidder",
    "is_zero_bidder",
    "days_tender_open",
    "value_rank_within_category",
    "value_rank_within_method",
    "value_rank_within_entity",
    "entity_tender_count",
    "lot_value_mismatch",
    "end_before_start",
)
AFTER_AWARD_FEATURES = tuple(ML_FEATURES)
FEATURE_SETS = {"notice_time": NOTICE_TIME_FEATURES, "with_after_award": AFTER_AWARD_FEATURES}
NOTICE_CONTEXT = (
    "log_value_z_within_entity",
    "log_value_z_within_category",
    "log_value_z_within_method",
    "bidders_z_within_entity",
    "bidders_z_within_category",
)
NOTICE_RULES = (
    "SINGLE_BIDDER",
    "SINGLE_BIDDER_OPEN",
    "HIGH_VALUE_SINGLE",
    "ULTRA_SHORT_OPEN",
    "PRICE_QUOTATION_VALUE_BAND_CONFLICT",
    "BUYER_NAME_ID_COLLISION",
    "END_BEFORE_START_OPEN",
    "LOT_VALUE_MISMATCH",
)
AFTER_AWARD_RULES = (
    "ZERO_BIDDER",
    "RATIO_BELOW_50",
    "RATIO_ABOVE_ESTIMATE",
    "IMPLAUSIBLE_ESTIMATE",
    "NEGATIVE_DAYS_TO_AWARD",
    "WINNER_TAKES_ALL_LARGE",
    "UNAWARDED_HIGH_VALUE",
)
# Weights of the published rule score; only these rules add points.
PUBLISHED_RULE_WEIGHTS = {
    "SINGLE_BIDDER": 0.25,
    "SINGLE_BIDDER_OPEN": 0.75,
    "HIGH_VALUE_SINGLE": 0.75,
    "WINNER_TAKES_ALL_LARGE": 0.5,
}
RULE_SCORE_NORMALISER = 2.0
FAMILIES = ("iso", "lof", "ee", "ocsvm", "pca", "gmm", "knn", "hbos")
# A signal counts as an anomaly the tender has when a detector ranks it in the top
# 10% of its year, when a value or bidder count is at least two standard deviations
# from comparable tenders (context = tanh(2 / 2)), or when a rule's condition holds.
PRESENT_RANK = 0.9
PRESENT_CONTEXT = float(np.tanh(1.0))
PUBLISHED_FAMILIES = ("ocsvm", "iso", "hbos", "knn")
TOP_SHARE = 0.05


def feature_matrix(gold: pd.DataFrame, feature_set: str) -> pd.DataFrame:
    """Numeric detector inputs, indexed like ``gold``; missing values stay missing."""
    columns = list(FEATURE_SETS[feature_set])
    matrix = gold[columns].apply(pd.to_numeric, errors="coerce").astype(float)
    if feature_set == "notice_time":
        # Archived deadlines of older tenders include later extensions (amendment A1).
        matrix["days_tender_open"] = matrix["days_tender_open"].clip(upper=OPEN_DAYS_CAP)
    return matrix


def context_score(gold: pd.DataFrame, columns: Sequence[str] = NOTICE_CONTEXT) -> pd.Series:
    """``tanh(max |z| / 2)`` over the given peer-group z-scores; 0 when all are missing."""
    z = gold[list(columns)].apply(pd.to_numeric, errors="coerce").abs().max(axis=1)
    return np.tanh(z.fillna(0.0) / 2.0).rename("context")


def rule_score(gold: pd.DataFrame, rules: Iterable[str]) -> pd.Series:
    """The published rule-score formula restricted to ``rules``."""
    raw = sum(
        gold[code].fillna(False).astype(float) * weight
        for code, weight in PUBLISHED_RULE_WEIGHTS.items()
        if code in set(rules)
    )
    return (raw / RULE_SCORE_NORMALISER).clip(upper=1.0).rename("rule_score")


def rolling_detector_scores(
    gold: pd.DataFrame,
    feature_set: str,
    params: dict[str, dict],
    years: Iterable[int],
    families: Sequence[str] = FAMILIES,
) -> pd.DataFrame:
    """Scores of every tender of each year in ``years`` from detectors fitted on earlier years.

    ``gold`` needs ``year`` and is indexed by OCID. A year with no earlier
    tender is fitted on itself, which is then an in-sample score.
    """
    matrix = feature_matrix(gold, feature_set)
    year = gold["year"]
    parts = []
    for target in sorted({int(y) for y in years}):
        scored = year.eq(target)
        if not scored.any():
            continue
        history = year.lt(target)
        fit_rows = history if history.any() else scored
        columns = {}
        for family in families:
            scorer = build_scorer(family, params.get(family, {})).fit(matrix.loc[fit_rows])
            columns[family] = scorer.score(matrix.loc[scored]).to_numpy()
        frame = pd.DataFrame(columns, index=matrix.index[scored])
        frame["year"] = target
        frame["fitted_on_earlier_years"] = bool(history.any())
        parts.append(frame)
    return pd.concat(parts)


def within_year_rank(scores: pd.DataFrame, year: pd.Series) -> pd.DataFrame:
    """Percentile rank of each column within its year (1 = most anomalous)."""
    return scores.groupby(year.reindex(scores.index)).rank(method="average", pct=True)


def unsupervised_combinations(
    ranks: pd.DataFrame, rules: pd.Series, context: pd.Series, year: pd.Series
) -> pd.DataFrame:
    """Combinations that use no labels; every input is a within-year rank or a [0, 1] score."""
    published = ranks[list(PUBLISHED_FAMILIES)]
    out = pd.DataFrame(index=ranks.index)
    out["published_formula"] = pd.concat(
        [published, rules.reindex(ranks.index), context.reindex(ranks.index)], axis=1
    ).mean(axis=1)
    out["mean4"] = published.mean(axis=1)
    top = published.ge(1 - TOP_SHARE).sum(axis=1)
    # The vote counts first; the mean rank only orders tenders with the same count.
    out["vote4"] = top + out["mean4"] / 10
    out["mean8"] = ranks[list(FAMILIES)].mean(axis=1)
    out["vote4_count"] = top
    return out


def signal_inputs(
    ranks: pd.DataFrame, context: pd.Series, gold: pd.DataFrame, rules: Sequence[str]
) -> pd.DataFrame:
    """Inputs of the complaint-weighted score: detector ranks, context and rule flags."""
    frame = ranks[list(FAMILIES)].copy()
    frame["context"] = context.reindex(frame.index)
    for code in rules:
        frame[code] = gold.loc[frame.index, code].fillna(False).astype(float)
    return frame


def present_signals(inputs: pd.DataFrame) -> pd.DataFrame:
    """Which anomaly signals a tender actually has; see ``PRESENT_RANK``."""
    present = pd.DataFrame(False, index=inputs.index, columns=inputs.columns)
    for column in inputs.columns:
        if column in FAMILIES:
            present[column] = inputs[column].ge(PRESENT_RANK)
        elif column == "context":
            present[column] = inputs[column].ge(PRESENT_CONTEXT)
        else:
            present[column] = inputs[column].ge(1.0)
    return present


def top_reasons(contributions: pd.DataFrame, present: pd.DataFrame, limit: int = 3) -> pd.Series:
    """Up to ``limit`` anomalies the tender has that raised its score, largest first."""
    raised = contributions.where((contributions > 0) & present.reindex_like(contributions))
    return pd.Series(
        [
            ";".join(row.dropna().sort_values(ascending=False).index[:limit])
            for _, row in raised.iterrows()
        ],
        index=contributions.index,
    )


def fit_signal_weights(inputs: pd.DataFrame, labels: pd.Series) -> Pipeline:
    """Logistic regression on standardised signals; one weight per anomaly signal."""
    model = Pipeline(
        [("scale", StandardScaler()), ("logit", LogisticRegression(C=1.0, max_iter=5000))]
    )
    return model.fit(inputs.to_numpy(dtype=float), labels.reindex(inputs.index).to_numpy())


def signal_weights(model: Pipeline, columns: Sequence[str]) -> pd.Series:
    """Change in log-odds of a complaint for one standard deviation of each signal."""
    return pd.Series(model.named_steps["logit"].coef_[0], index=list(columns))


def contributions(model: Pipeline, inputs: pd.DataFrame) -> pd.DataFrame:
    """Per-tender log-odds contributions relative to the training average; they sum to
    the tender's log-odds minus the intercept."""
    scaled = model.named_steps["scale"].transform(inputs.to_numpy(dtype=float))
    weights = model.named_steps["logit"].coef_[0]
    return pd.DataFrame(scaled * weights, index=inputs.index, columns=inputs.columns)


def ranked(scores: pd.Series) -> pd.Series:
    """OCIDs from the highest score down; equal scores in OCID order."""
    frame = pd.DataFrame({"score": scores.to_numpy(), "ocid": scores.index.to_numpy()})
    frame = frame.sort_values(["score", "ocid"], ascending=[False, True], kind="mergesort")
    return frame.set_index("ocid")["score"]


def top_share_flags(scores: pd.Series, share: float = TOP_SHARE) -> pd.Series:
    """The highest-scored ``share`` of the cohort, rounded up; ties go by OCID."""
    if not 0 < share <= 1:
        raise ValueError("The flagged share must lie within (0, 1]")
    size = math.ceil(share * len(scores))
    chosen = ranked(scores).index[:size]
    return pd.Series(scores.index.isin(chosen), index=scores.index)


def signal_metrics(labels: pd.Series, scores: pd.Series, share: float = TOP_SHARE) -> dict:
    """Threshold-free quality plus the four outcomes of flagging the top ``share``."""
    if set(labels.index) != set(scores.index) or not scores.index.is_unique:
        raise ValueError("Scores must cover the exact cohort")
    scores = scores.reindex(labels.index).astype(float)
    if not np.isfinite(scores.to_numpy()).all():
        raise ValueError("Scores must be finite")
    cells = confusion(labels, top_share_flags(scores, share))
    rate = cells["registered_review_tenders"] / cells["population"]
    precision = cells["registered_review_precision"]
    return {
        "average_precision": float(average_precision_score(labels, scores)),
        "roc_auc": float(roc_auc_score(labels, scores)),
        "complaint_rate": rate,
        "top_share": share,
        "lift": precision / rate if precision is not None and rate else None,
        **cells,
    }


def paired_ap_difference(
    labels: dict[int, pd.Series],
    first: dict[int, pd.Series],
    second: dict[int, pd.Series],
    *,
    draws: int = 2000,
    seed: int = 20261126,
) -> dict:
    """Macro mean over years of AP(first) - AP(second), tenders resampled within year."""
    rng = np.random.default_rng(seed)
    years = sorted(labels)
    point = float(
        np.mean(
            [
                average_precision_score(labels[y], first[y].reindex(labels[y].index))
                - average_precision_score(labels[y], second[y].reindex(labels[y].index))
                for y in years
            ]
        )
    )
    arrays = {
        y: (
            labels[y].to_numpy(),
            first[y].reindex(labels[y].index).to_numpy(dtype=float),
            second[y].reindex(labels[y].index).to_numpy(dtype=float),
        )
        for y in years
    }
    differences = np.empty(draws)
    for draw in range(draws):
        total = 0.0
        for y in years:
            truth, a, b = arrays[y]
            pick = rng.integers(0, len(truth), len(truth))
            while truth[pick].min() == truth[pick].max():
                pick = rng.integers(0, len(truth), len(truth))
            total += average_precision_score(truth[pick], a[pick]) - average_precision_score(
                truth[pick], b[pick]
            )
        differences[draw] = total / len(years)
    return {
        "difference": point,
        "low": float(np.percentile(differences, 2.5)),
        "high": float(np.percentile(differences, 97.5)),
        "share_of_draws_above_zero": float((differences > 0).mean()),
        "draws": draws,
        "seed": seed,
    }


def load_weighted_anomalies(
    directory: Path, results: Path, gold: Path, awards: Path
) -> tuple[dict, pd.DataFrame, dict]:
    """The complaint-weighted anomaly scores and their study, only for this dataset."""
    manifest_path, scores_path = directory / "manifest.json", directory / "scores.csv"
    if not manifest_path.is_file() or not scores_path.is_file() or not results.is_file():
        return {}, pd.DataFrame(), {}
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("schema_version") != 1 or manifest.get("endpoint") != (
        "documented_OSHP_complaint_registration_regardless_of_outcome"
    ):
        raise ValueError("Unsupported anomaly-signal artifact")
    for name, path in (
        ("gold", gold),
        ("awards", awards),
        ("scores", scores_path),
        ("results", results),
    ):
        if manifest.get(f"{name}_sha256") != file_sha256(path):
            return {}, pd.DataFrame(), {}
    scores = pd.read_csv(scores_path, keep_default_na=False, na_values=[""])
    inputs = manifest.get("inputs")
    required = {"ocid", "year", "anomaly_score", "rank_in_year", "flag_top5", "top_reasons"}
    if not isinstance(inputs, list) or not required.issubset(scores):
        raise ValueError("Invalid anomaly-signal scores")
    if not {f"contribution__{name}" for name in inputs}.issubset(scores):
        raise ValueError("Every signal needs its contribution")
    if scores.ocid.duplicated().any() or not scores.flag_top5.isin([True, False]).all():
        raise ValueError("Invalid anomaly-signal scores")
    scores["flag_top5"] = scores["flag_top5"].astype(bool)
    scores["top_reasons"] = scores["top_reasons"].fillna("")
    return manifest, scores, json.loads(results.read_text())
