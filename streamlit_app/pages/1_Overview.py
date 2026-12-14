"""Filtered, question-led overview of the published procurement records."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from _bootstrap import cached_gold, fmt_eur, fmt_number, page_header, sidebar_filters
from _charts import (
    PALETTE,
    category_bar,
    method_bar,
    monthly_summary,
    numeric_date_axis,
    style_chart,
    time_series_value,
    time_series_volume,
    top_n_bar,
    value_histogram,
)

st.set_page_config(page_title="Përmbledhja · Prokurimi në Kosovë", page_icon="📊", layout="wide")
page_header(
    "Përmbledhja e prokurimit",
    "Zgjidhni vitin, kategorinë ose institucionin në menynë anësore. "
    "Krahasoni sa tenderë u shpallën, çfarë vlere kishin dhe sa shpesh pati vetëm një ofertues.",
)

gold = cached_gold()
filtered = sidebar_filters(gold)
st.caption(f"Grafikët përfshijnë {fmt_number(len(filtered))} nga {fmt_number(len(gold))} tenderë.")
if filtered.empty:
    st.info(
        "Asnjë tender nuk përputhet me filtrat e zgjedhur. Zgjidhni një periudhë më të gjerë ose "
        "përdorni «Hiq filtrat»."
    )
    st.stop()

cols = st.columns(4)
cols[0].metric("Tenderë pas filtrimit", fmt_number(len(filtered)))
cols[1].metric("Vlera e parashikuar", fmt_eur(filtered["estimated_value_eur"].sum(min_count=1)))
cols[2].metric(
    "Vlera sipas vendimeve",
    fmt_eur(filtered["total_awarded_eur"].sum(min_count=1)),
    help="Shuma e vlerave në vendimet për dhënien e kontratës. Nuk tregon sa është paguar.",
)
cols[3].metric(
    "Me vendim për dhënien e kontratës",
    fmt_number(filtered["n_awards"].ge(1).sum()),
    delta=f"{fmt_number(filtered['n_awards'].ge(1).mean() * 100, 1)}% e tenderëve të filtruar",
    delta_color="off",
)
st.caption(
    "**Vlera e parashikuar** është shuma që institucionet planifikuan para tenderit. "
    "**Vlera sipas vendimeve** përfshin vetëm shumat që figurojnë në vendimet e publikuara. "
    "Nëse për disa tenderë mungon vendimi, krahasimi nuk mbulon të njëjtët tenderë. "
    "Diferenca nuk mat kursimet."
)
st.caption(
    "Vendimi tregon kë zgjodhi institucioni. Për të verifikuar nënshkrimin, zbatimin ose pagesat "
    "duhen dokumente të tjera."
)

monthly = monthly_summary(filtered)
activity, competition, distribution = st.tabs(
    ["Ecuria dhe kategoritë", "Konkurrenca", "Vlerat dhe autoritetet kontraktuese"]
)
with activity:
    left, right = st.columns(2)
    left.plotly_chart(time_series_volume(monthly), use_container_width=True)
    right.plotly_chart(time_series_value(monthly), use_container_width=True)
    unknown_dates = int(filtered["release_date"].isna().sum())
    st.caption(
        "Çdo shtyllë përfaqëson një muaj publikimi. Muajt pa të dhëna mbeten bosh. "
        f"Në totalet lart përfshihen edhe tenderët pa datë publikimi ({fmt_number(unknown_dates)})."
    )
    latest_release = pd.to_datetime(filtered["release_date"], errors="coerce").max()
    if pd.notna(latest_release) and latest_release.day < latest_release.days_in_month:
        st.caption(
            f"Publikimi i fundit në këtë përzgjedhje është i datës {latest_release:%d.%m.%Y}. "
            "Muaji i fundit mund të jetë i paplotë."
        )
    left, right = st.columns(2)
    left.plotly_chart(
        category_bar(
            filtered, "estimated_value_eur", "Si ndahet vlera e parashikuar sipas kategorive?"
        ),
        use_container_width=True,
    )
    right.plotly_chart(
        method_bar(
            filtered, "estimated_value_eur", "Si ndahet vlera e parashikuar sipas procedurës?"
        ),
        use_container_width=True,
    )
    st.caption(
        "Grafiku e dallon llojin e procedurës nga kodi i prokurimit dhe përshkrimi në njoftim. "
        "Kur këto nuk mjaftojnë, shfaqet «E papërcaktuar»."
    )

with competition:
    observed = (
        filtered["bidder_data_observed"].fillna(False).astype(bool)
        & filtered["num_bidders"].notna()
    )
    observed_count = int(observed.sum())
    single = int(filtered.loc[observed, "num_bidders"].eq(1).sum())
    coverage = observed.mean() * 100
    cols = st.columns(3)
    cols[0].metric(
        "Me të dhëna për ofertuesit",
        fmt_number(observed_count),
        delta=f"{fmt_number(coverage, 1)}% e tenderëve të filtruar",
        delta_color="off",
    )
    cols[1].metric(
        "Me vetëm një ofertues",
        fmt_number(single),
        delta=f"{fmt_number(single / observed_count * 100, 1)}% e rasteve me të dhëna"
        if observed_count
        else None,
        delta_color="off",
    )
    cols[2].metric("Pa të dhëna për ofertuesit", fmt_number((~observed).sum()))
    if observed_count:
        st.subheader("Sa shpesh pati vetëm një ofertues?")
        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=monthly["release_date"],
                y=monthly["single_bidder_pct"],
                mode="lines+markers",
                name="Me një ofertues",
                line={"color": PALETTE["secondary"]},
                connectgaps=False,
                customdata=monthly["observed_bidders"],
                hovertemplate="%{x|%m.%Y}<br>%{y:.1f}% me një ofertues<br>Llogaritur mbi %{customdata:,.0f} tenderë me të dhëna<extra></extra>",
            )
        )
        fig.update_layout(xaxis_title=None, yaxis_title="% e tenderëve me të dhëna për ofertuesit")
        fig.update_yaxes(range=[0, 100], ticksuffix="%")
        st.plotly_chart(numeric_date_axis(style_chart(fig)), use_container_width=True)
    else:
        st.info(
            "Për tenderët e filtruar mungojnë të dhënat për ofertuesit. Pjesëmarrja nuk mund të "
            "llogaritet."
        )
    st.caption(
        "Përqindjen e llogarisim vetëm kur dihet numri i ofertuesve. Kur mungon ky numër, "
        "nuk dimë sa oferta pati. Një ofertues i vetëm është arsye për shqyrtim, por nuk provon "
        "parregullsi."
    )
    coverage_fig = go.Figure(
        go.Bar(
            x=monthly["release_date"],
            y=monthly["bidder_data_coverage_pct"],
            marker_color=PALETTE["primary"],
            hovertemplate="%{x|%m.%Y}<br>%{y:.1f}% me të dhëna<extra></extra>",
        )
    )
    coverage_fig.update_layout(
        title="Për sa tenderë dihet numri i ofertuesve?",
        yaxis_title="% e të gjithë tenderëve të muajit",
    )
    coverage_fig.update_yaxes(range=[0, 100], ticksuffix="%")
    st.plotly_chart(
        numeric_date_axis(style_chart(coverage_fig, height=280)), use_container_width=True
    )

with distribution:
    left, right = st.columns([2, 1])
    with left:
        st.subheader("Si shpërndahen vlerat e tenderëve?")
        st.plotly_chart(value_histogram(filtered["estimated_value_eur"]), use_container_width=True)
        missing_values = int(filtered["estimated_value_eur"].isna().sum())
        st.caption(
            "Secila shtyllë tregon sa tenderë kanë vlerë të parashikuar në atë interval. "
            f"Jashtë grafikut mbeten {fmt_number(missing_values)} tenderë pa vlerë të publikuar."
        )
    with right:
        median = filtered["estimated_value_eur"].median()
        p90 = filtered["estimated_value_eur"].quantile(0.9)
        st.metric("Vlera mediane", fmt_eur(median))
        st.caption("Të paktën gjysma e vlerave janë më të vogla ose të barabarta me këtë shumë.")
        st.metric("Percentili i 90-të", fmt_eur(p90))
        st.caption(
            "Rreth 90% e tenderëve me vlerë të publikuar kanë vlerë të parashikuar deri në këtë "
            "shumë."
        )
    st.plotly_chart(
        top_n_bar(
            filtered,
            "procuring_entity_name",
            "estimated_value_eur",
            n=10,
            title="10 autoritete kontraktuese me vlerën më të lartë të parashikuar",
        ),
        use_container_width=True,
    )
    st.caption(
        "Për secilin institucion mbledhim vlerat e parashikuara të tenderëve që keni përzgjedhur. "
        "Renditja nuk mat cilësinë e punës së institucionit."
    )

with st.expander("Shkarko të dhënat e filtruara"):
    export_columns = [
        "ocid",
        "title",
        "procuring_entity_name",
        "release_date",
        "category",
        "estimated_value_eur",
        "total_awarded_eur",
        "num_bidders",
        "bidder_data_observed",
    ]
    exported = filtered[[column for column in export_columns if column in filtered]].copy()
    st.download_button(
        "Shkarko tenderët (CSV)",
        exported.to_csv(index=False).encode("utf-8-sig"),
        file_name="tenderet_e_zgjedhur.csv",
        mime="text/csv",
        use_container_width=True,
    )
    st.caption(
        "Skedari përfshin edhe tenderët me të dhëna të paplota. "
        "Kolonat ruajnë emrat teknikë për analiza të tjera."
    )
