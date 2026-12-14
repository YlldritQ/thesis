"""Plain-language texts and helpers for the guided anomaly page and the home page."""

from __future__ import annotations

import re
import unicodedata

import pandas as pd
import streamlit as st
from _charts import NBSP, fmt_eur_exact, fmt_eur_full, fmt_number
from _complaint_reasons import render_complaint_reason
from _vote_reasons import render_vote_reason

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

# Keep each explanation usable on its own. The home page shows only "what".
SIGNAL_TEXT = {
    "expensive_bid_won": {
        "name": "Fitoi një ofertë më e shtrenjtë",
        "short": "Fitoi një ofertë më e shtrenjtë",
        "check": "Hapni raportin e vlerësimit. A i plotësonin ofertat më të lira kushtet e tenderit?",
        "limit": "Një ofertë më e lirë mund të ketë pasur dokumente të paplota ose çmim jashtëzakonisht të ulët. Çmimet e publikuara nuk tregojnë pagesat.",
    },
    "short_period": {
        "name": "Afat shumë i shkurtër për oferta",
        "short": "Afat shumë i shkurtër",
        "what": "Nga publikimi deri te afati për oferta kaloi më pak se gjysma e kohës minimale për atë procedurë.",
        "why": "Kompanitë mund të mos kenë pasur kohë të mjaftueshme për ta përgatitur ofertën.",
        "check": "Krahasoni datën e dërgimit me datën e publikimit. Shikoni nëse institucioni e ndryshoi afatin ose e arsyetoi urgjencën.",
        "limit": "Ligji e llogarit afatin nga dërgimi i njoftimit. Në arkiv shohim publikimin, zakonisht 1 deri në 3 ditë më vonë. Edhe një korrigjim mund ta ndryshojë datën.",
        "method": "Krahasojmë afatin me 10 ditë për procedurën e hapur, 15 ditë për kontratat e mëdha dhe 5 ditë për kuotimin e çmimeve. Përdorim vetëm tenderë me ofertë ose me vendim. Afatet nën një ditë i lëmë jashtë, sepse shpesh datat janë gabim.",
    },
    "far_above_estimate": {
        "name": "Kontratë shumë mbi vlerën e parashikuar",
        "short": "Shumë mbi vlerën e parashikuar",
        "what": "Shuma në vendim e kalon parashikimin me të paktën 30% dhe të paktën 10 000 €. Duhet të plotësohen të dy kushtet.",
        "why": "Institucioni e cakton vlerën e parashikuar para tenderit. Një dallim i madh kërkon shpjegim.",
        "check": "Si e llogariti institucioni vlerën fillestare? A ndryshoi buxheti gjatë procedurës?",
        "limit": "Parashikimi mund të jetë bazuar në çmime të vjetra. Vendimi nuk tregon sa është paguar.",
    },
    "no_public_call": {
        "name": "Kontratë e madhe pa thirrje publike",
        "short": "Pa thirrje publike",
        "what": "Institucioni negocioi pa thirrje publike. Vlera e parashikuar ishte së paku 125 000 € për furnizime e shërbime ose 500 000 € për punë.",
        "why": "Në këtë procedurë mund të ofertojnë vetëm kompanitë që fton institucioni.",
        "check": "Kërkoni arsyetimin e institucionit për zgjedhjen e procedurës dhe njoftimin për KRPP-në.",
        "limit": "Mund të ketë arsye të ligjshme, si një urgjencë e paparashikuar ose pjesë këmbimi që i ofron vetëm një prodhues.",
    },
    "late_award": {
        "name": "Vendim shumë i vonuar për dhënien e kontratës",
        "short": "Vendim i vonuar",
        "why": "Gjatë pritjes mund të skadojë vlefshmëria e ofertave. Një ankesë ose një rivlerësim mund ta shpjegojë vonesën.",
        "check": "Shihni nëse pati ankesa, vendime të OSHP-së, rivlerësim ose zgjatje të vlefshmërisë së ofertave.",
        "limit": "Në arkiv mund të figurojë data e publikimit të vendimit. Data kur institucioni mori vendimin mund të jetë më e hershme.",
        "method": "Matim ditët nga afati i fundit për oferta deri te vendimi. Krahasojmë tenderë me të njëjtën procedurë dhe vlerë të parashikuar prej së paku 10 000 €. Datat që mungojnë ose bien ndesh me njëra-tjetrën i përjashtojmë.",
    },
    "one_bidder_at_estimate": {
        "name": "Një ofertues, çmim afër vlerës së parashikuar",
        "short": "Një ofertues pranë parashikimit",
        "what": "Në procedurën e hapur ofertoi vetëm një kompani. Çmimi në vendim ndryshon nga vlera e parashikuar për jo më shumë se 2%.",
        "check": "Lexoni kushtet e kualifikimit dhe afatin. A mund të konkurronin edhe kompani të tjera?",
        "limit": "Për një pajisje të specializuar mund të ketë vetëm një furnizues të kualifikuar.",
    },
    "split_below_threshold": {
        "name": "Tenderë të ngjashëm pak nën pragun ligjor",
        "short": "Ndarje e mundshme",
        "what": "Brenda 90 ditëve i njëjti institucion shpalli të paktën dy tenderë me tituj të ngjashëm. Vlera e secilit ishte deri në 2% nën të njëjtin prag ligjor.",
        "why": "Mbi prag mund të kërkohet procedurë tjetër. Ia vlen të kontrollohet nëse institucioni e ndau një blerje në disa tenderë.",
        "check": "Hapni planin e prokurimit. A mund të ishin blerë bashkë këto mallra ose shërbime?",
        "limit": "Institucioni mund të ketë pasur nevoja të ndryshme. Krahasimi bazohet në fjalët e titullit, sepse mungojnë kodet e artikujve.",
        "method": "Përdorim pragjet 10 000 €, 125 000 € dhe 500 000 €. Përfshijmë vetëm tenderë me vendim për dhënien e kontratës.",
    },
    "identical_bids": {
        "name": "Oferta me çmim identik",
        "short": "Çmime identike",
        "what": "Të paktën dy ofertues dhanë të njëjtin çmim për të njëjtën pjesë të tenderit (lot). Krahasojmë çmime nga 10 000 € e lart.",
        "check": "Krahasoni ofertat. A kishte tarifa të caktuara paraprakisht? Si u zgjodh fituesi?",
        "limit": "Çmimet mund të përputhen kur ka tarifa fikse ose kosto të caktuara me ligj.",
        "method": "Krahasimi përfshin ofertat e shkarkuara për tenderët e viteve 2023–2026 me vlerë të parashikuar prej së paku 100 000 €.",
    },
    "buyer_concentration": {
        "name": "Një fitues merr mbi 40% të vlerës së kontratave",
        "short": "Mbi 40% e vlerës te një fitues",
        "what": "Edhe pasi e heqim kontratën më të madhe të fituesit, atij i takon mbi 40% e vlerës së kontratave të një institucioni në atë vit.",
        "why": "Një pjesë e madhe e vlerës mund të lidhet me konkurrencë të kufizuar.",
        "check": "Sa kompani konkurruan në tenderët e tjerë që fitoi ky operator? Çfarë kushtesh kërkoi institucioni?",
        "limit": "Në një treg të vogël mund të ketë pak furnizues. Lista nuk publikon emrin e fituesit.",
        "method": "Për atë vit institucioni duhet të ketë të paktën pesë tenderë me fitues. I njëjti operator duhet të ketë fituar të paktën dy prej tyre.",
    },
    "likely_complaint": {
        "name": "Përzgjedhur nga modeli i ankesave",
        "short": "Modeli i ankesave",
        "what": "Modeli krahason tenderin me raste të mëparshme me ankesë. Tenderët që marrin pikë të mjaftueshme hyjnë në këtë listë.",
        "check": "Në regjistrin e Organit Shqyrtues të Prokurimit (OSHP), kontrolloni nëse ka ankesë, çfarë kundërshton ajo dhe si përfundoi.",
        "limit": "Modeli nuk vendos nëse ankesa është e bazuar. Edhe një ankesë e tërhequr numërohet si ankesë e regjistruar.",
        "method": "Trajnuam CatBoost me tenderët e viteve 2020–2024. Lista përfshin edhe këta tenderë. Për vlerësim përdorëm vitin 2025. Ky vit mbeti jashtë trajnimit, por rezultatet e tij i kishim parë para se të caktonim pragun.",
    },
    "unusual_for_models": {
        "name": "Tender i pazakontë sipas modeleve",
        "short": "Tender i pazakontë",
        "why": "Tenderi mund të dallojë nga vlera e tij, numri i ofertuesve ose numri i pjesëve të tenderit.",
        "check": "Krahasoni vlerën dhe numrin e ofertuesve me tenderë të ngjashëm. Shihni nëse mungojnë të dhëna.",
        "limit": "Një vlerë e pazakontë mund të jetë gabim në regjistrim. Këtë sinjal nuk e kemi verifikuar me një burim të pavarur.",
    },
}
ALL_TEXT = {
    "name": "Të gjitha sinjalet",
    "why": "Një tender mund të ketë disa sinjale për të njëjtën arsye. Numri i tyre ndihmon për renditjen e listës.",
    "check": "Zgjidhni një tender. Lexoni cilat shifra e sollën këtu dhe cilin dokument duhet të hapni.",
    "limit": "Pesë sinjale nuk do të thonë pesë shkelje. Secili rast kërkon verifikim.",
}
NO_PUBLISHED_RULE = (
    "Nuk mbështetet në një rregull të publikuar. Ky sinjal vjen nga modelet e projektit."
)
NOT_IN_REGISTER = " Për këtë tender nuk kemi të dhëna nga regjistri i OSHP-së."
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
        "sipas numrit të ankesave në OSHP, nga më i vogli, pastaj sipas vlerës së parashikuar. Në fund janë "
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
            f"Lista përmban {fmt_number(listed)} tenderë. "
            f"{fmt_number(flagged)} kanë të paktën një flamur të kuq. "
            f"{fmt_number(listed - flagged)} të tjerë i veçuan vetëm modelet. "
            "Çdo tender numërohet një herë."
        )
        return text
    text = dict(SIGNAL_TEXT[key])
    evidence = manifest["evidence"]
    if key == "one_bidder_at_estimate":
        text["why"] = (
            "Kur ka vetëm një ofertë, institucioni nuk ka çmim tjetër për krahasim. "
            "Në tenderët për punë, çmimi tipik me një ofertues arrin "
            f"{fmt_number(100 * evidence['works_price_share_one_bidder'])}% të vlerës së parashikuar. "
            "Me gjashtë ose më shumë ofertues arrin "
            f"{fmt_number(100 * evidence['works_price_share_six_or_more'])}%."
        )
    elif key == "late_award":
        fence = evidence["award_fences"]["standard_open"]
        text["what"] = (
            "Vendimi erdhi shumë më vonë se zakonisht. Në procedurë të hapur pritja tipike është "
            f"{fmt_number(fence['median_days'])} ditë. Paneli shënon pritjet mbi "
            f"{fmt_number(fence['fence_days'], 1)} ditë për këtë procedurë."
        )
    elif key == "likely_complaint":
        m = evidence["complaint_list_2025"]
        text["why"] = (
            f"Në grupin që mund të krahasonim me regjistrin e OSHP-së për vitin 2025, modeli zgjodhi {fmt_number(m['selected'])} tenderë. "
            f"Nga këta, {fmt_number(m['with_complaint'])} kishin ankesë të regjistruar "
            f"({fmt_number(100 * m['share_with_complaint'], 1)}%). "
            f"Në gjithë grupin e vlerësuar atë vit, {fmt_number(100 * m['share_of_all_tenders_with_complaint'], 1)}% kishin ankesë."
        )
    elif key in ("expensive_bid_won", "identical_bids"):
        bids = evidence["bid_comparison"]
        if key == "identical_bids":
            text["why"] = (
                "Çmimet e njëjta ia vlen të kontrollohen për një marrëveshje të mundshme ndërmjet ofertuesve. "
                f"Nga {fmt_number(bids['population'])} tenderë me oferta të shkarkuara, "
                f"{fmt_number(bids['tenders_with_identical_prices'])} kishin çmime identike."
            )
        else:
            text["what"] = (
                "Oferta fituese kushtoi të paktën "
                f"{fmt_number(100 * bids['share_at_least'])}% më shumë se oferta më e lirë. "
                f"Dallimi ishte së paku {fmt_number(bids['eur_at_least'])}{NBSP}€ për të njëjtin tender ose lot."
            )
            text["why"] = (
                "Te këta tenderë duhet të fitojë oferta me çmimin më të ulët që plotëson kushtet. "
                "Raporti i vlerësimit mund të shpjegojë pse u refuzuan ofertat më të lira."
            )
            text["method"] = (
                "Krahasojmë oferta të publikuara nga KRPP-ja për vitet 2023–2026. Kërkojmë të paktën dy ofertues, "
                "vlerë të parashikuar prej së paku 100 000 € dhe kriterin e çmimit më të ulët ndër ofertat e përgjegjshme.\n\n"
                f"Nga {fmt_number(bids['population'])} tenderë me oferta, krahasimi ishte i mundur për {fmt_number(bids['compared'])}. "
                f"Në {fmt_number(bids['winner_not_lowest'])} raste fitoi një ofertë më e shtrenjtë. "
                f"Në {fmt_number(bids['much_more_expensive'])} raste dallimi plotësoi të dy kushtet e sinjalit.\n\n"
                f"Sipas testit të KRPP-së, oferta më e lirë doli jashtëzakonisht e ulët në {fmt_number(bids['listed_lowest_abnormally_low'])} raste. "
                f"Në {fmt_number(bids['listed_lowest_not_abnormally_low'])} raste çmimi nuk i plotësoi këto kushte. "
                f"Në {fmt_number(bids['listed_fewer_than_three_bids'])} raste kishte më pak se tri oferta për testim. "
                "Në të dhëna mungojnë adresat e ofertuesve dhe korrigjimet e çmimeve gjatë vlerësimit."
            )
    elif key == "unusual_for_models":
        text["what"] = (
            f"Të paktën {manifest['models_needed']} nga {len(manifest['detector_families'])} "
            "modelet e rendisin tenderin ndër 5% të rasteve më të pazakonta në arkiv."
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
                f"{fmt_eur_exact(row['estimated_value_eur'])} të parashikuara. Kjo është "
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
                "Institucioni zgjodhi procedurën e negociuar pa publikimin e njoftimit të "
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
                f"{fmt_number(row['typical_award_days'])} ditësh. Sistemi veçon pritjet "
                f"mbi {fmt_number(row['award_fence_days'], 1)} ditë." + _complaints(row),
            )
        )
    if row.get("one_bidder_at_estimate", False):
        difference = round(float(row["awarded_eur"] - row["estimated_value_eur"]), 2)
        comparison = "Shuma në vendim është e njëjtë me vlerën e parashikuar."
        if difference:
            side = "nën" if difference < 0 else "mbi"
            comparison = f"Shuma në vendim është {fmt_number(abs(difference), 2)}{NBSP}€ {side} vlerën e parashikuar."
        out.append(
            (
                "one_bidder_at_estimate",
                f"Në procedurën e hapur ofertoi vetëm një kompani. {comparison}",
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
                f"parashikuar {fmt_number(round(row['split_group_value_eur']))}{NBSP}€. Për këtë tender u parashikuan "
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
                "atë vit). Edhe "
                "pa kontratën e tij më të madhe, pjesa mbetet "
                f"{_percent(row['concentration_share_without_largest'])}.",
            )
        )
    if row.get("likely_complaint", False):
        out.append(
            (
                "likely_complaint",
                f"Ky tender ka {fmt_number(row['complaint_score'], _comparison_digits(row['complaint_score'], manifest['complaint_cutoff']))} në shkallën 0–1 (score). "
                f"Pragu për të hyrë në listë (threshold) është rreth {fmt_number(manifest['complaint_cutoff'], 2)}. "
                "Ky numër ndihmon për renditjen e tenderëve dhe nuk është probabilitet për shkelje.",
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
                f"{len(manifest['detector_families'])} modele e rendisin "
                f"ndër më të pazakontët. {value} dhe {bidders}.",
            )
        )
    return out


