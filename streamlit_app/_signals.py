"""Plain-language texts and helpers for the guided anomaly page and the home page."""

from __future__ import annotations

import re
import unicodedata

import pandas as pd
import streamlit as st
from _charts import NBSP, fmt_eur_exact, fmt_number

from procurement_review.anomaly_overview import (
    COUNT_FACTS,
    RED_FLAGS,
    SIGNALS,
    load_anomaly_overview,
)
from procurement_review.red_flags import FLAG_SOURCES, SOURCES
from thesis import paths

ALL = "all"
PAGE = "pages/0_Gjej_anomali.py"
SIGNAL_KEY = "demo_signal"
NO_TITLE = "Tender pa titull"
ORDINAL = {
    2: "e dyta",
    3: "e treta",
    4: "e katërta",
    5: "e pesta",
    6: "e gjashta",
    7: "e shtata",
    8: "e teta",
    9: "e nënta",
    10: "e dhjeta",
}

# name, short name for tables, what it is, why it matters, what to check, what it does not show
SIGNAL_TEXT = {
    "expensive_bid_won": {
        "name": "Fitoi oferta shumë më e shtrenjtë",
        "short": "Fitoi oferta më e shtrenjtë",
        "check": "Raporti i vlerësimit të ofertave: pse nuk u zgjodhën ofertat më të lira dhe "
        "a i plotësonin ato kërkesat e dosjes së tenderit.",
        "limit": "Oferta më e lirë mund të jetë refuzuar me të drejtë, p.sh. për dokumente që "
        "mungojnë ose si ofertë jo-normalisht e ulët. Shumat janë çmimet e ofertave të "
        "publikuara; korrigjimet gjatë vlerësimit dhe pagesat nuk dihen. Të dhënat nuk i kanë "
        "adresat e operatorëve ekonomikë, prandaj nuk shihet nëse fituesi është nga e njëjta "
        "komunë me autoritetin kontraktues. Tenderët që nuk u krahasuan, ose që kanë dallim më "
        "të vogël, nuk e kanë këtë sinjal; mungesa e tij nuk do të thotë se fitoi oferta më e "
        "lirë.",
    },
    "short_period": {
        "name": "Afat shumë i shkurtër për oferta",
        "short": "Afat shumë i shkurtër",
        "what": "Tenderi pranoi oferta për më pak se gjysmën e afatit më të shkurtër që lejon "
        "ligji: 10 ditë për procedurën e hapur (15 për kontratat me vlerë të madhe), edhe kur "
        "afati shkurtohet për urgjencë, dhe 5 ditë për kuotimin e çmimeve. Shënohen vetëm "
        "tenderët me të paktën një ofertë ose me vendim për dhënien e kontratës.",
        "check": "Njoftimi zyrtar: data e dërgimit dhe e publikimit, afati për dorëzimin e "
        "ofertave, njoftimet e korrigjimit dhe arsyetimi i urgjencës.",
        "limit": "Ligji e numëron afatin nga dita e dërgimit të njoftimit, kurse të dhënat nga "
        "dita e publikimit, zakonisht 1–3 ditë më vonë; prandaj shënohen vetëm rastet nën "
        "gjysmën e minimumit. Data e fillimit mund të jetë e një njoftimi të korrigjuar. "
        "Afatet më të shkurtra se një ditë nuk shënohen, sepse zakonisht janë gabim në datë.",
    },
    "far_above_estimate": {
        "name": "Kontratë shumë mbi vlerën e parashikuar",
        "short": "Shumë mbi vlerën e parashikuar",
        "what": "Vlera sipas vendimit për dhënien e kontratës është të paktën 30% dhe të paktën "
        "10\u00a0000\u00a0€ më e lartë se vlera e parashikuar, aty ku të dyja vlerat janë të "
        "krahasueshme.",
        "why": "Autoriteti kontraktues e cakton vlerën e parashikuar para tenderit dhe e "
        "mbështet me buxhet. Ligji e lejon përfundimin e aktivitetit të prokurimit kur të "
        "gjitha ofertat e përgjegjshme e tejkalojnë buxhetin (neni 62), prandaj një kontratë "
        "shumë mbi këtë vlerë kërkon arsyetim.",
        "check": "Arsyetimi i autoritetit kontraktues për tejkalimin, a u rrit buxheti dhe si "
        "u caktua vlera e parashikuar.",
        "limit": "Vlera e parashikuar mund të jetë caktuar shumë e ulët ose sipas çmimeve të "
        "vjetruara. Vlera sipas vendimit nuk tregon sa është paguar.",
    },
    "no_public_call": {
        "name": "Kontratë e madhe pa thirrje publike",
        "short": "Pa thirrje publike",
        "what": "Kontratë me vlerë të madhe (të paktën 125\u00a0000\u00a0€ për furnizime dhe shërbime, "
        "500\u00a0000\u00a0€ për punë) e dhënë me procedurë të negociuar pa publikimin e njoftimit të "
        "kontratës.",
        "why": "Pa njoftim publik ofertojnë vetëm operatorët ekonomikë që i fton autoriteti "
        "kontraktues. Ligji e lejon këtë procedurë vetëm në raste të caktuara, p.sh. në "
        "urgjencë të paparashikuar ose kur kontratën mund ta kryejë vetëm një operator "
        "ekonomik.",
        "check": "Arsyetimi i autoritetit kontraktues për përdorimin e procedurës dhe njoftimi "
        "që duhej t’i dërgohej KRPP-së.",
        "limit": "Procedura mund të jetë e ligjshme, p.sh. për pjesë këmbimi të një prodhuesi "
        "të vetëm ose për urgjencë të vërtetë.",
    },
    "late_award": {
        "name": "Vendim shumë i vonuar për dhënien e kontratës",
        "short": "Vendim i vonuar",
        "why": "Vonesa e gjatë mund të tregojë ankesa, rivlerësime ose negociata pas afatit. "
        "Ofertat kanë vlefshmëri të kufizuar (të paktën 90, 60 ose 30 ditë, sipas vlerës së "
        "kontratës), prandaj një vendim shumë i vonuar kërkon zgjatjen e saj.",
        "check": "Historia e procedurës te njoftimi zyrtar: ankesat, vendimet e OSHP-së, "
        "zgjatja e vlefshmërisë së ofertave dhe rivlerësimet.",
        "limit": "Vonesa mund të vijë nga një ankesë e ligjshme ose nga një vendim i OSHP-së "
        "për rivlerësim; kur regjistri i OSHP-së ka ankesa për tenderin, faqja e thotë. Data e "
        "vendimit në të dhëna mund të jetë data e publikimit të tij. Vonesa nuk matet për "
        "procedurat pa afat të publikuar për dorëzimin e ofertave (procedura për vlerë "
        "minimale, procedura e negociuar pa publikimin e njoftimit të kontratës, mini-tenderët "
        "e kontratave publike kornizë), as për tenderët me data të gabuara (afati mbaron para "
        "se të fillojë).",
    },
    "one_bidder_at_estimate": {
        "name": "Një ofertues, çmim afër vlerës së parashikuar",
        "short": "Një ofertues",
        "what": "Procedurë e hapur në të cilën ofertoi vetëm një operator ekonomik dhe kontrata "
        "u dha me çmim brenda 2% të vlerës së parashikuar.",
        "check": "Kërkesat e kualifikimit, afati për dorëzimin e ofertave dhe arsyeja pse nuk "
        "pati ofertë tjetër.",
        "limit": "Në një treg të specializuar mund të ketë vetëm një ofertues të kualifikuar.",
    },
    "split_below_threshold": {
        "name": "Tenderë të ngjashëm pak nën pragun ligjor",
        "short": "Ndarje e mundshme",
        "what": "I njëjti autoritet kontraktues shpalli brenda 90 ditëve dy ose më shumë "
        "tenderë me tituj të ngjashëm, secili me vlerë të parashikuar deri në 2% nën të njëjtin "
        "prag ligjor (10\u00a0000\u00a0€, 125\u00a0000\u00a0€ ose 500\u00a0000\u00a0€). Numërohen vetëm tenderët me vendim "
        "për dhënien e kontratës.",
        "why": "Ligji e ndalon ndarjen e kërkesave të prokurimit për t’iu shmangur procedurave "
        "që kërkohen mbi prag. Nga 10 000 € e lart nuk lejohet kuotimi i çmimeve, por kërkohet "
        "procedurë e hapur ose e kufizuar; nga 125\u00a0000\u00a0€ (500\u00a0000\u00a0€ për punë) vlejnë rregullat "
        "më të rrepta për kontratat me vlerë të madhe.",
        "check": "Plani i prokurimit të autoritetit kontraktues: a ishte e njëjta nevojë që "
        "mund të blihej me një tender të vetëm.",
        "limit": "Blerjet e përsëritura mund të jenë të ligjshme, p.sh. kur nevoja lind në "
        "kohë të ndryshme. Ngjashmëria vlerësohet nga fjalët e titullit, sepse të dhënat nuk "
        "i kanë kodet e artikujve.",
    },
    "identical_bids": {
        "name": "Oferta me çmim identik",
        "short": "Çmime identike",
        "what": "Dy ose më shumë ofertues dhanë saktësisht të njëjtin çmim, të paktën 10\u00a0000\u00a0€, "
        "për të njëjtin lot, sipas ofertave të publikuara nga KRPP-ja.",
        "check": "Ofertat e operatorëve ekonomikë me çmim të njëjtë: a ka lidhje ndërmjet tyre "
        "dhe si u zgjodh fituesi.",
        "limit": "Çmimet mund të përputhen me të drejtë kur kostoja caktohet nga ligji, p.sh. "
        "paga minimale te shërbimet e sigurimit dhe të pastrimit, ose nga tarifa të njohura. "
        "Mbulohen vetëm tenderët me oferta të shkarkuara (2023–2026, vlerë e parashikuar të "
        "paktën 100\u00a0000\u00a0€).",
    },
    "buyer_concentration": {
        "name": "Një operator ekonomik me pjesën më të madhe të kontratave",
        "short": "Përqendrim te një operator",
        "what": "Fituesi i këtij tenderi mori më shumë se 40% të vlerës së kontratave të "
        "autoritetit kontraktues në vitin e vendimit, edhe pa kontratën e tij më të madhe të "
        "atij viti. Shënohen autoritetet kontraktuese me të paktën 5 tenderë me fitues në atë "
        "vit dhe fituesit me të paktën 2 prej tyre.",
        "why": "Kur një operator ekonomik merr pjesën më të madhe të kontratave të një "
        "autoriteti kontraktues, konkurrenca mund të jetë e kufizuar ose kërkesat mund të jenë "
        "përshtatur për të.",
        "check": "Tenderët e tjerë të autoritetit kontraktues me këtë fitues: numri i "
        "ofertuesve, kërkesat e kualifikimit dhe a u ndanë kontratat.",
        "limit": "Te autoritetet kontraktuese të vogla ose në tregje të specializuara një "
        "operator ekonomik mund të mbizotërojë me të drejtë. Fituesi nuk përmendet me emër në "
        "listë.",
    },
    "likely_complaint": {
        "name": "Gjasë e lartë për ankesë (model)",
        "short": "Gjasë për ankesë",
        "what": "Modeli i mbikëqyrur (CatBoost) vlerëson sa i ngjashëm është tenderi me tenderët "
        "e mëparshëm për të cilët është regjistruar ankesë në Organin Shqyrtues të Prokurimit "
        "(OSHP). Në listë janë tenderët me vlerësimin më të lartë.",
        "check": "Regjistri i ankesave në OSHP: a ka ankesë për këtë tender dhe si përfundoi.",
        "limit": "Ankesa nuk është konstatim shkeljeje, dhe modeli mëson nga ankesat e "
        "ofertuesve që nuk fituan. Modeli është trajnuar me tenderët e viteve 2020–2024; për "
        "ato vite lista përfshin edhe tenderë me të cilët modeli është trajnuar. Vetëm viti "
        "2025 është matur jashtë trajnimit; as ai nuk është test i paprekur, sepse rezultatet e "
        "tij ishin parë para se të zgjidhej pragu.",
    },
    "unusual_for_models": {
        "name": "I pazakontë sipas modeleve të pambikëqyrura",
        "short": "I pazakontë (modele)",
        "why": "Tenderi dallon statistikisht nga të tjerët për nga vlera, numri i loteve, numri "
        "i ofertuesve ose të dhënat që mungojnë.",
        "check": "Krahasoni vlerën, numrin e ofertuesve dhe të dhënat që mungojnë me tenderët e "
        "ngjashëm. Analiza e hollësishme tregon cilat veçori dallojnë.",
        "limit": "Ky sinjal nuk është vlerësuar me rezultate të jashtme; shpesh pasqyron "
        "madhësinë e tenderit ose të dhëna të paplota. Një vlerë shumë e lartë mund të jetë "
        "gabim regjistrimi.",
    },
}
ALL_TEXT = {
    "name": "Të gjitha sinjalet",
    "what": "Tenderët me të paktën një flamur të kuq ose sinjal statistikor. Në krye janë "
    "tenderët me më shumë flamuj të kuq, pastaj ata me më shumë sinjale dhe me vlerën e "
    "parashikuar më të lartë.",
    "why": "Një tender që shfaqet në disa lista është pikënisje e arsyeshme për shqyrtim. "
    "Listat nuk janë plotësisht të pavarura: disa sinjale mbështeten në të njëjtat fakte, "
    "p.sh. në vlerën ose në numrin e ofertuesve.",
    "check": "Hapni tenderin dhe lexoni secilin sinjal veç e veç.",
    "limit": "Numri i sinjaleve shërben vetëm për renditje; nuk është vlerësim i rrezikut.",
}
NO_PUBLISHED_RULE = (
    "Nuk mbështetet në një rregull të publikuar nga autoritetet; është renditje statistikore "
    "e këtij projekti."
)
NOT_IN_REGISTER = (
    " Regjistri i OSHP-së i përdorur në këtë projekt nuk e mbulon këtë tender (kryesisht "
    "tenderët e viteve 2016–2019)."
)
PROCEDURE_NAMES = {
    "standard_open": "procedurën e hapur",
    "price_quotation": "kuotimin e çmimeve",
    "minimum_value": "procedurën për vlerë minimale",
    "negotiated_without_notice": "procedurën e negociuar pa publikimin e njoftimit të kontratës",
    "negotiated_with_notice": "procedurën konkurruese me negociata",
    "restricted": "procedurën e kufizuar",
    "framework_mini_tender": "mini-tenderët e kontratave publike kornizë",
    "design_contest": "konkursin e projektimit",
}
# Column names of the downloaded list: identity first, then the signals, then the facts.
EXPORT_IDENTITY = {
    "ocid": "Identifikuesi i tenderit (OCID)",
    "title": "Titulli i tenderit",
    "procuring_entity_name": "Autoriteti kontraktues",
    "year": "Viti i publikimit",
    "estimated_value_eur": "Vlera e parashikuar (€)",
    "awarded_eur": "Vlera sipas vendimit (€)",
    "red_flags": "Flamuj të kuq",
    "signals": "Numri i sinjaleve",
}
EXPORT_FACTS = {
    "price_share": "Vlera sipas vendimit (pjesë e vlerës së parashikuar)",
    "excess_eur": "Tejkalimi i vlerës së parashikuar (€)",
    "num_bidders": "Numri i ofertuesve",
    "suppliers": "Numri i fituesve",
    "complaints_registered": "Ankesa në regjistrin e OSHP-së",
    "open_days": "Afati për dorëzimin e ofertave (ditë)",
    "legal_days": "Afati i zakonshëm sipas ligjit (ditë)",
    "shortest_legal_days": "Afati më i shkurtër sipas ligjit (ditë)",
    "days_to_award": "Vendimi pas afatit (ditë)",
    "award_fence_days": "Kufiri i vonesave të zakonshme (ditë)",
    "typical_award_days": "Vonesa mediane e procedurës (ditë)",
    "split_group": "Grupi i tenderëve të ngjashëm",
    "split_group_size": "Tenderë në grup",
    "split_group_days": "Ditët që i mbulon grupi",
    "split_group_value_eur": "Vlera e parashikuar e grupit (€)",
    "split_threshold_eur": "Pragu ligjor (€)",
    "concentration_share": "Pjesa e fituesit te autoriteti kontraktues (pjesë)",
    "concentration_share_without_largest": "Pjesa e fituesit pa kontratën më të madhe (pjesë)",
    "concentration_year": "Viti i përqendrimit",
    "concentration_supplier_tenders": "Tenderë të fituesit në atë vit",
    "concentration_buyer_tenders": "Tenderë me fitues të autoritetit kontraktues në atë vit",
    "complaint_score": "Vlerësimi i modelit të ankesave (0–1)",
    "models_agreeing": "Modele të pambikëqyrura që përputhen",
    "bids_compared": "Oferta të krahasuara",
    "lots_compared": "Lote të krahasuara",
    "lowest_bid_eur": "Oferta më e lirë (€)",
    "second_lowest_bid_eur": "Oferta e dytë më e lirë (€)",
    "winning_bid_eur": "Oferta fituese (€)",
    "winner_rank": "Renditja e ofertës fituese sipas çmimit",
    "bid_difference_eur": "Dallimi mbi ofertën më të lirë (€)",
    "bid_difference_share": "Dallimi mbi ofertën më të lirë (pjesë)",
    "lowest_bid_vs_estimate": "Oferta më e lirë (pjesë e vlerës së parashikuar)",
    "bids_mean_eur": "Mesatarja e ofertave të krahasuara (€)",
    "bids_left_out": "Oferta të papërfshira në krahasim",
    "lowest_abnormally_low": "Oferta më e lirë jo-normalisht e ulët sipas testit të KRPP-së",
    "winner_wins_at_buyer": "Tenderë të fituar nga fituesi te ky autoritet kontraktues",
    "buyer_awarded_tenders": "Tenderë me fitues të këtij autoriteti kontraktues",
    "identical_price_lots": "Lote me çmime identike",
    "identical_price_eur": "Çmimi identik (€)",
    "identical_price_bidders": "Ofertues me çmim identik",
    "notice_url": "Lidhja te njoftimi zyrtar",
}
YES_NO = {True: "po", False: "jo"}

