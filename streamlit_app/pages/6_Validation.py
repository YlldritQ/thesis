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

from procurement_review.anomaly_signals import load_weighted_anomalies
from procurement_review.evaluation import load_registration_evaluation, load_review_evaluation
from procurement_review.operating_points import load_operating_points
from thesis import paths
from thesis.lineage import file_sha256
from thesis.viz import PALETTE

st.set_page_config(
    page_title="Vlerësimi i modeleve · Prokurimi në Kosovë", page_icon="🧪", layout="wide"
)
page_header(
    "Vlerësimi i modeleve",
    "A përputhen sinjalet e anomalive dhe modelet me ankesat e regjistruara në OSHP "
    "(Organi Shqyrtues i Prokurimit)? Matjet e brendshme teknike janë në fund të faqes.",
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
    st.subheader("Sa tenderë klasifikohen saktë?")
    st.info(
        "**Në një shikim.** Lista e parazgjedhur e modelit të ankesave (CatBoost, versioni 2) "
        f"përzgjedh {fmt_number(best['flagged_tenders'])} tenderë; "
        f"{fmt_number(100 * best['registered_review_precision'], 1)}% e tyre kanë ankesë të "
        "regjistruar në OSHP, por lista gjen vetëm "
        f"{fmt_number(100 * best['registered_review_recall'], 1)}% të të gjithë tenderëve me "
        "ankesë. Ankesa është shenjë e pjesshme suksesi: ajo nuk e sheh mungesën e "
        "konkurrencës, sepse tenderët me një ofertues rrallë kanë ankesë. Mungesa e ankesës "
        "nuk provon se tenderi ishte i rregullt."
    )
    st.write(
        "Suksesi është përzgjedhja e një tenderi për të cilin është regjistruar ankesë në "
        "OSHP. Një tender i përzgjedhur pa ankesë (pozitiv i rremë) dhe një tender me ankesë "
        "që mbetet jashtë përzgjedhjes (negativ i rremë) numërohen të dy si gabime. Saktësia "
        "(ang. accuracy) është pjesa e tenderëve të klasifikuar saktë: të përzgjedhur me "
        "ankesë ose të papërzgjedhur pa ankesë. Mbulimi i ankesave (ang. recall) është pjesa "
        "e tenderëve me ankesë që janë në listë. «Me ankesë brenda përzgjedhjes» (precizioni, "
        "ang. precision) është pjesa e tenderëve të listës që kanë ankesë. Pragu (ang. "
        "threshold) është vlerësimi i modelit nga i cili një tender hyn në listë."
    )
    accuracy_table = pd.DataFrame(
        [_accuracy_row(ACCURACY_LABELS[key], points[key]) for key in ("none", *point_keys)]
    )
    cutoffs = {point["key"]: point.get("cutoff") for point in accuracy["points"]}
    accuracy_table.insert(
        1,
        "Pragu (vlerësimi i modelit)",
        [
            "—" if cutoffs.get(key) is None else fmt_number(cutoffs[key], 2)
            for key in ("none", *point_keys)
        ],
    )
    st.dataframe(
        fmt_columns(accuracy_table, ACCURACY_DECIMALS),
        hide_index=True,
        use_container_width=True,
    )
    st.caption(
        "Shkurtimet në tabelë: TP = pozitiv i vërtetë (në listë, me ankesë); FP = pozitiv i "
        "rremë (në listë, pa ankesë); FN = negativ i rremë (jashtë listës, me ankesë); "
        "TN = negativ i vërtetë (jashtë listës, pa ankesë)."
    )
    st.info(
        f"Në vitin 2025, {fmt_number(nothing['registered_review_tenders'])} nga "
        f"{fmt_number(nothing['population'])} tenderë kanë ankesë, prandaj edhe pa asnjë "
        f"përzgjedhje {fmt_number(100 * nothing['accuracy'], 1)}% e tenderëve klasifikohen "
        f"saktë. Pragu i parazgjedhur, «{ACCURACY_LABELS[default_key]}», përzgjedh "
        f"{fmt_number(best['flagged_tenders'])} tenderë: {fmt_number(best['true_positive'])} "
        f"me ankesë dhe {fmt_number(best['false_positive'])} pa ankesë; "
        f"{fmt_number(best['false_negative'])} tenderë me ankesë mbeten jashtë. Gabimet janë "
        f"{fmt_number(best['errors'])} kundrejt {fmt_number(nothing['errors'])} pa asnjë "
        f"përzgjedhje dhe saktësia është {fmt_number(100 * best['accuracy'], 1)}%, edhe pse "
        f"lista mbulon vetëm {fmt_number(100 * best['registered_review_recall'], 1)}% të "
        "ankesave. Me pragun "
        f"më të gjerë, «{ACCURACY_LABELS[point_keys[-1]]}», gjenden "
        f"{fmt_number(broadest['true_positive'])} tenderë me ankesë, por gabimet janë "
        f"{fmt_number(broadest['errors'])} dhe saktësia "
        f"{fmt_number(100 * broadest['accuracy'], 1)}%."
    )
    st.caption(
        "Një listë e rrit saktësinë vetëm kur më shumë se gjysma e tenderëve të saj kanë "
        "ankesë. Pragu me saktësinë më të lartë dhe pragu me të paktën gjysmën e listës me "
        "ankesë u caktuan me vitin 2024, me modelin e trajnuar me vitet 2020–2023, dhe u "
        "zbatuan pa ndryshim. Ata u shtuan pasi rezultatet e vitit 2025 ishin parë, prandaj "
        "viti 2025 nuk është provë e re për ta."
        + (
            " Intervali 95% i përmirësimit të saktësisë së pragut të parazgjedhur, krahasuar "
            f"me mungesën e përzgjedhjes, është {_signed_points(interval['low'])} deri "
            f"{_signed_points(interval['high'])} pikë përqindjeje, pa pasigurinë e caktimit "
            "të pragut."
            if interval
            else ""
        )
        + " «Synimi i mbulimit 80%» do të thotë se pragu u caktua në vitin 2024 që lista të "
        "përfshijë të paktën 80% të tenderëve me ankesë"
        + (
            f"; në 2025 u gjet {fmt_number(100 * points['recall80']['registered_review_recall'], 1)}%."
            if "recall80" in points
            else "."
        )
        + " Pragu i parazgjedhur është i njëjtë me atë të sinjalit «Gjasë e lartë për ankesë "
        "(model)» te faqja «Anomalitë». Mungesa e ankesës në regjistër nuk provon se tenderi ishte i "
        "rregullt."
    )
    with st.expander("Bartja e pragut nga viti në vit dhe grupi i vitit 2026"):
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
            "Në vitet e zhvillimit çdo prag u caktua me rezultatet e vitit paraprak dhe u "
            "zbatua në vitin pasues; modeli nuk i kishte parë tenderët e vitit të zbatimit. "
            f"Në grupin e vitit 2026 ({fmt_number(later['none']['population'])} tenderë, "
            f"{fmt_number(later['none']['registered_review_tenders'])} me ankesë) me pragun e "
            f"parazgjedhur {selected_later}; saktësia është "
            f"{fmt_number(100 * later_default['accuracy'], 1)}% kundrejt "
            f"{fmt_number(100 * later['none']['accuracy'], 1)}% pa asnjë përzgjedhje. Grupi "
            "është shumë i vogël për përfundime."
        )
    st.download_button(
        "Shkarko vlerësimin: saktësia sipas pragjeve",
        data=(paths.MODELS / ACCURACY_REPORT).read_bytes(),
        file_name="saktesia-sipas-pragjeve.json",
        mime="application/json",
        key=f"download-{ACCURACY_REPORT}",
    )
    st.divider()