def _rule_limit(key: str, row: pd.Series, manifest: dict) -> str:
    """Show the actual screening boundary, not a legal conclusion or a different procedure's cutoff."""
    rules = manifest["rules"]
    if key == "short_period":
        days = row["shortest_legal_days"] * rules[key]["flagged_below_share_of_shortest"]
        return f"Për këtë procedurë veçojmë afatet nën {fmt_number(days, 1)} ditë."
    if key == "late_award":
        return (
            f"Kontrollojmë pritjet mbi **{fmt_number(row['award_fence_days'], 1)} ditë** "
            f"për tenderë nga {fmt_eur_full(rules[key]['estimate_from_eur'])} e lart."
        )
    if key == "expensive_bid_won":
        bids = manifest["evidence"]["bid_comparison"]
        return (
            f"Dallimi duhet të jetë së paku {_percent(bids['share_at_least'])} "
            f"dhe së paku {fmt_eur_full(bids['eur_at_least'])}."
        )
    if key == "no_public_call":
        limits = rules[key]["large_from_eur"]
        amount = limits.get(row["category"], limits["other"])
        return f"Për këtë kategori kontrollojmë procedurat pa thirrje nga {fmt_eur_full(amount)} e lart."
    if key == "one_bidder_at_estimate":
        return "Në procedurë të hapur kërkojmë një ofertues të vetëm dhe dallim në çmim deri në 2%."
    if key == "split_below_threshold":
        cfg = rules[key]
        return f"Kërkojmë të paktën dy tenderë brenda {cfg['days']} ditëve, deri në {_percent(cfg['band_below_threshold'])} nën të njëjtin prag."
    if key == "identical_bids":
        return "Krahasojmë oferta nga 10 000 € e lart për të njëjtin lot."
    if key == "buyer_concentration":
        return f"Edhe pa kontratën më të madhe, pjesa e fituesit duhet të kalojë {_percent(rules[key]['share_above'])}."
    return SIGNAL_TEXT[key]["what"]


