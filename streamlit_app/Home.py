"""A question-led introduction to the procurement dataset."""

from __future__ import annotations

import streamlit as st
from _bootstrap import app_link, cached_dashboard_bundle, fmt_eur, fmt_number, page_header
from _charts import category_bar, monthly_summary, time_series_volume
from _signals import (
    PAGE,
    SIGNAL_TEXT,
    available,
    is_red_flag,
    open_signal_page,
    overview,
    signal_text,
)
from _tour import start_tour

st.set_page_config(
    page_title="Ballina · Prokurimi në Kosovë",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

signal_manifest, signal_table = overview()
start_tour("")
page_header(
    "Cilët tenderë ia vlen të kontrolloni?",
    "Zgjidhni një tender për të parë çfarë ra në sy dhe cilat dokumente ia vlen të lexoni.",
)

dashboard = cached_dashboard_bundle(include_model_metadata=True, include_review=True)
gold = dashboard["gold"]
ensemble_definition = dashboard["feature_metadata"]["ensemble_explanation"]
ensemble_family_count = len(ensemble_definition["detector_families"])

if gold.empty:
    st.info("Nuk ka të dhëna për t’u paraqitur në këtë version të analizës.")
    st.stop()

dates = gold["release_date"].dropna()
period = (
    f"{dates.min():%m.%Y} – {dates.max():%m.%Y}" if not dates.empty else "Periudhë e papërcaktuar"
)
with st.container(key="archive_summary"):
    st.markdown(f"**{fmt_number(len(gold))} tenderë** në arkivin e KRPP-së · {period}")
    st.caption("Këto të dhëna nuk përditësohen automatikisht.")

if not signal_table.empty:
    signal_counts = signal_manifest["counts"]
    red = signal_counts["any_red_flag"]
    total = signal_counts["any"]["tenders"]
    only_models = total - red["tenders"]
    st.markdown("### Filloni këtu")
    start, search = st.columns([1.4, 1])
    with start:
        if st.button("Shiko anomalitë →", type="primary", use_container_width=True):
            st.switch_page(PAGE)
        st.caption("Lista përfshin vetëm tenderët me të paktën një sinjal.")
    with search:
        app_link("pages/2_Explore.py", "Kërko në të gjithë tenderët →")
        st.caption("Kërkoni sipas titullit ose numrit të tenderit, edhe kur nuk ka sinjale.")

    with st.container(border=True):
        st.markdown(f"**Si u zgjodhën {fmt_number(total)} tenderët për shqyrtim?**")
        with_signal, models = st.columns(2)
        with_signal.metric(
            "Tenderë me të paktën një flamur të kuq",
            fmt_number(red["tenders"]),
        )
        with_signal.caption(
            "Një flamur i kuq do të thotë se tenderi plotëson kushtet e një rregulli të publikuar."
        )
        models.metric("Tenderë që i veçuan vetëm modelet", fmt_number(only_models))
        models.caption(
            "Këta tenderë dallojnë nga të tjerët ose u ngjajnë rasteve me ankesë. Asnjëri nuk ka flamur të kuq."
        )
        st.caption("Edhe kur ka disa sinjale, një tender numërohet vetëm një herë.")

    def _cards(keys: list[str]) -> None:
        cards = [
            column
            for start in range(0, len(keys), 3)
            for column in st.columns(3)[: len(keys[start : start + 3])]
        ]
        for col, key in zip(cards, keys):
            # Cards of one row share a height and keep their button at the bottom edge.
            card = col.container(
                border=True,
                height="stretch",
                vertical_alignment="distribute",
                key=f"signal_card_{key}",
            )
            with card:
                with st.container():
                    st.markdown(f"**{SIGNAL_TEXT[key]['name']}**")
                    st.metric("Tenderë", fmt_number(signal_counts[key]["tenders"]))
                    st.caption(signal_text(key, signal_manifest)["what"])
                if st.button("Shiko listën →", key=f"home_signal_{key}", use_container_width=True):
                    open_signal_page(key)

    shown_signals = available(signal_manifest)
    with st.expander("Sinjale statistikore (pa rregull të publikuar)"):
        st.write(
            "Një model kërkon raste të ngjashme me tenderët me ankesë. Të tjerët kërkojnë tenderë të pazakontë."
        )
        _cards([key for key in shown_signals if not is_red_flag(key)])
    st.markdown("### Flamujt e kuq sipas rregullave të publikuara")
    several = sum(
        count for number, count in red["by_number_of_red_flags"].items() if int(number) >= 2
    )
    st.metric(
        "Tenderë me dy ose më shumë flamuj të kuq",
        fmt_number(several),
        help=f"Këta tenderë përfshihen te {fmt_number(red['tenders'])} tenderët me flamur të kuq.",
    )
    st.caption(
        f"Këta {fmt_number(several)} përfshihen te {fmt_number(red['tenders'])} tenderët me flamur të kuq. "
        "Hapni një listë për të parë arsyen dhe burimin e rregullit."
    )
    _cards([key for key in shown_signals if is_red_flag(key)])
    st.caption(
        "Çdo sinjal është arsye për kontroll, jo konstatim shkeljeje. Një tender mund të shfaqet në disa karta."
    )

st.markdown("### Të dhënat në një vështrim")
cols = st.columns(4)
cols[0].metric("Tenderë të përfshirë", fmt_number(len(gold)))
cols[1].metric(
    "Autoritete kontraktuese",
    fmt_number(gold["procuring_entity_id"].nunique()),
    help="Institucionet publike që organizojnë prokurimin, sipas identifikuesve në burim.",
)
cols[2].metric(
    "Vlera e parashikuar",
    fmt_eur(gold["estimated_value_eur"].sum(min_count=1)),
    help="Sa kishin planifikuar të shpenzonin institucionet, sipas njoftimeve. Pagesat reale mund të ndryshojnë.",
)
awarded = int(gold["n_awards"].ge(1).sum())
cols[3].metric(
    "Tenderë me vendim për dhënien e kontratës",
    fmt_number(awarded),
    delta=f"{fmt_number(awarded / len(gold) * 100, 1)}% e tenderëve",
    delta_color="off",
    help="Tenderë me të paktën një vendim të regjistruar për dhënien e kontratës. Vendimi "
    "nuk dëshmon se kontrata është nënshkruar apo zbatuar, ose se janë kryer pagesa.",
)

left, right = st.columns([1.5, 1])
with left:
    st.plotly_chart(time_series_volume(monthly_summary(gold)), use_container_width=True)
with right:
    st.plotly_chart(
        category_bar(
            gold, "estimated_value_eur", "Si ndahet vlera e parashikuar sipas kategorive?"
        ),
        use_container_width=True,
    )
st.caption(
    "Grafikët përfshijnë të gjithë tenderët e analizuar. "
    "Për t’i filtruar të dhënat sipas vitit ose autoritetit kontraktues, hapni faqen Përmbledhja."
)

st.markdown("### Faqet e tjera të panelit")
for col, heading, detail, route, button in zip(
    st.columns(3),
    ["Si ndryshon prokurimi?", "Çfarë përmban një tender?", "Si funksionon analiza?"],
    [
        "Krahasoni numrin e tenderëve, vlerat dhe pjesëmarrjen e ofertuesve sipas vitit, "
        "kategorisë dhe autoritetit kontraktues.",
        "Kërkoni sipas titullit ose identifikuesit. Shihni vlerat, afatet dhe vendimet për "
        "dhënien e kontratës.",
        "Lexoni burimin e të dhënave, rregullat e flamujve të kuq, modelet statistikore dhe "
        "kufizimet e analizës.",
    ],
    ["pages/1_Overview.py", "pages/2_Explore.py", "pages/5_Methodology.py"],
    ["Hap përmbledhjen →", "Kërko tenderë →", "Hap shpjegimin →"],
):
    with col.container(border=True, height="stretch", vertical_alignment="distribute"):
        with st.container():
            st.markdown(f"#### {heading}")
            st.write(detail)
        app_link(route, button)

with st.expander("Nga vijnë të dhënat dhe çfarë mungon?"):
    st.write(
        "Komisioni Rregullativ i Prokurimit Publik (KRPP) publikon të dhënat e tenderëve. "
        "Për këtë analizë kemi përdorur [Publikimin 115](https://data.open-contracting.org/en/publication/115) "
        "nga Open Contracting Partnership. Arkivi mund të mos përfshijë çdo tender në Kosovë."
    )
    if not dates.empty:
        populated = dates.dt.strftime("%Y-%m").nunique()
        calendar = (
            (dates.max().year - dates.min().year) * 12 + dates.max().month - dates.min().month + 1
        )
        st.write(
            f"Ka të dhëna në {populated} nga {calendar} muaj të periudhës. {fmt_number(gold['release_date'].isna().sum())} tenderë nuk kanë datë publikimi dhe nuk paraqiten në grafikun kohor."
        )
    st.write(
        "Vendimi për dhënien e kontratës tregon ofertën e zgjedhur. Nga ky vendim nuk dimë "
        "nëse palët e kanë nënshkruar apo zbatuar kontratën ose nëse kanë kryer pagesa. "
        "Prandaj diferenca nga vlera e parashikuar nuk mat kursimin."
    )

with st.expander("Si ta lexoni rezultatin e një tenderi?"):
    st.markdown(
        "- **Flamuri i kuq** tregon cilin rregull e plotëson tenderi. Për shembull, sa kohë patën kompanitë për të ofertuar?\n"
        "- **Modeli i ankesave** u jep më shumë pikë tenderëve që u ngjajnë rasteve me ankesë "
        "në Organin Shqyrtues të Prokurimit (OSHP).\n"
        "- **Modelet për anomalitë** kërkojnë tenderë që dallojnë nga të tjerët. Për shembull, vlera mund të jetë shumë e lartë."
    )
    st.write(
        f"Në analizën fillestare përdorëm {ensemble_family_count} modele për zbulimin e anomalive. "
        "Pikët e kombinuara përfshijnë edhe rregullat dhe krahasimin me tenderë të ngjashëm. "
        "Këtë renditje mund ta shqyrtoni te «Sinjalet për shqyrtim (në hollësi)»."
    )
    st.caption(
        "Te «Anomalitë» çdo sinjal shfaqet më vete. Për të parë sa tenderë me ankesë gjeti modeli, "
        "hapni «Vlerësimi i modeleve»."
    )

st.caption(
    "Punim diplome · Ky aplikacion është mjet kërkimor. Institucionet nuk ofrojnë shërbime përmes tij."
)
