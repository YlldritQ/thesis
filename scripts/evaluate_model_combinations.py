"""Replay equal-weight detector rank combinations from a completed review study.

Pass the results directory containing the original runs, and a new output
directory. This evaluates review workload, case ranks and sensitivity without
refitting models or choosing a winner using the documented cases.
"""

from __future__ import annotations

import argparse
import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from procurement_review import policy as review_policy
from thesis.anomaly.rules import RULES
from thesis.domain.features import ML_FEATURES
from thesis.lineage import file_sha256
from thesis.paths import CHAMPIONS, GOLD_TENDERS, SILVER_AWARDS

YEARS = (2024, 2025)
BUDGETS = (50, 100, 235)
TRACKS = ("historical_full", "reduced")
DOCUMENTED_CASES = (
    "mint_security",
    "lugagji_roads",
    "kishnice_road",
    "studencan_roads",
    "mushtisht_roads",
    "gjilan_boulevard",
    "highway_maintenance",
)
STUDY_STRATEGIES = (
    "published_rules",
    "deduplicated_rules",
    "published_context",
    "published_rule_context",
    "published_detector_mean",
    "published_hybrid",
    "published_hgb_proxy",
    "published_gate",
    "historical_full_ensemble",
    "reduced_ensemble",
    "historical_full_iso_default",
    "reduced_iso_default",
    "review_priority_points",
    "peer_competition",
    "peer_plus_reduced_ensemble",
    "marginal_tails",
    "buyer_supplier_repeat",
    "short_open_tail",
    "exposure_only",
)


def read_rankings(path: Path, ocids: pd.Index, columns: list[str]) -> pd.DataFrame:
    ranks = pd.read_csv(path, usecols=["ocid", *columns], dtype={"ocid": str})
    ranks = ranks.set_index("ocid", verify_integrity=True)
    if len(ranks) != len(ocids) or not ranks.index.difference(ocids).empty:
        raise ValueError(f"The OCIDs in {path} differ from the published year cohort.")
    ranks = ranks.loc[ocids]
    for column in columns:
        positions = ranks[column].dropna().to_numpy(dtype=float)
        if not np.array_equal(np.sort(positions), np.arange(1, len(positions) + 1)):
            raise ValueError(f"The eligible ranks in {path.name}:{column} must be 1 through N.")
    return ranks


def rank_orders(
    ranks: pd.DataFrame, exposure: np.ndarray, families: tuple[str, ...], declared: frozenset[str]
):
    for name in STUDY_STRATEGIES:
        positions = ranks[name].to_numpy(dtype=float)
        eligible = np.flatnonzero(np.isfinite(positions))
        yield (
            name,
            {"kind": "saved_study", "track": None, "families": None},
            eligible[np.argsort(positions[eligible])],
        )

    # Ranks are already ordered by OCID. A stable sort sets estimated value
    # descending as the first tiebreaker and OCID ascending as the second.
    tie_order = np.argsort(-exposure, kind="stable")
    for track in TRACKS:
        matrix = ranks[[f"{track}_{family}" for family in families]].to_numpy(dtype=float)
        if not np.isfinite(matrix).all():
            raise ValueError(f"Every tender needs a rank from each detector in the {track} track.")
        for size in range(1, len(families) + 1):
            for indices in combinations(range(len(families)), size):
                subset = tuple(families[index] for index in indices)
                member_set = frozenset(subset)
                # Sum and mean produce identical ordering within a fixed subset.
                totals = matrix[:, indices].sum(axis=1)
                order = tie_order[np.argsort(totals[tie_order], kind="stable")]
                name = f"{track}_mean_rank__{'+'.join(subset)}"
                yield (
                    name,
                    {
                        "kind": "mean_detector_rank",
                        "track": track,
                        "families": "+".join(subset),
                        "family_count": size,
                        "declared_family_set": member_set == declared,
                        "declared_drop_one": member_set < declared and size == len(declared) - 1,
                    },
                    order,
                )


def queue_features(frame: pd.DataFrame) -> dict[str, np.ndarray]:
    bidders = frame["num_bidders"]
    known = frame["bidder_data_observed"] & bidders.notna()
    quality = [rule.code for rule in RULES if rule.signal_type == "data_quality"]
    return {
        "one_observed_bidder": (known & bidders.eq(1).fillna(False)).to_numpy(dtype=bool),
        "competitive_concentration": (
            known & bidders.ge(2).fillna(False) & frame["WINNER_TAKES_ALL_LARGE"]
        ).to_numpy(dtype=bool),
        "missing_bidder_count": (~known).to_numpy(dtype=bool),
        "no_recorded_award": frame["was_awarded"].eq(0).to_numpy(dtype=bool),
        "any_model_feature_missing": frame[ML_FEATURES].isna().any(axis=1).to_numpy(dtype=bool),
        "data_quality_indicator": frame[quality].any(axis=1).to_numpy(dtype=bool),
        "published_rule_at_least_05": frame["rule_score"].ge(0.5).to_numpy(dtype=bool),
    }


