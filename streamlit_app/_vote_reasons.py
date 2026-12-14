"""Explain the four archived votes with read-only local sensitivity results."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from _charts import (
    category_label,
    feature_label,
    fmt_eur_full,
    fmt_number,
    model_label,
    procedure_label,
)

from procurement_review.vote_explanations import BLOCKS, CUTOFF, FAMILIES, MIN_VOTES, load_trials
from thesis import paths

_LABELS = {
    "structure": "Lotet, vendimet dhe fituesit",
    "participation": "Ofertuesit dhe palët e regjistruara",
    "values": "Vlerat dhe renditja sipas vlerës",
    "period": "Afati për dorëzim të ofertave",
    "delay": "Koha deri te vendimi i parë",
    "buyer": "Numri i tenderëve të institucionit",
}
_CHECKS = {
    "structure": "Krahasoni listën e loteve me vendimet për dhënie. A ka lote të anuluara, të përsëritura ose pa vendim?",
    "participation": "Në procesverbalin e hapjes, verifikoni numrin e ofertave. A janë numëruar veçmas anëtarët e të njëjtit grup?",
    "values": "Krahasoni preventivin me vendimin për dhënie. A mbulojnë të njëjtat sasi e lote? Verifikoni çmimin për njësi, TVSH-në dhe shumën totale.",
    "period": "Krahasoni datat në njoftimin fillestar dhe në korrigjime. A u shty ose u shkurtua afati për oferta?",
    "delay": "Krahasoni datën e mbylljes me vendimin e parë. Kontrolloni nëse pati pezullim, ankesë apo rivlerësim.",
    "buyer": "Kontrolloni identifikuesin e institucionit dhe emrat me të cilët ka publikuar tenderë. A mungojnë njoftime në arkiv?",
}


@st.cache_resource(show_spinner=False, max_entries=1)
def _cached_trials(stamp: tuple) -> pd.DataFrame:
    return load_trials(paths.MODELS / "vote_explanations", paths.ML_RELEASE)


def _trials() -> pd.DataFrame:
    folder = paths.MODELS / "vote_explanations"
    try:
        stamp = tuple(
            (str(p), p.stat().st_mtime_ns, p.stat().st_size)
            for p in (paths.ML_RELEASE, folder / "manifest.json", folder / "trials.parquet")
        )
    except OSError:
        return pd.DataFrame()
    return _cached_trials(stamp)


def _name(family):
    return model_label(family).split(" (")[0]


def _outcome(votes: int) -> str:
    if votes == 0:
        return "Asnjë nga 4 modelet nuk e veçoi"
    if votes == 1:
        return "1 nga 4 modelet e veçoi"
    return f"{votes} nga 4 modelet e veçuan"


def _test_order(ranks, trials):
    """Fewest votes first. Break ties by rank decline among original voters only."""
    active = ranks.index[ranks.ge(CUTOFF)]
    return trials.assign(
        votes=trials[list(FAMILIES)].ge(CUTOFF).sum(axis=1),
        drop=(ranks[active] - trials[active]).mean(axis=1),
    ).sort_values(["votes", "drop"], ascending=[True, False], kind="stable")


def _summary(row, block):
    def n(col, decimals=0):
        return "mungon" if pd.isna(row[col]) else fmt_number(row[col], decimals)

    if block == "structure":
        return (
            f"{n('num_lots')} {'lot' if row.num_lots == 1 else 'lote'} · "
            f"{n('n_awards')} {'vendim' if row.n_awards == 1 else 'vendime'} · "
            f"{n('n_supplier_identities')} fitues"
        )
    if block == "participation":
        count = (
            "Mungon numri i ofertuesve"
            if pd.isna(row.num_bidders)
            else f"{n('num_bidders')} ofertues"
        )
        if pd.notna(row.num_bidders) and row.num_bidders == row.num_parties:
            return count
        parties = "palë e regjistruar" if row.num_parties == 1 else "palë të regjistruara"
        return f"{count} · {n('num_parties')} {parties}"
    if block == "values":
        estimate = fmt_eur_full(row.estimated_value_eur)
        price = fmt_eur_full(row.total_awarded_eur) if row.was_awarded else "pa vendim"
        return f"Parashikimi {estimate} · Vendimet {price}"
    if block == "buyer":
        return f"{n('entity_tender_count')} tenderë në arkiv"
    field = "days_tender_open" if block == "period" else "days_to_first_award"
    if pd.isna(row[field]):
        return "Mungon data për llogaritje"
    return f"{n(field, 2)} ditë"


def _next_check(block, row):
    if block == "structure" and row.num_lots > 1 and row.n_supplier_identities == 1:
        return (
            "Lexoni kushtet për pjesëmarrje. A lejohej oferta për një lot të vetëm? "
            "Krahasoni ofertuesit në procesverbalin e hapjes me fituesin në secilin vendim."
        )
    if block == "participation" and pd.isna(row.num_bidders):
        return "Në arkiv mungon numri i ofertuesve. Gjeni numrin në procesverbalin e hapjes para se të vlerësoni konkurrencën."
    if block == "period" and row.end_before_start:
        return "Afati del para fillimit. Kontrolloni në njoftimin origjinal nëse datat janë regjistruar gabim."
    return _CHECKS[block]


def _uniform_lots(row, awards):
    """Additional observable facts, kept distinct from the inputs to the vote."""
    if row.num_lots < 2 or row.n_supplier_identities != 1 or row.n_awards != row.num_lots:
        return None
    rows = awards.loc[awards.ocid.eq(row.ocid)]
    if (
        len(rows) == row.num_lots
        and rows.award_lot_match_status.eq("exact_unique").all()
        and rows.award_lot_title.nunique() == len(rows)
        and rows.awarded_value_eur.notna().all()
        and rows.awarded_value_eur.nunique() == 1
        and rows.supplier_business_id.notna().all()
        and rows.supplier_business_id.nunique() == 1
    ):
        return (
            f"I njëjti operator figuron në të {len(rows)} vendimet, "
            f"me nga **{fmt_eur_full(rows.awarded_value_eur.iloc[0])} për lot**."
        )
    return None


def _fields(row, ref, block):
    """Show all actual differences, including derived measures within a block."""

    def display(r, k):
        if pd.isna(r[k]):
            return "mungon"
        if k in {"log_estimated_eur", "log_awarded_eur"}:
            return fmt_eur_full(
                r.estimated_value_eur if k == "log_estimated_eur" else r.total_awarded_eur
            )
        if k.startswith("value_rank") or k in ("awarded_value_ratio", "winner_top_share"):
            return fmt_number(r[k] * 100, 2) + "%"
        if k.startswith("days_"):
            return fmt_number(r[k], 2)
        return fmt_number(r[k])

    lines = []
    for k in BLOCKS[block]:
        a, b = display(row, k), display(ref, k)
        if a != b:
            label = feature_label(k).replace(" (logaritëm)", "")
            lines.append(f"{label} · {a} → {b}")
    return lines


def render_vote_reason(ocid: str, gold: pd.DataFrame, awards: pd.DataFrame) -> None:
    """Called with the complete validated release, never just the filtered list."""
    found = gold.loc[gold.ocid.eq(ocid)]
    if len(found) != 1:
        return
    row = found.iloc[0]
    ranks = pd.Series({key: row[f"ensemble_rank_{key}"] for key in FAMILIES})
    voters = ranks.index[ranks.ge(CUTOFF)]
    if len(voters) < MIN_VOTES or len(voters) != row.model_agreement_count:
        return
    names = ", ".join(_name(key) for key in voters)
    trials = _trials()
    if ocid not in trials.index:
        st.write(f"**Modelet që e veçuan** · {names}")
        st.caption(
            "Krahasimi për këtë version mungon. Nuk mund të veçojmë një arsye vetëm nga votat."
        )
        return
    ordered = _test_order(ranks, trials.loc[[ocid]])
    best = ordered.iloc[0]
    block = best.block
    matched = gold.loc[gold.ocid.eq(best.reference_ocid)]
    if len(matched) != 1:
        st.caption("Të dhënat për krahasim nuk përputhen me arkivin.")
        return
    ref = matched.iloc[0]
    summary, replacement = _summary(row, block), _summary(ref, block)
    diff = _fields(row, ref, block)
    if summary == replacement and diff:
        summary, other_value = diff[0].split(" → ")
        replacement = summary.split(" · ")[0] + " · " + other_value
    with st.container(key="vote_summary"):
        st.markdown(f"**Çfarë testuam** · {_LABELS[block]}")
        fact = _uniform_lots(row, awards)
        st.markdown(
            f"**Tenderi real** · {summary} → **{_outcome(len(voters))} si të pazakontë.**"
            + (f"  \n{fact}" if fact else "")
        )
        st.markdown(
            f"**Vetëm për testim** · {replacement} → **{_outcome(int(best.votes))} si të pazakontë.**"
        )
        st.caption(
            "Për testin morëm të dhënat e këtij grupi nga një tender i ngjashëm. Pjesa tjetër mbeti njësoj."
        )
        if best.votes >= len(voters):
            st.write("Në asnjërin test nuk u ul numri i votave.")
        elif best.votes >= MIN_VOTES:
            st.caption(
                "Edhe pas ndryshimit, së paku tri modele e veçuan tenderin në secilin prej gjashtë testeve."
            )
        if best.votes >= MIN_VOTES:
            st.caption("Nuk mund ta lidhim rezultatin me një grup të vetëm të dhënash.")
        st.markdown(f"**Çfarë të kontrolloni** · {_next_check(block, row)}")
    with st.expander("Si ndryshoi vota e secilit model?"):
        st.markdown(f"**Modelet që e veçuan** · {names}")
        st.write(
            "Secili model jep një votë kur tenderi është në 5% më të pazakontët të arkivit. Duhen së paku tri vota."
        )

        def cell(value):
            return ("Po" if value >= CUTOFF else "Jo") + " · " + fmt_number(value * 100, 3)

        st.markdown(
            "| Modeli | Vota dhe percentili | Pas ndryshimit |\n|---|---|---|\n"
            + "\n".join(f"| {_name(k)} | {cell(ranks[k])} | {cell(best[k])} |" for k in FAMILIES)
        )
        st.caption(
            "Percentili tregon vendin në renditje. Vota llogaritet para rrumbullakimit, nga percentili 95 e lart."
        )
        group = [category_label(row.category), "me vendim" if row.was_awarded else "pa vendim"]
        if best.scope in ("procedure", "year"):
            group.append(procedure_label(row.procedure_subtype))
        if best.scope == "year":
            group.append(str(int(row.year)))
        st.write(
            f"**Grupi i krahasimit** · {fmt_number(best['size'])} tenderë, përfshirë këtë tender. "
            + " · ".join(group)
        )
        st.write(
            "Për secilin grup të dhënash zgjodhëm një tender tjetër pranë mesit të grupit të krahasimit. "
            "Zëvendësuam bashkë fushat e lidhura dhe i provuam sërish modelet, pa i ritrajnuar. "
            "Kopja shërben vetëm për testim. Disa kombinime mund të mos ndodhin në praktikë."
        )
        if diff:
            st.markdown(
                "**Ndryshimet për krahasimin e mësipërm**\n\n" + "\n".join("- " + d for d in diff)
            )
        st.caption(f"Tenderi i përdorur për këto vlera · {best.reference_ocid}")
        st.markdown(
            "**Sa vota mbeten kur ndryshojmë secilin grup veçmas?**\n\n"
            + "\n".join(
                f"- {_LABELS[t.block]} · **{int(t.votes)} nga 4**" for t in ordered.itertuples()
            )
        )
        st.caption(
            "Tregojmë së pari rastin me më pak vota. Kur ka barazim, zgjedhim grupin që e uli më shumë renditjen mesatare te modelet që votuan. Disa fusha mund të veprojnë së bashku."
        )
