"""Guided start: choose a kind of signal, choose a tender, read why it was flagged."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st
from _bootstrap import app_link, cached_dashboard_bundle, fmt_eur, page_header
from _charts import (
    NBSP,
    category_label,
    count_phrase,
    fmt_eur_exact,
    fmt_number,
    procedure_label,
    sq_table,
)
from _signals import (
    ALL,
    ORDER,
    SIGNAL_KEY,
    SIGNAL_TEXT,
    available,
    bid_note,
    chosen_position,
    clean_title,
    export_table,
    is_red_flag,
    overview,
    plain_markdown,
    reasons,
    search_key,
    short_names,
    signal_text,
    sources_markdown,
)

st.set_page_config(page_title="Anomalitë · Prokurimi në Kosovë", page_icon="🔎", layout="wide")
page_header(
    "Anomalitë: tenderë që meritojnë shqyrtim",
    "Tre hapa: zgjidhni llojin e sinjalit, zgjidhni një tender nga lista dhe lexoni pse u shënua.",
)

manifest, flagged = overview()
if flagged.empty:
    st.warning(
        "Lista e sinjaleve nuk përputhet me këtë version të të dhënave. Hapni pamjen e "
        "hollësishme, ku çdo listë llogaritet veçmas."
    )
    app_link("pages/3_Anomalies.py", "Hap sinjalet për shqyrtim →")
    st.stop()

gold = cached_dashboard_bundle()["gold"]
described = gold[
    ["ocid", "title", "procuring_entity_name", "category", "procedure_subtype", "start_date"]
].drop_duplicates("ocid")
tenders = flagged.merge(described, on="ocid", how="left", validate="one_to_one")
tenders["title"] = tenders["title"].map(clean_title)
tenders["procuring_entity_name"] = tenders["procuring_entity_name"].fillna("—")
tenders["search"] = (tenders["title"] + " " + tenders["procuring_entity_name"]).map(search_key)

OPTIONS = [ALL, *available(manifest)]
VALUES = {
    0: "Të gjitha vlerat",
    10_000: "Nga 10 000 €",
    100_000: "Nga 100 000 €",
    500_000: "Nga 500 000 €",
    1_000_000: "Nga 1 000 000 €",
}
ALL_YEARS = "Të gjitha vitet"
SHOWN = 300
PRICE = {
    "label": "Çmimi (% e vlerës së parashikuar)",
    "value": lambda rows: 100 * rows["price_share"],
    "format": "%.1f",
    "help": "Vlera sipas vendimit si përqindje e vlerës së parashikuar.",
}
BIDDERS = {
    "label": "Ofertues",
    "value": lambda rows: rows["num_bidders"],
    "format": "%d",
    "help": "Numri i operatorëve ekonomikë që dorëzuan ofertë.",
}
# Decimal places of the columns that are written as in the text; a whole number («%d») keeps
# Streamlit's own format, which puts no space into a year.
DECIMALS = {"localized": 0, "%.0f": 0, "%.1f": 1, "%.2f": 2}
# Beside the title, each list shows the facts its own signal rests on.
FACTS = {
    "one_bidder_at_estimate": [PRICE],
    "short_period": [
        {
            "label": "Afati (ditë)",
            "value": lambda rows: rows["open_days"],
            "format": "%.1f",
            "help": "Ditët gjatë të cilave u pranuan ofertat, nga publikimi i njoftimit.",
        },
        {
            "label": "Minimumi ligjor (ditë)",
            "value": lambda rows: rows["shortest_legal_days"],
            "format": "%d",
            "help": "Afati më i shkurtër që lejon ligji, edhe kur afati shkurtohet për urgjencë.",
        },
        BIDDERS,
    ],
    "far_above_estimate": [
        {
            "label": "Tejkalimi (€)",
            "value": lambda rows: rows["excess_eur"].round(),
            "format": "localized",
            "help": "Vlera sipas vendimit minus vlera e parashikuar.",
        },
        PRICE,
    ],
    "no_public_call": [
        {
            "label": "Vlera sipas vendimit (€)",
            "value": lambda rows: rows["awarded_eur"].round(),
            "format": "localized",
            "help": "Vlera sipas vendimit për dhënien e kontratës.",
        },
        BIDDERS,
    ],
    "late_award": [
        {
            "label": "Vendimi pas (ditë)",
            "value": lambda rows: rows["days_to_award"],
            "format": "%d",
            "help": "Ditët nga afati për dorëzimin e ofertave deri te vendimi për dhënien e "
            "kontratës.",
        },
        {
            "label": "Kufiri (ditë)",
            "value": lambda rows: rows["award_fence_days"],
            "format": "%d",
            "help": "Kufiri i vonesave të zakonshme për këtë lloj procedure: kuartili i tretë "
            "plus 1,5 herë devijimi interkuartil (Q3 + 1,5 × IQR). Vendimet mbi këtë kufi "
            "shënohen.",
        },
    ],
    "split_below_threshold": [
        {
            "label": "Tenderë në grup",
            "value": lambda rows: rows["split_group_size"],
            "format": "%d",
            "help": "Tenderë me tituj të ngjashëm të të njëjtit autoritet kontraktues brenda "
            "90 ditëve, secili pak nën prag.",
        },
        {
            "label": "Vlera e grupit (€)",
            "value": lambda rows: rows["split_group_value_eur"].round(),
            "format": "localized",
            "help": "Vlera e parashikuar e të gjithë tenderëve të grupit bashkë.",
        },
        {
            "label": "Pragu (€)",
            "value": lambda rows: rows["split_threshold_eur"],
            "format": "localized",
            "help": "Pragu ligjor i vlerës nën të cilin është secili tender.",
        },
    ],
    "identical_bids": [
        {
            "label": "Çmimi identik (€)",
            "value": lambda rows: rows["identical_price_eur"].round(),
            "format": "localized",
            "help": "Çmimi më i lartë që dhanë të paktën dy ofertues për të njëjtin lot.",
        },
        {
            "label": "Lote",
            "value": lambda rows: rows["identical_price_lots"],
            "format": "%d",
            "help": "Në sa lote pati çmime identike.",
        },
    ],
    "buyer_concentration": [
        {
            "label": "Pjesa e fituesit (%)",
            "value": lambda rows: 100 * rows["concentration_share"],
            "format": "%.0f",
            "help": "Pjesa e fituesit në vlerën e kontratave të autoritetit kontraktues në "
            "atë vit.",
        },
        {
            "label": "Viti i vendimit",
            "value": lambda rows: rows["concentration_year"],
            "format": "%d",
            "help": "Viti për të cilin llogaritet pjesa e fituesit.",
        },
    ],
    "likely_complaint": [
        {
            "label": "Vlerësimi i modelit",
            "value": lambda rows: rows["complaint_score"],
            "format": "%.2f",
            "help": "Vlerësimi i modelit të ankesave, nga 0 në 1. Nuk është probabilitet.",
        }
    ],
    "unusual_for_models": [
        {
            "label": "Modele që përputhen",
            "value": lambda rows: rows["models_agreeing"],
            "format": "%d",
            "help": "Sa modele të pambikëqyrura e rendisin tenderin ndër më të pazakontët.",
        }
    ],
    "expensive_bid_won": [
        {
            "label": "Dallimi (€)",
            "value": lambda rows: rows["bid_difference_eur"].round(),
            "format": "localized",
            "help": "Sa euro më e shtrenjtë ishte oferta fituese se oferta më e lirë.",
        },
        {
            "label": "Dallimi (%)",
            "value": lambda rows: 100 * rows["bid_difference_share"],
            "format": "%.1f",
            "help": "Sa për qind më e shtrenjtë ishte oferta fituese se oferta më e lirë.",
        },
        {
            "label": "Më e lira (% e vlerës së parashikuar)",
            "value": lambda rows: 100 * rows["lowest_bid_vs_estimate"],
            "format": "%.0f",
            "help": "Oferta më e lirë si përqindje e vlerës së parashikuar. Një vlerë shumë e "
            "ulët mund të tregojë ofertë jo-normalisht të ulët.",
        },
    ],
}
counts = manifest["counts"]


def _date(value: object) -> str:
    """A date of the source as dd.mm.yyyy."""
    return pd.Timestamp(value).strftime("%d.%m.%Y") if pd.notna(value) else "pa datë"


def _listed(count: object) -> str:
    """«2 669 tenderë» kept together, so a wrapped label never ends with a bare number."""
    return f"{fmt_number(count)}{NBSP}tenderë"


def _option_label(key: str) -> str:
    if key == ALL:
        return f"Të gjitha sinjalet · {_listed(counts['any']['tenders'])}"
    kind = "" if is_red_flag(key) else " · sinjal statistikor"
    return f"{SIGNAL_TEXT[key]['name']}{kind} · {_listed(counts[key]['tenders'])}"


# ---------------------------------------------------------------- step 1
st.subheader("1 · Zgjidhni llojin e sinjalit")
if st.session_state.get(SIGNAL_KEY) not in {None, *OPTIONS}:
    st.session_state[SIGNAL_KEY] = ALL
choose, explain = st.columns([1, 1.25])
with choose:
    signal = st.radio(
        "Lloji i sinjalit",
        OPTIONS,
        format_func=_option_label,
        key=SIGNAL_KEY,
        label_visibility="collapsed",
    )
    st.caption(
        "Flamujt e kuq kontrollojnë fakte të regjistruara sipas rregullave të publikuara nga "
        "ligji, KRPP-ja ose organizata ndërkombëtare; sinjalet statistikore nuk kanë rregull "
        "të publikuar. Numrat tregojnë sa tenderë ka secila listë; një tender mund të jetë në "
        "disa lista."
    )
    app_link("pages/8_Fjalori.py", "Fjalori i termave →")
text = signal_text(signal, manifest)
with explain, st.container(border=True):
    st.markdown(f"**{text['name']}**")
    st.write(text["what"])
    st.markdown(f"**Pse ka rëndësi.** {text['why']}")
    st.markdown(f"**Çfarë të kontrolloni.** {text['check']}")
    st.caption(f"Çfarë nuk tregon: {text['limit']}")
    if signal != ALL:
        st.caption(f"Burimi: {sources_markdown(signal)}")

# ---------------------------------------------------------------- steps 2 and 3, side by side
pick, why = st.columns([1.2, 1], gap="large")
with pick:
    st.subheader("2 · Zgjidhni një tender nga lista")
    years = sorted((int(y) for y in tenders["year"].dropna().unique()), reverse=True)
    query = st.text_input(
        "Kërko në titull ose në emrin e autoritetit kontraktues",
        key="demo_query",
        placeholder="p.sh. rrugë, spital, Prishtinë",
    ).strip()
    by_year, by_value = st.columns(2)
    year = by_year.selectbox("Viti i publikimit", [ALL_YEARS, *years], key="demo_year")
    minimum = by_value.selectbox(
        "Vlera e parashikuar (minimumi)",
        list(VALUES),
        format_func=VALUES.__getitem__,
        key="demo_value",
    )

    with_signal = tenders if signal == ALL else tenders.loc[tenders[signal]]
    listed = with_signal
    if minimum:  # "all values" keeps tenders published without an estimate
        listed = listed.loc[listed["estimated_value_eur"].ge(minimum)]
    if year != ALL_YEARS:
        listed = listed.loc[listed["year"].eq(year)]
    if query:
        listed = listed.loc[listed["search"].str.contains(search_key(query), regex=False)]
    columns, ascending, order_text = ORDER[signal]
    listed = listed.sort_values([*columns, "ocid"], ascending=[*ascending, True])
    shown = listed.head(SHOWN).reset_index(drop=True)

    narrowed = (
        f" nga {fmt_number(len(with_signal))} me këtë zgjedhje sinjali"
        if len(listed) < len(with_signal)
        else ""
    )
    authorities = count_phrase(
        listed["procuring_entity_name"].nunique(),
        "autoritet kontraktues",
        "autoritete kontraktuese",
    )
    st.markdown(
        f"**{count_phrase(len(listed), 'tender', 'tenderë')} në listë**{narrowed} · vlera e "
        f"parashikuar gjithsej {fmt_eur(listed['estimated_value_eur'].sum())} · {authorities}"
    )

    selected = []
    if listed.empty:
        st.info(
            "Asnjë tender nuk përputhet me këto zgjedhje. Zgjidhni «Të gjitha vitet», ulni "
            "vlerën minimale ose hiqni kërkimin."
        )
    else:
        st.caption(
            f"Renditja: {order_text}. **Klikoni kutinë në fillim të një rreshti**; shpjegimi "
            "i tenderit shfaqet te hapi 3."
        )
        facts = FACTS.get(signal, [])
        table = pd.DataFrame(
            {
                "Titulli i tenderit": shown["title"],
                **(
                    {}
                    if facts
                    else {
                        "Flamuj të kuq": shown["red_flags"],
                        "Numri i sinjaleve": shown["signals"],
                    }
                ),
                **{fact["label"]: fact["value"](shown) for fact in facts},
                "Vlera e parashikuar (€)": shown["estimated_value_eur"].round(),
                **({} if facts else {"Llojet e sinjaleve": shown.apply(short_names, axis=1)}),
                "Autoriteti kontraktues": shown["procuring_entity_name"],
                "Viti": shown["year"],
                **({"Numri i sinjaleve": shown["signals"]} if facts else {}),
            }
        )
        event = st.dataframe(
            sq_table(
                table,
                {
                    "Vlera e parashikuar (€)": 0,
                    **{
                        fact["label"]: DECIMALS[fact["format"]]
                        for fact in facts
                        if fact["format"] in DECIMALS
                    },
                },
            ),
            hide_index=True,
            use_container_width=True,
            height=422,
            on_select="rerun",
            selection_mode="single-row",
            key=f"demo_table_{signal}",
            column_config={
                "Titulli i tenderit": st.column_config.TextColumn(width="medium"),
                "Llojet e sinjaleve": st.column_config.TextColumn(width="medium"),
                **{
                    fact["label"]: st.column_config.NumberColumn(
                        format=None if fact["format"] in DECIMALS else fact["format"],
                        help=fact["help"],
                    )
                    for fact in facts
                },
                "Vlera e parashikuar (€)": st.column_config.NumberColumn(),
                "Autoriteti kontraktues": st.column_config.TextColumn(width="medium"),
                "Viti": st.column_config.NumberColumn(format="%d"),
                "Numri i sinjaleve": st.column_config.NumberColumn(
                    format="%d", help="Sa lloje sinjalesh ka tenderi gjithsej."
                ),
                "Flamuj të kuq": st.column_config.NumberColumn(
                    format="%d", help="Sa flamuj të kuq sipas rregullave të publikuara ka tenderi."
                ),
            },
        )
        selected = list(event.selection.rows) if event and event.selection else []
        if len(listed) > SHOWN:
            st.caption(
                f"Shfaqen {fmt_number(SHOWN)} tenderët e parë nga {fmt_number(len(listed))}; "
                "ngushtoni listën me vitin, vlerën ose kërkimin. Skedari CSV i përmban të gjithë."
            )
        st.download_button(
            "Shkarko listën (CSV)",
            # The byte-order mark lets spreadsheet programs read ë and ç correctly.
            data=export_table(listed).to_csv(index=False).encode("utf-8-sig"),
            file_name="tenderet-me-sinjale.csv",
            mime="text/csv",
        )

with why:
    st.subheader("3 · Pse u shënua ky tender?")
    if listed.empty:
        st.caption("Shpjegimi shfaqet kur lista ka të paktën një tender.")
    else:
        row = shown.iloc[chosen_position(selected, len(shown))]
        st.caption(
            "Tenderi i zgjedhur nga lista."
            if selected
            else "Po shfaqet tenderi i parë i listës; klikoni një rresht për ta ndryshuar."
        )
        with st.container(border=True):
            st.markdown(f"#### {plain_markdown(row['title'])}")
            year_text = str(int(row["year"])) if pd.notna(row["year"]) else "pa vit"
            st.caption(
                f"{row['procuring_entity_name']} · {category_label(row['category'])} · "
                f"{procedure_label(row['procedure_subtype'])} · {year_text} · "
                f"Identifikuesi i tenderit (OCID): {row['ocid']}"
            )
            unknown = "nuk është publikuar"
            estimate = (
                fmt_eur_exact(row["estimated_value_eur"])
                if pd.notna(row["estimated_value_eur"])
                else unknown
            )
            awarded = (
                fmt_eur_exact(row["awarded_eur"])
                if pd.notna(row["awarded_eur"])
                else "pa vendim të publikuar"
            )
            bidders = fmt_number(row["num_bidders"]) if pd.notna(row["num_bidders"]) else unknown
            days = (
                f"{fmt_number(row['open_days'], 1)} ditë" if pd.notna(row["open_days"]) else unknown
            )
            decided = (
                f"{fmt_number(row['days_to_award'])} ditë pas afatit për dorëzimin e ofertave"
                if pd.notna(row["days_to_award"])
                else "nuk është publikuar ose datat nuk përputhen"
            )
            complaints = (
                fmt_number(row["complaints_registered"])
                if pd.notna(row["complaints_registered"])
                else "regjistri nuk e mbulon këtë tender"
            )
            st.markdown(
                f"Vlera e parashikuar: **{estimate}**  \n"
                f"Vlera sipas vendimit: **{awarded}**  \n"
                f"Numri i ofertuesve: **{bidders}**  \n"
                f"Afati për dorëzimin e ofertave: **{days}**  \n"
                f"Vendimi për dhënien e kontratës: **{decided}**  \n"
                f"Ankesa të regjistruara në OSHP: **{complaints}**"
            )
            tender_reasons = reasons(row, manifest)
            st.markdown(f"##### Sinjalet e këtij tenderi ({len(tender_reasons)})")
            for key, sentence in tender_reasons:
                kind = "" if is_red_flag(key) else " · sinjal statistikor"
                st.markdown(
                    f"**{SIGNAL_TEXT[key]['name']}{kind}.** {sentence}\n\n"
                    f"- *Çfarë të kontrolloni:* {SIGNAL_TEXT[key]['check']}\n"
                    f"- *Çfarë nuk tregon:* {SIGNAL_TEXT[key]['limit']}\n"
                    f"- *Burimi:* {sources_markdown(key)}"
                )
            if row.get("split_below_threshold", False):
                group = tenders.loc[tenders["split_group"].eq(row["split_group"])].sort_values(
                    "start_date"
                )
                st.caption(
                    "Tenderët e grupit: "
                    + " · ".join(
                        f"{_date(member['start_date'])}, "
                        f"{fmt_number(round(member['estimated_value_eur']))}{NBSP}€"
                        + (" (ky tender)" if member["ocid"] == row["ocid"] else "")
                        for _, member in group.iterrows()
                    )
                )
            note = bid_note(row)
            if note:
                st.caption(note)
            if row["notice_url"]:
                st.link_button(
                    "Hap njoftimin zyrtar ↗",
                    row["notice_url"],
                    type="primary",
                    use_container_width=True,
                )
            else:
                st.caption(
                    "Të dhënat nuk kanë lidhje te njoftimi zyrtar i këtij tenderi. Kërkojeni në "
                    "platformën e-Prokurimi me numrin e prokurimit: është pjesa e identifikuesit "
                    "(OCID) pas «ocds-uhzcmx-»."
                )
            if st.button("Hap analizën e hollësishme të tenderit →", use_container_width=True):
                st.session_state["review_ocid"] = str(row["ocid"])
                st.switch_page(Path(__file__).with_name("3_Anomalies.py"))

st.caption(
    "Sinjali është arsye për ta lexuar dosjen e tenderit, jo konstatim shkeljeje. Flamujt e kuq "
    "kontrollojnë fakte të regjistruara sipas rregullave të publikuara, dhe burimi tregohet te "
    "secili. Vetëm lista e modelit të ankesave është matur me një rezultat të jashtëm (ankesat e "
    "regjistruara)."
)