def _comparison_digits(score: float, cutoff: float) -> int:
    """Prevent a score and its cutoff looking equal on opposite sides of a threshold."""
    digits = 2
    while (
        pd.notna(score)
        and score != cutoff
        and digits < 6
        and round(score, digits) == round(cutoff, digits)
    ):
        digits += 1
    return digits


def _signal_overview(row: pd.Series, manifest: dict) -> None:
    """Separate rule count, votes and complaint score. Only positive signals count once."""
    flags = int(row["red_flags"])
    votes = int(row["models_agreeing"])
    rule_count = sum(is_red_flag(k) for k in available(manifest))
    voters = len(manifest["detector_families"])
    score = row["complaint_score"]
    cutoff = manifest["complaint_cutoff"]
    digits = _comparison_digits(score, cutoff)
    score_text = (
        f"{fmt_number(score, digits)} pikë · pragu {fmt_number(cutoff, digits)}"
        if pd.notna(score)
        else "Pa vlerësim për këtë tender"
    )
    rule_result = f"{flags} nga {rule_count}" if flags else f"Asnjë nga {rule_count}"
    items = [
        (
            "Rregullat",
            rule_result,
            "Një flamur i kuq"
            if flags == 1
            else ("Flamuj të kuq" if flags else "Pa flamuj të kuq"),
            "rule" if flags else "",
        ),
        (
            "Votimi i modeleve",
            f"{votes} nga {voters}",
            f"Duhen së paku {manifest['models_needed']} vota",
            "vote" if row["unusual_for_models"] else "",
        ),
        (
            "CatBoost · ankesat",
            "U përzgjodh"
            if row["likely_complaint"]
            else ("Nën prag" if pd.notna(score) else "Pa të dhëna"),
            score_text,
            "complaint" if row["likely_complaint"] else "",
        ),
    ]
    # Only trusted static labels and numeric values. Tender text is always rendered separately.
    st.html(
        '<div class="signal-tally">'
        + "".join(
            f'<div class="tally-{kind}"><span>{title}</span><strong>{value}</strong><small>{detail}</small></div>'
            for title, value, detail, kind in items
        )
        + "</div>"
    )


