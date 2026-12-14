"""Show local, score-bound CatBoost influences and a corresponding file check."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import streamlit as st
from _charts import fmt_eur_full, fmt_number

from procurement_review.evaluation import load_registration_scores
from procurement_review.registration_explain import (
    FEATURE_GROUP,
    FEATURE_LABEL_SQ,
    by_label,
    load_registration_explanations,
)
from procurement_review.registration_history import OPEN_DAYS_CAP
from thesis import paths

# by_label joins the two month components before ranking them, just like the SHAP chart.
_BY_LABEL = {label: key for key, label in FEATURE_LABEL_SQ.items()}
# An indicator can have a positive effect even when its value is zero.
_LABELS = {
    "open_days_missing": "Nëse afati për oferta figuron në të dhëna",
    "bidders_missing": "Nëse numri i ofertuesve figuron në të dhëna",
    "retender": "Nëse titulli përmend rishpalljen",
}
_GROUP_CHECKS = {
    "tender": "Krahasoni njoftimin fillestar me korrigjimet dhe vendimin për dhënie.",
    "buyer": "Krahasoni kriteret e kualifikimit me ato të prokurimeve të ngjashme të institucionit.",
    "category": "Krahasoni afatet dhe kriteret me tenderë të së njëjtës kategori e procedurë.",
    "competition": "Verifikoni numrin e ofertave dhe grupet e operatorëve në procesverbalin e hapjes.",
    "bidder_complaints": "Lexoni vendimet e OSHP-së për rastet e mëparshme. A përsëritet ndonjë kusht i kundërshtuar?",
    "bidder_experience": "Krahasoni përvojën e kërkuar në dosje me dëshmitë që pranoi komisioni.",
    "bidder_markets": "Lexoni vendimet e OSHP-së për tenderë të ngjashëm ku morën pjesë këta ofertues.",
    "similar": "Krahasoni specifikimet, sasitë dhe kriteret me dosjet e mëparshme për të njëjtën blerje.",
    "title": "Kërkoni njoftimet e mëparshme me të njëjtin titull. A ndryshuan kushtet e pjesëmarrjes?",
}
_PRICE_CHECK = (
    "Hapni përllogaritjen e kostos. Krahasoni sasitë dhe çmimet për njësi me kontrata të ngjashme."
)
_CHECKS = {
    "category_value_percentile": _PRICE_CHECK,
    "buyer_value_percentile": _PRICE_CHECK,
    "log_estimated_eur": _PRICE_CHECK,
    "sim_value_gap": _PRICE_CHECK,
    "log_open_days": "Krahasoni afatin fillestar me korrigjimet në njoftim. A pati shtyrje dhe si u arsyetua?",
    "open_days_missing": "Verifikoni datat e njoftimit dhe afatin për oferta në dosjen origjinale.",
    "category_bidders_percentile": _GROUP_CHECKS["competition"],
    "buyer_bidders_percentile": _GROUP_CHECKS["competition"],
    "procedure_subtype": "Lexoni arsyetimin për procedurën e zgjedhur dhe kushtet e pjesëmarrjes.",
    "bd_consortium_bids": "Kontrolloni në procesverbal cilat oferta u dorëzuan nga grupe operatorësh.",
}


@st.cache_resource(show_spinner=False, max_entries=1)
def _load(stamp: tuple) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Read-only frames. Both links in the chain gold -> scores -> SHAP must verify."""
    directory = paths.MODELS / "review_registration_v2"
    _, scores = load_registration_scores(directory, paths.GOLD_TENDERS, paths.SILVER_AWARDS)
    if scores.empty:
        return pd.DataFrame(), pd.DataFrame()
    _, shap = load_registration_explanations(
        paths.MODELS / "review_registration_v2_explanations", directory / "scores.csv"
    )
    if shap.empty or not shap.index.is_unique:
        return pd.DataFrame(), pd.DataFrame()
    gold = pd.read_parquet(
        paths.GOLD_TENDERS,
        columns=["ocid", "year", "category", "estimated_value_eur", "days_tender_open"],
    ).set_index("ocid", verify_integrity=True)
    return gold.join(scores.set_index("ocid")["review_score"]), shap


