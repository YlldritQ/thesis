"""Anomalitë (shqip) — shpjegim qytetar në krye, detaje teknike të palosura."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import plotly.express as px
import streamlit as st
from _bootstrap import (
    app_link,
    cached_dashboard_bundle,
    page_header,
    show_caveat,
    sidebar_filters,
)
from _charts import (
    MONEY,
    PALETTE,
    RULE_TABLE_CAPTION,
    anomaly_score_hist,
    category_label,
    count_phrase,
    ensemble_contribution_bar,
    feature_label,
    fmt_columns,
    fmt_eur_exact,
    fmt_eur_full,
    fmt_number,
    method_label,
    model_label,
    registration_contribution_bar,
    rule_table_sq,
    shap_waterfall,
    sq_table,
)
from _complaint_reasons import render_complaint_reason
from _narrative import (
    DATA_LIMITATION_BIDS,
    FLAG_NARRATIVE,
    METRIC_HELP,
    REVIEW_SCREEN,
    contract_severity,
    explain_flags,
)
from _signals import overview, render_reasons
from _tour import start_tour
from _vote_reasons import render_vote_reason

from procurement_review import ReviewPolicy
from procurement_review.anomaly_signals import load_weighted_anomalies
from procurement_review.competition import load_competition_cases
from procurement_review.evaluation import load_registration_scores
from procurement_review.operating_points import load_operating_points
from procurement_review.registration_explain import (
    BASE_COLUMN,
    by_label,
    load_registration_explanations,
)
from thesis import paths
from thesis.anomaly import (
    RULES,
    compose_hybrid_ensemble,
    explain_context_score,
    explain_rule_score,
    feature_deviation_profile,
    rule_descriptions,
)
from thesis.anomaly.ensemble import validate_ensemble_definition
from thesis.domain.features import ML_FEATURES

st.set_page_config(
    page_title="Sinjalet për shqyrtim (në hollësi) · Prokurimi në Kosovë",
    page_icon="🚨",
    layout="wide",
)

rehearsal = start_tour("Anomalies")
focus_case = not rehearsal and bool(
    st.session_state.get("review_ocid") or st.session_state.get("anomaly_manual_ocid", "").strip()
)
page_header(
    "Shqyrtimi i tenderit" if focus_case else "Sinjalet për shqyrtim",
    "" if focus_case else "Zgjidhni një listë dhe një tender për të parë çfarë duhet kontrolluar.",
    caveat=False,
    compact=focus_case,
)
show_caveat()
# Open a linked case first. List settings should not displace the evidence.
case_slot = st.container() if focus_case else None
if not focus_case and not rehearsal:
    st.info(
        "Për një fillim të shpejtë hapni faqen Anomalitë. Aty mund të kërkoni sipas titullit "
        "dhe të shihni cilat nga 9 rregullat e publikuara ose 2 sinjalet statistikore vlejnë për një tender."
    )
    app_link("pages/0_Gjej_anomali.py", "Hap faqen Anomalitë →")

dashboard = cached_dashboard_bundle(
    include_shap=True, include_model_metadata=True, include_review=True
)
gold = dashboard["gold"]
awards = dashboard["awards"]
shap_df = dashboard["shap"]
feature_metadata = dashboard["feature_metadata"]
ensemble_definition = feature_metadata.get("ensemble_explanation")
if not isinstance(ensemble_definition, dict):
    raise RuntimeError(
        "Në rezultatet e publikuara mungon specifikimi për shpjegimin e pikëve të kombinuara."
    )
ensemble_families = ensemble_definition.get("detector_families")
if not isinstance(ensemble_families, list):
    raise RuntimeError("Në specifikimin XAI mungojnë familjet e modeleve që përdoren në kombinim.")
agreement_quantile = float(ensemble_definition["flag_quantile"])
minimum_model_agreement = int(ensemble_definition["minimum_models_agreeing"])
ensemble_composition = compose_hybrid_ensemble(
    gold,
    ensemble_families,
    flag_quantile=agreement_quantile,
    minimum_models_agreeing=minimum_model_agreement,
)
validate_ensemble_definition(ensemble_definition, ensemble_composition)
for rank_column in ensemble_composition.detector_rank_columns:
    if rank_column not in gold or not gold[rank_column].equals(
        ensemble_composition.detector_ranks[rank_column]
    ):
        raise RuntimeError(f"Përbërësi XAI nuk përputhet me skedarin e publikuar: {rank_column}")

# The promoted history ranker (v2) is preferred; the preserved v1 queue is the fallback.
for registration_folder in ("review_registration_v2", "review_registration"):
    registration_manifest, registration_scores = load_registration_scores(
        paths.MODELS / registration_folder, paths.GOLD_TENDERS, paths.SILVER_AWARDS
    )
    if not registration_scores.empty:
        break
registration_available = not registration_scores.empty


@st.cache_resource(show_spinner=False)
def _registration_explanations(folder: str):
    """Contributions of the published model; empty when they do not match its scores."""
    return load_registration_explanations(
        paths.MODELS / f"{folder}_explanations", paths.MODELS / folder / "scores.csv"
    )


registration_explained = pd.DataFrame()
if registration_available:
    _, registration_explained = _registration_explanations(registration_folder)
if registration_available:
    # Only frozen predictions enter this view; registry labels are not loaded.
    gold = gold.join(
        registration_scores.rename(
            columns={
                "review_score": "registration_score",
                "rank": "registration_rank",
                "year": "registration_year",
            }
        ).set_index("ocid"),
        on="ocid",
        validate="one_to_one",
    )

# Cut-offs measured for exactly these scores. Without them, or for the earlier model,
# only the three coverage presets stay available.
operating_points = (
    load_operating_points(
        paths.MODELS / "review_registration_v2_operating_points.json",
        paths.GOLD_TENDERS,
        paths.SILVER_AWARDS,
        paths.MODELS / registration_folder / "scores.csv",
    )
    if registration_available
    else {}
)
REGISTRATION_POINT_LABELS = {
    "fewest_errors": "Saktësia më e lartë (më pak gabime)",
    "break_even": "Të paktën gjysma e listës me ankesë",
    "recall80": "Synim mbulimi 80% gjatë zhvillimit",
    "recall90": "Synim mbulimi 90% gjatë zhvillimit",
    "recall95": "Synim mbulimi 95% gjatë zhvillimit",
}
REGISTRATION_POINT_NOTES = {
    "fewest_errors": "Ky prag dha më pak gabime në testimin e vitit 2024.",
    "break_even": "Në testimin e vitit 2024 ky prag dha listën më të gjatë ku të paktën gjysma e tenderëve kishin ankesë.",
    **{
        f"recall{level}": (
            f"Synimi gjatë zhvillimit ishte të gjenim {level} nga çdo 100 tenderë me ankesë (recall). "
            "Përqindja tregon sa raste synojmë të gjejmë, jo sa gjasa ka ky tender për ankesë."
        )
        for level in (80, 90, 95)
    },
}
if operating_points:
    registration_flags = {
        point["key"]: f"flag_{point['key']}" for point in operating_points["points"]
    }
    for point in operating_points["points"]:
        if registration_flags[point["key"]] not in gold:
            # A tender without a model score is never selected.
            gold[registration_flags[point["key"]]] = gold["registration_score"].ge(point["cutoff"])
    default_registration_point = operating_points["default_point"]
else:
    registration_flags = {f"recall{level}": f"flag_recall{level}" for level in (80, 90, 95)}
    default_registration_point = "recall95"

# Anomaly signals weighted by earlier years' complaints, bound to this dataset.
weighted_manifest, weighted_scores, weighted_study = load_weighted_anomalies(
    paths.MODELS / "anomaly_signals",
    paths.DATA / "external" / "review_evaluation" / "anomaly_signals" / "results" / "results.json",
    paths.GOLD_TENDERS,
    paths.SILVER_AWARDS,
)
weighted_available = not weighted_scores.empty
weighted_contributions = weighted_signals = pd.DataFrame()
if weighted_available:
    weighted_scores = weighted_scores.set_index("ocid")
    weighted_contributions = weighted_scores.filter(like="contribution__")
    weighted_contributions.columns = [
        column.removeprefix("contribution__") for column in weighted_contributions.columns
    ]
    weighted_signals = weighted_scores.filter(like="signal__")
    weighted_signals.columns = [
        column.removeprefix("signal__") for column in weighted_signals.columns
    ]
    gold = gold.join(
        weighted_scores[
            ["anomaly_score", "rank_in_year", "flag_top5", "top_reasons", "weights_in_sample"]
        ].rename(
            columns={
                "anomaly_score": "weighted_anomaly_score",
                "rank_in_year": "weighted_anomaly_rank",
                "flag_top5": "flag_weighted_anomaly",
                "top_reasons": "weighted_reasons",
            }
        ),
        on="ocid",
        validate="one_to_one",
    )
    gold["flag_weighted_anomaly"] = gold["flag_weighted_anomaly"].eq(True)
WEIGHTED_DETECTOR_CODES_ORDER = ("iso", "lof", "ee", "ocsvm", "pca", "gmm", "knn", "hbos")
WEIGHTED_DETECTOR_CODES = set(WEIGHTED_DETECTOR_CODES_ORDER)


def _weighted_signal_label(code: str, value: float | None = None) -> str:
    """Name a signal; without a value, as an anomaly the tender has (a listed reason)."""
    if code in WEIGHTED_DETECTOR_CODES:
        name = model_label(code)
        if value is None:
            return f"{name}: ndër 10% më të pazakontët e vitit"
        return f"{name}: më i pazakontë se {fmt_number(100 * value)}% e tenderëve të vitit"
    if code == "context":
        if value is None:
            return "Vlera ose ofertuesit larg tenderëve të krahasueshëm"
        return f"Dallimi nga tenderët e krahasueshëm ({fmt_number(value, 2)})"
    name = FLAG_NARRATIVE[code][0] if code in FLAG_NARRATIVE else code
    holds = value is None or value >= 1
    return f"{'Plotësohet' if holds else 'Nuk plotësohet'}: {name}"


# Open tenders with one bidder awarded at the estimate: recorded facts, no model.
competition_manifest, competition_cases = load_competition_cases(
    paths.MODELS / "competition_review", paths.GOLD_TENDERS, paths.SILVER_AWARDS
)
competition_available = not competition_cases.empty
if competition_available:
    gold = gold.join(
        competition_cases.set_index("ocid")[
            [
                "price_share",
                "equals_estimate",
                "awarded_eur",
                "open_days",
                "reference_open_days",
                "buyer_open_tenders",
                "buyer_single_bidder_share",
                "same_winner_cases_at_buyer",
                "notice_url",
            ]
        ].add_prefix("nc_"),
        on="ocid",
        validate="one_to_one",
    )
    gold["flag_no_competition"] = gold["nc_price_share"].notna()
    gold["nc_equals_estimate"] = gold["nc_equals_estimate"].eq(True)
    gold["nc_price_percent"] = 100 * gold["nc_price_share"]
    gold["nc_buyer_single_percent"] = 100 * gold["nc_buyer_single_bidder_share"]
NO_COMPETITION_VALUES = {
    0: "Të gjitha vlerat",
    10_000: "Nga 10 000 €",
    100_000: "Nga 100 000 €",
    500_000: "Nga 500 000 €",
    1_000_000: "Nga 1 000 000 €",
}

filtered = sidebar_filters(gold)

RULE_BY_CODE = {rule.code: rule for rule in RULES}
PUBLISHED_RULE_THRESHOLD = 0.5
PRIORITY_THRESHOLD = ReviewPolicy().review_threshold
REVIEW_PAGE_SIZE = 500
REGISTRATION_YEAR_NOTE = (
    "Për renditjen vjetore përdorim datën sipas UTC. Filtri «Viti» përdor orën lokale "
    "të publikimit (UTC+01:00). Pranë ndërrimit të viteve, i njëjti tender mund të figurojë "
    "në dy vite të ndryshme sipas këtyre datave."
)
# The page opens on the first view: the one-bidder list when it is available.
REVIEW_VIEWS = {
    **(
        {"no_competition": "Një ofertues dhe çmim afër vlerës së parashikuar"}
        if competition_available
        else {}
    ),
    **({"complaint_model": "Sipas modelit të ankesave"} if registration_available else {}),
    **(
        {"weighted_anomaly": "Renditja sipas sinjaleve të lidhura me ankesa"}
        if weighted_available
        else {}
    ),
    "priority": "Me përparësi për shqyrtim",
    "source_check": "Për verifikim në burim",
    "routine_screen": "Me përparësi të ulët",
    "threshold": "Sipas pikëve të analizës fillestare (rregulla dhe modele)",
    "scoring": "Të gjitha sinjalet që shtojnë pikë",
    "agreement": "Përputhja ndërmjet modeleve",
    "diagnostics": "Cilësia e të dhënave dhe ecuria e procedurës",
    "signal": "Sipas sinjaleve të zgjedhura",
}

# Defined before the tender detail section, which also uses these labels.
SCORE_LABELS = {
    "registration_score": "Vlerësimi i modelit të ankesave",
    "weighted_anomaly_score": "Renditja sipas sinjaleve të lidhura me ankesa",
    "nc_price_share": "Çmimi si pjesë e vlerës së parashikuar",
    "review_priority_score": "Pikët e përparësisë për shqyrtim",
    "ensemble_score": "Pikët e kombinuara",
    "rule_score": "Pikët sipas rregullave",
    "context_score": "Dallimet nga tenderët e ngjashëm",
    **{f"{family}_score": model_label(family) for family in WEIGHTED_DETECTOR_CODES_ORDER},
    "hgb_score": "HistGradientBoosting (vetëm shpjegim)",
}
DIRECTION_LABELS = {
    "high": "e lartë",
    "low": "e ulët",
    "middle": "në mes",
    "missing": "mungon",
    "no_reference": "pa bazë krahasimi",
}
BASIS_LABELS = {
    "empirical_midrank_percentile": "Percentili empirik",
    "missingness_frequency": "Shpeshtësia e mungesës",
}


def _fmt_signed(value: float, decimals: int = 3) -> str:
    return ("+" if value >= 0 else "") + fmt_number(value, decimals)


def _fmt_feature_value(value: object) -> str:
    if value is None or pd.isna(value):
        return "—"
    number = float(value)
    return fmt_number(number, 0 if abs(number) >= 1000 or number.is_integer() else 3)


def _has_recorded_award(row: pd.Series | dict) -> bool:
    """Return whether the snapshot contains at least one recorded award decision."""
    was_awarded = row.get("was_awarded")
    if pd.notna(was_awarded):
        return bool(was_awarded)
    n_awards = row.get("n_awards", 0)
    return bool(pd.notna(n_awards) and float(n_awards) >= 1)


def _flag_kind(code: str) -> str:
    rule = RULE_BY_CODE.get(code)
    if rule is None:
        return "sinjal për verifikim"
    if rule.score_enabled:
        return "Sinjal për shqyrtim · ndikon në pikët sipas rregullave"
    kind = (
        "cilësisë së të dhënave" if rule.signal_type == "data_quality" else "ecurisë së procedurës"
    )
    return f"Kontroll i {kind}. Nuk shton pikë."


score_rules = [rule.code for rule in RULES if rule.score_enabled]
diagnostic_rules = [rule.code for rule in RULES if not rule.score_enabled]
with_signal = filtered[score_rules].fillna(False).any(axis=1)
with_diagnostic = filtered[diagnostic_rules].fillna(False).any(axis=1)
if filtered.empty:
    st.info("Asnjë tender nuk përputhet me filtrat. Hiqni disa filtra në menynë anësore.")

# =====================================================================
#  PJESA 1 — PËR QYTETARIN: shqyrto një tender konkret
# =====================================================================
if st.session_state.get("anomaly_review_view") not in {None, *REVIEW_VIEWS}:
    st.session_state["anomaly_review_view"] = "priority"
if focus_case:
    st.markdown("#### Ndryshoni listën ose tenderin")
review_view = st.selectbox(
    "Pamja e shqyrtimit",
    list(REVIEW_VIEWS),
    index=0,
    format_func=REVIEW_VIEWS.__getitem__,
    key="anomaly_review_view",
    help="Secila pamje përdor kritere të ndryshme. I njëjti tender mund të dalë në disa lista.",
)
st.caption("[Shko te lista e plotë ↓](#listat)")
if review_view == "threshold":
    st.caption(
        "Analiza fillestare bashkon pikët e rregullave, renditjet e katër modeleve "
        "dhe dallimet nga tenderët e ngjashëm."
    )
if st.session_state.get("anomaly_registration_point") not in {None, *registration_flags}:
    st.session_state["anomaly_registration_point"] = default_registration_point
registration_point = st.session_state.get("anomaly_registration_point", default_registration_point)
training_years = sorted(int(year) for year in registration_manifest.get("train_years") or [])
holdout_year = training_years[-1] + 1 if training_years else None
REGISTRATION_SAMPLE_NOTE = (
    f"Modeli u trajnua me tenderët e viteve {training_years[0]}–{training_years[-1]}. "
    f"Tenderët e vitit {holdout_year} mbetën jashtë trajnimit. Rezultatet e atij viti "
    "i kishim parë kur caktuam disa pragje, ndaj prova nuk ishte plotësisht e pavarur."
    if training_years
    else ""
)


def _sample_label(year: object) -> str:
    """Say whether a tender's year was used to train the complaint model."""
    if pd.isna(year) or not training_years:
        return "—"
    if int(year) in training_years:
        return "Në trajnim"
    if int(year) == holdout_year:
        return f"Jashtë trajnimit ({holdout_year})"
    if int(year) < training_years[0]:
        return "Para periudhës së trajnimit"
    return "Pas trajnimit (grup i vogël)"


