"""Red flags for review, each tied to a rule or method that an authority publishes.

Every flag is a recorded fact checked against a published rule: the Kosovo Law
on Public Procurement and the KRPP regulation where they give a number, and
otherwise an indicator of the Open Contracting Partnership, the World Bank, the
OECD or the European Commission. ``SOURCES`` lists the documents and
``FLAG_SOURCES`` says where in each the rule stands, so that a page can show
the source beside the flag.

The thresholds come from those sources. Where the data needs a choice the
sources leave open (a minimum amount, or a margin for the day the notice was
sent), the choice and its reason are written beside the rule.

A flag is a reason to read the tender file, never a finding.
"""

from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd

# Documents the flags rest on; ``kind`` says what sort of body published each.
SOURCES = {
    "lpp": {
        "label": "Ligji për Prokurimin Publik, Nr. 04/L-042",
        "title": "Ligji Nr. 04/L-042 për Prokurimin Publik në Republikën e Kosovës "
        "(teksti i konsoliduar)",
        "publisher": "Kuvendi i Kosovës; teksti i konsoliduar nga KRPP",
        "year": "2011, i ndryshuar deri në 2016",
        "kind": "ligj",
        "url": "https://e-prokurimi.rks-gov.net/HOME/Documents/Legislation/Ligjet/shq/"
        "LPP%20i%20konsoliduar.pdf",
    },
    "krpp_regulation": {
        "label": "Rregullorja e KRPP-së Nr. 001/2022",
        "title": "Rregullorja Nr. 001/2022 për Prokurimin Publik (versioni i konsoliduar, e "
        "plotësuar dhe ndryshuar me Rregulloren Nr. 002/2024)",
        "publisher": "Komisioni Rregullativ i Prokurimit Publik (KRPP)",
        "year": "2022, e ndryshuar më 2024",
        "kind": "rregullator",
        "url": "https://e-prokurimi.rks-gov.net/HOME/Documents/Legislation/Rregulloret/shq/"
        "versioni%20i%20konsoliduar%20i%20Rregullores%20Nr.%20001%202022%20i%20plot%C3%ABsuar"
        "%20dhe%20ndryshuar%20me%20Rregulloren%20Nr.%20002%202024.pdf",
    },
    "krpp_guideline": {
        "label": "Udhëzuesi i KRPP-së për prokurimin publik",
        "title": "Udhëzuesi Nr. 002/2024 për plotësim-ndryshimin e Udhëzuesit Nr. 001/2023 për "
        "Prokurimin Publik",
        "publisher": "Komisioni Rregullativ i Prokurimit Publik (KRPP)",
        "year": "2023–2024",
        "kind": "rregullator",
        "url": "https://e-prokurimi.rks-gov.net/HOME/Documents/Legislation/Rregulloret/shq/"
        "Udh%C3%ABzues%20002%202024%20p%C3%ABr%20plot%C3%ABsim%20ndryshim%20t%C3%AB%20"
        "Udh%C3%ABzuesit%20%20001%202023%20p%C3%ABr%20prokurimin%20Publik.pdf",
    },
    "world_bank_2016": {
        "label": "Banka Botërore, ofertat jo-normalisht të ulëta (2016)",
        "title": "Procurement Guidance: Abnormally Low Bids and Proposals",
        "publisher": "Banka Botërore",
        "year": "2016",
        "kind": "organizatë ndërkombëtare",
        "url": "https://thedocs.worldbank.org/en/doc/780841478724671583-0290022017/original/"
        "ProcurementGuidanceidentificationandtreatmentofAbnormallyLowBidsandProposals.pdf",
    },
    "peck_2017": {
        "label": "Këshilli i Evropës dhe BE, PECK II (2017)",
        "title": "Corruption risk assessment of the public procurement area in Kosovo (PECK II)",
        "publisher": "Këshilli i Evropës dhe Bashkimi Evropian",
        "year": "2017",
        "kind": "organizatë ndërkombëtare",
        "url": "https://www.eeas.europa.eu/sites/default/files/"
        "20170503_corruption_risk_assessment_in_public_procurement.pdf",
    },
    "dplus": {
        "label": "D+, Flamujt e Kuq (2021)",
        "title": "Flamujt e Kuq: metodologjia",
        "publisher": "Democracy Plus (D+)",
        "year": "2021",
        "kind": "organizatë e shoqërisë civile",
        "url": "https://redflags.dplus.org/about/al",
    },
    "eu_scoreboard": {
        "label": "Komisioni Evropian, Single Market Scoreboard (2025)",
        "title": "Single Market Scoreboard: Public Procurement",
        "publisher": "Komisioni Evropian",
        "year": "2025",
        "kind": "organizatë ndërkombëtare",
        "url": "https://single-market-scoreboard.ec.europa.eu/node/264_en",
    },
    "eu_corrections_2013": {
        "label": "Komisioni Evropian, korrigjimet financiare (2013)",
        "title": "Guidelines for determining financial corrections for non-compliance with "
        "public procurement rules, Decision C(2013) 9527",
        "publisher": "Komisioni Evropian",
        "year": "2013",
        "kind": "organizatë ndërkombëtare",
        "url": "https://ec.europa.eu/regional_policy/sources/cocof/2013/"
        "cocof_13_9527_annexe_en.pdf",
    },
    "olaf_2017": {
        "label": "OLAF, flamujt e kuq në prokurim (2017)",
        "title": "Fraud in Public Procurement: A collection of Red Flags and Best Practices",
        "publisher": "OLAF, Komisioni Evropian",
        "year": "2017",
        "kind": "organizatë ndërkombëtare",
        "url": "https://sfc.ec.europa.eu/system/files/documents/sfc-files/"
        "fraud-public-procurement-final-20122017-ares20176254403.pdf",
    },
    "world_bank_2010": {
        "label": "Banka Botërore, Kenny dhe Musatova (2010)",
        "title": "'Red Flags of Corruption' in World Bank Projects (Policy Research Working "
        "Paper 5243)",
        "publisher": "Banka Botërore (Kenny dhe Musatova)",
        "year": "2010",
        "kind": "organizatë ndërkombëtare",
        "url": "https://openknowledge.worldbank.org/server/api/core/bitstreams/"
        "932903d3-dcb1-5daa-9bbf-bd97c6973476/content",
    },
    "oecd_2009": {
        "label": "OECD, udhëzimet kundër marrëveshjeve në oferta (2009)",
        "title": "Guidelines for Fighting Bid Rigging in Public Procurement",
        "publisher": "OECD",
        "year": "2009",
        "kind": "organizatë ndërkombëtare",
        "url": "https://uohs.gov.cz/download/Sekce_VZ/Metodiky/Bid_rigging_guidelines_OECD_en.pdf",
    },
    "ocp_2024": {
        "label": "Open Contracting Partnership, Red Flags (2024)",
        "title": "Red Flags in Public Procurement: A guide to using data to detect and "
        "mitigate risks",
        "publisher": "Open Contracting Partnership",
        "year": "2024",
        "kind": "organizatë ndërkombëtare për standardin e të dhënave",
        "url": "https://www.open-contracting.org/wp-content/uploads/2024/12/"
        "OCP2024-RedFlagProcurement-1.pdf",
    },
    "ocp_r028": {
        "label": "Open Contracting Partnership, Cardinal R028",
        "title": "Cardinal: R028 Identical bid prices",
        "publisher": "Open Contracting Partnership",
        "year": "2025",
        "kind": "organizatë ndërkombëtare për standardin e të dhënave",
        "url": "https://cardinal.readthedocs.io/en/latest/cli/indicators/R/028.html",
    },
}

