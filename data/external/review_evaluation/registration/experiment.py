"""Frozen complaint-opening experiment. Never select on2025/2026 outcomes."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    ExtraTreesClassifier,
    HistGradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits

ROOT = Path("/Users/ylldrit/Desktop/thesis")
OUT = Path(__file__).parent
CATS = ["buyer", "category", "procedure_subtype", "award_criteria"]
BASE = [
    "log_estimated_eur",
    "num_lots",
    "title_words",
    "title_chars",
    "retender",
    "month_sin",
    "month_cos",
    "buyer_log_count",
    "buyer_log_mean_value",
    "buyer_value_percentile",
    "category_value_percentile",
    "buyer_review_rate",
    "category_review_rate",
    "procedure_review_rate",
    "buyer_log_review_count",
]
CLOSE = BASE + [
    "log_open_days",
    "open_days_missing",
    "log_bidders",
    "bidders_missing",
    "buyer_historical_single_share",
    "category_historical_single_share",
    "buyer_bidders_percentile",
    "category_bidders_percentile",
]
HISTORY = [
    "buyer_review_rate",
    "category_review_rate",
    "procedure_review_rate",
    "buyer_log_review_count",
]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(value, path):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def cleantext(value):
    return "".join(
        c for c in unicodedata.normalize("NFKD", str(value).lower()) if not unicodedata.combining(c)
    )


def percentile(query, history, field, group):
    out = pd.Series(np.nan, index=query.index, dtype=float)
    for key, part in query.groupby(group):
        vals = np.sort(history.loc[history[group].eq(key), field].dropna().to_numpy(dtype=float))
        current = part[field].dropna()
        if len(vals) >= 5:
            out.loc[current.index] = (
                np.searchsorted(vals, current, "left") + np.searchsorted(vals, current, "right")
            ) / (2 * len(vals))
    return out


def build_features(gold, labels):
    g = gold.copy()
    g["buyer"] = g.procuring_entity_id.fillna(g.procuring_entity_name).astype(str)
    g["text"] = g.title.fillna("").map(cleantext)
    g["log_estimated_eur"] = np.log1p(g.estimated_value_eur.clip(lower=0))
    g["observed_bids"] = g.num_bidders.where(g.bidder_data_observed).astype(float)
    filed = pd.to_datetime(labels.first_filed_date, errors="coerce", utc=True)
    # Reviews of target/current-year OCIDs cannot contribute to their own history,
    # even when an old procedure received a newer compiled snapshot date.
    result = []
    for year in range(2020, 2027):
        q = g.loc[g.year.eq(year)].copy()
        h = g.loc[g.year.lt(year)].copy()
        cut = pd.Timestamp(year=year, month=1, day=1, tz="UTC")
        f = q[CATS + ["text", "log_estimated_eur", "num_lots"]].copy()
        f[CATS] = f[CATS].fillna("missing").astype(str)
        f["title_words"] = q.text.str.split().str.len().clip(0, 100)
        f["title_chars"] = q.text.str.len().clip(0, 1000)
        f["retender"] = q.text.str.contains(
            "ritender|ri-tender|ri tender|rishpall", regex=True
        ).astype(float)
        month = q.start_date.dt.month.fillna(1)
        f["month_sin"] = np.sin(2 * np.pi * month / 12)
        f["month_cos"] = np.cos(2 * np.pi * month / 12)
        counts = h.buyer.value_counts()
        f["buyer_log_count"] = np.log1p(q.buyer.map(counts).fillna(0))
        f["buyer_log_mean_value"] = np.log1p(
            q.buyer.map(h.groupby("buyer").estimated_value_eur.mean()).clip(lower=0)
        )
        for group in ["buyer", "category"]:
            f[group + "_value_percentile"] = percentile(q, h, "estimated_value_eur", group)
        eligible_history = h.loc[h.year.ge(2020)]
        earlier = labels.index[(labels.label_any_review.eq(1)) & filed.lt(cut)]
        reviewed = eligible_history.loc[eligible_history.index.intersection(earlier)]
        prior = len(reviewed) / len(eligible_history) if len(eligible_history) else 0
        for group in ["buyer", "category", "procedure_subtype"]:
            total = q[group].map(eligible_history[group].value_counts()).fillna(0)
            yes = q[group].map(reviewed[group].value_counts()).fillna(0)
            name = "procedure" if group == "procedure_subtype" else group
            f[name + "_review_rate"] = (yes + 50 * prior) / (total + 50)
            if group == "buyer":
                f["buyer_log_review_count"] = np.log1p(yes)
        f["log_open_days"] = np.log1p(q.days_tender_open.where(q.days_tender_open.between(0, 365)))
        f["open_days_missing"] = f.log_open_days.isna().astype(float)
        f["log_bidders"] = np.log1p(q.observed_bids)
        f["bidders_missing"] = q.bidder_data_missing.astype(float)
        bh = h.loc[h.end_date.lt(cut) & h.observed_bids.notna()].copy()
        bh["single"] = bh.observed_bids.eq(1).astype(float)
        for group in ["buyer", "category"]:
            f[group + "_historical_single_share"] = q[group].map(bh.groupby(group).single.mean())
            f[group + "_bidders_percentile"] = percentile(q, bh, "observed_bids", group)
        result.append(f)
    return pd.concat(result).sort_index()


def columns(name):
    numeric = BASE if "notice" in name else CLOSE
    cats = CATS
    if name == "cat_close_no_history":
        numeric = [c for c in numeric if c not in HISTORY]
    if name == "cat_close_no_buyer":
        cats = [c for c in cats if c != "buyer"]
        numeric = [c for c in numeric if not c.startswith("buyer_")]
    return list(numeric), list(cats)


def fit(name, x, y):
    numeric, cats = columns(name)
    if name.startswith("cat_"):
        models = []
        data = x[numeric + cats]
        for seed in (7, 19):
            model = CatBoostClassifier(
                iterations=450,
                depth=6 if "_d6" in name else 4,
                learning_rate=0.04,
                l2_leaf_reg=10,
                auto_class_weights=None if name.endswith("unweighted") else "SqrtBalanced",
                random_seed=seed,
                thread_count=2,
                verbose=False,
                allow_writing_files=False,
            )
            model.fit(data, y, cat_features=cats)
            models.append(model)
        return ("cat", numeric + cats, models)
    dense = name.startswith(("hgb", "mlp"))
    numeric_pipe = Pipeline(
        [
            ("impute", SimpleImputer(strategy="median", add_indicator=True)),
            ("scale", StandardScaler()),
        ]
    )
    transforms = [
        ("numeric", numeric_pipe, numeric),
        ("category", OneHotEncoder(handle_unknown="ignore", sparse_output=not dense), cats),
    ]
    if name == "logit_title_close":
        transforms.append(
            (
                "text",
                TfidfVectorizer(
                    max_features=15000, min_df=3, ngram_range=(1, 2), sublinear_tf=True
                ),
                "text",
            )
        )
    prep = ColumnTransformer(transforms, sparse_threshold=0 if dense else 1)
    if name.startswith("hgb"):
        model = HistGradientBoostingClassifier(
            max_iter=250,
            learning_rate=0.06,
            max_leaf_nodes=15,
            l2_regularization=10,
            early_stopping=False,
            random_state=7,
        )
    elif name == "extra_trees_close":
        model = ExtraTreesClassifier(
            n_estimators=300,
            min_samples_leaf=8,
            max_features=0.7,
            class_weight="balanced",
            random_state=7,
            n_jobs=2,
        )
    elif name == "random_forest_close":
        model = RandomForestClassifier(
            n_estimators=300,
            min_samples_leaf=8,
            max_features=0.7,
            class_weight="balanced_subsample",
            random_state=7,
            n_jobs=2,
        )
    elif name.startswith("mlp"):
        model = MLPClassifier(
            hidden_layer_sizes=(64, 32),
            alpha=0.01,
            max_iter=120,
            early_stopping=False,
            random_state=7,
        )
    else:
        model = LogisticRegression(
            C=0.3, max_iter=1500, class_weight="balanced", random_state=7, solver="liblinear"
        )
    pipeline = Pipeline([("prep", prep), ("model", model)])
    pipeline.fit(x, y)
    return ("sklearn", None, pipeline)


def predict(model, x):
    kind, cols, obj = model
    if kind == "cat":
        return np.mean([m.predict_proba(x[cols])[:, 1] for m in obj], axis=0)
    return obj.predict_proba(x)[:, 1]


def order(scores, gold):
    f = pd.DataFrame({"score": scores, "value": gold.loc[scores.index, "estimated_value_eur"]})
    return (
        f.reset_index()
        .sort_values(["score", "ocid"], ascending=[False, True], na_position="last")
        .ocid.to_list()
    )


def metrics(scores, labels, gold):
    idx = order(scores, gold)
    y = labels.loc[idx].astype(int)
    k = math.ceil(0.05 * len(y))
    hits = int(y.iloc[:k].sum())
    return {
        "n": len(y),
        "positive": int(y.sum()),
        "k": k,
        "hits": hits,
        "recall": hits / int(y.sum()),
        "precision": hits / k,
        "average_precision": float(average_precision_score(labels.loc[scores.index], scores)),
    }


def blend(name, scores):
    mapping = {
        "blend_cat_logit_75_25": ("logit_title_close", 0.75),
        "blend_cat_logit_50_50": ("logit_title_close", 0.5),
        "blend_cat_forest_75_25": ("random_forest_close", 0.75),
        "blend_cat_hgb_75_25": ("hgb_close", 0.75),
    }
    other, w = mapping[name]
    return w * scores["cat_close_d4"].rank(pct=True) + (1 - w) * scores[other].rank(pct=True)


def train(args):
    if (OUT / "selected-freeze.json").exists():
        raise ValueError("Frozen experiment exists; use a new reproduction directory")
    protocol = json.loads((OUT / "protocol.json").read_text())
    run_start = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "protocol_sha256": sha(OUT / "protocol.json"),
        "threshold_addendum_sha256": sha(OUT / "threshold-addendum.json"),
        "identity_addendum_sha256": sha(OUT / "identity-addendum.json"),
        "script_sha256": sha(__file__),
        "labels_sha256": sha(args.labels),
        "gold_sha256": sha(ROOT / "data/gold/tender_summary.parquet"),
        "versions": {
            name: importlib.metadata.version(name)
            for name in ["numpy", "pandas", "scikit-learn", "catboost"]
        },
        "heldout_labels_not_used_for_selection": True,
    }
    with (OUT / "run-start.json").open("x") as handle:
        json.dump(run_start, handle, indent=2)
        handle.write("\n")
    gold = pd.read_parquet(ROOT / "data/gold/tender_summary.parquet").set_index(
        "ocid", verify_integrity=True
    )
    labels = pd.read_csv(args.labels).set_index("ocid", verify_integrity=True)
    assert labels.index.is_unique and set(gold.index) == set(labels.index)
    dated = gold.index[gold.year.between(2020, 2026)]
    needed = dated[labels.loc[dated, "coverage_status"].eq("covered")]
    assert labels.loc[needed, "label_any_review"].isin([0, 1]).all()
    labels.loc[dated.difference(needed)].to_csv(OUT / "identity-exclusions.csv")
    features = build_features(gold, labels).loc[needed].sort_index()
    features.to_parquet(OUT / "features.parquet")
    tr = features.index[gold.loc[features.index, "year"].between(2020, 2023)]
    dev = features.index[gold.loc[features.index, "year"].eq(2024)]
    y = labels.label_any_review
    assert y.loc[tr].nunique() == 2 and y.loc[dev].nunique() == 2
    # Persist the split without inspecting2025/2026 target counts.
    split = pd.DataFrame(
        {
            "year": gold.loc[needed, "year"],
            "role": np.where(
                gold.loc[needed, "year"].le(2023),
                "train",
                np.where(
                    gold.loc[needed, "year"].eq(2024),
                    "development",
                    np.where(gold.loc[needed, "year"].eq(2025), "test", "audit"),
                ),
            ),
        },
        index=needed,
    )
    split.to_csv(OUT / "splits.csv")
    scores = pd.DataFrame(index=dev)
    results = {}
    models = {}
    for name in protocol["candidates"]:
        started = time.monotonic()
        if name.startswith("blend"):
            scores[name] = blend(name, scores)
        else:
            models[name] = fit(name, features.loc[tr], y.loc[tr].astype(int))
            scores[name] = predict(models[name], features.loc[dev])
        results[name] = {
            **metrics(scores[name], y.loc[dev], gold),
            "fit_seconds": round(time.monotonic() - started, 2),
        }
        scores.to_csv(OUT / "development-scores.csv")
        dump(results, OUT / "development-results.json")
        print(name, results[name], flush=True)
    selected = sorted(
        results, key=lambda n: (-results[n]["recall"], -results[n]["average_precision"], n)
    )[0]
    positives = scores.loc[y.loc[dev].eq(1), selected].sort_values(ascending=False)
    thresholds = {
        str(target): float(positives.iloc[math.ceil(target * len(positives)) - 1])
        for target in [0.8, 0.9, 0.95]
    }
    frozen = {
        "selected": selected,
        "selected_at": datetime.now(timezone.utc).isoformat(),
        "protocol_sha256": sha(OUT / "protocol.json"),
        "threshold_addendum_sha256": sha(OUT / "threshold-addendum.json"),
        "identity_addendum_sha256": sha(OUT / "identity-addendum.json"),
        "labels_sha256": sha(args.labels),
        "features_sha256": sha(OUT / "features.parquet"),
        "development_results": results,
        "thresholds": thresholds,
        "test_outcome_metrics_read": False,
        "fit_years": [2020, 2021, 2022, 2023, 2024],
        "gold_sha256": sha(ROOT / "data/gold/tender_summary.parquet"),
        "script_sha256": sha(__file__),
    }
    dump(frozen, OUT / "selected-freeze.json")
    print("FROZEN_SELECTION", selected, thresholds, flush=True)
    fitids = features.index[gold.loc[features.index, "year"].between(2020, 2024)]
    testids = features.index[gold.loc[features.index, "year"].between(2025, 2026)]
    if selected.startswith("blend"):
        other = {
            "blend_cat_logit_75_25": "logit_title_close",
            "blend_cat_logit_50_50": "logit_title_close",
            "blend_cat_forest_75_25": "random_forest_close",
            "blend_cat_hgb_75_25": "hgb_close",
        }[selected]
        fitted = {
            n: fit(n, features.loc[fitids], y.loc[fitids].astype(int))
            for n in ["cat_close_d4", other]
        }
        component = pd.DataFrame(
            {n: predict(m, features.loc[testids]) for n, m in fitted.items()}, index=testids
        )
        # Percentile blends are computed separately in each deployment annual cohort.
        testscore = pd.concat(
            [
                blend(selected, component.loc[gold.loc[testids, "year"].eq(yr)])
                for yr in [2025, 2026]
            ]
        )
    else:
        fitted = fit(selected, features.loc[fitids], y.loc[fitids].astype(int))
        testscore = pd.Series(predict(fitted, features.loc[testids]), index=testids)
    result = pd.DataFrame(
        {
            "year": gold.loc[testids, "year"],
            "candidate": testscore,
            "estimated_value": gold.loc[testids, "estimated_value_eur"],
            "recorded_bidders": gold.loc[testids, "num_bidders"].astype(float),
        },
        index=testids,
    )
    for target, threshold in thresholds.items():
        result["flag_recall_" + str(int(float(target) * 100))] = testscore.ge(threshold)
    result.to_csv(OUT / "heldout-scores.csv")
    if selected.startswith("blend"):
        all_components = pd.DataFrame(
            {name: predict(model, features) for name, model in fitted.items()}, index=features.index
        )
        all_scores = pd.concat(
            [
                blend(selected, all_components.loc[gold.loc[features.index, "year"].eq(year)])
                for year in range(2020, 2027)
            ]
        )
    else:
        all_scores = pd.Series(predict(fitted, features), index=features.index)
    deployment = pd.DataFrame(
        {
            "year": gold.loc[features.index, "year"],
            "review_score": all_scores,
            "split": split.role.reindex(features.index),
        },
        index=features.index,
    )
    for target, threshold in thresholds.items():
        deployment["flag_recall_" + str(int(float(target) * 100))] = all_scores.ge(threshold)
    deployment["annual_rank"] = 0
    for _year, rows in deployment.groupby("year"):
        ids = order(rows.review_score, gold)
        deployment.loc[ids, "annual_rank"] = np.arange(1, len(ids) + 1)
    deployment.to_csv(OUT / "all-covered-scores.csv")
    joblib.dump(
        {
            "selected": selected,
            "model": fitted,
            "feature_bank": CLOSE,
            "selected_columns": {
                name: {
                    "numeric": columns(name)[0],
                    "categorical": columns(name)[1],
                    "text": name == "logit_title_close",
                }
                for name in (fitted.keys() if isinstance(fitted, dict) else [selected])
            },
            "threshold_interpretation": "Development cutoffs transferred unchanged after refit; actual heldout recall must be measured, not assumed.",
            "categorical": CATS,
            "thresholds": thresholds,
        },
        OUT / "selected-model.joblib",
    )
    dump(
        {
            "status": "frozen_before_heldout_label_join",
            "selection_sha256": sha(OUT / "selected-freeze.json"),
            "scores_sha256": sha(OUT / "heldout-scores.csv"),
            "all_covered_scores_sha256": sha(OUT / "all-covered-scores.csv"),
            "model_sha256": sha(OUT / "selected-model.joblib"),
            "script_sha256": sha(__file__),
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
        OUT / "heldout-freeze.json",
    )
    print("FROZEN_HELDOUT_SCORES", result.shape, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--labels", type=Path, required=True)
    args = p.parse_args()
    with threadpool_limits(limits=2):
        train(args)
