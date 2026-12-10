"""Reserve an untouched cohort and reconcile prior, source-scoped outcome evidence.

This does not label an unobserved tender as innocent. A no_found label means a
completed official-register search found no qualifying remedy. Frozen reviews
without structured decision dates retain an any-time endpoint; their dates must
not be invented to turn them into 180-day outcomes.
"""

from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path

import pandas as pd

from thesis.lineage import file_sha256

OFFICIAL_ENDPOINT = "official_corrective_action"
JUDGMENTS = {
    "documented_concern": "verified_remedy",
    "no_issue_observed": "no_found",
    "unresolved": "unresolved",
    "unreviewed": "unresolved",
}
INVENTORY_FIELDS = {
    "judgement",
    "judgment",
    "outcome",
    "judicial_status",
    "price_assessment",
    "timing_assessment",
    "reference_finding",
    "independent_outcome",
    "official_bid_outcome",
    "evidence_disposition",
}


def normalize_id(value: str) -> str:
    return "".join(unicodedata.normalize("NFKC", str(value)).split()).casefold()


def identity_maps(gold: pd.DataFrame) -> tuple[dict[str, str], dict[str, str]]:
    if gold.ocid.duplicated().any() or gold.ocid.eq("").any():
        raise ValueError("Gold OCIDs must be nonempty and unique.")
    keys = gold.tender_id.map(normalize_id)
    if keys.eq("").any() or keys.duplicated().any():
        raise ValueError("Procurement numbers must have unique normalized identities.")
    return dict(zip(keys, gold.ocid)), dict(zip(gold.ocid, keys))


def bind_identity(row: dict, by_number: dict, by_ocid: dict) -> str | None:
    """Accept an exact unique ID only; reject conflicting supplied identities."""
    ocid = str(row.get("ocid", ""))
    number = normalize_id(row.get("tender_id", ""))
    matched = by_number.get(number)
    if ocid in by_ocid:
        if number and by_ocid[ocid] != number:
            raise ValueError(f"Conflicting procurement number and OCID: {ocid}.")
        return ocid
    if matched and ocid and ocid != matched:
        raise ValueError(f"Conflicting supplied OCID for {number}.")
    return matched


def label_available_at(decision_date: str, publication_date: str) -> str:
    """A decision is historically available only when BOTH dates are known."""
    dates = pd.to_datetime(
        [decision_date, publication_date], format="ISO8601", utc=True, errors="coerce"
    )
    return "" if dates.isna().any() else dates.max().isoformat()


def aggregate_outcomes(rows: pd.DataFrame) -> pd.DataFrame:
    """Quarantine contradictory resolved records; never turn unknown into zero."""
    if not set(rows.outcome).issubset({"verified_remedy", "no_found", "unresolved", "conflict"}):
        raise ValueError("Unrecognized outcome state.")
    results = []
    for ocid, group in rows.groupby("ocid", sort=True):
        states = set(group.outcome)
        if {"verified_remedy", "no_found"}.issubset(states) or "conflict" in states:
            outcome = "conflict"
        elif "verified_remedy" in states:
            outcome = "verified_remedy"
        elif "unresolved" in states:
            outcome = "unresolved"
        else:
            outcome = "no_found"
        selected = group.loc[group.outcome.eq(outcome)]
        dates = pd.to_datetime(selected.available_at, format="ISO8601", utc=True, errors="coerce")
        # Positive proof becomes available with the first verified record.
        # A no-found conclusion remains tied to its most recent search.
        available = dates.min() if outcome == "verified_remedy" else dates.max()
        results.append(
            {
                "ocid": ocid,
                "outcome": outcome,
                "label": {"verified_remedy": 1, "no_found": 0}.get(outcome),
                "available_at": "" if pd.isna(available) else available.isoformat(),
                "availability_basis": "recorded_publication_or_conservative_review_freeze",
                "endpoint": "any_published_official_corrective_order_through_prior_audit",
                "source_count": int(group.provenance.nunique()),
                "evidence_urls": " | ".join(sorted(set(group.evidence_urls) - {""})),
                "provenance": json.dumps(sorted(set(group.provenance)), ensure_ascii=False),
                "conflicting_outcomes": " | ".join(sorted(states)) if outcome == "conflict" else "",
            }
        )
    return pd.DataFrame(results)


