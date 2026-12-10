"""Outcomes of complaints to the Procurement Review Body (OSHP), from its public register.

The register lists each complaint with its procurement number and links to the
Review Panel's decision (PDF). This module reads a register search page into one
record per complaint and classifies the operative part of a decision:

* ``upheld`` / ``partly_upheld`` - the panel approved the complaint (fully or in part);
* ``settled_expert_upheld`` - the procedure ended by agreement of the parties after
  the review expert recommended approving the complaint; the contracting
  authority implements the expert's report;
* ``settled_other`` - ended by agreement without such a recommendation;
* ``rejected`` - the complaint was rejected as unfounded (the authority's
  decision stands);
* ``dismissed`` - rejected on procedural grounds (out of time, inadmissible);
* ``withdrawn`` - withdrawn or discontinued;
* ``unclear`` - none of the above could be read; a person decides.

A successful complaint is a statement about the procedure, never a finding of
wrongdoing.
"""

from __future__ import annotations

import html
import re
import unicodedata

SEARCH_URL = "https://oshp.rks-gov.net/sq/ProcurementActivities/Search?ProcurementNumber={}"
BASE_URL = "https://oshp.rks-gov.net"
OUTCOMES = (
    "upheld",
    "partly_upheld",
    "settled_expert_upheld",
    "settled_other",
    "rejected",
    "dismissed",
    "withdrawn",
    "unclear",
)
# A successful complaint: the panel approved it, or the authority agreed to implement
# an expert report that recommended approving it.
SUCCESS = ("upheld", "partly_upheld", "settled_expert_upheld")
PANEL_ORDER = ("upheld", "partly_upheld")
# Outcomes that say how the complaint ended; "unclear" does not.
DECIDED = tuple(outcome for outcome in OUTCOMES if outcome != "unclear")

_ROW = re.compile(r"<tr>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>\s*</tr>", re.S)
_LINK = re.compile(r'href="(/sq/ProcurementActivities/Download/[0-9a-fA-F-]{36})"[^>]*>([^<]*)<')


