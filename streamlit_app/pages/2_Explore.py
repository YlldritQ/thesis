"""Search and understand individual procurement records."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st
from _bootstrap import cached_dashboard_bundle, fmt_eur, page_header, sidebar_filters
from _charts import (
    MONEY,
    category_label,
    count_phrase,
    fmt_eur_full,
    fmt_number,
    method_label,
    procedure_label,
    sq_table,
)
from _narrative import METRIC_HELP, contract_severity, explain_flags, plain_summary
from _signals import overview, render_reasons

from thesis.anomaly import RULES

RULE_BY_CODE = {rule.code: rule for rule in RULES}


def _has_recorded_award(row: pd.Series | dict) -> bool:
    was_awarded = row.get("was_awarded")
    if pd.notna(was_awarded):
        return bool(was_awarded)
    n_awards = row.get("n_awards", 0)
    return bool(pd.notna(n_awards) and float(n_awards) >= 1)


def _flag_kind(code: str) -> str:
    rule = RULE_BY_CODE.get(code)
    if rule is None:
        return "sinjal për verifikim"
    return (
        "Ky rregull shton pikë."
        if rule.score_enabled
        else "Ky kontroll nuk shton pikë. Verifikoni të dhënat në burim."
    )


def _signal_status(listed: pd.DataFrame) -> str:
    """One line under the title that agrees with the signals listed further down."""
    if listed.empty:
        return "⚪ **Pa flamuj të kuq dhe pa sinjale statistikore**"
    row = listed.iloc[0]
    red = int(row["red_flags"])
    statistical = int(row["signals"]) - red
    parts = []
    if red:
        parts.append(count_phrase(red, "flamur i kuq", "flamuj të kuq"))
    if statistical:
        parts.append(count_phrase(statistical, "sinjal statistikor", "sinjale statistikore"))
    return f"{'🚩' if red else '🔎'} **{' dhe '.join(parts)}**"


st.set_page_config(page_title="Kërko tenderë · Prokurimi në Kosovë", page_icon="🔍", layout="wide")
page_header(
    "Kërko tenderë",
    "Shkruani disa fjalë nga titulli ose emrin e institucionit. Pastaj zgjidhni një tender "
    "poshtë tabelës për të parë vlerat, numrin e ofertuesve dhe sinjalet.",
)

dashboard = cached_dashboard_bundle(include_review=True)
gold = dashboard["gold"]
awards = dashboard["awards"]
signal_manifest, signal_tenders = overview()
filtered = sidebar_filters(gold)

q = st.text_input(
    "Kërko sipas titullit, institucionit ose fituesit",
    placeholder="P.sh. pajisje mjekësore ose emri i një komune",
    help="Mund të përdorni edhe numrin e tenderit ose OCID. Kërkimi sipas emrit ose numrit "
    "të biznesit përfshin vetëm operatorët që figurojnë në vendimet për dhënien e kontratës.",
).strip()

if q:
    mask = pd.Series(False, index=filtered.index)
    for field in ("title", "ocid", "procuring_entity_name", "tender_id"):
        mask |= filtered[field].astype("string").str.contains(q, case=False, regex=False, na=False)
    supplier_mask = pd.Series(False, index=awards.index)
    for field in (
        "supplier_name",
        "supplier_legal_name",
        "supplier_business_id",
        "supplier_party_id",
    ):
        supplier_mask |= (
            awards[field].astype("string").str.contains(q, case=False, regex=False, na=False)
        )
    mask |= filtered["ocid"].isin(awards.loc[supplier_mask, "ocid"])
    result = filtered.loc[mask].copy()
else:
    result = filtered.copy()

SORT_LABELS = {
    "Publikimet më të reja": ("release_date", False),
    "Publikimet më të vjetra": ("release_date", True),
    "Vlera e parashikuar më e lartë": ("estimated_value_eur", False),
    "Vlera e parashikuar më e ulët": ("estimated_value_eur", True),
    "Më shumë pikë sipas rregullave": ("rule_score", False),
    "Më shumë pikë të kombinuara": ("ensemble_score", False),
    "Më të pazakontët sipas Isolation Forest": ("iso_score", False),
}
sort_by = st.selectbox(
    "Rendit rezultatet",
    list(SORT_LABELS),
    help="Isolation Forest krahason tenderët pa përdorur ankesat (unsupervised learning). "
    "Sa më i lartë të jetë score, aq më shumë dallon tenderi nga të tjerët.",
)
sort_col, ascending = SORT_LABELS[sort_by]
result = result.sort_values(sort_col, ascending=ascending)

c1, c2, c3 = st.columns(3)
c1.metric("Tenderë të gjetur", fmt_number(len(result)))
c2.metric("Vlera e parashikuar", fmt_eur(result["estimated_value_eur"].sum(min_count=1)))
c3.metric("Autoritete kontraktuese", fmt_number(result["procuring_entity_id"].nunique()))

if result.empty:
    st.info(
        "Nuk u gjet asnjë tender. Provoni një fjalë tjetër ose hiqni disa filtra nga menyja "
        "anësore."
    )
else:
    technical_columns = st.checkbox(
        "Shfaq identifikuesit, numrin e vendimeve dhe pikët", value=False
    )
    display_cols = [
        "title",
        "procuring_entity_name",
        "release_date",
        "estimated_value_eur",
        "total_awarded_eur",
        "num_bidders",
        "category",
        "method",
    ]
    if technical_columns:
        display_cols += ["ocid", "n_awards", "rule_score", "iso_score", "ensemble_score"]
    table = result[[*display_cols, "was_awarded"]].head(500).copy()
    table["release_date"] = pd.to_datetime(table["release_date"]).dt.date
    has_award = table.apply(_has_recorded_award, axis=1)
    table.loc[~has_award, "total_awarded_eur"] = float("nan")
    table["category"] = table["category"].map(category_label)
    table["method"] = table["method"].map(method_label)
    table = table.drop(columns="was_awarded")
    st.dataframe(
        sq_table(
            table,
            {
                "estimated_value_eur": MONEY,
                "total_awarded_eur": MONEY,
                "num_bidders": 0,
                "n_awards": 0,
            },
        ),
        use_container_width=True,
        hide_index=True,
        height=350,
        column_config={
            "title": st.column_config.TextColumn("Titulli i tenderit", width="large"),
            "ocid": st.column_config.TextColumn("Identifikuesi (OCID)"),
            "release_date": st.column_config.DateColumn("Data e publikimit", format="DD.MM.YYYY"),
            "procuring_entity_name": st.column_config.TextColumn("Autoriteti kontraktues"),
            "category": st.column_config.TextColumn("Kategoria"),
            "method": st.column_config.TextColumn("Procedura e prokurimit"),
            "estimated_value_eur": st.column_config.NumberColumn(
                "Vlera e parashikuar (€)", help=METRIC_HELP["estimated_value_eur"]
            ),
            "total_awarded_eur": st.column_config.NumberColumn(
                "Vlera sipas vendimeve (€)", help=METRIC_HELP["total_awarded_eur"]
            ),
            "num_bidders": st.column_config.NumberColumn(
                "Numri i ofertuesve", help=METRIC_HELP["num_bidders"]
            ),
            "n_awards": st.column_config.NumberColumn(
                "Numri i vendimeve", help=METRIC_HELP["n_awards"]
            ),
            "rule_score": st.column_config.ProgressColumn(
                "Pikët sipas rregullave", min_value=0.0, max_value=1.0, format="%.2f"
            ),
            "iso_score": st.column_config.ProgressColumn(
                "Score i Isolation Forest",
                min_value=0.0,
                max_value=1.0,
                format="%.2f",
                help="Sa i pazakontë është tenderi krahasuar me të tjerët (0–1).",
            ),
            "ensemble_score": st.column_config.ProgressColumn(
                "Pikët e kombinuara",
                min_value=0.0,
                max_value=1.0,
                format="%.2f",
                help=METRIC_HELP["ensemble_score"],
            ),
        },
    )
    st.caption(
        "Qeliza bosh ose shenja «—» tregon se mungon një vlerë ose një vendim. "
        "Për shembull, kur mungon numri i ofertuesve, nuk dimë sa kompani konkurruan."
    )
    if len(result) > 500:
        st.caption(
            "Tabela dhe lista poshtë saj shfaqin 500 rezultatet e para nga "
            f"{fmt_number(len(result))}. "
            "Për të gjetur një tender tjetër, shtoni një fjalë në kërkim ose përdorni filtrat."
        )

st.divider()
st.subheader("Shqyrtimi i një tenderi")
lookup = gold.set_index("ocid")


def _tender_label(value: str) -> str:
    row = lookup.loc[value]
    return f"{row['title']} · {row['procuring_entity_name']} · {value}"


selected = st.selectbox(
    "Zgjidh nga rezultatet",
    result["ocid"].head(500).tolist(),
    format_func=_tender_label,
    disabled=result.empty,
    placeholder="Nuk ka rezultate" if result.empty else "Zgjidh një tender",
)
with st.expander("Kërko drejtpërdrejt me OCID"):
    manual = st.text_input("Identifikuesi OCID", placeholder="ocds-…").strip()
    st.caption(
        "OCID është kodi unik i tenderit. Kur e shkruani këtu, kërkimi përfshin gjithë arkivin. "
        "Fshijeni kodin për t’u kthyer te tenderi që zgjodhët nga lista."
    )
ocid = manual or selected

if ocid:
    rec = gold[gold["ocid"] == ocid]
    if rec.empty:
        st.warning(
            "Nuk u gjet tender me këtë identifikues OCID. Kontrolloni nëse e keni kopjuar saktë "
            "dhe të plotë."
        )
    else:
        r = rec.iloc[0]
        rd = r.to_dict()
        sev = contract_severity(rd)
        listed = signal_tenders[signal_tenders["ocid"].eq(ocid)] if signal_manifest else None
        st.subheader(str(r["title"]))
        st.markdown(
            f"{sev['emoji']} **{sev['label']}**" if listed is None else _signal_status(listed)
        )
        st.write(plain_summary(rd))
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(
            "Vlera e parashikuar",
            fmt_eur_full(r["estimated_value_eur"]),
            help=METRIC_HELP["estimated_value_eur"],
        )
        c2.metric(
            "Vlera sipas vendimeve",
            fmt_eur_full(r["total_awarded_eur"]) if _has_recorded_award(r) else "—",
            help=METRIC_HELP["total_awarded_eur"],
        )
        c3.metric(
            "Ofertues të regjistruar",
            fmt_number(r["num_bidders"]) if pd.notna(r["num_bidders"]) else "—",
            help=METRIC_HELP["num_bidders"],
        )
        days = r["days_tender_open"]
        duration = (
            "Për verifikim"
            if pd.notna(days) and days < 0
            else (f"{fmt_number(days, 1)} ditë" if pd.notna(days) else "—")
        )
        c4.metric("Afati për dorëzimin e ofertave", duration, help=METRIC_HELP["days_tender_open"])
        if pd.notna(days) and days < 0:
            st.caption(
                f"Sipas datave të publikuara, afati për oferta përfundon {fmt_number(abs(days))} "
                "ditë para hapjes së tenderit. Verifikoni datat në njoftimin zyrtar."
            )
        st.caption(
            f"{category_label(r['category'])} · {procedure_label(r['procedure_subtype'])} · OCID: "
            f"{ocid}"
        )

        st.caption(
            "Vlera sipas vendimeve nuk tregon sa u pagua. Shenja «—» tregon se shifra mungon."
        )
        if listed is not None:
            if listed.empty:
                st.info(
                    "Ky tender nuk figuron te «Anomalitë». Edhe një tender pa sinjale mund të ketë parregullsi."
                )
            else:
                render_reasons(listed.iloc[0], signal_manifest, gold, awards)

        with st.expander("Çfarë tregojnë rregullat e analizës fillestare?"):
            st.caption(
                "Në analizën fillestare përdorim rregullat e projektit. "
                "Një tender mund të marrë pikë këtu "
                "edhe nëse nuk ka asnjë flamur të kuq te «Anomalitë»."
            )
            if listed is not None:
                st.markdown(f"{sev['emoji']} **{sev['label']}** · Vlerësimi në analizën fillestare")
            flags = explain_flags(rd)
            if flags:
                for flag in flags:
                    st.markdown(f"**{flag['title']}**  \n{flag['detail']}")
                    st.caption(_flag_kind(flag["code"]))
            else:
                st.info(
                    "Asnjë rregull i analizës fillestare nuk e veçoi këtë tender. "
                    "Kjo nuk përjashton mundësinë e parregullsive."
                )

        st.markdown("#### Kë zgjodhi institucioni sipas vendimeve të publikuara?")
        a = awards[awards["ocid"] == ocid].copy()
        if a.empty:
            st.info("Për këtë tender nuk është regjistruar vendim për dhënien e kontratës.")
        else:
            names = a["supplier_name"].fillna("").astype(str).str.strip()
            legal = a["supplier_legal_name"].fillna("").astype(str).str.strip()
            a["supplier_display"] = names.where(names.ne(""), legal).replace(
                "", "Operator ekonomik i paidentifikuar"
            )
            st.dataframe(
                sq_table(
                    a[
                        [
                            "supplier_display",
                            "award_date",
                            "awarded_value_eur",
                            "supplier_business_id",
                            "award_id",
                        ]
                    ],
                    {"awarded_value_eur": 2},
                ),
                hide_index=True,
                use_container_width=True,
                column_config={
                    "supplier_display": st.column_config.TextColumn("Operatori ekonomik"),
                    "award_date": st.column_config.DateColumn(
                        "Data e vendimit", format="DD.MM.YYYY"
                    ),
                    "awarded_value_eur": st.column_config.NumberColumn("Vlera e vendimit (€)"),
                    "supplier_business_id": st.column_config.TextColumn("Identifikuesi i biznesit"),
                    "award_id": st.column_config.TextColumn("Identifikuesi i vendimit"),
                },
            )
            st.caption(
                "Fituesi mund të jetë një operator ose një grup operatorësh. "
                "Vendimi nuk dëshmon se kontrata është nënshkruar, zbatuar apo paguar."
            )

        with st.expander("Vlerësimi i tenderit dhe krahasimi i vlerave"):
            ratio = r["awarded_value_ratio"]
            st.metric(
                "Vlera sipas vendimeve / vlera e parashikuar",
                f"{fmt_number(ratio * 100, 1)}%" if pd.notna(ratio) else "—",
                help=METRIC_HELP["awarded_value_ratio"],
            )
            st.caption(METRIC_HELP["awarded_value_ratio"])
            c1, c2, c3 = st.columns(3)
            for column, key, label in (
                (c1, "rule_score", "Pikët sipas rregullave"),
                (c2, "iso_score", "Score i Isolation Forest"),
                (c3, "ensemble_score", "Pikët e kombinuara"),
            ):
                column.metric(
                    label,
                    fmt_number(r[key], 2),
                    help="Sa i pazakontë është tenderi krahasuar me të tjerët (0–1)."
                    if key == "iso_score"
                    else None,
                )
            st.caption(METRIC_HELP["ensemble_score"])
            st.write(f"Numri i tenderit në burim · {r['tender_id']}")
            if st.button("Shpjego pikët e këtij tenderi →", use_container_width=True):
                st.session_state["review_ocid"] = str(ocid)
                st.switch_page(Path(__file__).with_name("3_Anomalies.py"))
