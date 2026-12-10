"""Single confirmation of the Stage 2 winner (protocol v2). Run once.

Order of operations: cut-off transfer study on development folds -> presets from
fold 2024 -> refit on 2020-2024 -> write scores and freeze -> only then read
2025/2026 labels and evaluate against the frozen v1 scores.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, "/Users/ylldrit/Desktop/thesis/src")
import hr_data as data  # noqa: E402
import hr_metrics as metrics  # noqa: E402
from hr_run import MODELS, fit_predict, load_matrix, stacked_text_score  # noqa: E402

OUT = data.WORK / "confirmation"
FIN = data.WORK / "runs" / "finalist"
TARGETS = (0.8, 0.9, 0.95)


def fold(name, year):
    return pd.read_csv(FIN / name / f"fold{year}.csv", float_precision="round_trip").set_index("ocid").score


def main():
    if OUT.exists():
        raise SystemExit("Confirmation already run; it is single-use")
    selection = json.loads((FIN / "selection.json").read_text())
    winner = selection["winner"]
    freeze = json.loads((data.WORK / "protocol/finalists-freeze.json").read_text())
    cfg = next(f for f in freeze["finalists"] if f["name"] == winner)
    dev_labels = data.load_labels("finalist").label_any_review

    # 1. Cut-off transfer on development folds only.
    transfer = []
    for a, b in ((2021, 2022), (2022, 2023), (2023, 2024)):
        sa, sb = fold(winner, a), fold(winner, b)
        ya, yb = dev_labels.loc[sa.index].astype(int), dev_labels.loc[sb.index].astype(int)
        pos = sa[ya.eq(1)].sort_values(ascending=False)
        for r in TARGETS:
            cut = float(pos.iloc[math.ceil(r * len(pos)) - 1])
            share = float(sa.ge(cut).mean())
            k = math.ceil(share * len(sb))
            top = sb.sort_values(ascending=False).index[:k]
            transfer.append({"from": a, "to": b, "target": r,
                             "raw_recall": float(yb[sb.ge(cut)].sum() / yb.sum()), "raw_workload": float(sb.ge(cut).mean()),
                             "quantile_recall": float(yb.loc[top].sum() / yb.sum()), "quantile_workload": k / len(sb)})
    t = pd.DataFrame(transfer)
    mad = {m: float((t[f"{m}_recall"] - t.target).abs().mean()) for m in ("raw", "quantile")}
    method = "raw" if mad["raw"] <= mad["quantile"] else "quantile"
    s24 = fold(winner, 2024)
    y24 = dev_labels.loc[s24.index].astype(int)
    pos = s24[y24.eq(1)].sort_values(ascending=False)
    cuts = {str(r): float(pos.iloc[math.ceil(r * len(pos)) - 1]) for r in TARGETS}
    shares = {str(r): float(s24.ge(cuts[str(r)]).mean()) for r in TARGETS}

    # 2. Refit on 2020-2024 and score everything; no 2025+ label is touched here.
    x, y_all, year, keys, numeric, categorical, _ = load_matrix("confirm", cfg["families"])
    x["log_open_days"] = x["log_open_days"].clip(upper=float(np.log1p(cfg["cap_open_days"])))
    train = year.index[year.between(2020, 2024)]
    x_train, x_all = x.loc[train].copy(), x.copy()
    y_train = y_all.loc[train]
    if cfg["text_stack"]:
        groups = (keys.loc[train, "buyer"] + "|" + keys.loc[train, "title_loose"]).to_numpy()
        oof, pred = stacked_text_score(x_train["text"], y_train, groups, x_all["text"])
        x_train["tx_title_logit"], x_all["tx_title_logit"] = oof, pred
        numeric = numeric + ["tx_title_logit"]
    spec = {"kind": "catboost", "params": cfg["params"], "seeds": cfg["seeds"]}
    score = pd.Series(fit_predict(spec, x_train, y_train, x_all, numeric, categorical), index=x_all.index, name="score")
    OUT.mkdir()
    frame = pd.DataFrame({"year": year, "score": score})
    for r in TARGETS:
        frame[f"flag_recall{int(r * 100)}"] = score.ge(cuts[str(r)])
    frame.to_csv(OUT / "scores.csv", index_label="ocid")
    frozen = {"winner": winner, "config": cfg, "frozen_at": datetime.now(timezone.utc).isoformat(),
              "fit_years": [2020, 2024], "training_rows": int(len(train)), "numeric": numeric, "categorical": categorical,
              "cutoff_transfer": {"table": transfer, "mean_abs_deviation": mad, "chosen": method},
              "score_cutoffs_from_fold_2024": cuts, "flagged_share_on_fold_2024": shares,
              "scores_sha256": data.sha256(OUT / "scores.csv"),
              "code_sha256": {n: data.sha256(Path(__file__).parent / n) for n in ("hr_data.py", "hr_features.py", "hr_metrics.py", "hr_run.py", "hr_build.py", "hr_confirm.py")},
              "labels_of_2025_2026_read": False}
    (OUT / "freeze.json").write_text(json.dumps(frozen, indent=2) + "\n")

    # 3. Evaluation against the frozen v1 scores.
    base = pd.read_csv(data.REG / "heldout-scores.csv", float_precision="round_trip").set_index("ocid")
    result = {"winner": winner, "years": {}}
    boot_folds = {}
    for yr in (2025, 2026):
        ids = year.index[year.eq(yr)]
        assert set(ids) == set(base.index[base.year.eq(yr)])
        y = y_all.loc[ids]
        new, old = score.loc[ids], base.loc[ids, "candidate"]
        res = {"n": len(ids), "positive": int(y.sum()), "new": metrics.summary(y, new), "v1": metrics.summary(y, old), "same_workload": {}, "same_hits": {}, "new_presets": {}}
        for r in (80, 90, 95):
            k = int(base.loc[ids, f"flag_recall_{r}"].sum())
            hits_old = int(y[base.loc[ids, f"flag_recall_{r}"]].sum())
            res["same_workload"][f"v1_preset{r}"] = {"flags": k, "v1_hits": hits_old, "new_hits": metrics.hits_at(y, new, k)}
            if hits_old:
                res["same_hits"][f"v1_preset{r}"] = {"hits": hits_old, "v1_flags": k, "new_flags": metrics.flags_for_hits(y, new, hits_old), "v1_min_flags": metrics.flags_for_hits(y, old, hits_old)}
            flag = frame.loc[ids, f"flag_recall{r}"]
            kq = math.ceil(shares[str(r / 100)] * len(ids))
            res["new_presets"][str(r)] = {"score_cutoff": {"flags": int(flag.sum()), "hits": int(y[flag].sum())},
                                         "workload_quantile": {"flags": kq, "hits": metrics.hits_at(y, new, kq)}}
        result["years"][str(yr)] = res
        boot_folds[str(yr)] = pd.DataFrame({"y": y, "new": new, "v1": old})
    result["bootstrap_2025_new_minus_v1"] = metrics.paired_bootstrap({"2025": boot_folds["2025"]}, "new", "v1")
    w = result["years"]["2025"]["same_workload"]
    result["G5_2025"] = all(w[f"v1_preset{r}"]["new_hits"] >= w[f"v1_preset{r}"]["v1_hits"] for r in (90, 95))
    (OUT / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"transfer_mad": mad, "method": method, "cuts": cuts, "shares": shares}, indent=1))
    for yr, res in result["years"].items():
        print(yr, "n", res["n"], "pos", res["positive"])
        for k in ("v1", "new"):
            s = res[k]
            print(f"  {k}: MW {s['mw80_95']:.4f} AP {s['average_precision']:.4f} " + " ".join(f"R{t}: {s[f'recall{t}']['flagged']} flags P {s[f'recall{t}']['precision']:.4f}" for t in (80, 90, 95)) + f" top5 hits {s['top5pct']['hits']}")
        print("  same workload:", res["same_workload"]); print("  same hits:", res["same_hits"]); print("  new presets:", res["new_presets"])
    print("bootstrap 2025:", {k: (round(v["mean_difference"], 4), [round(c, 4) for c in v["ci95"]]) for k, v in result["bootstrap_2025_new_minus_v1"].items()})
    print("G5 (2025):", result["G5_2025"])


if __name__ == "__main__":
    main()
