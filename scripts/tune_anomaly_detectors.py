"""Fit label-free detector candidates on a chronological procurement reference.

Each run writes annual ranks and historically calibrated scores for research.
The compiled snapshot cannot reconstruct which values were available in real time.
"""

from __future__ import annotations

import argparse
import json
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from compare_review_rankings import (
    CALIBRATION_ROWS,
    DEFAULT_REFERENCE_START_YEAR,
    EVALUATION_YEARS,
    buyer_supplier_repeat,
    deduplicated_score,
    feature_matrix,
    group_percentile,
    marginal_tail_score,
    observed_bidders,
    peer_priority,
    percentile,
    rank,
    short_open_tail,
)
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import KernelDensity
from threadpoolctl import threadpool_limits

from procurement_review import evaluate_tenders
from procurement_review import policy as review_policy
from thesis.anomaly.detectors import build_scorer
from thesis.anomaly.models import _impute_scale_pipe
from thesis.domain.procedures import STANDARD_OPEN
from thesis.lineage import file_sha256
from thesis.paths import CHAMPIONS, GOLD_TENDERS, SILVER_AWARDS

TRACKS = ("historical_full", "reduced", "notice_close")
ALTERNATIVES = {
    "hbos_bins20": ("hbos", {"n_bins": 20}),
    "hbos_bins100": ("hbos", {"n_bins": 100}),
    "knn_neighbors50": ("knn", {"n_neighbors": 50}),
}


def notice_close_matrix(frame: pd.DataFrame, reference: pd.DataFrame) -> pd.DataFrame:
    """Keep advertised facts and observed bid counts, with no award fields."""
    matrix = frame[["log_estimated_eur", "num_lots", "num_bidders", "days_tender_open"]]
    matrix = matrix.astype(float)
    matrix["num_bidders"] = matrix["num_bidders"].where(observed_bidders(frame))
    standard = frame["procedure_subtype"].eq(STANDARD_OPEN)
    matrix["days_tender_open"] = matrix["days_tender_open"].where(
        standard & matrix["days_tender_open"].ge(0)
    )
    matrix["historical_category_value_percentile"] = group_percentile(
        frame, reference, "estimated_value_eur", "category"
    )
    return matrix


