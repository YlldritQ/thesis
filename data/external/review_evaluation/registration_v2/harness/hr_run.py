"""Rolling-origin runner for protocol registration-high-recall-v2.

    python hr_run.py --stage explore --name v1_ref --families v1 --model cat_v1

Fold Y fits on covered tenders of 2020..Y-1 and scores covered tenders of Y.
Every transformation (text vectoriser, stacked text score, target statistics
inside CatBoost) is fitted on the fold's training years only.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, "/Users/ylldrit/Desktop/thesis/src")

import hr_data as data  # noqa: E402
import hr_metrics as metrics  # noqa: E402
from procurement_review.registration_ranker import CATEGORICAL, CLOSING_FEATURES  # noqa: E402

STAGE_FOLDS = {
    "explore": {"scalar": [2022, 2023], "stability": [2021]},
    "finalist": {"scalar": [2022, 2023, 2024], "stability": [2021]},
}
MODELS = {
    # The frozen v1 configuration (thread_count 2 keeps exact v1 arithmetic).
    "cat_v1": {
        "kind": "catboost",
        "params": {
            "iterations": 450,
            "depth": 6,
            "learning_rate": 0.04,
            "l2_leaf_reg": 10,
            "auto_class_weights": None,
            "thread_count": 2,
        },
        "seeds": [7, 19],
    },
    "logit": {
        "kind": "logit",
        "params": {"C": 0.3, "max_iter": 2000, "class_weight": "balanced", "solver": "liblinear"},
        "min_frequency": 5,
    },
    "hgb": {
        "kind": "hgb",
        "params": {
            "max_iter": 400,
            "learning_rate": 0.04,
            "max_leaf_nodes": 31,
            "l2_regularization": 10,
            "early_stopping": False,
        },
        "min_frequency": 20,
    },
}


def parse_value(text: str):
    for cast in (json.loads,):
        try:
            return cast(text)
        except ValueError:
            pass
    return text


def load_matrix(stage: str, families: list[str], drop: list[str] | None = None):
    """Join family tables on the covered evaluation population of the stage."""
    directory = data.WORK / "features" / stage
    manifest = json.loads((directory / "manifest.json").read_text())
    labels = data.load_labels(stage)
    # Sorted OCID order, as in the frozen v1 experiment: CatBoost depends on row order.
    covered = labels.index[labels.coverage_status.eq("covered")].sort_values()
    frames, numeric, categorical = [], [], []
    for family in families:
        frame = pd.read_parquet(directory / f"{family}.parquet")
        cats = manifest["families"][family]["categorical"]
        if family == "v1":
            frame = frame[CLOSING_FEATURES + CATEGORICAL + ["text"]]
            columns = list(CLOSING_FEATURES)
        else:
            columns = [c for c in frame.columns if c not in cats]
        frames.append(frame)
        numeric += columns
        categorical += cats
    x = pd.concat([frame.reindex(covered) for frame in frames], axis=1)
    if x.columns.duplicated().any():
        raise ValueError("Duplicate feature names across families")
    drop = set(drop or [])
    unknown = drop.difference(numeric + categorical)
    if unknown:
        raise ValueError(f"Unknown columns to drop: {sorted(unknown)}")
    numeric = [c for c in numeric if c not in drop]
    categorical = [c for c in categorical if c not in drop]
    for column in categorical:
        x[column] = x[column].fillna("missing").astype(str)
    keys = pd.read_parquet(directory / "keys.parquet").reindex(covered)
    year = labels.loc[covered, "year"].astype(int)
    y = labels.loc[covered, "label_any_review"].astype(int)
    return x, y, year, keys, numeric, categorical, manifest


def stacked_text_score(text_train, y_train, groups_train, text_test, *, char: bool = False):
    """Cross-fitted title model: out-of-fold for training rows, full fit for test."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold
    from sklearn.pipeline import make_pipeline, make_union

    def make():
        word = TfidfVectorizer(max_features=15000, min_df=3, ngram_range=(1, 2), sublinear_tf=True)
        vectoriser = (
            make_union(
                word,
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    min_df=5,
                    max_features=40000,
                    sublinear_tf=True,
                ),
            )
            if char
            else word
        )
        return make_pipeline(
            vectoriser,
            LogisticRegression(
                C=0.3, max_iter=1500, class_weight="balanced", random_state=7, solver="liblinear"
            ),
        )

    oof = np.zeros(len(text_train))
    for fit_index, hold_index in GroupKFold(n_splits=5).split(text_train, y_train, groups_train):
        model = make().fit(text_train.iloc[fit_index], y_train.iloc[fit_index])
        oof[hold_index] = model.decision_function(text_train.iloc[hold_index])
    full = make().fit(text_train, y_train)
    return oof, full.decision_function(text_test)


