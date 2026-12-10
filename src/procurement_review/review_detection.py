"""Evaluate retrieval of registered reviews, irrespective of their outcome.

An unrecorded review is not a finding that a procurement was clean. This
endpoint measures agreement with a specified public register and its coverage.
"""

from __future__ import annotations

import math
import unicodedata

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score


def procurement_key(value: object) -> str:
    """Presentation-only normalization; no guessed spelling or numeric aliases."""
    if not isinstance(value, str):
        return ""
    return "".join(unicodedata.normalize("NFKC", value).split()).casefold()


def link_cases(
    tenders: pd.DataFrame,
    cases: pd.DataFrame,
    *,
    coverage_start: str,
    observed_through: str,
    complete_census: bool,
    identity_bridges: pd.DataFrame | None = None,
    uncertain_ocids: tuple[str, ...] = (),
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Link unique exact procurement IDs, retaining unmatched and ambiguous cases.

    Cases require case_id, tender_id, filed_date, source_url and source_sha256.
    A blank filing date still proves registration in a complete dated export,
    but cannot supply a historical feature. Invalid nonblank dates are errors.
    """
    gold = tenders.set_index("ocid", verify_integrity=True)
    required = {"case_id", "tender_id", "filed_date", "source_url", "source_sha256"}
    if not required.issubset(cases):
        raise ValueError(f"Missing register fields: {sorted(required.difference(cases))}")
    rows = cases.copy()
    if rows.case_id.isna().any() or rows.case_id.astype(str).str.strip().eq("").any():
        raise ValueError("Every registry case requires a stable identifier")
    if rows.case_id.duplicated().any():
        raise ValueError("Repeated cases must be reconciled before linking")
    if (
        ~rows.source_url.fillna("").str.startswith("https://")
        | ~rows.source_sha256.fillna("").str.fullmatch(r"[0-9a-f]{64}")
    ).any():
        raise ValueError("Every case requires source provenance")
    start = pd.Timestamp(coverage_start).normalize()
    cutoff = pd.Timestamp(observed_through).normalize()
    if start > cutoff or start.tzinfo or cutoff.tzinfo:
        raise ValueError("Coverage requires ordered calendar dates")
    supplied_dates = rows.filed_date.fillna("").astype(str).str.strip()
    dates = pd.to_datetime(supplied_dates, format="%Y-%m-%d", errors="coerce")
    if (supplied_dates.ne("") & dates.isna()).any():
        raise ValueError("Invalid filing date")
    if dates.gt(cutoff).any():
        raise ValueError("Case is outside the frozen registry cutoff")
    rows["filed_date"] = dates
    keys = gold.tender_id.map(procurement_key)
    ambiguous = set(keys.loc[keys.duplicated(keep=False) & keys.ne("")])
    unique = keys.loc[keys.ne("") & ~keys.isin(ambiguous)]
    mapping = pd.Series(unique.index, index=unique.to_numpy())
    rows["procurement_key"] = rows.tender_id.map(procurement_key)
    rows["ocid"] = rows.procurement_key.map(mapping)
    rows["match_status"] = np.select(
        [rows.procurement_key.eq(""), rows.procurement_key.isin(ambiguous), rows.ocid.notna()],
        ["missing_identifier", "ambiguous_archive_identifier", "exact"],
        default="not_in_archive",
    )
    if identity_bridges is not None and len(identity_bridges):
        needed = {"case_id", "ocid", "evidence_url", "evidence_sha256", "reason"}
        if not needed.issubset(identity_bridges) or identity_bridges.case_id.duplicated().any():
            raise ValueError("Identity bridges require unique cases and documented evidence")
        for bridge in identity_bridges.to_dict("records"):
            if (
                bridge["case_id"] not in set(rows.case_id)
                or bridge["ocid"] not in gold.index
                or not str(bridge["evidence_url"]).startswith("https://")
                or not pd.Series([bridge["evidence_sha256"]]).str.fullmatch(r"[0-9a-f]{64}").all()
                or not str(bridge["reason"]).strip()
            ):
                raise ValueError("Invalid source-backed identity bridge")
            mask = rows.case_id.eq(bridge["case_id"])
            existing = rows.loc[mask, "ocid"].dropna()
            if len(existing) and not existing.eq(bridge["ocid"]).all():
                raise ValueError("Identity bridge conflicts with exact archive identity")
            rows.loc[mask, "ocid"] = bridge["ocid"]
            rows.loc[mask, "match_status"] = "documented_identity_bridge"
            for field in ("evidence_url", "evidence_sha256", "reason"):
                rows.loc[mask, f"identity_bridge_{field}"] = bridge[field]
    if set(uncertain_ocids).difference(gold.index):
        raise ValueError("Uncertain identities must refer to archived tenders")
    matched = rows.loc[rows.match_status.isin(["exact", "documented_identity_bridge"])]
    grouped = matched.groupby("ocid").agg(
        registry_case_count=("case_id", "size"), first_filed_date=("filed_date", "min")
    )
    labels = gold[["tender_id", "year", "start_date"]].join(grouped)
    labels["registry_case_count"] = labels.registry_case_count.fillna(0).astype(int)
    positive = labels.registry_case_count.gt(0)
    unresolved_identity = labels.index.isin(uncertain_ocids) & ~positive
    archive_start = pd.to_datetime(labels.start_date, utc=True, errors="coerce")
    calendar_day = archive_start.dt.tz_convert("Etc/GMT-1").dt.tz_localize(None).dt.normalize()
    # Calendar-year eligibility is conservative around the register's launch.
    eligible = (
        gold.year.ge(start.year + int(start != pd.Timestamp(start.year, 1, 1)))
        & gold.year.le(cutoff.year)
        & calendar_day.between(start, cutoff)
        & keys.ne("")
        & ~keys.isin(ambiguous)
        & ~unresolved_identity
        & complete_census
    )
    labels["coverage_status"] = np.select(
        [eligible, positive, keys.isin(ambiguous), unresolved_identity],
        [
            "covered",
            "positive_outside_complete_coverage",
            "ambiguous_identifier",
            "unresolved_identity",
        ],
        default="uncovered",
    )
    labels["label_any_review"] = pd.Series(pd.NA, index=gold.index, dtype="Int64")
    labels.loc[eligible, "label_any_review"] = 0
    labels.loc[positive, "label_any_review"] = 1
    labels["filing_precedes_archive_start"] = labels.first_filed_date.lt(calendar_day)
    return labels.reset_index(), rows


def flag_metrics(labels: pd.Series, flags: pd.Series) -> dict:
    """Metrics for a fully observed register endpoint; never fraud accuracy."""
    if not labels.index.is_unique or not flags.index.is_unique:
        raise ValueError("Duplicate tender identifiers")
    if set(labels.index) != set(flags.index):
        raise ValueError("Flags and labels must cover the same population")
    if not labels.isin([0, 1]).all() or labels.isna().any():
        raise ValueError("Only covered, nonmissing registry labels can be evaluated")
    flags = flags.reindex(labels.index)
    if flags.isna().any() or not flags.isin([True, False]).all():
        raise ValueError("Flags must be explicit booleans")
    positive, selected = labels.eq(1), flags.astype(bool)
    found = int((positive & selected).sum())
    n, reviewed, flagged = len(labels), int(positive.sum()), int(selected.sum())
    return {
        "population": n,
        "registered_review_tenders": reviewed,
        "flagged_tenders": flagged,
        "flagged_registered_reviews": found,
        "missed_registered_reviews": reviewed - found,
        "flagged_without_registered_review": flagged - found,
        "workload_fraction": flagged / n if n else None,
        "registered_review_recall": found / reviewed if reviewed else None,
        "registered_review_precision": found / flagged if flagged else None,
        "interpretation": "Registry agreement only; unrecorded review does not establish clean procurement.",
    }


def ranking_metrics(
    labels: pd.Series,
    scores: pd.Series,
    *,
    budgets: tuple[int, ...] = (100, 235),
    fractions: tuple[float, ...] = (0.05, 0.10, 0.20),
) -> dict:
    """Full-cohort retrieval and workload, with deterministic OCID tie-breaking."""
    if set(labels.index) != set(scores.index) or not scores.index.is_unique:
        raise ValueError("Scores must cover the exact evaluation population")
    scores = scores.reindex(labels.index)
    if not np.isfinite(pd.to_numeric(scores, errors="coerce")).all():
        raise ValueError("Scores must be finite for every tender")
    flag_metrics(labels, pd.Series(False, index=labels.index))
    if any(k < 1 for k in budgets) or any(not 0 < q <= 1 for q in fractions):
        raise ValueError("Review budgets must be positive and fractions within (0,1]")
    ordered = pd.DataFrame(
        {"score": scores.to_numpy(), "ocid": scores.index.to_numpy()}
    ).sort_values(["score", "ocid"], ascending=[False, True])
    settings = {f"top_{k}": min(k, len(labels)) for k in budgets}
    settings.update({f"top_{q:g}_fraction": math.ceil(len(labels) * q) for q in fractions})
    result = {}
    for name, size in settings.items():
        flags = pd.Series(labels.index.isin(ordered.ocid.head(size)), index=labels.index)
        result[name] = flag_metrics(labels, flags)
    return {
        "average_precision": float(average_precision_score(labels, scores))
        if labels.eq(1).any()
        else None,
        "budgets": result,
    }


def _positive_ranks(labels: pd.Series, scores: pd.Series) -> np.ndarray:
    """1-based positions of registered-review tenders; ties broken by OCID."""
    flag_metrics(labels, pd.Series(False, index=labels.index))
    if set(labels.index) != set(scores.index) or not scores.index.is_unique:
        raise ValueError("Scores must cover the exact evaluation population")
    scores = scores.reindex(labels.index)
    if not np.isfinite(pd.to_numeric(scores, errors="coerce")).all():
        raise ValueError("Scores must be finite for every tender")
    ordered = pd.DataFrame(
        {"score": scores.to_numpy(), "ocid": labels.index.to_numpy(), "y": labels.to_numpy()}
    ).sort_values(["score", "ocid"], ascending=[False, True], kind="mergesort")
    ranks = np.flatnonzero(ordered.y.to_numpy() == 1) + 1
    if not len(ranks):
        raise ValueError("High-recall metrics require at least one registered review")
    return ranks


def recall_operating_point(labels: pd.Series, scores: pd.Series, target: float) -> dict:
    """Shortest list that retrieves at least ``target`` of the registered reviews."""
    if not 0 < target <= 1:
        raise ValueError("Target recall must lie within (0, 1]")
    ranks = _positive_ranks(labels, scores)
    needed = math.ceil(target * len(ranks))
    flagged = int(ranks[needed - 1])
    return {
        "target_recall": target,
        "flagged_registered_reviews": needed,
        "flagged_tenders": flagged,
        "registered_review_recall": needed / len(ranks),
        "workload_fraction": flagged / len(labels),
        "registered_review_precision": needed / flagged,
    }


def recall_band_workload(
    labels: pd.Series, scores: pd.Series, band: tuple[float, float] = (0.80, 0.95)
) -> float:
    """Mean share of the cohort flagged while recall moves across ``band``.

    The selection scalar of protocol registration-high-recall-v2 (lower is
    better). It equals 0.875 minus the band-averaged work saved over sampling.
    """
    if not 0 < band[0] <= band[1] <= 1:
        raise ValueError("Recall band must be ordered within (0, 1]")
    ranks = _positive_ranks(labels, scores)
    low, high = math.ceil(band[0] * len(ranks)), math.ceil(band[1] * len(ranks))
    return float(ranks[low - 1 : high].mean() / len(labels))


def hits_within(labels: pd.Series, scores: pd.Series, size: int) -> int:
    """Registered reviews among the ``size`` highest-ranked tenders."""
    return int((_positive_ranks(labels, scores) <= size).sum())