def matrices(
    track: str, fit: pd.DataFrame, queries: pd.DataFrame, history: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if track == "notice_close":
        train = notice_close_matrix(fit, history)
        query = notice_close_matrix(queries, history)
    else:
        reduced = track == "reduced"
        train = feature_matrix(fit, history, reduced=reduced)
        query = feature_matrix(queries, history, reduced=reduced)
    if track != "historical_full":
        medians = train.median()
        return train.fillna(medians), query.fillna(medians)
    return train, query


def isolation_candidates(
    fit_values: np.ndarray, query_values: np.ndarray, seed: int
) -> tuple[dict[str, np.ndarray], dict[str, dict]]:
    """Vary the subsamples used to grow the trees while keeping the budget fixed."""
    results = {}
    settings = {}
    for requested_samples, features in product((256, 512, 1024), (1.0, 0.7)):
        name = (
            "iso_default"
            if (requested_samples, features) == (256, 1.0)
            else f"iso_samples{requested_samples}_features{int(features * 100)}"
        )
        parameters = {
            "n_estimators": 100,
            "max_samples": min(requested_samples, len(fit_values)),
            "max_features": features,
            "random_state": seed,
        }
        estimator = IsolationForest(n_jobs=2, **parameters).fit(fit_values)
        results[name] = -estimator.score_samples(query_values)
        settings[name] = {"family": "iso", "parameters": parameters}
    return results, settings


def ecod_score(fit_values: np.ndarray, query_values: np.ndarray) -> np.ndarray:
    """Apply ECOD's Algorithm 1 with fitted ECDFs and one-count smoothing for unseen tails."""
    left = np.empty_like(query_values)
    right = np.empty_like(query_values)
    left_skew = np.mean((fit_values - fit_values.mean(axis=0)) ** 3, axis=0) < 0
    for j in range(fit_values.shape[1]):
        observed = np.sort(fit_values[:, j])
        queries = query_values[:, j]
        left_counts = np.searchsorted(observed, queries, side="right")
        right_counts = len(observed) - np.searchsorted(observed, queries, side="left")
        left[:, j] = -np.log((left_counts + 1) / (len(observed) + 1))
        right[:, j] = -np.log((right_counts + 1) / (len(observed) + 1))
    automatic = np.where(left_skew, left, right)
    return np.maximum.reduce([left.sum(axis=1), right.sum(axis=1), automatic.sum(axis=1)])


def detector_scores(
    history: pd.DataFrame,
    fit: pd.DataFrame,
    calibration: pd.DataFrame,
    evaluation: pd.DataFrame,
    champions: dict,
    seed: int,
) -> tuple[dict[str, pd.Series], dict[str, pd.Series], dict[str, dict]]:
    queries = pd.concat([evaluation, calibration])
    families = champions["ensemble_families"]
    raw = {}
    calibrated = {}
    configurations = {}
    for track in TRACKS:
        train, query = matrices(track, fit, queries, history)
        print(f"Fitting {track} detectors for seed {seed}.", flush=True)
        with threadpool_limits(limits=2):
            preprocess = _impute_scale_pipe()
            fit_values = preprocess.fit_transform(train)
            query_values = preprocess.transform(query)
            model_values, settings = isolation_candidates(fit_values, query_values, seed)
            kde = KernelDensity(bandwidth="scott", kernel="gaussian", rtol=1e-6)
            kde.fit(fit_values)
            model_values["kde_scott"] = -kde.score_samples(query_values)
            settings["kde_scott"] = {
                "family": "kde",
                "parameters": {"bandwidth": "scott", "kernel": "gaussian", "rtol": 1e-6},
                "source": "https://scikit-learn.org/stable/modules/generated/sklearn.neighbors.KernelDensity.html",
            }
            model_values["ecod_fixed"] = ecod_score(fit_values, query_values)
            settings["ecod_fixed"] = {
                "family": "ecod",
                "parameters": {"training_ecdf_only": True, "additive_tail_count": 1},
                "source": "https://arxiv.org/abs/2201.00382",
            }
            values = {
                name: pd.Series(array, index=query.index) for name, array in model_values.items()
            }
            specs = {
                family: (family, dict(champions["unsupervised"][family]["params"]))
                for family in families
            }
            specs.update(ALTERNATIVES)
            for name, (family, config) in specs.items():
                params = dict(config)
                if family in {"iso", "knn", "ocsvm"}:
                    params["random_state"] = seed
                model = build_scorer(family, params)
                values[name] = model.fit(train).score(query)
                settings[name] = {"family": family, "parameters": params}

        for name, scores in values.items():
            if not np.isfinite(scores.to_numpy()).all():
                raise ValueError(f"Non-finite scores for {track}/{name}.")
            key = f"{track}_{name}"
            raw[key] = scores.loc[evaluation.index]
            calibrated[key] = percentile(raw[key], scores.loc[calibration.index])
            configurations[key] = {"feature_track": track, **settings[name]}

        key = f"{track}_ensemble"
        calibrated[key] = pd.concat(
            [calibrated[f"{track}_{family}"] for family in families], axis=1
        ).mean(axis=1)
        raw[key] = calibrated[key]
        configurations[key] = {
            "feature_track": track,
            "family": "equal_weight_ensemble",
            "components": [f"{track}_{family}" for family in families],
        }
    return raw, calibrated, configurations


def verify_reference(rankings: pd.DataFrame, source: Path, year: int, expected: dict) -> dict:
    manifest = json.loads((source / "summary.json").read_text())
    for key, value in expected.items():
        if manifest.get(key) != value:
            raise ValueError(f"{source} does not match this run's {key}.")
    path = source / f"rankings-{year}.csv"
    original = pd.read_csv(path, index_col="ocid")
    if set(rankings.index) != set(original.index) or not original.index.is_unique:
        raise ValueError(f"Reference and refitted rankings have different OCIDs for {year}.")
    columns = [f"{track}_{name}" for track in TRACKS[:2] for name in ("iso_default", "ensemble")]
    for column in columns:
        reproduced = rankings[column].eq(original[column].reindex(rankings.index))
        if not reproduced.all():
            raise ValueError(
                f"{column} did not reproduce {int((~reproduced).sum())} ranks in {year}."
            )
    return {"sha256": file_sha256(path), "reproduced_columns": columns}


def tune(
    output: Path,
    seeds: list[int],
    fit_rows: int,
    reference_start: int,
    years: tuple[int, ...],
    reference_results: Path | None,
) -> None:
    if output.exists():
        raise ValueError("Choose a new output directory.")
    published = pd.read_parquet(GOLD_TENDERS).set_index("ocid", verify_integrity=True)
    awards = pd.read_parquet(SILVER_AWARDS)
    champions = json.loads(CHAMPIONS.read_text())
    cutoff = pd.Timestamp(year=years[0], month=1, day=1, tz="UTC")
    reference_years = list(range(reference_start, cutoff.year))
    reference_year = published["year"].isin(reference_years)
    latest_award = pd.to_datetime(published["last_award_date"], utc=True)
    end = pd.to_datetime(published["end_date"], utc=True)
    dates_ok = (end.isna() | end.lt(cutoff)) & (
        published["was_awarded"].eq(0) | latest_award.lt(cutoff)
    )
    history = published.loc[reference_year & dates_ok]
    evaluation = published.loc[published["year"].isin(years)]
    if len(history) < CALIBRATION_ROWS + 256 or not set(years).issubset(evaluation["year"]):
        raise ValueError("The requested reference or evaluation years have insufficient rows.")
    screen = evaluate_tenders(evaluation.reset_index(), awards).set_axis(evaluation.index)
    peers = peer_priority(evaluation, history)
    comparison = {
        "deduplicated_rules": deduplicated_score(
            evaluation, history.groupby("category")["estimated_value_eur"].quantile(0.99)
        ),
        "peer_competition": peers.where(peers.gt(0)),
        "marginal_tails": marginal_tail_score(
            feature_matrix(evaluation, history, reduced=True),
            feature_matrix(history, history, reduced=True),
        ),
        "short_open_tail": short_open_tail(evaluation, history),
        "review_priority_points": screen["review_priority_score"],
        "published_rules": evaluation["rule_score"],
        "published_context": evaluation["context_score"],
        "published_hybrid": evaluation["ensemble_score"],
        "exposure_only": evaluation["estimated_value_eur"],
    }
    if cutoff.year == min(EVALUATION_YEARS):
        comparison["buyer_supplier_repeat"], _ = buyer_supplier_repeat(evaluation, history, awards)
    sources = {
        "source_sha256": file_sha256(GOLD_TENDERS),
        "silver_awards_sha256": file_sha256(SILVER_AWARDS),
        "champions_sha256": file_sha256(CHAMPIONS),
        "review_policy_sha256": review_policy.policy_fingerprint(),
    }
    for seed in seeds:
        calibration = history.sample(n=CALIBRATION_ROWS, random_state=seed + 1000)
        fitting_pool = history.drop(calibration.index)
        fit = fitting_pool.sample(n=min(fit_rows, len(fitting_pool)), random_state=seed)
        raw, calibrated, configurations = detector_scores(
            history, fit, calibration, evaluation, champions, seed
        )
        manifest = {
            **sources,
            "seed": seed,
            "reference_years": reference_years,
            "reference_cutoff_utc": cutoff.isoformat(),
            "reference_count": len(history),
            "fit_count": len(fit),
            "calibration_count": len(calibration),
            "candidate_settings": configurations,
            "evidence_scores": list(comparison),
            "scope": "Retrospective compiled inputs. Notice-close fields omit award features, but their point-in-time availability is not reconstructed.",
            "scores": "Detector scores are empirical percentiles against the calibration rows. Evidence and published scores use their existing scales.",
            "ranking": "Detectors use raw scores. Ensembles use calibrated means. Ties use descending estimated value then ascending OCID.",
            "outputs": {},
        }
        destination = output / f"seed-{seed}"
        destination.mkdir(parents=True, exist_ok=False)
        for year in years:
            rows = evaluation.loc[evaluation["year"].eq(year)]
            rankings = pd.DataFrame(
                {
                    name: rank(score.loc[rows.index], rows["estimated_value_eur"])
                    for name, score in {**raw, **comparison}.items()
                }
            )
            scores = pd.DataFrame({**calibrated, **comparison}).loc[rows.index]
            files = {}
            if reference_results:
                fields = (
                    "source_sha256",
                    "silver_awards_sha256",
                    "champions_sha256",
                    "seed",
                    "reference_years",
                    "fit_count",
                    "calibration_count",
                )
                files["reference"] = verify_reference(
                    rankings,
                    reference_results / f"seed-{seed}",
                    year,
                    {field: manifest[field] for field in fields},
                )
            for name, frame in (("rankings", rankings), ("scores", scores)):
                path = destination / f"{name}-{year}.csv"
                frame.to_csv(path, index_label="ocid")
                files[f"{name}_sha256"] = file_sha256(path)
            manifest["outputs"][str(year)] = {"count": len(rows), **files}
        (destination / "summary.json").write_text(json.dumps(manifest, indent=2) + "\n")
        print(f"Saved {len(configurations)} detector candidates for seed {seed}.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=[7, 19])
    parser.add_argument("--fit-rows", type=int, default=8000)
    parser.add_argument("--reference-results", type=Path)
    parser.add_argument("--reference-start-year", type=int, default=DEFAULT_REFERENCE_START_YEAR)
    parser.add_argument("--evaluation-start-year", type=int, default=min(EVALUATION_YEARS))
    parser.add_argument("--evaluation-end-year", type=int, default=max(EVALUATION_YEARS))
    args = parser.parse_args()
    if (
        not 2016
        <= args.reference_start_year
        < args.evaluation_start_year
        <= args.evaluation_end_year
    ):
        parser.error("Use ordered reference and evaluation years.")
    if args.fit_rows < 256 or len(args.seeds) != len(set(args.seeds)):
        parser.error("Use at least 256 fitting rows and distinct seeds.")
    tune(
        args.output,
        args.seeds,
        args.fit_rows,
        args.reference_start_year,
        tuple(range(args.evaluation_start_year, args.evaluation_end_year + 1)),
        args.reference_results,
    )