if review_view == "complaint_model":
    st.write(
        "Modeli rendit më lart tenderët që ngjajnë me ata për të cilët është regjistruar "
        "një ankesë në Organin Shqyrtues të Prokurimit (OSHP). Numërojmë çdo tender me "
        "ankesë, edhe nëse ankesa është tërhequr ose refuzuar."
    )
    st.caption(
        "Sa më i ulët pragu, aq më shumë tenderë hyjnë në listën e modelit. "
        "Shqyrtoni më shumë dosje dhe mund të gjeni më shumë raste me ankesë."
    )
    registration_point = st.selectbox(
        "Pragu i përzgjedhjes",
        list(registration_flags),
        index=list(registration_flags).index(default_registration_point),
        format_func=REGISTRATION_POINT_LABELS.__getitem__,
        key="anomaly_registration_point",
        help="Gabimet janë të dy llojeve. Mund të zgjedhim një tender pa ankesë ose të lëmë "
        "jashtë një tender me ankesë. Sa më shumë ankesa të synojmë të gjejmë, aq më shumë "
        "dosje pa ankesa mund të na duhet të lexojmë.",
    )
    st.caption(REGISTRATION_POINT_NOTES[registration_point])
    if operating_points:
        measured = operating_points["cohorts"]["2025"]["points"]
        chosen_point, no_selection = measured[registration_point], measured["none"]
        st.markdown(
            f"**Rezultati për vitin 2025** · Me këtë prag gjetëm **{fmt_number(chosen_point['true_positive'])} "
            f"nga {fmt_number(chosen_point['registered_review_tenders'])}** tenderët me ankesë. "
            f"Për këtë duhej të shqyrtonim **{fmt_number(chosen_point['flagged_tenders'])} dosje**."
        )
registration_flag = registration_flags[registration_point]


def _score_options(advanced_models: bool) -> list[str]:
    """Scores that the analysis-view list can be ranked by."""
    return [
        c
        for c in SCORE_LABELS
        if c in gold.columns
        and c not in {"registration_score", "weighted_anomaly_score", "nc_price_share"}
        and (advanced_models or c in ("ensemble_score", "rule_score", "context_score"))
    ]


def _review_list(
    view: str,
    *,
    minimum_value: float = 100_000,
    score_type: str = "rule_score",
    threshold: float = PUBLISHED_RULE_THRESHOLD,
    selected_signals: tuple[str, ...] = (),
) -> tuple[pd.DataFrame, list[str]]:
    """Rows of one list in the order of that list; the picker and the list below share it."""
    order: list[str]
    if view == "complaint_model":
        flagged, order = filtered.loc[filtered[registration_flag].eq(True)], ["registration_score"]
    elif view == "no_competition":
        flagged = filtered.loc[
            filtered["flag_no_competition"].eq(True)
            & filtered["estimated_value_eur"].ge(minimum_value)
        ]
        order = ["estimated_value_eur"]
    elif view == "weighted_anomaly":
        flagged = filtered.loc[filtered["flag_weighted_anomaly"].eq(True)]
        order = ["weighted_anomaly_score"]
    elif view in {"priority", "source_check", "routine_screen"}:
        status = "review" if view == "priority" else view
        flagged = filtered[filtered["screen_status"].eq(status)]
        order = ["review_priority_score", "estimated_value_eur"]
    elif view == "threshold":
        flagged = filtered[filtered[score_type] >= threshold]
        order = [score_type, "ensemble_score", "rule_score"]
    elif view == "scoring":
        flagged, order = filtered[with_signal], ["rule_score", "ensemble_score"]
    elif view == "agreement":
        flagged = filtered[filtered["model_agreement_count"] >= minimum_model_agreement]
        order = ["model_agreement_count", "ensemble_score", "rule_score"]
    elif view == "diagnostics":
        flagged, order = filtered[with_diagnostic], ["diagnostic_count", "estimated_value_eur"]
    else:
        if selected_signals:
            flagged = filtered[filtered[list(selected_signals)].fillna(False).any(axis=1)]
        else:
            flagged = filtered.iloc[:0]
        order = ["estimated_value_eur"]
    order = list(dict.fromkeys(order))
    flagged = flagged.sort_values([*order, "ocid"], ascending=[False] * len(order) + [True])
    return flagged, order


