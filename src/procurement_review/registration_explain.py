"""Explanations of the promoted registered-review ranker (v2, ``history_d8_s5``).

Contributions are TreeSHAP values of the five frozen CatBoost fits, averaged.
They add up, with the base value, to the mean log-odds of the five fits. The
published score is the mean of the five probabilities, so contributions
explain the ordering closely but are not an exact decomposition of the score.
A contribution describes what moved this model's ranking; it is not a cause
of a complaint and not evidence about the tender.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from procurement_review.registration_history import (
    CATEGORICAL,
    CLOSING_FEATURES,
    HISTORY_FEATURES,
    NUMERIC_FEATURES,
    TEXT_SCORE,
    HistoryRanker,
)
from thesis.lineage import file_sha256

BASE_COLUMN = "base_value"
MODEL_COLUMNS = NUMERIC_FEATURES + CATEGORICAL

# group key -> Albanian label shown in the demo and documentation
GROUP_LABELS_SQ = {
    "tender": "Tenderi: vlera, procedura dhe afati",
    "buyer": "Autoriteti kontraktues dhe historiku i tij",
    "category": "Historiku i kategorisë dhe i procedurës",
    "competition": "Numri i ofertuesve",
    "bidder_complaints": "Ankesat e mëparshme të ofertuesve",
    "bidder_experience": "Përvoja e ofertuesve",
    "bidder_markets": "Tregjet ku veprojnë ofertuesit",
    "similar": "Tenderë të ngjashëm të mëparshëm",
    "title": "Fjalët e titullit",
}

# feature -> (group, display key, Albanian label). Features that share a
# display key are summed before they are shown (the two month components).
_FEATURES = {
    "log_estimated_eur": ("tender", "Vlera e parashikuar"),
    "num_lots": ("tender", "Numri i loteve"),
    "title_words": ("tender", "Numri i fjalëve në titull"),
    "title_chars": ("tender", "Gjatësia e titullit"),
    "retender": ("tender", "Titulli tregon rishpallje"),
    "month_sin": ("tender", "Muaji i publikimit"),
    "month_cos": ("tender", "Muaji i publikimit"),
    "log_open_days": ("tender", "Ditët e hapura për oferta (më së shumti 45)"),
    "open_days_missing": ("tender", "Afati i ofertimit mungon"),
    "category": ("tender", "Kategoria (mallra, shërbime, punë)"),
    "procedure_subtype": ("tender", "Lloji i procedurës"),
    "award_criteria": ("tender", "Kriteri i dhënies së kontratës"),
    "category_value_percentile": (
        "tender",
        "Vlera krahasuar me tenderët e mëparshëm të kategorisë",
    ),
    "buyer": ("buyer", "Autoriteti kontraktues"),
    "buyer_log_count": ("buyer", "Numri i tenderëve të mëparshëm të autoritetit"),
    "buyer_log_mean_value": ("buyer", "Vlera mesatare e tenderëve të mëparshëm të autoritetit"),
    "buyer_value_percentile": ("buyer", "Vlera krahasuar me tenderët e mëparshëm të autoritetit"),
    "buyer_review_rate": ("buyer", "Shkalla e ankesave te tenderët e mëparshëm të autoritetit"),
    "buyer_log_review_count": ("buyer", "Numri i ankesave të mëparshme te autoriteti"),
    "buyer_historical_single_share": ("buyer", "Pjesa e tenderëve me një ofertues te autoriteti"),
    "buyer_bidders_percentile": ("buyer", "Numri i ofertuesve krahasuar me tenderët e autoritetit"),
    "category_review_rate": ("category", "Shkalla e ankesave në kategori në vitet e mëparshme"),
    "procedure_review_rate": ("category", "Shkalla e ankesave për llojin e procedurës"),
    "category_historical_single_share": (
        "category",
        "Pjesa e tenderëve me një ofertues në kategori",
    ),
    "category_bidders_percentile": ("category", "Numri i ofertuesve krahasuar me kategorinë"),
    "log_bidders": ("competition", "Numri i ofertave"),
    "bidders_missing": ("competition", "Numri i ofertave mungon"),
    "bd_operators": ("competition", "Numri i operatorëve ofertues"),
    "bd_consortium_bids": ("competition", "Oferta nga grupe operatorësh"),
    "bd_cases_max": ("bidder_complaints", "Ankesat e ofertuesit me më shumë ankesa (3 vjet)"),
    "bd_cases_sum": ("bidder_complaints", "Ankesat e të gjithë ofertuesve (3 vjet)"),
    "bd_cases_365_sum": ("bidder_complaints", "Ankesat e ofertuesve në 12 muajt e fundit"),
    "bd_cases_all_max": (
        "bidder_complaints",
        "Ankesat e ofertuesit me më shumë ankesa (gjithë periudha)",
    ),
    "bd_complainers": ("bidder_complaints", "Ofertues që kanë paraqitur ankesë më parë"),
    "bd_rate_max": ("bidder_complaints", "Shkalla më e lartë e ankesave për pjesëmarrje"),
    "bd_rate_mean": ("bidder_complaints", "Shkalla mesatare e ankesave për pjesëmarrje"),
    "bd_cases_buyer_sum": (
        "bidder_complaints",
        "Ankesat e ofertuesve për tenderë të këtij autoriteti",
    ),
    "bd_cases_second": (
        "bidder_complaints",
        "Ankesat e ofertuesit të dytë sipas numrit të ankesave",
    ),
    "b2_cases_90_sum": ("bidder_complaints", "Ankesat e ofertuesve në 90 ditët e fundit"),
    "b2_cases_category_sum": (
        "bidder_complaints",
        "Ankesat e ofertuesve në të njëjtën kategori (3 vjet)",
    ),
    "b2_cases_category_max": (
        "bidder_complaints",
        "Ankesat në të njëjtën kategori të një ofertuesi (3 vjet)",
    ),
    "b2_days_since_complaint_min": (
        "bidder_complaints",
        "Ditët nga ankesa e fundit e një ofertuesi",
    ),
    "bd_part_max": ("bidder_experience", "Pjesëmarrjet e ofertuesit më aktiv (3 vjet)"),
    "bd_part_mean": ("bidder_experience", "Pjesëmarrjet mesatare të ofertuesve (3 vjet)"),
    "bd_part_min": ("bidder_experience", "Pjesëmarrjet e ofertuesit më pak aktiv (3 vjet)"),
    "bd_newcomers": ("bidder_experience", "Ofertues pa pjesëmarrje të mëparshme"),
    "bd_buyer_known": ("bidder_experience", "Ofertues që kanë ofertuar më parë te ky autoritet"),
    "bd_incumbents": ("bidder_experience", "Ofertues që kanë fituar më parë te ky autoritet"),
    "bd_wins_max": ("bidder_experience", "Fitoret e ofertuesit me më shumë fitore (3 vjet)"),
    "bd_win_rate_max": ("bidder_experience", "Shkalla më e lartë e fitoreve ndër ofertuesit"),
    "b2_market_rate_max": (
        "bidder_markets",
        "Pjesa më e lartë e tenderëve me ankesë ku kanë marrë pjesë ofertuesit",
    ),
    "b2_market_rate_mean": (
        "bidder_markets",
        "Pjesa mesatare e tenderëve me ankesë ku kanë marrë pjesë ofertuesit",
    ),
    "b2_market_rate_min": (
        "bidder_markets",
        "Pjesa më e ulët e tenderëve me ankesë ku kanë marrë pjesë ofertuesit",
    ),
    "sim_top1": ("similar", "Ngjashmëria me tenderin më të ngjashëm të mëparshëm"),
    "sim_mean": ("similar", "Ngjashmëria mesatare me tenderët e ngjashëm"),
    "sim_rate": ("similar", "Shkalla e ankesave te tenderët e ngjashëm"),
    "sim_reviewed": ("similar", "Tenderë shumë të ngjashëm që kishin ankesë"),
    "sim_label_neighbours": ("similar", "Tenderë shumë të ngjashëm me përfundim të njohur"),
    "sim_same_buyer_share": ("similar", "Pjesa e tenderëve të ngjashëm nga i njëjti autoritet"),
    "sim_value_gap": ("similar", "Dallimi i vlerës nga tenderët e ngjashëm"),
    "sim_bidders_ratio": ("similar", "Numri i ofertave krahasuar me tenderët e ngjashëm"),
    TEXT_SCORE: ("title", "Fjalët e titullit (vlerësuar nga modeli i tekstit)"),
}
if set(_FEATURES) != set(MODEL_COLUMNS):  # pragma: no cover - guards a silent feature drift
    raise RuntimeError("Every model feature needs exactly one explanation label")

FEATURE_GROUP = {name: group for name, (group, _) in _FEATURES.items()}
FEATURE_LABEL_SQ = {name: label for name, (_, label) in _FEATURES.items()}


def contributions(model: HistoryRanker, features: pd.DataFrame) -> pd.DataFrame:
    """Mean TreeSHAP contribution of every feature, plus the base value, per tender."""
    from catboost import Pool

    if not features.index.is_unique:
        raise ValueError("Explanations require unique OCIDs")
    values = features[CLOSING_FEATURES + HISTORY_FEATURES + CATEGORICAL].copy()
    values[TEXT_SCORE] = model.text_model.decision_function(features["text"])
    values = values[MODEL_COLUMNS]
    pool = Pool(values, cat_features=CATEGORICAL)
    shap = np.mean(
        [fit.get_feature_importance(pool, type="ShapValues") for fit in model.models], axis=0
    )
    frame = pd.DataFrame(shap[:, :-1], index=features.index, columns=MODEL_COLUMNS)
    frame[BASE_COLUMN] = shap[:, -1]
    return frame


def mean_log_odds(model: HistoryRanker, features: pd.DataFrame) -> pd.Series:
    """The quantity the contributions add up to: mean raw output of the five fits."""
    values = features[CLOSING_FEATURES + HISTORY_FEATURES + CATEGORICAL].copy()
    values[TEXT_SCORE] = model.text_model.decision_function(features["text"])
    values = values[MODEL_COLUMNS]
    raw = np.mean(
        [fit.predict(values, prediction_type="RawFormulaVal") for fit in model.models], axis=0
    )
    return pd.Series(raw, index=features.index, name="mean_log_odds")


def by_label(row: pd.Series) -> pd.Series:
    """One tender's contributions summed by display label, largest magnitude first."""
    values = row.drop(labels=[BASE_COLUMN], errors="ignore").astype(float)
    summed = values.groupby(values.index.map(FEATURE_LABEL_SQ)).sum()
    return summed.reindex(summed.abs().sort_values(ascending=False).index)


