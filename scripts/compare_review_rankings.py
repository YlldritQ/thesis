"""Compare review rankings on the bundled compiled OCDS snapshot.

This experiment writes to a separate directory. It does not publish scores or
derive outcome labels. Fits and reference distributions use earlier rows only,
but the compiled source cannot reconstruct what was visible on each past date.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from threadpoolctl import threadpool_limits

from procurement_review import evaluate_tenders
from procurement_review import policy as review_policy
from thesis.anomaly.detectors import build_scorer
from thesis.anomaly.rules import RULE_SCORE_NORMALISER, RULES
from thesis.domain.features import ML_FEATURES, normalise_supplier_business_id
from thesis.domain.procedures import STANDARD_OPEN
from thesis.lineage import file_sha256
from thesis.paths import CHAMPIONS, GOLD_TENDERS, SILVER_AWARDS

REFERENCE_CUTOFF = pd.Timestamp("2024-01-01", tz="UTC")
DEFAULT_REFERENCE_START_YEAR = 2022
EVALUATION_YEARS = (2024, 2025)
REVIEW_BUDGETS = (50, 100, 235)
CALIBRATION_ROWS = 3000
MIN_PEERS = 50
CASE_IDS = {
    "microsoft_licences": "ocds-uhzcmx-214-22-13725-1-1-5",
    "kek_rehabilitation": "ocds-uhzcmx-kek-19-239-5-1-1",
    "frasher_infrastructure": "ocds-uhzcmx-642-20-1765-5-2-1",
    "overlap_example": "ocds-uhzcmx-624-25-3306-5-2-1",
    "high_exposure_example": "ocds-uhzcmx-641-25-6515-5-1-1",
    "competitive_concentration_example": "ocds-uhzcmx-kek-24-1824-1-1-1",
    "mint_security": "ocds-uhzcmx-204-24-122-2-2-5",
    "studencan_roads": "ocds-uhzcmx-624-25-933-5-2-1",
    "mushtisht_roads": "ocds-uhzcmx-624-25-3736-5-2-1",
    "highway_maintenance": "ocds-uhzcmx-205-25-5527-2-1-1",
    "lugagji_roads": "ocds-uhzcmx-635-24-2732-5-2-1",
    "kishnice_road": "ocds-uhzcmx-205-24-639-5-1-1",
    "gjilan_boulevard": "ocds-uhzcmx-651-25-644-5-1-1",
}
RULE_WEIGHTS = {rule.code: rule.weight for rule in RULES if rule.score_enabled}
QUALITY_FLAGS = [rule.code for rule in RULES if rule.signal_type == "data_quality"]
RANK_FEATURES = {
    "value_rank_within_entity": "procuring_entity_id",
    "value_rank_within_category": "category",
    "value_rank_within_method": "method",
}
REDUCED_FEATURES = [
    "log_estimated_eur",
    "num_lots",
    "num_bidders",
    "days_tender_open",
    "awarded_value_ratio",
]


def percentile(values: pd.Series, reference: pd.Series) -> pd.Series:
    """Midrank empirical percentile against a fixed finite reference."""
    observed = np.sort(reference.dropna().to_numpy(dtype=float))
    result = pd.Series(np.nan, index=values.index, dtype=float)
    if len(observed):
        queries = values.dropna()
        lo = np.searchsorted(observed, queries, side="left")
        hi = np.searchsorted(observed, queries, side="right")
        result.loc[queries.index] = (lo + hi) / (2 * len(observed))
    return result


def group_percentile(
    frame: pd.DataFrame, reference: pd.DataFrame, field: str, group: str
) -> pd.Series:
    result = pd.Series(np.nan, index=frame.index, dtype=float)
    history = {key: rows[field] for key, rows in reference.groupby(group)}
    for key, rows in frame.groupby(group):
        past = history.get(key)
        if past is not None:
            result.loc[rows.index] = percentile(rows[field], past)
    return result


def feature_matrix(frame: pd.DataFrame, reference: pd.DataFrame, *, reduced: bool) -> pd.DataFrame:
    """Rebuild historical features, or isolate a compact set of observed facts."""
    if reduced:
        matrix = frame[REDUCED_FEATURES].astype(float).copy()
        ratio = matrix["awarded_value_ratio"]
        days = matrix["days_tender_open"]
        matrix["awarded_value_ratio"] = ratio.where(ratio.between(0.01, 4.0))
        matrix["days_tender_open"] = days.where(days.ge(0))
        return matrix
    matrix = frame[ML_FEATURES].astype(float).copy()
    for field, group in RANK_FEATURES.items():
        matrix[field] = group_percentile(frame, reference, "estimated_value_eur", group)
    matrix["entity_tender_count"] = frame["procuring_entity_id"].map(
        reference["procuring_entity_id"].value_counts()
    )
    return matrix


def observed_bidders(frame: pd.DataFrame) -> pd.Series:
    return frame["bidder_data_observed"].fillna(False) & frame["num_bidders"].notna()


def competitive_concentration(frame: pd.DataFrame) -> pd.Series:
    return (
        frame["WINNER_TAKES_ALL_LARGE"].astype(bool)
        & observed_bidders(frame)
        & frame["num_bidders"].ge(2).fillna(False)
    )


def deduplicated_score(
    frame: pd.DataFrame, high_value_cutoffs: pd.Series | None = None
) -> pd.Series:
    """Give concentration weight only where at least two bidders are observed."""
    single = observed_bidders(frame) & frame["num_bidders"].eq(1).fillna(False)
    open_procedure = frame["procedure_subtype"].eq(STANDARD_OPEN)
    high_value = frame["HIGH_VALUE_SINGLE"] & single
    if high_value_cutoffs is not None:
        cutoff = frame["category"].map(high_value_cutoffs)
        high_value = frame["estimated_value_eur"].ge(cutoff) & single
    raw = (
        (single & open_procedure) * RULE_WEIGHTS["SINGLE_BIDDER_OPEN"]
        + (single & ~open_procedure) * RULE_WEIGHTS["SINGLE_BIDDER"]
        + high_value * RULE_WEIGHTS["HIGH_VALUE_SINGLE"]
        + competitive_concentration(frame) * RULE_WEIGHTS["WINNER_TAKES_ALL_LARGE"]
    )
    return (raw / RULE_SCORE_NORMALISER).clip(upper=1.0)


def peer_rate(frame: pd.DataFrame, reference: pd.DataFrame, event: str) -> pd.Series:
    """Laplace-smoothed event frequency with procedure-only fallback."""
    result = pd.Series(np.nan, index=frame.index, dtype=float)
    for groups in [("category", "procedure_subtype"), ("procedure_subtype",)]:
        summary = reference.groupby(list(groups))[event].agg(["sum", "count"])
        rates = ((summary["sum"] + 1) / (summary["count"] + 2)).where(
            summary["count"].ge(MIN_PEERS)
        )
        key = (
            frame[groups[0]] if len(groups) == 1 else pd.MultiIndex.from_frame(frame[list(groups)])
        )
        result = result.fillna(pd.Series(rates.reindex(key).to_numpy(), index=frame.index))
    return result


def peer_priority(frame: pd.DataFrame, reference: pd.DataFrame) -> pd.Series:
    """Rank documented competition signals using peer frequency and exposure."""
    eligible = reference["was_awarded"].eq(1) & observed_bidders(reference)
    eligible &= reference["num_bidders"].ge(1).fillna(False)
    past = reference.loc[eligible].copy()
    past["single_event"] = past["num_bidders"].eq(1).astype(int)
    past["concentration_event"] = competitive_concentration(past).astype(int)
    multi_lot = (
        past["num_bidders"].ge(2)
        & past["num_lots"].gt(1)
        & past["n_awards"].gt(1)
        & past["estimated_value_eur"].ge(100_000)
        & past["winner_top_share"].notna()
    )
    single_rate = peer_rate(frame, past, "single_event")
    concentration_rate = peer_rate(frame, past.loc[multi_lot], "concentration_event")
    single = (
        frame["was_awarded"].eq(1)
        & observed_bidders(frame)
        & frame["num_bidders"].eq(1).fillna(False)
    )
    concentration = competitive_concentration(frame)
    # A reported signal survives sparse peer data, without a rarity bonus.
    evidence = (1 - single_rate.fillna(1)).mul(0.5).add(0.5).where(single, 0.0)
    evidence += (1 - concentration_rate.fillna(1)).mul(0.5).add(0.5).where(concentration, 0.0)
    exposure = group_percentile(frame, reference, "estimated_value_eur", "category")
    return evidence * (0.5 + 0.5 * exposure.fillna(0))


def marginal_tail_score(frame: pd.DataFrame, reference: pd.DataFrame) -> pd.Series:
    """Two-sided empirical tail baseline with inclusive ties and smoothing."""
    contributions = []
    for field in frame:
        observed = np.sort(reference[field].dropna().to_numpy(dtype=float))
        if len(observed) < MIN_PEERS:
            continue
        queries = frame[field].dropna()
        lo = np.searchsorted(observed, queries, side="right")
        hi = len(observed) - np.searchsorted(observed, queries, side="left")
        tail = (np.minimum(lo, hi) + 1) / (len(observed) + 1)
        contributions.append(pd.Series(-np.log(tail), index=queries.index))
    if not contributions:
        raise ValueError("No feature has sufficient historical observations")
    # Missing fields provide zero tail evidence, while the denominator remains fixed.
    return pd.concat(contributions, axis=1).reindex(frame.index).fillna(0).mean(axis=1)


def short_open_tail(frame: pd.DataFrame, reference: pd.DataFrame) -> pd.Series:
    def eligible(rows: pd.DataFrame) -> pd.Series:
        return rows["procedure_subtype"].eq(STANDARD_OPEN) & rows["days_tender_open"].ge(0)

    days = "days_tender_open"
    past = reference.loc[eligible(reference)]
    supported = past.groupby("category")[days].transform("size").ge(MIN_PEERS)
    duration = group_percentile(frame.loc[eligible(frame)], past.loc[supported], days, "category")
    return (1 - duration.where(duration.le(0.05))).reindex(frame.index)


def buyer_supplier_repeat(
    frame: pd.DataFrame, reference: pd.DataFrame, awards: pd.DataFrame
) -> tuple[pd.Series, dict]:
    """Estimate historical buyer–supplier specificity among fully identified awards."""
    awards = awards.copy()
    awards["supplier"] = awards["supplier_business_id"].map(normalise_supplier_business_id)
    awards["dated_before_cutoff"] = awards["award_date"].lt(REFERENCE_CUTOFF)
    tender_suppliers = awards.groupby("ocid").agg(
        supplier=("supplier", "first"),
        suppliers=("supplier", "nunique"),
        known=("supplier", "count"),
        total=("supplier", "size"),
        historical=("dated_before_cutoff", "all"),
    )
    complete = tender_suppliers["known"].eq(tender_suppliers["total"])
    single = tender_suppliers.loc[complete & tender_suppliers["suppliers"].eq(1)]
    buyer, category, supplier = "procuring_entity_id", "category", "supplier"
    past = reference[[buyer, category]].join(single.loc[single["historical"], [supplier]])
    past = past.dropna(subset=[buyer, category, supplier])
    past = past.loc[past[buyer].ne("")]
    observed = frame[[buyer, category]].join(single[[supplier]])
    observed = observed.dropna(subset=[buyer, category, supplier])
    observed = observed.loc[observed[buyer].ne("")]
    buyer_count = past.groupby([buyer, category]).size()
    pair_count = past.groupby([buyer, category, supplier]).size()
    supplier_count = past.groupby([category, supplier]).size()
    category_count = past.groupby(category).size()
    # Blend the buyer's observed share with 20 category-level prior observations.
    query = observed.join(buyer_count.rename("buyer_n"), on=[buyer, category])
    query = query.join(pair_count.rename("pair_n"), on=[buyer, category, supplier])
    query = query.join(supplier_count.rename("supplier_n"), on=[category, supplier])
    query = query.join(category_count.rename("category_n"), on=category)
    prior = query["supplier_n"] / query["category_n"]
    excess_share = (query["pair_n"] - query["buyer_n"] * prior) / (query["buyer_n"] + 20)
    eligible = query["buyer_n"].ge(30) & query["pair_n"].ge(3) & excess_share.gt(0)
    return excess_share.where(eligible).reindex(frame.index), {
        "historical_tenders_with_one_fully_identified_supplier": len(past),
        "later_tenders_with_one_fully_identified_supplier": len(observed),
    }


def stress_batch(
    evaluation: pd.DataFrame, seed: int
) -> tuple[pd.DataFrame, pd.Index, dict[str, pd.Index]]:
    mask = (
        evaluation["year"].eq(2025)
        & evaluation["procedure_subtype"].eq(STANDARD_OPEN)
        & observed_bidders(evaluation)
        & evaluation["num_bidders"].ge(3).fillna(False)
        & evaluation["num_lots"].le(1)
        & evaluation["n_supplier_identities"].eq(1)
        & evaluation["was_awarded"].eq(1)
        & evaluation["days_tender_open"].ge(0)
        & evaluation["awarded_value_ratio"].between(0.01, 4.0)
    )
    eligible = evaluation.loc[mask]
    original = eligible.sample(n=min(256, len(eligible)), random_state=seed)
    if original.empty:
        raise ValueError("No tenders eligible for paired perturbations")
    variants = {}
    for name in ("one_bidder", "missing_bidders", "invalid_duration"):
        modified = original.copy()
        modified.index = pd.Index(name + ":" + original.index)
        if name == "one_bidder":
            modified.loc[:, "num_bidders"] = 1
            modified["is_single_bidder"] = 1
        elif name == "missing_bidders":
            modified.loc[:, "num_bidders"] = pd.NA
            modified["bidder_data_observed"] = False
            modified["bidder_data_missing"] = 1
        else:
            modified["days_tender_open"] = -14.0
            modified["end_before_start"] = 1
        variants[name] = modified
    batch = pd.concat([evaluation, *variants.values()])
    return batch, original.index, {name: variant.index for name, variant in variants.items()}


def rank(scores: pd.Series, exposure: pd.Series | None = None) -> pd.Series:
    ordered = scores.dropna().sort_index()
    if exposure is not None:
        tie_order = exposure.loc[ordered.index].sort_values(ascending=False, kind="stable")
        ordered = ordered.loc[tie_order.index]
    ordered = ordered.sort_values(ascending=False, kind="stable")
    return pd.Series(np.arange(1, len(ordered) + 1), index=ordered.index).reindex(scores.index)


def describe_queue(frame: pd.DataFrame) -> dict:
    known = observed_bidders(frame)
    return {
        "count": len(frame),
        "one_bidder": int((known & frame["num_bidders"].eq(1).fillna(False)).sum()),
        "competitive_concentration": int(competitive_concentration(frame).sum()),
        "missing_bidders": int((~known).sum()),
        "no_recorded_award": int(frame["was_awarded"].eq(0).sum()),
        "quality_diagnostic": int(frame[QUALITY_FLAGS].any(axis=1).sum()),
        "open_under_seven_days": int(frame["ULTRA_SHORT_OPEN"].sum()),
        "estimate_at_least_one_million": int(frame["estimated_value_eur"].ge(1e6).sum()),
        "median_estimate_eur": float(frame["estimated_value_eur"].median()) if len(frame) else None,
        "published_rule_threshold": int(frame["rule_score"].ge(0.5).sum()),
    }


def paired_results(
    scores: pd.Series, original: pd.Index, variants: dict[str, pd.Index], reference: pd.Index
) -> dict:
    base_score = scores.loc[original].to_numpy()
    baseline = percentile(scores.loc[original], scores.loc[reference]).to_numpy()
    top_cutoff = scores.loc[reference].quantile(0.95)
    result = {}
    for name, indices in variants.items():
        changed = scores.loc[indices]
        difference = percentile(changed, scores.loc[reference]).to_numpy() - baseline
        result[name] = {
            "score_rose_fraction": float(np.mean(changed.to_numpy() - base_score > 1e-10)),
            "median_percentile_point_change": float(np.median(difference) * 100),
            # Strict inequality keeps a mass of equal scores from being called a top-5% set.
            "crossed_above_95th_percentile": int(
                np.sum((base_score <= top_cutoff) & (changed.to_numpy() > top_cutoff))
            ),
        }
    return result


def compare(output: Path, seed: int, fit_rows: int, reference_start_year: int) -> None:
    output.mkdir(parents=True, exist_ok=False)
    published = pd.read_parquet(GOLD_TENDERS).set_index("ocid", verify_integrity=True)
    reference_years = tuple(range(reference_start_year, REFERENCE_CUTOFF.year))
    reference_year = published["year"].isin(reference_years)
    latest_award = pd.to_datetime(published["last_award_date"], utc=True)
    end = pd.to_datetime(published["end_date"], utc=True)
    dates_ok = (end.isna() | end.lt(REFERENCE_CUTOFF)) & (
        published["was_awarded"].eq(0) | latest_award.lt(REFERENCE_CUTOFF)
    )
    history = published.loc[reference_year & dates_ok]
    calibration = history.sample(n=CALIBRATION_ROWS, random_state=seed + 1000)
    fitting_pool = history.drop(calibration.index)
    fit = fitting_pool.sample(n=min(fit_rows, len(fitting_pool)), random_state=seed)
    evaluation = published.loc[published["year"].isin(EVALUATION_YEARS)]
    holdout = evaluation.index[evaluation["year"].eq(2025)]
    batch, original, variants = stress_batch(evaluation, seed)
    batch = pd.concat([batch, calibration])
    champions = json.loads(CHAMPIONS.read_text())
    thresholds = history.groupby("category")["estimated_value_eur"].quantile(0.99)
    scores = {
        "deduplicated_rules": deduplicated_score(batch, thresholds),
        "peer_competition": peer_priority(batch, history),
        "marginal_tails": marginal_tail_score(
            feature_matrix(batch, history, reduced=True),
            feature_matrix(history, history, reduced=True),
        ),
    }
    for reduced in (False, True):
        feature_set = "reduced" if reduced else "historical_full"
        train = feature_matrix(fit, history, reduced=reduced)
        queries = feature_matrix(batch, history, reduced=reduced)
        if reduced:
            # Freeze medians on the fitting rows. No missingness indicator enters this track.
            medians = train.median()
            train, queries = train.fillna(medians), queries.fillna(medians)
        iso_defaults = IsolationForest().get_params()
        default_iso = build_scorer(
            "iso",
            {
                "contamination": iso_defaults["contamination"],
                "n_estimators": iso_defaults["n_estimators"],
                "random_state": seed,
            },
        )
        with threadpool_limits(limits=2):
            default_iso.fit(train)
            scores[f"{feature_set}_iso_default"] = default_iso.score(queries)
        family_scores = {}
        for family, config in champions["unsupervised"].items():
            print(f"Fitting {family} on {feature_set}", flush=True)
            params = dict(config["params"])
            if family in {"ee", "iso", "knn", "ocsvm", "gmm", "pca"}:
                params["random_state"] = seed
            model = build_scorer(family, params)
            with threadpool_limits(limits=2):
                model.fit(train)
                values = model.score(queries)
            if not np.isfinite(values.to_numpy()).all():
                raise ValueError(f"Non-finite scores from {family} on {feature_set}")
            scores[f"{feature_set}_{family}"] = values
            family_scores[family] = percentile(values, values.loc[calibration.index])
        scores[f"{feature_set}_ensemble"] = pd.concat(
            [family_scores[family] for family in champions["ensemble_families"]], axis=1
        ).mean(axis=1)
    peer = scores["peer_competition"]
    scores["peer_plus_reduced_ensemble"] = (0.75 * peer + 0.25 * scores["reduced_ensemble"]).where(
        peer.gt(0), 0.0
    )
    evaluations = {name: score.loc[evaluation.index] for name, score in scores.items()}
    for name in ("peer_competition", "peer_plus_reduced_ensemble"):
        evaluations[name] = evaluations[name].where(peer.gt(0))
    awards = pd.read_parquet(SILVER_AWARDS)
    recurrence, recurrence_coverage = buyer_supplier_repeat(evaluation, history, awards)
    screen = evaluate_tenders(evaluation.reset_index(), awards).set_axis(evaluation.index)
    evaluations.update(
        short_open_tail=short_open_tail(evaluation, history),
        buyer_supplier_repeat=recurrence,
        review_priority_points=screen["review_priority_score"],
        published_rules=evaluation["rule_score"],
        published_hybrid=evaluation["ensemble_score"],
        published_context=evaluation["context_score"],
        published_rule_context=(evaluation["rule_score"] + evaluation["context_score"]) / 2,
        published_detector_mean=evaluation[
            [f"ensemble_rank_{family}" for family in champions["ensemble_families"]]
        ].mean(axis=1),
        published_hgb_proxy=evaluation["hgb_score"],
        published_gate=evaluation["rule_score"].where(evaluation["rule_score"].ge(0.5)),
        exposure_only=evaluation["estimated_value_eur"],
    )
    report = {
        "source_sha256": file_sha256(GOLD_TENDERS),
        "champions_sha256": file_sha256(CHAMPIONS),
        "silver_awards_sha256": file_sha256(SILVER_AWARDS),
        "review_policy_sha256": review_policy.policy_fingerprint(),
        "seed": seed,
        "reference_years": reference_years,
        "reference_cutoff_utc": REFERENCE_CUTOFF.isoformat(),
        "reference_count": len(history),
        "known_late_or_undated_outcomes_excluded": int((reference_year & ~dates_ok).sum()),
        "fit_count": len(fit),
        "calibration_count": len(calibration),
        "tie_break": "descending estimated value, then OCID",
        "budgets": REVIEW_BUDGETS,
        "counts": {},
        "eligible_by_year": {},
        "queue_comparison": {},
        "recurrence_coverage": recurrence_coverage,
        "stress_count": len(original),
        "paired_stress": {
            name: paired_results(score, original, variants, holdout)
            for name, score in scores.items()
        },
        "snapshot_gate": describe_queue(published.loc[published["rule_score"].ge(0.5)]),
        "snapshot_gate_deduplicated": describe_queue(
            published.loc[deduplicated_score(published).ge(0.5)]
        ),
        "cases": {},
    }
    for year in EVALUATION_YEARS:
        rows = evaluation.loc[evaluation["year"].eq(year)]
        rankings = pd.DataFrame(
            {
                name: rank(score.loc[rows.index], rows["estimated_value_eur"])
                for name, score in evaluations.items()
            }
        )
        rankings["published_rules_ocid_ties"] = rank(rows["rule_score"])
        rankings["deduplicated_rules_ocid_ties"] = rank(
            evaluations["deduplicated_rules"].loc[rows.index]
        )
        report["counts"][str(year)] = len(rows)
        report["queue_comparison"][str(year)] = {
            name: {
                str(k): {
                    **describe_queue(rows.loc[positions.le(k)]),
                    "overlap_with_published_rules": int(
                        (positions.le(k) & rankings["published_rules"].le(k)).sum()
                    ),
                }
                for k in REVIEW_BUDGETS
            }
            for name, positions in rankings.items()
        }
        report["eligible_by_year"][str(year)] = {
            name: int(positions.notna().sum()) for name, positions in rankings.items()
        }
        for case, ocid in CASE_IDS.items():
            if ocid in rankings.index:
                report["cases"].setdefault(case, {})["ranks"] = {
                    name: None if pd.isna(value) else int(value)
                    for name, value in rankings.loc[ocid].items()
                }
        rankings.to_csv(output / f"rankings-{year}.csv", index_label="ocid")
    snapshot_dedup = deduplicated_score(published)
    for case, ocid in CASE_IDS.items():
        row = published.loc[ocid]
        report["cases"].setdefault(case, {}).update(
            {
                "ocid": ocid,
                "published_rule_score": float(row["rule_score"]),
                "published_ensemble_score": float(row["ensemble_score"]),
                "deduplicated_snapshot_score": float(snapshot_dedup.loc[ocid]),
                "agreement_count": int(row["model_agreement_count"]),
            }
        )
        if ocid in evaluation.index:
            report["cases"][case]["peer_competition_score"] = float(peer.loc[ocid])
    (output / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, required=True, help="New directory for experiment outputs"
    )
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--fit-rows", type=int, default=8000)
    parser.add_argument("--reference-start-year", type=int, default=DEFAULT_REFERENCE_START_YEAR)
    args = parser.parse_args()
    if args.fit_rows < 200:
        parser.error("--fit-rows must be at least 200")
    if args.reference_start_year >= REFERENCE_CUTOFF.year:
        parser.error("--reference-start-year must precede the 2024 cutoff")
    compare(args.output, args.seed, args.fit_rows, args.reference_start_year)
