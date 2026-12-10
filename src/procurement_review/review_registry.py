"""Capture the public OSHP complaint register independently of final decisions.

A formally registered complaint counts even when pending, dismissed, withdrawn,
or later rejected. The current public register advertises coverage since
December 2019. Absence here cannot label older procurements as unreviewed.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import html
import io
import json
import math
import re
import subprocess
import threading
import time
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urljoin
from zipfile import ZipFile

SITE = "https://oshp.rks-gov.net"
SEARCH = SITE + "/sq/ProcurementActivities/Search"
EXPORT = SITE + "/sq/ProcurementActivities/ExportPA"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
VIEW = re.compile(r'<tr\s+class="view"\s*>', re.I)
CELL = re.compile(r"<td\b[^>]*>(.*?)</td>", re.I | re.S)
TAG = re.compile(r"<[^>]+>")
TOTAL = re.compile(r"Jan[ëe]\s+Shfaqur\s+(\d+)\s+deri\s+(\d+)\s+nga\s+(\d+)\s+Ankesa", re.I)
DOWNLOAD = re.compile(
    r'<a\b[^>]*href="(/sq/ProcurementActivities/Download/[^"?]+)"[^>]*>(.*?)</a>', re.I | re.S
)


def plain(value: str) -> str:
    return " ".join(html.unescape(TAG.sub(" ", value)).split())


def normalize_tender(value: str) -> str:
    """Only presentation normalization; no fuzzy suffix/name/entity matching."""
    value = unicodedata.normalize("NFKC", value).strip().casefold()
    value = value.translate(str.maketrans("‐‑‒–—−", "------"))
    value = re.sub(r"\s*([-\/])\s*", r"\1", value)
    return re.sub(r"\s+", " ", value).removeprefix("ocds-uhzcmx-")


def parse_date(value: str) -> str:
    return datetime.strptime(value.strip(), "%d/%m/%Y").date().isoformat()


def parse_page(body: bytes) -> dict:
    source = body.decode("utf-8", errors="strict")
    decoded = html.unescape(source)
    count = TOTAL.search(decoded)
    if count is None:
        raise ValueError("Missing complaint pagination total")
    first, last, total = map(int, count.groups())
    views = list(VIEW.finditer(source))
    records = []
    for i, start in enumerate(views):
        end = views[i + 1].start() if i + 1 < len(views) else len(source)
        block = source[start.end() : end]
        header_end = block.index("</tr>")
        cells = [plain(c) for c in CELL.findall(block[:header_end])]
        if len(cells) != 6 or not cells[0]:
            raise ValueError("Unexpected complaint row header")
        tender = re.search(r"Numri Prokurimit\s*</td>\s*<td[^>]*>(.*?)</td>", block, re.I | re.S)
        case = re.search(r"/sq/ProcurementActivities/ExportDetailsPA/([a-f0-9-]{36})", block, re.I)
        if tender is None or case is None:
            raise ValueError("Complaint lacks exact tender or stable case identifier")
        panel = re.search(
            r'<div\b[^>]*id="vendimieksperteve_\d+"[^>]*>(.*?)</div>', block, re.I | re.S
        )
        complaint = re.search(r'<div\b[^>]*id="ankesa_\d+"[^>]*>(.*?)</div>', block, re.I | re.S)
        links = [
            {"url": urljoin(SITE, href), "label": plain(label)}
            for href, label in DOWNLOAD.findall(complaint.group(1) if complaint else "")
        ]
        tender_id = plain(tender.group(1))
        records.append(
            {
                "registry_case_id": case.group(1).lower(),
                "case_number": cells[0],
                "case_number_standard": bool(re.fullmatch(r"\d+(?:-\d+)?/\d{2,4}", cells[0])),
                "tender_id_printed": tender_id,
                "tender_id_normalized": normalize_tender(tender_id),
                "filed_date": parse_date(cells[4]),
                "status": cells[5],
                "buyer": cells[2],
                "title": cells[1],
                "complainant": cells[3],
                "complaint_urls": [link["url"] for link in links],
                "panel_present": bool(panel and DOWNLOAD.search(panel.group(1))),
            }
        )
    if len(records) != last - first + 1 or len({r["registry_case_id"] for r in records}) != len(
        records
    ):
        raise ValueError("Complaint row count or case identity does not match pagination")
    return {"first": first, "last": last, "total": total, "records": records}


def parse_export(body: bytes) -> list[dict]:
    """Read the six-column source XLSX without calculating or modifying it.

    The misleading first column says procurement number but actually contains
    complaint protocol numbers. It is a count/control source, not tender links.
    """
    with ZipFile(io.BytesIO(body)) as zipped:
        shared = [
            "".join(n.itertext())
            for n in ET.fromstring(zipped.read("xl/sharedStrings.xml")).findall("m:si", NS)
        ]
        root = ET.fromstring(zipped.read("xl/worksheets/sheet1.xml"))
    rows = []
    for row in root.findall("m:sheetData/m:row", NS):
        values = [""] * 6
        for cell in row:
            if cell.find("m:f", NS) is not None:
                raise ValueError("Formula in official registry export")
            value = cell.find("m:v", NS)
            text = value.text if value is not None else ""
            column = re.match(r"([A-F])\d+$", cell.get("r", ""))
            if column is None:
                raise ValueError("Unexpected export cell reference")
            values[ord(column.group(1)) - ord("A")] = (
                shared[int(text)] if cell.get("t") == "s" else text
            )
        rows.append(values)
    if rows[0] != [
        "Numri Prokurimit",
        "Aktiviteti i prokurimit",
        "OE Ankues",
        "Data e pranimit të ankesës",
        "Statusi",
        "Autoritetet kontraktuese",
    ]:
        raise ValueError("Unexpected registry export schema")
    out = []
    for row in rows[1:]:
        if not row[0]:
            raise ValueError("Unexpected registry export case identifier")
        out.append(
            {
                "case_number": plain(row[0]),
                "title": plain(row[1]),
                "complainant": plain(row[2]),
                "filed_date": parse_date(row[3]),
                "status": plain(row[4]),
                "buyer": plain(row[5]),
            }
        )
    return out


class Capture:
    def __init__(self, output: Path, interval: float = 0.5):
        self.output = output
        self.output.mkdir(parents=True, exist_ok=False)
        (self.output / "raw").mkdir()
        self.interval = interval
        self.lock = threading.Lock()
        self.next_start = 0.0

    def fetch(self, url: str, name: str) -> tuple[bytes, dict]:
        attempts = []
        for attempt in range(3):
            with self.lock:
                wait = max(0, self.next_start - time.monotonic())
                self.next_start = max(self.next_start, time.monotonic()) + self.interval
            if wait:
                time.sleep(wait)
            command = [
                "curl",
                "-4",
                "--compressed",
                "-fsSL",
                "--proto",
                "=https",
                "--proto-redir",
                "=https",
                "--max-redirs",
                "2",
                "--max-time",
                "30",
                "--max-filesize",
                "15000000",
                url,
            ]
            try:
                completed = subprocess.run(command, capture_output=True, timeout=35)
            except (OSError, subprocess.TimeoutExpired) as exc:
                # A timed-out partial body is never accepted as a source page.
                completed = subprocess.CompletedProcess(command, 124, b"", str(exc).encode())
            observed = datetime.now(timezone.utc).isoformat()
            attempts.append(
                {
                    "attempt": attempt + 1,
                    "observed_at": observed,
                    "returncode": completed.returncode,
                    "error": completed.stderr.decode(errors="replace")[:500],
                }
            )
            if completed.returncode == 0:
                body = completed.stdout
                sha = hashlib.sha256(body).hexdigest()
                path = self.output / "raw" / f"{name}-{sha}.gz"
                path.write_bytes(gzip.compress(body, mtime=0))
                meta = {
                    "source_url": url,
                    "source_sha256": sha,
                    "observed_at": observed,
                    "stored_file": str(path.relative_to(self.output)),
                    "bytes": len(body),
                    "attempts": attempts,
                }
                (self.output / f"{name}.json").write_text(json.dumps(meta, indent=2) + "\n")
                return body, meta
        (self.output / f"{name}.failure.json").write_text(
            json.dumps({"source_url": url, "attempts": attempts}, indent=2) + "\n"
        )
        raise RuntimeError(f"Failed source {url}")


def collect(output: Path, through: date) -> dict:
    capture = Capture(output)
    params = {"DateAcceptancedTo": through.strftime("%d/%m/%Y")}
    url = SEARCH + "?" + urlencode(params)
    body, first_meta = capture.fetch(url, "page-0001")
    first = parse_page(body)
    export_body, export_meta = capture.fetch(EXPORT + "?" + urlencode(params), "export-before")
    exported = parse_export(export_body)
    if len(exported) != first["total"]:
        raise ValueError("Export count differs from search total; unstable source")
    pages = math.ceil(first["total"] / 10)
    records = []
    metadata = []

    def attach(page: dict, meta: dict):
        if page["total"] != first["total"]:
            raise ValueError("Registry total changed during capture")
        metadata.append(meta)
        for row in page["records"]:
            if date.fromisoformat(row["filed_date"]) > through:
                raise ValueError("Source ignored the filing cutoff")
            records.append(
                {
                    **row,
                    **{key: meta[key] for key in ("source_url", "source_sha256", "observed_at")},
                }
            )

    attach(first, first_meta)

    def load(number):
        body, meta = capture.fetch(url + f"&page={number}&pageSize=10", f"page-{number:04d}")
        page = parse_page(body)
        if page["first"] != (number - 1) * 10 + 1:
            raise ValueError("Source ignored pagination")
        return page, meta

    with (output / "records-partial.jsonl").open("x") as partial:
        for row in records:
            partial.write(json.dumps(row, ensure_ascii=False) + "\n")
        partial.flush()
        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs = {pool.submit(load, number): number for number in range(2, pages + 1)}
            for done in as_completed(jobs):
                page, meta = done.result()
                attach(page, meta)
                for row in records[-len(page["records"]) :]:
                    partial.write(json.dumps(row, ensure_ascii=False) + "\n")
                partial.flush()
                if len(metadata) % 25 == 0:
                    print(
                        f"Captured {len(metadata)}/{pages} pages; {len(records)} complaint cases",
                        flush=True,
                    )
    end_body, end_meta = capture.fetch(EXPORT + "?" + urlencode(params), "export-after")
    end_export = parse_export(end_body)

    def key(r):
        return (
            r["case_number"],
            r["filed_date"],
            plain(r["title"]),
            plain(r["complainant"]),
            plain(r["buyer"]),
        )

    controls = [Counter(key(r) for r in x) for x in (records, exported, end_export)]
    if not controls[0] == controls[1] == controls[2]:
        raise ValueError("Full HTML census and before/after exports differ")
    if len({r["registry_case_id"] for r in records}) != first["total"]:
        raise ValueError("Duplicate or missing registry case identifiers")
    records.sort(key=lambda r: (r["filed_date"], r["registry_case_id"]))
    with (output / "complaints.jsonl").open("x") as f:
        for row in records:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    csv_fields = list(records[0])
    with (output / "complaints.csv").open("x") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fields)
        writer.writeheader()
        writer.writerows({**r, "complaint_urls": " | ".join(r["complaint_urls"])} for r in records)
    summary = {
        "status": "complete_current_public_register",
        "complete_census": True,
        "coverage_start": "2019-12-12",
        "observed_through": through.isoformat(),
        "cases_sha256": hashlib.sha256((output / "complaints.csv").read_bytes()).hexdigest(),
        "through": through.isoformat(),
        "cases": len(records),
        "tender_ids": len({r["tender_id_normalized"] for r in records}),
        "first_filed": min(r["filed_date"] for r in records),
        "last_filed": max(r["filed_date"] for r in records),
        "years": dict(Counter(r["filed_date"][:4] for r in records)),
        "statuses": dict(Counter(r["status"] for r in records)),
        "nonstandard_case_number_count": sum(not r["case_number_standard"] for r in records),
        "pages": pages,
        "export_controls_match": True,
        "export_metadata": [export_meta, end_meta],
        "endpoint": "registered_OSHP_complaint_regardless_disposition",
        "limitations": [
            "Current official register advertises coverage since December2019; older absences are unknown.",
            "No registry complaint found does not establish absence of suspicion or misconduct.",
            "The first export column is mislabeled as procurement number; tender links come from HTML detail rows.",
            "This records OSHP complaints, not every internal contracting-authority review or criminal investigation.",
        ],
        "outputs": {
            name: hashlib.sha256((output / name).read_bytes()).hexdigest()
            for name in ("complaints.csv", "complaints.jsonl")
        },
    }
    (output / "manifest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=date.fromisoformat, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(collect(args.output, args.through), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