def _rule_finding(key: str, sentence: str, row: pd.Series, manifest: dict) -> None:
    label = SIGNAL_TEXT[key]
    headline, _, detail = sentence.partition("\n\n")
    limit = _rule_limit(key, row, manifest)
    check = label["check"]
    if key == "late_award":
        headline = (
            f"Nga afati për oferta deri te vendimi kaluan **{fmt_number(row['days_to_award'])} ditë**. "
            f"Pritja tipike për këtë procedurë është **{fmt_number(row['typical_award_days'])} ditë**."
        )
        count = row.get("complaints_registered")
        if pd.notna(count) and count > 0:
            check = (
                f"Në OSHP {'figuron 1 ankesë' if count == 1 else f'figurojnë {int(count)} ankesa'}. "
                "Krahasoni datat me vendimin. A pati pezullim ose rivlerësim para vendimit?"
            )
    elif key == "one_bidder_at_estimate":
        headline += (
            f" Parashikimi ishte **{fmt_eur_full(row['estimated_value_eur'])}**, "
            f"ndërsa në vendim figurojnë **{fmt_eur_full(row['awarded_eur'])}**."
        )
    with st.container(key=f"reason_{key}", border=True):
        st.markdown(f"**Rregulli · {label['name']}**  \n{headline}")
        if limit:
            st.markdown(f"**Kriteri** · {limit}")
        st.markdown(f"**Çfarë të kontrolloni** · {check}")
        with st.expander("Burimi dhe kufizimet e rregullit"):
            st.markdown(f"**Kufizimi** · {label['limit']}\n\n**Burimi** · {sources_markdown(key)}")
            if detail:
                st.write(detail)