SIGNAL_STUDY_ROWS = (
    ("best_previous", "Një detektor: më i miri i vitit paraprak"),
    ("mean4", "Ensembli i katër detektorëve, mesatarja"),
    ("vote4", "Ensembli i katër detektorëve, votimi"),
    ("mean8", "Të tetë detektorët, mesatarja"),
    ("published_formula", "Formula e publikuar: 4 detektorë, rregulla, kontekst"),
    ("weighted_all", "Gjasa për ankesë nga sinjalet e anomalive"),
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
    "weighted_all": "Gjasa për ankesë nga sinjalet e anomalive",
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
        "Detektorët (modelet e pambikëqyrura, ang. unsupervised) nuk shohin ankesa: ata "
        "gjejnë tenderë që dallojnë nga tenderët e zakonshëm. Këtu çdo sinjal anomalie provohet "
        "me ankesat e regjistruara. Detektorët për vitin Y mësuan vetëm nga tenderët e viteve "
        "para Y dhe përdorën vetëm të dhëna që njihen para vendimit për dhënien e kontratës. "
        "Për çdo vit përzgjidhen 5% e parë e tenderëve. Ensembli është kombinimi i katër "
        "detektorëve. Precizioni mesatar (AP, ang. average precision): sa mirë renditja i "
        "vendos rastet pozitive në krye; 1 është renditje e përsosur."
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
            " Në 5% e parë të listës, përkundrazi, ensembli ka më shumë tenderë me ankesë se "
            f"{chosen} ({_signed(100 * top5['difference'], 1)} pikë përqindjeje, mesatarja "
            f"2022–2024; intervali 95%: {_signed(100 * top5['low'], 1)} deri "
            f"{_signed(100 * top5['high'], 1)}), "
            "dhe AP e tij është mbi mesataren e katër detektorëve të veçantë "
            f"({fmt_number(macro['mean4'], 3)} kundrejt "
            f"{fmt_number(posthoc['average_member_of_mean4'], 3)}). Përfundimi varet nga "
            "matja: ensembli është më i mirë se detektori tipik, por jo se detektori më i mirë."
        )
    st.info(
        f"Në 2025, {fmt_number(rate_2025, 1)}% e tenderëve kanë ankesë. Sipas precizionit mesatar (AP), ensembli i "
        f"katër detektorëve {verdict} detektorin e veçantë që doli më i miri në vitin paraprak, "
        f"{chosen}. Dallimi në AP, mesatarja 2022–2024, është "
        f"{_signed(ensemble_vs_single['difference'], 3)} (intervali 95%: "
        f"{_signed(ensemble_vs_single['low'], 3)} deri {_signed(ensemble_vs_single['high'], 3)})."
        + precision_note
        + " Kur pesha e çdo sinjali mësohet nga ankesat e viteve të mëparshme, AP rritet me "
        f"{_signed(weighted_vs_formula['difference'], 3)} kundrejt formulës së publikuar "
        f"(intervali 95%: {_signed(weighted_vs_formula['low'], 3)} deri "
        f"{_signed(weighted_vs_formula['high'], 3)})."
        + (
            " Megjithatë, renditja vetëm sipas vlerës së parashikuar i kalon të gjitha "
            "sinjalet e anomalive: ankesat bien te tenderët e mëdhenj me konkurrencë, jo te "
            "tenderët statistikisht të pazakontë. Anomalitë shërbejnë si arsye të "
            "shpjegueshme për shqyrtim; tenderët me gjasë për ankesë i gjen më mirë modeli "
            "i ankesave."
            if posthoc
            else ""
        )
    )
    after_award = macro.get("published_formula_after_award")
    st.caption(
        "AP mat sa lart renditen tenderët me ankesë në listë: sa më afër 1, aq më lart. Një "
        "renditje e rastësishme arrin AP sa pjesa e tenderëve me ankesë. AP nuk është saktësia "
        "(pjesa e tenderëve të klasifikuar saktë). Shkurtimet TP dhe FP janë shpjeguar më "
        "lart. Rreshti «Modeli i ankesave» është modeli që krijon sinjalin «Gjasë e lartë për "
        "ankesë» te faqja «Anomalitë». Ensembli i publikuar duket "
        "më i mirë kryesisht sepse përdor edhe fusha që njihen pas dhënies, si ditët deri te "
        "vendimi: ankesa e shtyn vendimin, prandaj këto fusha e shohin ankesën, nuk e "
        "parashikojnë."
        + (
            f" E njëjta formulë me këto fusha, por me detektorë të trajnuar vetëm me vitet e "
            f"mëparshme, arrin {fmt_number(after_award, 3)}; pjesa tjetër vjen nga detektorët "
            "e formulës së publikuar, që u trajnuan edhe me tenderët që vlerësohen."
            if after_award is not None
            else ""
        )
        + " Disa statistika krahasuese (renditja e vlerës, numri i tenderëve të autoritetit "
        "kontraktues) llogariten mbi tërë të dhënat, pa ankesa. Intervalet trajtojnë tenderët "
        "si të pavarur dhe mbajnë peshat të fiksuara, prandaj janë pak më të ngushta se "
        "pasiguria e vërtetë. Plani i provës u shkrua para ritrajnimit të detektorëve, por "
        "ankesat e të gjitha viteve ishin parë më herët. Mungesa e ankesës nuk provon se "
        "tenderi ishte i rregullt."
    )
    if posthoc:
        with st.expander("Sa tenderë me ankesë ka në listat me gjatësi të ndryshme? (2025)"):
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
    with st.expander("Sa shpesh kanë ankesë tenderët e çdo rregulli? (2020–2024)"):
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
            f"Mesatarja: {fmt_number(100 * rules['complaint_rate'], 1)}% e "
            f"{fmt_number(rules['tenders'])} tenderëve kanë ankesë. Tenderët me një ofertues "
            "kanë rrallë ankesë, sepse ankesën e paraqet zakonisht një ofertues që humb. Kjo "
            "tregon kufirin e ankesës si shenjë suksesi: ajo nuk i sheh rreziqet ku nuk ka "
            "konkurrencë. Peshat e rregullave nuk u ndryshuan."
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
        st.subheader("A gjenden tenderët me ankesë të regjistruar?")
        st.write(
            "Këtu suksesi është përzgjedhja e një tenderi për të cilin është regjistruar "
            "ankesë në OSHP. Ankesa numërohet pavarësisht nëse është në shqyrtim, është "
            "tërhequr, është refuzuar ose ka sjellë korrigjim. Kjo mat përputhjen me rastet "
            "e regjistruara."
        )
        registration_header_shown = True
    st.markdown(f"**{report_title}**")
    st.caption(
        registration["scope_sq"]
        .replace("Modeli i përditësuar", "Modeli v2")
        .replace("tenderë të arkivit", "tenderë në të dhëna")
    )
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
    # The stored conclusion is not repeated: its figures are written by hand in the frozen
    # report and one range disagrees with the table. The figures below come from the rows.
    rows_95 = [
        item
        for item in registration["comparisons"]
        if item["year"] == 2025 and "95%" in _method_text(item["method_sq"], report_name)
    ]
    if rows_95:
        shares = [100 * item["metrics"]["workload_fraction"] for item in rows_95]
        low, high = fmt_number(min(shares), 1), fmt_number(max(shares), 1)
        st.info(
            "Me synimin e mbulimit 95%, në vitin 2025 lista përmban "
            f"{low if low == high else low + '–' + high}% të tenderëve "
            "(tabela më lart). Këto janë matje të mbulimit të ankesave të regjistruara, jo "
            "saktësi e zbulimit të mashtrimit."
        )
    st.caption(
        "Mbulimi tregon sa tenderë me ankesë u gjetën. Madhësia e përzgjedhjes tregon "
        "punën që kërkohet për shqyrtim. Mungesa e ankesës në regjistër nuk provon se "
        "tenderi ishte i rregullt. Të dhënat mund të përmbajnë ndryshime pas ankesës; kjo "
        "provë nuk rindërton parashikime të kryera përpara saj."
    )
    st.download_button(
        f"Shkarko vlerësimin: {report_title[0].lower() + report_title[1:]}",
        data=(paths.MODELS / report_name).read_bytes(),
        file_name=download_name,
        mime="application/json",
        key=f"download-{report_name}",
    )
    st.divider()

