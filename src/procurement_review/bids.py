"""Source-backed bid comparisons, without interpreting opaque API status IDs.

This pure module accepts reviewed facts, not raw KRPP/OCDS status codes. A
``source_check`` is a document-verification lead; even ``review`` is not a
finding of misconduct. Absence of a finding never certifies a clean tender.
Price bases must describe the same quantity, term, tax and unit/total basis.
One case concerns one procurement and one lot/evaluation scope. Adapters must
not combine bids from different rounds merely because their titles match.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Evidence and event timestamps require a timezone")
    return value.astimezone(timezone.utc)


def _key(value: str | None) -> str:
    # Preserve punctuation and internal whitespace: no fuzzy procurement/lot match.
    return unicodedata.normalize("NFKC", value or "").strip().casefold()


@dataclass(frozen=True)
class Evidence:
    source_url: str
    sha256: str
    observed_at: datetime

    def __post_init__(self) -> None:
        parsed = urlparse(self.source_url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("Evidence requires an HTTPS source URL")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", self.sha256):
            raise ValueError("Evidence requires the SHA-256 of the captured source bytes")
        _utc(self.observed_at)


@dataclass(frozen=True)
class PartyIdentity:
    """One explicitly identified party; consortium membership is never inferred."""

    scheme: str
    identifier: str

    def __post_init__(self) -> None:
        if (
            not self.scheme.strip()
            or _key(self.identifier)
            in {
                "",
                "0",
                "none",
                "null",
                "unknown",
                "n/a",
                "nan",
            }
            or set(self.identifier.strip()) == {"0"}
        ):
            raise ValueError("Use a known identifier and scheme, not a name or placeholder")


@dataclass(frozen=True)
class ComparablePrice:
    amount: Decimal
    currency: str
    basis: str
    evidence: Evidence

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal) or not self.amount.is_finite() or self.amount <= 0:
            raise ValueError("A comparable amount must be a positive finite Decimal")
        if not re.fullmatch(r"[A-Z]{3}", self.currency) or not self.basis.strip():
            raise ValueError("Prices require an explicit currency and documented price basis")


@dataclass(frozen=True)
class BidRecord:
    record_id: str
    tender_id: str
    lot_id: str | None
    parties: tuple[PartyIdentity, ...]
    source: Evidence
    price: ComparablePrice | None = None
    eligibility: str = "unknown"
    eligibility_evidence: Evidence | None = None
    submitted_at: datetime | None = None
    rejection_reason: str | None = None
    rejection_evidence: Evidence | None = None
    identity_verified: bool = False
    evaluation_id: str | None = None

    def __post_init__(self) -> None:
        _record_valid(self.record_id, self.tender_id, self.identity_verified, self.parties)
        if self.eligibility not in {"unknown", "qualified", "disqualified", "withdrawn"}:
            raise ValueError(
                "Bid eligibility requires an explicit reviewed meaning, not a status ID"
            )
        if self.eligibility != "unknown" and self.eligibility_evidence is None:
            raise ValueError("Known eligibility requires source evidence")
        if self.rejection_reason and self.rejection_evidence is None:
            raise ValueError("A rejection explanation requires source evidence")
        if self.submitted_at is not None:
            _utc(self.submitted_at)


@dataclass(frozen=True)
class AwardRecord:
    record_id: str
    tender_id: str
    lot_id: str | None
    parties: tuple[PartyIdentity, ...]
    source: Evidence
    price: ComparablePrice | None = None
    status: str = "unknown"
    status_evidence: Evidence | None = None
    awarded_at: datetime | None = None
    identity_verified: bool = False
    evaluation_id: str | None = None

    def __post_init__(self) -> None:
        _record_valid(self.record_id, self.tender_id, self.identity_verified, self.parties)
        if self.status not in {"unknown", "active", "cancelled", "pending", "suspended"}:
            raise ValueError("Award status requires an explicit reviewed meaning, not a status ID")
        if self.status != "unknown" and self.status_evidence is None:
            raise ValueError("Known award status requires source evidence")
        if self.awarded_at is not None:
            _utc(self.awarded_at)


def _record_valid(record_id, tender_id, identity_verified, parties) -> None:
    if not record_id.strip() or not tender_id.strip():
        raise ValueError("Records require a source record ID and explicit tender ID")
    if not isinstance(identity_verified, bool):
        raise ValueError("Identity verification requires a boolean")
    if not isinstance(parties, tuple) or any(not isinstance(p, PartyIdentity) for p in parties):
        raise ValueError("Parties must be a tuple of explicit PartyIdentity objects")


@dataclass(frozen=True)
class BidEvidenceCase:
    tender_id: str
    lot_id: str | None
    bids: tuple[BidRecord, ...]
    awards: tuple[AwardRecord, ...]
    scope_evidence: Evidence
    single_lot_verified: bool = False
    award_criteria: str = "unknown"
    criteria_evidence: Evidence | None = None
    bids_complete: bool = False
    bid_count: int | None = None
    completeness_evidence: Evidence | None = None
    evaluation_id: str | None = None
    evaluation_evidence: Evidence | None = None

    def __post_init__(self) -> None:
        if not self.tender_id.strip():
            raise ValueError("A case requires an explicit procurement ID")
        if not isinstance(self.single_lot_verified, bool) or not isinstance(
            self.bids_complete, bool
        ):
            raise ValueError("Scope and completeness verification require booleans")
        if self.award_criteria not in {"unknown", "lowest_price", "weighted"}:
            raise ValueError("Criteria must have an explicit reviewed meaning")
        if self.award_criteria != "unknown" and self.criteria_evidence is None:
            raise ValueError("Known award criteria require source evidence")
        if self.bid_count is not None and (type(self.bid_count) is not int or self.bid_count < 0):
            raise ValueError("Expected bid count must be a nonnegative integer")
        if self.bids_complete and (self.completeness_evidence is None or self.bid_count is None):
            raise ValueError("Complete capture requires source evidence and the expected bid count")
        if _key(self.evaluation_id) and self.evaluation_evidence is None:
            raise ValueError("A known evaluation round requires source evidence")


@dataclass(frozen=True)
class BidFinding:
    code: str
    screen_status: str
    bid_ids: tuple[str, ...]
    award_ids: tuple[str, ...]
    evidence: tuple[Evidence, ...]
    reasons: tuple[str, ...]
    amount_difference: Decimal | None = None
    currency: str | None = None


@dataclass(frozen=True)
class BidAssessment:
    tender_id: str
    lot_id: str | None
    evaluation_mode: str
    findings: tuple[BidFinding, ...]
    unresolved_reasons: tuple[str, ...]

    @property
    def screen_status(self) -> str:
        statuses = {finding.screen_status for finding in self.findings}
        if "review" in statuses:
            return "review"
        if statuses:
            return "source_check"
        return "unresolved" if self.unresolved_reasons else "no_trigger"


def _evidence(record: BidRecord | AwardRecord) -> tuple[Evidence, ...]:
    parts = [record.source]
    if record.price is not None:
        parts.append(record.price.evidence)
    if isinstance(record, BidRecord):
        parts.extend([record.eligibility_evidence, record.rejection_evidence])
    else:
        parts.append(record.status_evidence)
    return tuple(dict.fromkeys(part for part in parts if part is not None))


def _parties(record: BidRecord | AwardRecord) -> frozenset[tuple[str, str]]:
    if not record.identity_verified:
        return frozenset()
    return frozenset((_key(p.scheme), p.identifier.strip()) for p in record.parties)


def _relation(left, right) -> str:
    a, b = _parties(left), _parties(right)
    if not a or not b or {s for s, _ in a} != {s for s, _ in b}:
        return "unknown"
    if a == b:
        return "same"
    # Partial consortium overlap is not a different, independent bidder.
    return "overlap" if a & b else "different"


def _latest(records: Iterable, cutoff: datetime | None, issues: set[str]) -> list:
    groups: dict[str, list] = {}
    for record in records:
        if cutoff is not None and _utc(record.source.observed_at) > cutoff:
            issues.add("evidence_or_event_after_as_of")
            continue
        groups.setdefault(record.record_id, []).append(record)
    chosen = []
    for versions in groups.values():
        # Select the latest captured record before testing status or enrichment.
        # Downloading an old active award's price schedule later must never
        # override a newer captured cancellation of that same award.
        latest_source = max(_utc(r.source.observed_at) for r in versions)
        versions = [r for r in versions if _utc(r.source.observed_at) == latest_source]
        if cutoff is not None:
            known = [
                r for r in versions if all(_utc(e.observed_at) <= cutoff for e in _evidence(r))
            ]
            if len(known) != len(versions):
                issues.add("evidence_or_event_after_as_of")
            versions = known
        if not versions:
            continue
        newest_time = max(max(_utc(e.observed_at) for e in _evidence(r)) for r in versions)
        newest = {
            r for r in versions if max(_utc(e.observed_at) for e in _evidence(r)) == newest_time
        }
        if len(newest) != 1:
            issues.add("conflicting_record_versions")
        else:
            record = newest.pop()
            event = record.submitted_at if isinstance(record, BidRecord) else record.awarded_at
            if cutoff is not None and event is not None and _utc(event) > cutoff:
                issues.add("evidence_or_event_after_as_of")
            else:
                chosen.append(record)
    return chosen


def assess_bid_evidence(case: BidEvidenceCase, *, as_of: datetime | None = None) -> BidAssessment:
    """Assess a single verified scope; retain gaps rather than infer status meanings.

    ``bids_complete`` means a source establishes the full set of offers for this
    exact evaluation scope, not merely a successful API response. A documented
    rejected low bid and a one-qualified-bid pattern request source checks; neither
    establishes an unjustified rejection. Unknown award status can support only
    the descriptive cheaper-observed-bid check, never an active-award assertion.
    """
    cutoff = _utc(as_of) if as_of is not None else None
    issues: set[str] = set()
    findings: list[BidFinding] = []

    def available(evidence: Evidence | None) -> bool:
        return evidence is not None and (cutoff is None or _utc(evidence.observed_at) <= cutoff)

    def finish() -> BidAssessment:
        return BidAssessment(
            case.tender_id,
            case.lot_id,
            "as_observed" if cutoff else "retrospective",
            tuple(findings),
            tuple(sorted(issues)),
        )

    if not available(case.scope_evidence):
        issues.add("scope_evidence_unavailable_as_of")
        return finish()
    bids = _latest(case.bids, cutoff, issues)
    awards = _latest(case.awards, cutoff, issues)
    if "conflicting_record_versions" in issues:
        return finish()
    records = [*bids, *awards]
    if any(_key(r.tender_id) != _key(case.tender_id) for r in records):
        issues.add("tender_identity_mismatch")
        return finish()
    lots = {_key(r.lot_id) for r in records if _key(r.lot_id)}
    expected_lot = _key(case.lot_id)
    if (expected_lot and lots - {expected_lot}) or len(lots) > 1:
        issues.add("lot_scope_mismatch")
        return finish()
    if (
        not expected_lot or any(not _key(r.lot_id) for r in records)
    ) and not case.single_lot_verified:
        issues.add("unverified_lot_scope")
        return finish()
    if not bids or not awards:
        issues.add("missing_bid_or_award_records")
        return finish()
    rounds = {_key(r.evaluation_id) for r in records if _key(r.evaluation_id)}
    expected_round = _key(case.evaluation_id)
    if len(rounds) > 1 or (expected_round and rounds - {expected_round}):
        issues.add("evaluation_scope_mismatch")
        return finish()
    same_evaluation = (
        bool(expected_round)
        and available(case.evaluation_evidence)
        and all(_key(r.evaluation_id) == expected_round for r in records)
    )
    if not same_evaluation:
        issues.add("evaluation_round_unverified")
    complete = (
        case.bids_complete and available(case.completeness_evidence) and case.bid_count == len(bids)
    )
    if not complete:
        issues.add("complete_bid_census_unverified")
    criterion_known = available(case.criteria_evidence) and case.award_criteria != "unknown"
    if not criterion_known:
        issues.add("award_criteria_unverified")
    usable_awards = [a for a in awards if a.status in {"active", "unknown"}]
    if len(usable_awards) != 1:
        issues.add("active_award_scope_ambiguous")
        return finish()
    award = usable_awards[0]
    if award.status != "active":
        issues.add("active_award_status_unverified")
    for bid in bids:
        relation = _relation(bid, award)
        if relation in {"unknown", "overlap"}:
            issues.add("bidder_identity_or_consortium_ambiguous")
            continue
        if relation == "same" or bid.eligibility == "withdrawn":
            continue
        if bid.submitted_at is not None and award.awarded_at is not None:
            if _utc(bid.submitted_at) > _utc(award.awarded_at):
                issues.add("bid_postdates_award")
                continue
        else:
            issues.add("bid_award_chronology_unverified")
        if bid.price is None or award.price is None:
            issues.add("comparison_price_unverified")
            continue
        if bid.price.currency != award.price.currency or bid.price.basis != award.price.basis:
            issues.add("currency_or_price_basis_mismatch")
            continue
        gap = award.price.amount - bid.price.amount
        if gap <= 0:
            continue
        evidence = [case.scope_evidence, *_evidence(bid), *_evidence(award)]
        reasons = [
            "same_scope_identified_alternative_has_lower_documented_price",
            "not_a_fraud_or_unjustified_rejection_finding",
        ]
        if criterion_known:
            evidence.append(case.criteria_evidence)
        if same_evaluation:
            evidence.append(case.evaluation_evidence)
        else:
            reasons.append("verify_bids_and_award_belong_to_same_evaluation_round")
        if bid.eligibility == "unknown":
            issues.add("bid_eligibility_unverified")
            reasons.append("bid_eligibility_unverified")
        strong = (
            award.status == "active"
            and bid.eligibility == "qualified"
            and criterion_known
            and case.award_criteria == "lowest_price"
            and bid.submitted_at is not None
            and award.awarded_at is not None
            and same_evaluation
        )
        code = "cheaper_qualified_bid" if strong else "cheaper_observed_bid"
        if (
            award.status == "active"
            and bid.eligibility == "disqualified"
            and criterion_known
            and case.award_criteria == "lowest_price"
        ):
            code = "rejected_cheaper_bid"
            reasons.append("verify_rejection_against_published_qualification_requirements")
            if not bid.rejection_reason:
                reasons.append("rejection_explanation_not_captured")
        findings.append(
            BidFinding(
                code,
                "review" if strong else "source_check",
                (bid.record_id,),
                (award.record_id,),
                tuple(dict.fromkeys(evidence)),
                tuple(reasons),
                gap,
                bid.price.currency,
            )
        )
    identities = [_parties(b) for b in bids]
    qualified = [b for b in bids if b.eligibility == "qualified"]
    disqualified = [b for b in bids if b.eligibility == "disqualified"]
    chronology = all(
        b.submitted_at is not None
        and award.awarded_at is not None
        and _utc(b.submitted_at) <= _utc(award.awarded_at)
        for b in bids
    )
    if (
        complete
        and same_evaluation
        and award.status == "active"
        and len(bids) >= 2
        and len(qualified) == 1
        and len(disqualified) == len(bids) - 1
        and all(identities)
        and len(set(identities)) == len(bids)
        and chronology
        and _relation(qualified[0], award) == "same"
        and all(_relation(b, award) == "different" for b in disqualified)
        and all(
            _relation(left, right) == "different"
            for i, left in enumerate(bids)
            for right in bids[i + 1 :]
        )
    ):
        evidence = [
            case.scope_evidence,
            case.completeness_evidence,
            case.evaluation_evidence,
            *_evidence(award),
        ]
        for bid in bids:
            evidence.extend(_evidence(bid))
        findings.append(
            BidFinding(
                "all_but_winner_disqualified",
                "source_check",
                tuple(sorted(b.record_id for b in bids)),
                (award.record_id,),
                tuple(dict.fromkeys(evidence)),
                (
                    "complete_scope_has_one_qualified_bidder_matching_award",
                    "disqualification_pattern_requires_document_review_not_fraud_label",
                ),
            )
        )
    return finish()


def case_from_dict(payload: dict, *, base_path: Path) -> BidEvidenceCase:
    """Load reviewed JSON facts, verifying every linked local source byte hash.

    JSON mirrors the dataclasses. Every evidence object additionally requires
    ``local_path``, resolved relative to ``base_path``. Timestamp strings must
    include their timezone; money should be a decimal string. This validates
    captured content integrity, not the truth of the reviewed assertions or
    whether a document actually came from its declared URL. No status, round,
    eligibility or price-basis meaning is inferred from raw API data.
    """
    import hashlib

    def timestamp(value):
        if not isinstance(value, str):
            raise ValueError("JSON timestamps must be ISO strings with a timezone")
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        _utc(parsed)
        return parsed

    def source(value):
        if not isinstance(value, dict):
            raise ValueError("Each evidence object must name its captured local source")
        expected = {"source_url", "sha256", "observed_at", "local_path"}
        if (
            set(value) != expected
            or not isinstance(value["local_path"], str)
            or not value["local_path"]
        ):
            raise ValueError("Evidence requires source_url, sha256, observed_at and local_path")
        evidence = Evidence(value["source_url"], value["sha256"], timestamp(value["observed_at"]))
        path = (base_path / value["local_path"]).resolve()
        if not path.is_file():
            raise ValueError(f"Captured evidence file is missing: {path}")
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        actual = digest.hexdigest()
        if actual != evidence.sha256.lower():
            raise ValueError(f"Captured evidence SHA-256 mismatch: {path}")
        return evidence

    def monetary(value):
        if value is None:
            return None
        value = dict(value)
        if isinstance(value.get("amount"), (float, bool)):
            raise ValueError("Use a decimal string, not a float or boolean, for amounts")
        value["amount"] = Decimal(value["amount"])
        value["evidence"] = source(value["evidence"])
        return ComparablePrice(**value)

    def record(value, kind):
        value = dict(value)
        value["source"] = source(value["source"])
        value["parties"] = tuple(PartyIdentity(**party) for party in value["parties"])
        if "price" in value:
            value["price"] = monetary(value["price"])
        for name in ("eligibility_evidence", "rejection_evidence", "status_evidence"):
            if value.get(name) is not None:
                value[name] = source(value[name])
        for name in ("submitted_at", "awarded_at"):
            if value.get(name) is not None:
                value[name] = timestamp(value[name])
        return kind(**value)

    try:
        value = dict(payload)
        value["scope_evidence"] = source(value["scope_evidence"])
        for name in ("criteria_evidence", "completeness_evidence", "evaluation_evidence"):
            if value.get(name) is not None:
                value[name] = source(value[name])
        value["bids"] = tuple(record(row, BidRecord) for row in value["bids"])
        value["awards"] = tuple(record(row, AwardRecord) for row in value["awards"])
        return BidEvidenceCase(**value)
    except (KeyError, TypeError, ArithmeticError) as exc:
        raise ValueError(f"Invalid reviewed bid case: {exc}") from exc


def _json_value(value):
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"Unsupported JSON value: {type(value).__name__}")


def main() -> None:
    """Assess a reviewed case, without fetching documents or altering queues."""
    import argparse
    import hashlib
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, required=True)
    parser.add_argument("--as-of", help="Timezone-aware ISO observation cutoff")
    parser.add_argument(
        "--output", type=Path, required=True, help="New JSON file; never overwritten"
    )
    args = parser.parse_args()
    raw = args.case.read_bytes()
    payload = json.loads(raw, parse_float=Decimal)
    case = case_from_dict(payload, base_path=args.case.resolve().parent)
    cutoff = datetime.fromisoformat(args.as_of.replace("Z", "+00:00")) if args.as_of else None
    result = assess_bid_evidence(case, as_of=cutoff)
    # Preserve source inputs even when all comparisons abstain.
    evidence = [
        case.scope_evidence,
        case.criteria_evidence,
        case.completeness_evidence,
        case.evaluation_evidence,
    ]
    for record in (*case.bids, *case.awards):
        evidence.extend(_evidence(record))
    report = {
        "schema_version": 1,
        "case_sha256": hashlib.sha256(raw).hexdigest(),
        "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "as_of": cutoff,
        "evidence_verification": "Local source byte hashes checked; reviewed semantics are assertions, not independently certified.",
        "input_evidence": [asdict(e) for e in dict.fromkeys(e for e in evidence if e is not None)],
        "assessment": {**asdict(result), "screen_status": result.screen_status},
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        json.dump(
            report, handle, ensure_ascii=False, indent=2, allow_nan=False, default=_json_value
        )
        handle.write("\n")
    print(
        f"{result.screen_status}: {len(result.findings)} findings; {len(result.unresolved_reasons)} unresolved checks"
    )


if __name__ == "__main__":
    main()