def _picker_list() -> pd.DataFrame:
    """The list the reader chose, with the settings its own controls hold (set further down)."""
    state = st.session_state
    minimum_value = state.get("anomaly_no_competition_value", 100_000)
    score_type = state.get("anomaly_score_type", "rule_score")
    if score_type not in _score_options(bool(state.get("anomaly_advanced_models", False))):
        score_type = "rule_score"
    signals = tuple(
        code for code in state.get("anomaly_review_signals", []) if code in RULE_BY_CODE
    )
    return _review_list(
        review_view,
        minimum_value=minimum_value if minimum_value in NO_COMPETITION_VALUES else 100_000,
        score_type=score_type,
        threshold=state.get("anomaly_score_threshold", PUBLISHED_RULE_THRESHOLD),
        selected_signals=signals,
    )[0]


if not focus_case:
    st.subheader("Shqyrtimi i një tenderi")
st.caption(
    "Lista e shkurtër përmban deri në 300 tenderë. Për të hapur një tender tjetër "
    "shkruani kodin e tij unik (OCID)."
)
if review_view == "complaint_model":
    st.caption(
        "Lista përfshin tenderët që arrijnë pragun. Renditja e secilit tender brenda vitit "
        "mbetet e njëjtë edhe kur ndryshoni filtrat."
    )
elif review_view == "no_competition":
    st.caption(
        "Në krye dalin tenderët me vlerën më të lartë të parashikuar. Secili kishte procedurë "
        "të hapur, një ofertues dhe një çmim që ndryshon nga parashikimi me jo më shumë se 2%."
    )
elif review_view == "weighted_anomaly":
    st.caption(
        "Për çdo vit nga 2020 e tutje, marrim 5% të tenderëve me më shumë pikë në këtë renditje."
    )
elif review_view in {"priority", "source_check", "routine_screen"}:
    st.caption(
        "Renditja nis me pikët më të larta të përparësisë. Kur pikët janë të barabarta, "
        "i pari del tenderi me vlerën më të lartë të parashikuar. Pikët nuk tregojnë gjasat e një shkeljeje."
    )
ranked = _picker_list()
top_choices = ranked.head(300)


def _show_main_contributions(ordered: pd.Series) -> None:
    """List the strongest effects in each direction in the same order as the bars."""
    for title, effects in (
        ("E ngritën më shumë", ordered[ordered > 0]),
        ("E ulën më shumë", ordered[ordered < 0]),
    ):
        if not effects.empty:
            st.markdown(f"**{title}**\n" + "\n".join(f"- {item}" for item in effects.head(3).index))


# Format each of the 300 options once. Avoid rescanning the entire archive per label.
choice_labels = {
    row.ocid: f"{row.procuring_entity_name[:35]} — {row.title[:60]} · {row.ocid}"
    for row in top_choices[["ocid", "procuring_entity_name", "title"]].fillna("").itertuples()
}

c_sel, c_search = st.columns([3, 2])
with c_search:
    # A tender opened from search takes precedence over an earlier manual lookup.
    incoming_ocid = st.session_state.pop("review_ocid", None)
    if incoming_ocid is not None:
        st.session_state["anomaly_manual_ocid"] = incoming_ocid
    manual = st.text_input("Ose kërko me identifikuesin OCID", key="anomaly_manual_ocid").strip()

with c_sel:
    # An OCID overrides the picker. Do not show another tender as selected.
    chosen = st.selectbox(
        "Zgjidh një tender për shqyrtim",
        list(choice_labels),
        format_func=choice_labels.__getitem__,
        index=None if manual or top_choices.empty else 0,
        disabled=bool(manual) or top_choices.empty,
        placeholder=(
            "Fshini kodin OCID për të zgjedhur nga lista"
            if manual
            else "Nuk ka tenderë në përzgjedhje"
            if top_choices.empty
            else "Zgjidh një tender"
        ),
    )

ocid = manual or chosen
if manual and not gold["ocid"].eq(manual).any():
    st.warning(
        "Nuk gjetëm tender me këtë OCID. Kontrolloni kodin ose fshijeni për të zgjedhur nga lista."
    )
elif manual and not filtered["ocid"].eq(manual).any():
    st.info("Ky tender nuk përputhet me filtrat. Po shfaqim hollësitë e tij sepse e hapët me OCID.")