# Where in each source the rule of a flag stands.
FLAG_SOURCES = {
    "expensive_bid_won": [
        ("krpp_regulation", "neni 41.3, kushtet për tenderin jo-normalisht të ulët"),
        ("krpp_guideline", "seksioni 11.1, shembulli 1: llogaritja e testit"),
        ("world_bank_2010", "tabela 2: ofertuesi më i lirë i shpallur i papërgjegjshëm"),
        ("world_bank_2016", "oferta 20% ose më shumë nën vlerën e parashikuar"),
    ],
    "short_period": [
        ("lpp", "neni 36.3, neni 44 dhe neni 46 (afatet minimale)"),
        ("eu_corrections_2013", "parregullsia 3: afat i shkurtuar për 50% ose më shumë"),
        ("ocp_2024", "treguesi R003"),
    ],
    "far_above_estimate": [
        (
            "world_bank_2010",
            "tabela 2: dallim prej 30% ose më shumë ndërmjet vlerës së parashikuar dhe ofertës "
            "fituese (projekti shënon vetëm dallimin mbi vlerën)",
        ),
        (
            "lpp",
            "neni 62.2.1 (përfundimi i aktivitetit të prokurimit kur të gjithë tenderët e "
            "përgjegjshëm e tejkalojnë buxhetin)",
        ),
        ("ocp_2024", "treguesi R031"),
    ],
    "no_public_call": [
        (
            "lpp",
            "neni 35 (rastet kur lejohet procedura e negociuar pa publikimin e njoftimit të "
            "kontratës)",
        ),
        ("peck_2017", "tabela 2: procedurë jo e hapur"),
        ("eu_scoreboard", "treguesi «pa thirrje për oferta»"),
    ],
    "late_award": [
        ("ocp_2024", "treguesi R062: Q3 + 1,5 × IQR sipas llojit të procedurës"),
        ("eu_scoreboard", "treguesi «shpejtësia e vendimit»: mbi 120 ditë"),
        ("krpp_regulation", "neni 30.2: periudha minimale e vlefshmërisë së tenderit"),
    ],
    "one_bidder_at_estimate": [
        ("ocp_2024", "treguesi R018"),
        ("peck_2017", "tabela 2: një ofertues"),
        ("dplus", "çmimi shumë afër vlerës së parashikuar"),
    ],
    "split_below_threshold": [
        ("lpp", "nenet 16.4, 17.6 dhe 18.5 (ndalimi i ndarjes) dhe neni 19 (pragjet)"),
        ("ocp_2024", "treguesi R011"),
        ("olaf_2017", "seksionet 1.4.3 dhe 1.4.4"),
    ],
    "identical_bids": [
        ("ocp_r028", "treguesi R028"),
        ("oecd_2009", "lista për zbulimin e marrëveshjeve, shenjat te çmimet"),
    ],
    "buyer_concentration": [
        (
            "ocp_2024",
            "treguesi R040 (40% e vlerës së kontratave të autoritetit kontraktues është pragu "
            "shembull i OCP-së; projekti e përdor si prag)",
        ),
        ("olaf_2017", "numër i lartë i kontratave për të njëjtin ofertues"),
    ],
}
RED_FLAGS = tuple(FLAG_SOURCES)

