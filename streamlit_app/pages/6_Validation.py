"""Internal checks with an explicit separation from real-world detection accuracy."""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from _bootstrap import app_link, cached_validation_report, page_header
from _charts import feature_label, fmt_columns, fmt_number, model_label
from _narrative import FLAG_NARRATIVE
from _tour import start_tour

from procurement_review.anomaly_signals import load_weighted_anomalies
from procurement_review.evaluation import load_registration_evaluation, load_review_evaluation
from procurement_review.operating_points import load_operating_points
from thesis import paths
from thesis.lineage import file_sha256
from thesis.viz import PALETTE

st.set_page_config(
    page_title="Vlerësimi i modeleve · Prokurimi në Kosovë", page_icon="🧪", layout="wide"
)
start_tour("Validation")
page_header(
    "Vlerësimi i modeleve",
    "Sa dosje duhet të shqyrtojmë për të gjetur tenderët me ankesë? "
    "Listat e modelit i krahasojmë me regjistrin e Organit Shqyrtues të Prokurimit (OSHP).",
)
link_cols = st.columns(3)
with link_cols[0]:
    app_link("pages/0_Gjej_anomali.py", "Anomalitë")
with link_cols[1]:
    app_link("pages/3_Anomalies.py", "Sinjalet për shqyrtim (në hollësi)")
with link_cols[2]:
    app_link("pages/7_Krahasimi_i_Modeleve.py", "Krahasimi i modeleve")

external = load_review_evaluation(
    paths.MODELS / "review_evaluation.json", paths.GOLD_TENDERS, paths.SILVER_AWARDS
)
REGISTRATION_REPORTS = (
    (
        "review_registration_v2_evaluation.json",
        "Modeli i ankesave (CatBoost, versioni 2) kundrejt versionit 1",
        "vleresimi-sipas-ankesave-modeli-i-ri.json",
    ),
    (
        "review_registration_evaluation.json",
        "Modeli i ankesave (versioni 1) kundrejt analizës fillestare",
        "vleresimi-sipas-ankesave.json",
    ),
)
ACCURACY_REPORT = "review_registration_v2_operating_points.json"
ACCURACY_LABELS = {
    "none": "Asnjë tender i përzgjedhur",
    "fewest_errors": "Saktësia më e lartë (më pak gabime)",
    "break_even": "Të paktën gjysma e listës me ankesë",
    "recall80": "Synimi i mbulimit 80%",
    "recall90": "Synimi i mbulimit 90%",
    "recall95": "Synimi i mbulimit 95%",
}
ACCURACY_DECIMALS = {
    "Të përzgjedhur": 0,
    "Me ankesë (TP)": 0,
    "Pa ankesë (FP)": 0,
    "Jashtë, me ankesë (FN)": 0,
    "Jashtë, pa ankesë (TN)": 0,
    "Gabime (FP + FN)": 0,
    "Saktësia (%)": 1,
    "Mbulimi i ankesave (%)": 1,
    "Me ankesë brenda përzgjedhjes (%)": 1,
}


def _signed_points(share: float) -> str:
    """A difference of shares in percentage points with its sign, e.g. «+0,4»."""
    return ("+" if share >= 0 else "") + fmt_number(100 * share, 1)


def _signed(value: float, decimals: int) -> str:
    return ("+" if value >= 0 else "") + fmt_number(value, decimals)


def _accuracy_row(label: str, m: dict) -> dict:
    """One selection with all four outcomes; a share stays empty when it is undefined."""
    recall, precision = m["registered_review_recall"], m["registered_review_precision"]
    return {
        "Pragu i përzgjedhjes": label,
        "Të përzgjedhur": m["flagged_tenders"],
        "Me ankesë (TP)": m["true_positive"],
        "Pa ankesë (FP)": m["false_positive"],
        "Jashtë, me ankesë (FN)": m["false_negative"],
        "Jashtë, pa ankesë (TN)": m["true_negative"],
        "Gabime (FP + FN)": m["errors"],
        "Saktësia (%)": 100 * m["accuracy"],
        "Mbulimi i ankesave (%)": None if recall is None else 100 * recall,
        "Me ankesë brenda përzgjedhjes (%)": None if precision is None else 100 * precision,
    }