if ocid and (gold["ocid"] == ocid).any():
    selected_row = gold.loc[gold["ocid"] == ocid].iloc[0]
    selected_index = selected_row.name
    r = selected_row.to_dict()
    sev = contract_severity(r)

    signal_manifest, signal_tenders = overview()
    listed = signal_tenders.loc[signal_tenders["ocid"].eq(ocid)] if signal_manifest else None
    has_signals = listed is not None and not listed.empty
    with case_slot if case_slot is not None else st.container():
        case_heading = st.header if focus_case else st.subheader
        case_heading(str(r.get("title") or "Tender pa titull"), anchor="tenderi")
        entity = r.get("procuring_entity_name")
        if pd.isna(entity) or not str(entity).strip():
            entity = "Autoritet i panjohur"
        st.caption(f"**{entity}** · OCID `{ocid}`")
        if has_signals:
            render_reasons(listed.iloc[0], signal_manifest, gold, awards)
            if (
                review_view == "complaint_model"
                and registration_point != default_registration_point
            ):
                st.caption(
                    "Këtu shihni pragun bazë të listës «Anomalitë». Pragu që zgjidhni për modelin e ankesave "
                    "ndryshon vetëm listën e atij modeli."
                )
        elif listed is None:
            st.caption(
                "Lista «Anomalitë» nuk është në dispozicion. Më poshtë shihni analizat e tjera."
            )
        else:
            st.caption(
                "Ky tender nuk figuron në listën «Anomalitë». Më poshtë shihni rezultatet e listës së zgjedhur."
            )
        if focus_case:
            st.caption("[Vlerat dhe fituesit ↓](#dosja) · [Lista e plotë ↓](#listat)")
    if manual and filtered["ocid"].eq(ocid).any() and not ranked["ocid"].eq(ocid).any():
        st.caption(
            "Ky tender nuk përfshihet në listën e zgjedhur më sipër. Detajet e tij mbeten të hapura."
        )
    # Show the reason for this list first. Other scoring methods are secondary.
    primary = st.container()
    facts = st.container()
    alternatives = st.expander("Krahaso me mënyrat e tjera të renditjes")
    if review_view == "threshold":
        ranking = st.session_state.get("anomaly_score_type", "rule_score")
        if ranking not in _score_options(
            bool(st.session_state.get("anomaly_advanced_models", False))
        ):
            ranking = "rule_score"
        cutoff = st.session_state.get("anomaly_score_threshold", PUBLISHED_RULE_THRESHOLD)
        primary.write(
            f"**{SCORE_LABELS[ranking]}** · Ky tender ka **{fmt_number(r[ranking], 3)} pikë**. "
            f"Pragu i zgjedhur është **{fmt_number(cutoff, 3)}**."
        )
    elif review_view == "agreement" and not has_signals:
        primary.write(
            f"**{fmt_number(r['model_agreement_count'])} nga {len(ensemble_families)} modele** "
            f"e veçuan këtë tender. Për të hyrë në listë duhen të paktën {minimum_model_agreement} modele."
        )
    alternatives.caption(
        "Secila listë i përgjigjet një pyetjeje tjetër. I njëjti tender mund të hyjë në "
        "një listë dhe të mbetet jashtë një tjetre."
    )
    if r.get("high_confidence") == 1 and not has_signals:
        with primary if review_view == "agreement" else alternatives:
            render_vote_reason(ocid, gold, awards)
    if registration_available:
        model_view = primary if review_view == "complaint_model" else alternatives
        with model_view:
            if pd.notna(r.get("registration_score")):
                st.markdown("**Modeli i ankesave me pragun e zgjedhur**")
                if review_view != "complaint_model":
                    st.caption(
                        "Ky model rendit tenderët sipas ngjashmërisë me raste që kanë pasur ankesë në OSHP. "
                        "Pikët (score) përcaktojnë renditjen. Pragu (threshold) është minimumi për të hyrë në listë."
                    )
                model_value, model_rank, model_flag = st.columns(3)
                model_value.metric("Vlerësimi i modelit", fmt_number(r["registration_score"], 3))
                score_year = int(r["registration_year"])
                year_count = int(registration_scores.year.eq(score_year).sum())
                model_rank.metric(
                    f"Vendi në renditjen e vitit {score_year}",
                    f"{fmt_number(r['registration_rank'])} / {fmt_number(year_count)}",
                )
                model_flag.metric(
                    "Përzgjedhja sipas modelit",
                    "Për shqyrtim" if r[registration_flag] else "Jashtë pragut",
                )
                if operating_points:
                    cutoff = next(
                        p["cutoff"]
                        for p in operating_points["points"]
                        if p["key"] == registration_point
                    )
                    result = (
                        "hyn në listën e modelit"
                        if r[registration_flag]
                        else "mbetet jashtë listës së modelit"
                    )
                    st.write(
                        f"Me pragun prej rreth **{fmt_number(cutoff, 3)} pikësh**, tenderi {result}. "
                        "Pikët tregojnë rendin e shqyrtimit. Nuk mund t’i lexoni si përqindje të gjasës për ankesë."
                    )
                if review_view != "complaint_model":
                    st.caption(REGISTRATION_POINT_NOTES[registration_point])
                st.caption(
                    "Edhe një tender jashtë pragut mund të ketë ankesë. Për të parë nëse ka pasur "
                    "shkelje duhet të verifikoni dokumentet."
                )
                if (
                    review_view == "complaint_model"
                    and registration_folder == "review_registration_v2"
                    and not (has_signals and listed.iloc[0]["likely_complaint"])
                ):
                    render_complaint_reason(r)
                if ocid in registration_explained.index:
                    with st.expander(
                        "Çfarë e ngriti ose e uli vlerësimin e modelit?",
                        expanded=review_view == "complaint_model",
                    ):
                        explained = registration_explained.loc[ocid]
                        ordered = by_label(explained)
                        st.write(
                            "CatBoost i rendit më lart tenderët që u ngjajnë rasteve me ankesë. "
                            "**Djathtas, me të kuqe**, shihni çfarë ia ngriti pikët këtij tenderi. "
                            "**Majtas, me të kaltër**, shihni çfarë ia uli pikët. "
                            "Votat e katër modeleve për anomali llogariten veçmas."
                        )
                        _show_main_contributions(ordered)
                        st.plotly_chart(
                            registration_contribution_bar(ordered),
                            use_container_width=True,
                            key="registration-contributions",
                        )
                        st.caption(
                            "Shiritat paraqesin vlera SHAP të modelit të ankesave. Ndikimi matet në log-odds. "
                            "Për shembull, +0,40 nuk do të thotë rritje prej 40%. Secila vlerë shpjegon "
                            "si reagoi modeli ndaj një veçorie. Ajo nuk është provë për tenderin dhe nuk "
                            "tregon pse u paraqit ankesa. Të dhënat për ofertuesit njihen vetëm "
                            "pas hapjes së ofertave."
                        )
                    with st.expander("Si llogariten vlerat SHAP të modelit të ankesave?"):
                        st.write(
                            "Për secilën veçori marrim mesataren e pesë trajnimeve. Grafiku përdor "
                            "shkallën logaritmike të gjasave (log-odds). Në këtë shkallë, vlera bazë "
                            f"është {fmt_number(float(explained[BASE_COLUMN]), 2)}. Kur i shtojmë të gjitha "
                            f"ndikimet, marrim {fmt_number(float(explained.sum()), 2)}."
                        )
                        st.write(
                            "Pikët në krye të faqes janë mesatarja e pesë probabiliteteve të llogaritura "
                            "nga modeli. Dy mënyrat japin renditje pothuajse të njëjta, por shuma e "
                            "shiritave nuk jep drejtpërdrejt pikët e shfaqura."
                        )
                with st.expander("Cilët tenderë përfshihen në renditje dhe në vlerësim?"):
                    st.write(
                        f"Renditja për vitin {score_year} përfshin të gjithë tenderët e atij viti "
                        f"që morën pikë ({fmt_number(year_count)}). Pa identifikim të sigurt nuk mund "
                        "ta krahasojmë tenderin me regjistrin e ankesave."
                    )
                    if operating_points and score_year == 2025:
                        assessed = operating_points["cohorts"]["2025"]["points"]["none"][
                            "population"
                        ]
                        st.write(
                            f"Për vitin 2025 mund të vlerësonim **{fmt_number(assessed)} tenderë**. "
                            f"Për {fmt_number(year_count - assessed)} të tjerët lidhja me regjistrin "
                            "mbeti e pasigurt."
                        )
                    if REGISTRATION_SAMPLE_NOTE:
                        st.caption(REGISTRATION_SAMPLE_NOTE)
                    if registration_manifest.get("scope_sq"):
                        st.caption(registration_manifest["scope_sq"])
                    st.caption(REGISTRATION_YEAR_NOTE)
            else:
                st.info(
                    "Ky tender nuk ka rezultat nga versioni i publikuar i modelit të ankesave. "
                    "Më poshtë shfaqen vetëm faktet dhe vlerësimi sipas rregullave."
                )
    if competition_available and bool(r.get("flag_no_competition")):
        competition_view = primary if review_view == "no_competition" else alternatives
        with competition_view:
            st.markdown("**Një ofertues dhe çmim afër vlerës së parashikuar**")
            estimate = r["verified_price_estimate_eur"]
            if pd.isna(estimate):
                estimate = r["estimated_value_eur"]
            amount = r["nc_awarded_eur"]
            nc_bidders, nc_price, nc_days = st.columns(3)
            nc_bidders.metric("Ofertues në procedurë të hapur", "1")
            nc_price.metric(
                "Çmimi në raport me parashikimin",
                f"{fmt_number(100 * r['nc_price_share'], 2)}%",
                help="Çmimi i vendimit pjesëtohet me vlerën e parashikuar. Përqindja shfaqet e rrumbullakosur.",
            )
            nc_days.metric(
                "Afati për dorëzimin e ofertave (ditë)",
                fmt_number(r["nc_open_days"], 1) if pd.notna(r["nc_open_days"]) else "—",
                help=(
                    f"Afati i zakonshëm për këtë procedurë është {fmt_number(r['nc_reference_open_days'])} ditë."
                    if pd.notna(r["nc_reference_open_days"])
                    else "Për këtë procedurë nuk kemi afat krahasimi."
                ),
            )
            if pd.notna(estimate) and pd.notna(amount):
                st.write(
                    f"Vlera e parashikuar ishte **{fmt_number(estimate, 2)} €**. "
                    f"Çmimi sipas vendimit ishte **{fmt_number(amount, 2)} €**. "
                    f"Dallimi është **{fmt_number(abs(amount - estimate), 2)} €**."
                )
            st.write(
                "Me vetëm një ofertues nuk mund të krahasojmë çmimin me oferta të tjera. "
                "Kontrolloni afatin, kriteret e kualifikimit dhe sa kompani mund t’i plotësonin ato."
            )
            if r.get("nc_notice_url"):
                st.markdown(f"[Njoftimi zyrtar i tenderit]({r['nc_notice_url']})")
            st.caption(
                "Në një treg të specializuar mund të ketë vetëm një ofertues të kualifikuar. "
                "Edhe në këto raste mund të ketë ankesë, për shembull për kushtet e tenderit para "
                "afatit të ofertave. Çmimin sipas vendimit e mësojmë më vonë."
            )
            with st.expander("Sa e zakonshme është pjesëmarrja e një ofertuesi të vetëm?"):
                if pd.notna(r["nc_buyer_single_bidder_share"]):
                    st.write(
                        f"Ky autoritet ka {fmt_number(r['nc_buyer_open_tenders'])} procedura të hapura "
                        "me të paktën një ofertues të regjistruar në arkiv. "
                        f"Në **{fmt_number(100 * r['nc_buyer_single_bidder_share'], 1)}%** të tyre "
                        "mori pjesë vetëm një ofertues. Për të gjitha autoritetet kjo pjesë është "
                        f"**{fmt_number(100 * competition_manifest['summary']['single_bidder_share_in_open_tenders'], 1)}%**."
                    )
                if (
                    pd.notna(r["nc_same_winner_cases_at_buyer"])
                    and r["nc_same_winner_cases_at_buyer"] > 1
                ):
                    st.write(
                        f"I njëjti operator fitoi {fmt_number(r['nc_same_winner_cases_at_buyer'])} "
                        "tenderë të tillë te ky autoritet, përfshirë këtë tender."
                    )
                if bool(r.get("nc_equals_estimate")):
                    st.write(
                        "Çmimi përputhet me parashikimin. Kur përdoren çmime për njësi, "
                        "shuma e regjistruar mund të tregojë buxhetin për furnizime ose shërbime."
                    )
                st.caption(
                    "Këto krahasime përfshijnë të gjitha vitet e arkivit. Nuk kemi ende prova të "
                    "jashtme se këto raste kanë më shumë shkelje se tenderët e tjerë."
                )
    if weighted_available and ocid in weighted_contributions.index:
        weighted_view = primary if review_view == "weighted_anomaly" else alternatives
        with weighted_view:
            st.markdown("**Renditja sipas sinjaleve të lidhura me ankesa**")
            st.caption(
                "Kjo renditje përdor vetëm sinjalet e anomalive. Sa më shumë t’i ngjajë tenderi "
                "rasteve me ankesë në të dhënat e trajnimit, aq më lart renditet. Pikët nuk janë probabilitet."
            )
            with st.expander(
                "Cilat sinjale e ngritën ose e ulën këtë vlerësim?",
                expanded=review_view == "weighted_anomaly",
            ):
                weighted_value, weighted_rank, weighted_flag = st.columns(3)
                weighted_value.metric("Vlerësimi", fmt_number(r["weighted_anomaly_score"], 3))
                weighted_rank.metric(
                    "Më i lartë se",
                    f"{fmt_number(100 * r['weighted_anomaly_rank'], 1)}% e tenderëve të vitit",
                )
                weighted_flag.metric(
                    "Përzgjedhja",
                    "Në 5% të parë të vitit"
                    if r["flag_weighted_anomaly"]
                    else "Jashtë 5% të parë të vitit",
                )
                st.markdown(
                    "Ankesën shpesh e paraqet një ofertues që humb. Kur ka vetëm një ofertues, "
                    "modeli mund të japë pak pikë. Për të shqyrtuar konkurrencën, kontrolloni "
                    "edhe rregullat për numrin e ofertuesve."
                )
                parts = weighted_contributions.loc[ocid]
                values = weighted_signals.loc[ocid]
                labelled = parts.rename(
                    index={code: _weighted_signal_label(code, values[code]) for code in parts.index}
                )
                ordered = labelled.reindex(labelled.abs().sort_values(ascending=False).index)
                if r.get("weighted_reasons"):
                    st.markdown(
                        "**Sinjalet kryesore të këtij tenderi**\n"
                        + "\n".join(
                            f"- {_weighted_signal_label(c)}"
                            for c in r["weighted_reasons"].split(";")
                            if c
                        )
                    )
                else:
                    st.markdown(
                        "Asnjë rregull i kësaj renditjeje nuk u plotësua dhe asnjë model nuk "
                        "e renditi tenderin ndër 10% më të pazakontët e vitit. Vlerësimi vjen "
                        "nga disa sinjale të vogla."
                    )
                _show_main_contributions(ordered)
                st.plotly_chart(
                    registration_contribution_bar(ordered),
                    use_container_width=True,
                    key="weighted-anomaly-contributions",
                )
                st.caption(
                    "Çdo shirit tregon ndikimin e një sinjali krahasuar me tenderin mesatar "
                    "të trajnimit. Sinjalet vijnë nga tetë modele pa etiketa (unsupervised), "
                    "krahasimi me tenderë të ngjashëm dhe rregullat që mund t’i zbatojmë para vendimit."
                )
                st.caption(
                    "Modelet mësojnë si duket një tender i zakonshëm nga vitet e mëparshme. "
                    "Peshat bazohen në ankesat e viteve 2020–2024. "
                    + (
                        "Ky tender bën pjesë në të dhënat e trajnimit. "
                        if r.get("weights_in_sample")
                        else ""
                    )
                    + "Ndikimin e masim në log-odds. Vlerësimi nuk është probabilitet i kalibruar "
                    "dhe nuk provon shkelje."
                )
    priority_view = (
        primary if review_view in {"priority", "source_check", "routine_screen"} else alternatives
    )
    with priority_view:
        st.markdown(
            f"**Përparësia sipas afatit, vlerës dhe konkurrencës**  \n{sev['emoji']} {sev['label']}"
        )
        st.caption(
            f"Tenderi ka {fmt_number(r['review_priority_score'], 2)} pikë. "
            f"Pragu për përparësi është {fmt_number(PRIORITY_THRESHOLD, 2)} pikë. "
            "Ky vlerësim llogaritet veçmas nga modeli i ankesave."
        )
        with st.expander("Si u përcaktua përparësia?"):
            if r["has_observed_single_bidder"]:
                st.caption("Në këtë llogaritje, vetëm prania e një ofertuesi nuk shton pikë.")
            if r["value_status"] in {
                "source_check_framework_price_basis",
                "framework_price_basis_not_verified",
            }:
                st.caption(
                    "Për këtë kontratë kornizë kontrolloni nëse të dyja vlerat tregojnë çmimin "
                    "për njësi apo shumën për të gjithë kontratën."
                )
                if pd.notna(r["verified_framework_source_url"]):
                    st.markdown(
                        f"[Njoftimi për kontratën publike kornizë]({r['verified_framework_source_url']})"
                    )
            if pd.notna(r["verified_price_basis"]):
                amount = fmt_eur_full(r["verified_price_amount_eur"])
                basis = (
                    "tavanin e realizimit"
                    if r["verified_price_basis"]
                    in {"framework_execution_ceiling", "contract_execution_ceiling"}
                    else "vlerën e dhënies"
                )
                st.caption(f"Për krahasim, njoftimi zyrtar përcakton {basis} në {amount}.")
                st.markdown(f"[Njoftimi zyrtar]({r['verified_price_source_url']})")
            if pd.notna(r["verified_price_estimate_eur"]):
                estimate = fmt_eur_full(r["verified_price_estimate_eur"])
                st.caption(f"Vlera e parashikuar pas korrigjimit është {estimate}.")
                st.markdown(f"[Njoftimi i korrigjimit]({r['verified_estimate_source_url']})")
            if r["screen_status"] == "routine_screen":
                st.write(
                    "Mori pjesë vetëm një ofertues. Shuma në vendime nuk e kalon parashikimin "
                    "dhe ofertuesit patën të paktën aq kohë sa zakonisht në procedurë të hapur."
                )
            if pd.notna(r["ordinary_open_reference_days"]):
                verified_deadline = pd.notna(r["verified_timing_source_url"])
                duration_label = (
                    "Afati sipas njoftimit" if verified_deadline else "Afati i regjistruar"
                )
                st.caption(
                    f"{duration_label} ishte {fmt_number(r['observed_open_days'], 2)} ditë. "
                    f"Afati i zakonshëm është {fmt_number(r['ordinary_open_reference_days'])} ditë. "
                    "Kontrolloni njoftimin dhe ndryshimet për të parë cili afat vlente këtu."
                )
                if verified_deadline:
                    st.markdown(
                        f"[Njoftimi që dokumenton afatin]({r['verified_timing_source_url']})"
                    )
            st.dataframe(
                sq_table(
                    pd.DataFrame(
                        {
                            "Kriteri": [
                                "Tejkalim i ndjeshëm i vlerës së krahasueshme",
                                "Afat dukshëm më i shkurtër se referenca",
                                "Përqendrim i vlerës me disa ofertues",
                            ],
                            "Pikët": [
                                r["award_excess_points"],
                                r["short_timing_points"],
                                r["multi_bidder_concentration_points"],
                            ],
                        }
                    ),
                    {"Pikët": 2},
                ),
                hide_index=True,
                use_container_width=True,
            )

    with facts:
        # ---- vlerat kryesore, secila e shpjeguar ----
        st.subheader("Vlerat dhe fituesit", anchor="dosja")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(
            "Vlera e parashikuar",
            fmt_eur_full(r.get("estimated_value_eur")),
            help=METRIC_HELP["estimated_value_eur"],
        )
        c2.metric(
            "Vlera sipas vendimeve",
            (fmt_eur_full(r.get("total_awarded_eur")) if _has_recorded_award(r) else "—"),
            help=METRIC_HELP["total_awarded_eur"],
        )
        ratio = r.get("awarded_value_ratio")
        days = r.get("days_tender_open")
        duration = (
            "Për verifikim"
            if pd.notna(days) and days < 0
            else (f"{fmt_number(days, 1)} ditë" if pd.notna(days) else "—")
        )
        c3.metric("Afati për dorëzimin e ofertave", duration, help=METRIC_HELP["days_tender_open"])
        if pd.notna(days) and days < 0:
            st.caption(
                f"Afati për oferta mbyllet {fmt_number(abs(days))} ditë para datës së fillimit. "
                "Kontrolloni datat në njoftimin zyrtar."
            )
        bidder_count = r.get("num_bidders")
        c4.metric(
            "Ofertues të regjistruar",
            f"{int(bidder_count)}" if pd.notna(bidder_count) else "—",
            help=METRIC_HELP["num_bidders"],
        )

        # ---- kush e fitoi ----
        a = awards[awards["ocid"] == ocid]
        if not a.empty:
            st.markdown("#### Fituesit sipas vendimeve për dhënien e kontratës")
            st.caption(
                "Emrat i morëm nga vendimet e publikuara. Sinjalet i përkasin tenderit. "
                "Ato nuk vlerësojnë kompanitë fituese."
            )
            supplier_display = a["supplier_name"].fillna("").astype(str).str.strip()
            legal = a["supplier_legal_name"].fillna("").astype(str).str.strip()
            party = a["supplier_party_id"].fillna("").astype(str).str.strip()
            supplier_display = supplier_display.where(supplier_display.ne(""), legal)
            supplier_display = supplier_display.where(
                supplier_display.ne(""), "Operator ekonomik sipas identifikuesit " + party
            ).replace(
                "Operator ekonomik sipas identifikuesit ", "Operator ekonomik i paidentifikuar"
            )
            winners = (
                a.assign(supplier_display=supplier_display)
                .groupby("supplier_display")["awarded_value_eur"]
                .sum()
                .sort_values(ascending=False)
                .reset_index()
            )
            for _, w in winners.head(5).iterrows():
                st.markdown(
                    f"- **{w['supplier_display']}** — {fmt_eur_full(w['awarded_value_eur'])}"
                )
            if len(winners) > 5:
                st.caption(
                    f"Shfaqen 5 nga {count_phrase(len(winners), 'operator ekonomik', 'operatorë ekonomikë')} "
                    "të regjistruar për këtë tender."
                )
            st.caption(
                "Vlerat sipas vendimeve nuk dëshmojnë se kontratat janë nënshkruar ose se janë kryer pagesa."
            )
        else:
            st.markdown("#### Fituesit sipas vendimeve për dhënien e kontratës")
            st.markdown("_Në arkiv mungon vendimi për dhënien e kontratës._")

        # ---- shënim për kufizimin e të dhënave ----
        if pd.notna(ratio) and ratio > 1.0:
            st.info(DATA_LIMITATION_BIDS)

    initial_view = review_view in {"threshold", "scoring", "diagnostics", "signal"}
    rule_details = (
        primary
        if initial_view
        else st.expander("Kontrollet e analizës fillestare dhe cilësia e të dhënave")
    )
    with rule_details:
        # ---- pse u shenjua: flamujt si karta ----
        st.markdown("#### Analiza fillestare")
        st.caption(
            f"Në analizën fillestare përdorëm {len(RULES)} rregulla. Vetëm {len(score_rules)} "
            "prej tyre shtojnë pikë. Në faqen Anomalitë përdorim veçmas 9 rregulla të publikuara."
        )
        flags = explain_flags(r)
        rule_arithmetic = explain_rule_score(r, published_score=float(r["rule_score"]))
        if flags:
            for flag in flags:
                st.markdown(f"**{flag['title']}**  \n{flag['detail']}")
                st.caption(_flag_kind(flag["code"]))
        else:
            st.info(
                "Ky tender nuk plotëson asnjë nga rregullat fillestare. Modelet mund ta renditin "
                "lart për arsye të tjera. Mungesa e sinjaleve nuk përjashton shkeljen."
            )
    with st.expander("Zbërthimi i pikëve të kombinuara"):
        # ---- shpjegimi ekzakt i rezultatit real të ansamblit ----
        st.markdown("#### Si u llogaritën pikët e kombinuara?")
        component_explanation = ensemble_composition.explain_record(
            selected_index,
            published_score=float(r["ensemble_score"]),
        )
        component_labels = {
            "rule_score": "Pikët sipas rregullave",
            "context_score": "Dallimet nga tenderët e ngjashëm",
            **{f"ensemble_rank_{family}": model_label(family) for family in ensemble_families},
        }
        component_explanation["component_label"] = component_explanation["component"].map(
            component_labels
        )
        st.plotly_chart(
            ensemble_contribution_bar(
                component_explanation,
                title="Kontributi i secilit përbërës në pikët e kombinuara",
            ),
            use_container_width=True,
        )
        direct_total = float(component_explanation["direct_contribution"].sum())
        centered_total = ensemble_composition.baseline_score + float(
            component_explanation["effect_vs_baseline"].sum()
        )
        st.caption(
            f"Kur mbledhim kontributet e tabelës, marrim **{fmt_number(direct_total, 6)} pikë**. "
            f"Mund të nisemi edhe nga vlera bazë e arkivit ({fmt_number(ensemble_composition.baseline_score, 6)}). "
            f"Pasi shtojmë ndikimin e secilit përbërës, marrim **{fmt_number(centered_total, 6)}**."
        )
        st.caption(
            f"Kjo llogaritje riprodhon saktësisht pikët e publikuara ({fmt_number(r['ensemble_score'], 6)}). "
            "Grafiku tregon çfarë i rriti apo uli pikët krahasuar me vlerën bazë. "
            "Nuk përcakton shkakun, nuk mat gjasat e shkeljes dhe nuk provon shkelje."
        )
        explanation_table = fmt_columns(
            component_explanation[
                [
                    "component_label",
                    "value_in_formula",
                    "weight",
                    "direct_contribution",
                    "baseline",
                    "effect_vs_baseline",
                ]
            ],
            {
                "value_in_formula": 4,
                "weight": 4,
                "direct_contribution": 6,
                "baseline": 6,
                "effect_vs_baseline": 6,
            },
        ).rename(
            columns={
                "component_label": "Përbërësi",
                "value_in_formula": "Vlera në formulë",
                "weight": "Pesha",
                "direct_contribution": "Kontributi i saktë",
                "baseline": "Vlera bazë e përbërësit",
                "effect_vs_baseline": "Ndikimi kundrejt vlerës bazë",
            }
        )
        st.dataframe(explanation_table, hide_index=True, use_container_width=True)

    with st.expander("Si llogariten pikët sipas rregullave dhe krahasimit me tenderë të ngjashëm?"):
        st.caption(
            "Secilit rregull i caktuam një peshë. Mbledhim peshat e rregullave që plotëson "
            f"tenderi dhe e pjesëtojmë shumën me {fmt_number(rule_arithmetic['normaliser'], 1)}. "
            "Rregullat me peshë zero nuk shtojnë pikë."
        )
        st.write(
            f"**{fmt_number(rule_arithmetic['raw_weight_sum'], 3)} ÷ "
            f"{fmt_number(rule_arithmetic['normaliser'], 1)} = "
            f"{fmt_number(rule_arithmetic['unclipped_score'], 3)}**. "
            "Pasi e kufizojmë rezultatin mes 0 dhe 1, tenderi merr "
            f"**{fmt_number(rule_arithmetic['reconstructed_score'], 3)} pikë**."
        )
        context_explanation = explain_context_score(
            r,
            published_score=float(r["context_score"]),
        )
        if context_explanation.drivers:
            drivers = ", ".join(
                f"«{feature_label(feature)}» (z = {_fmt_signed(value)})"
                for feature, value in context_explanation.signed_z_by_driver.items()
            )
            st.caption(
                "Për krahasimin me tenderë të ngjashëm kërkojmë veçoritë që dallojnë më shumë. "
                f"Këtu dallimin më të madh e gjejmë te {drivers}."
            )
            st.caption(
                f"Madhësia e dallimit në shkallën e standardizuar është max |z| = {fmt_number(context_explanation.max_absolute_z, 3)}. "
                "Për ta kthyer në pikë përdorim formulën "
                f"tanh(max|z|/2) = {fmt_number(context_explanation.reconstructed_score, 3)}."
            )
        else:
            st.caption(
                "Mungojnë të dhënat për të llogaritur dallimin nga tenderët e ngjashëm "
                "(vlerat z). Për këtë pjesë tenderi merr 0 pikë."
            )

    with st.expander("Krahasimi i veçorive të tenderit"):
        feature_profile = feature_deviation_profile(gold, r, ML_FEATURES, top_k=8)
        profile_view = fmt_columns(
            feature_profile,
            {"missing_rate": 3, "percentile": 3, "unusualness": 3},
        )
        for column in ("observed_value", "snapshot_median"):
            profile_view[column] = feature_profile[column].map(_fmt_feature_value)
        profile_view["feature"] = feature_profile["feature"].map(feature_label)
        profile_view["missing"] = feature_profile["missing"].map({True: "Po", False: "Jo"})
        profile_view["direction"] = feature_profile["direction"].map(
            lambda value: DIRECTION_LABELS.get(value, value)
        )
        profile_view["basis"] = feature_profile["basis"].map(
            lambda value: BASIS_LABELS.get(value, value)
        )
        st.dataframe(
            profile_view.rename(
                columns={
                    "feature": "Veçoria",
                    "observed_value": "Vlera",
                    "missing": "Mungon",
                    "missing_rate": "Pjesa e vlerave që mungojnë",
                    "snapshot_median": "Mediana e arkivit",
                    "percentile": "Percentili",
                    "direction": "Drejtimi",
                    "unusualness": "Largësia nga vlera e mesit",
                    "basis": "Baza e krahasimit",
                }
            ),
            hide_index=True,
            use_container_width=True,
        )
        st.caption(
            "Percentili tregon ku renditet vlera e këtij tenderi në të gjithë arkivin. "
            "Kur një vlerë mungon, shohim sa shpesh mungon edhe te tenderët e tjerë. "
            "Tabela përshkruan dallimet. Ajo nuk shpjegon pse ndodhin, nuk mat kontributet "
            "e modeleve dhe nuk shton pikë në rezultatin e kombinuar."
        )

    # ================================================================
    #  DETAJET TEKNIKE — të palosura, për analistët
    # ================================================================
    with st.expander("Modelet statistikore dhe shpjegimi SHAP"):
        if pd.notna(days):
            st.write(
                f"Dallimi mes datës së fillimit dhe afatit të fundit për oferta është {fmt_number(days, 1)} ditë."
            )
        st.metric(
            "Vlera sipas vendimeve / vlera e parashikuar",
            f"{fmt_number(ratio * 100, 1)}%" if pd.notna(ratio) else "—",
        )
        st.caption(METRIC_HELP["awarded_value_ratio"])
        st.markdown(
            "**Pikët e secilit model**  \n"
            "Secilin model e paraqesim në shkallën 0–1. Për pikët e kombinuara përdorim "
            "vendin e tenderit në renditjen e secilit model të zgjedhur (percentilin). "
            "Modelet e tjera, përfshirë HistGradientBoosting, mbeten jashtë formulës."
        )
        sc_cols = [
            c
            for c in [
                "rule_score",
                "context_score",
                "iso_score",
                "lof_score",
                "ee_score",
                "ocsvm_score",
                "pca_score",
                "gmm_score",
                "knn_score",
                "hbos_score",
                "hgb_score",
            ]
            if c in r
        ]
        cols = st.columns(min(len(sc_cols), 6))
        for i, c in enumerate(sc_cols):
            cols[i % 6].metric(SCORE_LABELS.get(c, c), fmt_number(r[c], 3))

        st.markdown("**Si ndikoi secili sinjal në pikë?**")
        triggered = [rl for rl in RULES if r.get(rl.code, False)]
        if triggered:
            for rl in triggered:
                contribution = (
                    f"shton {fmt_number(rl.weight / rule_arithmetic['normaliser'], 3)} pikë "
                    f"(pesha {fmt_number(rl.weight, 2)} ndarë me "
                    f"{fmt_number(rule_arithmetic['normaliser'], 0)})"
                    if rl.score_enabled
                    else "peshë 0"
                )
                st.markdown(f"- {FLAG_NARRATIVE[rl.code][0]} · _{contribution}_")
        else:
            st.markdown("_Asnjë rregull nuk u aktivizua._")

        sv_row = shap_df[shap_df["ocid"] == ocid]
        if not sv_row.empty:
            base_value = float(sv_row["base_value"].iat[0])
            values = sv_row[ML_FEATURES].iloc[0].astype(float).values
            x_value = base_value + float(values.sum())
            fig = shap_waterfall(
                [feature_label(name) for name in ML_FEATURES],
                values,
                base_value,
                x_value,
                title=f"SHAP i modelit që përafron rregullat · {ocid}",
            )
            st.plotly_chart(fig, use_container_width=True)
            st.caption(
                "Këtu SHAP tregon si ndikoi secila veçori te modeli që përpiqet të riprodhojë "
                "rregullat. Përdorim shkallën log(p/(1−p)). Ky grafik nuk shpjegon pikët e kombinuara "
                "ose kontributin e modeleve pa etiketa. Ai nuk jep një sinjal të pavarur."
            )
        st.caption(
            f"OCID: `{ocid}`  ·  Numri i tenderit: `{r.get('tender_id')}`  ·  "
            f"Metoda e prokurimit: {method_label(r.get('method'))}"
        )