# Sort order of each list (columns, ascending flags) and how the page describes it.
ORDER = {
    ALL: (
        ["red_flags", "signals", "estimated_value_eur"],
        [False, False, False],
        "sipas numrit të flamujve të kuq, pastaj të sinjaleve dhe të vlerës së parashikuar",
    ),
    "expensive_bid_won": (
        ["bid_difference_eur"],
        [False],
        "sipas dallimit në euro mbi ofertën më të lirë, nga më i madhi",
    ),
    "short_period": (
        ["estimated_value_eur", "open_days"],
        [False, True],
        "sipas vlerës së parashikuar, nga më e larta",
    ),
    "far_above_estimate": (
        ["excess_eur"],
        [False],
        "sipas tejkalimit në euro, nga më i madhi",
    ),
    "no_public_call": (
        ["estimated_value_eur"],
        [False],
        "sipas vlerës së parashikuar, nga më e larta",
    ),
    "late_award": (
        ["complaints_registered", "estimated_value_eur"],
        [True, False],
        "tenderët pa ankesë në OSHP në krye, pastaj sipas vlerës së parashikuar; në fund janë "
        "tenderët që regjistri i OSHP-së nuk i mbulon",
    ),
    "one_bidder_at_estimate": (
        ["estimated_value_eur"],
        [False],
        "sipas vlerës së parashikuar, nga më e larta",
    ),
    "split_below_threshold": (
        ["split_group_size", "split_group_value_eur", "split_group"],
        [False, False, True],
        "sipas numrit të tenderëve në grup, pastaj sipas vlerës së grupit",
    ),
    "identical_bids": (
        ["identical_price_eur"],
        [False],
        "sipas çmimit identik, nga më i larti",
    ),
    "buyer_concentration": (
        ["estimated_value_eur"],
        [False],
        "sipas vlerës së parashikuar, nga më e larta",
    ),
    "likely_complaint": (
        ["complaint_score"],
        [False],
        "sipas vlerësimit të modelit, nga më i larti",
    ),
    "unusual_for_models": (
        ["models_agreeing", "estimated_value_eur"],
        [False, False],
        "sipas numrit të modeleve që përputhen, pastaj sipas vlerës së parashikuar",
    ),
}