def by_group(frame: pd.DataFrame) -> pd.DataFrame:
    """Contributions summed inside the nine feature groups (columns are group keys)."""
    values = frame.drop(columns=[BASE_COLUMN], errors="ignore")
    return values.T.groupby(values.columns.map(FEATURE_GROUP)).sum().T[list(GROUP_LABELS_SQ)]


def global_importance(frame: pd.DataFrame) -> pd.DataFrame:
    """Mean absolute contribution per feature with its group and label."""
    values = frame.drop(columns=[BASE_COLUMN], errors="ignore")
    out = pd.DataFrame({"mean_abs_contribution": values.abs().mean()})
    out["group"] = out.index.map(FEATURE_GROUP)
    out["label_sq"] = out.index.map(FEATURE_LABEL_SQ)
    out["share"] = out.mean_abs_contribution / out.mean_abs_contribution.sum()
    return out.sort_values("mean_abs_contribution", ascending=False).rename_axis("feature")


def load_registration_explanations(directory: Path, scores: Path) -> tuple[dict, pd.DataFrame]:
    """Contributions bound to the published scores; nothing is returned on any mismatch."""
    manifest_path, values_path = directory / "manifest.json", directory / "contributions.parquet"
    if not manifest_path.is_file() or not values_path.is_file() or not scores.is_file():
        return {}, pd.DataFrame()
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("schema_version") != 1 or manifest.get("model") != "history_d8_s5":
        return {}, pd.DataFrame()
    if manifest.get("scores_sha256") != file_sha256(scores):
        return {}, pd.DataFrame()
    if manifest.get("outputs", {}).get("contributions.parquet") != file_sha256(values_path):
        return {}, pd.DataFrame()
    frame = pd.read_parquet(values_path)
    if "ocid" in frame:
        frame = frame.set_index("ocid", verify_integrity=True)
    if set(frame.columns) != set(MODEL_COLUMNS + [BASE_COLUMN]):
        raise ValueError("Published contributions do not match the model's features")
    return manifest, frame[MODEL_COLUMNS + [BASE_COLUMN]]


def load_group_importance(directory: Path, scores: Path) -> pd.DataFrame:
    """Published share of each feature group in the 2025 contributions, or an empty frame."""
    manifest_path, table_path = directory / "manifest.json", directory / "group-importance-2025.csv"
    if not manifest_path.is_file() or not table_path.is_file() or not scores.is_file():
        return pd.DataFrame()
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("scores_sha256") != file_sha256(scores):
        return pd.DataFrame()
    if manifest.get("outputs", {}).get("group-importance-2025.csv") != file_sha256(table_path):
        return pd.DataFrame()
    return pd.read_csv(table_path)
