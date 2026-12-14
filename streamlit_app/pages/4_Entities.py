"""Entities page (Albanian) — contracting authorities and documented economic-operator groupings."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import plotly.express as px
import streamlit as st
from _bootstrap import (
    cached_dashboard_bundle,
    fmt_eur,
    page_header,
)
from _charts import (
    MONEY,
    PALETTE,
    category_label,
    fmt_columns,
    fmt_number,
    lorenz_curve,
    method_label,
    sq_table,
)
from _narrative import METRIC_HELP

from thesis.domain.features import (
    normalise_supplier_business_id,
)
from thesis.domain.features import (
    supplier_key as supplier_group_key,
)

st.set_page_config(
    page_title="Autoritetet dhe operatorët ekonomikë · Prokurimi në Kosovë",
    page_icon="🏢",
    layout="wide",
)

page_header(
    "Autoritetet dhe operatorët ekonomikë",
    "Te «Autoritetet kontraktuese» shihni cilat kompani zgjodhi një institucion. Te «Operatorët "
    "ekonomikë» kërkoni një kompani për të parë cilat institucione e zgjodhën.",
)

dashboard = cached_dashboard_bundle()
gold = dashboard["gold"]
awards = dashboard["awards"]
entities = dashboard["entities"].copy()
suppliers = dashboard["suppliers"].copy()


def _mode_or_none(values: pd.Series) -> str | None:
    clean = values.dropna().astype(str).str.strip()
    clean = clean[clean.ne("")]
    return clean.mode().iat[0] if not clean.empty else None


def _with_supplier_keys(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    out["supplier_key"] = supplier_group_key(out)
    business_id = out["supplier_business_id"].map(normalise_supplier_business_id)
    names = out["supplier_name"].fillna("").astype(str).str.strip()
    party_ids = out.get("supplier_party_id", pd.Series(index=out.index, dtype=object))
    party_uids = out.get("supplier_uid", pd.Series(index=out.index, dtype=object))
    source_party = party_ids.fillna("").astype(str).str.strip()
    source_party = source_party.where(
        source_party.ne(""), party_uids.fillna("").astype(str).str.strip()
    )
    out["identity_source"] = "unidentified"
    out.loc[source_party.ne(""), "identity_source"] = "source_party_id_fallback"
    out.loc[names.ne(""), "identity_source"] = "name_fallback"
    out.loc[business_id.notna(), "identity_source"] = "business_id"
    out.loc[out["supplier_key"].isna(), "identity_source"] = "unidentified"
    return out


def _fallback_supplier_summary(award_rows: pd.DataFrame, tender_rows: pd.DataFrame) -> pd.DataFrame:
    """Compatibility view for a pre-migration gold artifact.

    Newly generated gold data already contains these columns. This branch
    keeps the page honest while an older local artifact awaits rebuilding.
    """
    keyed = _with_supplier_keys(award_rows)
    keyed["awarded_value_eur"] = pd.to_numeric(keyed["awarded_value_eur"], errors="coerce").fillna(
        0.0
    )
    total_value = float(keyed["awarded_value_eur"].sum())
    keyed = keyed.dropna(subset=["supplier_key"]).copy()
    competition_columns = ["ocid", "is_single_bidder"]
    if "bidder_data_observed" not in keyed:
        if "bidder_data_observed" in tender_rows:
            competition_columns.append("bidder_data_observed")
        else:
            # A legacy artifact encoded unknown counts as zero. Do not reuse
            # that field as observed competition; keep the derived rate blank.
            keyed["bidder_data_observed"] = False
    keyed = keyed.merge(
        tender_rows[competition_columns].drop_duplicates("ocid"), on="ocid", how="left"
    )
    keyed["single_bidder_observed"] = keyed["is_single_bidder"].where(keyed["bidder_data_observed"])
    grouped = keyed.groupby("supplier_key")
    out = grouped.agg(
        tenders_won=("ocid", "nunique"),
        award_rows=("ocid", "size"),
        total_awarded_eur=("awarded_value_eur", "sum"),
        median_awarded_eur=("awarded_value_eur", "median"),
        max_awarded_eur=("awarded_value_eur", "max"),
        first_award=("award_date", "min"),
        last_award=("award_date", "max"),
        distinct_procuring_entities=("procuring_entity_id", "nunique"),
        distinct_categories=("category", "nunique"),
        distinct_methods=("method", "nunique"),
        distinct_names=("supplier_name", "nunique"),
        primary_name=("supplier_name", _mode_or_none),
        supplier_business_id=("supplier_business_id", _mode_or_none),
        identity_source=("identity_source", _mode_or_none),
        single_bidder_win_pct=("single_bidder_observed", "mean"),
    ).reset_index()
    identified_value = float(out["total_awarded_eur"].sum())
    out["share_of_total_awarded_pct"] = out["total_awarded_eur"] / max(total_value, 1.0) * 100
    out["share_of_identified_value_pct"] = (
        out["total_awarded_eur"] / max(identified_value, 1.0) * 100
    )
    out["identity_value_coverage_pct"] = identified_value / max(total_value, 1.0) * 100
    out["single_bidder_win_pct"] *= 100
    return out.sort_values("total_awarded_eur", ascending=False)


awards_keyed = _with_supplier_keys(awards)
if "supplier_key" not in suppliers.columns:
    suppliers = _fallback_supplier_summary(awards, gold)
if "supplier_party_id" not in suppliers.columns:
    suppliers["supplier_party_id"] = pd.NA
if "distinct_source_identity_keys" not in suppliers.columns:
    suppliers["distinct_source_identity_keys"] = pd.NA

# A legacy entity artifact cannot support a defensible sensitivity comparison.
# Keep the fields unavailable until gold is rebuilt instead of relabelling the
# old blank-ID-collapsing HHI as the ID-or-name grouping measure.
for concentration_col in (
    "bidder_data_coverage_pct",
    "supplier_hhi_name_fallback",
    "supplier_hhi_source_party_fallback",
    "supplier_hhi_id_only",
    "supplier_identity_value_coverage_pct",
    "supplier_source_party_identity_value_coverage_pct",
    "supplier_business_id_value_coverage_pct",
):
    if concentration_col not in entities.columns:
        entities[concentration_col] = float("nan")

IDENTITY_LABELS = {
    "business_id": "Identifikuesi i biznesit",
    "name_fallback": "Emri i operatorit ekonomik",
    "source_party_id_fallback": "Identifikuesi i palës në burim",
    "unidentified": "I paidentifikuar",
}
ENTITY_SORT_LABELS = {
    "total_estimated_eur": "Vlera e parashikuar",
    "tenders": "Numri i tenderëve",
    "single_bidder_pct": "Tenderë me një ofertues (%)",
    "rule_score_avg": "Mesatarja e pikëve sipas rregullave",
}
SUPPLIER_SORT_LABELS = {
    "total_awarded_eur": "Vlera sipas vendimeve",
    "tenders_won": "Tenderë të fituar sipas vendimeve",
    "distinct_procuring_entities": "Numri i autoriteteve kontraktuese",
}


def _key_text(key: object) -> str:
    """Readable form of a grouping key; the stored prefixes are technical."""
    text = str(key)
    if text.startswith("name::"):
        return "grupuar sipas emrit"
    if text.startswith("party::"):
        return f"identifikuesi i palës {text.removeprefix('party::')}"
    return text


# Above this many cells the styled copy of a table would slow every rerun of the page.
STYLED_CELLS = 20_000


def _display_table(frame: pd.DataFrame, labels: dict[str, str]) -> tuple[object, dict[str, object]]:
    """Albanian column labels, plain dates and numbers written as in the text.

    The tables of all economic operators are too large to be styled on every rerun; their
    numbers keep Streamlit's own format, which follows the language of the browser.
    """
    view = frame[[column for column in labels if column in frame]].copy()
    styled = view.size <= STYLED_CELLS
    config: dict[str, object] = {}
    numbers = []
    for column in view.columns:
        label = labels[column]
        series = view[column]
        if pd.api.types.is_datetime64_any_dtype(series):
            view[column] = pd.to_datetime(series, utc=True).dt.date
            config[label] = st.column_config.DateColumn(label, format="DD.MM.YYYY")
        elif pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            numbers.append(label)
            config[label] = st.column_config.NumberColumn(
                label, format=None if styled else "localized"
            )
        else:
            config[label] = st.column_config.TextColumn(label)
    shown = view.rename(columns=labels)
    if not styled:
        return shown, config
    # Amounts whole or with cents, shares with the two decimals of the stored fields.
    return sq_table(
        shown,
        {
            label: MONEY if label.endswith("(€)") else 2 if label.endswith("(%)") else None
            for label in numbers
        },
    ), config


ENTITY_TECHNICAL_LABELS = {
    "procuring_entity_id": "Identifikuesi i autoritetit",
    "name": "Autoriteti kontraktues",
    "tenders": "Tenderë",
    "awarded_tenders": "Tenderë me vendim për dhënien e kontratës",
    "total_estimated_eur": "Vlera e parashikuar (€)",
    "total_awarded_eur": "Vlera sipas vendimeve (€)",
    "median_estimated_eur": "Vlera mediane e parashikuar (€)",
    "bidder_data_coverage_pct": "Tenderë me të dhëna për ofertuesit (%)",
    "single_bidder_pct": "Me një ofertues (%)",
    "zero_bidder_pct": "Pa ofertues (%)",
    "buyer_name_id_collision": "Emër i njëjtë me identifikues të ndryshëm (1 = po)",
    "end_before_start_pct": "Tenderë me afat para datës së fillimit (%)",
    "median_awarded_ratio": "Mediana e raportit mes vlerës në vendim dhe parashikimit",
    "rule_score_avg": "Mesatarja e pikëve sipas rregullave",
    "rule_score_max": "Pikët më të larta sipas rregullave",
    "first_release": "Publikimi i parë",
    "last_release": "Publikimi i fundit",
    "supplier_hhi": "HHI (grupimi i zgjedhur)",
    "supplier_hhi_name_fallback": "HHI · numri i biznesit → emri → kodi i palës",
    "supplier_hhi_source_party_fallback": "HHI · numri i biznesit → kodi i palës → emri",
    "supplier_hhi_id_only": "HHI · vetëm numri i biznesit",
    "supplier_hhi_unknown_one_group_scenario": "HHI · të paidentifikuarit si një grup",
    "supplier_hhi_unknown_distinct_rows_scenario": "HHI · të paidentifikuarit si rreshta të veçantë",
    "supplier_identity_value_coverage_pct": "Vlera e përfshirë · biznesi → emri → pala (%)",
    "supplier_source_party_identity_value_coverage_pct": "Vlera e përfshirë · biznesi → pala → emri (%)",
    "supplier_business_id_value_coverage_pct": "Vlera e përfshirë · vetëm numri i biznesit (%)",
}
SUPPLIER_TECHNICAL_LABELS = {
    "supplier_key": "Identifikuesi i grupit",
    "primary_name": "Emri kryesor",
    "tenders_won": "Tenderë të fituar sipas vendimeve",
    "award_rows": "Rreshta të vendimeve",
    "total_awarded_eur": "Vlera sipas vendimeve (€)",
    "median_awarded_eur": "Vlera mediane sipas vendimit (€)",
    "max_awarded_eur": "Vlera më e lartë sipas vendimit (€)",
    "first_award": "Vendimi i parë",
    "last_award": "Vendimi i fundit",
    "distinct_procuring_entities": "Autoritete kontraktuese",
    "distinct_categories": "Kategori të ndryshme",
    "distinct_methods": "Procedura të ndryshme",
    "distinct_names": "Emra të ndryshëm",
    "supplier_business_id": "Identifikuesi i biznesit",
    "supplier_party_id": "Identifikuesi i palës në burim",
    "supplier_uid": "Identifikuesi i brendshëm i palës",
    "source_party_identity_key": "Çelësi i identitetit në burim",
    "distinct_source_identity_keys": "Çelësa identiteti në burim",
    "identity_source": "Baza e grupimit",
    "share_of_total_awarded_pct": "Pjesa e vlerës së përgjithshme (%)",
    "share_of_identified_value_pct": "Pjesa e vlerës së identifikuar (%)",
    "identity_value_coverage_pct": "Vlera me identitet të njohur (%)",
}


def _percent(value: float) -> str:
    return f"{value:.1f}%".replace(".", ",") if pd.notna(value) else "—"


def _name_labels(frame: pd.DataFrame, name: str, identity: str) -> pd.Series:
    """Keep equal display names distinct when the recorded identities differ."""
    names = frame[name].fillna("").astype(str).str.strip().replace("", "Emri nuk është publikuar")
    duplicates = names.duplicated(keep=False)
    return names.where(~duplicates, names + " · " + frame[identity].astype(str).map(_key_text))


def _value_bar(frame: pd.DataFrame, label: str, value: str, title: str, axis: str):
    view = frame.nlargest(10, value).sort_values(value).copy()
    view["short_name"] = view[label].str.slice(0, 58)
    # Use a unique positional axis so names that share a prefix never merge.
    view["row"] = range(len(view))
    is_eur = value.endswith("_eur")
    x_column = value
    if is_eur:
        x_column = "value_million_eur"
        view[x_column] = view[value] / 1e6
        axis = axis.replace("(€)", "(milionë €)")
    fig = px.bar(
        view,
        x=x_column,
        y="row",
        orientation="h",
        custom_data=[label, value],
        color_discrete_sequence=[PALETTE["primary"]],
    )
    fig.update_yaxes(tickvals=view["row"], ticktext=view["short_name"], title=None)
    fig.update_xaxes(title=axis, rangemode="tozero")
    if value == "rule_score_avg":
        value_hover = "%{x:.3f} pikë në shkallën 0–1"
        fig.update_xaxes(tickformat=".2f")
    elif value.endswith("_pct"):
        value_hover = "%{x:.1f}%"
        fig.update_xaxes(ticksuffix="%")
    elif is_eur:
        value_hover = "%{customdata[1]:,.0f} €"
        fig.update_xaxes(tickformat=",~f")
    else:
        value_hover = "%{x:,.0f}"
    fig.update_traces(hovertemplate="%{customdata[0]}<br>" + value_hover + "<extra></extra>")
    fig.update_layout(separators=", ")
    fig.update_layout(
        title=title,
        height=max(280, 29 * len(view) + 95),
        margin={"l": 20, "r": 25, "t": 55, "b": 20},
        showlegend=False,
    )
    return fig


st.caption(
    "Këtu shihni gjithë periudhën në arkiv. Filtrat e faqeve të tjera nuk zbatohen. Shumat në "
    "vendime nuk tregojnë sa u pagua."
)
entity_names = entities.set_index("procuring_entity_id")["name"]
entities["display_name"] = _name_labels(entities, "name", "procuring_entity_id")
suppliers["display_name"] = _name_labels(suppliers, "primary_name", "supplier_key")
coverage_values = suppliers["identity_value_coverage_pct"].dropna()
coverage = float(coverage_values.iloc[0]) if not coverage_values.empty else float("nan")
c1, c2, c3 = st.columns(3)
known_entity_ids = entities["procuring_entity_id"].notna() & entities["procuring_entity_id"].astype(
    "string"
).str.strip().ne("")
c1.metric(
    "Autoritete kontraktuese",
    fmt_number(entities.loc[known_entity_ids, "procuring_entity_id"].nunique()),
)
c2.metric(
    "Operatorë ekonomikë në të dhëna",
    fmt_number(len(suppliers)),
    help="Kur mungon numri i biznesit, i grupojmë të dhënat sipas emrit ose kodit të palës në "
    "burim. Emrat e shkruar ndryshe mund ta rritin numrin e operatorëve.",
)
c3.metric(
    "Vlera me fitues të identifikuar (%)",
    _percent(coverage),
    help="Për çdo 100 € në vendimet e publikuara, sa euro mund t’i lidhim me një operator? "
    "Përqindja varet nga mënyra si i grupojmë emrat dhe kodet e biznesit.",
)

missing_identity_tenders = entities.loc[~known_entity_ids, "tenders"].sum()
if missing_identity_tenders:
    st.caption(
        f"Për {fmt_number(missing_identity_tenders)} tenderë mungon kodi i institucionit. "
        "Institucionet pa kod nuk përfshihen në numërim."
    )

tab_entity, tab_supplier = st.tabs(["Autoritetet kontraktuese", "Operatorët ekonomikë"])

with tab_entity:
    st.subheader("Si krahasohen autoritetet kontraktuese?")
    sort_by = st.selectbox(
        "Krahaso autoritetet kontraktuese sipas",
        list(ENTITY_SORT_LABELS),
        format_func=lambda c: ENTITY_SORT_LABELS[c],
    )
    chart_entities = entities.copy()
    if sort_by == "single_bidder_pct":
        min_tenders = st.number_input(
            "Numri minimal i tenderëve për autoritet kontraktues",
            min_value=1,
            value=20,
            step=1,
            help="Përqindjet e llogaritura mbi pak tenderë janë më pak përfaqësuese.",
        )
        chart_entities = chart_entities[chart_entities["tenders"] >= min_tenders]
        st.caption(
            "Përqindjen e llogarisim vetëm për tenderët ku dihet numri i ofertuesve. Profili "
            "poshtë grafikut tregon sa shpesh është publikuar ky numër."
        )
    if chart_entities[sort_by].notna().any():
        axis = {
            "total_estimated_eur": "Vlera e parashikuar (€)",
            "tenders": "Numri i tenderëve",
            "single_bidder_pct": "Tenderë me një ofertues (%)",
            "rule_score_avg": "Mesatarja e pikëve (0–1)",
        }[sort_by]
        st.plotly_chart(
            _value_bar(
                chart_entities,
                "display_name",
                sort_by,
                "10 autoritetet me vlerat më të larta",
                axis,
            ),
            use_container_width=True,
        )
    else:
        st.info("Nuk ka të dhëna të mjaftueshme për këtë krahasim.")
    st.caption(
        "Shtylla më e gjatë tregon vlerën më të lartë për treguesin që zgjodhët. Pozita në "
        "renditje nuk provon shkelje."
    )

    st.divider()
    st.subheader("Profili i autoritetit kontraktues")
    eid = st.selectbox(
        "Zgjidh një autoritet kontraktues",
        entities.loc[known_entity_ids].sort_values("name")["procuring_entity_id"].tolist(),
        format_func=lambda key: f"{entity_names.get(key, 'Pa emër')} · {key}",
    )
    if eid is not None:
        e = entities.set_index("procuring_entity_id").loc[eid]
        sub = gold[gold["procuring_entity_id"] == eid]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Tenderë të publikuar", fmt_number(e["tenders"]))
        c2.metric(
            "Vlera e parashikuar",
            fmt_eur(e["total_estimated_eur"]),
            help=METRIC_HELP["estimated_value_eur"],
        )
        c3.metric(
            "Tenderë me një ofertues",
            _percent(e["single_bidder_pct"]),
            help=METRIC_HELP["single_bidder_pct"],
        )
        c4.metric("Me vendim për dhënien e kontratës", fmt_number(e["awarded_tenders"]))
        st.caption(
            f"Për {_percent(e['bidder_data_coverage_pct'])} të tenderëve të këtij institucioni e "
            "dimë numrin e ofertuesve. Shenja «—» tregon se shifra mungon."
        )

        yearly = (
            sub.dropna(subset=["year"])
            .groupby("year")
            .agg(
                tenders=("ocid", "size"),
                value=("estimated_value_eur", lambda values: values.sum(min_count=1)),
            )
            .reset_index()
        )
        yearly["year_label"] = yearly["year"].astype(int).astype(str)
        yearly["million_eur"] = yearly["value"] / 1e6
        c1, c2 = st.columns(2)
        for column, key, title, axis in (
            (c1, "tenders", "Sa tenderë u shpallën çdo vit?", "Numri i tenderëve"),
            (
                c2,
                "million_eur",
                "Vlera e parashikuar sipas viteve",
                "Vlera e parashikuar (milionë €)",
            ),
        ):
            with column:
                fig = px.bar(
                    yearly, x="year_label", y=key, color_discrete_sequence=[PALETTE["primary"]]
                )
                fig.update_layout(
                    title=title,
                    xaxis_title="Viti i publikimit",
                    yaxis_title=axis,
                    height=320,
                    separators=", ",
                    margin={"l": 20, "r": 20, "t": 60, "b": 20},
                    showlegend=False,
                )
                fig.update_xaxes(type="category")
                fig.update_traces(
                    hovertemplate="%{x}: %{y:,.2f} milionë €<extra></extra>"
                    if key == "million_eur"
                    else "%{x}: %{y:,.0f} tenderë<extra></extra>"
                )
                st.plotly_chart(fig, use_container_width=True)
        st.caption(
            "Përpara se të krahasoni dy vite, kontrolloni te «Përmbledhja» nëse ka të dhëna për "
            "të gjithë muajt."
        )

        all_entity_awards = awards_keyed[awards_keyed["procuring_entity_id"] == eid]
        entity_awards = all_entity_awards[all_entity_awards["supplier_key"].notna()]
        if entity_awards.empty:
            st.info("Nuk gjetëm vendime të këtij institucioni ku mund të identifikojmë fituesin.")
        else:
            top_suppliers = (
                entity_awards.groupby("supplier_key")
                .agg(
                    awarded_value_eur=("awarded_value_eur", "sum"),
                    primary_name=("supplier_name", _mode_or_none),
                )
                .reset_index()
            )
            top_suppliers["supplier_label"] = _name_labels(
                top_suppliers, "primary_name", "supplier_key"
            )
            st.plotly_chart(
                _value_bar(
                    top_suppliers,
                    "supplier_label",
                    "awarded_value_eur",
                    "Fituesit me vlerën më të lartë sipas vendimeve",
                    "Vlera sipas vendimeve (€)",
                ),
                use_container_width=True,
            )
            identified_total = entity_awards["awarded_value_eur"].sum()
            total_value = all_entity_awards["awarded_value_eur"].sum()
            top_ten = top_suppliers.nlargest(10, "awarded_value_eur")["awarded_value_eur"].sum()
            share = top_ten / total_value * 100 if total_value > 0 else float("nan")
            identity_coverage = (
                identified_total / total_value * 100 if total_value > 0 else float("nan")
            )
            st.caption(
                f"Operatorëve në grafik u takon {_percent(share)} e vlerës së vendimeve të këtij "
                "institucioni. Gjithsej, mund të identifikojmë fituesit për "
                f"{_percent(identity_coverage)} të vlerës."
            )

        with st.expander("Si matet përqendrimi i vlerës te operatorët ekonomikë? (HHI)"):
            st.write(METRIC_HELP["supplier_hhi"])
            st.caption(
                "Kur mungon numri i biznesit, mund të përdorim emrin ose kodin e palës. Tabela "
                "tregon si ndryshon HHI për këtë institucion me secilën zgjedhje. Ky grupim nuk "
                "vërteton identitetin juridik të operatorëve."
            )
            scenarios = pd.DataFrame(
                [
                    {
                        "Si i grupojmë operatorët": "Numri i biznesit → emri → kodi i palës",
                        "HHI (0–10 000)": e["supplier_hhi_name_fallback"],
                        "Vlera e përfshirë në llogaritje (%)": e[
                            "supplier_identity_value_coverage_pct"
                        ],
                    },
                    {
                        "Si i grupojmë operatorët": "Numri i biznesit → kodi i palës → emri",
                        "HHI (0–10 000)": e["supplier_hhi_source_party_fallback"],
                        "Vlera e përfshirë në llogaritje (%)": e[
                            "supplier_source_party_identity_value_coverage_pct"
                        ],
                    },
                    {
                        "Si i grupojmë operatorët": "Vetëm numri i biznesit",
                        "HHI (0–10 000)": e["supplier_hhi_id_only"],
                        "Vlera e përfshirë në llogaritje (%)": e[
                            "supplier_business_id_value_coverage_pct"
                        ],
                    },
                ]
            )
            st.dataframe(
                fmt_columns(
                    scenarios, {"HHI (0–10 000)": 0, "Vlera e përfshirë në llogaritje (%)": 1}
                ),
                hide_index=True,
                use_container_width=True,
            )
            st.caption(
                "Lexoni shigjetat nga e majta në të djathtë. Nëse mungon identifikuesi i parë, "
                "përdoret i dyti. Kodi i palës vlen për regjistrin burimor. Dy kompani të "
                "ndryshme mund të kenë të njëjtin emër."
            )

    with st.expander("Tabela krahasuese e të gjitha autoriteteve"):
        view = entities.sort_values(sort_by, ascending=False).copy()
        view.loc[view["awarded_tenders"].fillna(0).eq(0), "total_awarded_eur"] = float("nan")
        columns = {
            "name": "Autoriteti kontraktues",
            "tenders": "Tenderë",
            "total_estimated_eur": "Vlera e parashikuar (€)",
            "total_awarded_eur": "Vlera sipas vendimeve (€)",
            "single_bidder_pct": "Me një ofertues (%)",
            "bidder_data_coverage_pct": "Tenderë me të dhëna për ofertuesit (%)",
            "procuring_entity_id": "Identifikuesi i autoritetit",
        }
        shown, shown_config = _display_table(view, columns)
        st.dataframe(shown, hide_index=True, use_container_width=True, column_config=shown_config)
    with st.expander("Të gjithë treguesit teknikë të autoriteteve"):
        st.caption(
            "HHI tregon sa përqendrohet vlera e vendimeve të secilit institucion te pak "
            "operatorë. Nga kjo tabelë nuk mund të matet pjesa e tyre në treg."
        )
        shown, shown_config = _display_table(entities, ENTITY_TECHNICAL_LABELS)
        st.dataframe(shown, hide_index=True, use_container_width=True, column_config=shown_config)

with tab_supplier:
    st.subheader("Cilët operatorë u zgjodhën fitues?")
    st.caption(
        "Fituesi mund të jetë një kompani ose një grup kompanish. Mund t’i krahasoni sipas vlerës "
        "së vendimeve, numrit të tenderëve ose institucioneve. Asnjë nga këta tregues nuk mat "
        "rrezikun e shkeljeve."
    )
    sort_by = st.selectbox(
        "Krahaso operatorët ekonomikë sipas",
        list(SUPPLIER_SORT_LABELS),
        format_func=lambda c: SUPPLIER_SORT_LABELS[c],
        key="supplier_sort",
    )
    chart_suppliers = suppliers.copy()
    if chart_suppliers[sort_by].notna().any():
        axis = {
            "total_awarded_eur": "Vlera sipas vendimeve (€)",
            "tenders_won": "Numri i tenderëve",
            "distinct_procuring_entities": "Numri i autoriteteve kontraktuese",
        }[sort_by]
        st.plotly_chart(
            _value_bar(
                chart_suppliers,
                "display_name",
                sort_by,
                "10 operatorët me vlerat më të larta",
                axis,
            ),
            use_container_width=True,
        )
    else:
        st.info("Nuk ka të dhëna të mjaftueshme për këtë krahasim.")

    st.divider()
    st.subheader("Profili i operatorit ekonomik")
    supplier_lookup = suppliers.set_index("supplier_key")

    def _supplier_label(key: str) -> str:
        row = supplier_lookup.loc[key]
        name = row.get("primary_name")
        name = str(name) if pd.notna(name) and str(name).strip() else "Emri nuk është publikuar"
        return f"{name} · {_key_text(key)}"

    supplier_options = suppliers.sort_values(
        "total_awarded_eur", ascending=False, na_position="last"
    )["supplier_key"].tolist()
    selected_key = st.selectbox(
        "Zgjidh një operator ekonomik",
        supplier_options,
        format_func=_supplier_label,
        help="Kërkoni me emrin ose numrin e biznesit. Në fillim shfaqen operatorët me vlerën më "
        "të lartë të vendimeve.",
    )
    if selected_key is not None:
        supplier = supplier_lookup.loc[selected_key]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(
            "Tenderë të fituar sipas vendimeve",
            fmt_number(supplier["tenders_won"]),
            help="Nëse një tender ka disa vendime në favor të këtij operatori, këtu e numërojmë "
            "vetëm një herë.",
        )
        c2.metric(
            "Vlera sipas vendimeve",
            fmt_eur(supplier["total_awarded_eur"]),
            help=METRIC_HELP["total_awarded_eur"],
        )
        c3.metric("Autoritete kontraktuese", fmt_number(supplier["distinct_procuring_entities"]))
        c4.metric(
            "Vendime për tenderë me një ofertues",
            _percent(supplier["single_bidder_win_pct"]),
            help="Për këtë përqindje numërojmë veçmas çdo vendim ku dihet numri i ofertuesve. Një "
            "tender mund të ketë disa vendime.",
        )
        identity_label = IDENTITY_LABELS.get(
            supplier["identity_source"], "Identitet i papërcaktuar"
        )
        st.caption(f"{identity_label} · {_key_text(selected_key)}")

        supplier_awards = awards_keyed[awards_keyed["supplier_key"] == selected_key]
        if supplier_awards.empty:
            st.info("Nuk gjetëm vendime për këtë operator.")
        else:
            authorities = (
                supplier_awards.groupby("procuring_entity_id")
                .agg(
                    awarded_value_eur=("awarded_value_eur", "sum"),
                    name=("procuring_entity_name", _mode_or_none),
                )
                .reset_index()
            )
            authorities["authority_label"] = _name_labels(
                authorities, "name", "procuring_entity_id"
            )
            st.plotly_chart(
                _value_bar(
                    authorities,
                    "authority_label",
                    "awarded_value_eur",
                    "Cilat institucione e zgjodhën këtë operator?",
                    "Vlera sipas vendimeve (€)",
                ),
                use_container_width=True,
            )
            st.caption(
                "Grafiku tregon deri në dhjetë institucione sipas shumës që figuron në vendimet e "
                "tyre. Për pagesat duhen të dhëna të tjera."
            )
            award_records = (
                supplier_awards[
                    [
                        "ocid",
                        "award_date",
                        "awarded_value_eur",
                        "procuring_entity_name",
                        "category",
                        "method",
                    ]
                ]
                .sort_values("award_date", ascending=False)
                .head(200)
                .copy()
            )
            award_records["category"] = award_records["category"].map(category_label)
            award_records["method"] = award_records["method"].map(method_label)
            st.markdown("**Vendimet e regjistruara së fundi**")
            st.dataframe(
                sq_table(award_records, {"awarded_value_eur": 2}),
                hide_index=True,
                use_container_width=True,
                column_config={
                    "ocid": st.column_config.TextColumn("Identifikuesi i tenderit (OCID)"),
                    "award_date": st.column_config.DateColumn(
                        "Data e vendimit", format="DD.MM.YYYY"
                    ),
                    "awarded_value_eur": st.column_config.NumberColumn("Vlera sipas vendimit (€)"),
                    "procuring_entity_name": st.column_config.TextColumn("Autoriteti kontraktues"),
                    "category": st.column_config.TextColumn("Kategoria"),
                    "method": st.column_config.TextColumn("Procedura e prokurimit"),
                },
            )
            if len(supplier_awards) > 200:
                st.caption(
                    f"Shfaqen 200 nga {fmt_number(len(supplier_awards))} vendime të regjistruara."
                )

    with st.expander("Sa përqendrohet vlera te operatorët ekonomikë?"):
        positive = suppliers.loc[suppliers["total_awarded_eur"] > 0, "total_awarded_eur"]
        if positive.empty:
            st.info("Nuk ka vlera pozitive për këtë krahasim.")
        else:
            st.plotly_chart(
                lorenz_curve(positive, "operatorët me vlerë pozitive"),
                use_container_width=True,
            )
            st.caption(
                "Te 50% në boshtin horizontal shihni sa nga vlera i takon gjysmës së parë të "
                "operatorëve. Sa më poshtë vijës së ndërprerë bie kurba, aq më shumë vlerë "
                "përqendrohet te pak operatorë. Krahasimi përfshin vetëm vendimet në arkiv."
            )

    with st.expander("Tabela krahasuese e të gjithë operatorëve ekonomikë"):
        columns = {
            "primary_name": "Operatori ekonomik",
            "tenders_won": "Tenderë të fituar sipas vendimeve",
            "total_awarded_eur": "Vlera sipas vendimeve (€)",
            "distinct_procuring_entities": "Autoritete kontraktuese",
            "share_of_total_awarded_pct": "Përqindja e vlerës së përgjithshme (%)",
            "supplier_business_id": "Identifikuesi i biznesit",
        }
        shown, shown_config = _display_table(
            suppliers.sort_values(sort_by, ascending=False), columns
        )
        st.dataframe(shown, hide_index=True, use_container_width=True, column_config=shown_config)
    with st.expander("Të gjithë treguesit teknikë të operatorëve ekonomikë"):
        st.caption(
            "Grupojmë vendimet sipas numrit të biznesit. Kur ai mungon, përdorim emrin, pastaj "
            "kodin e palës. Ky grupim nuk vërteton identitetin juridik. Përqindjen e vendimeve me "
            "një ofertues e gjeni në profilin e operatorit."
        )
        technical = suppliers.assign(
            identity_source=suppliers["identity_source"]
            .map(IDENTITY_LABELS)
            .fillna("I papërcaktuar"),
            supplier_key=suppliers["supplier_key"].map(_key_text),
            source_party_identity_key=suppliers["source_party_identity_key"].map(
                lambda key: _key_text(key) if pd.notna(key) else key
            ),
        )
        shown, shown_config = _display_table(technical, SUPPLIER_TECHNICAL_LABELS)
        st.dataframe(shown, hide_index=True, use_container_width=True, column_config=shown_config)