def overlap(first: np.ndarray, second: np.ndarray, budget: int) -> tuple[int, float | None]:
    shared = len(set(first[:budget]) & set(second[:budget]))
    equal_budget = min(len(first), len(second)) >= budget
    return shared, shared / (2 * budget - shared) if equal_budget else None


def published_pair_overlaps(published: pd.DataFrame, families: frozenset[str]) -> pd.DataFrame:
    rows = []
    columns = [f"ensemble_rank_{family}" for family in sorted(families)]
    cohorts = {
        "all": published,
        **{str(year): published[published["year"].eq(year)] for year in YEARS},
    }
    for cohort, frame in cohorts.items():
        ranks = frame[columns]
        correlations = ranks.corr(method="spearman")
        orders = {
            column: np.argsort(-ranks[column].to_numpy(), kind="stable") for column in columns
        }
        for first, second in combinations(columns, 2):
            for budget in BUDGETS:
                shared, jaccard = overlap(orders[first], orders[second], budget)
                rows.append(
                    {
                        "cohort": cohort,
                        "first_family": first.removeprefix("ensemble_rank_"),
                        "second_family": second.removeprefix("ensemble_rank_"),
                        "budget": budget,
                        "shared_tenders": shared,
                        "jaccard": jaccard,
                        "spearman": correlations.at[first, second],
                    }
                )
    return pd.DataFrame(rows)