# Law No. 04/L-042, Art. 19: value classes by contract type (EUR).
LARGE_FROM = {"works": 500_000}
LARGE_FROM_OTHER = 125_000
MEDIUM_FROM = 10_000
# Art. 44 (ordinary), Art. 46 (accelerated) and Art. 36.3 (price quotation), in days.
OPEN_DAYS = {"ordinary": (20, 40), "accelerated": (10, 15)}
PRICE_QUOTATION_DAYS = 5
# The law counts from the day the notice is sent, the data from the day it is published
# (usually one to three days later), so only a period under half of the shortest lawful
# one is flagged: the European Commission's correction scale treats a cut of 50% or more
# as the most serious.
SHORT_SHARE = 0.5
# A period of hours is almost always a re-published or corrected notice in the archive,
# not a real bidding window; such periods are left to the source check.
PLAUSIBLE_DAYS_FROM = 1.0
# World Bank WPS5243: a winning price 30% or more above the estimate is a red flag. The
# excess must also reach the medium-value threshold, so that small sums are not listed.
ABOVE_ESTIMATE_SHARE = 0.30
ABOVE_ESTIMATE_EUR = MEDIUM_FROM
# OCP R062: a decision period above the upper fence of its procedure type. Only tenders
# of medium or large value are listed.
FENCE_IQR = 1.5
LATE_AWARD_VALUE_FROM = MEDIUM_FROM
# OCP R011: tenders of one buyer, within a short period, each within 1-2% below a
# threshold. Same subject is read from the title, since the archive has no item codes.
SPLIT_BAND = 0.02
SPLIT_DAYS = 90
SPLIT_TITLE_OVERLAP = 0.5
# OCP R040: one supplier above 40% of a buyer's award value in a year; only buyers with
# at least five awarded tenders that year and suppliers with at least two of them.
CONCENTRATION_SHARE = 0.40
CONCENTRATION_BUYER_TENDERS = 5
CONCENTRATION_SUPPLIER_TENDERS = 2