@st.cache_data(show_spinner=False)
def _overview(stamp: str) -> tuple[dict, pd.DataFrame]:
    """Bound to the dataset by the loader; the argument only keys the cache."""
    try:
        return load_anomaly_overview(
            paths.MODELS / "anomaly_overview", paths.GOLD_TENDERS, paths.SILVER_AWARDS
        )
    except ValueError:
        # A damaged table removes the guided start; it must not stop the home page.
        return {}, pd.DataFrame()


def overview() -> tuple[dict, pd.DataFrame]:
    """The flagged tenders and their manifest; empty when they do not match the dataset."""
    folder = paths.MODELS / "anomaly_overview"
    files = (
        paths.GOLD_TENDERS,
        paths.SILVER_AWARDS,
        folder / "manifest.json",
        folder / "tenders.csv",
    )
    stamp = ":".join(str(f.stat().st_mtime_ns) if f.is_file() else "0" for f in files)
    return _overview(stamp)


def signal_text(key: str, manifest: dict) -> dict:
    """Texts of one signal with the figures of this dataset filled in."""
    if key == ALL:
        text = dict(ALL_TEXT)
        counts = manifest["counts"]
        listed, flagged = counts["any"]["tenders"], counts["any_red_flag"]["tenders"]
        text["what"] = (
            f"{fmt_number(listed)} tenderë me të paktën një flamur të kuq ose sinjal "
            f"statistikor: {fmt_number(flagged)} kanë flamur të kuq, ndërsa "
            f"{fmt_number(listed - flagged)} kanë vetëm sinjal statistikor. Në krye janë "
            "tenderët me më shumë flamuj të kuq, pastaj ata me më shumë sinjale dhe me vlerën "
            "e parashikuar më të lartë."
        )
        return text
    text = dict(SIGNAL_TEXT[key])
    evidence = manifest["evidence"]
    if key == "one_bidder_at_estimate":
        text["why"] = (
            "Kur nuk ka ofertë tjetër, çmimi nuk krahasohet me asnjë ofertë. Te punët, çmimi "
            "tipik i kontratës është "
            f"{fmt_number(100 * evidence['works_price_share_one_bidder'])}% e vlerës së "
            "parashikuar kur ka një ofertues dhe "
            f"{fmt_number(100 * evidence['works_price_share_six_or_more'])}% kur ka gjashtë ose "
            "më shumë."
        )
    elif key == "short_period":
        text["why"] = (
            "Afati i shkurtër u lë operatorëve ekonomikë pak kohë për të përgatitur ofertë dhe "
            "e ul konkurrencën; shpesh mbetet vetëm një ofertues. Ligji e lejon shkurtimin e "
            "afatit vetëm me arsyetim të urgjencës, dhe jo nën minimumin e afatit të "
            "përshpejtuar."
        )
    elif key == "late_award":
        fence = evidence["award_fences"]["standard_open"]
        text["what"] = (
            "Vendimi për dhënien e kontratës u mor shumë më vonë se zakonisht pas afatit për "
            "dorëzimin e ofertave, për atë lloj procedure. Te procedura e hapur vendimi merret "
            f"zakonisht pas {fmt_number(fence['median_days'])} ditësh (mediana), kurse kufiri i "
            f"vonesave të zakonshme është {fmt_number(fence['fence_days'])} ditë. Shënohen "
            "vetëm tenderët me vlerë të parashikuar të paktën 10\u00a0000\u00a0€."
        )
    elif key == "likely_complaint":
        measured = evidence["complaint_list_2025"]
        text["why"] = (
            f"Në vitin 2025 modeli përzgjodhi {fmt_number(measured['selected'])} tenderë; "
            f"{fmt_number(measured['with_complaint'])} prej tyre "
            f"({fmt_number(100 * measured['share_with_complaint'])}%) kishin ankesë të "
            "regjistruar në OSHP, ndërsa ndër të gjithë tenderët e atij viti ankesë kishin "
            f"{fmt_number(100 * measured['share_of_all_tenders_with_complaint'])}%."
        )
    elif key in ("expensive_bid_won", "identical_bids"):
        bids = evidence["bid_comparison"]
        if key == "identical_bids":
            text["why"] = (
                "Sipas OECD-së dhe Open Contracting Partnership, çmimet identike janë shenjë "
                "paralajmëruese e një marrëveshjeje të mundshme ndërmjet ofertuesve. Nga "
                f"{fmt_number(bids['population'])} tenderë me oferta të shkarkuara, "
                f"{fmt_number(bids['tenders_with_identical_prices'])} kanë çmime identike."
            )
        else:
            text["what"] = (
                "Kontrata iu dha një oferte që ishte të paktën "
                f"{fmt_number(100 * bids['share_at_least'])}% dhe të paktën "
                f"{fmt_number(bids['eur_at_least'])}{NBSP}€ më e shtrenjtë se oferta më e lirë e të "
                "njëjtit tender ose lot. Krahasimi bëhet me ofertat e publikuara nga KRPP-ja, "
                "vetëm për tenderët me kriterin «tenderi i përgjegjshëm me çmimin më të ulët» "
                "të viteve 2023–2026, me vlerë të parashikuar të paktën 100\u00a0000\u00a0€ dhe me dy ose "
                "më shumë ofertues."
            )
            text["why"] = (
                "Me kriterin «tenderi i përgjegjshëm me çmimin më të ulët» fiton oferta më e "
                "lirë që i plotëson kërkesat e dosjes së tenderit. Kur fiton një ofertë më e "
                "shtrenjtë, ofertat më të lira nuk janë zgjedhur, p.sh. sepse janë refuzuar "
                "gjatë vlerësimit; arsyeja nuk gjendet në të dhëna. Nga "
                f"{fmt_number(bids['population'])} tenderë me oferta të shkarkuara u krahasuan "
                f"{fmt_number(bids['compared'])}; në {fmt_number(bids['winner_not_lowest'])} "
                "prej tyre nuk fitoi oferta më e lirë, dhe në "
                f"{fmt_number(bids['much_more_expensive'])} dallimi e arrin pragun e këtij "
                f"sinjali. Ndër këta {fmt_number(bids['much_more_expensive'])}, sipas testit të "
                "KRPP-së oferta më e lirë ishte jo-normalisht e ulët në "
                f"{fmt_number(bids['listed_lowest_abnormally_low'])}, nuk ishte e tillë në "
                f"{fmt_number(bids['listed_lowest_not_abnormally_low'])}, kurse në "
                f"{fmt_number(bids['listed_fewer_than_three_bids'])} testi nuk zbatohet, sepse "
                "u krahasuan më pak se tri oferta."
            )
    elif key == "unusual_for_models":
        text["what"] = (
            f"Të paktën {manifest['models_needed']} nga {len(manifest['detector_families'])} "
            "modele të pambikëqyrura (algoritme që mësojnë pa etiketa) e rendisin tenderin "
            "ndër më të pazakontët në bashkësinë e të dhënave."
        )
    return text


