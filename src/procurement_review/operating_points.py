"""Cut-offs of the frozen complaint ranking judged by plain accuracy.

A registered OSHP complaint is the positive class. A selected tender without a
complaint (false positive) and an unselected tender with one (false negative)
are both errors, so accuracy is (TP + TN) / N. Nothing here fits a model: every
function moves a cut-off along one frozen ranking, which the high-recall
protocol explicitly does not count as an improvement of the ranking.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from procurement_review.review_detection import flag_metrics
from thesis.lineage import file_sha256

ENDPOINT = "documented_OSHP_complaint_registration_regardless_of_outcome"
NO_SELECTION = "none"
ACCURACY_POINTS = ("fewest_errors", "break_even")
RECALL_PRESETS = ("recall80", "recall90", "recall95")
COHORT_YEARS = ("2025", "2026")
COUNTS = (
    "population",
    "registered_review_tenders",
    "flagged_tenders",
    "true_positive",
    "false_positive",
    "false_negative",
    "true_negative",
    "errors",
)


def confusion(labels: pd.Series, flags: pd.Series) -> dict:
    """All four cells of a selection against a fully observed register endpoint."""
    base = flag_metrics(labels, flags)
    n = base["population"]
    tp = base["flagged_registered_reviews"]
    fp = base["flagged_without_registered_review"]
    fn = base["missed_registered_reviews"]
    tn = n - tp - fp - fn
    return {
        "population": n,
        "registered_review_tenders": tp + fn,
        "flagged_tenders": tp + fp,
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "true_negative": tn,
        "errors": fp + fn,
        "accuracy": (tp + tn) / n if n else None,
        "accuracy_without_selection": (fp + tn) / n if n else None,
        "registered_review_recall": base["registered_review_recall"],
        "registered_review_precision": base["registered_review_precision"],
        "interpretation": base["interpretation"],
    }


def _cut_points(labels: pd.Series, scores: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """Distinct cut-offs, highest first, with TP - FP of each list ``score >= cut-off``."""
    flag_metrics(labels, pd.Series(False, index=labels.index))
    if labels.empty:
        raise ValueError("A cut-off needs at least one tender")
    if set(labels.index) != set(scores.index) or not scores.index.is_unique:
        raise ValueError("Scores must cover the exact evaluation population")
    values = pd.to_numeric(scores.reindex(labels.index), errors="coerce").to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("Scores must be finite for every tender")
    order = np.argsort(-values, kind="mergesort")
    ranked = values[order]
    net = np.cumsum(2 * labels.to_numpy(dtype=int)[order] - 1)
    # Tenders with one score are selected together, so only the end of a tie is a cut-off.
    last_of_tie = np.r_[ranked[1:] < ranked[:-1], True]
    return ranked[last_of_tie], net[last_of_tie]


def fewest_errors_cutoff(
    labels: pd.Series, scores: pd.Series, *, longest: bool = True
) -> float | None:
    """Cut-off with the fewest wrong calls (FP + FN) on this cohort.

    A list changes the error count by FP - TP, so the best list maximises
    TP - FP. Equally good cut-offs go to the lowest one, the longest list, which
    leaves fewer complaints outside for the same error count; that is also the
    lowest score whose isotonic complaint rate reaches one half. ``None`` means
    no list beats selecting nothing.
    """
    cutoffs, net = _cut_points(labels, scores)
    best = int(net.max())
    if best <= 0:
        return None
    tied = np.flatnonzero(net == best)
    return float(cutoffs[tied[-1] if longest else tied[0]])


def break_even_cutoff(labels: pd.Series, scores: pd.Series) -> float | None:
    """Lowest cut-off whose list is no worse than selecting nothing (TP >= FP)."""
    cutoffs, net = _cut_points(labels, scores)
    even = np.flatnonzero(net >= 0)
    return float(cutoffs[even[-1]]) if len(even) else None


def select(scores: pd.Series, cutoff: float | None) -> pd.Series:
    """Selection ``score >= cut-off``; without a cut-off nothing is selected."""
    if cutoff is None:
        return pd.Series(False, index=scores.index)
    return scores.ge(cutoff)


def gain_interval(
    labels: pd.Series, flags: pd.Series, *, draws: int = 4000, seed: int = 20261126
) -> dict:
    """Percentile bootstrap over tenders for accuracy minus accuracy without selection.

    The cut-off is held fixed, so the interval leaves out the uncertainty of
    choosing it on another year.
    """
    confusion(labels, flags)
    selected = flags.reindex(labels.index).to_numpy(dtype=bool)
    # A selected tender with a complaint removes one error, one without adds one.
    contribution = np.where(selected, np.where(labels.to_numpy() == 1, 1, -1), 0)
    rng = np.random.default_rng(seed)
    size = len(contribution)
    # Blocks of resamples draw the same numbers as one large array, with far less memory.
    gains = np.concatenate(
        [
            contribution[rng.integers(0, size, size=(min(250, draws - start), size))].mean(axis=1)
            for start in range(0, draws, 250)
        ]
    )
    return {
        "draws": draws,
        "seed": seed,
        "low": float(np.percentile(gains, 2.5)),
        "high": float(np.percentile(gains, 97.5)),
        "share_of_draws_above_zero": float((gains > 0).mean()),
    }


def load_operating_points(report: Path, gold: Path, awards: Path, scores: Path) -> dict:
    """Published cut-offs, only for the dataset and score file they were measured on."""
    if not report.is_file():
        return {}
    payload = json.loads(report.read_text())
    for name, path in (("gold", gold), ("awards", awards), ("scores", scores)):
        if not path.is_file() or payload.get(f"{name}_sha256") != file_sha256(path):
            return {}
    if payload.get("schema_version") != 1 or payload.get("endpoint") != ENDPOINT:
        raise ValueError("Unsupported operating-point report")
    points = payload.get("points")
    if not isinstance(points, list) or not points or not all(isinstance(p, dict) for p in points):
        raise ValueError("The report lists no cut-offs")
    keys = [point.get("key") for point in points]
    if len(set(keys)) != len(keys) or not set(keys) <= {*ACCURACY_POINTS, *RECALL_PRESETS}:
        raise ValueError("Unknown or repeated cut-off in the report")
    validate_cutoff_order([point.get("cutoff") for point in points])
    default = payload.get("default_point")
    if default not in keys:
        raise ValueError("The default cut-off is not among the published ones")
    cohorts = payload.get("cohorts")
    if not isinstance(cohorts, dict) or not set(COHORT_YEARS) <= set(cohorts):
        raise ValueError("The report must hold the 2025 and 2026 cohorts")
    for year in COHORT_YEARS:
        cohort = cohorts[year]
        measured = cohort.get("points") if isinstance(cohort, dict) else None
        if not isinstance(measured, dict) or not {NO_SELECTION, *keys} <= set(measured):
            raise ValueError("Every cohort needs all four counts for every cut-off")
        for key in (NO_SELECTION, *keys):
            _validate_cells(measured[key])
        interval = cohort.get("gain_interval95")
        if default in ACCURACY_POINTS and not (
            isinstance(interval, dict)
            and isinstance(interval.get(default), dict)
            and all(_is_number(interval[default].get(bound)) for bound in ("low", "high"))
        ):
            raise ValueError("The default cut-off needs an interval for its accuracy gain")
    steps = (payload.get("development") or {}).get("transfer_to_next_year")
    if not isinstance(steps, list) or not all(isinstance(step, dict) for step in steps):
        raise ValueError("The report holds no year-to-year transfers")
    for step in steps:
        moved = step.get("points")
        if not {"set_on", "applied_to"} <= set(step) or not isinstance(moved, dict):
            raise ValueError("A year-to-year transfer is incomplete")
        if not set(ACCURACY_POINTS) <= set(moved):
            raise ValueError("A year-to-year transfer is incomplete")
        for key in ACCURACY_POINTS:
            _validate_cells(moved[key])
    return payload


def validate_cutoff_order(cutoffs: list) -> None:
    """Cut-offs run from the narrowest list to the broadest, so the lists are nested."""
    if not cutoffs or not all(_is_number(value) for value in cutoffs):
        raise ValueError("Every published cut-off must be a finite number")
    if any(later >= earlier for earlier, later in zip(cutoffs, cutoffs[1:])):
        raise ValueError("Cut-offs must be listed from the narrowest list to the broadest")


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _validate_cells(cells: object) -> None:
    """A displayed selection needs every count, an accuracy and both shares (possibly empty)."""
    if not isinstance(cells, dict) or not all(
        isinstance(cells.get(name), int) and not isinstance(cells.get(name), bool)
        for name in COUNTS
    ):
        raise ValueError("A published selection lacks one of its counts")
    wrong = cells["false_positive"] + cells["false_negative"]
    if cells["errors"] != wrong or cells["population"] != (
        cells["true_positive"] + cells["true_negative"] + wrong
    ):
        raise ValueError("The four outcomes of a published selection do not add up")
    if not all(_is_number(cells.get(name)) for name in ("accuracy", "accuracy_without_selection")):
        raise ValueError("A published selection lacks its accuracy")
    for name in ("registered_review_recall", "registered_review_precision"):
        if name not in cells or not (cells[name] is None or _is_number(cells[name])):
            raise ValueError("A published selection lacks one of its shares")
