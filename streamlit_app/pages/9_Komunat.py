"""Municipalities page (Albanian) — the 38 municipal administrations compared."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from _bootstrap import cached_dashboard_bundle, fmt_eur, kpi_row, page_header, sidebar_filters
from _charts import (
    MONEY,
    PALETTE,
    category_label,
    fmt_number,
    municipality_map,
    sq_table,
    style_chart,
)

from procurement_review.evaluation import load_registration_scores
from procurement_review.municipalities import (
    MUNICIPALITY_NAMES,
    assign_municipalities,
    load_boundaries,
    load_population,
    load_registered_complaints,
    municipality_summary,
)
from procurement_review.operating_points import load_operating_points
from thesis import paths

st.set_page_config(page_title="Komunat · Prokurimi në Kosovë", page_icon="🏛️", layout="wide")

page_header(
    "Komunat",
    "Sa tenderë shpalli secila nga 38 komunat e Kosovës? Zgjidhni një tregues për t’i krahasuar "
    "në hartë. Poshtë tabelës mund të shihni tenderët e një komune.",
)

REGISTRATION_FOLDER = "review_registration_v2"
EVIDENCE = paths.DATA / "external"


@st.cache_data(show_spinner=False)
def _boundaries() -> dict:
    """Municipality outlines; empty when the stored file does not match its source record."""
    return load_boundaries(EVIDENCE / "municipalities")


@st.cache_data(show_spinner=False)
def _municipal_context(folder: str) -> tuple[pd.Series, pd.DataFrame, pd.DataFrame]:
    """Registered complaints, model selection and population, each bound to its source."""
    manifest, scores = load_registration_scores(
        paths.MODELS / folder, paths.GOLD_TENDERS, paths.SILVER_AWARDS
    )
    labels_sha = (manifest.get("inputs") or {}).get("labels", {}).get("sha256")
    complaints = load_registered_complaints(
        EVIDENCE / "review_evaluation" / "registration" / "labels.csv", labels_sha
    )
    return complaints, scores, load_population(EVIDENCE / "municipalities")


gold = cached_dashboard_bundle()["gold"].copy()
gold["municipality"] = assign_municipalities(gold["procuring_entity_name"])
complaints, scores, population = _municipal_context(REGISTRATION_FOLDER)
if not complaints.empty:
    gold = gold.join(complaints, on="ocid")
model_cutoff_note = "me pragun e zgjedhur gjatë zhvillimit për të gjetur 95% të tenderëve me ankesë"
if not scores.empty:
    model_selected = scores.set_index("ocid")["flag_recall95"]
    operating_points = load_operating_points(
        paths.MODELS / f"{REGISTRATION_FOLDER}_operating_points.json",
        paths.GOLD_TENDERS,
        paths.SILVER_AWARDS,
        paths.MODELS / REGISTRATION_FOLDER / "scores.csv",
    )
    if operating_points:
        # The same default list as on the review page.
        default_point = next(
            point
            for point in operating_points["points"]
            if point["key"] == operating_points["default_point"]
        )
        model_selected = scores.set_index("ocid")["review_score"].ge(default_point["cutoff"])
        model_cutoff_note = "me pragun fillestar të panelit"
    gold = gold.join(model_selected.rename("model_selected"), on="ocid")

filtered = sidebar_filters(gold)
municipal = filtered.loc[filtered["municipality"].notna()]
summary = municipality_summary(
    filtered, population["population_2024"] if not population.empty else None
)
present = int(summary["tenders"].gt(0).sum())

kpi_row(
    [
        ("Komuna me tenderë në përzgjedhje", f"{present} / {len(MUNICIPALITY_NAMES)}", None),
        (
            "Tenderë të administratave komunale",
            fmt_number(len(municipal)),
            f"{fmt_number(100 * len(municipal) / len(filtered), 1)}% e tenderëve të përzgjedhur"
            if len(filtered)
            else None,
        ),
        ("Vlera e parashikuar", fmt_eur(municipal["estimated_value_eur"].sum()), None),
        (
            "Tenderë me ankesë të regjistruar",
            fmt_number(summary["complaint_tenders"].sum())
            if "complaint_tenders" in summary
            else "—",
            f"nga {fmt_number(summary['covered_tenders'].sum())} të krahasuar me regjistrin e "
            "OSHP-së"
            if "covered_tenders" in summary
            else None,
        ),
    ]
)

st.info(
    "**Numërojmë vetëm tenderët që shpall vetë komuna.** Për shembull, tenderi që shpall "
    "një spital në atë komunë nuk hyn këtu.\n\n"
    "Komunat kanë buxhete, popullsi dhe nevoja të ndryshme. Ky krahasim nuk është renditje e "
    "ligjshmërisë "
    "së prokurimit apo e punës së komunave."
)

METRICS = {
    "Numri i tenderëve": ("tenders", "count", None),
    "Vlera e parashikuar (€)": ("estimated_value_eur", "eur", None),
    "Procedura të hapura me një ofertues (%)": (
        "open_single_bidder_share",
        "share",
        "Sa shpesh pati vetëm një ofertues? Përqindjen e llogarisim vetëm për procedurat e hapura "
        "ku dihet numri i ofertuesve.",
    ),
}
if "complaint_share" in summary:
    METRICS["Tenderë me ankesë të regjistruar (%)"] = (
        "complaint_share",
        "share",
        "Sa tenderë patën të paktën një ankesë deri më 11 nëntor 2026? Përqindja përfshin "
        "vetëm tenderët e viteve 2020–2026 që mund t’i krahasojmë me regjistrin e OSHP-së.",
    )
if "model_selected_share" in summary:
    METRICS["Tenderë të përzgjedhur nga modeli i ankesave (%)"] = (
        "model_selected_share",
        "share",
        f"Nga tenderët që vlerësoi modeli, sa hynë në listë {model_cutoff_note}? "
        "Krahasojeni këtë përqindje me atë të tenderëve me ankesë të regjistruar. "
        "Modeli ka përdorur tenderët e viteve 2020–2024 gjatë trajnimit.",
    )
if "population" in summary:
    METRICS["Tenderë për 1 000 banorë"] = (
        "tenders_per_1000_residents",
        "rate",
        "Sa tenderë ka për 1 000 banorë? Përdorim popullsinë e vitit 2024 edhe kur zgjidhni vite "
        "të tjera.",
    )
    METRICS["Vlera e parashikuar për banor (€)"] = (
        "estimated_value_per_resident_eur",
        "rate",
        "Shumën e parashikuar për tenderët e zgjedhur e pjesëtojmë me numrin e banorëve në vitin "
        "2024.",
    )

st.subheader("Krahasimi i komunave")
chosen_metric = st.selectbox(
    "Zgjidh treguesin që do të krahasohet", list(METRICS), key="municipality_metric"
)
column, kind, note = METRICS[chosen_metric]
ordered = summary.loc[summary[column].notna()].sort_values(column, ascending=True)
if ordered.empty:
    st.warning("Nuk ka të dhëna për këtë tregues me filtrat e zgjedhur.")
else:
    scale = 100 if kind == "share" else 1
    hover_value = {
        "count": "%{x:,.0f} tenderë",
        "eur": "%{x:,.0f} €",
        "share": "%{x:.1f}%",
        "rate": "%{x:,.1f} €" if "(€)" in chosen_metric else "%{x:,.1f}",
    }
    bar = go.Bar(
        x=ordered[column] * scale,
        y=ordered.index.tolist(),
        orientation="h",
        marker_color=PALETTE["primary"],
        hovertemplate="%{y}: " + hover_value[kind] + "<extra></extra>",
    )
    if kind == "share":
        bar.error_x = {
            "type": "data",
            "symmetric": False,
            "array": (ordered[f"{column}_high"] - ordered[column]) * scale,
            "arrayminus": (ordered[column] - ordered[f"{column}_low"]) * scale,
            "color": PALETTE["neutral"],
            "thickness": 1,
        }
    figure = go.Figure(bar)
    figure.update_layout(xaxis_title=chosen_metric, yaxis_title="", separators=", ")
    if kind == "eur":
        figure.update_xaxes(tickformat=",~f")
    if kind == "share":
        figure.update_xaxes(ticksuffix="%")
    shapes = _boundaries()
    map_column, bar_column = st.columns([5, 4]) if shapes else (None, st.container())
    if shapes:
        divisor, decimals, suffix = {
            "share": (0.01, 1, "%"),
            "eur": (1e6, 1, " milionë €"),
            "count": (1, 0, ""),
            "rate": (1, 1, " €" if "(€)" in chosen_metric else ""),
        }[kind]
        with map_column:
            st.plotly_chart(
                municipality_map(
                    shapes,
                    summary[column] / divisor,
                    title=chosen_metric.replace("(€)", "(milionë €)")
                    if kind == "eur"
                    else chosen_metric,
                    decimals=decimals,
                    suffix=suffix,
                ),
                use_container_width=True,
                key="municipality-map",
            )
            st.caption(
                "Sa më e errët ngjyra blu, aq më e lartë vlera. Ngjyra gri tregon se mungojnë të "
                "dhënat. "
                "Kufijtë e thjeshtuar për paraqitje vijnë nga geoBoundaries (gbOpen, XKX ADM2), "
                "© kontribuesit e OpenStreetMap."
            )
    with bar_column:
        st.plotly_chart(
            style_chart(figure, height=120 + 19 * len(ordered)),
            use_container_width=True,
            key="municipality-comparison",
        )
    if note:
        st.caption(note)
    if kind == "share":
        st.caption(
            "Sa më e gjatë vija në fund të shtyllës, aq më e pasigurt është përqindja "
            "(95% Wilson confidence interval). Kjo ndodh sidomos kur ka pak tenderë."
        )

table = pd.DataFrame(index=summary.index)
table["Tenderë"] = summary["tenders"]
table["Vlera e parashikuar (€)"] = summary["estimated_value_eur"]
table["Vlera mediane (€)"] = summary["median_value_eur"]
table["Procedura të hapura me numër të publikuar ofertuesish"] = summary["open_with_bidder_data"]
table["Me një ofertues (%)"] = 100 * summary["open_single_bidder_share"]
if "complaint_share" in summary:
    table["Tenderë të krahasuar me regjistrin e OSHP-së"] = summary["covered_tenders"]
    table["Me ankesë të regjistruar në OSHP"] = summary["complaint_tenders"]
    table["Me ankesë (%)"] = 100 * summary["complaint_share"]
if "model_selected_share" in summary:
    table["Të përzgjedhur nga modeli (%)"] = 100 * summary["model_selected_share"]
if "population" in summary:
    table["Banorë (2024)"] = summary["population"]
    table["Tenderë për 1 000 banorë"] = summary["tenders_per_1000_residents"]
table = table.rename_axis("Komuna").reset_index()
# Rates with one decimal, counts and amounts without: «37,4», «29 526», whatever the browser.
one_decimal = [
    name for name in table.columns if name.endswith("(%)") or name == "Tenderë për 1 000 banorë"
]
st.dataframe(
    sq_table(
        table,
        {name: 1 if name in one_decimal else 0 for name in table.columns if name != "Komuna"},
    ),
    hide_index=True,
    use_container_width=True,
    column_config={
        name: st.column_config.NumberColumn(name) for name in table.columns if name != "Komuna"
    },
)
st.download_button(
    "Shkarko krahasimin e komunave (CSV)",
    data=table.to_csv(index=False).encode("utf-8-sig"),
    file_name="krahasimi_i_komunave.csv",
    mime="text/csv",
)
if not population.empty:
    source = json.loads((EVIDENCE / "municipalities" / "source.json").read_text())
    st.caption(
        "Për të gjitha vitet përdorim [popullsinë e vitit 2024 sipas "
        f"ASK-së]({source['source_url']}) "
        "(rezultatet e dhjetorit 2024). Për Leposaviqin, Mitrovicën e Veriut, Zubin Potokun "
        "dhe Zveçanin shifrat përfshijnë vlerësimet e ASK-së për shkak të bojkotit të regjistrimit."
    )
st.caption(
    "Prania ose mungesa e një ankese në OSHP nuk mjafton për të gjykuar nëse pati shkelje. "
    "Vlera e parashikuar është shuma e publikuar në njoftime. Kontratat kornizë dhe gabimet "
    "në njoftime mund ta rrisin këtë shumë."
)

st.subheader("Një komunë më nga afër")
options = [name for name in MUNICIPALITY_NAMES if summary.at[name, "tenders"] > 0]
if not options:
    st.warning("Asnjë komunë nuk ka tenderë me filtrat e zgjedhur.")
else:
    selected = st.selectbox("Zgjidh komunën", options, key="municipality_selected")
    rows = municipal.loc[municipal["municipality"].eq(selected)]
    line = summary.loc[selected]
    kpi_row(
        [
            ("Tenderë", fmt_number(line["tenders"]), None),
            ("Vlera e parashikuar", fmt_eur(line["estimated_value_eur"]), None),
            (
                "Procedura të hapura me një ofertues",
                f"{fmt_number(100 * line['open_single_bidder_share'], 1)}%"
                if pd.notna(line["open_single_bidder_share"])
                else "—",
                f"{fmt_number(line['open_single_bidder'])} nga "
                f"{fmt_number(line['open_with_bidder_data'])}",
            ),
            (
                "Me ankesë të regjistruar",
                f"{fmt_number(100 * line['complaint_share'], 1)}%"
                if "complaint_share" in line and pd.notna(line["complaint_share"])
                else "—",
                f"{fmt_number(line['complaint_tenders'])} nga {fmt_number(line['covered_tenders'])}"
                if "covered_tenders" in line
                else None,
            ),
        ]
    )
    left, right = st.columns(2)
    yearly = (
        rows.dropna(subset=["year"])
        .assign(year=lambda frame: frame["year"].astype(int))
        .groupby("year")
        .agg(tenders=("ocid", "size"))
        .reset_index()
    )
    with left:
        figure = go.Figure(
            go.Bar(x=yearly["year"], y=yearly["tenders"], marker_color=PALETTE["primary"])
        )
        figure.update_layout(xaxis_title="Viti", yaxis_title="Tenderë", xaxis={"dtick": 1})
        st.plotly_chart(style_chart(figure, height=300), use_container_width=True)
    with right:
        mix = rows["category"].map(category_label).value_counts().sort_values()
        figure = go.Figure(
            go.Bar(
                x=mix.to_numpy(),
                y=mix.index.tolist(),
                orientation="h",
                marker_color=PALETTE["secondary"],
            )
        )
        figure.update_layout(xaxis_title="Tenderë sipas kategorisë", yaxis_title="")
        st.plotly_chart(style_chart(figure, height=300), use_container_width=True)
    if not scores.empty:
        ranked = (
            rows.join(scores.set_index("ocid")[["review_score", "rank"]], on="ocid")
            .dropna(subset=["review_score"])
            .sort_values(["review_score", "ocid"], ascending=[False, True])
            .head(15)
        )
        st.markdown("**Cilët tenderë të kësaj komune rendit modeli në krye?**")
        st.caption(
            "Shfaqim deri në 15 tenderë me më shumë pikë nga modeli i ankesave. Edhe një tender "
            "nën pragun e përzgjedhjes mund të jetë ndër të parët e kësaj komune."
        )
        st.dataframe(
            sq_table(
                pd.DataFrame(
                    {
                        "OCID": ranked["ocid"],
                        "Titulli": ranked["title"],
                        "Viti": ranked["year"],
                        "Vlera e parashikuar (€)": ranked["estimated_value_eur"],
                        "Ofertues": ranked["num_bidders"].where(ranked["bidder_data_observed"]),
                        "Vlerësimi i modelit": ranked["review_score"].round(3),
                    }
                ),
                {"Vlera e parashikuar (€)": MONEY, "Ofertues": 0, "Vlerësimi i modelit": 3},
            ),
            hide_index=True,
            use_container_width=True,
            column_config={"Viti": st.column_config.NumberColumn(format="%d")},
        )
        titles = ranked.set_index("ocid")["title"].to_dict()
        if len(ranked):
            opened = st.selectbox(
                "Zgjidh një tender për të parë pse mori këtë vlerësim",
                ranked["ocid"].tolist(),
                key="municipality_open_ocid",
                format_func=lambda value: f"{titles.get(value, 'Pa titull')} · {value}",
            )
            if st.button("Shiko pse ka këtë vlerësim →"):
                st.session_state["review_ocid"] = str(opened)
                st.switch_page(Path(__file__).with_name("3_Anomalies.py"))
        st.caption(
            "Sa më shumë pikë (score) merr tenderi, aq më shumë i ngjan rasteve me ankesë të "
            "regjistruar. "
            "Një score 0,70 nuk do të thotë se ka 70% gjasë për shkelje."
        )
