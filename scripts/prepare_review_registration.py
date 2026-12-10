"""Link a verified complete public complaint-register capture to the archive."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from procurement_review.review_detection import link_cases
from thesis.lineage import file_sha256


def run(args: argparse.Namespace) -> dict:
    if args.output.exists():
        raise ValueError("Use a new output directory to preserve previous evidence")
    proof = json.loads(args.census_manifest.read_text())
    if proof.get("complete_census") is not True:
        raise ValueError("Incomplete register captures cannot establish negative registry labels")
    if proof.get("cases_sha256") != file_sha256(args.cases):
        raise ValueError("Case file differs from the verified census")
    source = pd.read_csv(args.cases, dtype=str, keep_default_na=False).rename(
        columns={"registry_case_id": "case_id", "tender_id_printed": "tender_id"}
    )
    gold = pd.read_parquet(args.gold)
    labels, linked = link_cases(
        gold,
        source,
        coverage_start=proof["coverage_start"],
        observed_through=proof["observed_through"],
        complete_census=True,
        identity_bridges=pd.read_csv(args.identity_bridges, keep_default_na=False)
        if args.identity_bridges
        else None,
        uncertain_ocids=tuple(pd.read_csv(args.uncertain_identities).ocid)
        if args.uncertain_identities
        else (),
    )
    args.output.mkdir(parents=True)
    labels.to_csv(args.output / "labels.csv", index=False)
    linked.to_csv(args.output / "linked-cases.csv", index=False)
    summary = {
        "endpoint": "documented_OSHP_complaint_registration_regardless_of_outcome",
        "coverage_start": proof["coverage_start"],
        "observed_through": proof["observed_through"],
        "archive_tenders": len(gold),
        "registry_cases": len(source),
        "case_link_status": {str(k): int(v) for k, v in linked.match_status.value_counts().items()},
        "matched_unique_tenders": int(labels.registry_case_count.gt(0).sum()),
        "archive_coverage_status": {
            str(k): int(v) for k, v in labels.coverage_status.value_counts().items()
        },
        "by_year": {
            str(int(year)): {
                "tenders": len(group),
                "registered_review_tenders": int(group.registry_case_count.gt(0).sum()),
                "covered": int(group.coverage_status.eq("covered").sum()),
                "filing_precedes_archive_start": int(group.filing_precedes_archive_start.sum()),
            }
            for year, group in labels.groupby("year")
        },
        "inputs_sha256": {
            name: file_sha256(getattr(args, name)) for name in ("cases", "census_manifest", "gold")
        },
        "outputs_sha256": {
            name: file_sha256(args.output / name) for name in ("labels.csv", "linked-cases.csv")
        },
        "limitations": [
            "Only the specified public OSHP register; internal reconsiderations, audits and prosecutions are separate sources.",
            "Exact unique tender identifiers only; unresolved aliases and absent tenders remain visible in linked-cases.csv.",
            "No registered complaint is not proof that a tender was clean or did not warrant review.",
            "Compiled archive dates and fields may postdate the complaint; this is retrospective retrieval.",
            "Pre-coverage records can be known positives, but their absence is never a negative label.",
        ],
    }
    for name in ("identity_bridges", "uncertain_identities"):
        if getattr(args, name):
            summary["inputs_sha256"][name] = file_sha256(getattr(args, name))
    (args.output / "coverage.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    )
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cases", "census-manifest", "gold", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--identity-bridges", type=Path)
    parser.add_argument("--uncertain-identities", type=Path)
    print(json.dumps(run(parser.parse_args()), indent=2))
