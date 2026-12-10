import json

import pytest
from scripts.check_flagged_tender_documents import (
    NoticeHTML,
    b08_fields,
    b52_lot_amounts,
    b52_offer_counts,
    exact_pdf_tender_id,
    framework_checkbox,
)
from scripts.evaluate_review_outcomes import blind, population_bounds

from thesis.lineage import file_sha256


def test_b08_preserves_lot_starting_on_a_new_pdf_page():
    text = (
        "Nr. i pjesës: 1\n"
        "Numri i tenderëve të pranuar: 3\n"
        "Vlera e përgjithshme e kontratës: 12,847.84 EUR\n"
        "\fNr. i pjesës: 2\n"
        "Numri i tenderëve të pranuar: 2\n"
        "Vlera e përgjithshme e kontratës: 5.100,00 EUR\n"
    )

    lots = b08_fields(text)

    assert [lot["lot_display"] for lot in lots] == ["1", "2"]
    assert [lot["offers_received"] for lot in lots] == [3, 2]
    assert [lot["award_value_eur"] for lot in lots] == ["12847.84", "5100.00"]


def test_framework_checkboxes_use_printed_layout_not_notice_title():
    assert framework_checkbox("  Krijimin e kontratës publike kornizë\n    \uf054\n") is True
    assert framework_checkbox("  Krijimin e kontratës publike kornizë\n    \uf0a3\n") is False
    assert (
        framework_checkbox(" Krijimin e kontratës publike kornizë: Po \uf0a3   Jo \uf054") is False
    )
    assert (
        framework_checkbox(" Krijimin e kontratës publike kornizë: Po \uf054   Jo \uf054") is None
    )
    assert framework_checkbox("Kontratë kornizë për karburante") is None


def test_exact_pdf_identity_rejects_substrings_of_another_tender_id():
    tender_id = "208 Udheheqesi-25-5021-1-2-1"
    assert (
        exact_pdf_tender_id("Nr i Prokurimit: 208\nUdheheqesi-25-5021-1-2-1/C108", tender_id)
        is False
    )
    assert exact_pdf_tender_id("Nr i Prokurimit: 208\nUdheheqesi-25-5021-1-2-1", tender_id) is True
    assert exact_pdf_tender_id("Nr i Prokurimit: 208 Udheheqesi-25-5021-1-2-10", tender_id) is False


def test_b52_values_remain_with_the_printed_groups_across_page_breaks():
    text = (
        " Grupi No.: 1\n"
        " Grupi: LOT 2 - Segmenti i parë\n"
        " Data e nënshkrimit te kontratës: 18.09.2025\n"
        " Vlera e përgjithshme e kontratës 19,795.00 EUR\n"
        "\fGrupi No.: 2\n"
        " Grupi: LOT 6 - Segmenti\n i dytë\n"
        " Data e nënshkrimit te kontratës: 18.09.2025\n"
        " Vlera e përgjithshme e kontratës 9.855,00 EUR\n"
    )

    lots = b52_lot_amounts(text)

    assert [lot["group_number"] for lot in lots] == ["1", "2"]
    assert [lot["group_title"] for lot in lots] == [
        "LOT 2 - Segmenti i parë",
        "LOT 6 - Segmenti i dytë",
    ]
    assert [lot["award_value_eur"] for lot in lots] == ["19795.00", "9855.00"]


def test_b52_offer_counts_keep_printed_groups_and_reject_inconsistent_counts():
    received = "Numri i tenderëve te pranuar"
    responsive = "Numri i tenderëve të përgjegjshëm"
    text = (
        f"{received}: Shih Nenin IV.3)\n"
        f"{responsive}: Shih Nenin IV.3)\n"
        " Grupi No.: 2\n"
        " Grupi: LOT 6\n"
        f" {received}: 6\n"
        f" {responsive}: 1\n"
        "\fGrupi No.: 3\n"
        f" {received}: 2\n"
        f" {responsive}: 3\n"
        "\fGrupi No.: 4\n"
        f" {received}: 3\n"
        "\fGrupi No.: 5\n"
        f" {received}: 4\n"
        f" {received}: 5\n"
        f" {responsive}: 1\n"
    )

    assert b52_offer_counts(text) == [
        {"group_number": "2", "group_title": "LOT 6", "offers_received": 6, "responsive_offers": 1}
    ]
    assert b52_offer_counts(f"{received}: 3\n{responsive}: 2") == [
        {"group_number": None, "group_title": None, "offers_received": 3, "responsive_offers": 2}
    ]


def test_notice_parser_accepts_older_albanian_pdf_control():
    parser = NoticeHTML("https://e-prokurimi.rks-gov.net/SPIN_PROD/example")
    parser.feed(
        '<a id="uiDokumentPodaci_uiDocumentCtl_uiOpenDocumentPdf" title="PDF" '
        'href="javascript:WebForm_DoPostBackWithOptions(new WebForm_PostBackOptions('
        '&quot;uiDokumentPodaci$uiDocumentCtl$uiOpenDocumentPdf&quot;, &quot;&quot;))">'
        "<span>Shqip</span></a>"
    )

    assert parser.controls["notice_pdf"] == "uiDokumentPodaci$uiDocumentCtl$uiOpenDocumentPdf"


def test_census_bounds_preserve_unknown_judgments():
    assert population_bounds(population=10, sample=10, confirmed=3, unknown=2) == (3, 5)


def test_queue_difference_can_be_verified_without_sampling_the_shared_queue(tmp_path):
    packet = tmp_path / "packet"
    packet.mkdir()
    reviewer = packet / "reviewer.csv"
    reviewer.write_text("review_id,ocid\nR0001,t1\nR0002,t2\n", encoding="utf-8")
    membership = packet / "membership.csv"
    membership.write_text(
        "review_id,ocid,stratum,population_count\n"
        "R0001,t1,baseline_only,1\nR0002,t2,candidate_only,1\n",
        encoding="utf-8",
    )
    study = {
        "baseline": "baseline",
        "candidate": "candidate",
        "budget": 3,
        "comparison_only": True,
        "endpoint": "official_corrective_action",
        "initial_membership_csv_sha256": file_sha256(membership),
        "initial_reviewer_csv_sha256": file_sha256(reviewer),
        "population_by_stratum": {
            "shared": 2,
            "baseline_only": 1,
            "candidate_only": 1,
            "neither": 4,
        },
        "sample_count_by_stratum": {
            "shared": 0,
            "baseline_only": 1,
            "candidate_only": 1,
            "neither": 0,
        },
    }
    (packet / "study.json").write_text(json.dumps(study), encoding="utf-8")
    reviews = tmp_path / "reviews.csv"
    reviews.write_text(
        "review_id,ocid,evidence_urls,access_scope,verified_facts,judgement,rationale\n"
        "R0001,t1,https://example.org,registry,found,documented_concern,order\n"
        "R0002,t2,,,,unresolved,unavailable\n",
        encoding="utf-8",
    )

    output = tmp_path / "results"
    blind(packet, [reviews], output)

    result = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    assert result["estimated_cases_range"]["baseline_queue"] is None
    assert result["population_bounds_95"]["candidate_minus_baseline"] == [-1, 0]

    membership.write_text(
        membership.read_text(encoding="utf-8").replace("baseline_only,1", "shared,2", 1),
        encoding="utf-8",
    )
    rejected = tmp_path / "tampered"
    with pytest.raises(ValueError, match="membership changed"):
        blind(packet, [reviews], rejected)
    assert not rejected.exists()