if registration_header_shown:
    st.subheader("Kufizimet e modelit të ankesave (CatBoost, versioni 2)")
    st.markdown(
        "- Modeli u trajnua me tenderët e viteve 2020–2024. Viti 2025 është i vetmi vit i "
        "matur pas trajnimit, por ishte parë më herët; prandaj nuk është provë e paprekur.\n"
        "- Grupi i vitit 2026 është shumë i vogël për përfundime.\n"
        "- Historiku i ofertuesve njihet vetëm pas hapjes së ofertave; disa ankesa e "
        "paraprijnë atë moment.\n"
        "- Ankesa e regjistruar nuk është konstatim shkeljeje. Mungesa e ankesës nuk provon "
        "se tenderi ishte i rregullt.\n"
        "- Tenderët me një ofertues rrallë kanë ankesë; modeli nuk i sheh rreziqet ku nuk ka "
        "konkurrencë."
    )
    st.divider()

if external:
    st.subheader("Provat e mëparshme: urdhra korrigjues")
    st.caption(
        "Modelet krahasohen me renditjen fillestare dhe me renditjen sipas vlerës. "
        "Çdo provë tregon modelin dhe grupin përkatës. Testet e mëparshme u përdorën më pas "
        "për zhvillimin e modelit pasardhës; grupi i fundit mbeti i papërdorur deri te "
        "vlerësimi. U verifikuan urdhra të OSHP-së për anulim, korrigjim ose rivlerësim brenda "
        "180 ditëve."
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
        "Dokumentet u shqyrtuan me asistentë të inteligjencës artificiale, pa parë renditjen. "
        "Etiketat nuk janë certifikuar nga ekspertë njerëzorë të pavarur. Rastet e pazgjidhura "
        "kanë dokumente të padisponueshme dhe nuk trajtohen si rezultate negative."
    )
    st.info(
        "Këto rezultate matin gjetjen e urdhrave korrigjues në të dhëna. Nuk matin saktësinë e "
        "zbulimit të mashtrimit. Fushat e përmbledhura mund të jenë ndryshuar pas vendimit. "
        "Në provën e fundit, modeli me kontekstin e tregut dha rezultat më të dobët dhe "
        "nuk u përzgjodh për përdorim. Modeli i mëparshëm i renditjes (CatBoost) mbetet "
        "eksperimental; mungesa e një urdhri nuk e provon rregullsinë e tenderit."
    )
    st.download_button(
        "Shkarko raportin e provës",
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
    "Kontrollet teknike më poshtë matin qëndrueshmërinë dhe përputhjen me rregullat. "
    "Ato nuk përdorin etiketa të pavarura të mashtrimit dhe nuk matin sa saktë zbulohet ai."
)
c1, c2, c3 = st.columns(3)
c1.metric("Tenderë të vlerësuar", fmt_number(report.get("n_records")))
c2.metric(
    "Veçoritë hyrëse të modeleve",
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
        "Grafiku krahason tenderët e përzgjedhur sipas rregullave "
        f"(pikët ≥ {rule_threshold_text}) me ata sipas pikëve të kombinuara "
        f"(≥ {ensemble_threshold_text}). Rregullat janë edhe pjesë e kombinimit, ndaj ky "
        "krahasim nuk është verifikim i pavarur. Ky prag është më i gjerë se lista «I "
        "pazakontë sipas modeleve të pambikëqyrura» te faqja «Anomalitë», ku tenderi duhet "
        f"të jetë në 5% e parë për të paktën {agreement_text}."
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
            f"Pragu i pikëve sipas rregullave: {rule_threshold_text} · "
            f"Pragu i pikëve të kombinuara: {ensemble_threshold_text}. "
            "Këto pragje janë përcaktuar për analizën; nuk janë kufij ligjorë."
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
                " Të gjithë tenderët e sinjalizuar nga rregullat janë edhe mbi pragun e pikëve "
                "të kombinuara. Pra, njëri grup përfshihet brenda tjetrit, por numri i tenderëve ndryshon ndjeshëm."
                if confusion.get("rule_only_demoted_by_ensemble", 0) == 0
                else ""
            )
            st.info(
                f"{fmt_number(ensemble_only_share * 100, 1)}% e tenderëve mbi pragun e pikëve të kombinuara "
                "nuk e kalojnë pragun e rregullave. Kjo tregon dallim në përzgjedhje, "
                "jo shkelje të reja të zbuluara. "
                f"Pragu {ensemble_threshold_text} i pikëve të kombinuara përfshin "
                f"{fmt_number(100 * ensemble_set / max(total, 1), 1)}% të tenderëve, ndërsa pragu "
                f"i rregullave {fmt_number(100 * rule_set / max(total, 1), 1)}%." + nested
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
        "Modelet trajnohen sërish me mostra të të dhënave. Treguesi Jaccard krahason "
        "grupet e tenderëve të përzgjedhur: 0 = asnjë tender i përbashkët; "
        "1 = grupe të njëjta. Qëndrueshmëria nuk tregon nëse sinjalet janë të sakta."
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
            "Një prag më i lartë e shkurton listën për shqyrtim. Kushti për përputhjen "
            "ndërmjet modeleve mbetet i njëjtë; ndryshon vetëm pragu i renditjes."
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
            "Pragu 95% veçon 5% e parë në secilin model. Tenderi përzgjidhet kur të paktën "
            f"{agreement_text} e vendosin në këtë pjesë"
            + (
                f"; prandaj lista përmban {fmt_number(100 * at_95['flagged_share'], 1)}% të "
                f"tenderëve ({fmt_number(at_95['flagged_count'])})."
                if at_95 and at_95.get("flagged_share") is not None
                else "."
            )
        )

with tab_details:
    st.caption(
        "Këto matje ndihmojnë shqyrtimin akademik. Një etiketë sipas rregullave është "
        "një rezultat i llogaritur nga vetë sistemi, jo dëshmi e një shkeljeje të verifikuar."
    )
    with st.expander("Sa mirë i riprodhon modeli i klasifikimit etiketat sipas rregullave?"):
        st.markdown(
            "Gjatë vlerësimit të kryqëzuar (ang. cross-validation), të dhënat ndahen në pjesë për trajnim dhe testim. "
            "ROC-AUC dhe PR-AUC (sipërfaqet nën kurbën ROC dhe nën kurbën precizion–mbulim) "
            "krahasohen me etiketat sipas rregullave. Vlerat e larta "
            "tregojnë se modeli i klasifikimit i riprodhon rregullat; ato nuk e matin zbulimin e "
            "mashtrimit. Ky model përdoret për shpjegimin SHAP të rregullave."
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
            "vlerësimi bëhet me të njëjtët tenderë historikë; ai nuk provon se modeli do "
            "të funksionojë në të ardhmen."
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
