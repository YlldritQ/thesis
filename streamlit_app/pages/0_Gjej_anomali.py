"""Guided start: choose a kind of signal, choose a tender, read why it was flagged."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st
from _bootstrap import app_link, cached_dashboard_bundle, fmt_eur, page_header
from _charts import (
    MONEY,
    NBSP,
    category_label,
    count_phrase,
    fmt_eur_full,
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
    render_reasons,
    search_key,
    short_names,
    signal_text,
    sources_markdown,
)
from _tour import SEARCHES, start_tour

st.set_page_config(page_title="Anomalitë · Prokurimi në Kosovë", page_icon="🔎", layout="wide")
rehearsal = start_tour("Gjej_anomali")
manifest, flagged = overview()
if flagged.empty:
    page_header("Anomalitë")
    st.warning(
        "Lista e sinjaleve nuk përputhet me këtë version të të dhënave. Hapni pamjen e "
        "hollësishme, ku çdo listë llogaritet veçmas."
    )
    app_link("pages/3_Anomalies.py", "Hap sinjalet për shqyrtim →")
    st.stop()

dashboard = cached_dashboard_bundle()
gold = dashboard["gold"]
described = gold[
    ["ocid", "title", "procuring_entity_name", "category", "procedure_subtype", "start_date"]
].drop_duplicates("ocid")
tenders = flagged.merge(described, on="ocid", how="left", validate="one_to_one")
tenders["title"] = tenders["title"].map(clean_title)
tenders["procuring_entity_name"] = tenders["procuring_entity_name"].fillna("—")
tenders["search"] = (
    tenders["title"] + " " + tenders["procuring_entity_name"] + " " + tenders["ocid"]
).map(search_key)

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
    "format": "%.2f",
    "help": "100% do të thotë se çmimi përputhet me parashikimin, brenda rrumbullakimit të treguar.",
}
BIDDERS = {
    "label": "Ofertues",
    "value": lambda rows: rows["num_bidders"],
    "format": "%d",
    "help": "Numri i operatorëve ekonomikë që dorëzuan ofertë.",
}
# Decimal places of the columns that are written as in the text; a whole number («%d») keeps
# Streamlit's own format, which puts no space into a year.
DECIMALS = {"localized": MONEY, "%.0f": 0, "%.1f": 1, "%.2f": 2}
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
            "value": lambda rows: rows["excess_eur"],
            "format": "localized",
            "help": "Vlera sipas vendimit minus vlera e parashikuar.",
        },
        PRICE,
    ],
    "no_public_call": [
        {
            "label": "Vlera sipas vendimit (€)",
            "value": lambda rows: rows["awarded_eur"],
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
            "value": lambda rows: rows["split_group_value_eur"],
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
            "value": lambda rows: rows["identical_price_eur"],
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
            "value": lambda rows: rows["bid_difference_eur"],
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


def _set_search(view: str) -> None:
    """Open the same search as the presentation without enabling its controls."""
    st.query_params.pop("tender", None)
    st.session_state.update(
        demo_signal=ALL, demo_query=EXAMPLES[view], demo_year=ALL_YEARS, demo_value=0
    )


EXAMPLES = {**SEARCHES, "poqeste": "635-21-983-5-2-1"}
# A link to one result is just a prefilled search. Never use it to bypass the published list.
code = st.query_params.get("tender", "")
if code and not rehearsal:
    code = code.removeprefix("ocds-uhzcmx-")
    if st.session_state.get("_opened_tender") != code:
        st.session_state.update(demo_signal=ALL, demo_query=code, demo_year=ALL_YEARS, demo_value=0)
        st.session_state["_opened_tender"] = code
    if st.session_state.get("demo_query") != code:
        st.query_params.pop("tender", None)
        st.session_state.pop("_opened_tender", None)
else:
    st.session_state.pop("_opened_tender", None)

if st.session_state.get(SIGNAL_KEY) not in {None, *OPTIONS}:
    st.session_state[SIGNAL_KEY] = ALL
# Keep the chosen case above list controls for a direct link or an exact lookup.
lookup = (st.session_state.get("demo_query") or "").strip()
single = (
    bool(lookup)
    and not rehearsal
    and tenders["search"].str.contains(search_key(lookup), regex=False).sum() == 1
)
page_header(
    "Anomalitë",
    "Zgjidhni një tender për të parë çfarë gjetën rregullat dhe modelet.",
    compact=single,
)
pinned = st.container() if single else None


def render_filters():
    st.subheader("1 · Zgjidhni arsyen e kontrollit")
    choose, explain = st.columns([1, 1.25])
    with choose, st.expander("Filtroni sipas arsyes", expanded=rehearsal):
        signal = st.radio(
            "Lloji i sinjalit",
            OPTIONS,
            format_func=_option_label,
            key=SIGNAL_KEY,
            label_visibility="collapsed",
        )
        st.caption("Një tender mund të ketë disa sinjale. Filtri ndryshon vetëm listën.")
        app_link("pages/8_Fjalori.py", "Fjalori i termave →")
    if not rehearsal:
        with choose:
            all_filters_open = (
                signal == ALL
                and not st.session_state.get("demo_value")
                and st.session_state.get("demo_year", ALL_YEARS) == ALL_YEARS
            )
            if all_filters_open:
                examples = [
                    (view, title)
                    for view, title in [
                        ("poqeste", "Shkolla në Poqestë"),
                        ("istog", "Shkollat e Istogut"),
                        ("liceu", "Liceu Artistik"),
                        ("brezovica", "Brezovicë"),
                    ]
                    if tenders["search"].str.contains(search_key(EXAMPLES[view]), regex=False).sum()
                    == 1
                ]
                if examples:
                    with st.expander("Hapni një shembull"):
                        for view, title in examples:
                            st.button(
                                title, on_click=_set_search, args=(view,), use_container_width=True
                            )
            if not single and (not all_filters_open or lookup):
                st.button("Pastro filtrat dhe kërkimin", on_click=_set_search, args=("lista",))
    text = signal_text(signal, manifest)
    with explain, st.container(key="signals_summary"):
        if signal != ALL:
            st.markdown(f"**{text['name']}**")
        st.write(text["what"])
        with st.expander("Si ta lexoni këtë listë?"):
            st.markdown(f"**Pse ka rëndësi.** {text['why']}")
            st.markdown(f"**Çfarë të kontrolloni.** {text['check']}")
            st.caption(f"Çfarë nuk tregon: {text['limit']}")
            if text.get("method"):
                st.write(text["method"])
            if signal != ALL:
                st.caption(f"Burimi: {sources_markdown(signal)}")
    return signal


if single:
    st.button("Pastro filtrat dhe kërkimin", on_click=_set_search, args=("lista",))
controls = (
    st.expander("Kërkoni një tender tjetër ose ndryshoni filtrat") if single else st.container()
)
with controls:
    signal = render_filters()
    st.subheader("2 · Zgjidhni një tender")
    years = sorted((int(y) for y in tenders["year"].dropna().unique()), reverse=True)
    search, by_year, by_value = st.columns([2.3, 1, 1.35])
    query = search.text_input(
        "Titulli, numri i tenderit ose institucioni",
        key="demo_query",
        placeholder="p.sh. rrugë, spital, Prishtinë",
    ).strip()
    year = by_year.selectbox("Viti i publikimit", [ALL_YEARS, *years], key="demo_year")
    minimum = by_value.selectbox(
        "Vlera minimale e parashikuar",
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
        f" nga {fmt_number(len(with_signal))} para filtrimit"
        if len(listed) < len(with_signal)
        else ""
    )
    authorities = count_phrase(
        listed["procuring_entity_name"].nunique(),
        "autoritet kontraktues",
        "autoritete kontraktuese",
    )
    st.markdown(f"**{count_phrase(len(listed), 'tender', 'tenderë')} në listë**{narrowed}")
    if not listed.empty:
        total_estimate = listed["estimated_value_eur"].sum(min_count=1)
        estimate_label = fmt_eur(total_estimate) if pd.notna(total_estimate) else "e panjohur"
        st.caption(f"{authorities} · Vlera e parashikuar gjithsej {estimate_label}")

    selected = []
    if listed.empty:
        st.info(
            "Asnjë tender nuk përputhet me këto zgjedhje. Zgjidhni «Të gjitha vitet», ulni "
            "vlerën minimale ose hiqni kërkimin."
        )
    else:
        if len(listed) > 1:
            st.caption(
                "**Klikoni kutinë në fillim të një rreshti** "
                f"për të parë [shpjegimin e tenderit ↓](#rezultati). Lista renditet {order_text}."
            )
        else:
            st.caption("Gjetëm një tender. Shpjegimi i tij është i hapur.")
        facts = FACTS.get(signal, [])
        table = pd.DataFrame(
            {
                "Titulli i tenderit": shown["title"],
                **(
                    {}
                    if facts
                    else {
                        "Flamuj të kuq": shown["red_flags"],
                        "Votimi": shown["models_agreeing"].astype(int).astype(str)
                        + f"/{len(manifest['detector_families'])}",
                        "CatBoost": shown["likely_complaint"]
                        .map({True: "Po", False: "Jo"})
                        .where(shown["complaint_score"].notna(), "Pa pikë"),
                        "Numri i sinjaleve": shown["signals"],
                    }
                ),
                **{fact["label"]: fact["value"](shown) for fact in facts},
                "Vlera e parashikuar (€)": shown["estimated_value_eur"],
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
                    "Vlera e parashikuar (€)": MONEY,
                    **{
                        fact["label"]: DECIMALS[fact["format"]]
                        for fact in facts
                        if fact["format"] in DECIMALS
                    },
                },
            ),
            hide_index=True,
            use_container_width=True,
            height=min(245, 57 + 35 * len(shown)),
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
                    format="%d",
                    help="Shuma e rregullave të aktivizuara, votimit dhe modelit të ankesave. Secili grup modelesh shton më së shumti një sinjal.",
                ),
                "Votimi": st.column_config.TextColumn(
                    help="Së paku 3 vota nga 4 llogariten si një sinjal."
                ),
                "CatBoost": st.column_config.TextColumn(
                    help="A e përzgjodhi tenderin modeli i ankesave?"
                ),
                "Flamuj të kuq": st.column_config.NumberColumn(
                    format="%d", help="Sa flamuj të kuq sipas rregullave të publikuara ka tenderi."
                ),
            },
        )
        selected = list(event.selection.rows) if event and event.selection else []
        if len(listed) > SHOWN:
            st.caption(
                f"Shfaqen {fmt_number(SHOWN)} tenderët e parë nga {fmt_number(len(listed))}. "
                "Skedari CSV i përmban të gjithë tenderët e listës."
            )
        st.download_button(
            "Shkarko listën (CSV)",
            # The byte-order mark lets spreadsheet programs read ë and ç correctly.
            data=export_table(listed).to_csv(index=False).encode("utf-8-sig"),
            file_name="tenderet-me-sinjale.csv",
            mime="text/csv",
        )

with pinned if pinned is not None else st.container():
    if not single:
        st.subheader("3 · Pse është në listë?", anchor="rezultati")
    if listed.empty:
        st.caption("Shpjegimi shfaqet kur lista ka të paktën një tender.")
    else:
        row = shown.iloc[chosen_position(selected, len(shown))]
        if not selected and len(listed) > 1:
            st.caption(
                "Po shfaqet tenderi i parë i listës. Zgjidhni një rresht tjetër për ta ndryshuar."
            )
        with st.container(key=f"selected_{row['ocid']}"):
            title = plain_markdown(row["title"])
            if single:
                st.header(title)
            else:
                st.markdown(f"#### {title}")
            year_text = str(int(row["year"])) if pd.notna(row["year"]) else "pa vit"
            st.caption(
                f"{row['procuring_entity_name']} · {category_label(row['category'])} · "
                f"{procedure_label(row['procedure_subtype'])} · {year_text} · "
                f"OCID {row['ocid']}"
            )
            unknown = "nuk është publikuar"
            estimate = (
                fmt_eur_full(row["estimated_value_eur"])
                if pd.notna(row["estimated_value_eur"])
                else unknown
            )
            awarded = (
                fmt_eur_full(row["awarded_eur"])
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
                else "mungojnë data të krahasueshme"
                if pd.notna(row["awarded_eur"])
                else "pa datë të publikuar"
            )
            complaints = (
                fmt_number(row["complaints_registered"])
                if pd.notna(row["complaints_registered"])
                else "regjistri nuk e mbulon këtë tender"
            )
            reason_panel = st.container() if not rehearsal else None
            fact_area = (
                st.container() if rehearsal else st.expander("Shumat, afatet dhe ankesat në OSHP")
            )
            with fact_area, st.container(key="tender_facts"):
                st.markdown(
                    f"Vlera e parashikuar: **{estimate}**  \n"
                    f"Vlera sipas vendimit: **{awarded}**  \n"
                    f"Numri i ofertuesve: **{bidders}**  \n"
                    f"Afati për dorëzimin e ofertave: **{days}**  \n"
                    f"Vendimi për dhënien e kontratës: **{decided}**  \n"
                    f"Ankesa të regjistruara në OSHP: **{complaints}**"
                )
            with reason_panel if reason_panel is not None else st.container():
                render_reasons(row, manifest, gold, dashboard["awards"])
            if row.get("split_below_threshold", False):
                group = tenders.loc[tenders["split_group"].eq(row["split_group"])].sort_values(
                    "start_date"
                )
                st.caption(
                    "Tenderët e grupit: "
                    + " · ".join(
                        f"{_date(member['start_date'])}, "
                        f"{fmt_eur_full(member['estimated_value_eur'])}"
                        + (" (ky tender)" if member["ocid"] == row["ocid"] else "")
                        for _, member in group.iterrows()
                    )
                )
            note = bid_note(row)
            if note:
                st.caption(note)
            notice, more = st.columns(2)
            if row["notice_url"]:
                notice.link_button(
                    "Hap njoftimin zyrtar ↗",
                    row["notice_url"],
                    type="primary",
                    use_container_width=True,
                )
            else:
                notice.caption(
                    "Të dhënat nuk kanë lidhje te njoftimi zyrtar i këtij tenderi. Kërkojeni në "
                    "platformën e-Prokurimi me numrin e prokurimit: është pjesa e identifikuesit "
                    "(OCID) pas «ocds-uhzcmx-»."
                )
            if more.button("Hap analizën e hollësishme të tenderit →", use_container_width=True):
                st.session_state["review_ocid"] = str(row["ocid"])
                if row["unusual_for_models"] and (
                    signal == "unusual_for_models" or not row["likely_complaint"]
                ):
                    st.session_state["anomaly_review_view"] = "agreement"
                elif row["likely_complaint"]:
                    st.session_state["anomaly_review_view"] = "complaint_model"
                st.switch_page(Path(__file__).with_name("3_Anomalies.py"))

st.caption(
    "Çdo sinjal është arsye për kontroll, jo konstatim shkeljeje. "
    "Për të verifikuar rastin, nisni nga njoftimi zyrtar dhe dosja e tenderit."
)
