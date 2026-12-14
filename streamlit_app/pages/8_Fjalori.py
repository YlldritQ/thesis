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
    "Kërkoni një fjalë që hasët në panel ose hapni një nga temat më poshtë. "
    "Te «Analiza dhe modelet» mund të shihni si llogariten rezultatet me tenderët e vitit 2025.",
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


if not release_dates.empty:
    populated_months = release_dates.dt.strftime("%Y-%m").nunique()
    start_date, end_date = release_dates.min(), release_dates.max()
    calendar_months = (end_date.year - start_date.year) * 12 + end_date.month - start_date.month + 1
    st.caption(
        f"Paneli përmban {fmt_number(len(gold))} tenderë nga {start_date:%m.%Y} deri në "
        f"{end_date:%m.%Y}. Nga {calendar_months} muajt e kësaj periudhe kemi të dhëna për "
        f"{populated_months}. "
        "Të dhënat nuk përditësohen në kohë reale."
    )
else:
    st.info("Nuk ka data publikimi për të përcaktuar periudhën e mbuluar.")

PROCUREMENT_TERMS = {
    "Tenderi": "Kur një komunë kërkon oferta për të blerë kompjuterë, në panel e quajmë "
    "gjithë këtë proces «tender». Mund të ketë disa lote dhe disa fitues. Në ligj procesi "
    "quhet «aktivitet i prokurimit» (neni 4, pika 1.42). Fjala «tender» në ligj i referohet "
    "vetë ofertës (pika 1.65).",
    "Oferta": "Çmimi dhe kushtet që propozon një kompani për të marrë pjesë në tender.",
    "Autoriteti kontraktues": "Institucioni që shpall tenderin, për shembull komuna që "
    "kërkon të blejë kompjuterë. Në të dhëna quhet «procuring entity» ose «buyer».",
    "Operatori ekonomik": "Kush ofron mallra, shërbime ose punë (neni 4, pika 1.19). "
    "Për shembull, kompania që i ofron komunës kompjuterë.",
    "Furnizuesi": "Operatori ekonomik që furnizon mallra (neni 4, pika 1.59). "
    "Në skedarët e të dhënave gjendet me emrin «supplier».",
    "Ofertuesi (tenderuesi)": "Operatori ekonomik që ka dorëzuar ofertë. Ligji e quan "
    "«tenderues» (neni 4, pika 1.66). Paneli numëron vetëm ofertuesit e regjistruar.",
    "Fituesi": "Operatori që institucioni ka zgjedhur sipas vendimit për dhënien e kontratës. "
    "Nëse i njëjti emër shkruhet në dy mënyra dhe mungon numri i biznesit, paneli mund ta "
    "numërojë dy herë.",
    "Loti": "Pjesë e veçantë e një tenderi, p.sh. furnizimi i një lloji pajisjeje. Lotet mund "
    "të kenë fitues të ndryshëm.",
    "Dosja e tenderit": "Dokumentet me të cilat autoriteti kontraktues i përcakton kërkesat, "
    "specifikimet dhe kriteret e tenderit (neni 27 i ligjit).",
    "Njoftimi i kontratës": "Njoftimi me të cilin autoriteti kontraktues e shpall publikisht "
    "tenderin. Nga dita e tij fillon afati për dorëzimin e ofertave.",
    "Afati për dorëzimin e ofertave": "Sa ditë kanë kompanitë për të dorëzuar ofertat pas "
    "njoftimit. Në procedurën e hapur afati minimal është 20 ditë për kontratat e zakonshme "
    "dhe 40 ditë për ato me vlerë të madhe. Në raste urgjente të arsyetuara, këto afate mund "
    "të shkurtohen në 10 dhe 15 ditë përkatësisht. Për kuotimin e çmimeve minimumi është 5 ditë "
    "(nenet 36, 44 dhe 46).",
    "Vlera e parashikuar": "Sa mendon institucioni se do të kushtojë blerja para se të marrë ofertat.",
    "Vendimi për dhënien e kontratës": "Vendimi që tregon cilin operator zgjodhi institucioni. "
    "Në OCDS quhet «award». Vetëm nga vendimi nuk dimë a u nënshkrua kontrata, a u zbatua "
    "ose a u bë pagesa.",
    "Vlera sipas vendimit": "Shuma që figuron në vendim. Mund të përfshijë disa lote. "
    "Për të ditur sa u pagua duhen të dhëna për pagesat.",
    "Klasat e vlerës së kontratës": "Vlera ndikon te procedura dhe afatet (neni 19). "
    "Kontratat nën 1 000 € kanë vlerë minimale. Vlera e vogël fillon nga 1 000 € dhe e mesmja "
    "nga 10 000 €. Për furnizime e shërbime vlera e madhe fillon nga 125 000 €, kurse për "
    "punë nga 500 000 €.",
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
    "kontratës. Ligji e quan «tender jo-normalisht i ulët» (neni 61). Sipas Rregullores së "
    "KRPP-së Nr. 001/2022 (neni 41.3), autoriteti kontraktues kërkon shpjegim kur ka të "
    "paktën tri oferta dhe çmimi i plotëson të dy kushtet. Duhet të jetë më shumë se 30% nën "
    "mesataren e ofertave të përgjegjshme dhe më shumë se 10% nën ofertën e dytë më të ulët.",
    "Ndarja e kërkesave të prokurimit": "Ndarja e një nevoje në disa tenderë më të vegjël për "
    "t’iu shmangur procedurës që kërkohet mbi një prag vlere. Ligji e ndalon (nenet 16–18).",
    "KRPP": "Komisioni Rregullativ i Prokurimit Publik nxjerr rregullat e prokurimit publik "
    "dhe mban platformën e-Prokurimi.",
    "OSHP": "Organi Shqyrtues i Prokurimit shqyrton ankesat e operatorëve ndaj vendimeve të "
    "institucioneve. Ankesat në panel vijnë nga regjistri publik i OSHP-së.",
    "Ankesa e regjistruar": "OSHP-ja ka regjistruar të paktën një ankesë për tenderin. "
    "E numërojmë edhe kur OSHP-ja e ka refuzuar. Vetëm nga prania ose mungesa e ankesës "
    "nuk mund të themi nëse ka pasur shkelje.",
    "Platforma e-Prokurimi": "Platforma elektronike e prokurimit publik të Kosovës "
    "(e-prokurimi.rks-gov.net), ku publikohen njoftimet dhe dorëzohen ofertat.",
    "FPP (ang. CPV)": "Fjalori i Përgjithshëm i Prokurimit përdor kode për të përshkruar "
    "mallrat, shërbimet ose punët që prokurohen. CPV është shkurtesa në anglisht (Common "
    "Procurement Vocabulary).",
    "OCDS": "Open Contracting Data Standard është standard ndërkombëtar për publikimin e të dhënave "
    "të kontraktimit në format të hapur. Të dhënat e panelit janë Publikimi 115 i KRPP-së në "
    "këtë format, i shpërndarë nga Open Contracting Partnership.",
    "OCID": "Identifikuesi i një tenderi në formatin OCDS. Pjesa pas «ocds-uhzcmx-» është numri "
    "i prokurimit në platformën e-Prokurimi.",
}

