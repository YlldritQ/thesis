"""Clear Albanian presentation text; analytical definitions remain unchanged."""

from __future__ import annotations

from typing import Any

import pandas as pd
from _charts import fmt_eur_full

from thesis.narrative import FLAG_NARRATIVE as _SOURCE_FLAGS
from thesis.narrative import METRIC_HELP as _SOURCE_HELP
from thesis.narrative import contract_severity as _source_severity
from thesis.narrative import explain_flags as _source_flags

METRIC_HELP = {
    **_SOURCE_HELP,
    "estimated_value_eur": (
        "Sa parashikoi autoriteti se do të kushtonte tenderi. Shpenzimi real mund të jetë ndryshe."
    ),
    "total_awarded_eur": (
        "Mbledhim shumat e të gjitha vendimeve për dhënien e kontratës. Shenja — shfaqet "
        "kur nuk ka vendim të regjistruar. Vendimi nuk dëshmon se palët e nënshkruan "
        "ose e zbatuan kontratën, apo se autoriteti bëri pagesa."
    ),
    "awarded_value_ratio": (
        "Pjesëtojmë shumën në vendime me vlerën e parashikuar. Nëse janë të barabarta, "
        "raporti është 100%. Vendimet mund të mbulojnë vetëm disa pjesë të tenderit (lote). "
        "Ky raport nuk tregon sa u kursye ose sa u shpenzua mbi buxhetin."
    ),
    "num_bidders": (
        "Një ofertues mund të jetë një kompani ose një grup kompanish që ofertojnë bashkë. "
        "Shenja — do të thotë se numri mungon. Zero do të thotë se burimi shënon zero ofertues."
    ),
    "n_awards": (
        "Numërojmë vendimet për dhënien e kontratës ose rreshtat përkatës në arkiv. "
        "Nga ky numër nuk dimë sa kontrata u nënshkruan ose sa pagesa u bënë."
    ),
    "winner_top_share": (
        "Sa nga shuma në vendime i takon fituesit me pjesën më të madhe. Kur treguesi "
        "është 100%, arkivi e lidh të gjithë shumën me të njëjtin operator ekonomik."
    ),
    "days_tender_open": (
        "Sa ditë kishin ofertuesit për të dorëzuar ofertat sipas datave të publikuara. "
        "Për ta vlerësuar afatin, kontrolloni llojin e procedurës dhe korrigjimet e njoftimit."
    ),
    "days_to_first_award": (
        "Sa ditë kaluan nga mbyllja e afatit për oferta deri te vendimi i parë për dhënien "
        "e kontratës. Nëse numri është negativ, kontrolloni të dyja datat në dokumente."
    ),
    "ensemble_score": (
        "Bashkojmë renditjet e modeleve, pikët e rregullave dhe krahasimin me tenderë të "
        "ngjashëm. Sa më afër 1 të jetë rezultati (score), aq më lart renditet tenderi për "
        "shqyrtim. Shkalla është nga 0 në 1 dhe nuk mat gjasat e shkeljes. Filtrat nuk i ndryshojnë pikët."
    ),
    "rule_score": (
        "Pikët nga 0 në 1 varen nga rregullat që plotëson tenderi dhe nga pesha që i "
        "caktuam secilit rregull. Kontrollet e cilësisë së të dhënave nuk shtojnë pikë. "
        "Pikët nuk tregojnë gjasat e shkeljes."
    ),
    "context_score": (
        "Sa dallon ky tender nga tenderët e tjerë të këtij autoriteti në të njëjtën "
        "kategori dhe me të njëjtën procedurë. Kontrolloni çfarë e shpjegon dallimin."
    ),
    "supplier_hhi": (
        "Indeksi HHI tregon si ndahet shuma në vendime mes operatorëve ekonomikë. "
        "Shkalla shkon nga afër 0 deri në 10\u00a0000. Sa më i lartë indeksi, aq më shumë "
        "përqendrohet vlera te pak operatorë. Rezultati varet nga identifikimi i tyre "
        "në arkiv dhe nuk mat drejtpërdrejt konkurrencën në treg."
    ),
    "single_bidder_pct": (
        "Sa për qind e tenderëve kishin vetëm një ofertues. Përfshijmë në llogaritje "
        "vetëm tenderët për të cilët është publikuar numri i ofertuesve."
    ),
}