st.markdown("---")

# =====================================================================
#  PJESA 2 — LISTA E PLOTË (analistë): filtra + tabelë
# =====================================================================
st.subheader("Listat për shqyrtim", anchor="listat")
st.caption(
    f"Filtrat anësorë përfshijnë {fmt_number(len(filtered))} nga {fmt_number(len(gold))} tenderë. "
    "Pamja e zgjedhur përcakton cilët prej tyre shfaqen në listë. Për hollësi, vendosni OCID-në te shqyrtimi i një tenderi më sipër."
)
empty_note = "Nuk ka tenderë që përputhen me kriterin e kësaj pamjeje dhe filtrat anësorë."
score_type = "rule_score"
threshold = PUBLISHED_RULE_THRESHOLD
if review_view == "complaint_model":
    score_type = "registration_score"
    flagged, order = _review_list(review_view)
    covered = int(filtered[score_type].notna().sum())
    st.caption(
        f"Modeli dha pikë për {fmt_number(covered)} nga {fmt_number(len(filtered))} tenderët pas filtrimit. "
        "Përzgjedhja përdor vetëm pikët e ruajtura. Regjistri i ankesave na shërben për "
        "të kontrolluar rezultatin."
    )
    if REGISTRATION_SAMPLE_NOTE:
        st.caption(REGISTRATION_SAMPLE_NOTE + " Shihni kolonën «Viti në raport me trajnimin».")
    if operating_points:
        with st.expander("Sa gabime pati me këtë prag në testimin e vitit 2025?"):
            st.caption(
                f"Në vitin 2025 ky prag përzgjodhi **{fmt_number(chosen_point['flagged_tenders'])} "
                f"nga {fmt_number(chosen_point['population'])} tenderë**.  \n"
                f"Lista përmbante {fmt_number(chosen_point['true_positive'])} tenderë me ankesë dhe "
                f"{fmt_number(chosen_point['false_positive'])} pa ankesë.  \n"
                f"{fmt_number(chosen_point['false_negative'])} tenderë me ankesë mbetën jashtë listës.  \n"
                f"Saktësia e përgjithshme ishte {fmt_number(100 * chosen_point['accuracy'], 1)}% "
                f"(pa asnjë përzgjedhje: {fmt_number(100 * no_selection['accuracy'], 1)}%)."
            )
            st.caption(
                "Saktësia përfshin edhe tenderët pa ankesë që u lanë jashtë listës. "
                "Këto shifra vlejnë vetëm për vitin 2025. Lista e faqes ndjek filtrat tuaj."
            )
    score_years = sorted(int(year) for year in registration_scores.year.unique())
    st.caption(
        f"Analizojmë të dhënat e arkivit për vitet {score_years[0]}–{score_years[-1]}. "
        "Pragu mund të japë rezultate të tjera me tenderë të rinj."
    )
