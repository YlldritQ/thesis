"""Mark, for each decision read, whether its ruling changed the procedure.

Reads ``decision_readings.csv`` and the decision texts written by
``read_oshp_decisions.py`` and applies
``procurement_review.oshp_decisions.changes_procedure`` to the operative part of
each decision (cancellation, re-evaluation, re-tender, dossier or deadline change,
enforcement order or fine). Writes one row per decision to ``--output``, which must
be new.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from procurement_review.oshp_decisions import changes_procedure  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("readings", "texts", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("Choose a new output file; readings are never overwritten")
    readings = pd.read_csv(args.readings)
    digests = readings.loc[readings["status"].eq("read"), "sha256"].drop_duplicates()
    rows = []
    for digest in digests:
        changed, words = changes_procedure((args.texts / f"{digest}.txt").read_text())
        rows.append({"sha256": digest, "changes_procedure": changed, "evidence": words})
    table = pd.DataFrame(rows)
    table.to_csv(args.output, index=False)
    print(table["changes_procedure"].value_counts().to_dict())


if __name__ == "__main__":
    main()
