"""Evaluate locked review queues against a complete, independently reviewed cohort.

The endpoint is a documented corrective order within a fixed follow-up horizon.
An unsuccessful search is unknown; a successful search without such an order
does not establish absence of misconduct. These are retrieval metrics, not
fraud classification accuracy or calibrated probabilities.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from thesis.lineage import file_sha256

OUTCOMES = {"corrective", "no_order_found", "unresolved"}


def assess(
    cohort: pd.DataFrame,
    rankings: pd.DataFrame,
    reviews: pd.DataFrame,
    *,
    strategies: list[str],
    baseline: str,
    budgets: list[int],
    calendar_timezone: str = "UTC",
) -> dict:
    """Compute census yields and sharp missing-outcome bounds at each budget."""
    for name, frame in (("cohort", cohort), ("rankings", rankings), ("reviews", reviews)):
        if "ocid" not in frame or frame.ocid.isna().any() or frame.ocid.eq("").any():
            raise ValueError(f"{name} requires nonempty OCIDs.")
        if frame.ocid.duplicated().any():
            raise ValueError(f"{name} has duplicate OCIDs.")
        if set(frame.ocid) != set(cohort.ocid):
            raise ValueError(f"{name} does not cover the exact frozen cohort.")
    if not len(cohort) or not set(reviews.outcome).issubset(OUTCOMES):
        raise ValueError("Require a nonempty cohort and recognized outcomes.")
    if baseline not in strategies or len(set(strategies)) != len(strategies):
        raise ValueError("Require unique strategies including the baseline.")
    if not budgets or any(k <= 0 or k > len(cohort) for k in budgets):
        raise ValueError("Budgets must fit the cohort.")
    evidence = reviews.evidence_urls.fillna("").astype(str)
    if evidence.str.strip().eq("").any():
        raise ValueError("Every judgment requires source evidence, including failed searches.")
    data = (
        cohort[["ocid", "start_date", "horizon_end"]]
        .set_index("ocid")
        .join(reviews[["ocid", "outcome", "qualifying_order_date"]].set_index("ocid"))
    )
    start = pd.to_datetime(data.start_date, format="ISO8601", utc=True, errors="coerce")
    end = pd.to_datetime(data.horizon_end, format="ISO8601", utc=True, errors="coerce")
    date = pd.to_datetime(data.qualifying_order_date, format="ISO8601", utc=True, errors="coerce")
    positive = data.outcome.eq("corrective")
    if (~positive & data.qualifying_order_date.fillna("").astype(str).str.strip().ne("")).any():
        raise ValueError("Only corrective judgments may supply a qualifying order date.")
    # Official PDFs normally supply calendar dates, not publication timestamps.
    if start.isna().any() or end.isna().any() or end.lt(start).any():
        raise ValueError("Invalid frozen observation horizon.")
    printed_day = date.dt.tz_localize(None).dt.normalize()
    first_day = start.dt.tz_convert(calendar_timezone).dt.tz_localize(None).dt.normalize()
    last_day = end.dt.tz_convert(calendar_timezone).dt.tz_localize(None).dt.normalize()
    if (positive & (date.isna() | printed_day.lt(first_day) | printed_day.gt(last_day))).any():
        raise ValueError("Corrective judgments must have an order date within the horizon.")
    unknown = data.outcome.eq("unresolved")
    total_yes, total_unknown = int(positive.sum()), int(unknown.sum())
    selections = {}
    ranks = rankings.set_index("ocid")
    for name in strategies:
        values = pd.to_numeric(ranks[name], errors="coerce")
        # Require a full ordinal permutation: no silently changed ties or coverage.
        if set(values) != set(range(1, len(cohort) + 1)):
            raise ValueError(f"{name} must be a complete ordinal ranking.")
        selections[name] = {k: set(values.nsmallest(k).index) for k in budgets}
    metrics = {}
    for name in strategies:
        metrics[name] = {}
        for k in budgets:
            selected = data.index.isin(selections[name][k])
            yes = int((positive & selected).sum())
            missing = int((unknown & selected).sum())
            outside_missing = total_unknown - missing
            baseline_only = data.index.isin(selections[baseline][k] - selections[name][k])
            candidate_only = data.index.isin(selections[name][k] - selections[baseline][k])
            delta = int((positive & candidate_only).sum() - (positive & baseline_only).sum())
            metrics[name][str(k)] = {
                "review_budget": k,
                "verified_corrective": yes,
                "no_order_found": k - yes - missing,
                "unresolved": missing,
                "verified_yield": yes / k,
                "yield_bounds": [yes / k, (yes + missing) / k],
                "share_of_all_verified_orders_retrieved": yes / total_yes if total_yes else None,
                "recorded_order_recall_bounds": [
                    yes / (total_yes + outside_missing) if total_yes + outside_missing else None,
                    (yes + missing) / (total_yes + missing) if total_yes + missing else None,
                ],
                "confirmed_difference_from_baseline": delta,
                "difference_bounds_from_baseline": [
                    delta - int((unknown & baseline_only).sum()),
                    delta + int((unknown & candidate_only).sum()),
                ],
            }
    return {
        "endpoint": "documented_OSHP_corrective_order_within_fixed_horizon",
        "cohort_size": len(cohort),
        "verified_corrective": total_yes,
        "no_order_found": len(cohort) - total_yes - total_unknown,
        "unresolved": total_unknown,
        "baseline": baseline,
        "calendar_timezone": calendar_timezone,
        "strategies": metrics,
        "interpretation": (
            "Census of this frozen cohort and public registry endpoint. Missing outcomes remain "
            "unknown. No-order-found is not a clean-fraud label. Bounds describe unresolved "
            "records, not generalization uncertainty. Archive fields may postdate the outcome; "
            "this does not establish prospective detection accuracy."
        ),
    }


def evaluate(cohort: Path, rankings: Path, reviews: Path, freeze: Path, output: Path) -> dict:
    metadata = json.loads(freeze.read_text())
    for name, path in (("cohort", cohort), ("rankings", rankings)):
        if file_sha256(path) != metadata[f"{name}_sha256"]:
            raise ValueError(f"Frozen {name} changed before evaluation.")
    result = assess(
        pd.read_csv(cohort),
        pd.read_csv(rankings),
        pd.read_csv(reviews),
        strategies=metadata["strategies"],
        baseline=metadata["baseline"],
        budgets=metadata["budgets"],
        calendar_timezone=metadata.get("calendar_timezone", "UTC"),
    )
    result["inputs_sha256"] = {
        name: file_sha256(path)
        for name, path in (
            ("cohort", cohort),
            ("rankings", rankings),
            ("reviews", reviews),
            ("freeze", freeze),
        )
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("cohort", "rankings", "reviews", "freeze", "output"):
        parser.add_argument(f"--{argument}", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(evaluate(**vars(args)), indent=2))
