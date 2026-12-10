"""Read the Review Panel decisions downloaded for the sample and classify their rulings.

For each tender of ``--sample``, the stored register page is parsed, complaints with
the exact procurement number are kept, and every stored decision PDF is turned
into text (``pdftotext``; scanned pages through ``tesseract``). The ruling of each
decision is classified by ``procurement_review.oshp_decisions.classify_decision``;
for each complaint the Albanian decision is read first. The texts are written next
to the store so that unclear rulings can be read by a person, and one row per
decision is written to ``--output``, which must be new.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import sqlite3
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from procurement_review.oshp_decisions import (  # noqa: E402
    SEARCH_URL,
    classify_decision,
    number_key,
    parse_register,
)

MIN_TEXT = 300


def pdf_text(body: bytes) -> tuple[str, str]:
    """Text of a PDF and how it was obtained."""
    with tempfile.TemporaryDirectory() as folder:
        pdf = Path(folder) / "decision.pdf"
        pdf.write_bytes(body)
        done = subprocess.run(  # noqa: S603, S607 - fixed local tools
            ["pdftotext", "-layout", str(pdf), "-"], capture_output=True, check=False
        )
        text = done.stdout.decode("utf-8", errors="replace")
        if len(text.strip()) >= MIN_TEXT:
            return text, "pdftotext"
        subprocess.run(  # noqa: S603, S607
            ["pdftoppm", "-r", "200", "-png", str(pdf), str(Path(folder) / "page")],
            capture_output=True,
            check=False,
        )
        pages = []
        for image in sorted(Path(folder).glob("page*.png")):
            ocr = subprocess.run(  # noqa: S603, S607
                ["tesseract", str(image), "-", "-l", "eng"], capture_output=True, check=False
            )
            pages.append(ocr.stdout.decode("utf-8", errors="replace"))
        return "\n".join(pages), "ocr"


def _albanian_first(decisions: list[tuple[str, str]]) -> list[tuple[str, str]]:
    def rank(item: tuple[str, str]) -> int:
        name = item[1].casefold()
        return 0 if "vendim" in name else 1 if "decision" not in name else 2

    return sorted(decisions, key=rank)


def read(sample: Path, store: Path, texts: Path) -> pd.DataFrame:
    tenders = pd.read_csv(sample, usecols=["ocid", "procurement_number"])
    db = sqlite3.connect(f"file:{store}?mode=ro", uri=True)
    bodies = {
        url: gzip.decompress(body)
        for url, body in db.execute("SELECT url, body FROM fetch WHERE http_status = 200")
    }
    texts.mkdir(parents=True, exist_ok=True)
    rows = []
    for ocid, number in zip(tenders["ocid"], tenders["procurement_number"]):
        page = bodies.get(SEARCH_URL.format(urllib.parse.quote(number, safe="")))
        if page is None:
            rows.append({"ocid": ocid, "status": "no_register_page"})
            continue
        records = [
            record
            for record in parse_register(page.decode("utf-8", errors="replace"))
            if number_key(record["procurement_number"]) == number_key(number)
        ]
        if not records:
            rows.append({"ocid": ocid, "status": "no_complaint_in_register"})
        for record in records:
            read_one = False
            for url, name in _albanian_first(record["decisions"]):
                body = bodies.get(url)
                base = {
                    "ocid": ocid,
                    "case_number": record["case_number"],
                    "filed": record["filed"],
                    "decision_date": record["decision_date"],
                    "document": name,
                    "url": url,
                }
                if body is None:
                    rows.append({**base, "status": "document_missing"})
                    continue
                digest = hashlib.sha256(body).hexdigest()
                text, method = pdf_text(body)
                (texts / f"{digest}.txt").write_text(text)
                outcome, words = classify_decision(text)
                rows.append(
                    {
                        **base,
                        "status": "read",
                        "sha256": digest,
                        "method": method,
                        "outcome": outcome,
                        "evidence": words[:200],
                        "primary": not read_one,
                    }
                )
                read_one = True
            if not record["decisions"]:
                rows.append(
                    {
                        "ocid": ocid,
                        "case_number": record["case_number"],
                        "filed": record["filed"],
                        "status": "no_decision_linked",
                    }
                )
    db.close()
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sample", "store", "texts", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("Choose a new output file; readings are never overwritten")
    table = read(args.sample, args.store, args.texts)
    table.to_csv(args.output, index=False)
    print(table["status"].value_counts().to_dict())
    read_rows = table.loc[table["status"].eq("read")]
    print(read_rows.loc[read_rows["primary"].eq(True), "outcome"].value_counts().to_dict())


if __name__ == "__main__":
    main()
