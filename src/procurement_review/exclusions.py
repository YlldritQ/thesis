"""Evidence-linked exclusion checks, kept separate from anomaly probabilities.

Only explicitly approved, date-verified decisions are eligible. A matching
name is a source-verification lead, never proof of identity or a breach.
Even an exact business identifier produces a review request: applicability,
appeals, and any later suspension of the decision still require checking.
No historical tender is labelled merely because its supplier was excluded.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from urllib.parse import urlparse


def operator_name_key(value: str) -> str:
    """Normalize a complete name, allowing punctuation and legal-suffix variants.

    This does not match substrings, reorder tokens, resolve consortium members,
    or conflate a name with a similar name. The result is only a candidate key.
    """
    value = unicodedata.normalize("NFKD", str(value)).casefold()
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = re.sub(r"[^a-z0-9]+", " ", value).strip()
    value = re.sub(r"\s+", " ", value)
    return re.sub(r"\s+(?:sh p k|shpk|sh a|sha|l l c|llc|b i|bi)$", "", value)


def _source_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.hostname)


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Source observation and as-of times require a timezone.")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class ExclusionDecision:
    """Reviewed source facts, with inclusive calendar dates as printed."""

    decision_id: str
    operator_name: str
    outcome: str
    decision_date: date
    valid_from: date
    valid_until: date
    source_url: str
    observed_at: datetime
    dates_verified: bool = False
    business_id: str = ""
    identifier_scheme: str = ""
    suspended: bool | None = None

    def __post_init__(self) -> None:
        if not self.decision_id.strip() or not _source_url(self.source_url):
            raise ValueError("Exclusions require a decision identifier and HTTPS source URL.")
        if self.valid_until < self.valid_from:
            raise ValueError("An exclusion interval cannot end before it begins.")
        if not isinstance(self.dates_verified, bool) or (
            self.suspended is not None and not isinstance(self.suspended, bool)
        ):
            raise ValueError("Verification and suspension flags require booleans.")
        _utc(self.observed_at)


@dataclass(frozen=True)
class ProcurementParticipation:
    """An operator's documented participation, award or signing on one tender.

    ``procurement_start`` must be the original, verified initiation date, not
    a compiled-record update. ``event_date`` is the actual recorded event,
    not a deadline substituted for an unknown bid-submission date. Explicit
    consortium membership must be established before passing a member here.
    """

    ocid: str
    operator_name: str
    procurement_start: date
    event_date: date
    event_kind: str
    source_url: str
    observed_at: datetime
    dates_verified: bool = False
    business_id: str = ""
    identifier_scheme: str = ""

    def __post_init__(self) -> None:
        if not self.ocid.strip() or not _source_url(self.source_url):
            raise ValueError("Participations require an OCID and HTTPS source URL.")
        if self.event_kind not in {"bid_submission", "award", "contract_signed"}:
            raise ValueError("Use a documented bid submission, award, or signing event.")
        if self.event_date < self.procurement_start:
            raise ValueError("An event cannot precede the procurement's initiation.")
        if not isinstance(self.dates_verified, bool):
            raise ValueError("Verification flags require booleans.")
        _utc(self.observed_at)


@dataclass(frozen=True)
class ExclusionMatch:
    ocid: str
    decision_id: str
    operator_name: str
    event_date: date
    event_kind: str
    valid_from: date
    valid_until: date
    matching_basis: str
    screen_status: str
    reasons: tuple[str, ...]
    decision_source_url: str
    participation_source_url: str
    evidence_observed_at: datetime
    evaluation_mode: str


def exclusion_candidates(
    participations: Iterable[ProcurementParticipation],
    decisions: Iterable[ExclusionDecision],
    *,
    as_of: datetime | None = None,
) -> list[ExclusionMatch]:
    """Return narrowly supported review leads without changing model scores.

    Both the original initiation and documented event must lie inside the
    exclusion interval. This conservative check deliberately abstains on
    procedures already underway before the exclusion. It does not encode
    the evolving legal rules for every procedure or substitute for a review.

    When ``as_of`` is provided, both sources must already have been observed;
    backdated document dates do not make a later download prospectively known.
    Without it the check is explicitly retrospective. Missing verified dates,
    rejected/pending requests, suspended decisions and conflicting identifiers
    cannot produce review leads. Absence of a lead is not a clearance finding.
    """
    cutoff = _utc(as_of) if as_of is not None else None
    versions: dict[str, list[ExclusionDecision]] = {}
    for decision in decisions:
        if cutoff is not None and _utc(decision.observed_at) > cutoff:
            continue
        versions.setdefault(decision.decision_id, []).append(decision)
    latest = []
    for observed in versions.values():
        newest_time = max(_utc(decision.observed_at) for decision in observed)
        newest = {decision for decision in observed if _utc(decision.observed_at) == newest_time}
        # A known later suspension/rejection must suppress an older approval.
        # Simultaneous contradictory records cannot establish the current state.
        if len(newest) == 1:
            latest.append(newest.pop())
    eligible = [
        decision
        for decision in latest
        if decision.outcome == "approved"
        and decision.dates_verified
        and decision.suspended is not True
    ]
    matches = []
    seen = set()
    for participation in participations:
        if not participation.dates_verified:
            continue
        if cutoff is not None and (
            _utc(participation.observed_at) > cutoff or participation.event_date > cutoff.date()
        ):
            continue
        for decision in eligible:
            if not (
                decision.decision_date <= participation.procurement_start
                and decision.valid_from
                <= participation.procurement_start
                <= participation.event_date
                <= decision.valid_until
            ):
                continue
            left_id = participation.business_id.strip()
            right_id = decision.business_id.strip()
            scheme = participation.identifier_scheme.strip().casefold()
            same_scheme = bool(scheme) and scheme == decision.identifier_scheme.strip().casefold()
            comparable_ids = bool(left_id and right_id and same_scheme)
            if comparable_ids and left_id != right_id:
                continue
            identity_match = comparable_ids and left_id == right_id
            name = operator_name_key(participation.operator_name)
            if not identity_match and not (
                name and name == operator_name_key(decision.operator_name)
            ):
                continue
            reasons = ["documented_event_inside_reported_exclusion_interval"]
            if not identity_match:
                reasons.append("operator_identity_requires_verification")
            if decision.suspended is None:
                reasons.append("decision_suspension_status_unverified")
            reasons.append("verify_legal_applicability_and_later_decisions")
            key = (
                participation.ocid,
                decision.decision_id,
                left_id or name,
                participation.event_date,
                participation.event_kind,
            )
            if key in seen:
                continue
            seen.add(key)
            matches.append(
                ExclusionMatch(
                    ocid=participation.ocid,
                    decision_id=decision.decision_id,
                    operator_name=participation.operator_name,
                    event_date=participation.event_date,
                    event_kind=participation.event_kind,
                    valid_from=decision.valid_from,
                    valid_until=decision.valid_until,
                    matching_basis="business_identifier"
                    if identity_match
                    else "normalized_full_name",
                    screen_status="review" if identity_match else "source_check",
                    reasons=tuple(reasons),
                    decision_source_url=decision.source_url,
                    participation_source_url=participation.source_url,
                    evidence_observed_at=max(
                        _utc(decision.observed_at), _utc(participation.observed_at)
                    ),
                    evaluation_mode="as_observed" if cutoff is not None else "retrospective",
                )
            )
    return matches
