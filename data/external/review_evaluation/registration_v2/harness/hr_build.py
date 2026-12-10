"""Build stage-masked feature tables once per stage.

    python hr_build.py --stage explore

Writes features/<stage>/{v1,ident,lots,calendar,buyertype,asof_buyer,repeat,bidder}.parquet
and a manifest with input hashes, masking and column lists.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, "/Users/ylldrit/Desktop/thesis/src")

import hr_data as data  # noqa: E402
import hr_features as feats  # noqa: E402
from procurement_review.registration_ranker import (  # noqa: E402
    CATEGORICAL,
    CLOSING_FEATURES,
    build_registration_features,
)


def build(stage: str, extract: Path, out: Path, families: list[str] | None = None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    gold = data.load_gold()
    labels = data.load_labels(stage)
    cases = data.load_cases(stage)
    cutoff = data.first_masked_year(stage)
    last_year = 2026 if cutoff is None else cutoff - 1
    raw = data.load_extract(extract)
    u = feats.universe(gold)
    linked = feats.linked_cases(cases, u)
    manifest = {
        "stage": stage,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "first_masked_year": cutoff,
        "register_cases_available": int(len(cases)),
        "latest_case_filed": str(cases.filed.max().date()),
        "inputs_sha256": {str(p): h for p, h in data.FROZEN_SHA256.items()},
        "code_sha256": {
            name: data.sha256(Path(__file__).parent / name)
            for name in ("hr_data.py", "hr_features.py", "hr_build.py")
        },
        "families": {},
    }
    wanted = families or [
        "v1", "ident", "lots", "calendar", "buyertype", "asof_buyer", "repeat", "bidder",
        "bidder2", "sim", "field", "bidder_id",
    ]  # fmt: skip
    for name in wanted:
        categorical: list[str] = []
        if name == "v1":
            frame = build_registration_features(gold, labels, years=range(2020, last_year + 1))
            categorical = list(CATEGORICAL)
            assert set(CLOSING_FEATURES).issubset(frame.columns)
        elif name == "ident":
            frame, categorical = feats.family_ident(u)
        elif name == "lots":
            frame = feats.family_lots(u, gold, raw["lots"])
        elif name == "calendar":
            frame = feats.family_calendar(u, gold)
        elif name == "buyertype":
            frame, categorical = feats.family_buyertype(u)
        elif name == "asof_buyer":
            frame = feats.family_asof_buyer(u, linked)
        elif name == "repeat":
            frame = feats.family_repeat(u, linked)
        elif name == "bidder":
            frame = feats.family_bidder(u, raw["bids"], raw["awards"], cases)
        elif name == "bidder2":
            frame = feats.family_bidder2(u, raw["bids"], cases)
        elif name == "field":
            frame = feats.family_field(u, raw["bids"], cases)
        elif name == "bidder_id":
            frame, categorical = feats.family_bidder_id(u, raw["bids"], cases)
        elif name == "rival":
            frame = feats.family_rival(u, raw["bids"], raw["awards"], cases)
        elif name == "expected":
            frame = feats.family_expected(u, raw["bids"], cases, range(2020, last_year + 2))
        elif name == "sim":
            # Canonical (UTC) years and source-local start days differ at year
            # boundaries, so the local year after the last canonical year is included.
            frame = feats.family_sim(u, gold, linked, range(2020, last_year + 2))
        else:
            raise ValueError(name)
        frame.index.name = "ocid"
        frame.to_parquet(out / f"{name}.parquet")
        manifest["families"][name] = {
            "rows": int(len(frame)),
            "columns": list(frame.columns),
            "categorical": categorical,
            "timing": feats.FAMILY_TIMING.get(name, "v1: notice + closing + history_prior_year"),
            "sha256": data.sha256(out / f"{name}.parquet"),
        }
        print(name, frame.shape, flush=True)
    keys = u[["buyer", "title_loose", "year"]].copy()
    keys.index.name = "ocid"
    keys.to_parquet(out / "keys.parquet")
    previous = out / "manifest.json"
    if previous.exists() and families:
        earlier = json.loads(previous.read_text())["families"]
        manifest["families"] = {**earlier, **manifest["families"]}
    previous.write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, choices=list(data.STAGE_FIRST_MASKED_YEAR))
    parser.add_argument("--extract", type=Path, default=data.WORK / "features/archive-extract")
    parser.add_argument("--families", nargs="*")
    args = parser.parse_args()
    pd.set_option("display.width", 200)
    build(args.stage, args.extract, data.WORK / "features" / args.stage, args.families)
