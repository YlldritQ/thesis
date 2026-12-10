"""Compare calibrated model weights using the prior public-document review.

The old review is development evidence. Freeze one challenger and audit a new
sample before using the results to select an operational ranking.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

if __package__:
    from .compare_review_rankings import rank
else:
    from compare_review_rankings import rank

from procurement_review import evaluate_tenders
from thesis.io.writers import write_csv, write_json
from thesis.lineage import file_sha256
from thesis.paths import GOLD_TENDERS, SILVER_AWARDS

BASELINE = "historical_full_iso_default"
ENSEMBLE = "historical_full_ensemble"
SEEDS = (7, 19)
BUDGETS = (50, 100, 235)
DEVELOPMENT_YEAR = 2025
BLENDS = {
    "iso_75_ensemble_25": {BASELINE: 0.75, ENSEMBLE: 0.25},
    "iso_50_ensemble_50": {BASELINE: 0.50, ENSEMBLE: 0.50},
    "iso_75_reduced_iso_25": {BASELINE: 0.75, "reduced_iso_default": 0.25},
    "iso_50_reduced_iso_50": {BASELINE: 0.50, "reduced_iso_default": 0.50},
    "iso_75_exposure_25": {BASELINE: 0.75, "exposure_percentile": 0.25},
    "iso_90_exposure_10": {BASELINE: 0.90, "exposure_percentile": 0.10},
    "iso_75_notice_iso_25": {BASELINE: 0.75, "notice_close_iso_default": 0.25},
    "iso_50_notice_iso_50": {BASELINE: 0.50, "notice_close_iso_default": 0.50},
    "iso_75_notice_ecod_25": {BASELINE: 0.75, "notice_close_ecod_fixed": 0.25},
    "iso_75_notice_kde_25": {BASELINE: 0.75, "notice_close_kde_scott": 0.25},
    "iso_90_evidence_10": {BASELINE: 0.90, "observed_evidence": 0.10},
    "notice_iso_75_exposure_25": {
        "notice_close_iso_default": 0.75,
        "exposure_percentile": 0.25,
    },
}
ROUTINE_PENALTY = 0.03
ANCHORS = (BASELINE, ENSEMBLE, "reduced_iso_default", "notice_close_iso_default")


def candidate_rankings(
    existing: pd.DataFrame, calibrated: pd.DataFrame, facts: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, dict]]:
    """Keep exact single-model orderings and rank blends of calibrated scores."""
    existing = existing.reindex(facts.index)
    calibrated = calibrated.reindex(facts.index).copy()
    exposure = facts["estimated_value_eur"]
    calibrated["exposure_percentile"] = exposure.rank(pct=True).fillna(0.5)
    calibrated["observed_evidence"] = facts["review_priority_score"]
    # A single bidder contributes no positive weight to the blend on its own.
    calibrated["observed_evidence"] -= facts["single_bidder_points"]
    names = [name for name in existing if name in calibrated and existing[name].notna().all()]
    ranks = {name: existing[name] for name in names}
    parameters = {name: {"type": "single_or_original"} for name in names}
    ranks["exposure_only"] = rank(exposure, exposure)
    parameters["exposure_only"] = {"type": "exposure_reference"}
    routine = facts["screen_status"].eq("routine_screen")
    for name, weights in BLENDS.items():
        missing = set(weights) - set(calibrated)
        if missing:
            raise ValueError(f"Missing calibrated score columns for {name}: {sorted(missing)}")
        score = sum(calibrated[column] * weight for column, weight in weights.items())
        ranks[name] = rank(score, exposure)
        parameters[name] = {"type": "weighted", "weights": weights}
    for name in ANCHORS:
        target = f"{name}_routine_penalty"
        score = calibrated[name] - ROUTINE_PENALTY * routine
        ranks[target] = rank(score, exposure)
        parameters[target] = {
            "type": "weighted",
            "weights": {name: 1.0},
            "routine_penalty": ROUTINE_PENALTY,
        }
    return pd.DataFrame(ranks, index=facts.index), parameters


def metrics(
    rankings: dict[int, pd.DataFrame], reviews: pd.DataFrame, facts: pd.DataFrame
) -> pd.DataFrame:
    outcome = reviews["judgement"]
    positive = outcome.index[outcome.eq("documented_concern")]
    no_issue = outcome.index[outcome.eq("no_issue_observed")]
    unresolved = outcome.index[outcome.eq("unresolved")]
    rows = []
    for name in rankings[SEEDS[0]]:
        selected = {seed: rankings[seed][name].le(BUDGETS[-1]) for seed in SEEDS}
        overlap = selected[SEEDS[0]] & selected[SEEDS[1]]
        union = selected[SEEDS[0]] | selected[SEEDS[1]]
        result = {"method": name, "top_235_seed_jaccard": overlap.sum() / union.sum()}
        for seed, frame in rankings.items():
            scores = frame[name]
            queue = selected[seed]
            for budget in BUDGETS:
                result[f"confirmed_at_{budget}_seed_{seed}"] = int(
                    scores.loc[positive].le(budget).sum()
                )
            result[f"no_issue_at_235_seed_{seed}"] = int(queue.loc[no_issue].sum())
            result[f"unresolved_at_235_seed_{seed}"] = int(queue.loc[unresolved].sum())
            result[f"routine_at_235_seed_{seed}"] = int(
                facts.loc[queue, "screen_status"].eq("routine_screen").sum()
            )
            result[f"no_award_at_235_seed_{seed}"] = int(
                facts.loc[queue, "was_awarded"].eq(0).sum()
            )
        rows.append(result)
    table = pd.DataFrame(rows)
    for budget in BUDGETS:
        columns = [f"confirmed_at_{budget}_seed_{seed}" for seed in SEEDS]
        table[f"mean_confirmed_at_{budget}"] = table[columns].mean(axis=1)
    table["mean_no_issue_at_235"] = table[[f"no_issue_at_235_seed_{seed}" for seed in SEEDS]].mean(
        axis=1
    )
    table["mean_routine_at_235"] = table[[f"routine_at_235_seed_{seed}" for seed in SEEDS]].mean(
        axis=1
    )
    return table.sort_values(
        [
            "mean_confirmed_at_235",
            "mean_confirmed_at_100",
            "mean_confirmed_at_50",
            "mean_no_issue_at_235",
            "mean_routine_at_235",
            "top_235_seed_jaccard",
            "method",
        ],
        ascending=[False, False, False, True, True, False, True],
    )


def read_year(folder: Path, year: int, cohort: pd.Index) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    score_path = folder / f"scores-{year}.csv"
    rank_path = folder / f"rankings-{year}.csv"
    scores = pd.read_csv(score_path).set_index("ocid", verify_integrity=True)
    ranks = pd.read_csv(rank_path).set_index("ocid", verify_integrity=True)
    if set(ranks.index) != set(cohort) or set(scores.index) != set(cohort):
        raise ValueError(f"{folder} does not cover the exact {year} cohort.")
    return (
        scores,
        ranks,
        {
            "scores_sha256": file_sha256(score_path),
            "rankings_sha256": file_sha256(rank_path),
        },
    )


def run(models: Path, reviews: Path, output: Path, supervised: Path | None = None) -> None:
    labels = pd.read_csv(reviews).set_index("ocid", verify_integrity=True)
    if not set(labels["judgement"]).issubset(
        {"documented_concern", "no_issue_observed", "unresolved"}
    ):
        raise ValueError("Unexpected public-document judgment.")
    gold = pd.read_parquet(GOLD_TENDERS).set_index("ocid", verify_integrity=True)
    awards = pd.read_parquet(SILVER_AWARDS)
    years = (2024, DEVELOPMENT_YEAR)
    facts = gold.loc[gold["year"].isin(years)].copy()
    screen = evaluate_tenders(facts.reset_index(), awards).set_axis(facts.index)
    facts = facts.join(screen)
    output.mkdir(parents=True, exist_ok=False)
    sources = {}
    gold_sha = file_sha256(GOLD_TENDERS)
    by_year = {year: {} for year in years}
    supervised_runs = {}
    configs = {}
    if supervised:
        supervised_manifest = json.loads((supervised / "summary.json").read_text())
        if supervised_manifest["source_sha256"] != gold_sha:
            raise ValueError("Supervised models used a different gold snapshot.")
        sources["supervised_manifest_sha256"] = file_sha256(supervised / "summary.json")
        for year in years:
            cohort = facts.index[facts["year"].eq(year)]
            scores, ranks, checksums = read_year(supervised, year, cohort)
            supervised_runs[year] = scores, ranks
            sources[f"supervised/{year}"] = checksums
        configs.update(supervised_manifest.get("candidate_settings", {}))
    for seed in SEEDS:
        folder = models / f"seed-{seed}"
        manifest = json.loads((folder / "summary.json").read_text())
        source_hash = manifest.get("source_sha256", manifest.get("gold_sha256"))
        if source_hash != gold_sha:
            raise ValueError(f"Model run {seed} used a different gold snapshot.")
        if seed == SEEDS[0]:
            configs.update(manifest["candidate_settings"])
        for year in years:
            year_facts = facts.loc[facts["year"].eq(year)]
            scores, existing, checksums = read_year(folder, year, year_facts.index)
            if supervised:
                supervised_scores, supervised_ranks = supervised_runs[year]
                scores = scores.join(supervised_scores)
                existing = existing.join(supervised_ranks)
            rankings, parameters = candidate_rankings(existing, scores, year_facts)
            by_year[year][seed] = rankings
            sources[f"{seed}/{year}"] = checksums
    dev = by_year[DEVELOPMENT_YEAR]
    summary = metrics(dev, labels, facts.loc[facts["year"].eq(DEVELOPMENT_YEAR)])
    write_csv(summary, output / "development-metrics.csv")
    # Validate one distinct challenger. The old labels were sampled around the
    # baseline and cannot establish it as the best method outside the sample.
    fresh_dev = dev[SEEDS[0]].loc[~dev[SEEDS[0]].index.isin(labels.index)]
    queues = fresh_dev.rank(method="first").le(BUDGETS[-1])
    distinct = queues.ne(queues[BASELINE], axis=0).any()
    challenger = summary.loc[summary["method"].map(distinct), "method"].iloc[0]
    selected_params = parameters[challenger].copy()
    selected_params["components"] = {
        name: configs[name]
        for name in selected_params.get("weights", {challenger: 1})
        if name in configs
    }
    early_methods = summary["method"].str.startswith("notice_close_") & ~summary[
        "method"
    ].str.endswith("_routine_penalty")
    early_fields = (
        summary.loc[early_methods]
        .sort_values(
            [
                "mean_confirmed_at_100",
                "mean_confirmed_at_50",
                "mean_confirmed_at_235",
                "mean_no_issue_at_235",
                "top_235_seed_jaccard",
                "method",
            ],
            ascending=[False, False, False, True, False, True],
        )["method"]
        .iloc[0]
    )
    for year, seeded in by_year.items():
        frame = seeded[SEEDS[0]]
        write_csv(frame.reset_index(), output / f"rankings-{year}.csv")
        fresh = frame.loc[~frame.index.isin(labels.index), [BASELINE, challenger]]
        write_csv(fresh.reset_index(), output / f"fresh-rankings-{year}.csv")
        if year == 2024:
            early = frame.loc[fresh.index, [BASELINE, early_fields]]
            write_csv(early.reset_index(), output / "fresh-early-fields-rankings-2024.csv")
    write_json(
        {
            "development_year": DEVELOPMENT_YEAR,
            "development_reviews_sha256": file_sha256(reviews),
            "gold_sha256": gold_sha,
            "awards_sha256": file_sha256(SILVER_AWARDS),
            "model_outputs": sources,
            "candidate_count": len(summary),
            "seeds": SEEDS,
            "budgets": BUDGETS,
            "best_on_development": summary.iloc[0]["method"],
            "holdout_baseline": BASELINE,
            "holdout_challenger": challenger,
            "holdout_challenger_parameters": selected_params,
            "early_fields_challenger": early_fields,
            "early_fields_challenger_parameters": configs[early_fields],
            "holdout_seed": SEEDS[0],
            "excluded_development_tenders": len(labels),
            "scope": "Retrospective ranking. Selection used known cases and the new sample is for confirmation.",
        },
        output / "selection.json",
    )
    print(f"Selected {challenger} against {BASELINE} for fresh review.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--supervised", type=Path)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(**vars(parser.parse_args()))