OPEN = "standard_open"
PRICE_QUOTATION = "price_quotation"
NEGOTIATED_WITHOUT_NOTICE = "negotiated_without_notice"
# Words compared without diacritics; these say nothing about the subject.
TITLE_STOPWORDS = frozenset(
    (
        "per",
        "dhe",
        "nga",
        "lot",
        "loti",
        "pjesa",
        "furnizim",
        "furnizimi",
        "sherbime",
        "sherbimet",
        "sherbimi",
        "pune",
        "punet",
        "nevojat",
        "komuna",
        "komunes",
        # Serbian titles of the northern municipalities.
        "nabavka",
        "nabavke",
        "potrebe",
        "opstina",
        "opstine",
        "usluge",
        "radovi",
        "radova",
    )
)


def large_value(category: pd.Series, estimate: pd.Series) -> pd.Series:
    """Whether the estimate is of large value for its contract type (Art. 19)."""
    threshold = category.map(LARGE_FROM).fillna(LARGE_FROM_OTHER)
    return estimate.ge(threshold)


def class_threshold(category: pd.Series, estimate: pd.Series) -> pd.Series:
    """The next value-class threshold above the estimate: medium, else large."""
    large = category.map(LARGE_FROM).fillna(LARGE_FROM_OTHER)
    return pd.Series(np.where(estimate.lt(MEDIUM_FROM), MEDIUM_FROM, large), index=estimate.index)


def legal_days(procedure: pd.Series, large: pd.Series) -> pd.DataFrame:
    """Ordinary and shortest lawful bidding periods, where the law gives them."""
    is_open, quotation = procedure.eq(OPEN), procedure.eq(PRICE_QUOTATION)
    ordinary = np.select(
        [is_open & large, is_open, quotation],
        [OPEN_DAYS["ordinary"][1], OPEN_DAYS["ordinary"][0], PRICE_QUOTATION_DAYS],
        np.nan,
    )
    shortest = np.select(
        [is_open & large, is_open, quotation],
        [OPEN_DAYS["accelerated"][1], OPEN_DAYS["accelerated"][0], PRICE_QUOTATION_DAYS],
        np.nan,
    )
    return pd.DataFrame(
        {"legal_days": ordinary, "shortest_legal_days": shortest}, index=procedure.index
    )


def short_period(tenders: pd.DataFrame) -> pd.DataFrame:
    """Bidding open for under half of the shortest lawful period, with a bid or an award."""
    days = legal_days(
        tenders["procedure_subtype"],
        large_value(tenders["category"], tenders["estimated_value_eur"]),
    )
    open_days = tenders["days_tender_open"]
    ordered = ~tenders["end_before_start"].fillna(False).astype(bool)
    valid = open_days.gt(0) & ordered
    contested = tenders["num_bidders"].ge(1) | tenders["n_awards"].ge(1)
    short = open_days.lt(SHORT_SHARE * days["shortest_legal_days"])
    flag = valid & open_days.ge(PLAUSIBLE_DAYS_FROM) & contested & short
    return days.assign(open_days=open_days.where(valid), short_period=flag)


def far_above_estimate(reviewed: pd.DataFrame) -> pd.Series:
    """Comparable award at least 30% and EUR 10,000 above the estimate."""
    ratio = reviewed["comparable_award_ratio"]
    excess = reviewed["comparable_award_excess_eur"]
    return ratio.ge(1 + ABOVE_ESTIMATE_SHARE) & excess.ge(ABOVE_ESTIMATE_EUR)


def no_public_call(tenders: pd.DataFrame) -> pd.Series:
    """Negotiated procedure without a contract notice, for a contract of large value."""
    large = large_value(tenders["category"], tenders["estimated_value_eur"])
    return tenders["procedure_subtype"].eq(NEGOTIATED_WITHOUT_NOTICE) & large


def award_fences(tenders: pd.DataFrame) -> dict[str, dict]:
    """Per procedure type: typical days from the bid deadline to the award and the fence."""
    days = tenders["days_to_first_award"]
    ordered = ~tenders["end_before_start"].fillna(False).astype(bool)
    fences = {}
    for procedure, values in days.loc[days.ge(0) & ordered].groupby(tenders["procedure_subtype"]):
        q1, q3 = values.quantile([0.25, 0.75])
        fences[str(procedure)] = {
            "awarded_tenders": int(len(values)),
            "median_days": float(values.median()),
            "fence_days": float(q3 + FENCE_IQR * (q3 - q1)),
        }
    return fences


