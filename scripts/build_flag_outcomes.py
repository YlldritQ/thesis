"""Compare how often complaints succeed for tenders with and without red flags.

Reads the frozen plan of the flag-first check and its addendum, the decision
categories collected from the register of the Procurement Review Body (OSHP),
and the archive's complaint-to-tender links. Writes one row per complained
tender in coverage, with its red flags and the outcome of its complaints, and
the comparisons the plan names. The output folder must be new.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import fisher_exact

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from procurement_review.oshp_decisions import (  # noqa: E402
    PANEL_ORDER,
    PANEL_ORDER_CATEGORIES,
    SUCCESS,
    categories_change_procedure,
    complaint_result,
    number_key,
    tender_result,
)
from thesis.lineage import file_sha256  # noqa: E402

ADDENDA = ("addendum-2026-12-01.json", "addendum-2026-12-01-b.json", "addendum-2026-12-01-c.json")
# Whether each decision read changed the procedure (addendum c).
REMEDIES = "decision_remedies.csv"
READINGS = "decision_readings.csv"
# Rulings read from a decision by a person or an assistant, where the rules could not.
ADJUDICATION = "decision_adjudication.csv"
NOT_SUCCESSFUL_RULINGS = ("rejected", "dismissed", "withdrawn", "settled_other")
SOURCES = ("pooled", "categories", "pdfs")
STATUS = "complaint_outcomes_not_findings"


def wilson(k: int, n: int, z: float = 1.959963984540054) -> tuple[float | None, float | None]:
    if n == 0:
        return None, None
    share = k / n
    centre = (share + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(share * (1 - share) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return float(max(0.0, centre - half)), float(min(1.0, centre + half))


def share(frame: pd.DataFrame, column: str, result: str = "result") -> dict:
    """Successful share among tenders whose outcome is known."""
    known = frame.loc[frame[result].ne("unknown")]
    k, n = int(known[column].sum()), len(known)
    low, high = wilson(k, n)
    return {
        "tenders": len(frame),
        "known": n,
        "unknown": len(frame) - n,
        "successful": k,
        "share": k / n if n else None,
        "low": low,
        "high": high,
    }


def compare(a: pd.DataFrame, b: pd.DataFrame, column: str, result: str = "result") -> dict:
    first, second = share(a, column, result), share(b, column, result)
    table = [
        [first["successful"], first["known"] - first["successful"]],
        [second["successful"], second["known"] - second["successful"]],
    ]
    odds, p = fisher_exact(table) if first["known"] and second["known"] else (None, None)
    return {
        "group": first,
        "comparison": second,
        "odds_ratio": None if odds is None or not np.isfinite(odds) else float(odds),
        "fisher_p": None if p is None else float(p),
    }


def complaint_outcomes(categories: pd.DataFrame, links: pd.DataFrame) -> pd.DataFrame:
    """One row per registered complaint linked to a tender, with how it ended.

    A category row is matched to a complaint by case number and procurement number.
    Some older rows carry a word such as "Aprovohet" where the case number belongs;
    those are matched by procurement number and the date the complaint was filed.
    """
    categories = categories.assign(
        key=categories["procurement_number"].map(number_key),
        filed_iso=pd.to_datetime(
            categories["filed"], format="%d/%m/%Y", errors="coerce"
        ).dt.strftime("%Y-%m-%d"),
        numbered=categories["case_number"].astype(str).str.fullmatch(r"\d+/\d+"),
    )
    by_case = (
        categories.loc[categories["numbered"]]
        .groupby(["case_number", "key"])["category_id"]
        .agg(lambda s: set(s))
    )
    by_date = (
        categories.loc[~categories["numbered"] & categories["filed_iso"].notna()]
        .groupby(["key", "filed_iso"])["category_id"]
        .agg(lambda s: set(s))
    )
    links = links.loc[links["ocid"].notna()].copy()
    links["key"] = links["tender_id"].map(number_key)
    links["categories"] = [
        by_case.get((case, key), set()) | by_date.get((key, str(filed)[:10]), set())
        for case, key, filed in zip(links["case_number"], links["key"], links["filed_date"])
    ]
    links["result"] = links["categories"].map(complaint_result)
    links["panel_order"] = links["categories"].map(lambda c: bool(c & PANEL_ORDER_CATEGORIES))
    links["changed"] = links["result"].eq("successful") & links["categories"].map(
        categories_change_procedure
    )
    return links


def pdf_outcomes(plan_dir: Path) -> pd.DataFrame:
    """Per tender: how its complaints ended according to the decision PDFs that were read."""
    readings = pd.read_csv(plan_dir / READINGS)
    read = readings.loc[readings["status"].eq("read") & readings["primary"].eq(True)].copy()
    if (plan_dir / ADJUDICATION).is_file():
        ruled = pd.read_csv(plan_dir / ADJUDICATION).set_index("sha256")["outcome"]
        read["outcome"] = read["sha256"].map(ruled).fillna(read["outcome"])
    read["complaint"] = np.select(
        [read["outcome"].isin(SUCCESS), read["outcome"].isin(NOT_SUCCESSFUL_RULINGS)],
        ["successful", "not_successful"],
        "unknown",
    )
    read["panel"] = read["outcome"].isin(PANEL_ORDER)
    remedies = pd.read_csv(plan_dir / REMEDIES).set_index("sha256")["changes_procedure"]
    read["changed"] = read["complaint"].eq("successful") & read["sha256"].map(remedies).eq(True)
    return (
        read.groupby("ocid")
        .agg(
            result_pdfs=("complaint", lambda s: tender_result(list(s))),
            panel_order_pdfs=("panel", "any"),
            changed_pdfs=("changed", "any"),
            decisions_read=("case_number", "nunique"),
        )
        .reset_index()
    )


def before_award(group: pd.DataFrame, plan_dir: Path) -> dict:
    """When the first successful decision read came, against the archive's first award."""
    readings = pd.read_csv(plan_dir / READINGS)
    read = readings.loc[readings["status"].eq("read") & readings["primary"].eq(True)].copy()
    if (plan_dir / ADJUDICATION).is_file():
        ruled = pd.read_csv(plan_dir / ADJUDICATION).set_index("sha256")["outcome"]
        read["outcome"] = read["sha256"].map(ruled).fillna(read["outcome"])
    read = read.loc[read["outcome"].isin(SUCCESS)]
    decided = pd.to_datetime(read["decision_date"], format="%d/%m/%Y", errors="coerce")
    first = decided.groupby(read["ocid"]).min()
    award = pd.to_datetime(group.set_index("ocid")["first_award_date"], errors="coerce")
    award = award.dt.tz_localize(None) if award.dt.tz is not None else award
    when = first.reindex(award.index)
    return {
        "successful_tenders": len(group),
        "decision_before_award": int((when < award).sum()),
        "decision_on_or_after_award": int((when >= award).sum()),
        "no_award_or_no_date": int((when.isna() | award.isna()).sum()),
    }


