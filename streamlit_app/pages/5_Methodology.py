"""Explain the analysis first; keep reproducibility material available on demand."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st
from _bootstrap import cached_gold, page_header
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
page_header(
    "Si funksionon analiza",
    "Burimi i të dhënave, hapat e përpunimit dhe kufizimet e analizës.",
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
    st.caption(
        "Rezultati pozitiv tregon se janë përmbushur kushtet e kontrolluara; "
        "ai nuk vërteton plotësinë e burimit."
    )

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
    "**Burimi:** Publikimi 115 i Komisionit Rregullativ të Prokurimit Publik (KRPP), "
    "i shpërndarë nga Open Contracting Partnership "
    f"([data.open-contracting.org]({SOURCE_URL})) në formatin OCDS (standardi ndërkombëtar "
    f"i të dhënave të hapura të prokurimit). Analiza përfshin {fmt_number(len(_gold))} "
    f"tenderë{_period}. Është kopje e ruajtur, pa përditësim automatik: nuk është "
    "monitorim në kohë reale dhe as regjistër i plotë i prokurimit kombëtar."
)

tab_steps, tab_signals, tab_rules, tab_quality, tab_technical = st.tabs(
    [
        "Hapat dhe kufizimet",
        "Flamujt e kuq dhe sinjalet",
        "Rregullat e analizës fillestare",
        "Cilësia e të dhënave",
        "Dokumentacioni teknik (në anglisht)",
    ]
)

with tab_steps:
    st.subheader("Çfarë bën ky projekt?")
    st.markdown(
        "Projekti i ndihmon përdoruesit të kuptojnë të dhënat e publikuara të prokurimit "
        "dhe të përzgjedhin tenderë për shqyrtim të mëtejshëm. Termat teknikë shpjegohen te "
        "faqja «Fjalori i termave»."
    )
    registration = load_registration_evaluation(
        paths.MODELS / "review_registration_evaluation.json",
        paths.GOLD_TENDERS,
        paths.SILVER_AWARDS,
    )
    if registration:
        st.subheader("Renditja sipas rasteve me ankesë")
        st.write(
            "Pamja «Sipas modelit të ankesave» te «Sinjalet për shqyrtim (në hollësi)» përdor modelin "
            "CatBoost (algoritëm i mësimit makinerik me pemë vendimi) për të renditur "
            "tenderët sipas ngjashmërisë me rastet që kanë ankesë të regjistruar në OSHP "
            "(Organi Shqyrtues i Prokurimit), "
            "pavarësisht rezultatit të ankesës. Veçoritë (ang. features) e modelit përfshijnë vlerën e "
            "parashikuar, procedurën, autoritetin kontraktues, afatin për dorëzimin e ofertave, "
            "ofertuesit dhe historikun e viteve të mëparshme. "
            "Ankesa e vetë tenderit nuk përdoret si veçori."
        )
        if (paths.MODELS / "review_registration_v2" / "manifest.json").is_file():
            st.write(
                "Versioni i tanishëm shton historikun e operatorëve ekonomikë që kanë ofertuar: "
                "pjesëmarrjet, fitimet dhe ankesat e tyre të mëparshme, si dhe tenderë të "
                "ngjashëm të mëhershëm sipas titullit. Çdo histori përdor vetëm ngjarje para "
                "datës së fillimit të tenderit."
            )
            st.write(
                "Ky version u përzgjodh duke u provuar vit pas viti mbi vitet 2022–2024: u zgjodh "
                "versioni që, për të gjetur 80–95% të ankesave, kërkon më pak tenderë për "
                "shqyrtim. Pastaj u provua vetëm një herë në vitin 2025. Mbulimi (ang. recall) "
                "është pjesa e ankesave të regjistruara që gjen lista."
            )
            st.write(
                "Modeli i parë (v1), i ruajtur për krahasim, u përzgjodh ndër 20 konfigurime "
                "me të dhënat e vitit 2024. Pragjet e përzgjedhjes u caktuan gjatë zhvillimit dhe "
                "u provuan pa ndryshim në 2025 dhe në grupin e vogël të vitit 2026."
            )
            operating_points = load_operating_points(
                paths.MODELS / "review_registration_v2_operating_points.json",
                paths.GOLD_TENDERS,
                paths.SILVER_AWARDS,
                paths.MODELS / "review_registration_v2" / "scores.csv",
            )
            if operating_points.get("default_point") == "fewest_errors":
                st.write(
                    "Lista e parazgjedhur përdor pragun me numrin më të vogël të gabimeve në "
                    "vitin 2024: tenderë të përzgjedhur pa ankesë dhe tenderë me ankesë jashtë "
                    "përzgjedhjes. Pragjet me synim mbulimi 80–95% mbeten të zgjedhshme; "
                    "ato gjejnë më shumë ankesa, por përzgjedhin shumë tenderë pa ankesë."
                )
            group_importance = load_group_importance(
                paths.MODELS / "review_registration_v2_explanations",
                paths.MODELS / "review_registration_v2" / "scores.csv",
            )
            if not group_importance.empty:
                st.markdown("**Nga se varet më shumë vlerësimi i modelit të ankesave**")
                st.dataframe(
                    sq_table(
                        pd.DataFrame(
                            {
                                "Grupi i veçorive": group_importance["label_sq"],
                                "Numri i veçorive": group_importance["features"],
                                "Pjesa e ndikimit (%)": 100 * group_importance["share"],
                            }
                        ),
                        {"Pjesa e ndikimit (%)": 1},
                    ),
                    hide_index=True,
                    use_container_width=True,
                )
                st.caption(
                    "Pjesa e ndikimit është kontributi mesatar absolut SHAP i grupit te tenderët "
                    "e vitit 2025, si pjesë e totalit. Tregon nga se varet renditja e modelit, jo "
                    "shkaqet e ankesave. Kontributet për një tender të veçantë shfaqen te "
                    "«Sinjalet për shqyrtim (në hollësi)»."
                )
        st.write(
            "Rezultatet dhe ngarkesa e shqyrtimit paraqiten te «Vlerësimi i modeleve». "
            "Kjo është provë retrospektive; vlerësimi numerik nuk është probabilitet mashtrimi."
        )
        st.caption(
            "Rregullat dhe kombinimi i modeleve të anomalive më poshtë përshkruajnë "
            "analizën fillestare. Ato ruhen për krahasim dhe nuk janë shpjegimi i "
            "vlerësimit të modelit të ankesave. Flamujt e kuq të faqes «Anomalitë» "
            "shpjegohen te skeda «Flamujt e kuq dhe sinjalet»."
        )
    c1, c2, c3 = st.columns(3)
    c1.markdown(
        "**1 · Përgatiten të dhënat**\n\n"
        "Njoftimet e publikuara në formatin OCDS organizohen sipas tenderit, "
        "autoritetit kontraktues dhe vendimit për dhënien e kontratës. "
        "Kontrollohen identifikuesit, datat dhe vlerat që mungojnë."
    )
    c2.markdown(
        "**2 · Kërkohen sinjale**\n\n"
        "Rregullat identifikojnë situata të caktuara, si pjesëmarrja e një ofertuesi të vetëm. "
        "Modelet statistikore (mësimi makinerik i pambikëqyrur) identifikojnë tenderë që dallojnë "
        "nga të tjerët në bashkësinë e analizuar."
    )
    c3.markdown(
        "**3 · Shqyrtohet konteksti**\n\n"
        "Paneli paraqet arsyet e sinjalizimit, shifrat dhe kufizimet e analizës. Një sinjal "
        "nuk është akuzë: për të arritur në një përfundim duhen shqyrtuar dokumentet burimore "
        "dhe rrethanat e procedurës."
    )
    st.subheader("Si duhen kuptuar pikët?")
    st.markdown(
        "**Pikët sipas rregullave** përmbledhin sinjalet me peshat e zgjedhura nga autori. "
        "**Pikët e kombinuara** bashkojnë renditjet e modeleve, rregullat dhe krahasimin "
        "me tenderë të ngjashëm. Vlerat janë nga 0 në 1: një vlerë më e lartë rrit "
        "përparësinë për shqyrtim, por nuk tregon probabilitetin e një shkeljeje."
    )
    st.info(
        "Pikët krahasojnë tenderët brenda bashkësisë së analizuar. Ato mund të ndryshojnë "
        "kur ndryshon kjo bashkësi. Rezultatet nuk janë verifikuar kundrejt një liste "
        "të pavarur të shkeljeve të konfirmuara."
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
        st.markdown(
            "**Pse disa modele dhe jo një?** Kur nuk ka etiketa, nuk dihet cili model është "
            "më i miri. Me ankesat e regjistruara kjo mund të provohet, me AP: precizioni "
            "mesatar (ang. average precision) tregon sa mirë renditja i vendos rastet pozitive "
            "në krye; 1 është renditje e përsosur.\n\n"
            f"- Mesatarja e katër modeleve: AP {fmt_number(macro['mean4'], 3)}; modeli më i mirë "
            f"i vitit paraprak: {fmt_number(macro['best_previous'], 3)}. Mesatarja "
            + ("e kaloi" if beats else "nuk e kaloi")
            + " modelin më të mirë.\n"
            "- Me peshat e sinjaleve të mësuara nga ankesat e viteve të mëparshme: AP "
            f"{fmt_number(macro['weighted_all'], 3)}; formula e publikuar: "
            f"{fmt_number(macro['published_formula'], 3)}.\n\n"
            "Rezultatet e plota janë te «Vlerësimi i modeleve»."
        )
    st.subheader("Çfarë nuk mund të tregojnë këto të dhëna?")
    st.markdown(
        f"- {DATA_LIMITATION_BIDS}\n"
        "- Dallimi ndërmjet vlerës së parashikuar dhe vlerave të shënuara në vendimet "
        "për dhënien e kontratës mund të vijë nga lote ose publikime të paplota; ai nuk mat "
        "vetvetiu kursimin apo tejkalimin e shpenzimeve.\n"
        "- Mungesa e një sinjali nuk vërteton se një procedurë është pa probleme."
    )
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
            f"Faqja «Anomalitë» liston {len(red_keys)} flamuj të kuq: secili mbështetet në një "
            f"rregull të publikuar. Ajo liston edhe {len(stat_keys)} sinjale statistikore, që "
            "nuk mbështeten në rregull të publikuar. Asnjë sinjal nuk është akuzë ose konstatim "
            "ligjor."
        )

        def _signal_block(key: str) -> None:
            text = signal_text(key, manifest)
            count = manifest["counts"][key]["tenders"]
            with st.expander(f"{text['name']} · {count_phrase(count, 'tender', 'tenderë')}"):
                st.markdown(text["what"])
                st.markdown(f"**Burimi:** {sources_markdown(key)}")

        st.subheader("Flamujt e kuq")
        for key in red_keys:
            _signal_block(key)
        st.subheader("Sinjalet statistikore")
        for key in stat_keys:
            _signal_block(key)

with tab_rules:
    st.subheader("Cilat rregulla zbatohen?")
    enabled_count = sum(rule.score_enabled for rule in RULES)
    st.caption(
        f"Zbatohen {len(RULES)} rregulla të analizës fillestare. Vetëm {enabled_count} prej tyre "
        "ndikojnë në pikët sipas rregullave; të tjerat shërbejnë për kontroll të të dhënave "
        "ose ndjekje të ecurisë së procedurës. Asnjë prej tyre nuk përbën konstatim ligjor. "
        "Ato përdoren vetëm te faqja «Sinjalet për shqyrtim (në hollësi)», jo te faqja «Anomalitë»."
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
                "Rregulla": title,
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
        "Mblidhen pikët e rregullave të përmbushura, deri në një vlerë maksimale prej 1. Rregulla për një ofertues "
        "në procedurë të hapur zëvendëson rregullën e përgjithshme për një ofertues, "
        "që i njëjti fakt të mos numërohet dy herë."
    )
    with st.expander("Peshat, pragjet dhe referencat e plota"):
        st.code("rule_score = clip(sum(weight × triggered) / 2, 0, 1)", language="text")
        st.caption(RULE_TABLE_CAPTION)
        st.dataframe(rule_table_sq(rule_descriptions()), hide_index=True, use_container_width=True)

with tab_quality:
    st.subheader("Çfarë rezultatesh kanë dhënë kontrollet e të dhënave?")
    st.caption(
        "Zgjidhni bashkësinë e të dhënave për të parë raportin e kontrollit. Paralajmërimet "
        "tregojnë çështje që kërkojnë vëmendje edhe kur kontrollet kryesore kanë përfunduar me sukses."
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
    chosen_quality_group = st.selectbox("Bashkësia e të dhënave", list(quality_groups))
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
            "Veçoritë e modelit të ankesave (CatBoost) janë të grupuara në tabelën «Nga se "
            "varet vlerësimi i modelit të ankesave» te skeda «Hapat dhe kufizimet». "
            "Përqindjet dhe pikët llogariten kundrejt gjithë bashkësisë së analizuar."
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