def sources_markdown(key: str) -> str:
    """The published sources of a red flag as links, or a note for a statistical signal."""
    if key == ALL:
        return ""
    if key not in FLAG_SOURCES:
        return NO_PUBLISHED_RULE
    return " · ".join(
        f"[{SOURCES[source]['label']}]({SOURCES[source]['url']}), {where}"
        for source, where in FLAG_SOURCES[key]
    )


def is_red_flag(key: str) -> bool:
    return key in RED_FLAGS


def _bidders(count: object) -> str:
    if pd.isna(count):
        return "Numri i ofertuesve nuk është publikuar."
    if int(count) == 1:
        return "Ofertoi vetëm një operator ekonomik."
    return f"Ofertuan {fmt_number(count)} operatorë ekonomikë."


def _percent(share: float, digits: int = 0) -> str:
    return f"{fmt_number(100 * share, digits)}%"


def reasons(row: pd.Series, manifest: dict) -> list[tuple[str, str]]:
    """The signals of one tender as (signal, sentence with the tender's own figures)."""
    out = []
    if row.get("expensive_bid_won", False):
        out.append(("expensive_bid_won", bid_sentence(row)))
    if row.get("short_period", False):
        quotation = row.get("procedure_subtype") == "price_quotation"
        legal = (
            "ligji kërkon të paktën 5 ditë për kuotimin e çmimeve"
            if quotation
            else f"ligji kërkon të paktën {fmt_number(row['shortest_legal_days'])} ditë edhe "
            f"kur afati shkurtohet për urgjencë, dhe {fmt_number(row['legal_days'])} ditë si "
            "afat i zakonshëm"
        )
        out.append(
            (
                "short_period",
                f"Tenderi pranoi oferta për {fmt_number(row['open_days'], 1)} ditë, ndërsa "
                f"{legal}. {_bidders(row['num_bidders'])}",
            )
        )
    if row.get("far_above_estimate", False):
        out.append(
            (
                "far_above_estimate",
                f"Vlera sipas vendimit është {fmt_eur_exact(row['awarded_eur'])} kundrejt "
                f"{fmt_eur_exact(row['estimated_value_eur'])} të parashikuara: "
                f"{_percent(row['price_share'] - 1, 1)} ({fmt_eur_exact(row['excess_eur'])}) më "
                "shumë.",
            )
        )
    if row.get("no_public_call", False):
        awarded = (
            f"vlera sipas vendimit është {fmt_eur_exact(row['awarded_eur'])}"
            if pd.notna(row["awarded_eur"])
            else "vendimi për dhënien e kontratës nuk është publikuar"
        )
        out.append(
            (
                "no_public_call",
                "Kontrata u dha me procedurë të negociuar pa publikimin e njoftimit të "
                "kontratës. Vlera e parashikuar është "
                f"{fmt_eur_exact(row['estimated_value_eur'])} dhe {awarded}. "
                f"{_bidders(row['num_bidders'])}",
            )
        )
    if row.get("late_award", False):
        procedure = PROCEDURE_NAMES.get(row.get("procedure_subtype"), "këtë lloj procedure")
        out.append(
            (
                "late_award",
                f"Vendimi u mor {fmt_number(row['days_to_award'])} ditë pas afatit për "
                f"dorëzimin e ofertave. Për {procedure} vendimi merret zakonisht pas "
                f"{fmt_number(row['typical_award_days'])} ditësh, dhe kufiri i vonesave të "
                f"zakonshme është {fmt_number(row['award_fence_days'])} ditë." + _complaints(row),
            )
        )
    if row.get("one_bidder_at_estimate", False):
        out.append(
            (
                "one_bidder_at_estimate",
                "Ofertoi vetëm një operator ekonomik dhe kontrata u dha me çmim prej "
                f"{_percent(row['price_share'], 1)} të vlerës së parashikuar.",
            )
        )
    if row.get("split_below_threshold", False):
        out.append(
            (
                "split_below_threshold",
                f"Ky është një nga {fmt_number(row['split_group_size'])} tenderë me tituj të "
                f"ngjashëm që ky autoritet kontraktues i shpalli brenda "
                f"{fmt_number(row['split_group_days'])} ditëve, secili pak nën pragun ligjor "
                f"prej {fmt_number(row['split_threshold_eur'])}{NBSP}€. Bashkë kanë vlerë të "
                f"parashikuar {fmt_number(round(row['split_group_value_eur']))}{NBSP}€; ky tender "
                f"{fmt_number(round(row['estimated_value_eur']))}{NBSP}€.",
            )
        )
    if row.get("identical_bids", False):
        out.append(("identical_bids", identical_sentence(row)))
    if row.get("buyer_concentration", False):
        several = pd.notna(row.get("suppliers")) and row["suppliers"] > 1
        who = "një nga fituesit e këtij tenderi" if several else "fituesi i këtij tenderi"
        out.append(
            (
                "buyer_concentration",
                f"Në vitin {int(row['concentration_year'])} {who} mori "
                f"{_percent(row['concentration_share'])} të vlerës së kontratave të këtij "
                f"autoriteti kontraktues ({fmt_number(row['concentration_supplier_tenders'])} "
                f"nga {fmt_number(row['concentration_buyer_tenders'])} tenderë me fitues në "
                "atë vit); "
                "pa kontratën e tij më të madhe, pjesa mbetet "
                f"{_percent(row['concentration_share_without_largest'])}.",
            )
        )
    if row.get("likely_complaint", False):
        out.append(
            (
                "likely_complaint",
                "Vlerësimi i modelit të ankesave është "
                f"{fmt_number(row['complaint_score'], 2)} në shkallën 0–1; në listë hyjnë "
                f"tenderët me vlerësim prej {fmt_number(manifest['complaint_cutoff'], 2)} e "
                "lart. Vlerësimi nuk është probabilitet.",
            )
        )
    if row.get("unusual_for_models", False):
        value = (
            f"Vlera e parashikuar është {fmt_eur_exact(row['estimated_value_eur'])}"
            if pd.notna(row["estimated_value_eur"])
            else "Vlera e parashikuar nuk është publikuar"
        )
        bidders = (
            f"numri i ofertuesve është {fmt_number(row['num_bidders'])}"
            if pd.notna(row["num_bidders"])
            else "numri i ofertuesve nuk është publikuar"
        )
        out.append(
            (
                "unusual_for_models",
                f"{fmt_number(row['models_agreeing'])} nga "
                f"{len(manifest['detector_families'])} modele të pambikëqyrura e rendisin "
                f"ndër më të pazakontët. {value} dhe {bidders}.",
            )
        )
    return out