accuracy = load_operating_points(
    paths.MODELS / ACCURACY_REPORT,
    paths.GOLD_TENDERS,
    paths.SILVER_AWARDS,
    paths.MODELS / "review_registration_v2" / "scores.csv",
)
if accuracy:
    measured = accuracy["cohorts"]["2025"]
    points, default_key = measured["points"], accuracy["default_point"]
    point_keys = [point["key"] for point in accuracy["points"]]
    nothing, best, broadest = points["none"], points[default_key], points[point_keys[-1]]
    interval = (measured.get("gain_interval95") or {}).get(default_key)
    cutoffs = {point["key"]: point.get("cutoff") for point in accuracy["points"]}
    st.subheader("Sa tenderë klasifikohen saktë?")
    registered = fmt_number(nothing["registered_review_tenders"])
    st.info(
        "**Në një shikim · 2025**  \n"
        f"Nga **{fmt_number(nothing['population'])} tenderë** që krahasuam, "
        f"**{registered}** kishin të paktën një ankesë të regjistruar. "
        "Çdo tender numërohet vetëm një herë. Të dyja listat përdorin të njëjtin model."
    )
    with st.container(key="coverage_summary"):
        short_list, wide_list = st.columns(2)
        for column, name, result in (
            (short_list, "Lista fillestare", best),
            (wide_list, "Lista e zgjeruar", broadest),
        ):
            with column, st.container(border=True):
                st.markdown(
                    f"**{name} · {fmt_number(result['flagged_tenders'])} dosje për shqyrtim**"
                )
                st.markdown(
                    f"Gjetëm **{fmt_number(result['true_positive'])} nga {registered}** "
                    "tenderët me ankesë."
                )
                coverage = result["registered_review_recall"]
                if coverage is not None:
                    st.progress(
                        coverage,
                        text=f"Mbulimi i rasteve me ankesë · {fmt_number(100 * coverage, 1)}%",
                    )
                st.caption(
                    f"{fmt_number(result['false_negative'])} tenderë me ankesë mbetën jashtë listës."
                )
    st.markdown(
        "**Si ndryshon lista?** Modeli i ankesave (CatBoost v2) i jep çdo tenderi një numër "
        "pikësh (**score**). Pragu (**threshold**) është minimumi i pikëve për të hyrë në listë. "
        f"Për listën fillestare pragu është rreth {fmt_number(cutoffs[default_key], 2)}. "
        f"Kur e ulim në rreth {fmt_number(cutoffs[point_keys[-1]], 2)}, hyjnë më shumë dosje."
    )
    accuracy_table = pd.DataFrame(
        [_accuracy_row(ACCURACY_LABELS[key], points[key]) for key in ("none", *point_keys)]
    )
    accuracy_table.insert(
        1,
        "Pragu (vlerësimi i modelit)",
        [
            "—" if cutoffs.get(key) is None else fmt_number(cutoffs[key], 2)
            for key in ("none", *point_keys)
        ],
    )
    with st.expander("Krahasoni të gjitha pragjet dhe numrin e gabimeve"):
        st.dataframe(
            fmt_columns(accuracy_table, ACCURACY_DECIMALS),
            column_config={
                "Pragu i përzgjedhjes": "Mënyra e përzgjedhjes",
                "Pragu (vlerësimi i modelit)": "Pragu",
                "Të përzgjedhur": "Në listë",
                "Mbulimi i ankesave (%)": "Mbulimi (recall, %)",
                "Me ankesë brenda përzgjedhjes (%)": "Precizioni (precision, %)",
            },
            hide_index=True,
            use_container_width=True,
        )
        st.caption(
            "Kolonat «Me ankesë» dhe «Pa ankesë» ndajnë tenderët që hyjnë në listë. "
            "Dy kolonat «Jashtë» ndajnë ata që mbeten jashtë saj. Pragjet shfaqen të rrumbullakosura."
        )
    all_selected = accuracy.get("selected_per_year_all_scored", {}).get(default_key, {}).get("2025")
    if all_selected is not None and all_selected > best["flagged_tenders"]:
        with st.expander("Pse te «Anomalitë» shfaqen më shumë tenderë për vitin 2025?"):
            st.write(
                "Sinjali «Përzgjedhur nga modeli i ankesave» përdor të njëjtin prag si "
                f"lista fillestare. Në të gjithë arkivin e vitit 2025 e kaluan këtë prag "
                f"{fmt_number(all_selected)} tenderë. Vetëm {fmt_number(best['flagged_tenders'])} "
                "prej tyre mund t’i krahasonim me regjistrin e OSHP-së. Të tjerët i lamë "
                "jashtë vlerësimit."
            )
    st.markdown(
        "**Pse nuk mjafton saktësia (accuracy)?**  \n"
        f"Pa zgjedhur asnjë tender do të kishim {fmt_number(100 * nothing['accuracy'], 1)}% "
        "saktësi, sepse shumica e tenderëve nuk kanë ankesë të regjistruar. Por nuk do të "
        "gjenim asnjë rast me ankesë."
    )
    st.markdown(
        "**Si t’i lexoni rezultatet e listës fillestare?**\n\n"
        "- **Sa prej tenderëve me ankesë i gjetëm?** "
        f"{fmt_number(best['true_positive'])} nga {fmt_number(best['registered_review_tenders'])}. "
        f"Mbulimi (**recall**) është {fmt_number(100 * best['registered_review_recall'], 1)}%.\n"
        "- **Sa prej dosjeve që zgjodhëm kishin ankesë?** "
        f"{fmt_number(best['true_positive'])} nga {fmt_number(best['flagged_tenders'])}. "
        f"Precizioni (**precision**) është {fmt_number(100 * best['registered_review_precision'], 1)}%."
    )
    st.caption(
        "Kur shtuam dy pragjet e para, i kishim parë rezultatet e vitit 2025. "
        "Prandaj ky krahasim nuk është provë e re për këto dy pragje. Mungesa e ankesës në regjistër "
        "nuk provon se tenderi ishte i rregullt."
    )
    with st.expander("Çfarë quajmë gabim dhe si llogaritet saktësia?"):
        st.markdown(
            "Secili tender bie në njërin nga katër grupet. Për pragun fillestar kemi "
            "këto rezultate.\n\n"
            f"- **TP** · Në listë, me ankesë — {fmt_number(best['true_positive'])} tenderë.\n"
            f"- **FP** · Në listë, pa ankesë — {fmt_number(best['false_positive'])} tenderë.\n"
            f"- **FN** · Jashtë listës, me ankesë — {fmt_number(best['false_negative'])} tenderë.\n"
            f"- **TN** · Jashtë listës, pa ankesë — {fmt_number(best['true_negative'])} tenderë."
        )
        st.write(
            f"Në këtë matje, gabimet janë FP dhe FN. Me pragun fillestar kemi "
            f"{fmt_number(best['errors'])} gabime. Pa zgjedhur asnjë tender do të kishim "
            f"{fmt_number(nothing['errors'])} gabime. Saktësia është pjesa e të gjithë tenderëve "
            f"që u klasifikuan drejt (TP dhe TN), këtu {fmt_number(100 * best['accuracy'], 1)}%."
        )
        st.write(
            "Krahasuar me një listë bosh, saktësia rritet vetëm nëse më shumë se gjysma e "
            "dosjeve të zgjedhura kanë ankesë. Me pragun më të ulët rritet mbulimi, "
            f"por gabimet arrijnë në {fmt_number(broadest['errors'])} dhe saktësia bie "
            f"në {fmt_number(100 * broadest['accuracy'], 1)}%."
        )
        if interval:
            st.caption(
                "Krahasuar me listën bosh, intervali 95% për ndryshimin e saktësisë me "
                f"pragun fillestar shkon nga {_signed_points(interval['low'])} deri në "
                f"{_signed_points(interval['high'])} pikë përqindjeje. Intervali nuk përfshin "
                "pasigurinë që vjen nga zgjedhja e pragut."
            )
    with st.expander("Si u caktuan pragjet dhe si dolën në vitin pasues?"):
        st.write(
            "Për dy pragjet e para të modelit, kërkuam listën me më pak gabime dhe "
            "listën ku së paku gjysma e tenderëve kishin ankesë. Për të caktuar pragjet, "
            "e trajnuam modelin me vitet 2020–2023 dhe e testuam në vitin 2024. "
            "Për testimin e vitit 2025, në trajnim përfshimë edhe vitin 2024. "
            "Pragjet i mbajtëm të njëjta."
        )
        if "recall80" in points:
            st.write(
                "Për pragjet e tjera caktuam sa prej tenderëve me ankesë synonim të gjenim. "
                "Për shembull, për synimin 80% kërkuam një prag që gjatë vitit 2024 të gjente "
                "të paktën 80% të tyre. Në vitin 2025, i njëjti prag gjeti "
                f"{fmt_number(100 * points['recall80']['registered_review_recall'], 1)}%."
            )
        st.caption(
            "Tabela tregon si funksionoi secili nga dy pragjet e para një vit pasi u caktua. "
            "Tenderët e vitit të zbatimit mbetën jashtë trajnimit."
        )
        transfer_rows = [
            {
                "Viti i caktimit": step["set_on"],
                "Viti i zbatimit": step["applied_to"],
                **_accuracy_row(ACCURACY_LABELS[key], step["points"][key]),
                "Saktësia pa përzgjedhje (%)": 100
                * step["points"][key]["accuracy_without_selection"],
            }
            for step in accuracy["development"]["transfer_to_next_year"]
            for key in ("fewest_errors", "break_even")
        ]
        st.dataframe(
            fmt_columns(
                pd.DataFrame(transfer_rows),
                {**ACCURACY_DECIMALS, "Saktësia pa përzgjedhje (%)": 1},
            ),
            hide_index=True,
            use_container_width=True,
        )
        later = accuracy["cohorts"]["2026"]["points"]
        later_default = later[default_key]
        selected_later = (
            f"përzgjidhet 1 tender, {'me' if later_default['true_positive'] else 'pa'} ankesë"
            if later_default["flagged_tenders"] == 1
            else f"përzgjidhen {fmt_number(later_default['flagged_tenders'])} tenderë, "
            f"{fmt_number(later_default['true_positive'])} me ankesë"
        )
        st.caption(
            f"Në grupin e vitit 2026 kemi {fmt_number(later['none']['population'])} tenderë. "
            f"Prej tyre, {fmt_number(later['none']['registered_review_tenders'])} kanë ankesë. "
            f"Me pragun fillestar {selected_later}. Saktësia është "
            f"{fmt_number(100 * later_default['accuracy'], 1)}% kundrejt "
            f"{fmt_number(100 * later['none']['accuracy'], 1)}% pa asnjë përzgjedhje. Grupi "
            "është shumë i vogël për përfundime."
        )
    st.download_button(
        "Shkarko saktësinë sipas pragjeve (JSON)",
        data=(paths.MODELS / ACCURACY_REPORT).read_bytes(),
        file_name="saktesia-sipas-pragjeve.json",
        mime="application/json",
        key=f"download-{ACCURACY_REPORT}",
    )
    st.divider()