def render_reasons(
    row: pd.Series, manifest: dict, gold: pd.DataFrame, awards: pd.DataFrame
) -> None:
    """One explanation of the published list, independent of the filter used to reach it."""
    record = gold.loc[gold.ocid.eq(row["ocid"])].iloc[0]
    row = row.copy()
    for field in ("category", "procedure_subtype"):
        row[field] = record[field]
    findings = reasons(row, manifest)
    rules = [(key, text) for key, text in findings if is_red_flag(key)]
    vote, complaint = row["unusual_for_models"], row["likely_complaint"]
    with st.container(key="signal_results"):
        st.markdown(f"##### Sinjalet e këtij tenderi ({len(findings)})")
        _signal_overview(row, manifest)
        if record.get("UNAWARDED_HIGH_VALUE", False):
            st.markdown(
                f"**Në arkiv mungon vendimi** për tenderin prej **{fmt_eur_full(row['estimated_value_eur'])}**. "
                "Kontrolloni statusin në e-Prokurimi. Ky kontroll nuk numërohet si flamur i kuq."
            )

        # Show both sources at once. If there is no rule, give the two ML methods one column each.
        with st.container(key="findings_grid"):
            split = bool(rules and (vote or complaint)) or (vote and complaint)
            if split:
                left, right = st.columns(2)
            else:
                left = right = st.container()
            if rules:
                with left:
                    for key, sentence in rules:
                        _rule_finding(key, sentence, row, manifest)
            if vote:
                vote_panel = right if rules else left
                with vote_panel, st.container(key="reason_unusual_for_models", border=True):
                    st.markdown("**Pse e veçuan modelet?**")
                    render_vote_reason(row["ocid"], gold, awards)
            if complaint:
                with right, st.container(key="reason_likely_complaint", border=True):
                    score, cutoff = row["complaint_score"], manifest["complaint_cutoff"]
                    digits = _comparison_digits(score, cutoff)
                    st.markdown(
                        "**Pse e veçoi CatBoost?**  \n"
                        f"Në krahasimin me tenderët me ankesë, ky tender mori **{fmt_number(score, digits)} pikë**. "
                        f"Pragu është **{fmt_number(cutoff, digits)}**."
                    )
                    render_complaint_reason(row, compact=True)
                    count = row.get("complaints_registered")
                    if not row["late_award"] and pd.notna(count):
                        st.caption(f"Ankesa të regjistruara në OSHP për këtë tender · {int(count)}")
                    with st.expander("Si lidhet ky rezultat me ankesat?"):
                        st.write(dict(findings)["likely_complaint"])
                        st.write(SIGNAL_TEXT["likely_complaint"]["check"])
                        st.caption(SIGNAL_TEXT["likely_complaint"]["limit"])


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
        f"{fmt_eur_full(price)}. Çmime identike ka {where}."
    )
    winning, lots_compared = row.get("winning_bid_eur"), row.get("lots_compared")
    # Only a single compared lot ties the identical price to the winning bid of that lot.
    if pd.notna(winning) and pd.notna(lots_compared) and int(lots_compared) == 1 and lots == 1:
        if abs(winning - price) < 0.01:
            text += " Oferta fituese është një prej tyre."
        elif winning < price:
            text += " Fitoi një ofertë më e lirë."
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
        f"{fmt_eur_exact(mean / 1.3)}. Oferta e dytë e pjesëtuar me 1,1 jep "
        f"{fmt_eur_exact(second / 1.1)}"
    )
    left_out = row.get("bids_left_out")
    basis = (
        "\n\nPërdorim ofertat që mund të krahasohen, sepse nuk publikohet cilat prej tyre "
        "ishin të përgjegjshme (i plotësonin kërkesat e dosjes së tenderit)"
    )
    if pd.notna(left_out) and int(left_out) == 1:
        basis += ". Një ofertë me çmim në bazë tjetër (p.sh. çmim për njësi) nuk është përfshirë."
    elif pd.notna(left_out) and int(left_out) > 1:
        basis += (
            f". {fmt_number(left_out)} oferta me çmim në bazë tjetër (p.sh. çmim për njësi) "
            "nuk janë përfshirë."
        )
    else:
        basis += "."
    rule = (
        "Rregullorja e KRPP-së nr. 001/2022 (neni 41.3) parashikon një kontroll kur ka së paku tri oferta. "
        "Sipas shembullit të udhëzuesit të KRPP-së, llogaritim dy kufij. "
        f"{limits[0].upper()}{limits[1:]}."
    )
    if bool(test):
        result = (
            "Oferta më e lirë ishte nën të dy kufijtë. Sipas testit, çmimi ishte jashtëzakonisht i ulët. "
            "Institucioni duhej të kërkonte sqarim. Pasi ta shqyrtonte sqarimin, mund ta refuzonte me të drejtë ofertën."
        )
    else:
        result = (
            "Testi i KRPP-së nuk e klasifikoi ofertën më të lirë si jashtëzakonisht të ulët. "
            "Për të kuptuar pse nuk fitoi kjo ofertë, lexoni raportin e vlerësimit."
        )
    return f"{result}\n\n{rule}{basis}"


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
        f"ishte {fmt_eur_exact(lowest)}. Pra, dallimi është "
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
    text += "\n\n" + krpp_sentence(row).strip()
    wins, awarded = row.get("winner_wins_at_buyer"), row.get("buyer_awarded_tenders")
    if pd.notna(wins) and wins > 1 and pd.notna(awarded):
        text += (
            f"\n\nI njëjti operator ekonomik ka fituar {fmt_number(wins)} nga "
            f"{fmt_number(awarded)} tenderët me fitues të këtij autoriteti kontraktues në të "
            "dhëna (përfshirë këtë). Fitoret e përsëritura mund të jenë të zakonshme te "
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