ANALYSIS_TERMS = {
    "Anomalia": "Diçka që bie në sy kur e krahasojmë një tender me të tjerët. Për shembull, "
    "një tender mund të ketë vlerë shumë më të lartë sepse përfshin më shumë mallra. "
    "Duhet parë dosja para se të nxjerrim përfundime.",
    "Sinjali për shqyrtim": "Një arsye për ta hapur dosjen e tenderit. Te «Anomalitë» sinjalet "
    "vijnë nga rregulla të publikuara ose nga modelet e projektit.",
    "Flamuri i kuq (red flag)": "Tenderi plotëson një rregull të bazuar në një burim të "
    "publikuar. Për shembull, në një procedurë të hapur pati vetëm një ofertues dhe çmimi "
    "ishte shumë afër vlerës së parashikuar. Burimin e gjeni te secili flamur.",
    "Sinjali statistikor": "Një model e ka veçuar tenderin. Te «Anomalitë» ka dy sinjale "
    "të tilla, një për ngjashmërinë me tenderët me ankesë dhe një për rastet e pazakonta.",
    "Përzgjedhur nga modeli i ankesave": "Tenderi mori pikë të mjaftueshme për të hyrë në "
    "listën e modelit. Për të parë a pati vërtet ankesë, kontrolloni regjistrin e OSHP-së.",
    "Tender i pazakontë sipas modeleve": "Disa modele e renditën tenderin ndër rastet më "
    "të pazakonta. Krahasoni vlerën, numrin e ofertuesve dhe të dhënat që mungojnë me ato "
    "të tenderëve të ngjashëm.",
    "Score (pikët e modelit)": "Numër që modeli i jep një tenderi për ta renditur. "
    "Te modeli i ankesave score shkon nga 0 në 1. Sa më i lartë, aq më shumë i ngjan "
    "tenderi rasteve me ankesë. Një score 0,70 nuk do të thotë se ka 70% gjasë për shkelje.",
    "Threshold (pragu i përzgjedhjes)": "Sa pikë i duhen një tenderi për të hyrë në listë. "
    "Për shembull, me pragun 0,53 hyn tenderi që ka score 0,67. Tenderi me 0,40 mbetet jashtë. "
    "Kur e ulim pragun, në listë mund të hyjnë më shumë tenderë me dhe pa ankesë.",
    "Pikët sipas rregullave": "Te «Sinjalet për shqyrtim (në hollësi)» çdo rregull ka një "
    "peshë. Mbledhim peshat e rregullave që plotëson tenderi dhe i pjesëtojmë me 2. "
    "Rezultati mund të arrijë deri në 1.",
    "Pikët e kombinuara": "Për renditjen në analizën e hollësishme bashkojmë pikët sipas "
    "rregullave, renditjen nga modelet dhe krahasimin me tenderë të ngjashëm. "
    "Këto pikë nga 0 në 1 tregojnë cilat dosje ia vlen të shohim të parat.",
    "Machine learning": "Metoda që mësojnë nga shembujt. Për shembull, i japim modelit "
    "tenderë të viteve të kaluara që të mësojë cilat tipare hasen më shpesh te tenderët me ankesë.",
    "Modeli": "Program që përdor atë që ka mësuar nga të dhënat për të vlerësuar një rast. "
    "Dy modele mund ta renditin të njëjtin tender në vende të ndryshme.",
    "Supervised learning": "Gjatë trajnimit i japim modelit edhe përgjigjen për secilin "
    "shembull. CatBoost mësoi duke parë për cilët tenderë të viteve 2020–2024 "
    "ishte regjistruar ankesë në OSHP.",
    "Unsupervised learning": "Modelet krahasojnë tenderët pa u treguar paraprakisht cilët "
    "kanë ankesë. Kështu gjejnë raste që dallojnë shumë nga të tjerat.",
    "Feature": "Një e dhënë që përdor modeli, për shembull numri i loteve ose vlera e parashikuar.",
    "Label (etiketa)": "Përgjigjja që duam të mësojë modeli. Për modelin e ankesave është "
    "«me ankesë» ose «pa ankesë të regjistruar».",
    "Etiketa sipas rregullave": "Në analizën e hollësishme shënojmë «po» ose «jo» sipas "
    "pikëve që jep grupi i rregullave. Kjo etiketë shërben për të krahasuar modelet. "
    "Nuk dëshmon shkelje.",
    "Dataset": "Të dhënat që analizojmë së bashku. Për tenderët përdorim një kopje të "
    "Publikimit 115 të KRPP-së.",
    "Training dhe testing (trajnimi dhe testimi)": "Modeli i ankesave mësoi nga tenderët e "
    "viteve 2020–2024. E testuam me tenderët e vitit 2025. Rezultatet e vitit 2025 i kishim "
    "parë para se të zgjidhnim pragun fillestar. Për ta verifikuar në mënyrë të pavarur "
    "këtë zgjedhje, na duhet një vit tjetër.",
    "Data leakage": "Kur modeli merr një të dhënë që nuk do ta kishim në kohën e vlerësimit. "
    "Për shembull, nuk mund të përdorim emrat e ofertuesve ditën kur shpallet tenderi. "
    "Ata i mësojmë vetëm pasi hapen ofertat.",
    "Classification (klasifikimi)": "Ndarja e rasteve në grupe. Për shembull, sapo caktojmë "
    "pragun, mund të themi cilët tenderë hyjnë në listë dhe cilët mbeten jashtë.",
    "Preprocessing (përgatitja e të dhënave)": "Para analizës pastrojmë të dhënat, i kthejmë "
    "datat e shumat në të njëjtin format dhe kontrollojmë çfarë mungon.",
    "Explainability (shpjegimi i rezultatit)": "Mundësia për të parë si arriti modeli te "
    "rezultati i një tenderi. Për shembull, mund të shohim sa ndikoi numri i ofertuesve.",
    "SHAP": "Tregon si ndikoi secila e dhënë në rezultatin e modelit për një tender. "
    "Shtylla djathtas e rrit rezultatin, ndërsa ajo majtas e ul. Sa më e gjatë shtylla, "
    "aq më i madh ndikimi. Nga kjo nuk dimë pse u bë një ankesë.",
    "Log-odds": "Shkalla që përdor modeli përpara se ta kthejë rezultatin në score nga 0 në 1. "
    "Një rritje prej 0,20 në grafikun SHAP nuk përkthehet drejtpërdrejt në 20 pikë përqindjeje.",
    "HHI (Herfindahl–Hirschman Index)": "A ndahet vlera e vendimeve mes shumë fituesve "
    "apo e merr kryesisht një kompani? Sa më e përqendruar vlera te pak fitues, aq më i lartë HHI.",
}