def _clean(fragment: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    return re.sub(r"\s+", " ", text).strip()


def number_key(value: object) -> str:
    """A procurement number compared without case and spacing."""
    return re.sub(r"\s+", "", str(value or "")).casefold()


def parse_register(page: str) -> list[dict]:
    """One record per complaint listed on a register search page, in page order."""
    records: list[dict] = []
    current: dict | None = None
    for label_html, value_html in _ROW.findall(page):
        label, value = _clean(label_html), _clean(value_html)
        links = [
            (BASE_URL + url, html.unescape(name).strip()) for url, name in _LINK.findall(value_html)
        ]
        if label == "Numri Prokurimit":
            current = {
                "procurement_number": value,
                "title": "",
                "filed": "",
                "status": "",
                "case_number": "",
                "decision_date": "",
                "decisions": [],
                "expert_reports": [],
            }
            records.append(current)
        elif current is None:
            continue
        elif label == "Titulli i aktivitetit të prokurimit":
            current["title"] = value
        elif label == "Data e pranimit të ankesës":
            current["filed"] = value
        elif label == "Statusi i ankesës":
            current["status"] = value
        elif label == "Vendimi i PSH-së":
            current["case_number"] = value
        elif label == "Vendimet e PSH-së":
            current["decisions"] = links
        elif label == "Data e njoftimit të PSH-së":
            current["decision_date"] = value
        elif label == "Raporti i ekspertit":
            current["expert_reports"] = links
    return records


def fold(text: str) -> str:
    """Lower case without diacritics and with single spaces, for matching."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", plain).strip()


def operative_part(text: str) -> str:
    """The decision's ruling: from its heading to the reasoning, folded for matching."""
    plain = fold(text)
    starts = [
        m.end()
        for m in re.finditer(
            r"\b(mori|merr|donosi|issued|took)\s*:?\s*(vendim|resenje|decision)\b", plain
        )
    ]
    if not starts:
        starts = [m.end() for m in re.finditer(r"(^| )(vendim|resenje|decision)( |$)", plain)]
    start = starts[0] if starts else 0
    ends = [
        m.start()
        for m in re.finditer(r"\b(arsyetim|obrazlozenje|reasoning|justification)\b", plain[start:])
    ]
    end = start + ends[0] if ends else min(len(plain), start + 3000)
    return plain[start:end]


_UPHELD = (
    r"aprovohet[^.;]{0,120}\bbazuar",
    r"\bbazuar[^.;]{0,40}aprovohet",
    r"aprovohet[^.;]{0,40}ankes",
    r"ankes[^.;]{0,80}aprovohet",
    r"miratohet[^.;]{0,60}ankes",
    r"\busvaja se\b",
    r"\busvaja\b[^.;]{0,60}zalb",
    r"(approved|upheld|accepted)[^.;]{0,30}(grounded|founded|well-founded)",
    r"complaint[^.;]{0,60}(is|be) (approved|upheld|accepted)",
)
_PARTLY = (r"pjeserisht", r"delimicno", r"partially", r"partly")
_REJECTED = (
    r"refuzohet[^.;]{0,80}pabazuar",
    r"pabazuar[^.;]{0,40}refuzohet",
    r"\bodbija se\b[^.;]{0,80}neosnovan",
    r"rejected[^.;]{0,40}(ungrounded|unfounded|groundless)",
    r"vertetohet[^.;]{0,40}vendim",
)
_DISMISSED = (
    r"hidhet poshte",
    r"(refuzohet|hidhet)[^.;]{0,60}(palejueshme|parakohshme|paafatshme|pa afat|jashte afatit|e vonuar)",
    r"\bodbacuje se\b",
    r"\b(inadmissible|out of time|untimely|premature)\b",
)
_SETTLED = (r"perfundon procedura[^.]{0,250}(pajtim|marreveshj)", r"pajtimit te arritur")
_WITHDRAWN = (r"terhiq", r"terheq", r"\bobustavlja\b", r"withdraw", r"pushohet")
_EXPERT_UPHELD = (
    r"ankesa (te|te jete|duhet te) aprovohet",
    r"te aprovohet si e bazuar",
    r"rekomand[^.;]{0,120}aprovohet",
)


def _any(patterns: tuple[str, ...], text: str) -> str:
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(0)
    return ""


def classify_decision(text: str) -> tuple[str, str]:
    """The outcome of one decision and the words it rests on."""
    ruling = operative_part(text)
    if not ruling.strip():
        return "unclear", ""
    settled = _any(_SETTLED, ruling)
    if settled:
        expert = _any(_EXPERT_UPHELD, fold(text))
        return ("settled_expert_upheld", expert) if expert else ("settled_other", settled)
    upheld = _any(_UPHELD, ruling)
    if upheld:
        partly = _any(_PARTLY, ruling)
        return ("partly_upheld", f"{upheld} … {partly}") if partly else ("upheld", upheld)
    for outcome, patterns in (
        ("rejected", _REJECTED),
        ("dismissed", _DISMISSED),
        ("withdrawn", _WITHDRAWN),
    ):
        found = _any(patterns, ruling)
        if found:
            return outcome, found
    return "unclear", ruling[:200]


def tender_outcome(outcomes: list[str]) -> dict:
    """How a tender's complaints ended, from the outcomes of their decisions."""
    decided = [outcome for outcome in outcomes if outcome in DECIDED]
    return {
        "decisions": len(outcomes),
        "decided": len(decided),
        "successful": any(outcome in SUCCESS for outcome in outcomes),
        "panel_order": any(outcome in PANEL_ORDER for outcome in outcomes),
        "all_unclear": bool(outcomes) and not decided,
    }


# The Review Panel's decision categories in the register ("Vendimi i PSH-së").
SUCCESSFUL_CATEGORIES = frozenset({1, 2, 3, 6, 8, 9, 10, 12, 14, 15, 16})
UNSUCCESSFUL_CATEGORIES = frozenset({4, 5, 7})
PANEL_ORDER_CATEGORIES = frozenset({1, 2})


def complaint_result(categories: set[int]) -> str:
    """How one complaint ended, from its recorded decision categories."""
    if categories & SUCCESSFUL_CATEGORIES:
        return "successful"
    if categories & UNSUCCESSFUL_CATEGORIES:
        return "not_successful"
    return "unknown"


def tender_result(results: list[str]) -> str:
    """A tender is successful when any complaint is; unknown when none has a category."""
    if "successful" in results:
        return "successful"
    if "not_successful" in results:
        return "not_successful"
    return "unknown"


_CHANGES = (
    r"\banulo",
    r"\banulim",
    r"rivler",
    r"ritender",
    r"zgja[ts][^.;]{0,40}afat",
    r"ndryshim[^.;]{0,40}dosj",
    r"perditesim[^.;]{0,40}dosj",
    r"permiresim[^.;]{0,40}dosj",
    r"urdheres",
    r"\bgjob",
    r"\bponistava\b",
    r"ponovn[^.;]{0,20}(ocen|evaluac)",
    r"\b(cancel|annul|re-?evaluat|re-?tender)",
)


def changes_procedure(text: str) -> tuple[bool, str]:
    """Whether a ruling changes the procedure: cancels, re-evaluates, re-tenders, amends."""
    found = _any(_CHANGES, operative_part(text))
    return bool(found), found


# Register categories that change the procedure; 1 (full approval) does unless 4
# (the authority's decision confirmed) is recorded for the same complaint.
CHANGING_CATEGORIES = frozenset({3, 6, 8, 9, 10, 12, 14, 15, 16})


def categories_change_procedure(categories: set[int]) -> bool:
    return bool(categories & CHANGING_CATEGORIES) or (1 in categories and 4 not in categories)