def fit_predict(spec, x_train, y_train, x_test, numeric, categorical, weights=None):
    kind = spec["kind"]
    if kind == "catboost":
        from catboost import CatBoostClassifier

        columns = numeric + categorical
        predictions = []
        for seed in spec["seeds"]:
            model = CatBoostClassifier(
                **spec["params"], random_seed=seed, verbose=False, allow_writing_files=False
            )
            model.fit(x_train[columns], y_train, cat_features=categorical, sample_weight=weights)
            predictions.append(model.predict_proba(x_test[columns])[:, 1])
        return np.mean(predictions, axis=0)
    if kind == "catboost_rank":
        from catboost import CatBoost, Pool

        columns = numeric + categorical
        group_train = np.zeros(len(x_train), dtype=int)
        predictions = []
        for seed in spec["seeds"]:
            model = CatBoost(
                {**spec["params"], "random_seed": seed, "verbose": False, "allow_writing_files": False}
            )
            model.fit(Pool(x_train[columns], y_train, cat_features=categorical, group_id=group_train))
            predictions.append(
                model.predict(Pool(x_test[columns], cat_features=categorical, group_id=np.zeros(len(x_test), dtype=int)))
            )
        return np.mean(predictions, axis=0)
    if kind in ("logit", "hgb"):
        from sklearn.compose import ColumnTransformer
        from sklearn.ensemble import HistGradientBoostingClassifier
        from sklearn.impute import SimpleImputer
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import OneHotEncoder, StandardScaler

        dense = kind == "hgb"
        prep = ColumnTransformer(
            [
                (
                    "numeric",
                    Pipeline(
                        [
                            ("impute", SimpleImputer(strategy="median", add_indicator=True)),
                            ("scale", StandardScaler()),
                        ]
                    ),
                    numeric,
                ),
                ("category", OneHotEncoder(handle_unknown="ignore", sparse_output=not dense, min_frequency=spec.get("min_frequency")), categorical),
            ],
            sparse_threshold=0 if dense else 1,
        )
        model = (
            HistGradientBoostingClassifier(**spec["params"], random_state=7)
            if dense
            else LogisticRegression(**spec["params"], random_state=7)
        )
        pipeline = Pipeline([("prep", prep), ("model", model)])
        pipeline.fit(x_train, y_train, **({"model__sample_weight": weights} if weights is not None else {}))
        return pipeline.predict_proba(x_test)[:, 1]
    raise ValueError(kind)


def evaluate_folds(scores_by_fold: dict, y: pd.Series, stage: str) -> dict:
    folds = {str(year): metrics.summary(y.loc[s.index], s) for year, s in scores_by_fold.items()}
    scalar_years = [str(v) for v in STAGE_FOLDS[stage]["scalar"] if str(v) in folds]
    macro = {}
    if scalar_years:
        macro = {
            "folds": scalar_years,
            "mw80_95": float(np.mean([folds[v]["mw80_95"] for v in scalar_years])),
            "average_precision": float(np.mean([folds[v]["average_precision"] for v in scalar_years])),
            **{
                f"w{t}": float(np.mean([folds[v][f"recall{t}"]["workload"] for v in scalar_years]))
                for t in (80, 90, 95)
            },
            **{
                f"p{t}": float(np.mean([folds[v][f"recall{t}"]["precision"] for v in scalar_years]))
                for t in (80, 90, 95)
            },
            "top5_recall": float(np.mean([folds[v]["top5pct"]["recall"] for v in scalar_years])),
        }
    return {"folds": folds, "macro": macro}


