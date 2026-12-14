"""Explain the analysis first; keep reproducibility material available on demand."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st
from _bootstrap import app_link, cached_gold, page_header
from _charts import (
    RULE_TABLE_CAPTION,
    count_phrase,
    feature_label,
    fmt_columns,
    fmt_datetime,
    fmt_number,
    rule_table_sq,
    sq_table,
)
from _narrative import DATA_LIMITATION_BIDS, FLAG_NARRATIVE
from _signals import available, is_red_flag, overview, signal_text, sources_markdown
from _tour import start_tour
from pyarrow.parquet import ParquetFile

from procurement_review.anomaly_signals import load_weighted_anomalies
from procurement_review.evaluation import load_registration_evaluation
from procurement_review.operating_points import load_operating_points
from procurement_review.registration_explain import load_group_importance
from thesis import paths
from thesis.anomaly import rule_descriptions
from thesis.anomaly.rules import RULE_SCORE_NORMALISER, RULES
from thesis.domain.features import CONTEXT_FEATURES, ML_FEATURES
from thesis.jsonutil import loads_json

st.set_page_config(
    page_title="Si funksionon analiza · Prokurimi në Kosovë", page_icon="📖", layout="wide"
)
rehearsal = start_tour("Methodology")
page_header(
    "Si funksionon analiza",
    "Si zgjedhim tenderët për shqyrtim dhe si e kontrollojmë sa mirë funksionon modeli i ankesave?",
)

DOCS = paths.DOCS
ENGLISH_DOCUMENT_NOTE = "Ky dokument teknik është në anglisht."
SOURCE_URL = "https://data.open-contracting.org/en/publication/115"


def _render_document(filename: str, *, english: bool = False) -> None:
    document = DOCS / filename
    if document.exists():
        if english:
            st.caption(ENGLISH_DOCUMENT_NOTE)
        st.markdown(document.read_text())
    else:
        st.info("Dokumenti shpjegues nuk gjendet në këtë instalim të aplikacionit.")


def _render_dq_artifact(report_path: Path, parquet_path: Path) -> None:
    """Show freshness alongside the canonical DQ report, including unknown states."""
    if not report_path.exists():
        st.info("Raporti i kontrollit nuk është gjeneruar ende.")
        with st.expander("Udhëzime për mirëmbajtjen"):
            st.code("thesis dq run", language="bash")
        return

    metadata_path = report_path.with_suffix(".json")
    metadata = loads_json(metadata_path.read_text()) if metadata_path.exists() else {}
    run_at = metadata.get("timestamp")
    row_count = ParquetFile(parquet_path).metadata.num_rows if parquet_path.exists() else None
    passed = metadata.get("passed")
    result = "Kaloi" if passed is True else "Nuk kaloi" if passed is False else "Pa rezultat"
    c1, c2, c3 = st.columns(3)
    c1.metric("Rreshta të të dhënave", fmt_number(row_count))
    c2.metric("Kontrolli i cilësisë", result)
    c3.metric("Paralajmërime", str(metadata.get("warning_count", "—")))
    st.caption("Edhe nëse të gjitha kontrollet kalojnë, në burim mund të mungojnë të dhëna.")

    with st.expander("Raporti i plotë dhe koha e kontrollit (në anglisht)"):
        st.caption(f"Data e kontrollit: {fmt_datetime(run_at)}")
        st.caption(f"Skedari: {report_path.relative_to(paths.ROOT)}")
        st.caption(ENGLISH_DOCUMENT_NOTE)
        st.markdown(report_path.read_text())


_gold = cached_gold()
_published = pd.to_datetime(_gold["release_date"], errors="coerce").dropna()
_period = (
    f" të publikuar nga {_published.min():%m.%Y} deri në {_published.max():%m.%Y}"
    if not _published.empty
    else ""
)
st.markdown(
    f"Analizuam **{fmt_number(len(_gold))} tenderë**{_period}. "
    "Përdorëm një kopje të arkivit të Komisionit Rregullativ të Prokurimit Publik (KRPP). "
    "Të dhënat nuk përditësohen automatikisht."
)
st.caption(
    f"[Publikimi 115 i KRPP-së]({SOURCE_URL}) · Open Contracting Partnership · "
    "Formati OCDS (Open Contracting Data Standard). Arkivi mund të mos përfshijë çdo tender në Kosovë."
)

# The diagrams and examples describe this study's frozen data.
diagrams = {
    "Arkitektura": (
        "arkitektura.svg",
        "Numri i prokurimit lidh tenderin me ankesat e tij. Edhe kur ka disa ankesa, e numërojmë si një tender me ankesë.",
    ),
    "Sinjalet": (
        "sinjalet.svg",
        "Një tender mund të shfaqet në listë edhe kur nuk ka asnjë flamur të kuq. Mjafton që ta veçojë njëra nga dy analizat statistikore.",
    ),
    "Testimi në kohë": (
        "testimi.svg",
        "Lexoni secilin rresht nga e majta në të djathtë. Vitet me ngjyrë të çelët shërbyen për trajnim. Vitin me ngjyrë të gjelbër e përdorëm për testim.",
    ),
    "Krahasimi për 2025": (
        "krahasimi.svg",
        "Këtu krahasojmë katër mënyra renditjeje me lista të së njëjtës madhësi. Te «Vlerësimi i modeleve» ndryshojmë madhësinë e listës për të njëjtin model.",
    ),
}
with st.expander("Diagramet e sistemit dhe rezultatet e studimit", expanded=rehearsal):
    for tab, (filename, takeaway) in zip(st.tabs(list(diagrams)), diagrams.values()):
        with tab:
            diagram = DOCS / "diagrams" / filename
            if diagram.is_file():
                st.image(str(diagram), use_container_width=True)
                st.caption(takeaway)
            else:
                st.info("Ky diagram mungon në këtë instalim të panelit.")

if rehearsal:
    from _tour_examples import render_examples

    render_examples()

tab_steps, tab_signals, tab_rules, tab_quality, tab_technical = st.tabs(
    [
        "Hapat dhe kufizimet",
        "Sinjalet te Anomalitë",
        "Rregullat fillestare",
        "Cilësia e të dhënave",
        "Dokumentacioni teknik",
    ]
)

with tab_steps:
    st.subheader("Si hyn një tender te «Anomalitë»?")
    st.markdown(
        "Mjafton një prej këtyre arsyeve.\n\n"
        "- **Plotëson kushtet e një rregulli.** Për shembull, në një procedurë të hapur ka vetëm një ofertues dhe çmimi i tij është brenda 2% të vlerës së parashikuar. Këtë e quajmë flamur të kuq.\n"
        "- **Dallon nga tenderët e tjerë.** Disa modele e rendisin mes rasteve më të pazakonta, për shembull për shkak të vlerës shumë të lartë.\n"
        "- **U ngjan tenderëve me ankesë.** Modeli i ankesave i jep pikë të mjaftueshme për të hyrë në listë."
    )
    st.subheader("Si e dimë sa mirë punon modeli i ankesave?")
    st.write(
        "Krahasojmë listën që zgjodhi modeli me regjistrin e Organit Shqyrtues të Prokurimit (OSHP). "
        "Numërojmë tenderët me të paktën një ankesë të regjistruar, pavarësisht si përfundoi ankesa."
    )
    registration = load_registration_evaluation(
        paths.MODELS / "review_registration_evaluation.json",
        paths.GOLD_TENDERS,
        paths.SILVER_AWARDS,
    )
    if registration:
        has_v2 = (paths.MODELS / "review_registration_v2" / "manifest.json").is_file()
        if has_v2:
            operating_points = load_operating_points(
                paths.MODELS / "review_registration_v2_operating_points.json",
                paths.GOLD_TENDERS,
                paths.SILVER_AWARDS,
                paths.MODELS / "review_registration_v2" / "scores.csv",
            )
            if operating_points.get("default_point") == "fewest_errors":
                best = operating_points["cohorts"]["2025"]["points"]["fewest_errors"]
                cutoff = next(
                    p["cutoff"] for p in operating_points["points"] if p["key"] == "fewest_errors"
                )
                st.info(
                    "**Shembull nga viti 2025**  \n"
                    f"Nga {fmt_number(best['registered_review_tenders'])} tenderë me ankesë, "
                    f"modeli gjeti **{fmt_number(best['true_positive'])}** me listën fillestare. "
                    f"Për t’i gjetur duhej të shqyrtonim **{fmt_number(best['flagged_tenders'])} dosje**."
                )
                st.write(
                    "Modeli i jep çdo tenderi pikë (**score**) nga 0 në 1. Për të hyrë në listën "
                    f"fillestare duhen rreth {fmt_number(cutoff, 2)} pikë. Ky është pragu (**threshold**). "
                    "Kur e ulim pragun, gjejmë më shumë tenderë me ankesë dhe kemi më shumë dosje për të kontrolluar."
                )
                app_link(
                    "pages/6_Validation.py", "Krahasoni listën fillestare me listën e zgjeruar →"
                )

        with st.expander("Çfarë të dhënash përdor modeli?"):
            st.write(
                "Modeli quhet CatBoost. Ai përdor vlerën e parashikuar, procedurën, institucionin, "
                "afatin dhe të dhënat për ofertuesit. Ankesa e vetë tenderit nuk hyn në llogaritjen e pikëve."
            )
            if has_v2:
                st.write(
                    "Në versionin e dytë shtuam pjesëmarrjet, fitoret dhe ankesat e mëparshme të ofertuesve. "
                    "Kërkuam edhe tenderë me tituj të ngjashëm. Historiku përfshin vetëm ngjarje para fillimit të tenderit."
                )
                group_importance = load_group_importance(
                    paths.MODELS / "review_registration_v2_explanations",
                    paths.MODELS / "review_registration_v2" / "scores.csv",
                )
                if not group_importance.empty:
                    st.markdown("**Cilat të dhëna ndikuan më shumë te pikët në vitin 2025?**")
                    st.dataframe(
                        sq_table(
                            pd.DataFrame(
                                {
                                    "Grupi i të dhënave": group_importance["label_sq"],
                                    "Numri i treguesve": group_importance["features"],
                                    "Pjesa e ndikimit (%)": 100 * group_importance["share"],
                                }
                            ),
                            {"Pjesa e ndikimit (%)": 1},
                        ),
                        hide_index=True,
                        use_container_width=True,
                    )
                    st.caption(
                        "Me SHAP matim sa ndryshon secili tregues pikët e modelit. Për këtë tabelë "
                        "llogarisim mesataren e madhësisë së ndikimit, pavarësisht drejtimit. "
                        "Tabela nuk shpjegon pse një kompani paraqiti ankesë."
                    )
        with st.expander("Si e zgjodhëm modelin dhe pragun?"):
            st.write(
                "Për versionin e parë krahasuam 20 konfigurime me të dhënat e vitit 2024. "
                "Për versionin e dytë i testuam modelet vit pas viti nga 2022 deri më 2024. "
                "Në secilin test modeli mësoi vetëm nga vitet e mëparshme."
            )
            st.write(
                "Kërkuam modelin që gjente 80 deri në 95 nga çdo 100 tenderë me ankesë me sa më pak dosje për shqyrtim. "
                "Kjo përqindje quhet **recall**. Më pas e trajnuam me të dhënat deri në fund të vitit 2024 dhe e testuam në 2025."
            )
            st.write(
                "Për listën fillestare zgjodhëm pragun që dha më pak gabime në 2024. "
                "Si gabime numërojmë tenderët pa ankesë që hynë në listë dhe tenderët me ankesë që mbetën jashtë saj."
            )
            st.caption(
                "Viti 2025 mbeti jashtë trajnimit. Disa rezultate të tij i kishim parë gjatë zhvillimit, "
                "para se të shtonim pragun e listës fillestare. Për një test krejt të pavarur duhen të dhëna të reja."
            )
    _, _, signal_study = load_weighted_anomalies(
        paths.MODELS / "anomaly_signals",
        paths.DATA
        / "external"
        / "review_evaluation"
        / "anomaly_signals"
        / "results"
        / "results.json",
        paths.GOLD_TENDERS,
        paths.SILVER_AWARDS,
    )
    if signal_study:
        macro = signal_study["macro_average_precision_2022_2024"]
        beats = signal_study["decision"]["D1_ensemble_beats_single_detector"]
        with st.expander("Si krahasohen modelet për tenderët e pazakontë?"):
            st.write(
                "Për vitet 2022–2024 matëm sa lart i vendoste secila metodë tenderët me ankesë. "
                "Përdorëm **average precision (AP)**. Sa më afër 1 të jetë AP, aq më mirë i rendit metoda këta tenderë."
            )
            st.markdown(
                f"- Mesatarja e katër modeleve arriti AP **{fmt_number(macro['mean4'], 3)}**.\n"
                f"- Modeli që doli më mirë një vit më parë arriti AP **{fmt_number(macro['best_previous'], 3)}**.\n"
                f"- Kur i caktuam peshat e sinjaleve sipas ankesave të kaluara, AP ishte **{fmt_number(macro['weighted_all'], 3)}**.\n"
                f"- Formula fillestare arriti AP **{fmt_number(macro['published_formula'], 3)}**."
            )
            st.caption(
                "Mesatarja e katër modeleve "
                + ("e kaloi" if beats else "nuk e kaloi")
                + " modelin më të mirë të vitit të kaluar."
            )
    st.subheader("Çfarë nuk tregon rezultati?")
    st.write(
        "Pikët ndihmojnë të vendosni cilën dosje ta hapni të parën. Një vlerësim prej 0,67 "
        "nuk do të thotë se ka 67% mundësi për shkelje. Edhe kur tenderi nuk del në listë, ai mund të ketë probleme."
    )
    with st.expander("Çfarë mungon në të dhënat për ofertat dhe pagesat?"):
        st.write(DATA_LIMITATION_BIDS)
    with st.expander("Parimet e përdorimit të përgjegjshëm"):
        _render_document("responsible_use.md")

with tab_signals:
    manifest, flagged = overview()
    if flagged.empty or not manifest:
        st.info("Përmbledhja e flamujve të kuq nuk është e disponueshme për këto të dhëna.")
    else:
        keys = available(manifest)
        red_keys = [key for key in keys if is_red_flag(key)]
        stat_keys = [key for key in keys if not is_red_flag(key)]
        st.markdown(
            f"Te «Anomalitë» ka {len(red_keys)} flamuj të kuq që bazohen në rregulla të publikuara "
            f"dhe {len(stat_keys)} sinjale nga modelet. Hapni një sinjal për të parë si e llogarisim."
        )

        def _signal_block(key: str) -> None:
            text = signal_text(key, manifest)
            count = manifest["counts"][key]["tenders"]
            with st.expander(f"{text['name']} · {count_phrase(count, 'tender', 'tenderë')}"):
                st.markdown(text["what"])
                st.write(text["why"])
                if text.get("method"):
                    st.write(text["method"])
                st.markdown(f"**Çfarë të kontrolloni.** {text['check']}")
                st.caption(text["limit"])
                st.markdown(sources_markdown(key))

        st.subheader("Flamujt e kuq")
        for key in red_keys:
            _signal_block(key)
        st.subheader("Sinjalet statistikore")
        for key in stat_keys:
            _signal_block(key)

with tab_rules:
    st.subheader("Si i llogaritëm pikët në analizën fillestare?")
    enabled_count = sum(rule.score_enabled for rule in RULES)
    st.write(
        f"Në analizën fillestare kontrolluam {len(RULES)} rregulla. Vetëm {enabled_count} prej tyre japin pikë. "
        "Të tjerat ndihmojnë për të gjetur gabime në të dhëna ose për të ndjekur procedurën."
    )
    st.caption(
        "Këto pikë i gjeni te «Sinjalet për shqyrtim (në hollësi)». "
        "Te «Anomalitë» përdorim flamujt e kuq që shpjegohen në skedën «Sinjalet te Anomalitë»."
    )
    signal_types = {
        "review": "Shqyrtim i tenderit",
        "data_quality": "Cilësia e të dhënave",
        "operational": "Ndjekja e procedurës",
    }
    rows = []
    for rule in RULES:
        title, explanation, _ = FLAG_NARRATIVE.get(rule.code, (rule.code, rule.description, 1))
        rows.append(
            {
                "Rregulli": title,
                "Lloji": signal_types.get(rule.signal_type, rule.signal_type),
                "Pikët që shton": rule.weight / RULE_SCORE_NORMALISER if rule.score_enabled else 0,
                "Shpjegimi": explanation,
            }
        )
    st.dataframe(
        fmt_columns(pd.DataFrame(rows), {"Pikët që shton": 3}),
        hide_index=True,
        use_container_width=True,
        column_config={
            "Shpjegimi": st.column_config.TextColumn(width="large"),
        },
    )
    st.caption(
        "Pikët mblidhen deri në 1. Nëse ka vetëm një ofertues në procedurë të hapur, këtë fakt e numërojmë vetëm një herë. "
        "Pikët e kombinuara përfshijnë edhe renditjen e modeleve dhe krahasimin me tenderë të ngjashëm. "
        "Këto pikë mund të ndryshojnë kur ndryshon grupi i tenderëve."
    )
    with st.expander("Peshat, pragjet dhe referencat e plota"):
        st.code("rule_score = clip(sum(weight × triggered) / 2, 0, 1)", language="text")
        st.caption(RULE_TABLE_CAPTION)
        st.dataframe(rule_table_sq(rule_descriptions()), hide_index=True, use_container_width=True)

with tab_quality:
    st.subheader("A i kaluan të dhënat kontrollet?")
    st.caption(
        "Zgjidhni një tabelë për të parë rezultatet. Lexoni edhe paralajmërimet kur kontrolli ka kaluar."
    )
    quality_groups = {
        "Të dhënat e përpunuara të tenderëve": (
            paths.DQ / "silver_tenders.dq.md",
            paths.SILVER_TENDERS,
        ),
        "Vendimet për dhënien e kontratës": (paths.DQ / "silver_awards.dq.md", paths.SILVER_AWARDS),
        "Treguesit e llogaritur": (paths.DQ / "gold_tender_features.dq.md", paths.GOLD_FEATURES),
        "Tenderët me rezultatet e analizës": (
            paths.DQ / "gold_tender_summary.dq.md",
            paths.GOLD_TENDERS,
        ),
    }
    chosen_quality_group = st.selectbox("Tabela", list(quality_groups))
    _render_dq_artifact(*quality_groups[chosen_quality_group])

with tab_technical:
    st.caption(
        "Dokumente për riprodhimin e analizës dhe vlerësimin akademik të projektit. "
        "Të gjitha janë në anglisht."
    )
    for label, filename in (
        ("Arkitektura e sistemit (në anglisht)", "architecture.md"),
        ("Udhëzuesi i ekzekutimit dhe mirëmbajtjes (në anglisht)", "operations.md"),
        ("Metodologjia e plotë (në anglisht)", "methodology.md"),
    ):
        with st.expander(label):
            _render_document(filename, english=True)
    with st.expander(
        "Veçoritë e modeleve të pambikëqyrura dhe të krahasimit me tenderë të ngjashëm"
    ):
        c1, c2 = st.columns(2)
        c1.markdown(f"**Veçori numerike ({len(ML_FEATURES)})**")
        c1.markdown("\n".join(f"- {feature_label(name)}" for name in ML_FEATURES))
        c2.markdown(f"**Veçori për krahasim me tenderë të ngjashëm ({len(CONTEXT_FEATURES)})**")
        c2.markdown("\n".join(f"- {feature_label(name)}" for name in CONTEXT_FEATURES))
        st.caption(
            "Për modelin e ankesave, hapni skedën «Hapat dhe kufizimet» dhe pastaj «Çfarë të dhënash përdor modeli?»."
        )
    with st.expander("Vendimet për projektimin e sistemit (në anglisht)"):
        adrs = sorted((DOCS / "adr").glob("*.md"))
        if not adrs:
            st.info("Nuk ka dokumente të vendimeve teknike në këtë instalim.")
        else:
            st.caption(ENGLISH_DOCUMENT_NOTE)
        for document in adrs:
            st.markdown(document.read_text())
            st.divider()