def _complaints(row: pd.Series) -> str:
    count = row.get("complaints_registered")
    if pd.isna(count):
        return NOT_IN_REGISTER
    if int(count) == 0:
        return " Regjistri i OSHP-së nuk ka ankesë për këtë tender."
    return (
        f" Regjistri i OSHP-së ka {fmt_number(count)} "
        f"{'ankesë' if int(count) == 1 else 'ankesa'} për këtë tender, gjë që mund ta "
        "shpjegojë vonesën."
    )


def identical_sentence(row: pd.Series) -> str:
    """Who offered the same price, and how it relates to the winning bid."""
    lots, bidders = int(row["identical_price_lots"]), int(row["identical_price_bidders"])
    where = "në një lot" if lots == 1 else f"në {fmt_number(lots)} lote"
    price = row["identical_price_eur"]
    text = (
        f"{fmt_number(bidders)} ofertues dhanë saktësisht të njëjtin çmim, "
        f"{fmt_eur_exact(price)}; çmime identike ka {where}."
    )
    winning, lots_compared = row.get("winning_bid_eur"), row.get("lots_compared")
    # Only a single compared lot ties the identical price to the winning bid of that lot.
    if pd.notna(winning) and pd.notna(lots_compared) and int(lots_compared) == 1 and lots == 1:
        if abs(winning - price) < 0.01:
            text += " Oferta fituese është një prej tyre."
        elif winning < price:
            text += " Këto oferta humbën; fitoi një ofertë më e lirë."
        else:
            text += " Këto oferta ishin më të lira se oferta fituese."
    return text