def run(args) -> dict:
    stage = args.stage
    if stage not in STAGE_FOLDS:
        raise ValueError("Confirmation is run by the dedicated frozen script")
    out = data.WORK / "runs" / stage / args.name
    if out.exists():
        raise ValueError(f"Run {args.name} exists; choose a new name")
    spec = json.loads(json.dumps(MODELS[args.model]))
    for item in args.set or []:
        key, value = item.split("=", 1)
        if key == "seeds":
            spec["seeds"] = parse_value(value)
        elif key == "kind":
            spec["kind"] = value
        else:
            spec["params"][key] = parse_value(value)
    families = args.families.split(",")
    x, y, year, keys, numeric, categorical, manifest = load_matrix(stage, families, args.drop)
    if args.cap_open:
        # Before 24 Jan 2023 the recorded deadline includes later extensions; cap the open period.
        x["log_open_days"] = x["log_open_days"].clip(upper=float(np.log1p(args.cap_open)))
    fold_years = args.folds or STAGE_FOLDS[stage]["stability"] + STAGE_FOLDS[stage]["scalar"]
    started = time.monotonic()
    scores_by_fold = {}
    for target in fold_years:
        train = year.index[year.between(2020, target - 1)]
        test = year.index[year.eq(target)]
        if args.train_window:
            train = year.index[year.between(max(2020, target - args.train_window), target - 1)]
        x_train, x_test = x.loc[train].copy(), x.loc[test].copy()
        fold_numeric = list(numeric)
        if args.text_stack:
            groups = (keys.loc[train, "buyer"] + "|" + keys.loc[train, "title_loose"]).to_numpy()
            oof, pred = stacked_text_score(
                x_train["text"], y.loc[train], groups, x_test["text"], char=args.text_stack == "char"
            )
            x_train["tx_title_logit"], x_test["tx_title_logit"] = oof, pred
            fold_numeric.append("tx_title_logit")
        weights = None
        if args.recency:
            weights = (args.recency ** (target - 1 - year.loc[train])).to_numpy(dtype=float)
        score = fit_predict(spec, x_train, y.loc[train], x_test, fold_numeric, categorical, weights)
        scores_by_fold[target] = pd.Series(score, index=test, name="score")
        print(f"fold {target}: train {len(train)} test {len(test)} done {time.monotonic() - started:.0f}s", flush=True)
    result = {
        "name": args.name,
        "stage": stage,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "families": families,
        "model": args.model,
        "spec": spec,
        "drop": args.drop or [],
        "text_stack": args.text_stack,
        "recency": args.recency,
        "train_window": args.train_window,
        "cap_open": args.cap_open,
        "numeric": numeric + (["tx_title_logit"] if args.text_stack else []),
        "categorical": categorical,
        "feature_manifest_built_at": manifest["built_at"],
        "code_sha256": {
            name: data.sha256(Path(__file__).parent / name)
            for name in ("hr_data.py", "hr_features.py", "hr_metrics.py", "hr_run.py")
        },
        "seconds": round(time.monotonic() - started, 1),
        **evaluate_folds(scores_by_fold, y, stage),
    }
    out.mkdir(parents=True)
    for target, score in scores_by_fold.items():
        score.to_csv(out / f"fold{target}.csv", index_label="ocid")
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    with open(data.WORK / "runs" / stage / "ledger.jsonl", "a") as handle:
        handle.write(
            json.dumps(
                {
                    "name": args.name,
                    "created_at": result["created_at"],
                    "families": families,
                    "model": args.model,
                    "set": args.set or [],
                    "drop": args.drop or [],
                    "text_stack": args.text_stack,
                    "macro": result["macro"],
                    "stability": {k: v["mw80_95"] for k, v in result["folds"].items()},
                }
            )
            + "\n"
        )
    m = result["macro"]
    print(
        f"{args.name}: MW80-95 {m['mw80_95']:.4f} | W80 {m['w80']:.4f} W90 {m['w90']:.4f} W95 {m['w95']:.4f} "
        f"| AP {m['average_precision']:.4f} | folds "
        + " ".join(f"{k}:{v['mw80_95']:.4f}" for k, v in result["folds"].items())
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--families", required=True)
    parser.add_argument("--model", default="cat_v1")
    parser.add_argument("--set", nargs="*", help="model parameter overrides key=value (JSON values)")
    parser.add_argument("--drop", nargs="*")
    parser.add_argument("--text-stack", choices=["word", "char"])
    parser.add_argument("--recency", type=float, help="yearly weight decay toward older training years")
    parser.add_argument("--train-window", type=int, help="use only the last N training years")
    parser.add_argument("--folds", nargs="*", type=int)
    parser.add_argument("--cap-open", type=float, help="winsorise the recorded open period at N days")
    run(parser.parse_args())