def build(
    plan_dir: Path, links_path: Path, labels: Path, overview: Path, gold: Path, output: Path
) -> dict:
    if output.exists():
        raise ValueError("Choose a new output folder; published results are never overwritten")
    plan = json.loads((plan_dir / "plan.json").read_text())
    addenda = [json.loads((plan_dir / name).read_text()) for name in ADDENDA]
    if any(a["plan_sha256"] != file_sha256(plan_dir / "plan.json") for a in addenda):
        raise ValueError("An addendum belongs to another plan")
    addendum = addenda[0]
    for name, path in (("overview", overview), ("labels", labels), ("gold", gold)):
        if plan["inputs_sha256"][name] != file_sha256(path):
            raise ValueError(f"The {name} input differs from the one the plan was written for")
    sample = pd.read_csv(plan_dir / "sample.csv")
    if plan["inputs_sha256"]["sample"] != file_sha256(plan_dir / "sample.csv"):
        raise ValueError("The sample differs from the frozen one")
    flags = plan["selection_flags"]
    categories = pd.read_csv(plan_dir / "decision_categories.csv")
    complaints = complaint_outcomes(
        categories,
        pd.read_csv(links_path, usecols=["case_number", "tender_id", "ocid", "filed_date"]),
    )

    register = pd.read_csv(labels, usecols=["ocid", "coverage_status", "registry_case_count"])
    covered = register.loc[
        register["coverage_status"].eq("covered") & register["registry_case_count"].gt(0), ["ocid"]
    ]
    per_tender = complaints.groupby("ocid").agg(
        complaints=("case_number", "nunique"),
        with_category=("result", lambda s: int(s.ne("unknown").sum())),
        result=("result", lambda s: tender_result(list(s))),
        panel_order=("panel_order", "any"),
        changed=("changed", "any"),
    )
    marks = pd.read_csv(overview, usecols=["ocid", *flags, "late_award"])
    tenders = (
        covered.merge(per_tender, on="ocid", how="left")
        .merge(marks, on="ocid", how="left")
        .merge(
            pd.read_parquet(
                gold, columns=["ocid", "year", "estimated_value_eur", "first_award_date"]
            ),
            on="ocid",
            how="left",
        )
    )
    for column in (*flags, "late_award", "panel_order"):
        tenders[column] = tenders[column].astype("boolean").fillna(False).astype(bool)
    tenders["result_categories"] = tenders["result"].fillna("unknown")
    tenders["panel_order_categories"] = tenders["panel_order"]
    tenders["changed_categories"] = tenders["changed"].astype("boolean").fillna(False).astype(bool)
    pdfs = pdf_outcomes(plan_dir)
    tenders = tenders.merge(pdfs, on="ocid", how="left")
    tenders["result_pdfs"] = tenders["result_pdfs"].fillna("unknown")
    tenders["panel_order_pdfs"] = tenders["panel_order_pdfs"].astype("boolean").fillna(False)
    tenders["result"] = [
        tender_result([a, b]) for a, b in zip(tenders["result_categories"], tenders["result_pdfs"])
    ]
    tenders["panel_order"] = tenders["panel_order_categories"] | tenders["panel_order_pdfs"]
    tenders["changed_pdfs"] = tenders["changed_pdfs"].astype("boolean").fillna(False).astype(bool)
    tenders["changed"] = tenders["changed_categories"] | tenders["changed_pdfs"]
    for source in ("categories", "pdfs"):
        tenders[f"successful_{source}"] = tenders[f"result_{source}"].eq("successful")
    tenders["successful"] = tenders["result"].eq("successful")
    tenders["red_flag"] = tenders[flags].any(axis=1)
    tenders["awarded"] = tenders["first_award_date"].notna()
    groups = sample.set_index("ocid")["groups"]
    tenders["groups"] = tenders["ocid"].map(groups).fillna("")

    def in_group(name: str) -> pd.DataFrame:
        return tenders.loc[tenders["groups"].str.split(";").map(lambda g: name in g)]

    flagged, general, bid = (
        in_group("flagged"),
        in_group("control_general"),
        in_group("control_bid"),
    )
    unflagged = tenders.loc[~tenders["red_flag"]]

    def by_source(make, measure: str = "successful") -> dict:
        return {
            source: make(
                measure if source == "pooled" else f"{measure}_{source}",
                "result" if source == "pooled" else f"result_{source}",
            )
            for source in SOURCES
        }

    results = {
        "primary": {
            "flagged_vs_control_general": by_source(
                lambda col, res: compare(flagged, general, col, res)
            ),
        },
        "secondary": {
            "changed_procedure_flagged_vs_control_general": by_source(
                lambda col, res: compare(flagged, general, col, res), "changed"
            ),
            "changed_procedure_expensive_bid_won_vs_control_bid": by_source(
                lambda col, res: compare(flagged.loc[flagged["expensive_bid_won"]], bid, col, res),
                "changed",
            ),
            "changed_procedure_per_flag_vs_control_general": {
                flag: compare(flagged.loc[flagged[flag]], general, "changed")
                for flag in flags
                if flagged[flag].any()
            },
            "panel_order_flagged_vs_control_general": compare(flagged, general, "panel_order"),
            "expensive_bid_won_vs_control_bid": by_source(
                lambda col, res: compare(flagged.loc[flagged["expensive_bid_won"]], bid, col, res)
            ),
            "per_flag_vs_control_general": {
                flag: compare(flagged.loc[flagged[flag]], general, "successful")
                for flag in flags
                if flagged[flag].any()
            },
            "population_per_flag_vs_unflagged": {
                flag: compare(tenders.loc[tenders[flag]], unflagged, "successful")
                for flag in flags
                if tenders[flag].any()
            },
            "population_any_red_flag_vs_unflagged": compare(
                tenders.loc[tenders["red_flag"]], unflagged, "successful"
            ),
            "population_late_award_vs_not": compare(
                tenders.loc[tenders["late_award"]],
                tenders.loc[~tenders["late_award"]],
                "successful",
            ),
            "population_all_complained": share(tenders, "successful"),
        },
        # Added after the first results were seen; not in the plan or its addenda's analysis.
        "post_hoc": {
            "awarded_only_flagged_vs_control_general": {
                measure: compare(
                    flagged.loc[flagged["awarded"]], general.loc[general["awarded"]], measure
                )
                for measure in ("successful", "changed")
            },
            "successful_decision_before_award": {
                name: before_award(group.loc[group["result_pdfs"].eq("successful")], plan_dir)
                for name, group in (
                    ("expensive_bid_won", flagged.loc[flagged["expensive_bid_won"]]),
                    ("control_bid", bid),
                )
            },
        },
        "categories": {
            "rows": len(categories),
            "complaints_linked": int(complaints["case_number"].nunique()),
            "complaints_with_category": int(complaints["result"].ne("unknown").sum()),
            "by_result": complaints["result"].value_counts().to_dict(),
        },
    }
    output.mkdir(parents=True)
    columns = [
        "ocid",
        "groups",
        "year",
        "estimated_value_eur",
        "complaints",
        "with_category",
        "result_categories",
        "result_pdfs",
        "result",
        "successful",
        "panel_order",
        "changed",
        "red_flag",
        *flags,
        "late_award",
    ]
    tenders[columns].sort_values("ocid").to_csv(output / "tenders.csv", index=False)
    manifest = {
        "schema_version": 1,
        "status": STATUS,
        "question": plan["question"],
        "outcomes": addendum["outcomes"],
        "categories": addendum["categories"],
        "interpretation": plan["interpretation"],
        "results": results,
        "plan_sha256": file_sha256(plan_dir / "plan.json"),
        "addenda_sha256": {name: file_sha256(plan_dir / name) for name in ADDENDA},
        "readings_sha256": file_sha256(plan_dir / READINGS),
        "remedies_sha256": file_sha256(plan_dir / REMEDIES),
        **(
            {"adjudication_sha256": file_sha256(plan_dir / ADJUDICATION)}
            if (plan_dir / ADJUDICATION).is_file()
            else {}
        ),
        "decision_categories_sha256": file_sha256(plan_dir / "decision_categories.csv"),
        "links_sha256": file_sha256(links_path),
        "tenders_sha256": file_sha256(output / "tenders.csv"),
    }
    with (output / "manifest.json").open("x") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan-dir", "links", "labels", "overview", "gold", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    manifest = build(args.plan_dir, args.links, args.labels, args.overview, args.gold, args.output)
    print(json.dumps(manifest["results"]["primary"], indent=2))
    print(json.dumps(manifest["results"]["categories"], indent=2))


if __name__ == "__main__":
    main()
