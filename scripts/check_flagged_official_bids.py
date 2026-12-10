"""Check the frozen rule review queue against public KRPP Bid and Award records."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import socket
import tempfile
import time
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from http.client import HTTPSConnection
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPSHandler, Request, build_opener, urlopen

import pandas as pd

from thesis.lineage import file_sha256
from thesis.paths import GOLD_TENDERS

API = "https://ocdskrpp.rks-gov.net/krppAPI"
OCID_PREFIX = "ocds-uhzcmx-"
CALIBRATION = f"{OCID_PREFIX}624-25-933-5-2-1"
REVIEW_THRESHOLD = 0.5
QUEUE_SIZE = 235
MAX_RESPONSE_BYTES = 4_000_000


class IPv4HTTPSConnection(HTTPSConnection):
    """Use IPv4 transport and retain hostname-based TLS verification."""

    def connect(self):
        self._create_connection = self.create_ipv4_connection
        super().connect()

    @staticmethod
    def create_ipv4_connection(address, timeout, source_address=None):
        host, port = address
        addresses = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
        return socket.create_connection(addresses[0][4], timeout, source_address)


class IPv4HTTPSHandler(HTTPSHandler):
    def https_open(self, request):
        return self.do_open(IPv4HTTPSConnection, request)


def json_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def normalized_label(value):
    folded = unicodedata.normalize("NFKD", str(value or "").casefold())
    return "".join(char for char in folded if char.isalnum())


def public_parties(wrappers):
    parties = []
    for wrapper in wrappers:
        if not isinstance(wrapper, dict):
            continue
        party = wrapper.get("party") or {}
        identity = party.get("identity") or {}
        parties.append(
            {
                "party_id": party.get("id"),
                "business_id": identity.get("identificationNumber"),
                "name": party.get("name"),
            }
        )
    return parties


def positive_amount(value):
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    return str(amount) if amount.is_finite() and amount > 0 else None


def normalize_item(tender, endpoint, row, response_hash, url):
    value = row.get("value") or {}
    lot = row.get("tenderLot") or {}
    bid = endpoint == "Bid"
    stated_number = row.get("tenderNumber") or lot.get("tenderNumber")
    stated_title = (row.get("tenderName") or lot.get("tenderName")) if bid else row.get("title")
    expected_number = tender["tender_id"].casefold()
    identity = "unknown"
    if stated_number:
        observed_number = str(stated_number).strip().casefold().removeprefix(OCID_PREFIX)
        identity = "exact_tender_number" if observed_number == expected_number else "mismatch"
    elif stated_title:
        identity = (
            "exact_request_and_matching_title"
            if normalized_label(stated_title) == normalized_label(tender["title"])
            else "unmatched_title"
        )

    status = row.get("bidStatus" if bid else "awardStatus") or {}
    wrappers = [row.get("tenderer")] if bid else row.get("suppliers") or []
    currency = value.get("valueCurrency" if bid else "currency")
    return {
        "ocid": tender["ocid"],
        "endpoint": endpoint,
        "source_url": url,
        "response_sha256": response_hash,
        "item_sha256": digest(json_text(row).encode("utf-8")),
        "record_id": row.get("id" if bid else "uID"),
        "tender_number": stated_number,
        "tender_title": stated_title,
        "identity_basis": identity,
        "lot_id": lot.get("uID") if bid else row.get("lotID"),
        "lot_title": lot.get("lotTitle") if bid else row.get("lotTitle"),
        "amount": positive_amount(value.get("valueAmount" if bid else "amount")),
        "currency": str(currency).strip().upper() if currency else None,
        "status_id": row.get("statusID"),
        "status_code": status.get("code") or row.get("status"),
        "status_title": status.get("title"),
        "record_date": row.get("date"),
        "parties": public_parties(wrappers),
    }


def fetch(tender, endpoint, timeout, ipv4):
    url = f"{API}/{endpoint}?{urlencode({'tenderNumber': tender['tender_id']})}"
    request = Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "Kosovo-procurement-thesis/1.0"},
    )
    open_url = build_opener(IPv4HTTPSHandler()).open if ipv4 else urlopen
    response = {"ocid": tender["ocid"], "endpoint": endpoint, "source_url": url}
    for attempt in (1, 2):
        response.update(
            attempts=attempt,
            retrieved_at=utc_now(),
            http_status=None,
            outcome="error",
            response_sha256=None,
            response_bytes=None,
            record_count=None,
            error=None,
        )
        try:
            with open_url(request, timeout=timeout) as handle:
                response["http_status"] = handle.status
                if handle.geturl() != url:
                    raise ValueError("unexpected redirect from the official endpoint")
                body = handle.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise ValueError("response exceeds size limit")
            response.update(response_sha256=digest(body), response_bytes=len(body))
            rows = json.loads(body)
            if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
                raise ValueError("expected a JSON list of public records")
            records = [
                normalize_item(tender, endpoint, row, response["response_sha256"], url)
                for row in rows
            ]
            response.update(outcome="ok", record_count=len(records))
            return response, records
        except HTTPError as exc:
            response.update(http_status=exc.code, error=f"HTTP {exc.code}")
            if exc.code != 429 and not 500 <= exc.code <= 599:
                break
        except (URLError, TimeoutError, OSError) as exc:
            response["error"] = str(exc)
        except (ValueError, TypeError, AttributeError) as exc:
            response["error"] = str(exc)
            break
        if attempt == 1:
            time.sleep(0.75)
    return response, []


def verified(row):
    return row["identity_basis"] in {"exact_tender_number", "exact_request_and_matching_title"}


def clean_identifier(value):
    candidate = str(value or "").strip().casefold()
    compact = normalized_label(candidate)
    if compact in {"", "na", "none", "null", "unknown", "nan", "missing"} or set(compact) == {"0"}:
        return None
    return candidate


def party_identifiers(row):
    return {
        (field, identifier)
        for party in row["parties"]
        for field in ("party_id", "business_id")
        if (identifier := clean_identifier(party[field])) is not None
    }


def known_distinct_bidders(rows):
    if not rows or any(len(row["parties"]) != 1 for row in rows):
        return None
    counts = set()
    for field in ("business_id", "party_id"):
        identifiers = {clean_identifier(row["parties"][0][field]) for row in rows}
        if None not in identifiers:
            counts.add(len(identifiers))
    return counts.pop() if len(counts) == 1 else None


def comparable_lot(bid, award, tender, award_lot_counts):
    bid_lot = normalized_label(bid["lot_title"])
    award_lot = normalized_label(award["lot_title"])
    if bid_lot and award_lot:
        return bid_lot == award_lot and award_lot_counts[award_lot] == 1
    return tender["snapshot_lots"] == 1 and sum(award_lot_counts.values()) == 1


def summarize(tender, results):
    bid_response, bid_rows = results[(tender["ocid"], "Bid")]
    award_response, award_rows = results[(tender["ocid"], "Award")]
    bids = [row for row in bid_rows if verified(row)]
    awards = [row for row in award_rows if verified(row)]
    known_bidders = known_distinct_bidders(bids) if len(bids) == len(bid_rows) else None
    award_lot_counts = Counter(normalized_label(row["lot_title"]) for row in awards)
    matched_awards = set()
    assessed_awards = set()
    assessed_bids = set()
    comparable_pairs = 0
    lower_pairs = []
    for award_index, award in enumerate(awards):
        status_labels = {
            normalized_label(award[field]) for field in ("status_code", "status_title")
        }
        if status_labels & {"cancelled", "canceled", "unsuccessful", "pending", "withdrawn"}:
            continue
        award_parties = party_identifiers(award)
        for bid_index, bid in enumerate(bids):
            if not comparable_lot(bid, award, tender, award_lot_counts):
                continue
            bid_parties = party_identifiers(bid)
            if award_parties & bid_parties:
                matched_awards.add(award_index)
                assessed_awards.add(award_index)
                assessed_bids.add(bid_index)
                continue
            shared_id_type = {key for key, _ in bid_parties} & {key for key, _ in award_parties}
            if not shared_id_type or bid["currency"] != "EUR" or award["currency"] != "EUR":
                continue
            if not bid["amount"] or not award["amount"]:
                continue
            assessed_awards.add(award_index)
            assessed_bids.add(bid_index)
            comparable_pairs += 1
            gap = Decimal(award["amount"]) - Decimal(bid["amount"])
            if gap > 0:
                lower_pairs.append((gap, bid, award))

    complete = (
        bid_response["outcome"] == "ok"
        and award_response["outcome"] == "ok"
        and len(bids) == len(bid_rows)
        and len(awards) == len(award_rows)
    )
    if lower_pairs:
        outcome = "yes"
        reason = "different_identified_bidder_same_lot_eur"
    elif complete and known_bidders == 1 and awards and len(matched_awards) == len(awards):
        outcome = "no_observed"
        reason = "one_identified_bidder_in_returned_rows_matches_published_awards"
    elif (
        complete
        and comparable_pairs
        and len(assessed_awards) == len(awards)
        and len(assessed_bids) == len(bids)
    ):
        outcome = "no_observed"
        reason = "no_lower_bid_in_comparable_published_rows"
    else:
        outcome = "unknown"
        reason = "missing_response_identity_price_currency_lot_or_award"

    largest_gap, lower_bid, higher_award = max(
        lower_pairs, key=lambda pair: pair[0], default=(None, {}, {})
    )
    return {
        **tender,
        "official_bid_outcome": bid_response["outcome"],
        "official_award_outcome": award_response["outcome"],
        "official_bid_rows": bid_response["record_count"],
        "official_award_rows": award_response["record_count"],
        "identity_verified_bid_rows": len(bids),
        "identity_verified_award_rows": len(awards),
        "official_distinct_identified_bidders": known_bidders,
        "bidder_count_mismatch": known_bidders != tender["snapshot_bidders"]
        if known_bidders is not None
        else None,
        "observed_bidder_matches_award": True if matched_awards else None,
        "assessed_award_rows": len(assessed_awards),
        "assessed_bid_rows": len(assessed_bids),
        "comparable_different_bidder_pairs": comparable_pairs,
        "lower_same_lot_observed_bid": outcome,
        "comparison_basis": reason,
        "largest_observed_gap_eur": str(largest_gap) if largest_gap is not None else None,
        "lower_bid_record_id": lower_bid.get("record_id"),
        "higher_award_record_id": higher_award.get("record_id"),
        "lower_bid_eligibility": "unknown",
    }


def load_queue(snapshot):
    columns = ["ocid", "tender_id", "title", "rule_score", "num_bidders", "num_lots"]
    frame = pd.read_parquet(snapshot, columns=columns)
    flagged = frame["rule_score"].ge(REVIEW_THRESHOLD)
    if flagged.sum() != QUEUE_SIZE:
        raise ValueError(f"expected {QUEUE_SIZE} flagged tenders, got {flagged.sum()}")
    selected = frame.loc[flagged | frame["ocid"].eq(CALIBRATION)].copy()
    if len(selected) != QUEUE_SIZE + 1 or not selected["ocid"].is_unique:
        raise ValueError("expected one additional calibration OCID and unique queue identities")
    expected_ocid = OCID_PREFIX + selected["tender_id"].str.casefold()
    if not selected["ocid"].eq(expected_ocid).fillna(False).all():
        raise ValueError("the queue contains a tender number that does not match its OCID")
    selected["cohort"] = "flagged"
    selected.loc[selected["ocid"].eq(CALIBRATION), "cohort"] = "calibration"
    selected = selected.rename(
        columns={"num_bidders": "snapshot_bidders", "num_lots": "snapshot_lots"}
    )
    for column in ("snapshot_bidders", "snapshot_lots"):
        selected[column] = selected[column].astype(object).where(selected[column].notna(), None)
    return selected.sort_values("ocid").to_dict(orient="records")


def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json_text(row) + "\n")


def read_jsonl(path):
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def write_summary(path, summaries):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(summaries[0]))
        writer.writeheader()
        writer.writerows(summaries)


def flagged_comparisons(summaries):
    return dict(
        Counter(
            row["lower_same_lot_observed_bid"] for row in summaries if row["cohort"] == "flagged"
        )
    )


def recompute_summary(output, queue, snapshot_hash, script_hash, *, retry=None):
    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["snapshot_sha256"] != snapshot_hash:
        raise ValueError("stored observations use a different snapshot")
    for name in ("observations.jsonl", "responses.jsonl"):
        if file_sha256(output / name) != manifest["artifacts_sha256"][name]:
            raise ValueError(f"stored observations failed integrity check: {name}")

    responses = read_jsonl(output / "responses.jsonl")
    results = {(row["ocid"], row["endpoint"]): (row, []) for row in responses}
    expected = {(tender["ocid"], endpoint) for tender in queue for endpoint in ("Bid", "Award")}
    if len(responses) != len(expected) or results.keys() != expected:
        raise ValueError("stored endpoint responses do not match the frozen request set")
    for item in read_jsonl(output / "observations.jsonl"):
        response, items = results[(item["ocid"], item["endpoint"])]
        if item["response_sha256"] != response["response_sha256"]:
            raise ValueError("observation does not match its response hash")
        items.append(item)
    for response, items in results.values():
        if (response["record_count"] or 0) != len(items):
            raise ValueError("stored observations do not match the recorded response count")

    if retry:
        timeout, workers, ipv4 = retry
        tenders = {tender["ocid"]: tender for tender in queue}
        with ThreadPoolExecutor(max_workers=workers) as executor:
            pending = {
                executor.submit(fetch, tenders[ocid], endpoint, timeout, ipv4): (ocid, endpoint)
                for (ocid, endpoint), (response, _) in results.items()
                if response["outcome"] != "ok"
            }
            for future in as_completed(pending):
                key = pending[future]
                previous, _ = results[key]
                response, items = future.result()
                history = previous.pop("retry_history", [])
                response["retry_history"] = [*history, previous]
                results[key] = response, items

    summaries = [summarize(tender, results) for tender in queue]
    with tempfile.TemporaryDirectory(prefix=".summary-", dir=output) as tmp:
        stage = Path(tmp)
        updated = ["summary.csv"]
        if retry:
            responses = [results[key][0] for key in sorted(results)]
            observations = [row for key in sorted(results) for row in results[key][1]]
            write_jsonl(stage / "responses.jsonl", responses)
            write_jsonl(stage / "observations.jsonl", observations)
            manifest["requests"] = dict(Counter(row["outcome"] for row in responses))
            manifest["retry_script_sha256"] = script_hash
            manifest["retried_at_utc"] = utc_now()
            updated.extend(("responses.jsonl", "observations.jsonl"))
        write_summary(stage / "summary.csv", summaries)
        manifest["flagged_lower_observed_bid"] = flagged_comparisons(summaries)
        manifest["summary_script_sha256"] = script_hash
        manifest["summary_recomputed_at_utc"] = utc_now()
        for name in updated:
            manifest["artifacts_sha256"][name] = file_sha256(stage / name)
        staged_manifest = stage / "manifest.json"
        staged_manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        for name in updated:
            os.replace(stage / name, output / name)
        os.replace(staged_manifest, manifest_path)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, default=GOLD_TENDERS)
    parser.add_argument("--workers", type=int, default=6, choices=range(1, 9))
    parser.add_argument("--timeout", type=float, default=16)
    parser.add_argument("--ipv4", action="store_true", help="Use IPv4 when IPv6 is unavailable")
    parser.add_argument(
        "--recompute-summary",
        action="store_true",
        help="Recompute summary.csv from stored observations without making HTTP requests",
    )
    parser.add_argument(
        "--retry-failures", action="store_true", help="Retry only failed stored HTTP requests"
    )
    args = parser.parse_args()
    if not 1 <= args.timeout <= 60:
        parser.error("--timeout must be between 1 and 60 seconds")
    if args.output.exists() and not (args.recompute_summary or args.retry_failures):
        parser.error("--output must be a new directory")

    snapshot_hash = file_sha256(args.snapshot)
    queue = load_queue(args.snapshot)
    if file_sha256(args.snapshot) != snapshot_hash:
        raise RuntimeError("snapshot changed while loading the queue")
    script_hash = file_sha256(Path(__file__))
    if args.recompute_summary or args.retry_failures:
        retry = (args.timeout, args.workers, args.ipv4) if args.retry_failures else None
        manifest = recompute_summary(args.output, queue, snapshot_hash, script_hash, retry=retry)
        print(json.dumps(manifest, indent=2), flush=True)
        return

    started_at = utc_now()
    results = {}
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        pending = {
            executor.submit(fetch, tender, endpoint, args.timeout, args.ipv4): (
                tender["ocid"],
                endpoint,
            )
            for tender in queue
            for endpoint in ("Bid", "Award")
        }
        for completed, future in enumerate(as_completed(pending), start=1):
            results[pending[future]] = future.result()
            if completed % 25 == 0 or completed == len(pending):
                successes = sum(response["outcome"] == "ok" for response, _ in results.values())
                print(
                    f"Processed {completed}/{len(pending)} endpoint requests ({successes} successful)",
                    flush=True,
                )

    summaries = [summarize(tender, results) for tender in queue]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".official-bids-", dir=args.output.parent) as tmp:
        stage = Path(tmp) / "results"
        stage.mkdir()
        responses = [results[key][0] for key in sorted(results)]
        observations = [row for key in sorted(results) for row in results[key][1]]
        write_jsonl(stage / "responses.jsonl", responses)
        write_jsonl(stage / "observations.jsonl", observations)
        write_summary(stage / "summary.csv", summaries)
        manifest = {
            "started_at_utc": started_at,
            "finished_at_utc": utc_now(),
            "snapshot_sha256": snapshot_hash,
            "script_sha256": script_hash,
            "source": "Kosovo Public Procurement Regulatory Commission Bid and Award APIs",
            "source_documentation": "https://ocdskrpp.rks-gov.net/Help",
            "ipv4_only": args.ipv4,
            "selection": {
                "rule_score_at_least": REVIEW_THRESHOLD,
                "flagged_count": QUEUE_SIZE,
                "calibration": CALIBRATION,
            },
            "requests": dict(Counter(row["outcome"] for row in responses)),
            "flagged_lower_observed_bid": flagged_comparisons(summaries),
            "record_limitations": [
                "API results are observed as of collection and may differ from the bundled snapshot.",
                "Published bid amounts do not establish responsiveness or eligibility. Bid status IDs lack documented semantics in the API help.",
                "Different bidder comparisons require matching EUR amounts and a verified common lot or single-lot scope.",
                "Row hashes use sorted compact UTF-8 JSON before field selection. Response hashes use exact response bytes. Raw contact fields are omitted from this evidence.",
            ],
            "artifacts_sha256": {path.name: file_sha256(path) for path in sorted(stage.iterdir())},
        }
        (stage / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        os.rename(stage, args.output)
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    main()
