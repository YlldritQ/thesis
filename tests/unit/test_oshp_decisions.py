"""Complaint outcomes from the OSHP register: parsing pages, reading rulings, mapping categories."""

from __future__ import annotations

from procurement_review.oshp_decisions import (
    BASE_URL,
    classify_decision,
    complaint_result,
    number_key,
    parse_register,
    tender_result,
)

PAGE = """
<table><tbody>
<tr> <td data-toggle="collapse" data-target="#demo1" class="accordion-toggle">Numri Prokurimit</td>
     <td data-label="">617-25-8201-5-1-1</td> </tr>
<tr> <td>Titulli i aktivitetit t&#235; prokurimit</td> <td>Rregullimi i Tregut</td> </tr>
<tr> <td>Data e pranimit t&#235; ankes&#235;s</td> <td>02/10/2025</td> </tr>
<tr> <td>Statusi i ankes&#235;s</td> <td class="green-status">P&#235;rfunduar</td> </tr>
<tr> <td>Raporti i ekspertit</td> <td> <a href="/sq/ProcurementActivities/Download/62150df0-96a9-f011-b5d7-005056ba09d5">Raporti.pdf</a> </td> </tr>
<tr> <td>Vendimi i PSH-s&#235;</td> <td>978/25</td> </tr>
<tr> <td>Vendimet e PSH-s&#235;</td> <td>
  <a href="/sq/ProcurementActivities/Download/d3785bde-63df-f011-9650-0050569ab7ed">Decision 0978.25.pdf</a>
  <a href="/sq/ProcurementActivities/Download/a5ee1f15-0bca-f011-b5d9-005056ba09d5">Vendimi_2025 0978.pdf</a>
</td> </tr>
<tr> <td>Data e njoftimit t&#235; PSH-s&#235;</td> <td>25/11/2025</td> </tr>
<tr> <td data-toggle="collapse" data-target="#demo2" class="accordion-toggle">Numri Prokurimit</td>
     <td data-label="">617-25-8201-5-1-1</td> </tr>
<tr> <td>Vendimi i PSH-s&#235;</td> <td>1001/25</td> </tr>
</tbody></table>
"""


def test_a_register_page_gives_one_record_per_complaint():
    first, second = parse_register(PAGE)
    assert first["procurement_number"] == "617-25-8201-5-1-1"
    assert first["title"] == "Rregullimi i Tregut"
    assert first["filed"] == "02/10/2025" and first["status"] == "Përfunduar"
    assert first["case_number"] == "978/25" and first["decision_date"] == "25/11/2025"
    assert [name for _, name in first["decisions"]] == [
        "Decision 0978.25.pdf",
        "Vendimi_2025 0978.pdf",
    ]
    assert first["decisions"][0][0].startswith(BASE_URL + "/sq/ProcurementActivities/Download/")
    assert len(first["expert_reports"]) == 1
    assert second["case_number"] == "1001/25" and second["decisions"] == []
    assert parse_register("<html>no results</html>") == []


def test_procurement_numbers_compare_without_case_or_spaces():
    assert number_key(" 214 12 921 111 ") == number_key("21412921111")
    assert number_key("KEK-25-1") == number_key("kek-25-1")


def _decision(ruling: str, reasoning: str = "Arsyetim\nNë arsyetim përmendet çdo gjë.") -> str:
    return f"Paneli Shqyrtues ... me 25.11.2025, mori:\nVendim\n{ruling}\n{reasoning}"


def test_rulings_are_read_from_the_operative_part():
    upheld = _decision("1. Aprovohet si e bazuar ankesa e OE. 2. Kthehet në rivlerësim.")
    assert classify_decision(upheld)[0] == "upheld"
    partly = _decision("1. Ankesa aprovohet pjesërisht si e bazuar.")
    assert classify_decision(partly)[0] == "partly_upheld"
    rejected = _decision("1. Refuzohet si e pabazuar ankesa e OE; vërtetohet vendimi i AK.")
    assert classify_decision(rejected)[0] == "rejected"
    late = _decision("1. Hidhet poshtë ankesa si e paafatshme.")
    assert classify_decision(late)[0] == "dismissed"
    # A settlement after the expert recommended approving the complaint.
    settled = _decision(
        "1. Përfundon procedura e shqyrtimit për shkak të pajtimit të arritur mes palëve.",
        "Arsyetim\nEksperti rekomandoi: Ankesa të aprovohet si e bazuar;",
    )
    assert classify_decision(settled)[0] == "settled_expert_upheld"
    # Words in the reasoning do not decide the ruling.
    reasoning_only = _decision(
        "1. Refuzohet si e pabazuar ankesa.",
        "Arsyetim\nAnkuesi kërkoi që ankesa të aprovohet si e bazuar.",
    )
    assert classify_decision(reasoning_only)[0] == "rejected"
    assert classify_decision("")[0] == "unclear"


def test_decision_categories_give_the_outcome_of_complaints_and_tenders():
    assert complaint_result({1}) == "successful"
    assert complaint_result({3, 16}) == "successful"
    # A successful category wins over a confirming one recorded for the same complaint.
    assert complaint_result({2, 4}) == "successful"
    assert complaint_result({4}) == "not_successful"
    assert complaint_result({5, 7}) == "not_successful"
    assert complaint_result(set()) == "unknown"
    assert tender_result(["not_successful", "successful"]) == "successful"
    assert tender_result(["unknown", "not_successful"]) == "not_successful"
    assert tender_result(["unknown"]) == "unknown"
    assert tender_result([]) == "unknown"


def test_the_download_skips_decisions_older_than_the_given_day():
    from scripts.capture_oshp_decisions import _decided_on_or_after

    assert _decided_on_or_after({"decision_date": "21/08/2025"}, "2025-06-01")
    assert _decided_on_or_after({"decision_date": "01/06/2025"}, "2025-06-01")
    assert not _decided_on_or_after({"decision_date": "29/05/2025"}, "2025-06-01")
    # Without a date the decision is requested; without a start day every one is.
    assert _decided_on_or_after({"decision_date": ""}, "2025-06-01")
    assert _decided_on_or_after({"decision_date": "29/05/2025"}, None)


def test_a_ruling_that_changes_the_procedure_is_told_apart_from_one_that_does_not():
    from procurement_review.oshp_decisions import categories_change_procedure, changes_procedure

    changed = _decision(
        "1. Aprovohet si e bazuar ankesa. 2. Anulohet B58 dhe kthehet në rivlerësim."
    )
    assert changes_procedure(changed)[0]
    dossier = _decision(
        "1. Aprovohet si e bazuar ankesa, ndërsa AK të bëjë përmirësimet në dosje të tenderit "
        "dhe të zgjasë afatin për ofertim."
    )
    assert changes_procedure(dossier)[0]
    in_force = _decision(
        "1. Aprovohet si pjesërisht e bazuar ankesa. 2. Mbetet në fuqi B58 Njoftimi mbi "
        "Vendimin e AK. 3. Kthehet tarifa ankimore."
    )
    assert not changes_procedure(in_force)[0]
    assert categories_change_procedure({3})
    assert categories_change_procedure({1})
    assert not categories_change_procedure({1, 4})
    assert not categories_change_procedure({2})
    assert not categories_change_procedure({2, 4})
