"""Judge the project's anomaly signals against registered OSHP complaints.

Implements the frozen plan in ``--plan`` (data/external/review_evaluation/
anomaly_signals/plan.json). Detectors are refitted year by year on earlier
years only; complaints of earlier years are used only to learn signal weights.
Nothing in the published release changes. All output paths must be new.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from procurement_review.anomaly_signals import (
    AFTER_AWARD_RULES,
    FAMILIES,
    NOTICE_RULES,
    PUBLISHED_RULE_WEIGHTS,
    context_score,
    contributions,
    fit_signal_weights,
    paired_ap_difference,
    present_signals,
    rolling_detector_scores,
    rule_score,
    signal_inputs,
    signal_metrics,
    signal_weights,
    top_reasons,
    top_share_flags,
    unsupervised_combinations,
    within_year_rank,
)
from procurement_review.evaluation import load_registration_scores
from thesis.lineage import file_sha256

DEVELOPMENT = (2022, 2023, 2024)
RANKER_FOLDS = (2021, 2022, 2023, 2024)
REPORTED = (2021, 2022, 2023, 2024, 2025, 2026)
TRAIN_START = 2020
COMBINATIONS = ("published_formula", "mean4", "vote4", "mean8")
WEIGHTED = ("weighted_detectors", "weighted_all")


def _wilson(hits: int, n: int, z: float = 1.959964) -> tuple[float | None, float | None]:
    if not n:
        return (None, None)
    p = hits / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (float(centre - half), float(centre + half))


def _weighted_rolling(inputs: pd.DataFrame, truth: pd.Series, year: pd.Series, years) -> dict:
    """For each year Y: weights learned on covered tenders of 2020..Y-1, applied to year Y."""
    out = {}
    for target in years:
        train = truth.index[year.reindex(truth.index).between(TRAIN_START, target - 1)]
        test = inputs.index[year.reindex(inputs.index).eq(target)]
        if not len(train) or not len(test):
            continue
        model = fit_signal_weights(inputs.loc[train], truth.loc[train])
        out[target] = pd.Series(
            model.predict_proba(inputs.loc[test].to_numpy(dtype=float))[:, 1], index=test
        )
    return out


def evaluate(
    plan: Path,
    gold_path: Path,
    awards_path: Path,
    labels_path: Path,
    champions: Path,
    folds: Path,
    model: Path,
    output: Path,
    demo: Path,
) -> dict:
    for path in (output, demo):
        if path.exists():
            raise ValueError("Choose new output folders; published results are never overwritten")
    frozen_plan = json.loads(plan.read_text())
    gold = pd.read_parquet(gold_path).set_index("ocid", verify_integrity=True)
    gold = gold.loc[gold["year"].notna()].copy()
    gold["year"] = gold["year"].astype(int)
    year = gold["year"]
    labels = pd.read_csv(labels_path).set_index("ocid", verify_integrity=True)
    covered = labels.index[labels.coverage_status.eq("covered")]
    truth = labels.loc[covered, "label_any_review"].astype(int)
    if not truth.index.isin(gold.index).all():
        raise ValueError("Labelled tenders are missing from the dataset")
    if not labels.loc[covered, "year"].astype(int).eq(year.reindex(covered)).all():
        raise ValueError("Label years differ from the dataset years")
    params = {
        family: spec["params"]
        for family, spec in json.loads(champions.read_text())["unsupervised"].items()
    }
    all_years = sorted(year.unique())
    after_years = [y for y in all_years if y >= TRAIN_START]

    # ---------------------------------------------------------------- signals
    raw = {
        "notice_time": rolling_detector_scores(gold, "notice_time", params, all_years),
        "with_after_award": rolling_detector_scores(gold, "with_after_award", params, after_years),
    }
    ranks = {name: within_year_rank(frame[list(FAMILIES)], year) for name, frame in raw.items()}
    contexts = {
        "notice_time": context_score(gold),
        "with_after_award": gold["context_score"].astype(float).rename("context"),
    }
    rule_sets = {"notice_time": NOTICE_RULES, "with_after_award": NOTICE_RULES + AFTER_AWARD_RULES}
    rules = {name: rule_score(gold, codes) for name, codes in rule_sets.items()}
    combos = {
        name: unsupervised_combinations(ranks[name], rules[name], contexts[name], year)
        for name in raw
    }
    inputs = {
        "weighted_detectors": signal_inputs(
            ranks["notice_time"], contexts["notice_time"], gold, ()
        ),
        "weighted_all": signal_inputs(
            ranks["notice_time"], contexts["notice_time"], gold, NOTICE_RULES
        ),
        "weighted_all_after_award": signal_inputs(
            ranks["with_after_award"],
            contexts["with_after_award"],
            gold,
            NOTICE_RULES + AFTER_AWARD_RULES,
        ),
    }
    weighted = {
        name: _weighted_rolling(frame, truth, year, REPORTED) for name, frame in inputs.items()
    }

    _, published = load_registration_scores(model, gold_path, awards_path)
    if published.empty:
        raise ValueError("The complaint ranker's scores do not match this dataset")
    ranker = published.set_index("ocid")["review_score"]
    for fold in RANKER_FOLDS:
        # Out-of-sample fold scores replace the refit's in-sample scores of those years.
        ranker_fold = pd.read_csv(folds / f"fold{fold}.csv", float_precision="round_trip")
        ranker = ranker.drop(ranker_fold.ocid, errors="ignore")
        ranker = pd.concat([ranker, ranker_fold.set_index("ocid")["score"]])

    # ---------------------------------------------------------------- metrics
    cohort = {y: truth.loc[truth.index[year.reindex(truth.index).eq(y)]] for y in REPORTED}

    def candidates(y: int) -> dict[str, pd.Series]:
        ids = cohort[y].index
        out = {f"single_{f}": raw["notice_time"].loc[ids, f] for f in FAMILIES}
        out.update({name: combos["notice_time"].loc[ids, name] for name in COMBINATIONS})
        out.update(
            {
                f"{name}_after_award": combos["with_after_award"].loc[ids, name]
                for name in COMBINATIONS
            }
        )
        out.update(
            {f"single_{f}_after_award": raw["with_after_award"].loc[ids, f] for f in FAMILIES}
        )
        out["rule_score_published"] = gold.loc[ids, "rule_score"].astype(float)
        out["ensemble_published"] = gold.loc[ids, "ensemble_score"].astype(float)
        for name, by_year in weighted.items():
            if y in by_year:
                out[name] = by_year[y].reindex(ids)
        if y >= RANKER_FOLDS[0] and ids.isin(ranker.index).all():
            out["complaint_ranker_v2"] = ranker.loc[ids]
        return out

    per_year, best_previous = {}, {}
    for y in REPORTED:
        scores = candidates(y)
        per_year[y] = {name: signal_metrics(cohort[y], s) for name, s in scores.items()}
    for y in REPORTED[1:]:
        previous = per_year[y - 1]
        choice = max(FAMILIES, key=lambda f: previous[f"single_{f}"]["average_precision"])
        best_previous[y] = choice
        per_year[y]["best_previous"] = {
            **per_year[y][f"single_{choice}"],
            "chosen_family": choice,
        }

    def series(name: str, y: int) -> pd.Series:
        if name == "best_previous":
            return candidates(y)[f"single_{best_previous[y]}"]
        return candidates(y)[name]

    def compare(first: str, second: str) -> dict:
        return paired_ap_difference(
            {y: cohort[y] for y in DEVELOPMENT},
            {y: series(first, y) for y in DEVELOPMENT},
            {y: series(second, y) for y in DEVELOPMENT},
        )

    macro = {
        name: float(np.mean([per_year[y][name]["average_precision"] for y in DEVELOPMENT]))
        for name in per_year[DEVELOPMENT[0]]
        if all(name in per_year[y] for y in DEVELOPMENT)
    }
    best_combination = max(COMBINATIONS, key=macro.__getitem__)
    best_weighted = max(WEIGHTED, key=macro.__getitem__)
    comparisons = {
        "D1_mean4_vs_best_previous": compare("mean4", "best_previous"),
        "D1_mean8_vs_best_previous": compare("mean8", "best_previous"),
        "mean4_vs_published_formula": compare("mean4", "published_formula"),
        "vote4_vs_mean4": compare("vote4", "mean4"),
        f"D2_weighted_all_vs_{best_combination}": compare("weighted_all", best_combination),
        f"D2_weighted_detectors_vs_{best_combination}": compare(
            "weighted_detectors", best_combination
        ),
        "complaint_ranker_v2_vs_weighted_all": compare("complaint_ranker_v2", "weighted_all"),
        "weighted_all_after_award_vs_weighted_all": compare(
            "weighted_all_after_award", "weighted_all"
        ),
    }
    d1 = any(
        comparisons[key]["low"] > 0
        for key in ("D1_mean4_vs_best_previous", "D1_mean8_vs_best_previous")
    )
    d2 = comparisons[f"D2_{best_weighted}_vs_{best_combination}"]["low"] > 0

    # ---------------------------------------------------------------- rules
    development_ids = truth.index[year.reindex(truth.index).between(TRAIN_START, 2024)]
    base = float(truth.loc[development_ids].mean())
    rule_rows = {}
    for code in NOTICE_RULES + AFTER_AWARD_RULES:
        hit = gold.loc[development_ids, code].fillna(False).astype(bool)
        n, found = int(hit.sum()), int(truth.loc[development_ids][hit].sum())
        low, high = _wilson(found, n)
        rule_rows[code] = {
            "timing": "notice_or_bid_opening" if code in NOTICE_RULES else "after_award",
            "published_weight": PUBLISHED_RULE_WEIGHTS.get(code, 0.0),
            "tenders": n,
            "with_complaint": found,
            "complaint_rate": found / n if n else None,
            "complaint_rate_ci95": [low, high],
            "lift": (found / n) / base if n else None,
        }
    rule_inputs = gold.loc[development_ids, list(NOTICE_RULES)].fillna(False).astype(float)
    rule_model = fit_signal_weights(rule_inputs, truth.loc[development_ids])

    # ---------------------------------------------------------------- final weights
    final_model = fit_signal_weights(
        inputs[best_weighted].loc[development_ids], truth.loc[development_ids]
    )
    final_weights = signal_weights(final_model, inputs[best_weighted].columns)

    result = {
        "plan_sha256": file_sha256(plan),
        "plan_status": frozen_plan["status"],
        "decision": {
            "D1_ensemble_beats_single_detector": d1,
            "D2_weighted_view_added": d2,
            "best_unsupervised_combination": best_combination,
            "best_weighted": best_weighted,
        },
        "macro_average_precision_2022_2024": macro,
        "comparisons": comparisons,
        "best_previous_family": {str(y): f for y, f in best_previous.items()},
        "per_year": {str(y): metrics for y, metrics in per_year.items()},
        "detector_inputs": {
            "notice_time": list(raw["notice_time"].columns[: len(FAMILIES)]),
            "parameters": params,
        },
        "rules_2020_2024": {
            "complaint_rate": base,
            "tenders": len(development_ids),
            "by_rule": rule_rows,
            "weights_learned_from_complaints": signal_weights(rule_model, NOTICE_RULES).to_dict(),
        },
        "signal_weights_learned_2020_2024": {
            "model": best_weighted,
            "per_standard_deviation_log_odds": final_weights.to_dict(),
            "intercept": float(final_model.named_steps["logit"].intercept_[0]),
        },
        "inputs_sha256": {
            "gold": file_sha256(gold_path),
            "awards": file_sha256(awards_path),
            "labels": file_sha256(labels_path),
            "champions": file_sha256(champions),
            "ranker_scores": file_sha256(model / "scores.csv"),
            **{f"fold{fold}": file_sha256(folds / f"fold{fold}.csv") for fold in RANKER_FOLDS},
        },
    }

    output.mkdir(parents=True)
    scores_out = pd.concat(
        {
            name: frame[list(FAMILIES)].add_prefix(f"{name}__") for name, frame in raw.items()
        }.values(),
        axis=1,
    )
    scores_out.insert(0, "year", year.reindex(scores_out.index))
    scores_out.insert(
        1,
        "fitted_on_earlier_years",
        raw["notice_time"]["fitted_on_earlier_years"].reindex(scores_out.index),
    )
    scores_out.index.name = "ocid"
    scores_out.sort_index().to_parquet(output / "rolling-detector-scores.parquet")
    with (output / "results.json").open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")

    if d2:
        demo.mkdir(parents=True)
        frame = inputs[best_weighted]
        probability = pd.Series(
            final_model.predict_proba(frame.to_numpy(dtype=float))[:, 1], index=frame.index
        )
        parts = contributions(final_model, frame).round(4)
        earlier = raw["notice_time"]["fitted_on_earlier_years"].reindex(frame.index).astype(bool)
        # Lists start in 2020, the first year with complaint coverage and detectors
        # fitted on several earlier years; 2016 is scored by detectors fitted on itself.
        listed = earlier & year.reindex(frame.index).ge(TRAIN_START)
        rank_in_year = probability.groupby(year.reindex(probability.index)).rank(
            method="average", pct=True
        )
        flags = pd.Series(False, index=frame.index)
        for y in sorted(year.reindex(frame.index)[listed].unique()):
            members = probability[listed & year.reindex(frame.index).eq(y)]
            flags.loc[members.index] = top_share_flags(members)
        table = pd.DataFrame(
            {
                "year": year.reindex(frame.index),
                "fitted_on_earlier_years": earlier,
                "weights_in_sample": year.reindex(frame.index).between(TRAIN_START, 2024),
                "anomaly_score": probability.round(6),
                "rank_in_year": rank_in_year.round(6),
                "flag_top5": flags,
                "top_reasons": top_reasons(parts, present_signals(frame)),
            }
        )
        table = pd.concat(
            [table, frame.round(4).add_prefix("signal__"), parts.add_prefix("contribution__")],
            axis=1,
        )
        table.index.name = "ocid"
        table.sort_index().to_csv(demo / "scores.csv")
        manifest = {
            "schema_version": 1,
            "endpoint": "documented_OSHP_complaint_registration_regardless_of_outcome",
            "status": "validated_retrospective_demo",
            "model": best_weighted,
            "inputs": list(frame.columns),
            "weights_per_standard_deviation": final_weights.to_dict(),
            "intercept": float(final_model.named_steps["logit"].intercept_[0]),
            "trained_on": "covered tenders 2020-2024",
            "detectors_fitted_on": "earlier years only (year 2016 on itself)",
            "flag_rule": "top 5% of each year from 2020; earlier years are scored but not listed",
            "present_rule": "detector rank >= 0.9 in its year, context >= tanh(1), rule condition met",
            "gold_sha256": file_sha256(gold_path),
            "awards_sha256": file_sha256(awards_path),
            "scores_sha256": file_sha256(demo / "scores.csv"),
            "results_sha256": file_sha256(output / "results.json"),
            "plan_sha256": file_sha256(plan),
        }
        with (demo / "manifest.json").open("x") as handle:
            json.dump(manifest, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "plan",
        "gold",
        "awards",
        "labels",
        "champions",
        "folds",
        "model",
        "output",
        "demo",
    ):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(
        args.plan,
        args.gold,
        args.awards,
        args.labels,
        args.champions,
        args.folds,
        args.model,
        args.output,
        args.demo,
    )
    macro = result["macro_average_precision_2022_2024"]
    for name in sorted(macro, key=macro.get, reverse=True)[:12]:
        print(f"{name:40s} AP 2022-2024 {macro[name]:.4f}")
    print(json.dumps(result["decision"], indent=1))


if __name__ == "__main__":
    main()