elif review_view == "no_competition":
    score_type = "nc_price_share"
    if st.session_state.get("anomaly_no_competition_value") not in {None, *NO_COMPETITION_VALUES}:
        st.session_state["anomaly_no_competition_value"] = 100_000
    minimum_value = st.selectbox(
        "Vlera e parashikuar",
        list(NO_COMPETITION_VALUES),
        index=list(NO_COMPETITION_VALUES).index(100_000),
        format_func=NO_COMPETITION_VALUES.__getitem__,
        key="anomaly_no_competition_value",
    )
    flagged, order = _review_list(review_view, minimum_value=minimum_value)
    figures = competition_manifest["summary"]
    st.caption(
        "Lista përfshin procedurat e hapura me një ofertues ku çmimi ndryshon nga "
        "parashikimi me jo më shumë se 2%. Për secilin tender mund të hapni njoftimin zyrtar.  \n"
        "Kjo përputhje nuk provon shkelje dhe nuk tregon çmim të tepruar. "
        "Lista nuk është vlerësuar ende me rezultate të jashtme."
    )
    st.caption(
        "Këto raste i gjejmë drejtpërdrejt nga të dhënat, pa përdorur model. "
        "Kur ka vetëm një ofertues, mungon mundësia për të krahasuar çmimet. "
        "Kontrolloni cilat kompani mund t’i plotësonin kërkesat."
    )
    gradient = pd.DataFrame(
        [
            {
                "Ofertues": row["bidders"],
                "Tenderë (punë)": row["tenders"],
                "Çmimi (mediana), % e vlerës së parashikuar": 100 * row["median_price_share"],
                "Me çmim brenda 2% të vlerës së parashikuar (%)": 100 * row["share_at_estimate"],
            }
            for row in figures["price_by_bidders_works"]
        ]
    )
    with st.expander("Si ndryshon çmimi kur ka më shumë ofertues në tenderët për punë?"):
        st.write(
            "Për punë kemi çmimin e plotë të kontratës dhe mund t’i krahasojmë shumat "
            "pa u mbështetur në çmime për njësi. Tabela përfshin të gjitha vitet e arkivit. "
            "Mediana është vlera në mes kur i rendisim çmimet nga më i ulëti te më i larti."
        )
        st.dataframe(
            fmt_columns(
                gradient,
                {
                    "Tenderë (punë)": 0,
                    "Çmimi (mediana), % e vlerës së parashikuar": 1,
                    "Me çmim brenda 2% të vlerës së parashikuar (%)": 1,
                },
            ),
            hide_index=True,
            use_container_width=True,
        )
        register = figures["complaint_register_view"]
        within = figures["works_gap"]["within_buyers"]
        st.caption(
            "Në procedurat e hapura për punë me çmime të krahasueshme, çmimi zakonisht "
            "mbetet afër parashikimit kur ka një ofertues. Kur ka më shumë ofertues, "
            "çmimi bie në raport me parashikimin. Të njëjtën prirje e shohim te "
            f"{fmt_number(within['buyers_with_positive_difference'])} nga "
            f"{fmt_number(within['buyers'])} autoritetet që kishin mjaft tenderë për krahasim."
        )
        st.caption(
            "Këto të dhëna nuk tregojnë pse ndryshon çmimi. Kur ka më shumë oferta, ka "
            "më shumë mundësi që njëra të jetë më e lirë. Parashikimi mund të shërbejë si "
            "kufi i sipërm. Edhe vetë tenderët mund të ndryshojnë për arsye të tjera."
        )
        st.caption(
            f"Për vitet 2020–2026 regjistri i ankesave mbulon {fmt_number(register['tenders'])} "
            "tenderë të kësaj liste me vlerë të parashikuar prej të paktën 100\u00a0000\u00a0€. "
            f"Nga këta, {fmt_number(register['with_registered_complaint'])} "
            f"({fmt_number(100 * register['with_registered_complaint'] / register['tenders'], 1)}%) "
            "kishin ankesë të regjistruar. Për të gjithë tenderët që mbulon regjistri, "
            f"kjo përqindje ishte {fmt_number(100 * register['complaint_rate_all_covered_tenders'], 1)}%."
        )