# Keep codes and severity levels aligned with the published analytical rules.
FLAG_NARRATIVE = {
    **_SOURCE_FLAGS,
    "SINGLE_BIDDER_OPEN": (
        "Një ofertues në procedurë të hapur",
        "Vetëm një ofertues mori pjesë në këtë procedurë të hapur standarde. "
        "Kontrolloni cilat kompani mund t’i plotësonin kushtet dhe sa prej tyre veprojnë në këtë treg.",
        2,
    ),
    "SINGLE_BIDDER": (
        "Vetëm një ofertues",
        "Kontrolloni llojin e procedurës, vlerën dhe sa kompani mund të ofertonin. "
        "Një ofertues i vetëm ka këtu më pak peshë se në një procedurë të hapur standarde.",
        1,
    ),
    "ZERO_BIDDER": (
        "Asnjë ofertues i regjistruar",
        "Arkivi shënon zero ofertues dhe asnjë vendim për dhënien e kontratës. "
        "Kontrolloni nëse procedura vazhdon ende, është anuluar ose mungojnë të dhëna.",
        1,
    ),
    "RATIO_ABOVE_ESTIMATE": (
        "Shuma në vendime e tejkalon parashikimin",
        "Shuma në vendime është nga 105% deri në 400% e vlerës së parashikuar. "
        "Verifikoni nëse të dyja shumat mbulojnë të njëjtat pjesë të tenderit (lote).",
        1,
    ),
    "IMPLAUSIBLE_ESTIMATE": (
        "Shuma në vendime është mbi katërfishin e parashikimit",
        "Kontrolloni njësinë, shumën dhe vendin ku është shënuar secila vlerë në njoftim. "
        "Një gabim në të dhëna mund ta shpjegojë dallimin.",
        1,
    ),
    "RATIO_BELOW_50": (
        "Shuma në vendime është nën gjysmën e parashikimit",
        "Shuma arrin të paktën 1% të vlerës së parashikuar, por mbetet nën 50% të saj. "
        "Vendimet mund të mbulojnë vetëm disa lote. Nga ky dallim nuk dimë sa u kursye.",
        1,
    ),
    "NEGATIVE_DAYS_TO_AWARD": (
        "Data e vendimit del para mbylljes së afatit për oferta",
        "Kontrolloni çfarë shënon secila datë në dokumentet e tenderit dhe nëse datat janë të sakta.",
        1,
    ),
    "ULTRA_SHORT_OPEN": (
        "Më pak se shtatë ditë për oferta në procedurë të hapur",
        "Këtë kufi e përdorim vetëm për procedurat e hapura standarde. Kuotimet e çmimeve "
        "përjashtohen. Kontrolloni nëse kishte urgjencë ose korrigjime. Afati i shkurtër nuk provon shkelje.",
        1,
    ),
    "PRICE_QUOTATION_VALUE_BAND_CONFLICT": (
        "Vlerë e lartë për kuotim të çmimeve",
        "Arkivi shënon kuotim të çmimeve me vlerë të parashikuar prej të paktën "
        "10\u00a0000\u00a0€. Verifikoni llojin e procedurës, lotet dhe ndryshimet në dokumente.",
        1,
    ),
    "BUYER_NAME_ID_COLLISION": (
        "I njëjti emër autoriteti shfaqet me disa kode",
        "Autoriteti mund të ketë ndërruar kodin. Mund të jenë edhe institucione të ndryshme "
        "me të njëjtin emër. Deri në verifikim, secilin kod e trajtojmë si autoritet më vete.",
        1,
    ),
    "HIGH_VALUE_SINGLE": (
        "Vlerë e lartë dhe vetëm një ofertues",
        "Për nga vlera e parashikuar, ky tender hyn në 1% të tenderëve më të mëdhenj të "
        "kategorisë së vet. Me vetëm një ofertues, ky tender merr pikë shtesë sipas "
        "rregullave fillestare. Dy kushtet së bashku nuk provojnë shkelje.",
        2,
    ),
    "END_BEFORE_START_OPEN": (
        "Data e mbylljes del para datës së hapjes",
        "Datat e kësaj procedure të hapur nuk përputhen. Kontrolloni në njoftim kur "
        "filloi dhe kur përfundoi afati për dorëzimin e ofertave.",
        1,
    ),
    "LOT_VALUE_MISMATCH": (
        "Shuma e loteve ndryshon nga vlera e tenderit",
        "Dallimi kalon edhe 100 €, edhe 0,1% të vlerës së tenderit. "
        "Kontrolloni nëse janë përfshirë të gjitha lotet dhe nëse vlerat u llogaritën njësoj.",
        1,
    ),
    "WINNER_TAKES_ALL_LARGE": (
        "Një operator merr të paktën 95% të vlerës sipas vendimeve",
        "Tenderi ka disa lote, disa vendime dhe vlerë të parashikuar prej të paktën "
        "100\u00a0000\u00a0€. Kontrolloni fituesin për secilin lot. Në arkiv mund t’i lidhim "
        "vendimet me lotet vetëm nga titujt.",
        2,
    ),
    "UNAWARDED_HIGH_VALUE": (
        "Tender me vlerë të lartë pa vendim të regjistruar",
        "Ky tender hyn në 5% të tenderëve me vlerën më të lartë të parashikuar në kategorinë e vet. "
        "Kontrolloni nëse procedura vazhdon ende, është anuluar ose vendimi nuk është publikuar.",
        1,
    ),
}