def late_award(tenders: pd.DataFrame, fences: dict[str, dict]) -> pd.DataFrame:
    """Award later than the upper fence of its procedure type, for medium or large value."""
    fence = tenders["procedure_subtype"].map({k: v["fence_days"] for k, v in fences.items()})
    typical = tenders["procedure_subtype"].map({k: v["median_days"] for k, v in fences.items()})
    # A bidding period that ends before it starts makes the delay meaningless.
    ordered = ~tenders["end_before_start"].fillna(False).astype(bool)
    days = tenders["days_to_first_award"].where(tenders["days_to_first_award"].ge(0) & ordered)
    flag = days.gt(fence) & tenders["estimated_value_eur"].ge(LATE_AWARD_VALUE_FROM)
    return pd.DataFrame(
        {
            "days_to_award": days,
            "award_fence_days": fence,
            "typical_award_days": typical,
            "late_award": flag.fillna(False),
        },
        index=tenders.index,
    )


def _title_words(value: object) -> frozenset:
    if value is None or (isinstance(value, float) and value != value):
        return frozenset()
    text = unicodedata.normalize("NFKD", str(value).casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return frozenset(w for w in re.findall(r"[a-z]{3,}", text) if w not in TITLE_STOPWORDS)


def split_groups(tenders: pd.DataFrame) -> pd.DataFrame:
    """Groups of similar tenders of one buyer, each just below a value-class threshold.

    A group starts with a tender within ``SPLIT_BAND`` below its threshold and takes
    the later ones of the same buyer, contract type and threshold that start within
    ``SPLIT_DAYS`` and share at least half of the title words (without the buyer's own
    name and generic words). Only awarded tenders count: a notice republished after it
    drew no bid splits no contract.
    """
    estimate = tenders["estimated_value_eur"]
    threshold = class_threshold(tenders["category"], estimate)
    awarded = tenders["n_awards"].fillna(0).ge(1)
    near = estimate.ge(threshold * (1 - SPLIT_BAND)) & estimate.lt(threshold) & awarded
    columns = ["ocid", "procuring_entity_id", "category", "estimated_value_eur", "title"]
    # The buyer's own name says nothing about what is bought.
    buyer_words = tenders.loc[near, "procuring_entity_name"].map(_title_words)
    title_words = tenders.loc[near, "title"].map(_title_words)
    candidates = tenders.loc[near, columns].assign(
        threshold=threshold.loc[near],
        start=pd.to_datetime(tenders.loc[near, "start_date"], errors="coerce", utc=True),
        words=[words - buyer for words, buyer in zip(title_words, buyer_words)],
    )
    candidates = candidates.dropna(subset=["start", "procuring_entity_id"])
    rows = []
    keys = ["procuring_entity_id", "category", "threshold"]
    for _, group in candidates.sort_values(["start", "ocid"]).groupby(keys, sort=False):
        members = group.to_dict("records")
        used: set[str] = set()
        for i, first in enumerate(members):
            if first["ocid"] in used or not first["words"]:
                continue
            chosen = [first]
            for later in members[i + 1 :]:
                if later["start"] - first["start"] > pd.Timedelta(days=SPLIT_DAYS):
                    break
                shared = len(first["words"] & later["words"])
                if later["ocid"] not in used and shared >= SPLIT_TITLE_OVERLAP * len(
                    first["words"] | later["words"]
                ):
                    chosen.append(later)
            if len(chosen) < 2:
                continue
            used.update(member["ocid"] for member in chosen)
            span = (chosen[-1]["start"] - first["start"]).days
            total = float(sum(member["estimated_value_eur"] for member in chosen))
            for member in chosen:
                rows.append(
                    {
                        "ocid": member["ocid"],
                        "split_group": first["ocid"],
                        "split_group_size": len(chosen),
                        "split_group_days": span,
                        "split_group_value_eur": total,
                        "split_threshold_eur": float(first["threshold"]),
                    }
                )
    return pd.DataFrame(
        rows,
        columns=[
            "ocid",
            "split_group",
            "split_group_size",
            "split_group_days",
            "split_group_value_eur",
            "split_threshold_eur",
        ],
    )


def buyer_concentration(awards: pd.DataFrame) -> pd.DataFrame:
    """Tenders won by a supplier holding over 40% of the buyer's award value that year.

    The share must stay above 40% also without the supplier's largest contract of that
    year, so that one large contract alone does not make a supplier dominant.
    """
    rows = awards.loc[
        awards["procuring_entity_id"].notna() & awards["awarded_value_eur"].gt(0)
    ].copy()
    rows["supplier"] = rows["supplier_uid"].fillna(rows["supplier_party_id"].astype("string"))
    rows["year"] = pd.to_datetime(rows["award_date"], errors="coerce", utc=True).dt.year
    rows = rows.dropna(subset=["supplier", "year"])
    buyer_year = ["procuring_entity_id", "year"]
    # One value per tender and supplier: lots of one tender are one contract here.
    won = rows.groupby([*buyer_year, "supplier", "ocid"], as_index=False)["awarded_value_eur"].sum()
    buyer = won.groupby(buyer_year).agg(
        buyer_value=("awarded_value_eur", "sum"), buyer_tenders=("ocid", "nunique")
    )
    supplier = won.groupby([*buyer_year, "supplier"]).agg(
        supplier_value=("awarded_value_eur", "sum"),
        supplier_tenders=("ocid", "nunique"),
        largest=("awarded_value_eur", "max"),
    )
    supplier = supplier.join(buyer)
    supplier["share"] = supplier["supplier_value"] / supplier["buyer_value"]
    supplier["share_without_largest"] = (supplier["supplier_value"] - supplier["largest"]) / (
        supplier["buyer_value"] - supplier["largest"]
    )
    strong = supplier.loc[
        supplier["share"].gt(CONCENTRATION_SHARE)
        & supplier["share_without_largest"].gt(CONCENTRATION_SHARE)
        & supplier["buyer_tenders"].ge(CONCENTRATION_BUYER_TENDERS)
        & supplier["supplier_tenders"].ge(CONCENTRATION_SUPPLIER_TENDERS)
    ].reset_index()
    flagged = won.merge(strong, on=[*buyer_year, "supplier"])
    flagged = flagged.sort_values("share", ascending=False).drop_duplicates("ocid")
    return flagged.rename(
        columns={
            "share": "concentration_share",
            "share_without_largest": "concentration_share_without_largest",
            "year": "concentration_year",
            "supplier_tenders": "concentration_supplier_tenders",
            "buyer_tenders": "concentration_buyer_tenders",
        }
    )[
        [
            "ocid",
            "concentration_share",
            "concentration_share_without_largest",
            "concentration_year",
            "concentration_supplier_tenders",
            "concentration_buyer_tenders",
        ]
    ].reset_index(drop=True)


def rules() -> dict:
    """The numbers each flag uses, for the manifest."""
    return {
        "short_period": {
            "open_ordinary_days": list(OPEN_DAYS["ordinary"]),
            "open_accelerated_days": list(OPEN_DAYS["accelerated"]),
            "price_quotation_days": PRICE_QUOTATION_DAYS,
            "flagged_below_share_of_shortest": SHORT_SHARE,
            "needs_a_bid_or_award": True,
            "periods_shorter_than_days_left_out": PLAUSIBLE_DAYS_FROM,
        },
        "far_above_estimate": {
            "share_at_least": ABOVE_ESTIMATE_SHARE,
            "eur_at_least": ABOVE_ESTIMATE_EUR,
        },
        "no_public_call": {
            "procedure": NEGOTIATED_WITHOUT_NOTICE,
            "large_from_eur": {"works": LARGE_FROM["works"], "other": LARGE_FROM_OTHER},
        },
        "late_award": {
            "fence_iqr": FENCE_IQR,
            "estimate_from_eur": LATE_AWARD_VALUE_FROM,
            "periods_ending_before_they_start_left_out": True,
        },
        "split_below_threshold": {
            "awarded_tenders_only": True,
            "band_below_threshold": SPLIT_BAND,
            "days": SPLIT_DAYS,
            "title_word_overlap": SPLIT_TITLE_OVERLAP,
            "thresholds_eur": [MEDIUM_FROM, LARGE_FROM_OTHER, LARGE_FROM["works"]],
        },
        "buyer_concentration": {
            "share_above": CONCENTRATION_SHARE,
            "also_without_the_largest_contract": True,
            "buyer_tenders_at_least": CONCENTRATION_BUYER_TENDERS,
            "supplier_tenders_at_least": CONCENTRATION_SUPPLIER_TENDERS,
        },
    }
