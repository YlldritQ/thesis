"""Sensitivity of the published votes to replacing one block of model inputs.

The dashboard reads only the derived table. Only the offline builder needs fitted
models. No refit, label or change to the review queue is involved.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from thesis.lineage import file_sha256

FAMILIES = ("ocsvm", "iso", "hbos", "knn")
CUTOFF = 0.95
MIN_VOTES = 3
BLOCKS = {
    "participation": ["num_bidders", "num_parties", "is_single_bidder", "is_zero_bidder"],
    "structure": [
        "num_lots",
        "lot_value_mismatch",
        "n_awards",
        "n_supplier_identities",
        "winner_top_share",
    ],
    "values": [
        "log_estimated_eur",
        "log_awarded_eur",
        "awarded_value_ratio",
        "value_rank_within_category",
        "value_rank_within_method",
        "value_rank_within_entity",
    ],
    "period": ["days_tender_open", "end_before_start"],
    "delay": ["days_to_first_award"],
    "buyer": ["entity_tender_count"],
}
# Prefer the narrowest group with at least 30 OTHER observations.
COHORTS = {
    "year": ["category", "was_awarded", "procedure_subtype", "year"],
    "procedure": ["category", "was_awarded", "procedure_subtype"],
    "category": ["category", "was_awarded"],
}
SCHEMA = 1


def references(gold: pd.DataFrame, selected: pd.Index, minimum: int = 30) -> pd.DataFrame:
    """Find a real central example per block, never the row being explained.

    Absolute deviations in fractional ranks put counts and monetary features on
    a common scale. Midranks handle large groups of ties. Prefer complete blocks.
    Cohort sizes include the selected case. No complaint outcomes enter here.
    """
    pending = pd.Series(gold.index.isin(selected), index=gold.index)
    parts = []
    for scope, keys in COHORTS.items():
        if not pending.any():
            break
        eligible = gold[keys].notna().all(axis=1)
        for ids in gold.loc[eligible].groupby(keys, observed=True, sort=False).groups.values():
            if len(ids) <= minimum:
                continue
            targets = ids[pending.loc[ids]]
            if not len(targets):
                continue
            pending.loc[targets] = False
            cohort = gold.loc[ids]
            for block, columns in BLOCKS.items():
                sub = cohort[columns]
                distance = (sub.rank() - (sub.count() + 1) / 2).abs() / len(ids)
                central = distance.fillna(len(columns) + 1).sum(axis=1).nsmallest(2).index
                parts.append(
                    pd.DataFrame(
                        {
                            "target": targets,
                            "block": block,
                            "reference": np.where(targets == central[0], central[1], central[0]),
                            "scope": scope,
                            "size": len(ids),
                        }
                    )
                )
    if pending.any():
        raise ValueError("Insufficient comparable tenders for this release")
    return pd.concat(parts, ignore_index=True)


def replacement_ranks(scores: np.ndarray, original: np.ndarray, trial: np.ndarray) -> np.ndarray:
    """Average-tie percentile with one observation replaced in each distinct trial."""
    sorted_scores = np.sort(scores)
    left = np.searchsorted(sorted_scores, trial, side="left") - (original < trial)
    right = np.searchsorted(sorted_scores, trial, side="right") - (original <= trial)
    return (left + right + 2) / (2 * len(scores))


def _knn_distances(scorer, frame: pd.DataFrame) -> np.ndarray:
    """Exclude a case's original reference vector even if a trial moved away from it."""
    k = scorer.n_neighbors
    dist, pos = scorer.nn.kneighbors(scorer.pipe.transform(frame), n_neighbors=k + 1)
    same_row = scorer._reference_index.to_numpy()[pos] == frame.index.to_numpy()[:, None]
    # If the original is outside the first k, the kth neighbour is already correct.
    return np.where(same_row[:, :k].any(axis=1), dist[:, k], dist[:, k - 1])


def build_trials(gold: pd.DataFrame, features: list[str], scorers: dict) -> pd.DataFrame:
    """Score originals and replacements in a common batch, validating the originals."""
    if set(features) != {c for columns in BLOCKS.values() for c in columns} | {"was_awarded"}:
        raise ValueError("Detector features changed")
    selected = gold.index[gold.high_confidence.eq(1)]
    pairs = references(gold, selected)
    x = gold[features]
    variants = x.loc[pairs.target].copy()
    for block, columns in BLOCKS.items():
        rows = pairs.block.eq(block).to_numpy()
        source = pairs.loc[rows, "reference"]
        for col in columns:
            variants.loc[rows, col] = x.loc[source, col].array
    # The original index identifies potential self-neighbours in the fitted kNN sample.
    batch = pd.concat([x, variants])
    out = pairs[["block", "scope", "size"]].copy()
    out["ocid"] = gold.ocid.loc[pairs.target].to_numpy()
    out["reference_ocid"] = gold.ocid.loc[pairs.reference].to_numpy()
    for family in FAMILIES:
        scorer = scorers[family]
        raw = _knn_distances(scorer, batch) if family == "knn" else scorer.score(batch).to_numpy()
        original = raw[: len(x)]
        # Scorers use batch min/max. Recover the original scale before comparing.
        normalized = (raw - original.min()) / np.ptp(original)
        published = gold[f"{family}_score"].to_numpy()
        np.testing.assert_allclose(normalized[: len(x)], published, atol=1e-9, rtol=0)
        np.testing.assert_allclose(
            gold[f"ensemble_rank_{family}"], pd.Series(published).rank(pct=True)
        )
        # A common scaling transformation preserves ordering and ties.
        out[family] = replacement_ranks(original, original[pairs.target.to_numpy()], raw[len(x) :])
    return out


def load_trials(directory: Path, release: Path) -> pd.DataFrame:
    """Reject missing, corrupt or differently versioned explanations without losing the votes."""
    manifest = directory / "manifest.json"
    table = directory / "trials.parquet"
    try:
        info = json.loads(manifest.read_text())
        if not isinstance(info, dict) or info.get("schema") != SCHEMA:
            return pd.DataFrame()
        if info.get("release") != file_sha256(release) or info.get("table") != file_sha256(table):
            return pd.DataFrame()
        trials = pd.read_parquet(table)
        if not (
            len(trials) == len(BLOCKS) * info["selected"]
            and len(trials)
            and trials.ocid.nunique() == info["selected"]
            and trials.block.isin(BLOCKS).all()
            and trials.scope.isin(COHORTS).all()
            and not trials.duplicated(["ocid", "block"]).any()
            and trials["size"].ge(31).all()
            and trials.reference_ocid.notna().all()
            and trials.reference_ocid.ne(trials.ocid).all()
            and np.isfinite(trials[list(FAMILIES)]).all().all()
            and trials[list(FAMILIES)].gt(0).all().all()
            and trials[list(FAMILIES)].le(1).all().all()
        ):
            return pd.DataFrame()
        return trials.set_index("ocid")
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return pd.DataFrame()
