"""Fixed-weight percentile-rank blends of existing runs (no fitting).

    python hr_blend.py --stage explore --name blend_x --parts runA:0.5 runB:0.5
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import hr_data as data  # noqa: E402
from hr_run import STAGE_FOLDS, evaluate_folds  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--parts", nargs="+", required=True)
    args = parser.parse_args()
    base = data.WORK / "runs" / args.stage
    out = base / args.name
    if out.exists():
        raise ValueError("Run exists")
    parts = [(item.rsplit(":", 1)[0], float(item.rsplit(":", 1)[1])) for item in args.parts]
    labels = data.load_labels(args.stage)
    scores = {}
    for year in STAGE_FOLDS[args.stage]["stability"] + STAGE_FOLDS[args.stage]["scalar"]:
        total = None
        for name, weight in parts:
            s = pd.read_csv(base / name / f"fold{year}.csv", float_precision="round_trip").set_index("ocid").score
            ranked = weight * s.rank(pct=True)
            total = ranked if total is None else total + ranked.reindex(total.index)
        scores[year] = total.rename("score")
    y = labels.label_any_review
    result = {
        "name": args.name,
        "stage": args.stage,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "blend": parts,
        **evaluate_folds(scores, y.loc[pd.concat(scores.values()).index].astype(int), args.stage),
    }
    out.mkdir(parents=True)
    for year, s in scores.items():
        s.to_csv(out / f"fold{year}.csv", index_label="ocid")
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    with open(base / "ledger.jsonl", "a") as handle:
        handle.write(json.dumps({"name": args.name, "created_at": result["created_at"], "blend": parts, "macro": result["macro"], "stability": {k: v["mw80_95"] for k, v in result["folds"].items()}}) + "\n")
    m = result["macro"]
    print(f"{args.name}: MW80-95 {m['mw80_95']:.4f} | W80 {m['w80']:.4f} W90 {m['w90']:.4f} W95 {m['w95']:.4f} | AP {m['average_precision']:.4f} | folds " + " ".join(f"{k}:{v['mw80_95']:.4f}" for k, v in result["folds"].items()))


if __name__ == "__main__":
    main()