def evaluate(results: Path, output: Path) -> None:
    if output.exists():
        raise ValueError(f"Choose a new output directory: {output}")
    reports = sorted(results.glob("*/summary.json"))
    if not reports:
        raise ValueError("The results directory contains no study runs.")

    champions = json.loads(CHAMPIONS.read_text(encoding="utf-8"))
    families = tuple(sorted(champions["unsupervised"]))
    declared = frozenset(champions["ensemble_families"])
    detector_columns = [f"{track}_{family}" for track in TRACKS for family in families]
    published = pd.read_parquet(GOLD_TENDERS).set_index("ocid", verify_integrity=True).sort_index()
    inputs = {
        "source_sha256": file_sha256(GOLD_TENDERS),
        "champions_sha256": file_sha256(CHAMPIONS),
        "silver_awards_sha256": file_sha256(SILVER_AWARDS),
        "review_policy_sha256": review_policy.policy_fingerprint(),
    }
    gold_by_year = {year: published.loc[published["year"].eq(year)] for year in YEARS}
    profiles = {year: queue_features(frame) for year, frame in gold_by_year.items()}
    case_ids: dict[str, str] = {}
    run_info = {}
    queue_rows = []
    case_rows = []
    stability_rows = []
    selections: dict[tuple[str, int], dict[str, np.ndarray]] = {}
    for report in reports:
        run = report.parent.name
        summary = json.loads(report.read_text(encoding="utf-8"))
        if any(summary.get(key) != value for key, value in inputs.items()):
            raise ValueError(f"The study run {run!r} was built from different source artifacts.")
        cases = {key: summary["cases"][key]["ocid"] for key in DOCUMENTED_CASES}
        if case_ids and cases != case_ids:
            raise ValueError(f"The documented case identifiers differ in {run!r}.")
        if any(ocid not in published.index for ocid in cases.values()):
            raise ValueError(f"A documented case in {run!r} is missing from the snapshot.")
        case_ids = cases
        run_info[run] = {
            "seed": summary["seed"],
            "reference_years": summary["reference_years"],
            "fit_count": summary["fit_count"],
            "calibration_count": summary["calibration_count"],
            "summary_sha256": file_sha256(report),
            "rankings_sha256": {},
        }
        for year, gold in gold_by_year.items():
            ranking_file = report.parent / f"rankings-{year}.csv"
            run_info[run]["rankings_sha256"][str(year)] = file_sha256(ranking_file)
            ranks = read_rankings(ranking_file, gold.index, [*STUDY_STRATEGIES, *detector_columns])
            exposure = gold["estimated_value_eur"].to_numpy(dtype=float)
            year_cases = {
                key: gold.index.get_loc(ocid) for key, ocid in cases.items() if ocid in gold.index
            }
            peer = np.flatnonzero(ranks["peer_competition"].le(max(BUDGETS)))
            peer = peer[np.argsort(ranks["peer_competition"].to_numpy()[peer])]
            published_hybrid = np.argsort(ranks["published_hybrid"].to_numpy())[: max(BUDGETS)]
            top = selections.setdefault((run, year), {})
            for name, metadata, order in rank_orders(ranks, exposure, families, declared):
                top[name] = order[: max(BUDGETS)].copy()
                key = {"run": run, "year": year, "strategy": name, **metadata}
                positions = np.zeros(len(gold), dtype=int)
                positions[order] = np.arange(1, len(order) + 1)
                for case, index in year_cases.items():
                    case_rows.append(
                        {
                            **key,
                            "case": case,
                            "ocid": cases[case],
                            "rank": int(positions[index]) if positions[index] else None,
                            "eligible_tenders": len(order),
                        }
                    )
                for budget in BUDGETS:
                    chosen = order[:budget]
                    observed_values = exposure[chosen][np.isfinite(exposure[chosen])]
                    peer_shared, peer_jaccard = overlap(chosen, peer, budget)
                    hybrid_shared, hybrid_jaccard = overlap(chosen, published_hybrid, budget)
                    queue_rows.append(
                        {
                            **key,
                            "budget": budget,
                            "selected": len(chosen),
                            "eligible_tenders": len(order),
                            "documented_cases_in_cohort": len(year_cases),
                            "documented_cases_in_queue": sum(
                                0 < positions[index] <= budget for index in year_cases.values()
                            ),
                            "median_estimate_eur": float(np.median(observed_values))
                            if len(observed_values)
                            else None,
                            "overlap_with_peer_competition": peer_shared,
                            "jaccard_with_peer_competition": peer_jaccard,
                            "overlap_with_published_hybrid": hybrid_shared,
                            "jaccard_with_published_hybrid": hybrid_jaccard,
                            **{
                                name: int(flag[chosen].sum())
                                for name, flag in profiles[year].items()
                            },
                        }
                    )

    for first, second in combinations(run_info, 2):
        for year in YEARS:
            for strategy, first_queue in selections[(first, year)].items():
                second_queue = selections[(second, year)][strategy]
                for budget in BUDGETS:
                    shared, jaccard = overlap(first_queue, second_queue, budget)
                    stability_rows.append(
                        {
                            "first_run": first,
                            "second_run": second,
                            "year": year,
                            "strategy": strategy,
                            "budget": budget,
                            "first_selected": min(budget, len(first_queue)),
                            "second_selected": min(budget, len(second_queue)),
                            "overlap": shared,
                            "jaccard": jaccard,
                        }
                    )

    output.mkdir(parents=True, exist_ok=False)
    pd.DataFrame(queue_rows).to_csv(output / "queues.csv", index=False)
    pd.DataFrame(case_rows).to_csv(output / "case-ranks.csv", index=False)
    published_pair_overlaps(published, declared).to_csv(
        output / "published-detector-overlap.csv", index=False
    )
    pd.DataFrame(
        stability_rows,
        columns=[
            "first_run",
            "second_run",
            "year",
            "strategy",
            "budget",
            "first_selected",
            "second_selected",
            "overlap",
            "jaccard",
        ],
    ).to_csv(output / "stability.csv", index=False)
    manifest = {
        **inputs,
        "script_sha256": file_sha256(Path(__file__)),
        "runs": run_info,
        "years": YEARS,
        "budgets": BUDGETS,
        "detector_families": families,
        "declared_families": sorted(declared),
        "subsets_per_track": 2 ** len(families) - 1,
        "documented_cases": case_ids,
        "method": "Equal-weight mean of saved ordinal ranks within each year and feature track. "
        "Ties use estimated value descending and OCID ascending. Saved calibrated ensembles are separate comparators.",
        "interpretation": "Queue composition, example ranks and membership sensitivity. "
        "The documented cases do not provide a representative outcome label set or justify selecting a winning subset. "
        "Inherited detector configurations were chosen on a full-snapshot rule proxy. "
        "Identical saved comparators across runs measure artifact reuse, not retraining stability.",
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--results", type=Path, required=True, help="Directory containing study runs"
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="New directory for comparison files"
    )
    args = parser.parse_args()
    try:
        evaluate(args.results, args.output)
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