elif review_view == "weighted_anomaly":
    score_type = "weighted_anomaly_score"
    flagged, order = _review_list(review_view)
    single_in_list = flagged["is_single_bidder"].eq(1).mean() if len(flagged) else 0.0
    single_overall = filtered.loc[filtered["weighted_anomaly_score"].notna(), "is_single_bidder"]
    st.caption(
        "Lista përfshin 5% e parë të tenderëve në renditjen e çdo viti, nga viti 2020. "
        "Ankesa nuk është provë shkeljeje dhe mungesa e saj nuk garanton që procedura ishte e rregullt.  \n"
        f"Me një ofertues janë {fmt_number(100 * single_in_list, 1)}% e tenderëve të listës. "
        f"Në të gjithë tenderët me pikë pas filtrimit, kjo pjesë është {fmt_number(100 * single_overall.eq(1).mean(), 1)}%."
    )
    with st.expander("Sa mirë i gjeti kjo renditje tenderët me ankesë?"):
        st.write(
            "Përdorëm tetë modele pa etiketa, krahasimet me tenderë të ngjashëm dhe rregullat "
            "që mund t’i zbatonim para vendimit. Ankesat e regjistruara përcaktuan sa peshë "
            "mori secili sinjal."
        )
        st.write(
            "Renditja tregon sa u ngjan tenderi rasteve me ankesë. Ajo nuk mat drejtpërdrejt "
            "sa i pazakontë është tenderi dhe nuk jep probabilitet për ankesë. "
            "Shpesh ankohet ofertuesi që humb, prandaj tenderët me një ofertues mund të marrin pak pikë."
        )
        study_2025 = weighted_study.get("per_year", {}).get("2025")
        if study_2025:
            st.write(
                f"Në vitin 2025, **{fmt_number(100 * study_2025['weighted_all']['registered_review_precision'])}%** "
                "e tenderëve në këtë listë kishin ankesë. Për të gjithë tenderët kjo përqindje ishte "
                f"**{fmt_number(100 * study_2025['weighted_all']['complaint_rate'])}%**. "
                "Në listën e modelit të ankesave ishte "
                f"**{fmt_number(100 * study_2025['complaint_ranker_v2']['registered_review_precision'])}%**."
            )
        st.caption(
            "Renditja vetëm sipas vlerës së parashikuar gjen më shumë ankesa. "
            "Këtë listë e mbajmë sepse tregon cilat sinjale ndikuan në renditjen e secilit tender."
        )
elif review_view in {"priority", "source_check", "routine_screen"}:
    status = "review" if review_view == "priority" else review_view
    st.caption(
        {
            "review": "Përparësia merr parasysh afatin e regjistruar, vlerat e krahasueshme dhe konkurrencën. Një ofertues më vete nuk e kalon pragun.",
            "source_check": "Verifikoni dokumentet kur afati, vlera ose rrethanat e procedurës kërkojnë sqarim.",
            "routine_screen": "Në secilin tender mori pjesë vetëm një ofertues. Shuma në vendime nuk e kalon parashikimin dhe afati nuk ishte më i shkurtër se zakonisht.",
        }[status]
    )
    score_type = "review_priority_score"
    flagged, order = _review_list(review_view)
elif review_view == "threshold":
    st.caption(
        "Krahasoni renditjet e analizës fillestare. Pragu i mëparshëm ishte 0,50 pikë sipas rregullave."
    )
    advanced_models = st.checkbox(
        "Përfshi edhe rezultatet e modeleve të veçanta",
        value=False,
        key="anomaly_advanced_models",
    )
    score_options = _score_options(advanced_models)
    c1, c2 = st.columns(2)
    score_type = c1.selectbox(
        "Rendit sipas",
        score_options,
        index=score_options.index("rule_score"),
        format_func=SCORE_LABELS.__getitem__,
        key="anomaly_score_type",
    )
    ensemble_half_percentile = float(
        gold["ensemble_score"].lt(PUBLISHED_RULE_THRESHOLD).mean() * 100
    )
    ensemble_half_note = (
        f" Për pikët e kombinuara, vlera 0,50 i përket afërsisht percentilit të "
        f"{fmt_number(ensemble_half_percentile)}-të të shpërndarjes."
        if score_type == "ensemble_score"
        else ""
    )
    threshold = c2.slider(
        "Pikët minimale",
        0.0,
        1.0,
        PUBLISHED_RULE_THRESHOLD,
        0.05,
        key="anomaly_score_threshold",
        help="Pragu kufizon listën sipas shkallës së zgjedhur. "
        "Pikët shërbejnë për renditje dhe nuk janë probabilitet i kalibruar i një shkeljeje."
        + ensemble_half_note,
    )
    flagged, order = _review_list(review_view, score_type=score_type, threshold=threshold)
elif review_view == "scoring":
    st.caption(
        "Përfshihen tenderët me të paktën një sinjal që shton pikë, edhe kur pikët janë nën 0,50. "
        "Renditja nis me pikët sipas rregullave, pastaj me pikët e kombinuara."
    )
    flagged, order = _review_list(review_view)
elif review_view == "agreement":
    st.caption(
        f"Përfshihen tenderët që të paktën {minimum_model_agreement} nga {len(ensemble_families)} "
        f"modelet i rendisin ndër {(1 - agreement_quantile):.0%} të tenderëve më të pazakontë. "
        "Renditja nis me numrin e modeleve që i sinjalizojnë, pastaj me pikët e kombinuara."
    )
    flagged, order = _review_list(review_view)
elif review_view == "diagnostics":
    st.caption(
        "Përfshihen tenderët me të paktën një kontroll të aktivizuar për cilësinë e të dhënave "
        "ose ecurinë e procedurës. Renditja nis me numrin e kontrolleve, pastaj me vlerën e parashikuar."
    )
    flagged, order = _review_list(review_view)
else:
    selected_signals = st.multiselect(
        "Zgjidh sinjalet",
        sorted(RULE_BY_CODE),
        format_func=lambda code: FLAG_NARRATIVE[code][0],
        placeholder="Zgjidh të paktën një sinjal",
        key="anomaly_review_signals",
    )
    st.caption(
        "Përfshihen të gjithë tenderët me të paktën një nga sinjalet e zgjedhura, pavarësisht "
        "nga pikët. Renditja bëhet sipas vlerës së parashikuar."
    )
    flagged, order = _review_list(review_view, selected_signals=tuple(selected_signals))
    if not selected_signals:
        empty_note = "Zgjidhni një ose disa sinjale për të parë tenderët përkatës."

c1, c2, c3, c4 = st.columns(4)
c1.metric(
    "Tenderë në listë",
    fmt_number(len(flagged)),
    help=f"{fmt_number(100 * len(flagged) / max(len(filtered), 1), 1)}% e tenderëve në përzgjedhje.",
)
c2.metric(
    "Vlera totale e parashikuar", fmt_eur_exact(flagged["estimated_value_eur"].sum(min_count=1))
)
if score_type == "nc_price_share":
    c3.metric(
        "Mediana e çmimit (% e vlerës së parashikuar)",
        f"{fmt_number(100 * flagged[score_type].median(), 1)}%" if len(flagged) else "—",
        help="100% do të thotë se kontrata u dha saktësisht me vlerën e parashikuar.",
    )
else:
    c3.metric(
        f"Mediana · {SCORE_LABELS[score_type]}",
        fmt_number(flagged[score_type].median(), 3) if len(flagged) else "—",
    )
c4.metric("Autoritete kontraktuese", fmt_number(flagged["procuring_entity_id"].nunique()))

if review_view == "threshold":
    st.plotly_chart(
        anomaly_score_hist(filtered[score_type], threshold=threshold), use_container_width=True
    )