SIGNAL_STUDY_ROWS = (
    ("best_previous", "Detektori më i mirë i vitit paraprak"),
    ("mean4", "Ensembli i katër detektorëve, mesatarja"),
    ("vote4", "Ensembli i katër detektorëve, votimi"),
    ("mean8", "Të tetë detektorët, mesatarja"),
    ("published_formula", "Formula fillestare (4 detektorë, rregulla dhe kontekst)"),
    ("weighted_all", "Renditja sipas sinjaleve të lidhura me ankesa"),
    ("complaint_ranker_v2", "Modeli i ankesave (CatBoost, versioni 2), për krahasim"),
    ("ensemble_published", "Ensembli i publikuar, me fusha pas dhënies (jo i vlefshëm)"),
)
POSTHOC_ROWS = (
    ("value_only", "Vetëm vlera e parashikuar, pa anomali (pas planit)"),
    ("bidders_only", "Vetëm numri i ofertuesve, pa anomali (pas planit)"),
    ("value_and_bidders", "Vlera dhe numri i ofertuesve, regresion (pas planit)"),
)
CURVE_LABELS = {
    "value_only": "Vetëm vlera e parashikuar",
    "weighted_all": "Renditja sipas sinjaleve të lidhura me ankesa",
    "mean4": "Ensembli i katër detektorëve, mesatarja",
    "published_formula": "Formula e publikuar",
    "single_knn": "KNN",
    "single_hbos": "HBOS",
}
RULE_TIMING_SQ = {
    "notice_or_bid_opening": "Para dhënies",
    "after_award": "Pas dhënies",
}
AP_MEAN, LIFT = "AP, mesatarja 2022–2024", "Sa herë më shpesh se mesatarja, 2025"
_, _, signal_study = load_weighted_anomalies(
    paths.MODELS / "anomaly_signals",
    paths.DATA / "external" / "review_evaluation" / "anomaly_signals" / "results" / "results.json",
    paths.GOLD_TENDERS,
    paths.SILVER_AWARDS,
)
SIGNAL_EVIDENCE = paths.DATA / "external" / "review_evaluation" / "anomaly_signals"
posthoc = {}
if signal_study and (SIGNAL_EVIDENCE / "artifact-manifest.json").is_file():
    # The post-hoc baselines are shown only when the file is the one recorded with the study.
    recorded = json.loads((SIGNAL_EVIDENCE / "artifact-manifest.json").read_text())
    posthoc_path = SIGNAL_EVIDENCE / "posthoc-baselines.json"
    if posthoc_path.is_file() and recorded.get(posthoc_path.name) == file_sha256(posthoc_path):
        posthoc = json.loads(posthoc_path.read_text())


def _study_row(label: str, ap_mean: float, m: dict) -> dict:
    return {
        "Metoda": label,
        AP_MEAN: ap_mean,
        "AP 2025": m["average_precision"],
        "Me ankesë në 5% e parë, 2025 (%)": 100 * m["registered_review_precision"],
        LIFT: m["lift"],
        "Me ankesë (TP)": m["true_positive"],
        "Pa ankesë (FP)": m["false_positive"],
    }


