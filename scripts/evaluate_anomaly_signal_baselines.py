"""Post-hoc baselines for the anomaly-signal study, added after its plan was frozen.

Two questions an examiner asks at once, answered from the stored rolling scores:
does any anomaly signal beat ranking tenders by their estimated value alone (the
baseline of the earlier complaint study), and do the signals still help among
tenders with at least two bidders, where a losing bidder can complain?
No detector is refitted. The output path must be new.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from procurement_review.anomaly_signals import (
    FAMILIES,
    NOTICE_RULES,
    context_score,
    fit_signal_weights,
    paired_ap_difference,
    rule_score,
    signal_inputs,
    signal_metrics,
    unsupervised_combinations,
    within_year_rank,
)
from thesis.lineage import file_sha256

YEARS = (2022, 2023, 2024, 2025)
DEVELOPMENT = (2022, 2023, 2024)
SHARES = (0.01, 0.02, 0.05, 0.10, 0.20)
CURVE_METHODS = (
    "value_only",
    "weighted_all",
    "mean4",
    "published_formula",
    "single_knn",
    "single_hbos",
)


def _bottom_if_missing(values: pd.Series) -> pd.Series:
    values = pd.to_numeric(values, errors="coerce").astype(float)
    floor = float(values.min()) - 1.0 if values.notna().any() else 0.0
    return values.fillna(floor)


def _paired_precision_difference(labels, first, second, *, draws=2000, seed=20261126) -> dict:
    """Macro mean over years of the top-5% precision difference, tenders resampled within year."""
    from procurement_review.anomaly_signals import top_share_flags

    rng = np.random.default_rng(seed)
    arrays = {}
    for y in sorted(labels):
        truth = labels[y].to_numpy()
        flag_a = top_share_flags(first[y].reindex(labels[y].index)).to_numpy()
        flag_b = top_share_flags(second[y].reindex(labels[y].index)).to_numpy()
        arrays[y] = (truth, flag_a, flag_b)

    def precision(truth, flags):
        return truth[flags].mean() if flags.any() else 0.0

    point = float(np.mean([precision(t, a) - precision(t, b) for t, a, b in arrays.values()]))
    differences = np.empty(draws)
    for draw in range(draws):
        total = 0.0
        for t, a, b in arrays.values():
            pick = rng.integers(0, len(t), len(t))
            total += precision(t[pick], a[pick]) - precision(t[pick], b[pick])
        differences[draw] = total / len(arrays)
    return {
        "difference": point,
        "low": float(np.percentile(differences, 2.5)),
        "high": float(np.percentile(differences, 97.5)),
        "note": "the flagged lists are fixed; resampling keeps each tender's flag",
    }


def evaluate(gold_path: Path, labels_path: Path, rolling: Path, output: Path) -> dict:
    if output.exists():
        raise ValueError("Choose a new output file; published results are never overwritten")
    gold = pd.read_parquet(gold_path).set_index("ocid", verify_integrity=True)
    gold = gold.loc[gold["year"].notna()].copy()
    gold["year"] = gold["year"].astype(int)
    year = gold["year"]
    labels = pd.read_csv(labels_path).set_index("ocid", verify_integrity=True)
    covered = labels.index[labels.coverage_status.eq("covered")]
    truth = labels.loc[covered, "label_any_review"].astype(int)
    stored = pd.read_parquet(rolling)
    notice = stored[[f"notice_time__{family}" for family in FAMILIES]]
    notice.columns = list(FAMILIES)
    ranks = within_year_rank(notice, year)
    context = context_score(gold)
    combos = unsupervised_combinations(ranks, rule_score(gold, NOTICE_RULES), context, year)
    inputs = signal_inputs(ranks, context, gold, NOTICE_RULES)

    scores: dict[str, dict[int, pd.Series]] = {}
    cohort, competitive = {}, {}
    for target in YEARS:
        ids = truth.index[year.reindex(truth.index).eq(target)]
        cohort[target] = truth.loc[ids]
        competitive[target] = gold.loc[ids, "num_bidders"].ge(2).fillna(False).astype(bool)
        train = truth.index[year.reindex(truth.index).between(2020, target - 1)]
        model = fit_signal_weights(inputs.loc[train], truth.loc[train])
        weighted = pd.Series(
            model.predict_proba(inputs.loc[ids].to_numpy(dtype=float))[:, 1], index=ids
        )
        # A tender without an estimated value or bidder count goes to the bottom.
        value = _bottom_if_missing(gold.loc[ids, "log_estimated_eur"])
        bidders = _bottom_if_missing(gold.loc[ids, "num_bidders"])
        two_fields = pd.DataFrame(
            {
                "value": _bottom_if_missing(gold["log_estimated_eur"]),
                "bidders": _bottom_if_missing(gold["num_bidders"]),
            }
        )
        two_model = fit_signal_weights(two_fields.loc[train], truth.loc[train])
        value_and_bidders = pd.Series(
            two_model.predict_proba(two_fields.loc[ids].to_numpy(dtype=float))[:, 1], index=ids
        )
        for name, series in (
            ("value_only", value),
            ("bidders_only", bidders),
            ("value_and_bidders", value_and_bidders),
            ("weighted_all", weighted),
            ("mean4", combos.loc[ids, "mean4"]),
            ("published_formula", combos.loc[ids, "published_formula"]),
            *((f"single_{family}", notice.loc[ids, family]) for family in FAMILIES),
        ):
            scores.setdefault(name, {})[target] = series

    per_year = {}
    for target in YEARS:
        entry = {}
        mask = competitive[target]
        for name, by_year in scores.items():
            s = by_year[target]
            entry[name] = {
                "all": signal_metrics(cohort[target], s),
                "precision_at_share": {
                    f"{share:g}": signal_metrics(cohort[target], s, share)[
                        "registered_review_precision"
                    ]
                    for share in SHARES
                }
                if name in CURVE_METHODS
                else None,
                "two_or_more_bidders": {
                    "tenders": int(mask.sum()),
                    "complaint_rate": float(cohort[target][mask].mean()),
                    "average_precision": float(
                        average_precision_score(cohort[target][mask], s[mask])
                    ),
                },
            }
        per_year[str(target)] = entry
    macro = {
        name: {
            "all": float(
                np.mean([per_year[str(y)][name]["all"]["average_precision"] for y in DEVELOPMENT])
            ),
            "two_or_more_bidders": float(
                np.mean(
                    [
                        per_year[str(y)][name]["two_or_more_bidders"]["average_precision"]
                        for y in DEVELOPMENT
                    ]
                )
            ),
        }
        for name in scores
    }
    members = [f"single_{family}" for family in ("ocsvm", "iso", "hbos", "knn")]
    member_average = float(np.mean([macro[name]["all"] for name in members]))
    year_2024 = gold.index[year.eq(2024)]
    ranks_2024 = ranks.loc[year_2024]
    agreement = {
        "detector_rank_correlation_2024": ranks_2024.corr(method="spearman").round(3).to_dict(),
        "correlation_with_tender_facts_2024": {
            family: {
                fact: float(
                    ranks_2024[family].corr(
                        gold.loc[year_2024, column].astype(float), method="spearman"
                    )
                )
                for fact, column in (
                    ("log_estimated_value", "log_estimated_eur"),
                    ("bidders", "num_bidders"),
                    ("single_bidder", "is_single_bidder"),
                )
            }
            for family in FAMILIES
        },
    }
    result = {
        "status": "post hoc: defined after the plan of the anomaly-signal study was frozen and its "
        "results were read; descriptive comparisons, not a pre-declared test",
        "value_only": "tenders ranked by log estimated value; missing values last",
        "macro_average_precision_2022_2024": macro,
        "average_member_of_mean4": member_average,
        "per_year_gap_mean4_minus_single_knn": {
            str(y): per_year[str(y)]["mean4"]["all"]["average_precision"]
            - per_year[str(y)]["single_knn"]["all"]["average_precision"]
            for y in YEARS
        },
        "mean4_vs_single_knn_top5_precision": _paired_precision_difference(
            {y: cohort[y] for y in DEVELOPMENT},
            {y: scores["mean4"][y] for y in DEVELOPMENT},
            {y: scores["single_knn"][y] for y in DEVELOPMENT},
        ),
        "agreement": agreement,
        "value_only_vs_weighted_all": paired_ap_difference(
            {y: cohort[y] for y in DEVELOPMENT},
            {y: scores["value_only"][y] for y in DEVELOPMENT},
            {y: scores["weighted_all"][y] for y in DEVELOPMENT},
        ),
        "per_year": per_year,
        "inputs_sha256": {
            "gold": file_sha256(gold_path),
            "labels": file_sha256(labels_path),
            "rolling_scores": file_sha256(rolling),
        },
    }
    with output.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("gold", "labels", "rolling", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    result = evaluate(args.gold, args.labels, args.rolling, args.output)
    for name, values in result["macro_average_precision_2022_2024"].items():
        print(
            f"{name:20s} AP all {values['all']:.3f}  two or more bidders {values['two_or_more_bidders']:.3f}"
        )
    print("value_only - weighted_all:", result["value_only_vs_weighted_all"])


if __name__ == "__main__":
    main()
