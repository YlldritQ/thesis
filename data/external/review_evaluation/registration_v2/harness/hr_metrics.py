"""High-recall workload metrics frozen by protocol registration-high-recall-v2.

Ranking convention: descending score, ties broken by ascending OCID.
All functions take a binary label Series and a score Series on the same index.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

RECALL_TARGETS = (0.80, 0.90, 0.95)
BAND = (0.80, 0.95)


def ordered_labels(labels: pd.Series, scores: pd.Series) -> np.ndarray:
    """Labels in ranking order (best first), with deterministic OCID ties."""
    if not labels.index.is_unique or not scores.index.is_unique:
        raise ValueError("Duplicate tender identifiers")
    if set(labels.index) != set(scores.index):
        raise ValueError("Scores and labels must cover the same population")
    scores = scores.reindex(labels.index)
    values = pd.to_numeric(scores, errors="coerce").to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("Scores must be finite")
    if not labels.isin([0, 1]).all():
        raise ValueError("Labels must be binary")
    frame = pd.DataFrame(
        {"score": values, "ocid": labels.index.to_numpy(), "y": labels.to_numpy(dtype=int)}
    ).sort_values(["score", "ocid"], ascending=[False, True], kind="mergesort")
    return frame.y.to_numpy()


def positive_ranks(labels: pd.Series, scores: pd.Series) -> np.ndarray:
    """1-based positions of the positives in ranking order."""
    return np.flatnonzero(ordered_labels(labels, scores) == 1) + 1


def _band_from_ranks(ranks: np.ndarray, n: int, band=BAND) -> float:
    positives = len(ranks)
    low, high = math.ceil(band[0] * positives), math.ceil(band[1] * positives)
    return float(ranks[low - 1 : high].mean() / n)


def _point_from_ranks(ranks: np.ndarray, n: int, target: float) -> dict:
    positives = len(ranks)
    needed = math.ceil(target * positives)
    flagged = int(ranks[needed - 1])
    return {
        "target_recall": target,
        "hits": needed,
        "flagged": flagged,
        "achieved_recall": needed / positives,
        "workload": flagged / n,
        "precision": needed / flagged,
        "wss": needed / positives - flagged / n,
    }


def mw_band(labels: pd.Series, scores: pd.Series, band=BAND) -> float:
    """Mean workload over the recall band (protocol scalar MW80-95)."""
    ranks = positive_ranks(labels, scores)
    if len(ranks) == 0:
        raise ValueError("No positives")
    return _band_from_ranks(ranks, len(labels), band)


def operating_point(labels: pd.Series, scores: pd.Series, target: float) -> dict:
    ranks = positive_ranks(labels, scores)
    if len(ranks) == 0:
        raise ValueError("No positives")
    return _point_from_ranks(ranks, len(labels), target)


def hits_at(labels: pd.Series, scores: pd.Series, k: int) -> int:
    return int(ordered_labels(labels, scores)[:k].sum())


def flags_for_hits(labels: pd.Series, scores: pd.Series, hits: int) -> int:
    ranks = positive_ranks(labels, scores)
    if hits < 1 or hits > len(ranks):
        raise ValueError("Requested hits outside the number of positives")
    return int(ranks[hits - 1])


def summary(labels: pd.Series, scores: pd.Series, fractions=(0.05, 0.10, 0.20)) -> dict:
    y = ordered_labels(labels, scores)
    n, positives = len(y), int(y.sum())
    ranks = np.flatnonzero(y == 1) + 1
    result = {
        "n": n,
        "positive": positives,
        "prevalence": positives / n,
        "average_precision": float(
            average_precision_score(labels, scores.reindex(labels.index).astype(float))
        ),
        "mw80_95": _band_from_ranks(ranks, n),
    }
    for target in RECALL_TARGETS:
        result[f"recall{int(round(target * 100))}"] = _point_from_ranks(ranks, n, target)
    cumulative = np.cumsum(y)
    for fraction in fractions:
        k = math.ceil(fraction * n)
        result[f"top{int(round(fraction * 100))}pct"] = {
            "flagged": k,
            "hits": int(cumulative[k - 1]),
            "recall": float(cumulative[k - 1] / positives),
            "precision": float(cumulative[k - 1] / k),
        }
    return result


def curve(labels: pd.Series, scores: pd.Series) -> pd.DataFrame:
    """Coverage-workload and precision-recall curve at every list length."""
    y = ordered_labels(labels, scores)
    hits = np.cumsum(y)
    k = np.arange(1, len(y) + 1)
    return pd.DataFrame(
        {
            "flagged": k,
            "workload": k / len(y),
            "hits": hits,
            "recall": hits / y.sum(),
            "precision": hits / k,
        }
    )


def paired_bootstrap(
    folds: dict,
    candidate: str,
    baseline: str,
    *,
    resamples: int = 2000,
    seed: int = 20261112,
) -> dict:
    """Paired bootstrap of macro metric differences (candidate - baseline).

    ``folds`` maps a fold name to a DataFrame with columns ``y`` and one score
    column per model, indexed by OCID. Tenders are resampled within each fold.
    """
    rng = np.random.default_rng(seed)
    prepared = []
    for frame in folds.values():
        ocid = frame.index.to_numpy()
        y = frame["y"].to_numpy(dtype=int)
        item = {"n": len(frame), "y": y}
        for name in (candidate, baseline):
            # Rank once; a resample keeps relative order (ties resolved by OCID).
            order = np.lexsort((ocid, -frame[name].to_numpy(dtype=float)))
            position = np.empty(len(frame), dtype=np.int64)
            position[order] = np.arange(len(frame))
            item[name] = position
        prepared.append(item)

    def metrics(position: np.ndarray, y: np.ndarray, sample: np.ndarray) -> dict:
        n = len(sample)
        # Stable sort of sampled items by their full-cohort rank position.
        ordered_y = y[sample][np.argsort(position[sample], kind="mergesort")]
        ranks = np.flatnonzero(ordered_y == 1) + 1
        positives = len(ranks)
        precision = np.arange(1, positives + 1) / ranks
        out = {"mw80_95": _band_from_ranks(ranks, n), "average_precision": float(precision.mean())}
        for target in RECALL_TARGETS:
            needed = math.ceil(target * positives)
            out[f"w{int(round(target * 100))}"] = ranks[needed - 1] / n
        return out

    names = ["mw80_95", "average_precision"] + [f"w{int(round(t * 100))}" for t in RECALL_TARGETS]
    draws = {name: np.empty(resamples) for name in names}
    for b in range(resamples):
        totals = {name: 0.0 for name in names}
        for item in prepared:
            sample = rng.integers(0, item["n"], item["n"])
            while item["y"][sample].sum() < 5:
                sample = rng.integers(0, item["n"], item["n"])
            cand = metrics(item[candidate], item["y"], sample)
            base = metrics(item[baseline], item["y"], sample)
            for name in names:
                totals[name] += cand[name] - base[name]
        for name in names:
            draws[name][b] = totals[name] / len(prepared)
    return {
        name: {
            "mean_difference": float(values.mean()),
            "standard_error": float(values.std(ddof=1)),
            "ci95": [float(np.quantile(values, 0.025)), float(np.quantile(values, 0.975))],
            "share_below_zero": float((values < 0).mean()),
        }
        for name, values in draws.items()
    }