if signal_study:
    macro = signal_study["macro_average_precision_2022_2024"]
    year_2025 = signal_study["per_year"]["2025"]
    st.subheader("A përputhen anomalitë me ankesat?")
    st.write(
        "Një tender mund të jetë i pazakontë edhe kur askush nuk ankohet. "
        "Detektorët kërkojnë tenderë që dallojnë nga të tjerët, pa mësuar nga ankesat. "
        "Në tabelë, «ensembli» është kombinimi i disa detektorëve."
    )
    st.markdown(
        "- **E gjithë lista.** Precizioni mesatar (**average precision**, AP) tregon sa lart "
        "renditen tenderët me ankesë. AP është 1 kur të gjithë këta tenderë dalin përpara "
        "atyre pa ankesë.\n"
        "- **Vetëm 5% e parë e listës.** Nga këto dosje, sa kanë ankesë të regjistruar? "
        "Kolona TP jep numrin me ankesë, ndërsa FP jep numrin pa ankesë."
    )
    rows = [
        _study_row(label, macro[key], year_2025[key])
        for key, label in SIGNAL_STUDY_ROWS
        if key in year_2025 and key in macro
    ]
    if posthoc:
        baseline_rows = [
            _study_row(
                label,
                posthoc["macro_average_precision_2022_2024"][key]["all"],
                posthoc["per_year"]["2025"][key]["all"],
            )
            for key, label in POSTHOC_ROWS
        ]
        rows[-2:-2] = baseline_rows
    with st.expander("Shihni rezultatet për secilën metodë"):
        st.dataframe(
            fmt_columns(
                pd.DataFrame(rows),
                {
                    AP_MEAN: 3,
                    "AP 2025": 3,
                    "Me ankesë në 5% e parë, 2025 (%)": 1,
                    LIFT: 2,
                    "Me ankesë (TP)": 0,
                    "Pa ankesë (FP)": 0,
                },
            ),
            hide_index=True,
            use_container_width=True,
        )
    decision = signal_study["decision"]
    ensemble_vs_single = signal_study["comparisons"]["D1_mean4_vs_best_previous"]
    weighted_key = next(
        key for key in signal_study["comparisons"] if key.startswith("D2_weighted_all_vs_")
    )
    weighted_vs_formula = signal_study["comparisons"][weighted_key]
    chosen_family = signal_study["best_previous_family"]["2025"]
    chosen = model_label(chosen_family)
    rate_2025 = 100 * year_2025["mean4"]["complaint_rate"]
    verdict = "e kalon" if decision["D1_ensemble_beats_single_detector"] else "nuk e kalon"
    precision_note = ""
    if posthoc and chosen_family == "knn":
        # The stored comparison is against KNN; it is shown only when KNN is the chosen detector.
        top5 = posthoc["mean4_vs_single_knn_top5_precision"]
        precision_note = (
            "\n\n**Te 5% e parë** pjesa e tenderëve me ankesë është më e lartë për "
            f"kombinimin se për {chosen}. Diferenca mesatare në vitet 2022–2024 është "
            f"{_signed(100 * top5['difference'], 1)} pikë përqindjeje "
            f"(intervali 95%: {_signed(100 * top5['low'], 1)} deri "
            f"{_signed(100 * top5['high'], 1)})."
        )
    if posthoc and "complaint_ranker_v2" in year_2025:
        # Compare only rankings from the same test year and use the stored baseline.
        value_ap = posthoc["per_year"]["2025"]["value_only"]["all"]["average_precision"]
        st.write(
            "Si pikë krahasimi (**baseline**) i renditëm tenderët nga vlera e "
            "parashikuar më e lartë te më e ulëta. Në vitin 2025 kjo renditje arriti "
            f"AP **{fmt_number(value_ap, 3)}**. Kombinimi i katër detektorëve me mesatare "
            f"arriti **{fmt_number(year_2025['mean4']['average_precision'], 3)}** dhe modeli "
            f"i ankesave **{fmt_number(year_2025['complaint_ranker_v2']['average_precision'], 3)}**."
        )
    st.caption(
        f"Në vitin 2025, {fmt_number(rate_2025, 1)}% e tenderëve kishin ankesë. "
        "Për një renditje të rastësishme do të prisnim një AP afër kësaj pjese. "
        "Rreshtat me shënimin «pas planit» janë krahasime të shtuara më vonë."
    )
    with st.expander("A jep rezultate më të mira kombinimi i katër detektorëve?"):
        st.info(
            "**Përfundimi varet nga matja.**\n\n"
            f"**Në të gjithë listën**, sipas AP, kombinimi me mesatare {verdict} "
            "detektorin e veçantë me rezultatin më të mirë të vitit paraprak. "
            f"Në vitet 2022–2024 diferenca mesatare e AP ishte "
            f"{_signed(ensemble_vs_single['difference'], 3)} (intervali 95%: "
            f"{_signed(ensemble_vs_single['low'], 3)} deri {_signed(ensemble_vs_single['high'], 3)})."
            + precision_note
        )
        if posthoc and chosen_family == "knn":
            st.write(
                f"Në vitin 2025, detektori që përdorëm për krahasim ishte {chosen}. "
                "Mesatarja e katër rezultateve individuale është një krahasim tjetër. "
                f"Në vitet 2022–2024 kjo mesatare e AP ishte "
                f"{fmt_number(posthoc['average_member_of_mean4'], 3)}, ndërsa "
                f"AP e kombinimit ishte {fmt_number(macro['mean4'], 3)}."
            )
        st.write(
            "Në një test tjetër, përdorëm ankesat e viteve të kaluara për të përcaktuar "
            "sa peshë t’i jepnim secilit sinjal. Krahasuar me formulën fillestare, "
            f"AP ndryshoi me {_signed(weighted_vs_formula['difference'], 3)} "
            f"(intervali 95%: {_signed(weighted_vs_formula['low'], 3)} deri "
            f"{_signed(weighted_vs_formula['high'], 3)})."
        )
    after_award = macro.get("published_formula_after_award")
    with st.expander("Pse rreshti i fundit nuk vlen për parashikim?"):
        st.caption(
            "Ai përdor fusha që njihen pas dhënies së kontratës. Për shembull, "
            "ankesa mund ta vonojë vendimin. Ditët e pritjes mund të pasqyrojnë "
            "një ankesë që tashmë ka ndodhur, ndaj nuk e parashikojnë atë."
        )
        if after_award is not None:
            st.write(
                "Me po ato fusha, por me detektorë të trajnuar vetëm në vitet e kaluara, "
                f"formula arriti AP {fmt_number(after_award, 3)}. Në variantin e publikuar "
                "detektorët kishin parë gjatë trajnimit edhe tenderët e testit."
            )
        st.write(
            "Për krahasimin vjetor i trajnuam detektorët me vitet e mëparshme dhe përdorëm "
            "të dhënat që njiheshin para vendimit. Disa tregues, si renditja sipas vlerës "
            "dhe numri i tenderëve të një institucioni, u llogaritën mbi tërë arkivin pa "
            "përdorur ankesat."
        )
        st.caption(
            "Për intervalet i trajtuam tenderët si të pavarur dhe i mbajtëm peshat fikse. "
            "Kjo mund ta nënvlerësojë pasigurinë. Planin e testit e hartuam para ritrajnimit "
            "të detektorëve, por ankesat e të gjitha viteve i kishim parë më herët."
        )
    if posthoc:
        with st.expander(
            "Si ndryshon përqindja e tenderëve me ankesë kur zgjerojmë listën? (2025)"
        ):
            curve = posthoc["per_year"]["2025"]
            curve_rows = [
                {
                    "Metoda": label,
                    **{
                        f"Me ankesë në {fmt_number(100 * float(share))}% e parë (%)": 100 * value
                        for share, value in curve[key]["precision_at_share"].items()
                    },
                }
                for key, label in CURVE_LABELS.items()
                if curve.get(key, {}).get("precision_at_share")
            ]
            curve_frame = pd.DataFrame(curve_rows)
            st.dataframe(
                fmt_columns(curve_frame, {c: 1 for c in curve_frame.columns if c != "Metoda"}),
                hide_index=True,
                use_container_width=True,
            )
            st.caption(
                "Pjesa e tenderëve me ankesë kur përzgjidhet 1%, 2%, 5%, 10% ose 20% e parë "
                "e vitit 2025. Viti 2025 ishte parë më herët, prandaj shifrat janë përshkruese."
            )
    with st.expander("Sa shpesh patën ankesë tenderët që shënoi secili rregull? (2020–2024)"):
        rules = signal_study["rules_2020_2024"]
        rule_rows = [
            {
                "Rregulli": FLAG_NARRATIVE[code][0] if code in FLAG_NARRATIVE else code,
                "Kur njihet": RULE_TIMING_SQ[item["timing"]],
                "Pesha në pikët sipas rregullave": item["published_weight"],
                "Tenderë": item["tenders"],
                "Me ankesë (%)": None
                if item["complaint_rate"] is None
                else 100 * item["complaint_rate"],
                "Sa herë më shpesh se mesatarja": item["lift"],
            }
            for code, item in sorted(
                rules["by_rule"].items(), key=lambda pair: -(pair[1]["lift"] or 0)
            )
            if item["tenders"]
        ]
        st.dataframe(
            fmt_columns(
                pd.DataFrame(rule_rows),
                {
                    "Pesha në pikët sipas rregullave": 2,
                    "Tenderë": 0,
                    "Me ankesë (%)": 1,
                    "Sa herë më shpesh se mesatarja": 2,
                },
            ),
            hide_index=True,
            use_container_width=True,
        )
        st.caption(
            f"Nga {fmt_number(rules['tenders'])} tenderë, {fmt_number(100 * rules['complaint_rate'], 1)}% "
            "kishin ankesë. Ankesat janë të rralla kur ka vetëm një ofertues. Zakonisht "
            "ankohet një ofertues që humb. Prandaj vetëm nga ankesat është e vështirë "
            "të vlerësojmë mungesën e konkurrencës. Peshat e rregullave mbetën të njëjta."
        )
    st.divider()