def reconcile_decisions(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Quarantine conflicts per complaint, preserving mixed panels in one PDF."""
    frame = frame.copy()
    frame["decision_id"] = frame["decision_id"].fillna("")
    conflicting = (
        frame.groupby(["ocid", "evidence_url", "decision_id"])["outcome"].transform("nunique").gt(1)
    )
    return (
        frame.loc[~conflicting].drop_duplicates(
            ["ocid", "evidence_url", "decision_id", "decision_date", "publication_date", "outcome"]
        ),
        frame.loc[conflicting].copy(),
    )


def frozen_metadata(path: Path) -> tuple[str, list[dict]]:
    """Only explicitly declared official outcomes can supply no-found labels."""
    provenance = []
    endpoint = ""
    for meta_path in [
        path.parent / "summary.json",
        path.parent / "study.json",
        path.parent.parent / "study.json",
    ]:
        if not meta_path.exists():
            continue
        meta = json.loads(meta_path.read_text())
        provenance.append({"path": str(meta_path), "sha256": file_sha256(meta_path)})
        declared = meta.get("endpoint", "")
        # The older gate evaluator declared this exact scope before endpoint
        # became a structured field. Do not infer semantics from row text.
        if meta.get("scope") == (
            "Official corrective orders in the checked registry, not verified fraud or true negative labels."
        ):
            declared = OFFICIAL_ENDPOINT
        if declared:
            if endpoint and declared != endpoint:
                raise ValueError(f"Contradictory endpoint declarations for {path}.")
            endpoint = declared
        for key in ("frozen_reviews_sha256", "frozen_new_reviews_sha256"):
            if key in meta and meta[key] != file_sha256(path):
                raise ValueError(f"Frozen review hash mismatch: {path}.")
    return endpoint, provenance


def prepare(
    gold_path: Path,
    study_root: Path,
    output: Path,
    *,
    holdout_year: int,
    review_freeze: str,
    horizon_days: int = 180,
) -> dict:
    gold = pd.read_parquet(gold_path)
    by_number, by_ocid = identity_maps(gold)
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    expected = [
        "holdout-2026.csv",
        "prior-review-inventory.csv",
        "development-outcomes.csv",
        "development-decisions.csv",
        "historical-decisions.csv",
        "outcome-records.csv",
        "decision-conflicts.csv",
        "manifest.json",
    ]
    if any((output / name).exists() for name in expected):
        raise ValueError("Choose an output without an existing reserved study.")
    inputs, inventory, records, decisions, excluded = [], [], [], [], []
    for path in sorted(study_root.rglob("*.csv")):
        if output in path.resolve().parents:
            continue  # Never open a sealed holdout outcome, including its header.
        columns = set(pd.read_csv(path, nrows=0).columns)
        if not (columns & INVENTORY_FIELDS) or not (columns & {"ocid", "tender_id"}):
            continue
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
        source = str(path.relative_to(study_root))
        source_hash = file_sha256(path)
        matched_rows = []
        for number, row in enumerate(frame.to_dict("records"), start=2):
            ocid = bind_identity(row, by_number, by_ocid)
            populated = any(row.get(field, "").strip() for field in INVENTORY_FIELDS)
            if ocid and populated:
                inventory.append(
                    {
                        "ocid": ocid,
                        "source": source,
                        "source_row": number,
                        "source_sha256": source_hash,
                    }
                )
                matched_rows.append((ocid, number, row))
        inputs.append(
            {
                "path": source,
                "sha256": source_hash,
                "rows": len(frame),
                "matched_review_rows": len(matched_rows),
            }
        )
        if "frozen" in path.name and "judgement" in columns:
            endpoint, metadata = frozen_metadata(path)
            inputs[-1]["metadata"] = metadata
            if endpoint != OFFICIAL_ENDPOINT:
                excluded.append({"source": source, "reason": "different_or_undeclared_endpoint"})
                continue
            for ocid, number, row in matched_rows:
                if row["judgement"] not in JUDGMENTS:
                    raise ValueError(f"Unknown frozen judgment in {source}:{number}.")
                outcome = JUDGMENTS[row["judgement"]]
                if outcome != "unresolved" and not row.get("evidence_urls", "").strip():
                    raise ValueError(f"Resolved judgment lacks evidence: {source}:{number}.")
                records.append(
                    {
                        "ocid": ocid,
                        "outcome": outcome,
                        "evidence_urls": row.get("evidence_urls", ""),
                        "available_at": review_freeze,
                        "provenance": f"{source}:{number}@{source_hash}",
                    }
                )
        if {"decision_date", "publication_date", "outcome", "evidence_url"} <= columns:
            for ocid, number, row in matched_rows:
                if row["outcome"] not in {"corrective", "no_corrective"}:
                    continue
                available = label_available_at(row["decision_date"], row["publication_date"])
                direct = bool(row.get("decision_pdf_sha256", "").strip())
                decisions.append(
                    {
                        **row,
                        "ocid": ocid,
                        "available_at": available,
                        "verification": "direct_pdf" if direct else "source_coded_summary",
                        "provenance": f"{source}:{number}@{source_hash}",
                    }
                )
    prior = pd.DataFrame(inventory).drop_duplicates()
    holdout = gold.loc[gold.year.eq(holdout_year), ["ocid", "tender_id", "start_date"]].copy()
    if holdout.empty:
        raise ValueError("Holdout cohort is empty.")
    if set(prior.ocid) & set(holdout.ocid):
        raise ValueError("The reserved cohort contains previously reviewed procurement IDs.")
    holdout["horizon_end"] = pd.to_datetime(holdout.start_date, utc=True) + pd.Timedelta(
        days=horizon_days
    )
    holdout = holdout.sort_values("ocid")
    decision_frame = (
        pd.DataFrame(decisions)
        if decisions
        else pd.DataFrame(
            columns=[
                "ocid",
                "decision_id",
                "evidence_url",
                "outcome",
                "decision_date",
                "publication_date",
                "available_at",
                "verification",
                "provenance",
                "year",
            ]
        )
    )
    decision_conflicts = decision_frame.iloc[:0].copy()
    if not decision_frame.empty:
        # One PDF can contain several complaints with different dispositions.
        # Opposite labels for the SAME complaint are quarantined, not voted on.
        decision_frame, decision_conflicts = reconcile_decisions(decision_frame)
        decision_frame = decision_frame.merge(
            gold[["ocid", "year"]], on="ocid", validate="many_to_one"
        )
        # One rejected complaint never establishes no remedy for the tender.
        # Conflicting decisions are removed before direct proof is aggregated.
        for row in decision_frame.to_dict("records"):
            if (
                row["verification"] == "direct_pdf"
                and row["available_at"]
                and row["outcome"] == "corrective"
            ):
                records.append(
                    {
                        "ocid": row["ocid"],
                        "outcome": "verified_remedy",
                        "evidence_urls": row["evidence_url"],
                        "available_at": row["available_at"],
                        "provenance": row["provenance"],
                    }
                )
    all_records = pd.DataFrame(records)
    aggregated = aggregate_outcomes(all_records).merge(
        gold[["ocid", "tender_id", "year"]], on="ocid", validate="one_to_one"
    )
    development = aggregated.loc[aggregated.year.isin([holdout_year - 2, holdout_year - 1])]
    exports = {
        "holdout-2026.csv": holdout,
        "prior-review-inventory.csv": prior,
        "outcome-records.csv": all_records,
        "development-outcomes.csv": development,
        "historical-decisions.csv": decision_frame,
        "decision-conflicts.csv": decision_conflicts,
        "development-decisions.csv": decision_frame.loc[
            decision_frame.year.isin([holdout_year - 2, holdout_year - 1])
        ],
    }
    for name, data in exports.items():
        data.to_csv(output / name, index=False)
    result = {
        "gold_sha256": file_sha256(gold_path),
        "implementation_sha256": file_sha256(Path(__file__)),
        "holdout_year": holdout_year,
        "holdout_size": len(holdout),
        "horizon_days": horizon_days,
        "primary_budget": 30,
        "secondary_budgets": [15, 60],
        "holdout_endpoint": "Exact official corrective order dated within 180 calendar days inclusive after compiled notice start date; retrospective.",
        "review_freeze": review_freeze,
        "prior_reviewed_unique": int(prior.ocid.nunique()),
        "development_counts": development.outcome.value_counts().to_dict(),
        "training_scope": "Previously selected and audited cases, not a representative random sample. Existing frozen labels have an any-time cutoff, not a reconstructed 180-day horizon. No-found is not absence of fraud. Review freeze is a conservative label availability date, not the source publication date.",
        "inputs": inputs,
        "excluded_frozen_sources": excluded,
        "outputs": {
            name: {"rows": len(data), "sha256": file_sha256(output / name)}
            for name, data in exports.items()
        },
    }
    (output / "manifest.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--study-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--holdout-year", type=int, default=2026)
    parser.add_argument("--review-freeze", default="2026-11-12T00:00:00+00:00")
    args = parser.parse_args()
    summary = prepare(
        args.gold,
        args.study_root,
        args.output,
        holdout_year=args.holdout_year,
        review_freeze=args.review_freeze,
    )
    print(
        json.dumps(
            {
                key: summary[key]
                for key in ["holdout_size", "prior_reviewed_unique", "development_counts"]
            },
            indent=2,
        )
    )
