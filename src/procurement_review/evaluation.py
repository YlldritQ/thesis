"""Load published research results only for the dataset that was evaluated."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from thesis.lineage import file_sha256


def load_review_evaluation(report: Path, gold: Path, awards: Path) -> dict:
    return _load_bound_report(report, gold, awards, endpoint="official_corrective_order")


def load_registration_evaluation(report: Path, gold: Path, awards: Path) -> dict:
    return _load_bound_report(
        report,
        gold,
        awards,
        endpoint="documented_OSHP_complaint_registration_regardless_of_outcome",
    )


def _load_bound_report(report: Path, gold: Path, awards: Path, *, endpoint: str) -> dict:
    if not report.is_file():
        return {}
    payload = json.loads(report.read_text())
    for name, path in (("gold", gold), ("awards", awards)):
        if not path.is_file() or payload.get(f"{name}_sha256") != file_sha256(path):
            return {}
    if payload.get("schema_version") != 1 or payload.get("endpoint") != endpoint:
        raise ValueError("Unsupported external review evaluation report.")
    return payload


def load_registration_scores(
    directory: Path, gold: Path, awards: Path
) -> tuple[dict, pd.DataFrame]:
    """Expose only a validated, dataset-bound review queue, never stale scores."""
    manifest_path, scores_path = directory / "manifest.json", directory / "scores.csv"
    if not manifest_path.is_file() or not scores_path.is_file():
        return {}, pd.DataFrame()
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("schema_version") != 1 or manifest.get("endpoint") != (
        "documented_OSHP_complaint_registration_regardless_of_outcome"
    ):
        raise ValueError("Unsupported registration model artifact")
    if manifest.get("status") != "validated_retrospective_demo":
        return {}, pd.DataFrame()
    for name, path in (("gold", gold), ("awards", awards), ("scores", scores_path)):
        if not path.is_file() or manifest.get(f"{name}_sha256") != file_sha256(path):
            return {}, pd.DataFrame()
    scores = pd.read_csv(scores_path, float_precision="round_trip")
    required = {
        "ocid",
        "year",
        "review_score",
        "rank",
        "flag_recall80",
        "flag_recall90",
        "flag_recall95",
    }
    if not required.issubset(scores) or scores.ocid.isna().any() or scores.ocid.duplicated().any():
        raise ValueError("Invalid published registration scores")
    if not np.isfinite(pd.to_numeric(scores.review_score, errors="coerce")).all():
        raise ValueError("Registration scores must be finite")
    for column in ("flag_recall80", "flag_recall90", "flag_recall95"):
        if scores[column].isna().any() or not scores[column].isin([True, False]).all():
            raise ValueError("Review flags must be explicit booleans")
        scores[column] = scores[column].astype(bool)
    for _, group in scores.groupby("year", dropna=False):
        if group.year.isna().any() or set(group["rank"]) != set(range(1, len(group) + 1)):
            raise ValueError("Published ranks must be a complete permutation for each year")
        ordered = group.sort_values(["review_score", "ocid"], ascending=[False, True])
        if ordered["rank"].tolist() != list(range(1, len(group) + 1)):
            raise ValueError("Published ranks disagree with scores")
    if (
        (scores.flag_recall80 & ~scores.flag_recall90)
        | (scores.flag_recall90 & ~scores.flag_recall95)
    ).any():
        raise ValueError("Broader review settings cannot exclude the narrower queue")
    known = pd.read_parquet(gold, columns=["ocid", "year"]).set_index("ocid", verify_integrity=True)
    if not scores.ocid.isin(known.index).all():
        raise ValueError("Published scores contain tenders outside the dataset")
    if not scores.set_index("ocid").year.eq(known.loc[scores.ocid, "year"]).all():
        raise ValueError("Published scoring year differs from the dataset")
    return manifest, scores
