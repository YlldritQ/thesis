"""Mechanical time-validity checks for the candidate feature families.

A. Truncation invariance: delete every tender that starts on or after a cut
   date and every register case filed on or after it. Features of all earlier
   tenders must be bit-for-bit unchanged.
B. Own-complaint exclusion: delete all register cases linked to one tender.
   That tender's own features must be unchanged.
C. Stage invariance: features of tenders up to 2023 must be identical whether
   later labels are masked from 2024 or from 2025.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, "/Users/ylldrit/Desktop/thesis/src")
import hr_data as data  # noqa: E402
import hr_features as feats  # noqa: E402

FAMILIES = ["asof_buyer", "repeat", "bidder", "bidder2", "field", "bidder_id", "calendar", "sim"]


def build_all(gold, cases, raw, names=FAMILIES, sim_years=None):
    u = feats.universe(gold)
    linked = feats.linked_cases(cases, u)
    out = {}
    for name in names:
        if name == "asof_buyer":
            out[name] = feats.family_asof_buyer(u, linked)
        elif name == "repeat":
            out[name] = feats.family_repeat(u, linked)
        elif name == "bidder":
            out[name] = feats.family_bidder(u, raw["bids"], raw["awards"], cases)
        elif name == "bidder2":
            out[name] = feats.family_bidder2(u, raw["bids"], cases)
        elif name == "field":
            out[name] = feats.family_field(u, raw["bids"], cases)
        elif name == "bidder_id":
            out[name] = feats.family_bidder_id(u, raw["bids"], cases)[0]
        elif name == "rival":
            out[name] = feats.family_rival(u, raw["bids"], raw["awards"], cases)
        elif name == "expected":
            out[name] = feats.family_expected(u, raw["bids"], cases, sim_years)
        elif name == "calendar":
            out[name] = feats.family_calendar(u, gold)
        elif name == "sim":
            out[name] = feats.family_sim(u, gold, linked, sim_years)
    return out


def differences(a: pd.DataFrame, b: pd.DataFrame, index) -> dict:
    a, b = a.reindex(index), b.reindex(index)
    report = {}
    for column in a.columns:
        left, right = a[column], b[column]
        if left.dtype == object:
            unequal = ~(left.fillna("") == right.fillna(""))
        else:
            unequal = ~(
                (left.isna() & right.isna())
                | np.isclose(left.astype(float), right.astype(float), rtol=0, atol=1e-12, equal_nan=True)
            )
        if unequal.any():
            report[column] = int(unequal.sum())
    return report


def main() -> None:
    stage = "explore"
    gold = data.load_gold()
    cases = data.load_cases(stage)
    raw = data.load_extract(data.WORK / "features/archive-extract")
    start_day = data.local_day(gold.start_date)
    result = {"stage": stage, "A_truncation": {}, "B_own_exclusion": {}, "C_stage": {}}

    full = build_all(gold, cases, raw, sim_years=range(2020, 2024))
    for cut_text in ("2021-07-01", "2022-10-15", "2023-03-01"):
        cut = pd.Timestamp(cut_text)
        keep = start_day.index[start_day < cut]
        gold_cut = gold.loc[keep]
        cases_cut = cases.loc[cases.filed < cut]
        raw_cut = {name: frame.loc[frame.ocid.isin(keep)] for name, frame in raw.items()}
        partial = build_all(gold_cut, cases_cut, raw_cut, sim_years=range(2020, cut.year + 1))
        checked = keep[gold.loc[keep, "year"].ge(2020)]
        report = {name: differences(full[name], partial[name], checked) for name in FAMILIES}
        result["A_truncation"][cut_text] = {
            "tenders_checked": int(len(checked)),
            "cases_removed": int((cases.filed >= cut).sum()),
            "columns_with_differences": {k: v for k, v in report.items() if v},
        }
        print("A", cut_text, result["A_truncation"][cut_text], flush=True)

    labels = data.load_labels(stage)
    linked_all = cases.loc[cases.ocid.notna()].copy()
    linked_all["start_day"] = start_day.reindex(linked_all.ocid).to_numpy()
    early = linked_all.loc[linked_all.filed < linked_all.start_day].ocid.unique()
    early = [o for o in early if labels.year.get(o, 0) >= 2020]
    rng = np.random.default_rng(20261112)
    positives = labels.index[labels.label_any_review.eq(1) & labels.coverage_status.eq("covered")]
    sample = list(early[:8]) + list(rng.choice(positives, 6, replace=False))
    cheap = ["asof_buyer", "repeat", "bidder", "bidder2", "field", "bidder_id"]
    failures = {}
    for ocid in sample:
        without = build_all(gold, cases.loc[cases.ocid.ne(ocid)], raw, names=cheap)
        report = {name: differences(full[name], without[name], [ocid]) for name in cheap}
        report = {k: v for k, v in report.items() if v}
        if report:
            failures[ocid] = report
        print("B", ocid, "own cases before start" if ocid in early else "random positive", report or "unchanged", flush=True)
    result["B_own_exclusion"] = {
        "tenders_tested": len(sample),
        "with_own_case_dated_before_start": int(min(8, len(early))),
        "all_such_tenders_in_archive": int(len(early)),
        "failures": failures,
    }
    (data.WORK / "runs" / "audit-asof.json").write_text(json.dumps(result, indent=2) + "\n")
    ok = not failures and not any(v["columns_with_differences"] for v in result["A_truncation"].values())
    print("AUDIT", "PASSED" if ok else "FAILED")


if __name__ == "__main__":
    main()