with st.expander("Si shpërndahen sinjalet fillestare te të gjithë tenderët pas filtrimit?"):
    st.caption(
        f"Këtu përdorim {len(RULES)} kontrolle të projektit. Vetëm {len(score_rules)} prej tyre "
        "shtojnë pikë. Të tjerat tregojnë ku duhen verifikuar të dhënat ose ecuria e procedurës. "
        "Në faqen «Anomalitë» përdorim një grup tjetër me 9 flamuj të kuq."
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Tenderë të përzgjedhur", fmt_number(len(filtered)))
    c2.metric(
        "Me të paktën një sinjal që shton pikë",
        fmt_number(int(with_signal.sum())),
        help="Këtu numërohet çdo tender që merr pikë nga të paktën një rregull, edhe kur nuk arrin pragun e shqyrtimit.",
    )
    c3.metric(
        "Me të paktën një kontroll të të dhënave ose të procedurës",
        fmt_number(int(with_diagnostic.sum())),
        help="Kontrollet e cilësisë së të dhënave dhe të ecurisë së procedurës nuk shtojnë pikë.",
    )
    st.caption(
        "Një tender mund të jetë në të dy grupet. Filtrat ndryshojnë listën që shihni. Pikët mbeten të njëjta sepse janë llogaritur për të gjithë arkivin."
    )

    if not filtered.empty:
        signal_counts = pd.DataFrame(
            [
                {"Sinjali": FLAG_NARRATIVE[rule.code][0], "Tenderë": int(filtered[rule.code].sum())}
                for rule in RULES
                if rule.score_enabled
            ]
        ).sort_values("Tenderë")
        signal_counts = signal_counts[signal_counts["Tenderë"] > 0]
        if signal_counts.empty:
            st.success("Asnjë nga tenderët e përzgjedhur nuk ka sinjal që shton pikë.")
        else:
            fig = px.bar(
                signal_counts,
                x="Tenderë",
                y="Sinjali",
                orientation="h",
                text="Tenderë",
                color_discrete_sequence=[PALETTE["primary"]],
            )
            fig.update_layout(
                title="Cilat sinjale shfaqen më shpesh?",
                height=280,
                separators=", ",
                yaxis_title=None,
                xaxis_title="Numri i tenderëve",
                margin={"l": 20, "r": 20, "t": 50, "b": 20},
            )
            fig.update_xaxes(tickformat=",.0f")
            fig.update_traces(
                texttemplate="%{x:,.0f}",
                hovertemplate="%{y}<br>%{x:,.0f} tenderë<extra></extra>",
            )
            st.plotly_chart(fig, use_container_width=True)
            st.caption(
                "Çdo shirit tregon sa tenderë plotësojnë një rregull që shton pikë. I njëjti tender mund të numërohet në disa shirita."
            )

with st.expander("Të gjitha sinjalet në listën e përzgjedhur"):
    st.caption(
        "Sinjalet për shqyrtim ndikojnë në pikët sipas rregullave. Kontrollet e cilësisë "
        "së të dhënave dhe ecurisë së procedurës shfaqen gjithashtu, por nuk shtojnë pikë."
    )
    if len(flagged):
        rc = pd.Series(
            {FLAG_NARRATIVE[r.code][0]: int(flagged[r.code].sum()) for r in RULES}
        ).sort_values()
        fig = px.bar(
            rc,
            orientation="h",
            color_discrete_sequence=[PALETTE["bad"]],
            labels={"value": "Numri i tenderëve", "index": "Sinjali"},
        )
        fig.update_layout(
            height=540,
            showlegend=False,
            separators=", ",
            margin={"l": 20, "r": 20, "t": 30, "b": 20},
        )
        fig.update_xaxes(tickformat=",.0f")
        fig.update_traces(hovertemplate="%{y}<br>Tenderë: %{x:,.0f}<extra></extra>")
        st.plotly_chart(fig, use_container_width=True)

display_cols = [
    c
    for c in [
        "title",
        "procuring_entity_name",
        "release_date",
        "category",
        "method",
        "ocid",
        "estimated_value_eur",
        "total_awarded_eur",
        "was_awarded",
        "rule_score",
        "context_score",
        "ensemble_score",
        "model_agreement_count",
        "diagnostic_count",
        "review_priority_score",
        "screen_status",
        "registration_score",
        "registration_rank",
        "registration_year",
        *(
            ["weighted_anomaly_score", "weighted_reasons"]
            if review_view == "weighted_anomaly"
            else []
        ),
        *(
            [
                "nc_price_percent",
                "nc_equals_estimate",
                "nc_open_days",
                "nc_buyer_single_percent",
                "nc_same_winner_cases_at_buyer",
                "nc_notice_url",
            ]
            if review_view == "no_competition"
            else []
        ),
    ]
    if c in gold.columns
]
if review_view == "no_competition":
    # The model and rule scores say nothing about this list; leave them out of its table.
    display_cols = [
        c
        for c in display_cols
        if not c.endswith("_score")
        and c not in {"model_agreement_count", "diagnostic_count", "screen_status"}
        and not c.startswith("registration_")
    ]
if flagged.empty:
    st.info(empty_note)

page_count = (len(flagged) + REVIEW_PAGE_SIZE - 1) // REVIEW_PAGE_SIZE
page_number = 1
if page_count > 1:
    page_number = st.selectbox(
        "Faqja e rezultateve",
        list(range(1, page_count + 1)),
        key=f"anomaly_review_page_{review_view}",
    )
start = (page_number - 1) * REVIEW_PAGE_SIZE
table = flagged[display_cols].iloc[start : start + REVIEW_PAGE_SIZE].copy()
table = table.drop(columns=["was_awarded"], errors="ignore") if table.empty else table
if len(table):
    table["release_date"] = pd.to_datetime(table["release_date"]).dt.date
    table["category"] = table["category"].map(category_label)
    table["method"] = table["method"].map(method_label)
    if "screen_status" in table:
        table["screen_status"] = table["screen_status"].map(
            {status: labels["label"] for status, labels in REVIEW_SCREEN.items()}
        )
    has_award = table.apply(_has_recorded_award, axis=1)
    if "total_awarded_eur" in table:
        table.loc[~has_award, "total_awarded_eur"] = float("nan")
    if "registration_year" in table:
        table["registration_sample"] = table["registration_year"].map(_sample_label)
    table["award_status"] = has_award.map(
        {True: "Me vendim të regjistruar", False: "Pa vendim të regjistruar"}
    )
    table = table.drop(columns=["was_awarded"], errors="ignore")
    if "weighted_reasons" in table:
        table["weighted_reasons"] = table["weighted_reasons"].map(
            lambda codes: (
                "; ".join(_weighted_signal_label(c) for c in codes.split(";") if c)
                or "Kombinim sinjalesh të vogla"
            )
        )

score_col_config = {
    c: st.column_config.ProgressColumn(SCORE_LABELS[c], min_value=0.0, max_value=1.0, format="%.2f")
    for c in display_cols
    if c.endswith("_score") and c != "registration_score"
}
score_col_config.update(
    {
        "ocid": st.column_config.TextColumn("OCID"),
        "registration_score": st.column_config.NumberColumn("Vlerësimi i modelit të ankesave"),
        "registration_sample": st.column_config.TextColumn("Viti në raport me trajnimin"),
        "registration_rank": st.column_config.NumberColumn("Renditja brenda vitit", format="%d"),
        "registration_year": st.column_config.NumberColumn("Viti i studimit", format="%d"),
        "weighted_reasons": st.column_config.TextColumn("Arsyet kryesore", width="large"),
        "nc_price_percent": st.column_config.NumberColumn("Çmimi, % e vlerës së parashikuar"),
        "nc_equals_estimate": st.column_config.CheckboxColumn(
            "Saktësisht sa vlera e parashikuar",
            help="Te furnizimet dhe shërbimet me çmime për njësi kjo mund të jetë mënyrë "
            "regjistrimi e buxhetit të kontratës.",
        ),
        "nc_open_days": st.column_config.NumberColumn("Afati për dorëzimin e ofertave (ditë)"),
        "nc_buyer_single_percent": st.column_config.NumberColumn(
            "Procedura me një ofertues te autoriteti kontraktues (%)"
        ),
        "nc_same_winner_cases_at_buyer": st.column_config.NumberColumn(
            "Raste të listës me të njëjtin fitues te autoriteti kontraktues", format="%d"
        ),
        "nc_notice_url": st.column_config.LinkColumn(
            "Njoftimi zyrtar", display_text="Hap njoftimin"
        ),
        "release_date": st.column_config.DateColumn("Data e publikimit", format="DD.MM.YYYY"),
        "procuring_entity_name": st.column_config.TextColumn("Autoriteti kontraktues"),
        "category": st.column_config.TextColumn("Kategoria"),
        "method": st.column_config.TextColumn("Metoda e prokurimit"),
        "estimated_value_eur": st.column_config.NumberColumn("Vlera e parashikuar (€)"),
        "total_awarded_eur": st.column_config.NumberColumn("Vlera sipas vendimeve (€)"),
        "award_status": st.column_config.TextColumn("Vendimi për dhënien e kontratës"),
        "title": st.column_config.TextColumn("Titulli i tenderit", width="large"),
        "model_agreement_count": st.column_config.NumberColumn(
            f"Modele që e rendisin ndër {(1 - agreement_quantile):.0%} e tenderëve më të pazakontë",
            help="Numri i modeleve që e rendisin tenderin ndër më të pazakontët. Nuk përfaqëson probabilitetin e një shkeljeje.",
        ),
        "diagnostic_count": st.column_config.NumberColumn("Kontrolle të aktivizuara"),
        "screen_status": st.column_config.TextColumn("Përparësia për shqyrtim"),
    }
)
st.dataframe(
    sq_table(
        table,
        {
            "estimated_value_eur": MONEY,
            "total_awarded_eur": MONEY,
            "registration_score": 3,
            "nc_price_percent": 1,
            "nc_open_days": 1,
            "nc_buyer_single_percent": 1,
            "model_agreement_count": 0,
            "diagnostic_count": 0,
        },
    ),
    use_container_width=True,
    hide_index=True,
    column_config=score_col_config,
    height=420,
)
if page_count > 1:
    st.caption(
        f"Shfaqen tenderët {fmt_number(start + 1)}–{fmt_number(start + len(table))} "
        f"nga {fmt_number(len(flagged))}."
    )

with st.expander("Çfarë tregojnë pikët?"):
    for key in ("ensemble_score", "rule_score", "context_score"):
        st.markdown(f"**{SCORE_LABELS[key]}** — {METRIC_HELP[key]}")

with st.expander("Përkufizimet teknike të rregullave"):
    st.caption(
        "Përkufizimet origjinale të rregullave, peshat dhe kufijtë e interpretimit, për verifikimin e metodologjisë."
    )
    st.caption(RULE_TABLE_CAPTION)
    st.dataframe(rule_table_sq(rule_descriptions()), hide_index=True, use_container_width=True)
