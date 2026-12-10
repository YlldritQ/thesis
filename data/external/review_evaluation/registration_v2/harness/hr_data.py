"""Frozen inputs, stage masking and raw-record extraction for protocol v2.

Stages (protocol registration-high-recall-v2):
  explore  - labels of tenders with year >= 2024 and register cases filed on or
             after 2024-01-01 are removed before anything else can read them.
  finalist - the same with 2025.
  confirm  - nothing is masked; only the frozen winner may run in this stage.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/Users/ylldrit/Desktop/thesis")
WORK = Path(__file__).resolve().parents[1]
REG = ROOT / "data/external/review_evaluation/registration"
GOLD = ROOT / "data/gold/tender_summary.parquet"
RAW = ROOT / "data/raw/kosovo_ocds.jsonl"
LABELS = REG / "labels.csv"
CASES = REG / "linked-cases.csv"

FROZEN_SHA256 = {
    GOLD: "ca5ac30f2d9882fa2ddc0d1f8afe483cb1223c9177507416ad5c5aad7dad7c4e",
    RAW: "666d239260114464142db43dfb1b85ed5b9cb508406461321859f7b1037122d4",
    LABELS: "b62e6545821fbf966dfac69356fc1f72528d0982c9a2b261802045e1f25c83dc",
    CASES: "a3b38f282ab8445450d0c61b52884a70c0bc4e69c1cf75b18b574cb9e006a948",
}
STAGE_FIRST_MASKED_YEAR = {"explore": 2024, "finalist": 2025, "confirm": None}
GOLD_COLUMNS = [
    "tender_id",
    "title",
    "category",
    "method",
    "method_details",
    "award_criteria",
    "estimated_value_eur",
    "start_date",
    "end_date",
    "release_date",
    "duration_reported_days",
    "procuring_entity_id",
    "procuring_entity_name",
    "num_lots",
    "lots_value_sum",
    "num_bidders",
    "bidder_data_observed",
    "bidder_data_missing",
    "days_tender_open",
    "procedure_subtype",
    "procedure_code",
    "year",
]
_verified: set[Path] = set()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(path: Path) -> Path:
    if path not in _verified:
        if sha256(path) != FROZEN_SHA256[path]:
            raise ValueError(f"{path} differs from the input frozen by protocol v2")
        _verified.add(path)
    return path


def first_masked_year(stage: str):
    if stage not in STAGE_FIRST_MASKED_YEAR:
        raise ValueError(f"Unknown stage {stage!r}")
    return STAGE_FIRST_MASKED_YEAR[stage]


def load_gold(columns=GOLD_COLUMNS) -> pd.DataFrame:
    gold = pd.read_parquet(verify(GOLD), columns=["ocid", *columns])
    return gold.set_index("ocid", verify_integrity=True)


def load_labels(stage: str) -> pd.DataFrame:
    """Published labels with later-year targets and filing dates removed."""
    labels = pd.read_csv(verify(LABELS)).set_index("ocid", verify_integrity=True)
    cutoff = first_masked_year(stage)
    if cutoff is not None:
        masked = labels.year.ge(cutoff) | labels.year.isna()
        labels.loc[masked, "label_any_review"] = np.nan
        labels.loc[masked, "first_filed_date"] = np.nan
        labels.loc[masked, "registry_case_count"] = 0
        labels.loc[masked, "filing_precedes_archive_start"] = False
        labels.loc[masked & labels.coverage_status.eq("covered"), "coverage_status"] = "masked"
        labels.loc[
            masked & labels.coverage_status.eq("positive_outside_complete_coverage"),
            "coverage_status",
        ] = "masked"
    return labels


def load_cases(stage: str) -> pd.DataFrame:
    """Register cases; filings from the first masked year onward are dropped."""
    cases = pd.read_csv(verify(CASES), dtype=str, keep_default_na=False)
    cases["filed"] = pd.to_datetime(cases.filed_date, format="%Y-%m-%d", errors="coerce")
    cases["ocid"] = cases.ocid.replace("", np.nan)
    cutoff = first_masked_year(stage)
    if cutoff is not None:
        cases = cases.loc[cases.filed.lt(pd.Timestamp(year=cutoff, month=1, day=1))]
    return cases.reset_index(drop=True)


def local_day(values: pd.Series) -> pd.Series:
    """Source-local (UTC+01) calendar day as a naive timestamp, as in link_cases."""
    stamps = pd.to_datetime(values, utc=True, errors="coerce", format="ISO8601")
    return stamps.dt.tz_convert("Etc/GMT-1").dt.tz_localize(None).dt.normalize()


def extract_raw(path: Path, destination: Path, *, verify_frozen: bool = True) -> dict:
    """One pass over compiled OCDS records: tenderers, award suppliers and lots.

    Award rows are kept only so that *earlier* tenders can describe an
    operator's past wins; awards of the target tender are never features.
    """
    if verify_frozen:
        verify(path)
    destination.mkdir(parents=True, exist_ok=True)
    bids, awards, lots = [], [], []
    records = 0
    with open(path) as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            records += 1
            ocid = record.get("ocid")
            tender = record.get("tender") or {}
            tenderers = tender.get("tenderers")
            if isinstance(tenderers, list):
                for item in tenderers:
                    bids.append((ocid, str(item.get("id") or ""), item.get("name") or ""))
            seen = set()
            for award in record.get("award") or record.get("awards") or []:
                amount = (award.get("value") or {}).get("amount")
                for supplier in award.get("suppliers") or []:
                    party = supplier.get("party") or supplier
                    identity = party.get("identity") or {}
                    row = (
                        ocid,
                        award.get("uID") or award.get("id") or "",
                        award.get("date") or "",
                        amount,
                        str(party.get("id") or ""),
                        party.get("name") or identity.get("legalName") or "",
                        str(identity.get("identificationNumber") or ""),
                    )
                    if row not in seen:
                        seen.add(row)
                        awards.append(row)
            for lot in tender.get("lots") or []:
                lots.append(
                    (ocid, lot.get("title") or "", (lot.get("value") or {}).get("valueAmount"))
                )
    frames = {
        "bids": pd.DataFrame(bids, columns=["ocid", "tenderer_id", "tenderer_name"]),
        "awards": pd.DataFrame(
            awards,
            columns=[
                "ocid",
                "award_uid",
                "award_date",
                "amount",
                "supplier_id",
                "supplier_name",
                "business_id",
            ],
        ),
        "lots": pd.DataFrame(lots, columns=["ocid", "lot_title", "lot_value"]),
    }
    frames["awards"]["amount"] = pd.to_numeric(frames["awards"]["amount"], errors="coerce")
    frames["lots"]["lot_value"] = pd.to_numeric(frames["lots"]["lot_value"], errors="coerce")
    summary = {"records": records}
    for name, frame in frames.items():
        frame.to_parquet(destination / f"{name}.parquet", index=False)
        summary[name] = len(frame)
    (destination / "extract-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def load_extract(directory: Path) -> dict:
    return {
        name: pd.read_parquet(directory / f"{name}.parquet") for name in ("bids", "awards", "lots")
    }