def krpp_sentence(row: pd.Series) -> str:
    """The KRPP abnormally-low test of the lowest bid (Regulation 001/2022, Art. 41.3)."""
    test = row.get("lowest_abnormally_low")
    mean, second = row.get("bids_mean_eur"), row.get("second_lowest_bid_eur")
    if pd.isna(test) or pd.isna(mean) or pd.isna(second):
        text = (
            " Testi i KRPP-së për ofertën jo-normalisht të ulët nuk zbatohet, sepse u "
            "krahasuan më pak se tri oferta."
        )
        share = row.get("lowest_bid_vs_estimate")
        if pd.notna(share) and share <= 0.8:
            text += (
                " Sipas udhëzimit të Bankës Botërore për ofertat jo-normalisht të ulëta "
                "(2016), një ofertë 20% ose më shumë nën vlerën e parashikuar duhet sqaruar me "
                "ofertuesin."
            )
        return text
    limits = (
        f"mesatarja e ofertave {fmt_eur_exact(mean)} e pjesëtuar me 1,3 jep "
        f"{fmt_eur_exact(mean / 1.3)}, dhe oferta e dytë e pjesëtuar me 1,1 jep "
        f"{fmt_eur_exact(second / 1.1)}"
    )
    left_out = row.get("bids_left_out")
    basis = (
        " Testi është llogaritur me ofertat e krahasuara, sepse nuk publikohet cilat prej tyre "
        "ishin të përgjegjshme (i plotësonin kërkesat e dosjes së tenderit)"
    )
    if pd.notna(left_out) and int(left_out) == 1:
        basis += "; 1 ofertë me çmim në bazë tjetër (p.sh. çmim për njësi) nuk është përfshirë."
    elif pd.notna(left_out) and int(left_out) > 1:
        basis += (
            f"; {fmt_number(left_out)} oferta me çmim në bazë tjetër (p.sh. çmim për njësi) "
            "nuk janë përfshirë."
        )
    else:
        basis += "."
    rule = (
        " Sipas Rregullores së KRPP-së Nr. 001/2022 (neni 41.3), autoriteti kontraktues kërkon "
        "shpjegim për çmimin kur oferta është më shumë se 30% nën mesataren e ofertave të "
        "përgjegjshme dhe më shumë se 10% nën ofertën e dytë më të ulët, kur janë dorëzuar të "
        "paktën tri oferta; një ofertë e tillë quhet jo-normalisht e ulët. Sipas shembullit të "
        "udhëzuesit të KRPP-së, pragjet llogariten si mesatarja e pjesëtuar me 1,3 dhe oferta e "
        "dytë e pjesëtuar me 1,1."
    )
    if bool(test):
        return (
            f"{rule} Oferta më e lirë ishte nën të dy pragjet ({limits}), pra sipas testit ishte "
            "jo-normalisht e ulët; autoriteti kontraktues duhej t’i kërkonte shpjegim "
            f"ofertuesit dhe, pas shqyrtimit të shpjegimit, mund ta refuzonte me të drejtë.{basis}"
        )
    return (
        f"{rule} Oferta më e lirë nuk ishte nën të dy pragjet ({limits}), pra sipas testit nuk "
        "ishte jo-normalisht e ulët; refuzimi i saj për shkak të çmimit nuk mbështetet nga ky "
        f"test, dhe raporti i vlerësimit duhet ta tregojë arsyen.{basis}"
    )