def explain_flags(row: dict[str, Any]) -> list[dict[str, Any]]:
    """Use published ordering and suppression while displaying accessible wording."""
    clean = {key: False if pd.isna(row.get(key)) else row[key] for key in FLAG_NARRATIVE}
    return [
        {
            **flag,
            "title": FLAG_NARRATIVE[flag["code"]][0],
            "detail": FLAG_NARRATIVE[flag["code"]][1],
        }
        for flag in _source_flags(clean)
    ]


REVIEW_SCREEN = {
    "review": {"emoji": "🟠", "label": "Përparësi për shqyrtim"},
    "source_check": {"emoji": "🔎", "label": "Për verifikim në burim"},
    "routine_screen": {"emoji": "⚪", "label": "Përparësi e ulët për shqyrtim"},
    "no_trigger": {"emoji": "⚪", "label": "Pa sinjal për përparësi"},
}


def contract_severity(row_or_score: Any) -> dict[str, Any]:
    if isinstance(row_or_score, dict) and row_or_score.get("screen_status") in REVIEW_SCREEN:
        return REVIEW_SCREEN[row_or_score["screen_status"]].copy()
    if isinstance(row_or_score, dict):
        row_or_score = {
            key: False if key in FLAG_NARRATIVE and pd.isna(value) else value
            for key, value in row_or_score.items()
        }
    result = _source_severity(row_or_score)
    labels = {
        "Prioritet i lartë — kombinim sinjalesh": "Përparësi e lartë — kombinim sinjalesh",
        "Prioritet i mesëm — sinjal për rishikim": "Përparësi e mesme — sinjal për shqyrtim",
        "Vëmendje — sinjal i lehtë": "Sinjal për verifikim",
        "I pazakontë statistikisht — pa arsye të qartë (kërkon ekspert)": "I pazakontë sipas modeleve — pa sinjal nga rregullat",
        "Pak i pazakontë — vëmendje": "Dallime statistikore për shqyrtim",
    }
    result["label"] = (
        labels.get(result["label"], result["label"])
        .replace("rishikim", "shqyrtim")
        .replace("në snapshot", "në bashkësinë e të dhënave")
    )
    return result


def plain_summary(row: dict[str, Any]) -> str:
    """Describe only what is actually recorded, without inferring contract status."""
    entity = row.get("procuring_entity_name")
    if pd.notna(entity) and str(entity).strip():
        parts = [f"Autoriteti kontraktues është **{entity}**."]
    else:
        parts = ["Në arkiv mungon emri i autoritetit kontraktues."]
    estimated = row.get("estimated_value_eur")
    if pd.notna(estimated):
        parts.append(f"Vlera e parashikuar është **{fmt_eur_full(estimated)}**.")
    awarded = row.get("was_awarded")
    if pd.isna(awarded):
        count = row.get("n_awards")
        awarded = pd.notna(count) and float(count) >= 1
    award_value = row.get("total_awarded_eur")
    if awarded and pd.notna(award_value):
        parts.append(f"Vlera sipas vendimeve është **{fmt_eur_full(award_value)}**.")
    elif not awarded:
        parts.append("Nuk ka vendim për dhënien e kontratës në arkiv.")
    bidders = row.get("num_bidders")
    if pd.isna(bidders):
        parts.append("Numri i ofertuesve nuk është publikuar.")
    elif int(bidders) == 0:
        parts.append("Burimi shënon **zero ofertues**.")
    elif int(bidders) == 1:
        parts.append("Është regjistruar **1 ofertues**.")
    else:
        parts.append(f"Janë regjistruar **{int(bidders)} ofertues**.")
    return " ".join(parts)


DATA_LIMITATION_BIDS = (
    "Burimi kryesor nuk jep çmimin e çdo oferte. Te faqja Anomalitë mund ta krahasoni "
    "ofertën fituese me të tjerat vetëm kur i kemi çmimet nga KRPP-ja. I kemi për një "
    "pjesë të tenderëve të viteve 2023–2026 me vlerë të parashikuar prej të paktën "
    "100\u00a0000\u00a0€.  \n"
    "Vendimet mund të mbulojnë vetëm disa pjesë të tenderit (lote). Krahasimi me "
    "parashikimin nuk mat mbiçmimin, kursimin apo pagesat. Vetëm nga vendimi nuk dimë "
    "nëse kontrata u nënshkrua, u zbatua ose u pagua."
)