def _context(key: str, facts: pd.Series, gold: pd.DataFrame) -> str:
    """Descriptive facts, never inferred from the sign or size of a SHAP value."""
    if key == "category_value_percentile" and pd.notna(facts["estimated_value_eur"]):
        value = facts["estimated_value_eur"]
        prior = gold.loc[
            gold["year"].lt(facts["year"]) & gold["category"].eq(facts["category"]),
            "estimated_value_eur",
        ].dropna()
        # Match the ranker's minimum history. Count strictly lower estimates, leaving ties out.
        if len(prior) >= 5:
            return (
                f"Vlera e parashikuar është **{fmt_eur_full(value)}**. "
                f"Në vitet para {int(facts['year'])}, **{fmt_number(prior.lt(value).sum())} "
                f"nga {fmt_number(len(prior))}** tenderë të kësaj kategorie me vlerë të publikuar "
                "kishin vlerë më të ulët."
            )
    if key == "log_open_days":
        days = facts["days_tender_open"]
        if pd.isna(days) or not 0 <= days <= 365:
            return "Modeli nuk kishte një afat të vlefshëm për këtë tender."
        text = f"Afati i regjistruar për oferta ishte **{fmt_number(days, 1)} ditë**."
        if days > OPEN_DAYS_CAP:
            text += f" Modeli merr parasysh deri në {OPEN_DAYS_CAP} ditë."
        return text
    return ""


def _reason_lines(row, gold: pd.DataFrame, shap: pd.DataFrame) -> list[str]:
    ocid = row.get("ocid")
    score = row.get("complaint_score", row.get("registration_score"))
    if ocid not in gold.index or ocid not in shap.index or pd.isna(score):
        return []
    facts = gold.loc[ocid]
    if not math.isclose(float(score), facts["review_score"], rel_tol=0, abs_tol=1e-12):
        return []
    effects = shap.loc[ocid]
    if not np.isfinite(effects.to_numpy(dtype=float)).all():
        return []
    ordered = by_label(effects)
    influences = []
    focus = None
    for direction, part in (
        ("Ia rriti pikët më së shumti", ordered[ordered > 0]),
        ("Ia uli pikët më së shumti", ordered[ordered < 0]),
    ):
        if not part.empty:
            label = part.index[0]
            key = _BY_LABEL[label]
            influences.append(f"- **{direction}** · {_LABELS.get(key, label)}")
            if focus is None:
                focus = key
    if focus is None:
        return []
    check = _CHECKS.get(focus, _GROUP_CHECKS[FEATURE_GROUP[focus]])
    context = _context(focus, facts, gold)
    return [
        "\n".join(influences),
        *([context] if context else []),
        f"**Çfarë të kontrolloni** · {check}",
    ]


def render_complaint_reason(row, *, compact: bool = False) -> None:
    """Use the selected OCID and its displayed score, including in the detailed review view."""
    model = paths.MODELS / "review_registration_v2"
    explanation = paths.MODELS / "review_registration_v2_explanations"
    files = (
        paths.GOLD_TENDERS,
        paths.SILVER_AWARDS,
        model / "manifest.json",
        model / "scores.csv",
        explanation / "manifest.json",
        explanation / "contributions.parquet",
    )
    try:
        stamp = tuple((str(path), path.stat().st_mtime_ns) for path in files)
        lines = _reason_lines(row, *_load(stamp))
    except (OSError, ValueError, KeyError, TypeError):
        lines = []
    if not lines:
        st.caption("Për këto pikë të CatBoost-it nuk ka shpjegim të verifikuar për këtë tender.")
        return
    for line in lines:
        st.markdown(line)
    if compact:
        return
    st.caption(
        "SHAP tregon si ndikoi secila e dhënë te modeli. Arsyen e një ankese e gjeni "
        "në dokumentet e OSHP-së."
    )