EVALUATION_TERMS = {
    "Precision (precizioni)": "Nga tenderët që përzgjodhi modeli, sa kishin ankesë të "
    "regjistruar? Llogaritet me TP / (TP + FP).",
    "Recall (mbulimi)": "Nga të gjithë tenderët me ankesë të regjistruar, sa arriti të "
    "gjente modeli? Llogaritet me TP / (TP + FN).",
    "Accuracy (saktësia)": "Sa tenderë i klasifikoi saktë modeli? Numërojmë tenderët me ankesë "
    "që përzgjodhi (TP) dhe ata pa ankesë që la jashtë (TN). Këtë shumë e pjesëtojmë me "
    "numrin e të gjithë tenderëve të testuar.",
    "Klasa pozitive": "Grupi që duam të gjejë modeli. Këtu janë tenderët me ankesë në OSHP.",
    "True positive (TP)": "Modeli e përzgjodhi tenderin dhe ai kishte ankesë.",
    "False positive (FP)": "Modeli e përzgjodhi tenderin, por nuk gjetëm ankesë në regjistër.",
    "True negative (TN)": "Modeli e la tenderin jashtë listës dhe nuk gjetëm ankesë në regjistër.",
    "False negative (FN)": "Modeli e la tenderin jashtë listës, edhe pse kishte ankesë.",
    "F1": "Bashkon precision dhe recall në një numër. Është mesatarja harmonike e tyre. "
    "Për të arritur F1 të lartë duhen rezultate të mira në të dyja matjet.",
    "Average precision (AP)": "Sa mirë i rendit modeli tenderët me ankesë në krye të listës? "
    "Matet pa zgjedhur një prag të vetëm. Vlera 1 tregon renditje të përsosur. "
    "Po t’i renditnim rastësisht, AP do të ishte afërsisht sa pjesa e tenderëve me ankesë.",
    "ROC-AUC": "Marrim rastësisht një tender me ankesë dhe një pa ankesë. Sa shpesh merr "
    "më shumë pikë i pari? Vlera 0,5 i përgjigjet një renditjeje të rastësishme. "
    "Vlera 1 tregon renditje të përsosur.",
    "Confidence interval (intervali i besueshmërisë)": "Tregon sa e pasigurt është matja. "
    "Për të njëjtin nivel besueshmërie, për shembull 95%, intervali më i gjerë tregon "
    "më shumë pasiguri.",
    "Pikë përqindjeje (p.p.)": "Kur një përqindje rritet nga 8% në 10%, ndryshimi është "
    "10 − 8 = 2 pikë përqindjeje.",
    "Percentile (percentili)": "Tregon vendin e një tenderi në renditje. Një tender te "
    "percentili 95 ka më shumë pikë se rreth 95% e tenderëve.",
    "Kuartilet dhe IQR": "Q1 dhe Q3 janë vlerat që ndajnë 25% të rasteve më të ulëta dhe "
    "25% të rasteve më të larta nga pjesa tjetër. IQR është dallimi Q3 − Q1. Për të gjetur "
    "vendimet që vonohen shumë përdorim kufirin Q3 + 1,5 × IQR.",
    "Indeksi Jaccard": "Sa ngjajnë dy lista tenderësh? Nëse të dyja listat "
    "së bashku përmbajnë 10 tenderë të ndryshëm dhe 4 ndodhen në të dyja, indeksi është 4/10 = "
    "0,4.",
    "Korrelacioni i Spearmanit": "Sa ngjajnë dy renditje? Vlera 1 tregon renditje të "
    "njëjtë, ndërsa −1 tregon renditje krejtësisht të kundërt.",
    "ECE (Expected Calibration Error)": "Krahason parashikimet e modelit me atë që ndodhi. "
    "Për shembull, ndër tenderët që modeli i vlerëson afër 20%, sa për qind kanë vërtet "
    "ankesë? Sa më i vogël dallimi mesatar, aq më afër zeros është ECE.",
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
        st.markdown("**Si doli modeli i ankesave në vitin 2025?**")
        st.write(
            f"Krahasuam {fmt_number(cells['population'])} tenderë me regjistrin e OSHP-së. "
            f"Nga këta, {fmt_number(tp + fn)} kishin të paktën një ankesë. "
            f"Me pragun fillestar, modeli përzgjodhi {fmt_number(tp + fp)} tenderë."
        )
        st.markdown(
            f"**Precision · {_percent(cells['registered_review_precision'])}**  \n"
            f"Nga {fmt_number(tp + fp)} tenderët në listë, **{fmt_number(tp)} kishin ankesë**. "
            f"Për {fmt_number(fp)} të tjerët nuk gjetëm ankesë në regjistër."
        )
        st.markdown(
            f"**Recall · {_percent(cells['registered_review_recall'])}**  \n"
            f"Nga {fmt_number(tp + fn)} tenderët me ankesë, **{fmt_number(tp)} hynë në listë**. "
            f"Jashtë saj mbetën {fmt_number(fn)} tenderë me ankesë."
        )
        st.markdown(
            f"**Accuracy · {_percent(cells['accuracy'], 2)}**  \n"
            f"Modeli klasifikoi saktë **{fmt_number(tp + tn)} tenderë**. "
            f"Përzgjodhi {fmt_number(tp)} tenderë me ankesë dhe la jashtë {fmt_number(tn)} pa "
            "ankesë."
        )
        st.info(
            "Pse del saktësia kaq e lartë? Shumica e tenderëve nuk kishin ankesë. "
            "Edhe po ta linim listën bosh, saktësia do të ishte "
            f"{_percent(cells['accuracy_without_selection'], 2)}. "
            "Për të ditur sa raste me ankesë gjetëm, shohim recall."
        )
        st.caption(
            "Ankesa nuk dëshmon shkelje. Kjo matje tregon sa përputhet lista me regjistrin e "
            "OSHP-së."
        )


def _signal_block(key: str) -> None:
    text = signal_text(key, manifest)
    count = fmt_number(manifest["counts"][key]["tenders"])
    with st.expander(f"{text['name']} · {count} tenderë"):
        st.write(text["what"])
        st.markdown(f"**Pse ka rëndësi?**  \n{text['why']}")
        st.markdown(f"**Çfarë të kontrolloni?**  \n{text['check']}")
        st.markdown(f"**Çfarë nuk tregon sinjali?**  \n{text['limit']}")
        if text.get("method"):
            st.markdown(f"**Si e llogaritëm këtë sinjal?**  \n{text['method']}")
        st.caption(sources_markdown(key))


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
    st.markdown(f"#### Flamujt e kuq ({len(red)})")
    for key in red:
        _signal_block(key)
    st.markdown(f"#### Sinjalet nga modelet ({len(statistical)})")
    for key in statistical:
        _signal_block(key)


query = (
    st.text_input(
        "Kërko një term",
        placeholder="p.sh. ofertues, score, threshold, precision, recall",
        help="Kërkojmë në emrat e termave dhe në shpjegimet e tyre.",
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
    if query in {"accuracy", "saktësia", "precision", "precizioni", "recall", "mbulimi"}:
        _measured_example()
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
            "Hapni një sinjal për të parë pse u shënua tenderi dhe çfarë të kontrolloni. "
            "**Flamujt e kuq** bazohen në rregulla të publikuara. **Sinjalet statistikore** "
            "vijnë nga modelet. Asnjëri nuk dëshmon shkelje."
        )
        _signals_section()

        st.subheader("Ngjyrat në faqen «Sinjalet për shqyrtim (në hollësi)»")
        st.caption(
            "Ngjyra ndihmon të zgjidhni cilën dosje të hapni më parë. Ajo varet nga "
            "rregullat që plotëson tenderi dhe nga pikët e kombinuara. "
            "Te «Anomalitë» shihni llojin dhe numrin e sinjaleve për secilin tender."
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
                "Nuk ka sinjale të dukshme. Ende mund të ketë probleme.",
            ),
        ]
        for example, explanation in examples:
            band = contract_severity(example)
            st.markdown(f"{band['emoji']} **{band['label']}** — {explanation}")

        with st.expander("Rregullat e pikëve në analizën e hollësishme"):
            st.caption(
                "Këto rregulla japin pikë në analizën e hollësishme. Faqja «Anomalitë» "
                "i llogarit flamujt e kuq veçmas."
            )
            for _, (title, detail, _) in sorted(
                FLAG_NARRATIVE.items(), key=lambda item: -item[1][2]
            ):
                st.markdown(f"**{title}**  \n{detail}")

        st.subheader("Si mund të lexohet një rast me vetëm një ofertues?")
        st.markdown(
            "Marrim një procedurë të hapur me vlerë të parashikuar **100 000 €**. "
            "Ka vetëm **një ofertues**. Vendimi për dhënien e kontratës shënon **99 000 €**. "
            "Dallimi është 1%, pra brenda kufirit prej 2%. Te «Anomalitë» ky tender merr "
            "flamurin «Një ofertues, çmim afër vlerës së parashikuar»."
        )
        st.markdown(
            "**Çfarë të kontrolloni?** A patën kompanitë kohë të mjaftueshme për ofertat? "
            "Sa kompani në treg i plotësojnë kërkesat e këtij tenderi?"
        )
        with st.expander("Sa pikë jep ky rast në analizën e hollësishme?"):
            st.markdown(
                "Këtu mjafton të ketë një ofertues në procedurë të hapur, pavarësisht nga çmimi. "
                "Ky rregull jep **0,375 pikë** (0,75 ÷ 2). Vetëm ky rregull nuk mjafton për të "
                "arritur pragun 0,5. Pjesëtimin me 2 e zgjodhëm për ta paraqitur rezultatin "
                "në shkallën 0–1. Kontrolli i dallimit mes vlerave shton **0 pikë**."
            )
            st.caption(
                "Edhe kur shuma në vendime e tejkalon parashikimin, duhen kontrolluar lotet "
                "dhe çfarë përfshin secila shumë. Nga vendimet nuk dimë sa u pagua."
            )
        st.warning(DATA_LIMITATION_BIDS)

    with tab_analysis:
        _measured_example()
        st.subheader("Si funksionojnë modelet?")
        _show(ANALYSIS_TERMS)
        if families:
            with st.expander("Cilat modele kërkojnë tenderë të pazakontë?"):
                st.markdown("\n".join(f"- {model_label(family)}" for family in families))
        st.subheader("Si i matim rezultatet?")
        _show(EVALUATION_TERMS)

    with tab_values:
        st.subheader("Si t’i lexoni shifrat në tabelë")
        c1, c2, c3 = st.columns(3)
        c1.markdown(
            "**Kur shfaqet shenja «—»?**\n\nKur vlera mungon ose nuk mund të llogaritet. "
            "Nëse numri i ofertuesve është **0**, në burim janë regjistruar zero ofertues."
        )
        c2.markdown(
            "**Mesatarja apo mediana?**\n\nTre tenderë vlejnë 10, 20 dhe 90 mijë euro. "
            "Mesatarja është 40 mijë euro. Mediana është vlera në mes, pra 20 mijë euro."
        )
        c3.markdown(
            "**Cilët tenderë numërojmë?**\n\nNga 10 tenderë, për 8 e dimë numrin e ofertuesve. "
            "Dy patën vetëm një ofertues. Përqindja është 2 nga 8, pra **25%**."
        )
        st.markdown(
            "**Percentili** tregon vendin në renditje. Te percentili 95, tenderi ka më shumë "
            "pikë se rreth 95% e tenderëve. Kjo nuk tregon sa gjasa ka për shkelje. "
            "Kur vendosni filtra, pikët mbeten të njëjta."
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
                    f"Kur **high_confidence** ka vlerën «True», të paktën **{minimum_agreement} "
                    f"nga {len(families)} modele** e renditin tenderin në "
                    f"**{_percent(1 - flag_quantile, 0)}** të rasteve më të pazakonta. "
                    "Kjo fushë tregon sa modele pajtohen. Nuk vlerëson gjasat për shkelje."
                )

    with tab_sources:
        st.subheader("Nga vijnë termat")
        st.markdown(
            "**Prokurimi publik.** Termat ndjekin tekstin shqip të "
            f"[Ligjit për Prokurimin Publik, Nr. 04/L-042]({SOURCES['lpp']['url']}) dhe të "
            f"[Rregullores së KRPP-së Nr. 001/2022]({SOURCES['krpp_regulation']['url']})."
        )
        st.markdown(
            "Platforma e-Prokurimi i publikon veçmas **B08 — Njoftimin për dhënien e "
            "kontratës** dhe **B52 — Njoftimin për nënshkrimin e kontratës** "
            "([shembull në platformën e-Prokurimi](https://e-prokurimi.rks-gov.net/SPIN_PROD/application/ipn/DocumentManagement/DokumentPodaciFrm.aspx?id=2577669)). "
            "Në panel shohim vendimet për dhënien e kontratës. Nga këto vendime nuk "
            "mund të konfirmojmë nëse palët e nënshkruan kontratën."
        )
        st.markdown(
            "**Statistika.** «Mesatarja», «mediana» dhe shkurtesa «p.p.» për pikët e "
            "përqindjes përdoren edhe në publikimet e Bankës Qendrore të Kosovës, "
            "[Raporti i Stabilitetit Financiar, nr. 21](https://bqk-kos.org/wp-content/uploads/2025/08/BQK_FSR_21.pdf) "
            "dhe [Vlerësimi Tremujor Ekonomik, TM4 2025](https://bqk-kos.org/wp-content/uploads/2026/04/BQK_VTE_TM4_2025.pdf)."
        )
        st.markdown(
            "**Machine learning.** Për termat në shqip konsultuam "
            "programin e lëndës "
            "[Mësimi Makinerik (FIEK, Universiteti i Prishtinës)](https://fiek.uni-pr.edu/desk/inc/media/BB0C5A0F-4D25-4099-9274-C7D71E7E3A82.pdf), "
            "dy punime masteri të FSHMN-së së Universitetit të Prishtinës "
            "([2024](https://fshmn.uni-pr.edu/desk/inc/media/E75E4D77-12D7-493F-B4FC-CD4DCFF1B811.pdf), "
            "[2026](https://fshmn.uni-pr.edu/desk/inc/media/58B4422A-D120-4F28-BFA7-DF0D25662862.pdf)) "
            "dhe programin e lëndës "
            "[Mësimi i makinës (Universiteti i Prizrenit)](https://fshk.uni-prizren.com/wp-content/uploads/2023/08/Mesimi_i_makines.pdf). "
            "Në panel i ruajmë termat teknikë në anglisht që t’i gjeni edhe në kod e në "
            "dokumentacion."
        )
        st.subheader("Si i shkruajmë numrat dhe datat?")
        st.markdown(
            "Te **8 524,50 €**, hapësira ndan mijëshet dhe presja ndan centët. "
            "Data **05.04.2025** lexohet 5 prill 2025."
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
