"""Rank tenders by associations learned from earlier procurement review decisions.

The adjudicated track compares outcomes in the selected set of reviewed tenders.
The background track retrieves known corrective decisions from the wider archive.
Neither track reconstructs the exact contents of the original tender notice.
"""

from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from compare_review_rankings import group_percentile, rank
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits

from thesis.lineage import file_sha256
from thesis.paths import GOLD_TENDERS

OUTCOMES = {"no_corrective": 0, "corrective": 1}
NUMERICAL = (
    "log_estimated_eur",
    "num_lots",
    "historical_category_value_percentile",
    "historical_buyer_value_percentile",
    "historical_buyer_tender_count",
)
CATEGORICAL = ("category", "procedure_subtype", "award_criteria", "procuring_entity_id")
STRATEGIES = ("logistic_c01", "logistic_c1", "hgb_leaves7", "hgb_leaves15", "random_forest")
BACKGROUND_YEARS = (2017, 2018, 2019, 2020)


def normalize(value: str) -> str:
    return "".join(unicodedata.normalize("NFKC", value).split()).casefold()


def read_decisions(path: Path, tenders: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    decisions = pd.read_csv(path, dtype=str, keep_default_na=False)
    required = {"tender_id", "decision_date", "outcome", "evidence_url"}
    if missing := required.difference(decisions.columns):
        raise ValueError(f"Missing decision columns: {', '.join(sorted(missing))}.")
    keys = tenders["tender_id"].fillna("").map(normalize)
    unique = keys.loc[keys.ne("") & ~keys.duplicated(keep=False)]
    ocids = pd.Series(unique.index, index=unique.to_numpy())
    decisions["ocid"] = decisions["tender_id"].map(normalize).map(ocids)
    decisions["label"] = decisions["outcome"].map(OUTCOMES)
    decision_dates = pd.to_datetime(decisions["decision_date"], errors="coerce", utc=True)
    if "publication_date" in decisions:
        publications = pd.to_datetime(decisions["publication_date"], errors="coerce", utc=True)
        decisions["available"] = pd.concat([decision_dates, publications], axis=1).max(axis=1)
    else:
        publications = pd.Series(pd.NaT, index=decisions.index)
        decisions["available"] = decision_dates
    eligible = (
        decisions["ocid"].notna()
        & decisions["label"].notna()
        & decision_dates.notna()
        & decisions["evidence_url"].str.startswith("https://")
    )
    return decisions.loc[eligible], {
        "source_rows": len(decisions),
        "exact_unique_id_matches": int(decisions["ocid"].notna().sum()),
        "eligible_decision_rows": int(eligible.sum()),
        "eligible_with_publication_date": int((eligible & publications.notna()).sum()),
        "distinct_matched_tenders": int(decisions.loc[eligible, "ocid"].nunique()),
    }


def tender_labels(decisions: pd.DataFrame, cutoff: int) -> pd.Series:
    date = pd.Timestamp(year=cutoff, month=1, day=1, tz="UTC")
    return decisions.loc[decisions["available"].lt(date)].groupby("ocid")["label"].max().astype(int)


def preaward_features(frame: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    data = frame[[*CATEGORICAL, "log_estimated_eur", "num_lots"]].copy()
    for column in CATEGORICAL:
        data[column] = data[column].fillna("").astype(str)
    data["historical_category_value_percentile"] = group_percentile(
        frame, history, "estimated_value_eur", "category"
    )
    data["historical_buyer_value_percentile"] = group_percentile(
        frame, history, "estimated_value_eur", "procuring_entity_id"
    )
    counts = history["procuring_entity_id"].value_counts()
    data["historical_buyer_tender_count"] = np.log1p(frame["procuring_entity_id"].map(counts))
    return data


def estimators(seed: int) -> dict:
    return {
        "logistic_c01": LogisticRegression(C=0.1, max_iter=1000),
        "logistic_c1": LogisticRegression(C=1.0, max_iter=1000),
        "hgb_leaves7": HistGradientBoostingClassifier(
            max_leaf_nodes=7, l2_regularization=10, early_stopping=False, random_state=seed
        ),
        "hgb_leaves15": HistGradientBoostingClassifier(
            max_leaf_nodes=15, l2_regularization=3, early_stopping=False, random_state=seed
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=200, max_depth=7, min_samples_leaf=15, n_jobs=2, random_state=seed
        ),
    }


def fit_scores(
    tenders: pd.DataFrame,
    labels: pd.Series,
    target: pd.Index,
    cutoff: int,
    models: dict,
) -> pd.DataFrame:
    reference = tenders.loc[tenders["year"].lt(cutoff)]
    labels = labels.loc[labels.index.intersection(reference.index)]
    if labels.nunique() != 2 or len(labels) < 100:
        raise ValueError(f"Fewer than 100 labeled tenders or only one outcome before {cutoff}.")
    train = preaward_features(reference.loc[labels.index], reference)
    test = preaward_features(tenders.loc[target], reference)
    transform = ColumnTransformer(
        [
            (
                "numeric",
                make_pipeline(SimpleImputer(strategy="median"), StandardScaler()),
                list(NUMERICAL),
            ),
            (
                "categories",
                OneHotEncoder(
                    handle_unknown="infrequent_if_exist", min_frequency=20, sparse_output=False
                ),
                list(CATEGORICAL),
            ),
        ]
    )
    train_values = transform.fit_transform(train)
    test_values = transform.transform(test)
    scores = {}
    with threadpool_limits(limits=2):
        for name, model in models.items():
            model.fit(train_values, labels)
            scores[name] = model.predict_proba(test_values)[:, 1]
    return pd.DataFrame(scores, index=target)


def write_annual_outputs(tenders: pd.DataFrame, scores: pd.DataFrame, output: Path) -> dict:
    outputs = {}
    for year in (2024, 2025):
        rows = tenders.loc[tenders["year"].eq(year)]
        selected = scores.loc[rows.index]
        ranked = pd.DataFrame(
            {name: rank(selected[name], rows["estimated_value_eur"]) for name in selected}
        )
        files = {}
        for name, data in (("rankings", ranked), ("scores", selected)):
            path = output / f"{name}-{year}.csv"
            data.to_csv(path, index_label="ocid")
            files[f"{name}_sha256"] = file_sha256(path)
        outputs[str(year)] = {"count": len(rows), **files}
    return outputs


def diagnostics(labels: pd.Series, scores: pd.DataFrame) -> dict:
    metrics = {}
    for name in STRATEGIES:
        values = scores[name]
        metrics[name] = {
            "average_precision": float(average_precision_score(labels, values)),
            "roc_auc": float(roc_auc_score(labels, values)),
            "precision_top_decile": float(
                labels.loc[values.nlargest(max(1, len(values) // 10)).index].mean()
            ),
        }
    return metrics


def evaluate(
    decision_path: Path, output: Path, seed: int, validation_start: int, validation_end: int
) -> None:
    if output.exists():
        raise ValueError("Choose a new output directory.")
    tenders = pd.read_parquet(GOLD_TENDERS).set_index("ocid", verify_integrity=True)
    decisions, coverage = read_decisions(decision_path, tenders)
    labels_2024 = tender_labels(decisions, 2024)
    historic = labels_2024.loc[
        labels_2024.index.intersection(tenders.index[tenders["year"].lt(2024)])
    ]
    validation_years = list(range(validation_start, validation_end + 1))
    validation = labels_2024.loc[
        labels_2024.index.intersection(tenders.index[tenders["year"].isin(validation_years)])
    ]
    prior = tender_labels(decisions, validation_start)
    if validation.nunique() != 2:
        raise ValueError("The temporal check requires both outcomes.")
    validated = fit_scores(tenders, prior, validation.index, validation_start, estimators(seed))
    target = tenders.index[tenders["year"].isin((2024, 2025))]
    scores = fit_scores(tenders, historic, target, 2024, estimators(seed))
    summary = {
        "source_sha256": file_sha256(GOLD_TENDERS),
        "decisions_sha256": file_sha256(decision_path),
        "seed": seed,
        "coverage": coverage,
        "training": {
            "available_before_year": 2024,
            "labeled_tenders": len(historic),
            "corrective_tenders": int(historic.sum()),
        },
        "temporal_check": {
            "fit_available_before_year": validation_start,
            "validation_tender_years": validation_years,
            "validation_labels_available_before_year": 2024,
            "labeled_tenders": len(validation),
            "corrective_tenders": int(validation.sum()),
            "prevalence": float(validation.mean()),
            "metrics": diagnostics(validation, validated),
        },
        "numerical_fields": NUMERICAL,
        "categorical_fields": CATEGORICAL,
        "label_rule": "Any eligible corrective decision by cutoff, otherwise at least one eligible substantive no-correction decision. Uncontested and unresolved tenders supply no labels.",
        "scope": "Outcomes in the selected adjudicated population. Scores use compiled tender metadata without award results, bidder counts or deadlines. Later revisions of the retained metadata cannot be identified.",
    }
    output.mkdir(parents=True, exist_ok=False)
    validated.assign(corrective=validation).to_csv(
        output / "temporal-check.csv", index_label="ocid"
    )
    summary["outputs"] = write_annual_outputs(tenders, scores, output)
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Scored {len(target)} tenders using {len(historic)} historical labeled tenders.")


def background_estimators(seed: int) -> dict:
    return {
        "background_logistic": LogisticRegression(C=0.1, class_weight="balanced", max_iter=1000),
        "background_hgb": HistGradientBoostingClassifier(
            max_leaf_nodes=7,
            l2_regularization=10,
            early_stopping=False,
            class_weight="balanced",
            random_state=seed,
        ),
    }


def recorded_corrections(decisions: pd.DataFrame, cohort: pd.Index, cutoff: int) -> pd.Series:
    return tender_labels(decisions, cutoff).reindex(cohort, fill_value=0)


def background_diagnostics(outcomes: pd.Series, scores: pd.DataFrame, exposure: pd.Series) -> dict:
    metrics = {}
    for method in scores:
        values = scores[method]
        included = rank(values, exposure).le(235)
        hits = int(outcomes.loc[included].sum())
        metrics[method] = {
            "average_precision_against_recorded_corrections": float(
                average_precision_score(outcomes, values)
            ),
            "recorded_corrections_top_235": hits,
            "share_of_recorded_corrections_top_235": hits / int(outcomes.sum()),
        }
    return metrics


def evaluate_background(decision_path: Path, output: Path, seed: int) -> None:
    if output.exists():
        raise ValueError("Choose a new output directory.")
    tenders = pd.read_parquet(GOLD_TENDERS).set_index("ocid", verify_integrity=True)
    decisions, coverage = read_decisions(decision_path, tenders)
    years = tenders["year"]
    pre2020 = years.index[years.isin(BACKGROUND_YEARS[:-1])]
    validation = years.index[years.eq(BACKGROUND_YEARS[-1])]
    historical = years.index[years.isin(BACKGROUND_YEARS)]
    target = years.index[years.isin((2024, 2025))]
    training = recorded_corrections(decisions, pre2020, 2020)
    heldout = recorded_corrections(decisions, validation, 2024)
    final = recorded_corrections(decisions, historical, 2024)
    if heldout.nunique() != 2:
        raise ValueError("The 2020 temporal check requires both background and recorded cases.")
    validated = fit_scores(tenders, training, validation, 2020, background_estimators(seed))
    scores = fit_scores(tenders, final, target, 2024, background_estimators(seed))
    exposure = tenders.loc[validation, "estimated_value_eur"]
    validated["exposure_only"] = exposure.fillna(-1)
    output.mkdir(parents=True, exist_ok=False)
    validated.assign(recorded_corrective=heldout).to_csv(
        output / "temporal-check.csv", index_label="ocid"
    )
    summary = {
        "source_sha256": file_sha256(GOLD_TENDERS),
        "decisions_sha256": file_sha256(decision_path),
        "seed": seed,
        "coverage": coverage,
        "training": {
            "tender_years": BACKGROUND_YEARS,
            "orders_available_before_year": 2024,
            "tenders": len(final),
            "recorded_corrective_tenders": int(final.sum()),
        },
        "temporal_check": {
            "fit_tender_years": BACKGROUND_YEARS[:-1],
            "fit_orders_available_before_year": 2020,
            "fit_tenders": len(training),
            "fit_recorded_corrective_tenders": int(training.sum()),
            "validation_tender_year": 2020,
            "validation_orders_available_before_year": 2024,
            "validation_tenders": len(heldout),
            "validation_recorded_corrective_tenders": int(heldout.sum()),
            "validation_recorded_prevalence": float(heldout.mean()),
            "metrics": background_diagnostics(heldout, validated, exposure),
        },
        "numerical_fields": NUMERICAL,
        "categorical_fields": CATEGORICAL,
        "label_rule": "An eligible recorded corrective decision is positive. All other tenders in the covered years form background, with no claim that they had no corrective order.",
        "scope": "Retrospective retrieval of recorded archive cases. AP and top-235 hits are for recorded corrections only. Visibility, complaint filing and archive coverage affect these associations. Model scores do not estimate wrongdoing or corrective-order probabilities.",
        "outputs": write_annual_outputs(tenders, scores, output),
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Scored {len(target)} tenders using {int(final.sum())} recorded corrective cases.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--validation-start-year", type=int, default=2020)
    parser.add_argument("--validation-end-year", type=int, default=2020)
    parser.add_argument("--track", choices=("adjudicated", "background"), default="adjudicated")
    args = parser.parse_args()
    if args.track == "background":
        evaluate_background(args.decisions, args.output, args.seed)
    elif not 2016 < args.validation_start_year <= args.validation_end_year < 2024:
        parser.error("Use ordered validation years between 2017 and 2023.")
    else:
        evaluate(
            args.decisions,
            args.output,
            args.seed,
            args.validation_start_year,
            args.validation_end_year,
        )