def _method_text(text: str, report_name: str) -> str:
    """Names the model version in a row label; the stored label says only «i ri» or «i mëparshëm»."""
    if "v2" in report_name:
        text = text.replace("Modeli i mëparshëm", "Modeli v1").replace("Modeli i ri", "Modeli v2")
    else:
        text = text.replace("Modeli i ri", "Modeli v1")
    text = re.sub(r"synimi (\d+)% në zhvillim", r"synimi i mbulimit \1%", text)
    return re.sub(r"pragu i zhvillimit (\d+)%", r"synimi i mbulimit \1%", text)


registration_header_shown = False
for report_name, report_title, download_name in REGISTRATION_REPORTS:
    registration = load_registration_evaluation(
        paths.MODELS / report_name, paths.GOLD_TENDERS, paths.SILVER_AWARDS
    )
    if not registration:
        continue
    if not registration_header_shown:
        st.subheader("Cili version gjeti më shumë tenderë me ankesë?")
        st.write(
            "Krahasoni rreshtat e të njëjtit vit me po aq dosje për shqyrtim. "
            "Shikoni sa tenderë me ankesë gjeti secili version. Numërojmë edhe ankesat "
            "e tërhequra, të refuzuara ose ende në shqyrtim."
        )
        registration_header_shown = True
    rows = []
    for row in registration["comparisons"]:
        m = row["metrics"]
        rows.append(
            {
                "Viti": row["year"],
                "Mënyra e përzgjedhjes": _method_text(row["method_sq"], report_name),
                "Tenderë të përzgjedhur": m["flagged_tenders"],
                "Me ankesë të regjistruar": m["flagged_registered_reviews"],
                "Mbulimi i ankesave (%)": 100 * m["registered_review_recall"]
                if m["registered_review_recall"] is not None
                else None,
                "Pjesa e tenderëve të përzgjedhur (%)": 100 * m["workload_fraction"],
                "Me ankesë brenda përzgjedhjes (%)": 100 * m["registered_review_precision"]
                if m["registered_review_precision"] is not None
                else None,
            }
        )
    # The stored conclusion is not repeated: its figures are written by hand in the frozen
    # report and one range disagrees with the table. The figures below come from the rows.
    rows_95 = [
        item
        for item in registration["comparisons"]
        if item["year"] == 2025 and "95%" in _method_text(item["method_sq"], report_name)
    ]
    with st.expander(report_title):
        if "v2" in report_name:
            st.write(
                "Versioni v2 merr parasysh kush ka ofertuar në të kaluarën, ankesat e "
                "mëparshme të ofertuesve dhe tenderët e ngjashëm. Në testet e viteve "
                "2022–2024 kërkuam sa dosje duheshin për të gjetur 80–95% të tenderëve me ankesë."
            )
        else:
            st.write(
                "Për versionin v1 përdorëm vitet 2020–2023 për trajnim dhe vitin 2024 për "
                "përzgjedhje. Pastaj e trajnuam sërish me të pesë vitet."
            )
        st.dataframe(
            fmt_columns(
                pd.DataFrame(rows),
                {
                    "Tenderë të përzgjedhur": 0,
                    "Me ankesë të regjistruar": 0,
                    "Mbulimi i ankesave (%)": 1,
                    "Pjesa e tenderëve të përzgjedhur (%)": 1,
                    "Me ankesë brenda përzgjedhjes (%)": 1,
                },
            ),
            hide_index=True,
            use_container_width=True,
        )
        if rows_95:
            shares = [100 * item["metrics"]["workload_fraction"] for item in rows_95]
            low, high = fmt_number(min(shares), 1), fmt_number(max(shares), 1)
            st.info(
                "Me synimin 95% duhej të shqyrtonim "
                f"{low if low == high else low + '–' + high}% të tenderëve të vitit 2025. "
                "Kjo përqindje tregon madhësinë e listës krahasuar me të gjithë tenderët e atij viti."
            )
        st.caption(
            registration["scope_sq"]
            .replace("Modeli i përditësuar", "Modeli v2")
            .replace("tenderë të arkivit", "tenderë në të dhëna")
        )
        st.download_button(
            "Shkarko rezultatet e krahasimit (JSON)",
            data=(paths.MODELS / report_name).read_bytes(),
            file_name=download_name,
            mime="application/json",
            key=f"download-{report_name}",
        )

if registration_header_shown:
    st.subheader("Cilat janë kufizimet e modelit të ankesave?")
    st.markdown(
        "- **A ka pasur shkelje?** Këtë duhet ta verifikojmë në dokumente. "
        "Një ankesë mund të jetë e pabazuar. Kur ka vetëm një ofertues, ankesat janë të rralla "
        "edhe nëse konkurrenca meriton shqyrtim.\n"
        "- **A do ta kishim ditur para ankesës?** Disa ankesa bëhen para hapjes së ofertave. "
        "Atëherë ende nuk e dimë kush ka ofertuar. Arkivi mund të përmbajë të dhëna "
        "të ndryshuara pas ankesës.\n"
        "- **A do të përsëritet rezultati?** Modelin v2 e trajnuam me vitet 2020–2024. "
        "Viti 2025 mbeti jashtë trajnimit, por disa rezultate i kishim parë më herët. "
        "Për vitin 2026 kemi shumë pak të dhëna për një përfundim të sigurt."
    )

if external:
    with st.expander("Testet e mëparshme për urdhrat korrigjues të OSHP-së"):
        st.write(
            "Këtu kërkuam një rezultat tjetër. A urdhëroi OSHP-ja anulim, korrigjim ose "
            "rivlerësim brenda 180 ditëve? Krahasuam modelet me renditjen fillestare "
            "dhe me renditjen sipas vlerës. Vetëm grupin e fundit e ruajtëm pa e parë deri në "
            "testin përfundimtar. Rezultatet e tjera ndihmuan në zhvillimin e modelit pasardhës."
        )
        for study in external["studies"]:
            st.markdown(f"**{study['title_sq']}**")
            st.caption(
                study["scope_sq"]
                .replace("kandidatit të ri", "modelit pasardhës")
                .replace("Kandidati i ri", "Modeli pasardhës")
            )
            display_rows = []
            for row in study["rows"]:
                metrics = study["results"]["strategies"][row["strategy"]][str(row["budget"])]
                display_rows.append(
                    {
                        "method_sq": row["method_sq"],
                        "budget": row["budget"],
                        "confirmed": metrics["verified_corrective"],
                        "unresolved": metrics["unresolved"],
                    }
                )
            table = pd.DataFrame(display_rows)
            table = table.rename(
                columns={
                    "method_sq": "Metoda",
                    "budget": "Tenderë për shqyrtim",
                    "confirmed": "Me urdhër të verifikuar",
                    "unresolved": "Të pazgjidhur",
                }
            )
            st.dataframe(
                fmt_columns(
                    table,
                    {"Tenderë për shqyrtim": 0, "Me urdhër të verifikuar": 0, "Të pazgjidhur": 0},
                ),
                hide_index=True,
                use_container_width=True,
            )
        st.caption(
            "Dokumentet i shqyrtuam me ndihmën e inteligjencës artificiale pa parë renditjen. "
            "Rezultatet nuk janë certifikuar nga ekspertë të pavarur. Kur dokumentet mungojnë, "
            "rasti mbetet i pazgjidhur dhe nuk llogaritet si rast pa urdhër."
        )
        st.info(
            "Rezultatet tregojnë sa urdhra korrigjues gjetëm. Nuk matin saktësinë e "
            "zbulimit të mashtrimit. Të dhënat mund të kenë ndryshuar pas vendimit. "
            "Modeli që përdori të dhënat e tregut dha rezultat më të dobët dhe nuk u zgjodh. "
            "Modeli i mëparshëm (CatBoost) mbetet eksperimental."
        )
        st.download_button(
            "Shkarko raportin e testimit (JSON)",
            data=(paths.MODELS / "review_evaluation.json").read_bytes(),
            file_name="vleresimi-i-renditjes.json",
            mime="application/json",
        )
    st.divider()