def bid_sentence(row: pd.Series) -> str:
    """The winning bid against the lowest one, with what helps to judge the gap."""
    lowest = row["lowest_bid_eur"]
    bidders, rank = int(row["bids_compared"]), int(row["winner_rank"])
    place = (
        "më e shtrenjta" if rank == bidders else f"{ORDINAL.get(rank, f'e {rank}-ta')} më e lirë"
    )
    lots = row.get("lots_compared")
    text = "Në lotin me dallimin më të madh: " if pd.notna(lots) and lots > 1 else ""
    text += (
        f"oferta fituese ishte {fmt_eur_exact(row['winning_bid_eur'])}, ndërsa oferta më e lirë "
        f"ishte {fmt_eur_exact(lowest)}; dallimi është "
        f"{fmt_number(100 * row['bid_difference_share'], 1)}% "
        f"({fmt_eur_exact(row['bid_difference_eur'])}) mbi ofertën më të lirë. Sipas çmimit, "
        f"oferta fituese ishte {place} nga {fmt_number(bidders)} oferta."
    )
    text = text[0].upper() + text[1:]
    if rank >= 3:
        others = rank - 2
        text += (
            " Përveç ofertës më të lirë, nuk u zgjodh as oferta e dytë më e lirë."
            if others == 1
            else f" Përveç ofertës më të lirë, nuk u zgjodhën as {others} oferta të tjera më të "
            "lira."
        )
    share = row.get("lowest_bid_vs_estimate")
    if pd.notna(share):
        text += f" Oferta më e lirë ishte {fmt_number(100 * share)}% e vlerës së parashikuar."
    text += krpp_sentence(row)
    wins, awarded = row.get("winner_wins_at_buyer"), row.get("buyer_awarded_tenders")
    if pd.notna(wins) and wins > 1 and pd.notna(awarded):
        text += (
            f" I njëjti operator ekonomik ka fituar {fmt_number(wins)} nga "
            f"{fmt_number(awarded)} tenderët me fitues të këtij autoriteti kontraktues në të "
            "dhëna (përfshirë këtë); fitoret e përsëritura mund të jenë të zakonshme te "
            "autoritetet kontraktuese të mëdha."
        )
    return text


