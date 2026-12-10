"""Inventory exact e-Prokurimi documents for a rule queue or blinded sample.

Run with the project environment and the same --output directory for each
stage: notices, linked, then bodies. The first stage checks exact OCDS B05
links. The second verifies linked B08/B06/B54 notice metadata. The final stage
opens the newest verified B08 PDF and checks the listed B58 download. The
optional evidence stage saves exact public B05, B52, B10 and B54 PDF text for
source adjudication. Outputs are resumable. No outcome labels are assigned.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import threading
import time
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlsplit

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
HOST = "e-prokurimi.rks-gov.net"
PORTAL_PAGE = "dokumentpodacifrm.aspx"
MAX_RESPONSE_BYTES = 12 * 1024 * 1024
RULE_THRESHOLD = 0.5
RETRYABLE = {408, 429, 500, 502, 503, 504}
EVIDENCE_LINK_TYPES = ("B52", "B10", "B54")
FORM_CHECKBOXES = {"\uf054": True, "\uf0a3": False}
METADATA_FIELDS = {
    "Kodi/Numri": "document_number",
    "Lloji i dokumentit*": "document_type",
    "Emërtimi": "title",
    "Lloji i procedurës": "procedure",
    "Vlera e parashikuar": "estimated_value_display",
    "Afati për dorëzimin e ofertave/kërkesës për pjesëmarrje": "submission_deadline",
    "Data e njoftimit": "publication_date",
    "Data e dërgimit": "submission_date",
}
PDF_FIELDS = {
    "award_date": r"Data e dhënies së kontratës\s*:?\s*(\d{1,2}\.\d{1,2}\.\d{4})",
    "offers_received": r"Numri i tenderëve të pranuar\s*:\s*(\d+)",
    "award_value_eur": r"Vlera e përgjithshme e kontratës\s*:?\s*([\d., ]+)\s*EUR",
    "lowest_responsive_offer": (r"Tenderi i përgjegjshëm me çmimin më të ulët\s*:\s*([\d., ]+)"),
    "highest_responsive_offer": (r"Tenderi i përgjegjshëm me çmimin më të lartë\s*:\s*([\d., ]+)"),
}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest_file(path: Path) -> str:
    with path.open("rb") as source:
        digest = hashlib.sha256()
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
        return digest.hexdigest()


def atomic_text(path: Path, text: str) -> None:
    pending = path.with_name(f".{path.name}.tmp")
    pending.write_text(text, encoding="utf-8")
    pending.replace(path)


def write_json(path: Path, value: object) -> None:
    atomic_text(path, json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def safe_portal_url(url: str, *, notice: bool = False) -> bool:
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.netloc.casefold() != HOST
        or not parts.path.casefold().startswith("/spin_prod/")
    ):
        return False
    if notice:
        ids = parse_qs(parts.query).get("id", [])
        return (
            parts.path.rsplit("/", 1)[-1].casefold() == PORTAL_PAGE
            and len(ids) == 1
            and ids[0].isascii()
            and ids[0].isdigit()
        )
    return True


def normalized_id(value: str) -> str:
    return "".join(unicodedata.normalize("NFKC", value).split()).casefold()


class NoticeHTML(HTMLParser):
    """Keep document metadata and document controls, not contact details or HTML."""

    def __init__(self, url: str) -> None:
        super().__init__()
        self.url = url
        self.rows: list[list[str]] = []
        self.anchor: tuple[dict[str, str | None], list[str]] | None = None
        self.metadata: dict[str, str] = {}
        self.links: dict[str, dict[str, str]] = {}
        self.hidden: dict[str, str] = {}
        self.controls: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        properties = dict(attrs)
        if tag == "tr":
            self.rows.append([])
        elif tag == "a":
            self.anchor = (properties, [])
        elif tag == "input" and properties.get("type") == "hidden":
            name = properties.get("name") or ""
            if name.startswith("__"):
                self.hidden[name] = properties.get("value") or ""

    def handle_data(self, data: str) -> None:
        if self.anchor:
            self.anchor[1].append(data)
        for row in self.rows:
            row.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "tr" and self.rows:
            row = " ".join(" ".join(self.rows.pop()).split())
            for label, key in METADATA_FIELDS.items():
                if row.startswith(f"{label} "):
                    value = row[len(label) :].strip()
                    if key not in self.metadata or len(value) < len(self.metadata[key]):
                        self.metadata[key] = value
                    break
        elif tag == "a" and self.anchor:
            properties, pieces = self.anchor
            self.anchor = None
            label = " ".join(" ".join(pieces).split())
            href = properties.get("href") or ""
            ident = properties.get("id") or ""
            control = re.search(r'WebForm_PostBackOptions\("([^"]+)"', href)
            if control and "uiOpenDocumentPdf" in ident:
                if "uiDocumentCtl_uiOpenDocumentPdf_5" in ident:
                    self.controls["notice_pdf"] = control.group(1)
                elif (
                    ident == "uiDokumentPodaci_uiDocumentCtl_uiOpenDocumentPdf"
                    and label.casefold() == "shqip"
                    and (properties.get("title") or "").casefold() == "pdf"
                    and control.group(1) == "uiDokumentPodaci$uiDocumentCtl$uiOpenDocumentPdf"
                ):
                    self.controls.setdefault("notice_pdf", control.group(1))
                elif "uiOdlukaOdabirCtl_uiOpenDocumentPdf" in ident:
                    self.controls.setdefault("decision_pdf", control.group(1))
                    if ident.endswith("_5"):
                        self.controls["decision_pdf"] = control.group(1)
            code = re.match(r"^(B\d{2})\b", label)
            if code:
                linked_url = urljoin(self.url, href)
                if safe_portal_url(linked_url, notice=True):
                    self.links.setdefault(linked_url, {"type": code.group(1), "url": linked_url})


class PortalClient:
    def __init__(self, timeout: float, requests_per_second: float) -> None:
        self.timeout = timeout
        self.interval = 1 / requests_per_second
        self.next_request = 0.0
        self.lock = threading.Lock()
        self.local = threading.local()

    def throttle(self) -> None:
        with self.lock:
            instant = time.monotonic()
            scheduled = max(instant, self.next_request)
            self.next_request = scheduled + self.interval
        if scheduled > instant:
            time.sleep(scheduled - instant)

    def session(self) -> requests.Session:
        if not hasattr(self.local, "session"):
            session = requests.Session()
            session.headers["User-Agent"] = "Mozilla/5.0 (UBT thesis public document check)"
            self.local.session = session
        return self.local.session

    def request(
        self,
        url: str,
        *,
        data: dict[str, str] | None = None,
        referer: str | None = None,
    ) -> tuple[dict[str, object], bytes]:
        observed: dict[str, object] = {"url": url, "checked_at": now()}
        current = url
        for _ in range(4):
            if not safe_portal_url(current):
                return {**observed, "status": "unsupported_redirect"}, b""
            if "formsauthloginfrm.aspx" in urlsplit(current).path.casefold():
                return {**observed, "status": "sign_in_required", "final_url": current}, b""
            self.throttle()
            try:
                with self.session().request(
                    "POST" if data is not None else "GET",
                    current,
                    data=data,
                    headers={"Referer": referer} if referer else None,
                    timeout=(self.timeout, self.timeout),
                    allow_redirects=False,
                    stream=True,
                ) as response:
                    observed.update(http_status=response.status_code, final_url=response.url)
                    if response.is_redirect:
                        current = urljoin(current, response.headers["Location"])
                        data = None
                        continue
                    if response.status_code != 200:
                        return {**observed, "status": "http_error"}, b""
                    payload = bytearray()
                    for chunk in response.iter_content(64 * 1024):
                        payload.extend(chunk)
                        if len(payload) > MAX_RESPONSE_BYTES:
                            return {**observed, "status": "size_limit"}, b""
                    content = bytes(payload)
                    observed.update(
                        content_type=response.headers.get("Content-Type", ""),
                        bytes=len(content),
                        sha256=hashlib.sha256(content).hexdigest(),
                    )
                    return {**observed, "status": "received"}, content
            except requests.Timeout:
                return {**observed, "status": "timeout"}, b""
            except requests.RequestException as error:
                return {**observed, "status": "network_error", "error": type(error).__name__}, b""
        return {**observed, "status": "redirect_limit"}, b""

    def get(self, url: str) -> tuple[dict[str, object], bytes]:
        observations = []
        for attempt in range(2):
            observation, content = self.request(url)
            observations.append(observation)
            retryable = observation["status"] in {"timeout", "network_error"} or (
                observation.get("http_status") in RETRYABLE
            )
            if not retryable or attempt == 1:
                return {**observation, "attempts": observations}, content
            time.sleep(2 if observation.get("http_status") == 429 else 0.5)
        raise AssertionError("request did not run")


def fetch_notice(
    client: PortalClient, url: str, tender_id: str, expected_type: str
) -> tuple[dict[str, object], NoticeHTML | None]:
    if not url:
        return {"url": url, "status": "missing_published_url"}, None
    if not safe_portal_url(url, notice=True):
        parts = urlsplit(url)
        document_ids = parse_qs(parts.query, keep_blank_values=True).get("id", [])
        if (
            safe_portal_url(url)
            and parts.path.rsplit("/", 1)[-1].casefold() == PORTAL_PAGE
            and not any(document_ids)
        ):
            return {"url": url, "status": "published_url_missing_document_id"}, None
        return {"url": url, "status": "unsupported_published_url"}, None
    observation, content = client.get(url)
    if observation["status"] != "received":
        return observation, None
    parser = NoticeHTML(str(observation["final_url"]))
    parser.feed(content.decode("utf-8-sig", errors="replace"))
    number = parser.metadata.get("document_number", "")
    document = re.fullmatch(r"\d{4}/(.+)/(B\d{2})(?:-[\w-]+)?", number, re.IGNORECASE)
    observation["metadata"] = parser.metadata
    if not document:
        return {**observation, "status": "unrecognized_notice"}, None
    observed_tender_id, observed_type = document.groups()
    observation["observed_tender_id"] = observed_tender_id
    observation["observed_type"] = observed_type.upper()
    if normalized_id(tender_id) != normalized_id(observed_tender_id):
        return {**observation, "status": "tender_id_mismatch"}, None
    if observed_type.upper() != expected_type:
        return {**observation, "status": "document_type_mismatch"}, None
    observation["related_notices"] = list(parser.links.values())
    observation["b58_attachment_listed"] = "decision_pdf" in parser.controls
    return {**observation, "status": "matched"}, parser


def open_public_pdf(
    client: PortalClient, parser: NoticeHTML, control: str
) -> tuple[dict[str, object], bytes]:
    """Use only the normal document control on the matched notice."""
    if control not in parser.controls or "__VIEWSTATE" not in parser.hidden:
        return {"source_notice_url": parser.url, "status": "pdf_control_not_listed"}, b""
    fields = {
        **parser.hidden,
        "__EVENTTARGET": parser.controls[control],
        "__EVENTARGUMENT": "",
    }
    observed, body = client.request(parser.url, data=fields, referer=parser.url)
    observed["source_notice_url"] = parser.url
    if observed["status"] == "received" and not body.startswith(b"%PDF-"):
        target = re.search(
            r"window\.open\('([^']*DocumentForDisposition(?:Private)?Frm\.aspx[^']*)'",
            body.decode("utf-8", errors="replace"),
        )
        if not target:
            return {**observed, "status": "download_link_not_returned"}, b""
        download_url = urljoin(parser.url, target.group(1))
        observed, body = client.request(download_url, referer=parser.url)
        observed["source_notice_url"] = parser.url
    if observed["status"] != "received":
        return observed, b""
    if not body.startswith(b"%PDF-"):
        return {**observed, "status": "non_pdf_response"}, b""
    return {**observed, "status": "pdf_accessible"}, body


def parse_pdf_amount(value: str) -> str | None:
    """Return an exact decimal when decimal and thousands separators are clear."""
    value = re.sub(r"\s+", "", value)
    if re.fullmatch(r"\d+(?:[.,]\d{2})?", value):
        return str(Decimal(value.replace(",", ".")))
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+\.\d{2}", value):
        return str(Decimal(value.replace(",", "")))
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d{2}", value):
        return str(Decimal(value.replace(".", "").replace(",", ".")))
    return None


def b08_fields(text: str) -> list[dict[str, object]]:
    """Keep repeated Section IV fields by lot. The bid range is responsive-only."""
    text = text.replace("\f", "\n")
    sections = re.split(r"(?im)^[ \t]*Nr\. i pjesës:[ \t]*([^\n]*)\n", text)
    records = [(None, text)] if len(sections) == 1 else list(zip(sections[1::2], sections[2::2]))
    extracted = []
    for lot, section in records:
        fields: dict[str, object] = {"lot_display": lot.strip() if lot else None}
        for key, pattern in PDF_FIELDS.items():
            match = re.search(pattern, section, flags=re.IGNORECASE)
            if not match:
                continue
            value = match.group(1).strip()
            if key == "offers_received":
                fields[key] = int(value)
            elif key == "award_date":
                fields[key] = value
            else:
                fields[f"{key}_display"] = value
                fields[key] = parse_pdf_amount(value)
        if len(fields) > 1:
            extracted.append(fields)
    return extracted


def pdf_text(observation: dict, body: bytes) -> tuple[dict, str]:
    if not body:
        return observation, ""
    try:
        parsed = subprocess.run(
            ["pdftotext", "-layout", "-", "-"],
            input=body,
            capture_output=True,
            timeout=15,
            check=True,
        ).stdout.decode("utf-8", errors="replace")
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        return {**observation, "status": "pdf_text_error", "error": type(error).__name__}, ""
    if not parsed.strip():
        return {**observation, "status": "pdf_no_text_layer"}, ""
    return {**observation, "status": "pdf_text_read"}, parsed


def pdf_fields(observation: dict, body: bytes, tender_id: str) -> dict:
    observation, parsed = pdf_text(observation, body)
    if not parsed:
        return observation
    if normalized_id(tender_id) not in normalized_id(parsed):
        return {**observation, "status": "pdf_tender_id_unconfirmed"}
    fields = b08_fields(parsed)
    if not fields:
        return {**observation, "status": "pdf_fields_unrecognized"}
    return {**observation, "status": "structured_fields_read", "lots": fields}


def exact_pdf_tender_id(text: str, tender_id: str) -> bool:
    """Allow layout whitespace, while excluding substrings of another identifier."""
    parts = unicodedata.normalize("NFKC", tender_id).casefold().split()
    if not parts:
        return False
    identifier = r"\s+".join(map(re.escape, parts))
    return bool(
        re.search(
            rf"(?<![\w/-]){identifier}(?![\w/-])",
            unicodedata.normalize("NFKC", text).casefold(),
        )
    )


def framework_checkbox(text: str) -> bool | None:
    """Read the printed form control and leave unfamiliar layouts unresolved."""
    label = r"(?im)^\s*Krijimin e kontratës publike kornizë"
    glyphs = "".join(FORM_CHECKBOXES)
    yes_no = re.search(
        rf"{label}[ \t]*:[ \t]*Po[ \t]*([{glyphs}])[ \t]+Jo[ \t]*([{glyphs}])",
        text,
    )
    if yes_no:
        yes, no = map(FORM_CHECKBOXES.__getitem__, yes_no.groups())
        return yes if yes != no else None
    single = re.search(rf"{label}[ \t]*\n[ \t]*([{glyphs}])[ \t]*(?:\n|$)", text)
    return FORM_CHECKBOXES[single[1]] if single else None


def _b52_printed_groups(text: str) -> list[tuple[str | None, str | None, str]]:
    """Keep the sections as printed. A group number need not be a lot number."""
    text = text.replace("\f", "\n")
    sections = re.split(r"(?im)^[ \t]*Grupi No\.[ \t]*:[ \t]*([^\n]+)\n", text)
    records = [(None, text)] if len(sections) == 1 else zip(sections[1::2], sections[2::2])
    groups = []
    for number, section in records:
        title = re.search(
            r"(?im)^[ \t]*Grupi:[ \t]*([^\n]+(?:\n(?![ \t]*(?:Data e|Numri i|Emri zyrtar|IV\.))[^\n]+)*)",
            section,
        )
        groups.append(
            (
                number.strip() if number else None,
                " ".join(title[1].split()) if title else None,
                section,
            )
        )
    return groups


def b52_lot_amounts(text: str) -> list[dict[str, str | None]]:
    """Keep each printed group and price."""
    lots = []
    for number, title, section in _b52_printed_groups(text):
        amounts = re.findall(PDF_FIELDS["award_value_eur"], section, flags=re.IGNORECASE)
        if len(amounts) == 1:
            amount = amounts[0].strip()
            lots.append(
                {
                    "group_number": number,
                    "group_title": title,
                    "award_value_eur_display": amount,
                    "award_value_eur": parse_pdf_amount(amount),
                }
            )
    return lots


def b52_offer_counts(text: str) -> list[dict[str, str | int | None]]:
    """Keep explicit, internally consistent counts without inferring their scope."""
    counts = []
    for number, title, section in _b52_printed_groups(text):
        received = re.findall(
            r"(?im)^[ \t]*Numri i tenderëve t[eë] pranuar[ \t]*:[ \t]*(\d+)[ \t]*$",
            section,
        )
        responsive = re.findall(
            r"(?im)^[ \t]*Numri i tenderëve t[eë] përgjegjshëm[ \t]*:[ \t]*(\d+)[ \t]*$",
            section,
        )
        if len(received) != 1 or len(responsive) != 1:
            continue
        received_count, responsive_count = int(received[0]), int(responsive[0])
        if responsive_count <= received_count:
            counts.append(
                {
                    "group_number": number,
                    "group_title": title,
                    "offers_received": received_count,
                    "responsive_offers": responsive_count,
                }
            )
    return counts


def publication_date(notice: dict) -> datetime:
    try:
        return datetime.strptime(notice.get("metadata", {}).get("publication_date", ""), "%d.%m.%Y")
    except ValueError:
        return datetime.min


def open_evidence(client: PortalClient, notice: dict, parser: NoticeHTML, tender_id: str) -> dict:
    observed, body = open_public_pdf(client, parser, "notice_pdf")
    observed, text = pdf_text(observed, body)
    exact = bool(text) and exact_pdf_tender_id(text, tender_id)
    if text and not exact:
        observed["status"] = "pdf_tender_id_unconfirmed"
    code = notice["observed_type"]
    result = {
        **observed,
        "type": code,
        "url": parser.url,
        "metadata": notice["metadata"],
        "exact": exact,
        "text": text if exact else "",
    }
    if exact and code in {"B05", "B52"}:
        result["framework"] = framework_checkbox(text)
    if exact and code == "B52":
        result["amount_lots"] = b52_lot_amounts(text)
    return result


def check_evidence(client: PortalClient, case: dict) -> dict:
    tender_id = case["tender_id"]
    b05_url = case["b05"]["url"]
    b05, parser = fetch_notice(client, b05_url, tender_id, "B05")
    if parser is None:
        return {"evidence": [{**b05, "type": "B05", "exact": False}], "evidence_links": []}

    documents = [open_evidence(client, b05, parser, tender_id)]
    links = []
    for code in EVIDENCE_LINK_TYPES:
        matches = []
        for link in b05["related_notices"]:
            if link["type"] != code:
                continue
            notice, linked_parser = fetch_notice(client, link["url"], tender_id, code)
            links.append({**notice, "type": code})
            if linked_parser is not None:
                matches.append((notice, linked_parser))
        latest = max((publication_date(notice) for notice, _ in matches), default=datetime.min)
        for notice, linked_parser in matches:
            # Separate B52 notices can sign different lots on different days.
            # Keep same-day or undated corrections without asserting their order.
            if code == "B52" or publication_date(notice) in {latest, datetime.min}:
                documents.append(open_evidence(client, notice, linked_parser, tender_id))
    return {"evidence": documents, "evidence_links": links}


def pdf_pending(observation: dict) -> bool:
    if not observation:
        return True
    return observation["status"] in {
        "timeout",
        "network_error",
        "download_link_not_returned",
        "non_pdf_response",
    } or (observation["status"] == "http_error" and observation.get("http_status") in RETRYABLE)


def check_bodies(client: PortalClient, case: dict) -> dict:
    award_notices = [
        doc
        for doc in case.get("linked_notices", [])
        if doc["linked_type"] == "B08" and doc["status"] == "matched"
    ]
    if award_notices:
        latest = max(award_notices, key=publication_date)
        notice, parser = fetch_notice(client, latest["url"], case["tender_id"], "B08")
    else:
        notice, parser = fetch_notice(client, case["b05"]["url"], case["tender_id"], "B05")
    award = case.get("b08_pdf", {})
    decision = case.get("b58_pdf", {})
    if parser is None:
        missing = {"source_notice_url": notice["url"], "status": notice["status"]}
        return {
            **case,
            "b08_pdf": missing if pdf_pending(award) else award,
            "b58_pdf": missing if pdf_pending(decision) else decision,
        }
    if pdf_pending(award):
        if award_notices:
            observed, payload = open_public_pdf(client, parser, "notice_pdf")
            award = pdf_fields(observed, payload, case["tender_id"])
        else:
            award = {"status": "no_matched_b08_notice"}
    if pdf_pending(decision):
        decision, _ = open_public_pdf(client, parser, "decision_pdf")
    return {**case, "b08_pdf": award, "b58_pdf": decision}


def load_queue(gold: Path, raw: Path) -> list[dict[str, object]]:
    columns = ["ocid", "tender_id", "rule_score"]
    frame = pd.read_parquet(gold, columns=columns)
    flagged = frame.loc[frame["rule_score"].ge(RULE_THRESHOLD)].sort_values("ocid")
    if flagged.empty or flagged[columns].isna().any().any() or flagged["ocid"].duplicated().any():
        raise ValueError("The score queue needs unique OCIDs and nonempty tender IDs.")
    rows = flagged.to_dict("records")
    remaining = {row["ocid"]: row for row in rows}
    with gzip.open(raw, "rt", encoding="utf-8") as source:
        for line in source:
            release = json.loads(line)
            row = remaining.pop(release.get("ocid"), None)
            if row is not None:
                docs = release.get("tender", {}).get("documents") or []
                row["published_notice_urls"] = [
                    str(doc.get("url") or "").strip()
                    for doc in docs
                    if doc.get("documentType") == "tenderNotice"
                ]
                if not remaining:
                    break
    return rows


def load_blinded_queue(reviewer: Path, raw: Path) -> list[dict[str, object]]:
    """Resolve procurement numbers from the source without reading any scores."""
    with reviewer.open(newline="", encoding="utf-8") as source:
        rows = [
            {
                "review_id": row["review_id"],
                "ocid": row["ocid"],
                "published_notice_urls": [row["source_document_url"]],
            }
            for row in csv.DictReader(source)
        ]
    if not rows or any(not row[key] for row in rows for key in ("ocid", "review_id")):
        raise ValueError("The blinded packet must contain OCIDs and review IDs.")
    if any(len({row[key] for row in rows}) != len(rows) for key in ("ocid", "review_id")):
        raise ValueError("The blinded packet must have unique OCIDs and review IDs.")
    remaining = {row["ocid"]: row for row in rows}
    with gzip.open(raw, "rt", encoding="utf-8") as source:
        for line in source:
            release = json.loads(line)
            row = remaining.get(release.get("ocid"))
            if row is not None:
                tender_id = (release.get("tender") or {}).get("id")
                if isinstance(tender_id, str) and tender_id.strip():
                    row["tender_id"] = tender_id
                    remaining.pop(row["ocid"])
            if not remaining:
                break
    if remaining:
        raise ValueError(f"No source procurement number for {len(remaining)} blinded cases.")
    return rows


def case_checkpoint(output: Path, row: dict, folder: str = "checkpoints") -> Path:
    digest = hashlib.sha256(row["ocid"].encode()).hexdigest()
    return output / folder / f"{digest}.json"


def read_cases(output: Path, queue: list[dict]) -> list[dict]:
    cases = []
    for row in queue:
        checkpoint = case_checkpoint(output, row)
        cases.append(
            json.loads(checkpoint.read_text(encoding="utf-8")) if checkpoint.exists() else row
        )
    return cases


def materialize_evidence(output: Path, queue: list[dict]) -> None:
    rows = []
    for case in read_cases(output, queue):
        checkpoint = case_checkpoint(output, case, "evidence-checkpoints")
        evidence = (
            json.loads(checkpoint.read_text(encoding="utf-8"))
            if checkpoint.exists()
            else {"evidence": [], "evidence_links": []}
        )
        # Existing checkpoints can supply the counts without another download.
        for document in evidence["evidence"]:
            if document["type"] == "B52" and document["exact"]:
                document["offer_counts_by_group"] = b52_offer_counts(document["text"])
        row = {key: case[key] for key in ("review_id", "ocid", "tender_id") if key in case}
        row["b05_status"] = case.get("b05", {}).get("status", "not_attempted")
        row["b08_pdf"] = case.get("b08_pdf", {})
        rows.append({**row, **evidence})
    atomic_text(
        output / "evidence.jsonl",
        "".join(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in rows),
    )


def materialize(output: Path, queue: list[dict], manifest: dict) -> None:
    cases = read_cases(output, queue)
    atomic_text(
        output / "cases.jsonl",
        "".join(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in cases),
    )
    csv_path = output / "cases.csv"
    pending = csv_path.with_name(".cases.csv.tmp")
    lot_columns = (
        "offers_received",
        "award_value_eur",
        "lowest_responsive_offer",
        "highest_responsive_offer",
    )
    identity_field = "review_id" if "reviewer_sha256" in manifest else "rule_score"
    headers = (
        "ocid",
        "tender_id",
        identity_field,
        "b05_url",
        "b05_status",
        "b08_links",
        "b06_links",
        "b54_links",
        "b58_attachment_listed",
        "linked_notices_matched",
        "b08_pdf_status",
        "b08_pdf_source_notice_url",
        *(f"b08_{column}_by_lot" for column in lot_columns),
        "b58_pdf_status",
    )
    with pending.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=headers)
        writer.writeheader()
        for row in cases:
            notice = row.get("b05", {})
            links = notice.get("related_notices", [])
            linked = row.get("linked_notices", [])
            b08 = row.get("b08_pdf", {})
            lots = b08.get("lots", [])
            writer.writerow(
                {
                    **{key: row[key] for key in ("ocid", "tender_id", identity_field)},
                    "b05_url": notice.get("url", ""),
                    "b05_status": notice.get("status", "not_attempted"),
                    **{
                        f"{code.lower()}_links": " | ".join(
                            doc["url"] for doc in links if doc["type"] == code
                        )
                        for code in ("B08", "B06", "B54")
                    },
                    "b58_attachment_listed": notice.get("b58_attachment_listed", ""),
                    "linked_notices_matched": sum(doc["status"] == "matched" for doc in linked),
                    "b08_pdf_status": b08.get("status", "not_attempted"),
                    "b08_pdf_source_notice_url": b08.get("source_notice_url", ""),
                    **{
                        f"b08_{column}_by_lot": " | ".join(
                            str(lot[column]) if lot.get(column) is not None else "" for lot in lots
                        )
                        for column in lot_columns
                    },
                    "b58_pdf_status": row.get("b58_pdf", {}).get("status", "not_attempted"),
                }
            )
    pending.replace(csv_path)
    statuses = Counter(row.get("b05", {}).get("status", "not_attempted") for row in cases)
    links_by_type = {
        code: sum(
            any(doc["type"] == code for doc in row.get("b05", {}).get("related_notices", []))
            for row in cases
        )
        for code in ("B08", "B06", "B54", "B52")
    }
    write_json(
        output / "summary.json",
        {
            **manifest,
            "updated_at": now(),
            "b05_status_counts": dict(statuses),
            "tenders_with_related_links": links_by_type,
            "b58_attachment_listed_tenders": sum(
                row.get("b05", {}).get("b58_attachment_listed", False) for row in cases
            ),
            "linked_notice_status_counts": dict(
                Counter(doc["status"] for row in cases for doc in row.get("linked_notices", []))
            ),
            "linked_notice_status_counts_by_type": {
                code: dict(
                    Counter(
                        doc["status"]
                        for row in cases
                        for doc in row.get("linked_notices", [])
                        if doc["linked_type"] == code
                    )
                )
                for code in ("B08", "B06", "B54")
            },
            "b08_pdf_status_counts": dict(
                Counter(row.get("b08_pdf", {}).get("status", "not_attempted") for row in cases)
            ),
            "b58_pdf_status_counts": dict(
                Counter(row.get("b58_pdf", {}).get("status", "not_attempted") for row in cases)
            ),
            "bodies_scope": "Newest matched B08 per tender, ordered by displayed publication date. "
            "B58 checked through the normal download control. A missing or inaccessible document "
            "does not establish absence of a concern.",
            "price_scope": "B08 lowest and highest prices are for responsive offers. The fields "
            "do not establish the price or exclusion reason of a rejected offer.",
            "interpretation": "Access and documented fields only. No review outcome labels.",
        },
    )


def check_case(client: PortalClient, case: dict, stage: str) -> dict:
    if stage == "notices":
        urls = case.get("published_notice_urls", [])
        selected = next((url for url in urls if safe_portal_url(url, notice=True)), "")
        if not selected and urls:
            selected = urls[0]
        notice, _ = fetch_notice(client, selected, case["tender_id"], "B05")
        return {**case, "b05": notice}
    if stage == "bodies":
        return check_bodies(client, case)
    notices = []
    for doc in case["b05"].get("related_notices", []):
        if doc["type"] in {"B06", "B08", "B54"}:
            result, _ = fetch_notice(client, doc["url"], case["tender_id"], doc["type"])
            notices.append({**result, "linked_type": doc["type"]})
    return {**case, "linked_notices": notices}


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--gold", type=Path, default=ROOT / "data/gold/tender_summary.parquet")
    cli.add_argument(
        "--reviewer-csv", type=Path, help="Review packet without rankings or membership"
    )
    cli.add_argument("--raw", type=Path, default=ROOT / "data/raw/kosovo_ocds.jsonl.gz")
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument(
        "--stage", choices=("notices", "linked", "bodies", "evidence"), default="notices"
    )
    cli.add_argument("--workers", type=int, default=6)
    cli.add_argument("--timeout", type=float, default=12.0)
    cli.add_argument("--requests-per-second", type=float, default=3.0)
    cli.add_argument("--retry-failures", action="store_true")
    args = cli.parse_args()
    if not 1 <= args.workers <= 12 or not 0 < args.requests_per_second <= 6 or args.timeout <= 0:
        cli.error("Choose 1–12 workers, a rate up to six requests/s, and a positive timeout.")
    if args.reviewer_csv is None:
        queue = load_queue(args.gold, args.raw)
        selection = {"gold_sha256": digest_file(args.gold), "rule_score_threshold": RULE_THRESHOLD}
    else:
        queue = load_blinded_queue(args.reviewer_csv, args.raw)
        selection = {"reviewer_sha256": digest_file(args.reviewer_csv)}
    manifest = {
        "schema_version": 1,
        "raw_gzip_sha256": digest_file(args.raw),
        **selection,
        "tenders": len(queue),
    }
    output = args.output.resolve()
    (output / "checkpoints").mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"
    if manifest_path.exists():
        if json.loads(manifest_path.read_text(encoding="utf-8")) != manifest:
            raise ValueError("Use a new output directory for a different input release.")
    else:
        write_json(manifest_path, manifest)
    cases = read_cases(output, queue)
    if args.stage in {"bodies", "evidence"} and not shutil.which("pdftotext"):
        cli.error(f"The optional {args.stage} stage requires pdftotext.")
    if args.stage == "notices":
        pending = [
            row
            for row in cases
            if "b05" not in row or (args.retry_failures and row["b05"]["status"] != "matched")
        ]
    elif args.stage == "linked":
        pending = [
            row
            for row in cases
            if row.get("b05", {}).get("status") == "matched"
            and (
                "linked_notices" not in row
                or (
                    args.retry_failures
                    and any(doc["status"] != "matched" for doc in row["linked_notices"])
                )
            )
        ]
    elif args.stage == "bodies":
        pending = [
            row
            for row in cases
            if row.get("b05", {}).get("status") == "matched"
            and "linked_notices" in row
            and (
                "b08_pdf" not in row
                or (
                    args.retry_failures
                    and (pdf_pending(row["b08_pdf"]) or pdf_pending(row.get("b58_pdf", {})))
                )
            )
        ]
    else:
        (output / "evidence-checkpoints").mkdir(exist_ok=True)
        pending = []
        for row in cases:
            if row.get("b05", {}).get("status") != "matched":
                continue
            checkpoint = case_checkpoint(output, row, "evidence-checkpoints")
            if not checkpoint.exists():
                pending.append(row)
            elif args.retry_failures:
                prior = json.loads(checkpoint.read_text(encoding="utf-8"))
                if any(pdf_pending(doc) for doc in prior["evidence"] + prior["evidence_links"]):
                    pending.append(row)
    client = PortalClient(args.timeout, args.requests_per_second)
    print(f"{args.stage}: {len(pending)} pending of {len(queue)} tenders", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        if args.stage == "evidence":
            futures = {pool.submit(check_evidence, client, row): row for row in pending}
        else:
            futures = {pool.submit(check_case, client, row, args.stage): row for row in pending}
        for index, future in enumerate(as_completed(futures), 1):
            case = future.result()
            folder = "evidence-checkpoints" if args.stage == "evidence" else "checkpoints"
            write_json(case_checkpoint(output, futures[future], folder), case)
            if index % 25 == 0:
                if args.stage == "evidence":
                    materialize_evidence(output, queue)
                else:
                    materialize(output, queue, manifest)
                print(f"{args.stage}: {index}/{len(pending)} checked", flush=True)
    if args.stage == "evidence":
        materialize_evidence(output, queue)
    else:
        materialize(output, queue, manifest)
    print(f"{args.stage}: {len(pending)}/{len(pending)} checked; {output}", flush=True)


if __name__ == "__main__":
    main()
