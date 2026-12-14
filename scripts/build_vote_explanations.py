"""Compute a local sensitivity check for every published 3-of-4 flag.

Run with the project's trusted, validated ML release. The dashboard never
deserialises models. Use a new output directory for a different release.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd

from procurement_review.vote_explanations import (
    CUTOFF,
    FAMILIES,
    MIN_VOTES,
    SCHEMA,
    build_trials,
    load_trials,
)
from thesis import paths
from thesis.lineage import file_sha256
from thesis.release import validate_canonical_release


def build(output: Path) -> None:
    if output.exists():
        raise FileExistsError(output)
    release = validate_canonical_release("ml", require_current_provenance=True)
    metadata = json.loads(paths.FEATURE_LIST.read_text())
    definition = metadata["ensemble_explanation"]
    if (
        tuple(definition["detector_families"]) != FAMILIES
        or definition["minimum_models_agreeing"] != MIN_VOTES
        or definition["flag_quantile"] != CUTOFF
    ):
        raise ValueError("The published voting policy changed")
    gold = pd.read_parquet(paths.GOLD_TENDERS)
    if not gold.index.equals(pd.RangeIndex(len(gold))) or not gold.ocid.is_unique:
        raise ValueError("Unexpected detector input index")
    votes = gold[definition["detector_rank_columns"]].ge(CUTOFF).sum(axis=1)
    if not (
        votes.eq(gold.model_agreement_count).all()
        and votes.ge(MIN_VOTES).eq(gold.high_confidence).all()
    ):
        raise ValueError("Vote counts and flags do not match the published ranks")
    scorers = joblib.load(paths.CHAMPION_MODELS)["scorers"]
    trials = build_trials(gold, metadata["ml_features"], scorers)
    if (
        validate_canonical_release("ml", require_current_provenance=True).manifest_sha256
        != release.manifest_sha256
    ):
        raise ValueError("The release changed during the build")
    output.mkdir(parents=True)
    table = output / "trials.parquet"
    trials.to_parquet(table, index=False)
    info = {
        "schema": SCHEMA,
        "release": release.manifest_sha256,
        "table": file_sha256(table),
        "selected": int(gold.high_confidence.sum()),
    }
    (output / "manifest.json").write_text(json.dumps(info, indent=2) + "\n")
    if len(load_trials(output, paths.ML_RELEASE)) != len(trials):
        raise ValueError("Invalid explanation table")
    print(f"Verified {len(trials)} grouped trials for {info['selected']} tenders.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, default=paths.MODELS / "vote_explanations")
    build(ap.parse_args().output)