def bid_note(row: pd.Series) -> str:
    """For a compared tender without the bid signal: what the comparison found."""
    if row.get("expensive_bid_won", False) or pd.isna(row.get("bids_compared", float("nan"))):
        return ""
    if int(row["winner_rank"]) == 1:
        return "Krahasimi me ofertat e KRPP-së: fitoi oferta më e lirë."
    return (
        "Krahasimi me ofertat e KRPP-së: oferta fituese ishte "
        f"{fmt_number(100 * row['bid_difference_share'], 1)}% "
        f"({fmt_eur_exact(row['bid_difference_eur'])}) mbi ofertën më të lirë, nën pragun e "
        "sinjalit."
    )


def export_table(rows: pd.DataFrame) -> pd.DataFrame:
    """The listed tenders for download: Albanian column names, «po»/«jo» for each signal."""
    out = pd.DataFrame(index=rows.index)
    whole = {*COUNT_FACTS, "signals", "red_flags"}

    def add(columns: dict) -> None:
        for column, label in columns.items():
            if column in rows:
                values = rows[column]
                out[label] = values.astype("Int64") if column in whole else values

    add(EXPORT_IDENTITY)
    for key in SIGNALS:
        if key in rows:
            out[f"Sinjali: {SIGNAL_TEXT[key]['name']}"] = rows[key].map(YES_NO)
    add(EXPORT_FACTS)
    low = EXPORT_FACTS["lowest_abnormally_low"]
    if low in out:
        out[low] = out[low].map(YES_NO)
    return out


def short_names(row: pd.Series) -> str:
    return " · ".join(SIGNAL_TEXT[key]["short"] for key in SIGNALS if row.get(key, False))


def available(manifest: dict) -> list[str]:
    """The signals this build could compute, in their fixed order."""
    return [key for key in SIGNALS if key in manifest.get("available_signals", ())]


def clean_title(value: object) -> str:
    """One line of text; a missing or blank title gets a placeholder."""
    text = " ".join(str(value).split()) if pd.notna(value) else ""
    return text or NO_TITLE


def plain_markdown(text: str) -> str:
    """Show a title from the source as written, not as markdown or LaTeX."""
    return re.sub(r"([\\`*_\[\]#<>|~$])", r"\\\1", text)


def search_key(value: object) -> str:
    """Lower case without diacritics, so that «Prishtine» also finds «Prishtinë»."""
    decomposed = unicodedata.normalize("NFKD", str(value))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def chosen_position(selected_rows: list, shown_rows: int) -> int:
    """The row of the table to explain: the ticked one, otherwise the first."""
    if selected_rows and 0 <= int(selected_rows[0]) < shown_rows:
        return int(selected_rows[0])
    return 0


def open_signal_page(key: str) -> None:
    """Open the guided page with one signal chosen."""
    st.session_state[SIGNAL_KEY] = key
    st.switch_page(PAGE)