report = cached_validation_report()
if not report:
    st.info("Raporti i vlerësimit të modeleve nuk është i disponueshëm.")
    with st.expander("Udhëzime për mirëmbajtjen"):
        st.code("thesis pipeline run --only ml --force", language="bash")
    st.stop()


def _metric_text(value: object, digits: int = 3) -> str:
    if isinstance(value, (int, float)) and math.isfinite(value):
        return fmt_number(value, digits)
    return "—"


cv = report.get("cross_validation") or {}
stability_by_family = report.get("stability_by_ensemble_family") or {}
if not stability_by_family:
    stability_by_family = {
        family: values
        for family, values in {
            "iso": report.get("stability_isolation_forest") or {},
            "lof": report.get("stability_lof") or {},
        }.items()
        if values
    }
agree = report.get("inter_model_agreement") or {}
calib = report.get("supervised_calibration") or {}
baseline = report.get("rule_only_baseline_and_confusion") or {}

st.warning(
    "Kontrollet e mëposhtme i përkasin analizës fillestare. Ato matin qëndrueshmërinë "
    "e listave dhe përputhjen me rregullat. Nuk përdorëm etiketa të pavarura për mashtrim."
)
c1, c2, c3 = st.columns(3)
c1.metric("Tenderë të vlerësuar", fmt_number(report.get("n_records")))
c2.metric(
    "Tregues për çdo tender",
    str(report.get("n_features", "—")),
    help="Veçoritë numerike që modelet statistikore përdorin për çdo tender. "
    "Nuk janë të njëjtat me treguesit e rregullave të paraqitur te faqja «Sinjalet për "
    "shqyrtim (në hollësi)».",
)
c3.metric("Modele në kombinim", str(len(report.get("ensemble_models", []))))

tab_agreement, tab_stability, tab_details = st.tabs(
    ["Rregullat dhe modelet", "Qëndrueshmëria e rezultateve", "Vlerësime teknike"]
)

with tab_agreement:
    st.subheader("A përzgjedhin rregullat dhe modelet të njëjtët tenderë?")
    confusion = baseline.get("confusion") or {}
    rule_threshold_text = fmt_number(baseline.get("rule_flag_threshold"), 1)
    ensemble_threshold_text = fmt_number(baseline.get("ensemble_flag_threshold"), 1)
    agreement_rule = (report.get("rank_agreement_quantile_sensitivity") or {}).get(
        "minimum_models_agreeing"
    )
    agreement_text = (
        f"{fmt_number(agreement_rule)} nga {fmt_number(len(report.get('ensemble_models', [])))} "
        "modele"
        if agreement_rule
        else "shumicën e modeleve"
    )
    st.caption(
        "Këtu kthehemi te analiza fillestare. Grafiku krahason dy lista. Në të parën hyjnë "
        f"tenderët me të paktën {rule_threshold_text} pikë sipas rregullave. Në të dytën "
        f"hyjnë ata me të paktën {ensemble_threshold_text} pikë të kombinuara. "
        "Të dyja listat përdorin rregullat, ndaj krahasimi nuk është kontroll i pavarur."
    )
    if not confusion:
        st.info("Krahasimi me rregullat nuk është i disponueshëm.")
    else:
        comparison = pd.DataFrame(
            [
                {"Grupi": "Të dyja mënyrat", "Tenderë": confusion.get("both_flagged", 0)},
                {
                    "Grupi": "Vetëm rregullat",
                    "Tenderë": confusion.get("rule_only_demoted_by_ensemble", 0),
                },
                {
                    "Grupi": "Vetëm pikët e kombinuara",
                    "Tenderë": confusion.get("ensemble_only_ml_unvalidated", 0),
                },
                {"Grupi": "Asnjëra", "Tenderë": confusion.get("neither", 0)},
            ]
        )
        fig = px.bar(
            comparison,
            x="Tenderë",
            y="Grupi",
            orientation="h",
            text="Tenderë",
            color_discrete_sequence=[PALETTE["primary"]],
        )
        fig.update_traces(texttemplate="%{x:,.0f}", textposition="outside", cliponaxis=False)
        fig.update_layout(
            height=300,
            xaxis_title="Numri i tenderëve",
            yaxis_title=None,
            yaxis_autorange="reversed",
            xaxis_rangemode="tozero",
            margin={"l": 10, "r": 65, "t": 15, "b": 15},
            showlegend=False,
        )
        fig.update_layout(separators=", ")
        fig.update_xaxes(tickformat=",~f")
        st.plotly_chart(fig, use_container_width=True)
        st.caption(
            "Këto pragje i zgjodhëm për analizën. Ato nuk janë kufij ligjorë. Te «Anomalitë», "
            "sinjali «Tender i pazakontë sipas modeleve» ka kusht tjetër. Së paku "
            f"{agreement_text} duhet ta renditin tenderin ndër 5% më të pazakontët."
        )
        ensemble_only_share = baseline.get("pct_ensemble_that_is_ml_only")
        if isinstance(ensemble_only_share, (int, float)):
            total = int(comparison["Tenderë"].sum())
            ensemble_set = confusion.get("both_flagged", 0) + confusion.get(
                "ensemble_only_ml_unvalidated", 0
            )
            rule_set = confusion.get("both_flagged", 0) + confusion.get(
                "rule_only_demoted_by_ensemble", 0
            )
            nested = (
                " Të gjithë tenderët e listës së parë gjenden edhe në të dytën."
                if confusion.get("rule_only_demoted_by_ensemble", 0) == 0
                else ""
            )
            st.info(
                f"Me rregullat përzgjodhëm **{fmt_number(rule_set)}** tenderë "
                f"({fmt_number(100 * rule_set / max(total, 1), 1)}% të totalit). "
                f"Me pikët e kombinuara përzgjodhëm **{fmt_number(ensemble_set)}** "
                f"({fmt_number(100 * ensemble_set / max(total, 1), 1)}% të totalit)." + nested
            )
            st.caption(
                f"Nga tenderët e listës së dytë, {fmt_number(ensemble_only_share * 100, 1)}% "
                "nuk hynë në listën e parë. Pa i shqyrtuar dosjet nuk dimë sa prej tyre kanë shkelje."
            )
        with st.expander("Shifrat e krahasimit"):
            st.dataframe(
                fmt_columns(comparison, {"Tenderë": 0}), hide_index=True, use_container_width=True
            )
    st.subheader("Çfarë duhet për verifikim të mëtejshëm?")
    st.markdown(
        "Një shqyrtues duhet të lexojë dokumentet e një mostre tenderësh, duke përfshirë "
        "edhe raste pa sinjale. Përfundimet e këtij shqyrtimi duhen mbajtur të ndara "
        "nga rregullat që prodhuan sinjalet. Një rast i pashqyrtuar nuk llogaritet "
        "si rast pa shkelje."
    )
    with st.expander("Protokolli për shqyrtimin manual"):
        st.markdown(
            "Mostra përfshin katër grupe: sinjalizim nga të dyja mënyrat, vetëm nga "
            "rregullat, vetëm nga pikët e kombinuara dhe nga asnjëra."
        )
        st.code("thesis report audit-sample", language="bash")
        st.caption("Protokolli i plotë: docs/manual_audit_protocol.md")

