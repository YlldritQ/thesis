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

st.set_page_config(
    page_title="Ballina · Prokurimi në Kosovë",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

signal_manifest, signal_table = overview()
dearer_bid = (
    "fitore e një oferte shumë më të shtrenjtë, "
    if "expensive_bid_won" in available(signal_manifest)
    else ""
)
page_header(
    "Gjeni tenderët që meritojnë shqyrtim",
    "Paneli analizon tenderët e publikuar nga KRPP-ja dhe shënon flamujt e kuq sipas "
    f"rregullave të publikuara: {dearer_bid}afat shumë i shkurtër, kontratë shumë mbi vlerën e "
    "parashikuar, kontratë e madhe pa thirrje publike, vendim i vonuar, tenderë të ndarë nën "
    "pragun ligjor dhe të tjerë. Për secilin tregohet burimi.",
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
st.caption(f"Burimi: KRPP, Publikimi 115 (Open Contracting Partnership) · {period}")

if not signal_table.empty:
    signal_counts = signal_manifest["counts"]
    start, with_signal, several = st.columns([1.6, 1, 1])
    with start, st.container(border=True):
        st.markdown("### Filloni këtu")
        st.write(
            "Hapni listën e tenderëve me sinjale. Për çdo tender shihni pse u shënua, së "
            "bashku me faktet e tij dhe lidhjen te njoftimi zyrtar."
        )
        if st.button("Shiko anomalitë →", type="primary", use_container_width=True):
            st.switch_page(PAGE)
        st.caption(
            "Tre hapa: zgjidhni llojin e sinjalit → zgjidhni një tender → lexoni pse u shënua."
        )
    red = signal_counts["any_red_flag"]
    with_signal.metric(
        "Tenderë me të paktën një flamur të kuq",
        fmt_number(red["tenders"]),
        delta=f"{fmt_number(100 * red['tenders'] / len(gold), 1)}% e tenderëve",
        delta_color="off",
    )
    several.metric(
        "Tenderë me dy ose më shumë flamuj të kuq",
        fmt_number(
            sum(
                count for number, count in red["by_number_of_red_flags"].items() if int(number) >= 2
            )
        ),
        help="Tenderë që shfaqen në të paktën dy lista flamujsh të kuq.",
    )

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
    st.markdown("### Flamujt e kuq sipas rregullave të publikuara")
    st.caption(
        "Secili kontrollon një fakt të regjistruar sipas një rregulli të ligjit, të KRPP-së "
        "ose të një organizate ndërkombëtare; burimi tregohet te lista."
    )
    _cards([key for key in shown_signals if is_red_flag(key)])
    with st.expander("Sinjale statistikore (pa rregull të publikuar)"):
        _cards([key for key in shown_signals if not is_red_flag(key)])
    st.caption(
        "Sinjali është arsye për ta lexuar dosjen e tenderit, jo konstatim shkeljeje. "
        "Një tender mund të ketë disa sinjale."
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
    help="Shuma e vlerave të parashikuara të publikuara. Nuk është shpenzim i realizuar.",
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

with st.expander("Çfarë përfshijnë këto të dhëna?"):
    st.write(
        f"Analiza përfshin {fmt_number(len(gold))} tenderë të Publikimit 115 të KRPP-së, "
        "të shpërndarë nga Open Contracting Partnership. Është një version i ruajtur i të dhënave, "
        "pa përditësim automatik; nuk përfaqëson domosdoshmërisht çdo prokurim në Kosovë."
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
        "Objekti `award` në të dhënat burimore përfaqëson një vendim për dhënien e kontratës. "
        "Ai nuk dëshmon se kontrata është nënshkruar apo zbatuar, ose se janë kryer pagesa. "
        "Diferenca ndërmjet vlerës së parashikuar dhe vlerës sipas vendimeve "
        "nuk duhet interpretuar si kursim buxhetor."
    )
    st.markdown("[Burimi i të dhënave](https://data.open-contracting.org/en/publication/115)")

with st.expander("Si krijohen flamujt e kuq dhe sinjalet statistikore?"):
    st.write(
        "Faqja Anomalitë i mbledh sinjalet në lista të veçanta. Flamujt e kuq kontrollojnë "
        "fakte të regjistruara sipas rregullave të publikuara nga ligji për prokurimin publik, "
        "KRPP-ja ose organizata ndërkombëtare; burimi tregohet te çdo listë."
    )
    st.write(
        "Dy sinjale janë statistikore dhe nuk kanë rregull të publikuar: gjasa për ankesë sipas "
        "modelit të mbikëqyrur dhe tenderi i pazakontë sipas modeleve të pambikëqyrura."
    )
    st.write(
        "Asnjë sinjal nuk është konstatim shkeljeje. Sinjali tregon vetëm se dosja e tenderit "
        "meriton të lexohet."
    )

with st.expander("Pikët e kombinuara dhe modeli i ankesave (faqja Sinjalet për shqyrtim)"):
    st.write(
        "Faqja Sinjalet për shqyrtim ruan analizën e hollësishme të projektit. Rregullat e saj "
        "shqyrtojnë pjesëmarrjen e ofertuesve, vlerat dhe afatet. "
        f"Renditjet e prodhuara nga {ensemble_family_count} modele për zbulimin e anomalive "
        "kombinohen me pikët sipas rregullave dhe me krahasimin me tenderë të ngjashëm. "
        "Pikët shprehin pozicionin relativ brenda bashkësisë së analizuar; nuk tregojnë "
        "probabilitetin e mashtrimit."
    )
    st.write(
        "Listat e faqes Anomalitë nuk i përdorin këto pikë; lista e tenderëve të pazakontë "
        "përdor vetëm përputhjen ndërmjet të njëjtave modele."
    )
    st.write(
        "Pamja «Sipas modelit të ankesave» përdor një model të veçantë, që i rendit tenderët "
        "sipas ngjashmërisë me tenderët e mëparshëm me ankesë të regjistruar në OSHP. Ky model "
        "është vlerësuar me regjistrin e ankesave; rezultatet dhe kufizimet gjenden te faqja "
        "Vlerësimi i modeleve. Ankesa e regjistruar nuk është konstatim shkeljeje."
    )

st.caption(
    "Punim diplome (Bachelor) · Paneli është vegël kërkimore; nuk është shërbim zyrtar i "
    "institucioneve."
)
