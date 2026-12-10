"""Plain Albanian glossary for first-time users of the procurement dashboard."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st
from _bootstrap import SOURCE_TZ, app_link, cached_dashboard_bundle, page_header
from _charts import fmt_number, model_label
from _narrative import DATA_LIMITATION_BIDS, FLAG_NARRATIVE, METRIC_HELP, contract_severity
from _signals import available, is_red_flag, overview, signal_text, sources_markdown

from procurement_review.operating_points import load_operating_points
from procurement_review.red_flags import SOURCES
from thesis import paths

st.set_page_config(
    page_title="Fjalori i termave · Prokurimi në Kosovë", page_icon="📚", layout="wide"
)
page_header(
    "Fjalori i termave",
    "Termat e prokurimit, sinjalet dhe matjet e modeleve që përdoren në panel, me burimet nga "
    "legjislacioni dhe universitetet e Kosovës.",
)

dashboard = cached_dashboard_bundle(include_model_metadata=True)
gold = dashboard["gold"]
feature_metadata = dashboard.get("feature_metadata") or {}
ensemble_definition = feature_metadata.get("ensemble_explanation") or {}
families = ensemble_definition.get("detector_families") or []
minimum_agreement = ensemble_definition.get("minimum_models_agreeing")
flag_quantile = ensemble_definition.get("flag_quantile")
manifest, flagged = overview()
# Show the covered period in the source's published +01:00 offset, as on the other pages.
release_dates = (
    pd.to_datetime(
        gold.get("release_date", pd.Series(dtype="datetime64[ns]")), errors="coerce", utc=True
    )
    .dt.tz_convert(SOURCE_TZ)
    .dropna()
)
SCORES = paths.MODELS / "review_registration_v2" / "scores.csv"
CUTOFFS = paths.MODELS / "review_registration_v2_operating_points.json"


@st.cache_data(show_spinner=False)
def _measured_2025(stamp: str) -> dict:
    """The four counts of the complaint model at its default cut-off, measured on 2025."""
    points = load_operating_points(CUTOFFS, paths.GOLD_TENDERS, paths.SILVER_AWARDS, SCORES)
    if not points:
        return {}
    return points["cohorts"]["2025"]["points"][points["default_point"]]


def _percent(share: float, digits: int = 1) -> str:
    return f"{fmt_number(100 * share, digits)}%"


st.markdown(
    "**Filloni me faqen Anomalitë:** zgjidhni llojin e sinjalit, zgjidhni një tender dhe lexoni "
    "pse u shënua. Faqja **Kërko tenderë** shërben për një rast të caktuar, kurse "
    "**Përmbledhja** për pamjen e përgjithshme. Kjo faqe i shpjegon termat që hasen gjatë "
    "analizës."
)
if not release_dates.empty:
    populated_months = release_dates.dt.strftime("%Y-%m").nunique()
    start_date, end_date = release_dates.min(), release_dates.max()
    calendar_months = (end_date.year - start_date.year) * 12 + end_date.month - start_date.month + 1
    st.caption(
        f"Bashkësia e analizuar: {fmt_number(len(gold))} tenderë · "
        f"{start_date:%m.%Y}–{end_date:%m.%Y} · të dhëna për {populated_months} nga "
        f"{calendar_months} muajt e kësaj periudhe. Është një version i ruajtur i të dhënave, jo "
        "monitorim në kohë reale."
    )
else:
    st.info("Nuk ka data publikimi për të përcaktuar periudhën e mbuluar.")

PROCUREMENT_TERMS = {
    "Autoriteti kontraktues": "Institucioni publik që e zhvillon prokurimin, p.sh. një ministri, "
    "komunë ose ndërmarrje publike. Në të dhënat teknike fusha quhet «procuring entity» ose "
    "«buyer».",
    "Operatori ekonomik": "Term i përgjithshëm i ligjit për furnizuesin, ofruesin e shërbimeve "
    "dhe kontraktuesin e punëve (Ligji për Prokurimin Publik, neni 4, pika 1.19). Në panel "
    "përdoret për çdo subjekt që dorëzon ofertë ose fiton kontratë.",
    "Furnizuesi": "Në ligj, operatori ekonomik që furnizon mallra (neni 4, pika 1.59). Paneli e "
    "përdor termin më të gjerë «operator ekonomik»; në skedarët teknikë fusha quhet «supplier».",
    "Ofertuesi (tenderuesi)": "Operatori ekonomik që ka dorëzuar ofertë; ligji e quan "
    "«tenderues» (neni 4, pika 1.66). Paneli i numëron ofertuesit e regjistruar në burimin e të "
    "dhënave.",
    "Fituesi": "Operatori ekonomik i shënuar në vendimin për dhënien e kontratës. Mungesa e "
    "identifikuesve ose emrat e shkruar ndryshe mund të ndikojnë në numërim.",
    "Tenderi": "Në këtë panel, si në përdorimin e përditshëm, një aktivitet prokurimi i "
    "identifikuar në të dhëna; mund të ketë disa lote dhe disa vendime për dhënien e kontratës. "
    "Në ligj fjala ka kuptim më të ngushtë: «tender» është dokumenti (oferta) që operatori "
    "ekonomik ia dorëzon autoritetit kontraktues (neni 4, pika 1.65), kurse e gjithë procedura "
    "quhet «aktivitet i prokurimit» (pika 1.42).",
    "Oferta": "Çmimi dhe kushtet që një operator ekonomik i ofron për një tender. Në ligj "
    "quhet «tender».",
    "Loti": "Pjesë e veçantë e një tenderi, p.sh. furnizimi i një lloji pajisjeje. Lotet mund "
    "të kenë fitues të ndryshëm.",
    "Dosja e tenderit": "Dokumentet me të cilat autoriteti kontraktues i përcakton kërkesat, "
    "specifikimet dhe kriteret e tenderit (neni 27 i ligjit).",
    "Njoftimi i kontratës": "Njoftimi me të cilin autoriteti kontraktues e shpall publikisht "
    "tenderin. Nga dita e tij fillon afati për dorëzimin e ofertave.",
    "Afati për dorëzimin e ofertave": "Koha nga njoftimi deri në afatin e fundit për oferta. Për "
    "procedurën e hapur ligji kërkon të paktën 20 ditë (40 për kontratat me vlerë të madhe); me "
    "arsyetim urgjence afati shkurtohet deri në 10 (15) ditë. Për kuotimin e çmimeve kërkohen "
    "të paktën 5 ditë (nenet 36, 44 dhe 46).",
    "Vlera e parashikuar": "Vlera që autoriteti kontraktues e ka parashikuar për kontratën para "
    "tenderit. Nuk tregon shumën e paguar.",
    "Vendimi për dhënien e kontratës": "Rezultati i regjistruar i përzgjedhjes së operatorit "
    "ekonomik; në formatin OCDS quhet «award». Nuk provon se kontrata është nënshkruar apo "
    "zbatuar, ose se janë kryer pagesa.",
    "Vlera sipas vendimit": "Vlera e shënuar në vendimin për dhënien e kontratës. Mund të "
    "përfshijë disa lote; nuk tregon sa është paguar.",
    "Klasat e vlerës së kontratës": "Sipas nenit 19 të ligjit: vlerë e madhe (nga 125\u00a0000\u00a0€ për "
    "furnizime dhe shërbime, nga 500\u00a0000\u00a0€ për punë), vlerë e mesme (nga 10\u00a0000\u00a0€), vlerë e "
    "vogël (nga 1\u00a0000\u00a0€) dhe vlerë minimale (nën 1\u00a0000\u00a0€). Klasa e përcakton procedurën dhe "
    "afatet.",
    "Procedura e hapur": "Procedurë në të cilën çdo operator ekonomik i interesuar mund të "
    "dorëzojë ofertë (neni 33 i ligjit).",
    "Procedura e kufizuar dhe procedura konkurruese me negociata": "Procedura në të cilat "
    "ofertë dorëzojnë vetëm operatorët ekonomikë që i fton autoriteti kontraktues pas një "
    "njoftimi publik (nenet 33 dhe 34).",
    "Procedura e negociuar pa publikimin e njoftimit të kontratës": "Procedurë pa thirrje "
    "publike, në të cilën autoriteti kontraktues i fton vetë operatorët ekonomikë. Lejohet "
    "vetëm në rastet e nenit 35, p.sh. në urgjencë të paparashikuar.",
    "Kuotimi i çmimeve": "Procedurë e thjeshtuar për kontratat me vlerë të vogël ose minimale "
    "(neni 36).",
    "Procedura për vlerë minimale": "Procedurë për kontratat nën 1\u00a0000\u00a0€ (neni 37).",
    "Kontrata publike kornizë dhe mini-tenderi": "Marrëveshje me një ose më shumë operatorë "
    "ekonomikë që i cakton kushtet e kontratave të ardhshme për një periudhë (neni 38). Porositë "
    "brenda saj mund të jepen me mini-tender ndërmjet operatorëve të kontratës kornizë.",
    "Tenderi i përgjegjshëm": "Ofertë që i plotëson të gjitha kërkesat e dosjes së tenderit. "
    "Kontrata i jepet «tenderit të përgjegjshëm me çmimin më të ulët» ose «tenderit "
    "ekonomikisht më të favorshëm» (neni 60).",
    "Oferta jo-normalisht e ulët": "Ofertë me çmim aq të ulët sa vë në dyshim zbatimin e "
    "kontratës; ligji e quan «tender jo-normalisht i ulët» (neni 61). Sipas Rregullores së "
    "KRPP-së Nr. 001/2022 (neni 41.3), autoriteti kontraktues kërkon shpjegim kur çmimi është "
    "më shumë se 30% nën mesataren e ofertave të përgjegjshme dhe më shumë se 10% nën ofertën e "
    "dytë më të ulët, kur janë dorëzuar të paktën tri oferta.",
    "Ndarja e kërkesave të prokurimit": "Ndarja e një nevoje në disa tenderë më të vegjël për "
    "t’iu shmangur procedurës që kërkohet mbi një prag vlere. Ligji e ndalon (nenet 16–18).",
    "KRPP": "Komisioni Rregullativ i Prokurimit Publik: i nxjerr rregullat e prokurimit publik "
    "dhe e mban platformën e-Prokurimi.",
    "OSHP": "Organi Shqyrtues i Prokurimit: i shqyrton ankesat e operatorëve ekonomikë kundër "
    "vendimeve të autoriteteve kontraktuese. Regjistri i tij publik është burimi i ankesave në "
    "këtë analizë.",
    "Ankesa e regjistruar": "Ankesë e regjistruar në OSHP për një tender, pavarësisht nga "
    "përfundimi i saj. Ankesa nuk është konstatim shkeljeje, dhe mungesa e ankesës nuk provon "
    "se tenderi ishte i rregullt.",
    "Platforma e-Prokurimi": "Platforma elektronike e prokurimit publik të Kosovës "
    "(e-prokurimi.rks-gov.net), ku publikohen njoftimet dhe dorëzohen ofertat.",
    "FPP (ang. CPV)": "Fjalori i Përgjithshëm i Prokurimit: sistemi i kodeve që i përshkruan "
    "mallrat, shërbimet ose punët që prokurohen. CPV është shkurtesa në anglisht (Common "
    "Procurement Vocabulary).",
    "OCDS": "Open Contracting Data Standard: standard ndërkombëtar për publikimin e të dhënave "
    "të kontraktimit në format të hapur. Të dhënat e panelit janë Publikimi 115 i KRPP-së në "
    "këtë format, i shpërndarë nga Open Contracting Partnership.",
    "OCID": "Identifikuesi i një tenderi në formatin OCDS. Pjesa pas «ocds-uhzcmx-» është numri "
    "i prokurimit në platformën e-Prokurimi.",
}

unsupervised = (
    f"{len(families)} modele të pambikëqyrura ({', '.join(model_label(f) for f in families)})"
    if families
    else "Disa modele të pambikëqyrura"
)
ANALYSIS_TERMS = {
    "Anomalia": "Një vlerë ose kombinim të dhënash që dallon nga të tjerat. Mund të ketë "
    "shpjegim të ligjshëm ose të vijë nga një gabim në të dhëna. Anomalia nuk është mashtrim.",
    "Flamuri i kuq": "Situatë në të dhëna që përputhet me një rregull të publikuar nga ligji, "
    "KRPP-ja ose organizata ndërkombëtare (Bashkimi Evropian, Banka Botërore, OECD, Open "
    "Contracting Partnership). Është arsye për ta lexuar dosjen e tenderit, jo akuzë. Burimi "
    "tregohet te secili flamur.",
    "Sinjali statistikor": "Sinjal që nuk mbështetet në një rregull të publikuar, por në një "
    "model: gjasa për ankesë (modeli i mbikëqyrur) dhe tenderi i pazakontë (modelet e "
    "pambikëqyrura).",
    "Sinjali për shqyrtim": "Emër i përbashkët për flamujt e kuq dhe sinjalet statistikore. Në "
    "faqen «Sinjalet për shqyrtim (në hollësi)» fjala përdoret edhe për rregullat e pikëve të "
    "analizës së hollësishme.",
    "Pikët sipas rregullave": "Në analizën e hollësishme, shuma e peshave të rregullave që "
    "plotësohen te një tender, nga 0 në 1.",
    "Pikët e kombinuara": "Vlerë nga 0 në 1 që bashkon renditjen e modeleve, pikët sipas "
    "rregullave dhe krahasimin me tenderë të ngjashëm. Shërben për t’i renditur rastet për "
    "shqyrtim brenda bashkësisë së analizuar; nuk e mat probabilitetin e mashtrimit.",
    "Etiketa sipas rregullave": "Vlerë po/jo e përcaktuar nga pikët sipas rregullave. Përdoret "
    "për krahasimin e modeleve; nuk është etiketë e një shkeljeje të konfirmuar.",
    "Mësimi makinerik (ang. machine learning)": "Fushë e shkencës kompjuterike që zhvillon "
    "metoda për të mësuar nga të dhënat. Në universitetet e Kosovës përdoren edhe format «të "
    "mësuarit e makinës» dhe «mësimi i makinës».",
    "Modeli": "Metodë që mëson rregullsi nga të dhënat dhe i zbaton te raste të reja. Modele të "
    "ndryshme mund të veçojnë raste të ndryshme.",
    "Mësimi i mbikëqyrur (ang. supervised learning)": "Trajnimi i një modeli me raste për të "
    "cilat dihet rezultati (etiketa). Modeli i ankesave (CatBoost) mëson nga tenderët e viteve "
    "2020–2024, për të cilët dihet nëse është regjistruar ankesë në OSHP.",
    "Mësimi i pambikëqyrur (ang. unsupervised learning)": "Analiza e të dhënave pa etiketa. "
    f"{unsupervised} i rendisin tenderët sipas asaj se sa dallojnë nga të tjerët. Në "
    "Universitetin e Prishtinës përdoret edhe forma «të mësuarit pa mbikëqyrje».",
    "Veçoria (ang. feature)": "E dhënë e një tenderi që e përdor modeli, p.sh. vlera e "
    "parashikuar, numri i loteve ose afati për dorëzimin e ofertave.",
    "Bashkësia e të dhënave (ang. dataset)": "Tërësia e tenderëve që analizohen: një version i "
    "ruajtur i Publikimit 115 të KRPP-së.",
    "Trajnimi dhe testimi": "Modeli trajnohet me një pjesë të të dhënave dhe matet me një pjesë "
    "që nuk e ka parë. Modeli i ankesave është trajnuar me tenderët e viteve 2020–2024 dhe "
    "është matur me ata të vitit 2025. Viti 2025 nuk është test plotësisht i paprekur: "
    "rezultatet e tij ishin parë para se të zgjidhej pragu i paracaktuar, dhe një vit i ri për "
    "matje nuk ka pasur.",
    "Rrjedhja e informacionit (ang. data leakage)": "Gabim kur modeli mëson nga të dhëna që në "
    "çastin e vlerësimit nuk do të diheshin. Prandaj modeli i ankesave matet me tenderët e vitit "
    "2025, të cilët nuk janë përdorur në trajnim; historiku i ofertuesve, që e përdor modeli, "
    "dihet vetëm pas hapjes së ofertave.",
    "Klasifikimi": "Caktimi i rasteve në kategori, p.sh. «me ankesë» ose «pa ankesë». Modeli i "
    "klasifikimit nuk përcakton nëse është kryer një shkelje.",
    "Parapërpunimi": "Përgatitja e të dhënave për analizë: pastrimi, unifikimi i formateve dhe "
    "trajtimi i vlerave që mungojnë.",
    "Shpjegueshmëria (interpretueshmëria)": "Mundësia për të treguar si është llogaritur një "
    "rezultat. Paneli e tregon kontributin e modeleve, të rregullave dhe të krahasimit me "
    "tenderë të ngjashëm; shpjegimi nuk e provon shkakun e një parregullsie.",
    "SHAP": "Metodë që tregon sa e ngriti ose e uli secila veçori vlerësimin e modelit për një "
    "tender (vlerat shpjeguese të Shapley-t). Tregon çfarë e lëvizi vlerësimin; nuk është shkak "
    "dhe nuk është provë.",
}

EVALUATION_TERMS = {
    "Klasa pozitive": "Ajo që modeli kërkon të gjejë. Te modeli i ankesave, klasa pozitive "
    "është «tender me ankesë të regjistruar në OSHP».",
    "Pragu (ang. threshold)": "Vlerësimi i modelit nga i cili një tender hyn në listë. Prag më "
    "i ulët jep listë më të gjatë: gjen më shumë tenderë me ankesë, por edhe më shumë pa "
    "ankesë.",
    "Pozitiv i vërtetë (TP) dhe pozitiv i rremë (FP)": "Tender i përzgjedhur që ka ankesë; "
    "tender i përzgjedhur që nuk ka ankesë.",
    "Negativ i vërtetë (TN) dhe negativ i rremë (FN)": "Tender jashtë listës që nuk ka ankesë; "
    "tender me ankesë që mbeti jashtë listës. Pozitivi i rremë dhe negativi i rremë janë dy "
    "llojet e gabimit.",
    "Saktësia (ang. accuracy)": "Pjesa e tenderëve të klasifikuar saktë: (TP + TN) pjesëtuar me "
    "numrin e të gjithë tenderëve. Kur ankesat janë të rralla, saktësia është e lartë edhe pa "
    "asnjë përzgjedhje, prandaj krahasohet gjithmonë me atë vlerë bazë.",
    "Precizioni (ang. precision)": "Pjesa e tenderëve të listës që kanë vërtet ankesë: "
    "TP / (TP + FP). Në panel shfaqet edhe si «me ankesë brenda përzgjedhjes».",
    "Mbulimi (ang. recall)": "Pjesa e tenderëve me ankesë që gjenden në listë: TP / (TP + FN). "
    "Në panel quhet edhe «mbulimi i ankesave».",
    "F1": "Mesatarja harmonike e precizionit dhe e mbulimit; është e lartë vetëm kur të dyja "
    "janë të larta.",
    "Precizioni mesatar (AP)": "Matje e renditjes pa zgjedhur prag: sa mirë modeli i vendos "
    "tenderët me ankesë në krye të listës. 1 është renditje e përsosur; një renditje e "
    "rastësishme merr afërsisht pjesën e tenderëve me ankesë.",
    "ROC-AUC": "Gjasa që modeli t’i japë vlerësim më të lartë një tenderi me ankesë sesa një "
    "tenderi pa ankesë, të zgjedhur rastësisht. 0,5 është renditje e rastësishme, 1 renditje e "
    "përsosur.",
    "Interval besueshmërie": "Kufijtë brenda të cilëve pritet të jetë vlera e vërtetë e një "
    "matjeje, zakonisht me besueshmëri 95%. Interval i gjerë do të thotë matje e pasigurt.",
    "Pikë përqindjeje (p.p.)": "Dallimi ndërmjet dy përqindjeve: nga 8% në 10% është rritje "
    "prej 2 pikësh përqindjeje (2 p.p.), jo prej 2%.",
    "Kuartili dhe devijimi interkuartil (IQR)": "Kuartili i tretë (Q3) është vlera nën të cilën "
    "gjenden 75% e rasteve; devijimi interkuartil është dallimi Q3 − Q1. Kufiri "
    "Q3 + 1,5 × IQR përdoret për vendimet shumë të vonuara.",
    "Indeksi Jaccard": "Sa përputhen dy lista: numri i tenderëve të përbashkët pjesëtuar me "
    "numrin e tenderëve që janë të paktën në njërën listë. 0 do të thotë asnjë i përbashkët, "
    "1 lista të njëjta.",
    "Korrelacioni i Spearmanit": "Sa ngjajnë dy renditje: 1 do të thotë renditje e njëjtë, "
    "0 renditje pa lidhje.",
    "ECE (gabimi i pritur i kalibrimit)": "Sa larg janë vlerësimet e modelit nga shpeshtësia e "
    "vërejtur e rasteve pozitive; 0 do të thotë kalibrim i përsosur.",
}


def _show(terms: dict) -> None:
    for term, explanation in terms.items():
        st.markdown(f"**{term}**  \n{explanation}")


def _measured_example() -> None:
    """Precision, recall and accuracy worked out with the counts measured on 2025."""
    stamp = ":".join(
        str(f.stat().st_mtime_ns) if f.is_file() else "0"
        for f in (CUTOFFS, SCORES, paths.GOLD_TENDERS, paths.SILVER_AWARDS)
    )
    cells = _measured_2025(stamp)
    if not cells:
        return
    tp, fp = cells["true_positive"], cells["false_positive"]
    fn, tn = cells["false_negative"], cells["true_negative"]
    with st.container(border=True):
        st.markdown("**Shembull me matjen e vitit 2025 (modeli i ankesave, pragu i paracaktuar)**")
        st.markdown(
            f"Nga {fmt_number(cells['population'])} tenderë të vitit 2025, "
            f"{fmt_number(cells['registered_review_tenders'])} kishin ankesë të regjistruar në "
            f"OSHP. Modeli përzgjodhi {fmt_number(cells['flagged_tenders'])} tenderë: "
            f"{fmt_number(tp)} me ankesë (pozitivë të vërtetë) dhe {fmt_number(fp)} pa ankesë "
            f"(pozitivë të rremë). Jashtë listës mbetën {fmt_number(fn)} tenderë me ankesë "
            f"(negativë të rremë) dhe {fmt_number(tn)} pa ankesë (negativë të vërtetë)."
        )
        st.markdown(
            f"- **Precizioni** = {fmt_number(tp)} / {fmt_number(tp + fp)} = "
            f"{_percent(cells['registered_review_precision'])}\n"
            f"- **Mbulimi** = {fmt_number(tp)} / {fmt_number(tp + fn)} = "
            f"{_percent(cells['registered_review_recall'])}\n"
            f"- **Saktësia** = ({fmt_number(tp)} + {fmt_number(tn)}) / "
            f"{fmt_number(cells['population'])} = {_percent(cells['accuracy'], 2)}, kundrejt "
            f"{_percent(cells['accuracy_without_selection'], 2)} pa asnjë përzgjedhje"
        )
        st.caption(
            "Matja tregon përputhjen me regjistrin e ankesave, jo shkelje të vërtetuara: një "
            "tender pa ankesë të regjistruar nuk është domosdo i rregullt."
        )


def _signal_block(key: str) -> None:
    text = signal_text(key, manifest)
    count = fmt_number(manifest["counts"][key]["tenders"])
    with st.expander(f"{text['name']} · {count} tenderë"):
        st.write(text["what"])
        st.markdown(f"**Pse ka rëndësi.** {text['why']}")
        st.markdown(f"**Çfarë të kontrolloni.** {text['check']}")
        st.markdown(f"**Çfarë nuk tregon.** {text['limit']}")
        st.caption(f"Burimi: {sources_markdown(key)}")


def _signals_section() -> None:
    if flagged.empty:
        st.info(
            "Lista e sinjaleve nuk përputhet me këtë version të të dhënave, prandaj përshkrimet "
            "e tyre nuk mund të shfaqen këtu."
        )
        return
    keys = available(manifest)
    red = [key for key in keys if is_red_flag(key)]
    statistical = [key for key in keys if not is_red_flag(key)]
    st.markdown(f"#### Flamujt e kuq ({len(red)}, secili me rregull të publikuar)")
    for key in red:
        _signal_block(key)
    st.markdown(f"#### Sinjalet statistikore ({len(statistical)}, pa rregull të publikuar)")
    for key in statistical:
        _signal_block(key)


query = (
    st.text_input(
        "Kërko një term",
        placeholder="p.sh. lot, ofertues, prag, saktësia",
        help="Kërkimi përfshin termat e prokurimit, të analizës dhe të vlerësimit të modeleve.",
    )
    .strip()
    .casefold()
)
if query:
    groups = {
        "Termat e prokurimit": PROCUREMENT_TERMS,
        "Termat e analizës": ANALYSIS_TERMS,
        "Vlerësimi i modeleve": EVALUATION_TERMS,
    }
    found = False
    for heading, terms in groups.items():
        matches = {
            term: explanation
            for term, explanation in terms.items()
            if query in f"{term} {explanation}".casefold()
        }
        if matches:
            found = True
            st.markdown(f"#### {heading}")
            _show(matches)
    if not found:
        st.info("Nuk u gjet asnjë term. Provoni një fjalë tjetër ose fshini tekstin e kërkimit.")
    st.caption("Fshini tekstin e kërkimit për t’i parë të gjitha pjesët e fjalorit.")
else:
    tab_terms, tab_signals, tab_analysis, tab_values, tab_sources = st.tabs(
        [
            "Termat e prokurimit",
            "Flamujt e kuq dhe sinjalet",
            "Analiza dhe modelet",
            "Si lexohen shifrat",
            "Burimet dhe konventat",
        ]
    )

    with tab_terms:
        st.caption(
            "Numrat e neneve i referohen Ligjit për Prokurimin Publik, Nr. 04/L-042, përveç kur "
            "thuhet ndryshe."
        )
        _show(PROCUREMENT_TERMS)

    with tab_signals:
        st.markdown(
            "Faqja **Anomalitë** i liston tenderët sipas llojit të sinjalit. **Flamuri i kuq** "
            "mbështetet në një rregull të publikuar; **sinjali statistikor** vjen nga një model. "
            "Asnjë sinjal nuk është konstatim shkeljeje: ai tregon vetëm se dosja e tenderit "
            "meriton të lexohet."
        )
        _signals_section()

        st.subheader("Ngjyrat në faqen «Sinjalet për shqyrtim (në hollësi)»")
        st.caption(
            "Ngjyrat i përmbledhin rregullat e plotësuara dhe renditjen statistikore të analizës "
            "së hollësishme. Nuk tregojnë fajësi dhe nuk e zëvendësojnë shqyrtimin e "
            "dokumenteve. Faqja Anomalitë nuk përdor ngjyra: ajo tregon llojin dhe numrin e "
            "sinjaleve të çdo tenderi."
        )
        examples = [
            (
                {"SINGLE_BIDDER_OPEN": True, "HIGH_VALUE_SINGLE": True},
                "Të paktën dy rregulla që e rrisin përparësinë e shqyrtimit.",
            ),
            ({"SINGLE_BIDDER_OPEN": True}, "Një rregull që e rrit përparësinë e shqyrtimit."),
            (
                {"ensemble_score": 0.8},
                "Pikë të kombinuara të larta, pa asnjë rregull të plotësuar.",
            ),
            (
                {"ZERO_BIDDER": True},
                "Rregull për verifikim ose pikë të kombinuara mesatarisht të larta.",
            ),
            (
                {"ensemble_score": 0.1},
                "Nuk ka sinjale të dukshme; kjo nuk e vërteton mungesën e problemeve.",
            ),
        ]
        for example, explanation in examples:
            band = contract_severity(example)
            st.markdown(f"{band['emoji']} **{band['label']}** — {explanation}")

        with st.expander("Rregullat e pikëve në analizën e hollësishme"):
            st.caption(
                "Këto rregulla përdoren vetëm për pikët sipas rregullave në faqen «Sinjalet për "
                "shqyrtim (në hollësi)». Nuk janë flamujt e kuq të faqes Anomalitë."
            )
            for _, (title, detail, _) in sorted(
                FLAG_NARRATIVE.items(), key=lambda item: -item[1][2]
            ):
                st.markdown(f"**{title}**  \n{detail}")

        st.subheader("Shembull: vetëm një ofertues")
        st.markdown(
            "Në një procedurë të hapur është regjistruar vetëm **një ofertues** dhe kontrata "
            "është dhënë me çmim brenda 2% të vlerës së parashikuar. Faqja Anomalitë e liston "
            "tenderin me flamurin «Një ofertues, çmim afër vlerës së parashikuar». Shqyrtuesi "
            "i kontrollon kërkesat e kualifikimit, afatin dhe tregun: mund të ketë pak "
            "operatorë ekonomikë të kualifikuar ose arsye të tjera të ligjshme."
        )
        st.info(
            "Kur vlera sipas vendimeve për dhënien e kontratës është më e lartë se vlera e "
            "parashikuar, duhen kontrolluar lotet dhe përmbajtja e secilës vlerë. Vetëm ky "
            "dallim nuk dëshmon tejkalim të shpenzimeve apo pagesë të tepërt."
        )
        with st.expander("Llogaritja e pikëve sipas rregullave në këtë shembull"):
            st.markdown(
                "Në analizën e hollësishme, rregulli më i gjerë për një ofertues në procedurë "
                "të hapur (pa kushtin e çmimit) shton **0,375 pikë**: pesha 0,75 pjesëtohet me "
                "2. Pjesëtimi me 2 është shkallë paraqitjeje e projektit, që pikët të mbeten "
                "ndërmjet 0 dhe 1; nuk është prag i matur. Vetëm ky rregull mbetet nën pragun "
                "0,5 të pikëve sipas rregullave. Kontrolli i "
                "dallimit ndërmjet vlerave shton **0 pikë** dhe shërben vetëm për verifikimin e "
                "të dhënave."
            )
        st.warning(DATA_LIMITATION_BIDS)

    with tab_analysis:
        st.subheader("Analiza dhe modelet")
        _show(ANALYSIS_TERMS)
        st.subheader("Si matet një model")
        st.caption(
            "Këto terma përdoren në faqet «Vlerësimi i modeleve» dhe «Krahasimi i modeleve». "
            "Shkurtesat TP, FP, TN dhe FN vijnë nga anglishtja."
        )
        _measured_example()
        _show(EVALUATION_TERMS)

    with tab_values:
        st.subheader("Tri dallime që ndihmojnë në leximin e shifrave")
        c1, c2, c3 = st.columns(3)
        c1.markdown(
            "**Mungon ≠ zero**\n\nShenja **—** do të thotë se vlera mungon ose nuk mund të "
            "llogaritet. **0** është vlerë e regjistruar. Një muaj pa të dhëna nuk provon se "
            "nuk u zhvillua prokurim."
        )
        c2.markdown(
            "**Mesatarja dhe mediana**\n\nMesatarja është shuma e pjesëtuar me numrin e "
            "vlerave. Mediana është vlera në mes të listës së renditur; ndikohet më pak nga "
            "tenderët me vlera shumë të mëdha."
        )
        c3.markdown(
            "**Përqindja dhe baza e saj**\n\nPërqindja llogaritet mbi një grup të caktuar. "
            "P.sh. tenderët me një ofertues krahasohen vetëm me tenderët për të cilët dihet "
            "numri i ofertuesve."
        )
        st.markdown(
            "**Percentili** tregon pozicionin në një renditje. Një tender rreth percentilit 95 "
            "është ndër 5% e rasteve në krye të renditjes. Ky është pozicion relativ, jo "
            "probabilitet 95% që të ketë shkelje. Filtrat nuk i rillogarisin pikët e ruajtura."
        )
        metric_labels = {
            "estimated_value_eur": "Vlera e parashikuar",
            "total_awarded_eur": "Vlera sipas vendimeve",
            "awarded_value_ratio": "Raporti ndërmjet vlerave",
            "num_bidders": "Numri i ofertuesve",
            "n_awards": "Numri i vendimeve për dhënien e kontratës",
            "winner_top_share": "Pjesa e operatorit ekonomik kryesor",
            "days_tender_open": "Afati për dorëzimin e ofertave",
            "days_to_first_award": "Ditët deri te vendimi i parë për dhënien e kontratës",
            "ensemble_score": "Pikët e kombinuara",
            "rule_score": "Pikët sipas rregullave",
            "context_score": "Dallimi nga tenderët e ngjashëm",
            "supplier_hhi": "Përqendrimi te operatorët ekonomikë (HHI)",
            "single_bidder_pct": "Tenderët me një ofertues (%)",
        }
        st.subheader("Çfarë tregon secila shifër?")
        for key, explanation in METRIC_HELP.items():
            st.markdown(f"**{metric_labels.get(key, key)}**  \n{explanation}")
        with st.expander("Emrat teknikë të treguesve në skedarët e shkarkuar"):
            st.dataframe(
                pd.DataFrame(
                    [
                        {"Treguesi": label, "Emri në skedar": key}
                        for key, label in metric_labels.items()
                    ]
                ),
                hide_index=True,
                use_container_width=True,
            )
            if families and minimum_agreement is not None and flag_quantile is not None:
                st.markdown(
                    "**high_confidence** është emërtim teknik i trashëguar. Në këtë version do "
                    f"të thotë se të paktën **{minimum_agreement} nga {len(families)} modele** "
                    "e vendosin tenderin në pjesën e sipërme prej "
                    f"**{_percent(1 - flag_quantile, 0)}** të renditjes. Tregon përputhje "
                    "ndërmjet modeleve; nuk është matje e sigurisë se ka shkelje."
                )

    with tab_sources:
        st.subheader("Nga vijnë termat")
        st.markdown(
            "**Prokurimi publik.** Termat ndjekin tekstin shqip të "
            f"[Ligjit për Prokurimin Publik, Nr. 04/L-042]({SOURCES['lpp']['url']}) dhe të "
            f"[Rregullores së KRPP-së Nr. 001/2022]({SOURCES['krpp_regulation']['url']}): "
            "autoritet kontraktues, operator ekonomik, dosje e tenderit, vlerë e parashikuar, "
            "kuotim i çmimeve, kontratë publike kornizë, tender i përgjegjshëm, tender "
            "jo-normalisht i ulët."
        )
        st.markdown(
            "Platforma e-Prokurimi i publikon veçmas **B08 — Njoftimin për dhënien e "
            "kontratës** dhe **B52 — Njoftimin për nënshkrimin e kontratës** "
            "([shembull në platformën e-Prokurimi](https://e-prokurimi.rks-gov.net/SPIN_PROD/application/ipn/DocumentManagement/DokumentPodaciFrm.aspx?id=2577669)). "
            "Ky dallim ruhet edhe në panel: vendimi për dhënien e kontratës nuk është "
            "nënshkrim i saj."
        )
        st.markdown(
            "**Statistika.** «Mesatarja», «mediana» dhe shkurtesa «p.p.» për pikët e "
            "përqindjes përdoren si në publikimet e Bankës Qendrore të Republikës së Kosovës: "
            "[Raporti i Stabilitetit Financiar, nr. 21](https://bqk-kos.org/wp-content/uploads/2025/08/BQK_FSR_21.pdf) "
            "dhe [Vlerësimi Tremujor Ekonomik, TM4 2025](https://bqk-kos.org/wp-content/uploads/2026/04/BQK_VTE_TM4_2025.pdf)."
        )
        st.markdown(
            "**Mësimi makinerik.** Termat u krahasuan me burime të universiteteve të Kosovës: "
            "programi i lëndës "
            "[Mësimi Makinerik (FIEK, Universiteti i Prishtinës)](https://fiek.uni-pr.edu/desk/inc/media/BB0C5A0F-4D25-4099-9274-C7D71E7E3A82.pdf), "
            "dy punime masteri të FSHMN-së së Universitetit të Prishtinës "
            "([2024](https://fshmn.uni-pr.edu/desk/inc/media/E75E4D77-12D7-493F-B4FC-CD4DCFF1B811.pdf), "
            "[2026](https://fshmn.uni-pr.edu/desk/inc/media/58B4422A-D120-4F28-BFA7-DF0D25662862.pdf)) "
            "dhe programi i lëndës "
            "[Mësimi i makinës (Universiteti i Prizrenit)](https://fshk.uni-prizren.com/wp-content/uploads/2023/08/Mesimi_i_makines.pdf). "
            "Prej tyre vijnë: mësimi i mbikëqyrur, veçori, bashkësi të dhënash, prag, saktësia, "
            "precizioni, interval besueshmërie dhe rrjedhja e informacionit. Termi anglisht "
            "jepet në kllapa me «ang.» vetëm herën e parë; F1, ROC-AUC, SHAP dhe emrat e "
            "algoritmeve mbeten në anglisht, si në këto punime."
        )
        st.subheader("Zgjedhje të këtij projekti")
        st.markdown(
            "- **Tender.** Fjala përdoret si në jetën e përditshme, për gjithë aktivitetin e "
            "prokurimit; kuptimi më i ngushtë i ligjit shpjegohet te termi «Tenderi».\n"
            "- **Operator ekonomik, jo «furnizues».** Ligji e përdor «furnizues» vetëm për "
            "mallra, prandaj paneli e përdor termin e përgjithshëm.\n"
            "- **«Mbulimi» për «recall».** Për këtë term nuk u gjet një përkthim i ngulitur në "
            "burimet e Kosovës; paneli përdor «mbulimi» dhe e jep termin anglisht në kllapa.\n"
            "- **Numrat.** Hapësirë për mijëshet dhe presje dhjetore (8 524; 10,49 miliardë €; "
            "8,0%), datat si dd.mm.vvvv. Në publikimet zyrtare të Kosovës gjenden të dyja "
            "mënyrat e shkrimit (ligji shkruan «125.000 Euro», raportet e BQK-së «855.2 milionë "
            "euro»); paneli e ndjek normën drejtshkrimore të shqipes.\n"
            "- **Butonat.** Butonat dhe etiketat e shkurtra janë në urdhërore njëjës (Kërko, "
            "Shkarko, Hap), si në portalet publike të Kosovës; udhëzimet në tekst janë në "
            "shumësin e mirësjelljes (Zgjidhni, Klikoni)."
        )

st.divider()
for column, (route, label) in zip(
    st.columns(4),
    [
        ("pages/0_Gjej_anomali.py", "Anomalitë →"),
        ("pages/2_Explore.py", "Kërko tenderë →"),
        ("pages/1_Overview.py", "Përmbledhja →"),
        ("pages/5_Methodology.py", "Si funksionon analiza →"),
    ],
):
    with column:
        app_link(route, label)