with tab_stability:
    st.subheader("A përzgjidhen të njëjtët tenderë kur analiza përsëritet?")
    st.caption(
        "E trajnojmë modelin disa herë me mostra të ndryshme dhe krahasojmë listat. "
        "Treguesi Jaccard është 1 kur listat kanë po të njëjtët tenderë dhe 0 kur nuk kanë "
        "asnjë tender të përbashkët. Edhe një model i qëndrueshëm mund të gabojë."
    )
    stability_rows = [
        {
            "Modeli": model_label(family),
            "Ngjashmëria e grupeve (Jaccard)": values.get("mean_jaccard"),
            "Përputhja në krye të renditjes": values.get("mean_top_overlap"),
            "Përsëritje": values.get("runs"),
            "Pjesa e të dhënave në mostër": values.get("sample_frac"),
            "Pragu i percentilit": values.get("flag_quantile", values.get("threshold")),
        }
        for family, values in stability_by_family.items()
    ]
    if not stability_rows:
        st.info("Matjet e qëndrueshmërisë nuk janë të disponueshme.")
    else:
        stability_frame = pd.DataFrame(stability_rows)
        plot_frame = stability_frame.dropna(subset=["Ngjashmëria e grupeve (Jaccard)"])
        if not plot_frame.empty:
            fig = px.bar(
                plot_frame.sort_values("Ngjashmëria e grupeve (Jaccard)"),
                x="Ngjashmëria e grupeve (Jaccard)",
                y="Modeli",
                orientation="h",
                text_auto=".3f",
                color_discrete_sequence=[PALETTE["primary"]],
            )
            fig.update_layout(
                height=max(260, 55 * len(plot_frame)),
                xaxis_range=[0, 1],
                yaxis_title=None,
                margin={"l": 10, "r": 20, "t": 15, "b": 15},
            )
            fig.update_layout(separators=", ")
            st.plotly_chart(fig, use_container_width=True)
        st.caption(
            "Ky vlerësim mbështetet në një numër të kufizuar përsëritjesh brenda së njëjtës "
            "bashkësi të dhënash. "
            "Nuk jep intervale që matin pasigurinë dhe nuk vërteton rezultatet në të dhëna të reja."
        )
        with st.expander("Parametrat dhe matjet e përsëritjeve"):
            st.dataframe(
                fmt_columns(
                    stability_frame,
                    {
                        "Ngjashmëria e grupeve (Jaccard)": 3,
                        "Përputhja në krye të renditjes": 3,
                        "Përsëritje": 0,
                        "Pjesa e të dhënave në mostër": 2,
                        "Pragu i percentilit": 2,
                    },
                ),
                hide_index=True,
                use_container_width=True,
            )

    vote_sensitivity = report.get("rank_agreement_quantile_sensitivity") or {}
    quantiles = vote_sensitivity.get("quantiles") or {}
    if quantiles:
        st.subheader("Sa tenderë përzgjidhen kur ndryshon pragu?")
        st.caption(
            "Këtu ndryshojmë sa tenderë marrim nga kreu i renditjes së secilit model. "
            "Numri i modeleve që duhet të pajtohen mbetet i njëjtë."
        )
        sensitivity_rows = [
            {
                "Pragu i renditjes": f"{scenario.get('quantile', 0):.0%}",
                "Tenderë": scenario.get("flagged_count"),
                "Pjesa e tenderëve të përzgjedhur (%)": None
                if scenario.get("flagged_share") is None
                else 100 * scenario["flagged_share"],
                "Ngjashmëria me përzgjedhjen bazë": scenario.get("membership_jaccard_vs_declared"),
            }
            for scenario in sorted(quantiles.values(), key=lambda value: value.get("quantile", 0))
        ]
        st.dataframe(
            fmt_columns(
                pd.DataFrame(sensitivity_rows),
                {
                    "Tenderë": 0,
                    "Pjesa e tenderëve të përzgjedhur (%)": 1,
                    "Ngjashmëria me përzgjedhjen bazë": 3,
                },
            ),
            hide_index=True,
            use_container_width=True,
        )
        at_95 = next(
            (v for v in quantiles.values() if abs(v.get("quantile", 0) - 0.95) < 1e-9), None
        )
        st.caption(
            "Në këtë tabelë, pragu 95% do të thotë që marrim 5% e parë të renditjes së "
            f"secilit model. Një tender hyn në listë kur së paku {agreement_text} e renditin aty."
            + (
                f" Kështu, lista përmban {fmt_number(100 * at_95['flagged_share'], 1)}% të "
                f"tenderëve ({fmt_number(at_95['flagged_count'])})."
                if at_95 and at_95.get("flagged_share") is not None
                else ""
            )
        )

