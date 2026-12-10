"""Registered complaints by bid outcome: an exploratory check of the bid comparison.

The check is not part of the frozen plan of the bid comparison. A complaint is
filed after the award decision, possibly by a cheaper bidder that lost (who
filed it is not recorded here), so a higher complaint rate among listed tenders
is not evidence that a rule was broken. The check says only whether bidders contest the tenders that the
signal lists more often than the others, also among tenders to which the
complaint model gives similar scores.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from procurement_review.lowest_bid import COMPARED
from procurement_review.municipalities import wilson_interval

STATUS = "exploratory_not_in_plan"
GROUPS = ("lowest_bid_won", "winner_not_lowest_below_rule", "listed")
OUT_OF_SAMPLE = "confirmation2025"


def outcome_groups(cases: pd.DataFrame) -> pd.Series:
    """Bid outcome of every compared tender, indexed by ocid."""
    compared = cases.loc[cases["status"].eq(COMPARED)].set_index("ocid")
    listed = compared["much_more_expensive"].astype(bool)
    not_lowest = pd.to_numeric(compared["winner_rank"]).gt(1)
    groups = np.where(listed, GROUPS[2], np.where(not_lowest, GROUPS[1], GROUPS[0]))
    return pd.Series(groups, index=compared.index, name="outcome")


def mantel_haenszel(listed: np.ndarray, complaint: np.ndarray, strata: np.ndarray) -> float | None:
    """Odds ratio of a complaint for listed tenders, pooled over score strata."""
    listed, complaint = np.asarray(listed, dtype=bool), np.asarray(complaint, dtype=bool)
    numerator = denominator = 0.0
    for stratum in np.unique(strata):
        inside = strata == stratum
        size = inside.sum()
        a = np.sum(inside & listed & complaint)
        b = np.sum(inside & listed & ~complaint)
        c = np.sum(inside & ~listed & complaint)
        d = np.sum(inside & ~listed & ~complaint)
        numerator += a * d / size
        denominator += b * c / size
    return float(numerator / denominator) if denominator > 0 else None


def _rates(table: pd.DataFrame) -> dict:
    rows = {}
    for group in GROUPS:
        complaint = table.loc[table["outcome"].eq(group), "complaint"]
        tenders, complaints = len(complaint), int(complaint.sum())
        low, high = wilson_interval(complaints, tenders)
        rows[group] = {
            "tenders": tenders,
            "with_complaint": complaints,
            "share": complaints / tenders if tenders else None,
            "share_low": None if np.isnan(low) else float(low),
            "share_high": None if np.isnan(high) else float(high),
        }
    return rows


def _adjusted(table: pd.DataFrame, strata: int, draws: int, seed: int) -> dict:
    scored = table.dropna(subset=["review_score"])
    bins = pd.qcut(scored["review_score"], strata, labels=False, duplicates="drop")
    # Scores with a single distinct value leave no bin edges; they form one stratum.
    bins = bins.fillna(0).to_numpy(dtype=int)
    listed = scored["outcome"].eq(GROUPS[2]).to_numpy()
    complaint = scored["complaint"].to_numpy(dtype=bool)
    point = mantel_haenszel(listed, complaint, bins)
    rng = np.random.default_rng(seed)
    resampled = []
    for _ in range(draws):
        pick = rng.integers(0, len(scored), len(scored))
        value = mantel_haenszel(listed[pick], complaint[pick], bins[pick])
        if value is not None:
            resampled.append(value)
    by_stratum = []
    for stratum in np.unique(bins):
        inside = bins == stratum
        by_stratum.append(
            {
                "stratum": int(stratum),
                "listed_tenders": int(np.sum(inside & listed)),
                "listed_with_complaint": int(np.sum(inside & listed & complaint)),
                "other_tenders": int(np.sum(inside & ~listed)),
                "other_with_complaint": int(np.sum(inside & ~listed & complaint)),
            }
        )
    return {
        "tenders": len(scored),
        "score_strata": len(by_stratum),
        "odds_ratio": point,
        "odds_ratio_low": float(np.percentile(resampled, 2.5)) if resampled else None,
        "odds_ratio_high": float(np.percentile(resampled, 97.5)) if resampled else None,
        "bootstrap_draws": draws,
        "bootstrap_draws_used": len(resampled),
        "seed": seed,
        "by_stratum": by_stratum,
    }


def complaint_comparison(
    cases: pd.DataFrame,
    complaints: pd.Series,
    scores: pd.DataFrame,
    *,
    strata: int = 5,
    out_of_sample_strata: int = 3,
    draws: int = 2000,
    seed: int = 20261128,
) -> dict:
    """Complaint rates by bid outcome, and the odds ratio within model-score strata.

    ``complaints`` is the registered-complaint indicator indexed by ocid, missing
    outside register coverage; ``scores`` holds ``ocid``, ``review_score`` and
    ``split`` of the complaint model.
    """
    table = outcome_groups(cases).to_frame()
    table["complaint"] = complaints.reindex(table.index)
    covered = table.dropna(subset=["complaint"]).copy()
    covered["complaint"] = covered["complaint"].astype(bool)
    model = scores.set_index("ocid")[["review_score", "split"]]
    covered = covered.join(model, how="left")
    sample = covered.loc[covered["split"].eq(OUT_OF_SAMPLE)]
    return {
        "compared": int(len(table)),
        "with_label": int(len(covered)),
        "by_outcome": _rates(covered),
        "within_model_score_strata": _adjusted(covered, strata, draws, seed),
        "out_of_sample_year": {
            "split": OUT_OF_SAMPLE,
            "by_outcome": _rates(sample),
            "within_model_score_strata": _adjusted(sample, out_of_sample_strata, draws, seed),
        },
    }