with tab_details:
    st.caption(
        "Këtu përdorim etiketat që vetë sistemi ua jep tenderëve sipas rregullave. "
        "Një etiketë tregon nëse tenderi e kaloi pragun e pikëve. Për të verifikuar "
        "një shkelje duhet të lexojmë dosjen."
    )
    with st.expander("Sa mirë i riprodhon modeli i klasifikimit etiketat sipas rregullave?"):
        st.markdown(
            "Gjatë vlerësimit të kryqëzuar (ang. cross-validation), të dhënat ndahen në pjesë për trajnim dhe testim. "
            "ROC-AUC dhe PR-AUC (sipërfaqet nën kurbën ROC dhe nën kurbën precizion–mbulim) "
            "krahasohen me etiketat sipas rregullave. Vlerat e larta "
            "tregojnë se modeli i klasifikimit i riprodhon rregullat. Matjet nuk tregojnë "
            "sa raste mashtrimi gjejmë. Me SHAP shohim çfarë ndikoi në rezultatin e këtij modeli."
        )
        st.caption(
            f"Pragu i etiketës sipas rregullave: {_metric_text(report.get('rule_label_threshold'), 1)}"
        )
        if cv.get("rocauc_mean") is None:
            st.info("Vlerësimi i kryqëzuar nuk është i disponueshëm.")
        else:
            c1, c2, c3 = st.columns(3)
            c1.metric("ROC-AUC mesatare", _metric_text(cv.get("rocauc_mean"), 4))
            c2.metric("PR-AUC mesatare", _metric_text(cv.get("prauc_mean"), 4))
            c3.metric("Pjesë të vlerësimit të kryqëzuar", str(cv.get("n_splits", "—")))
            fig = go.Figure()
            for key, label, color in (
                ("rocauc_per_fold", "ROC-AUC", PALETTE["primary"]),
                ("prauc_per_fold", "PR-AUC", PALETTE["secondary"]),
            ):
                values = cv.get(key) or []
                fig.add_trace(
                    go.Bar(
                        name=label,
                        x=[str(i + 1) for i in range(len(values))],
                        y=values,
                        marker_color=color,
                        hovertemplate="Pjesa %{x}<br>%{y:.4f}<extra>%{fullData.name}</extra>",
                    )
                )
            fig.update_layout(
                barmode="group",
                height=300,
                xaxis_title="Pjesa e vlerësimit të kryqëzuar",
                yaxis_title="Matja kundrejt etiketave sipas rregullave",
                yaxis_range=[0, 1],
                legend={"orientation": "h", "y": 1.15},
                margin={"l": 10, "r": 15, "t": 40, "b": 15},
            )
            fig.update_layout(separators=", ")
            st.plotly_chart(fig, use_container_width=True)
            st.caption(
                f"Devijimi standard: ROC-AUC = {_metric_text(cv.get('rocauc_std'), 4)}; "
                f"PR-AUC = {_metric_text(cv.get('prauc_std'), 4)}."
            )

    with st.expander("Sa ngjajnë renditjet e modeleve me njëra-tjetrën?"):
        st.markdown(
            "Korrelacioni Spearman është 1 për renditje të njëjta dhe −1 për renditje "
            "të kundërta. Vlera afër zeros tregon lidhje të dobët ndërmjet renditjeve. "
            "Dallimet nuk provojnë se kombinimi i modeleve është më i saktë."
        )
        if agree.get("spearman_matrix"):
            mat = pd.DataFrame(agree["spearman_matrix"]).round(2)
            labels = {name: model_label(name.removesuffix("_score")) for name in mat}
            mat = mat.rename(index=labels, columns=labels)
            fig = px.imshow(
                mat, text_auto=".2f", color_continuous_scale="RdBu", zmin=-1, zmax=1, aspect="auto"
            )
            fig.update_layout(
                height=480,
                coloraxis_colorbar_title="Spearman",
                margin={"l": 10, "r": 20, "t": 20, "b": 20},
            )
            fig.update_layout(separators=", ")
            st.plotly_chart(fig, use_container_width=True)
            st.caption(
                f"Mesatarja mes çifteve: {_metric_text(agree.get('mean_pairwise'))} · "
                f"Më e ulëta: {_metric_text(agree.get('min_pairwise'))} · "
                f"Më e larta: {_metric_text(agree.get('max_pairwise'))}"
            )
        else:
            st.info("Matrica e ngjashmërisë nuk është e disponueshme.")

    with st.expander("Sa ndryshojnë rezultatet kur hiqen disa veçori hyrëse?"):
        st.markdown(
            "Modelet ritrajnohen me më pak veçori hyrëse dhe renditjet e tyre krahasohen. "
            "Edhe kur përdoren vetëm fushat e njohura para rezultatit të procedurës, "
            "testimi përdor po ata tenderë nga arkivi. Ende nuk dimë si do të funksionojë "
            "modeli me tenderë të rinj."
        )
        subsets = (report.get("deployed_score_feature_ablation") or {}).get("subsets") or {}
        subset_labels = {
            "raw_fact_only": "Vetëm treguesit bazë",
            "pre_outcome_fields_snapshot": "Pa të dhënat për rezultatin e procedurës",
        }
        if not subsets:
            st.info("Ky kontroll nuk është i disponueshëm.")
        for subset_name, subset in subsets.items():
            st.markdown(f"**{subset_labels.get(subset_name, subset_name)}**")
            family_rows = [
                {
                    "Modeli": model_label(family),
                    "Korrelacioni i renditjeve": values.get("spearman_rank_correlation"),
                    "Jaccard për 5% në krye": values.get("top_5pct_jaccard"),
                    "Tenderë të përbashkët në krye": values.get("top_5pct_overlap_count"),
                }
                for family, values in (subset.get("families") or {}).items()
            ]
            if family_rows:
                st.dataframe(
                    fmt_columns(
                        pd.DataFrame(family_rows),
                        {
                            "Korrelacioni i renditjeve": 3,
                            "Jaccard për 5% në krye": 3,
                            "Tenderë të përbashkët në krye": 0,
                        },
                    ),
                    hide_index=True,
                    use_container_width=True,
                )
            ensemble_comparison = subset.get("ensemble_comparison") or {}
            if ensemble_comparison:
                st.caption(
                    "Pikët e kombinuara · Korrelacioni: "
                    f"{_metric_text(ensemble_comparison.get('spearman_rank_correlation'))} · "
                    "Jaccard për 5% në krye: "
                    f"{_metric_text(ensemble_comparison.get('top_5pct_jaccard'))}"
                )
            st.caption(
                "Veçoritë e përdorura: "
                + ", ".join(feature_label(name) for name in subset.get("features_used", []))
            )

    with st.expander("Kalibrimi kundrejt etiketës sipas rregullave"):
        st.markdown(
            "Grafiku krahason parashikimin e modelit të klasifikimit me shpeshtësinë e etiketave pozitive "
            "sipas rregullave. Një vlerë e ECE-së afër zeros tregon përputhje me këto etiketa. "
            "As parashikimi dhe as ECE nuk janë probabilitet i një shkeljeje reale."
        )
        bins_df = pd.DataFrame(calib.get("bins") or [])
        if bins_df.empty or not {"mean_pred", "mean_actual"}.issubset(bins_df):
            st.info("Matjet e kalibrimit nuk janë të disponueshme.")
        else:
            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=bins_df["mean_pred"],
                    y=bins_df["mean_actual"],
                    mode="lines+markers",
                    name="Modeli i klasifikimit",
                    line={"color": PALETTE["primary"]},
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=[0, 1],
                    y=[0, 1],
                    mode="lines",
                    name="Përputhje e plotë",
                    line={"color": PALETTE["accent"], "dash": "dash"},
                )
            )
            fig.update_layout(
                height=360,
                xaxis_title="Parashikimi mesatar për etiketën sipas rregullave",
                yaxis_title="Shpeshtësia e etiketave pozitive sipas rregullave",
                xaxis_range=[0, 1],
                yaxis_range=[0, 1],
                legend={"orientation": "h", "y": 1.15},
                margin={"l": 10, "r": 20, "t": 40, "b": 20},
            )
            fig.update_layout(separators=", ")
            st.plotly_chart(fig, use_container_width=True)
            st.metric("Gabimi i kalibrimit (ECE)", _metric_text(calib.get("ece"), 4))

    with st.expander("Të dhëna teknike (në anglisht)"):
        st.json(report)
