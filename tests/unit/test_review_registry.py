import io
from zipfile import ZipFile

import pytest

from procurement_review.review_registry import normalize_tender, parse_export, parse_page


def page(*, tender="600/ABC-25-12-1-2-1", status="Në proces", panel="", count=1):
    return f"""<tr class="view"><td>123/25</td><td>Titull &amp; tjetër</td>
    <td>Autoriteti</td><td>Ofertuesi</td><td>12/02/2025</td><td>{status}</td></tr>
    <tr class="fold"><td><table><tr><td>Numri Prokurimit</td><td>{tender}</td></tr></table>
    <div id="ankesa_1"><a href="/sq/ProcurementActivities/Download/abc">Ankesë.pdf</a></div>
    <div id="vendimieksperteve_1">{panel}</div>
    <a href="/sq/ProcurementActivities/ExportDetailsPA/aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee">Eksporto</a>
    </td></tr>Janë Shfaqur 1 deri {count} nga 1 Ankesa""".encode()


@pytest.mark.parametrize("status", ["Në proces", "Përfunduar", "Refuzuar", "Tërhequr"])
def test_complaint_positive_does_not_require_a_final_panel_document(status):
    result = parse_page(page(status=status))
    row = result["records"][0]
    assert row["case_number"] == "123/25"
    assert row["tender_id_printed"] == "600/ABC-25-12-1-2-1"
    assert row["filed_date"] == "2025-02-12"
    assert row["status"] == status
    assert row["panel_present"] is False
    assert row["complaint_urls"] == [
        "https://oshp.rks-gov.net/sq/ProcurementActivities/Download/abc"
    ]


def test_panel_metadata_does_not_replace_complaint_identity_or_date():
    result = parse_page(
        page(
            panel='<td>999/26</td><td>22/10/2026</td><a href="/sq/ProcurementActivities/Download/def">Decision.pdf</a>'
        )
    )
    row = result["records"][0]
    assert (row["case_number"], row["filed_date"]) == ("123/25", "2025-02-12")
    assert row["panel_present"]


def test_parser_rejects_missing_identity_and_pagination_drift():
    with pytest.raises(ValueError, match="row count"):
        parse_page(page(count=2))
    with pytest.raises(ValueError, match="stable case"):
        parse_page(page().replace(b"ExportDetailsPA/", b"other/"))
    with pytest.raises(ValueError, match="pagination"):
        parse_page(b"<html>Service unavailable</html>")


def test_identifier_normalization_does_not_fuzzy_merge_names_or_numbers():
    assert normalize_tender(" 600/ABC – 25-12-1-2-1 ") == "600/abc-25-12-1-2-1"
    assert normalize_tender("600-25-12-1-2-1") != normalize_tender("600/25-12-1-2-1")
    assert normalize_tender("Bifurkacioni-25-12") != normalize_tender("Birfukacioni-25-12")


def workbook(*, formula=False):
    names = [
        "Numri Prokurimit",
        "Aktiviteti i prokurimit",
        "OE Ankues",
        "Data e pranimit të ankesës",
        "Statusi",
        "Autoritetet kontraktuese",
        "123/25",
        "Title",
        "Company",
        "12/02/2025",
        "Në shqyrtim",
        "Buyer",
    ]
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    shared = f'<sst xmlns="{ns}">' + "".join(f"<si><t>{n}</t></si>" for n in names) + "</sst>"
    rows = []
    for offset in (0, 6):
        rows.append(
            "<row>"
            + "".join(
                f'<c r="{chr(65 + i - offset)}{offset // 6 + 1}" t="s">{"<f>1</f>" if formula else ""}<v>{i}</v></c>'
                for i in range(offset, offset + 6)
            )
            + "</row>"
        )
    sheet = f'<worksheet xmlns="{ns}"><sheetData>{"".join(rows)}</sheetData></worksheet>'
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as zipped:
        zipped.writestr("xl/sharedStrings.xml", shared)
        zipped.writestr("xl/worksheets/sheet1.xml", sheet)
    return buffer.getvalue()


def test_mislabeled_export_column_is_case_number_never_procurement_link():
    row = parse_export(workbook())[0]
    assert row["case_number"] == "123/25"
    assert row["filed_date"] == "2025-02-12"
    assert not any("tender" in key for key in row)
    with pytest.raises(ValueError, match="Formula"):
        parse_export(workbook(formula=True))


def test_nonstandard_source_protocol_is_retained_with_stable_identity():
    result = parse_page(page().replace(b"123/25", b"26-1/25"))
    assert result["records"][0]["case_number_standard"]
    unusual = parse_page(page().replace(b"123/25", b"230//18"))["records"][0]
    assert unusual["case_number"] == "230//18"
    assert unusual["case_number_standard"] is False
    assert unusual["registry_case_id"] == "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"


def test_export_sparse_blank_cells_keep_column_meaning():
    raw = workbook()
    source = ZipFile(io.BytesIO(raw))
    output = io.BytesIO()
    with ZipFile(output, "w") as target:
        for name in source.namelist():
            body = source.read(name)
            if name.endswith("sheet1.xml"):
                body = body.replace(b'<c r="F2" t="s"><v>11</v></c>', b"")
            target.writestr(name, body)
    row = parse_export(output.getvalue())[0]
    assert row["buyer"] == ""
    assert row["filed_date"] == "2025-02-12"
    assert row["status"] == "Në shqyrtim"


def test_transport_failures_are_bounded_recorded_and_never_a_complete_snapshot(
    tmp_path, monkeypatch
):
    import json
    import subprocess

    from procurement_review.review_registry import Capture

    attempts = []

    def timeout(command, **kwargs):
        attempts.append(command)
        raise subprocess.TimeoutExpired(command, 35, output=b"partial body")

    monkeypatch.setattr(subprocess, "run", timeout)
    output = tmp_path / "capture"
    with pytest.raises(RuntimeError, match="Failed source"):
        Capture(output, interval=0).fetch(
            "https://oshp.rks-gov.net/sq/ProcurementActivities/Search", "page-0001"
        )
    assert len(attempts) == 3
    failure = json.loads((output / "page-0001.failure.json").read_text())
    assert len(failure["attempts"]) == 3
    assert not list((output / "raw").iterdir())
    assert not (output / "manifest.json").exists()


@pytest.mark.parametrize("change_after", [False, True])
def test_complete_manifest_requires_matching_before_and_after_export(
    tmp_path, monkeypatch, change_after
):
    import hashlib
    from datetime import date

    from procurement_review import review_registry as module

    def fetch(self, url, name):
        body = page() if "page-" in name else name.encode()
        return body, {
            "source_url": url,
            "source_sha256": hashlib.sha256(body).hexdigest(),
            "observed_at": "2026-11-12T14:00:00+00:00",
        }

    def exported(body):
        row = module.parse_page(page())["records"][0]
        if body == b"export-after" and change_after:
            row["case_number"] = "124/25"
        return [row]

    monkeypatch.setattr(module.Capture, "fetch", fetch)
    monkeypatch.setattr(module, "parse_export", exported)
    output = tmp_path / "capture"
    if change_after:
        with pytest.raises(ValueError, match="exports differ"):
            module.collect(output, date(2026, 11, 11))
        assert not (output / "manifest.json").exists()
        assert not (output / "complaints.csv").exists()
    else:
        result = module.collect(output, date(2026, 11, 11))
        assert result["complete_census"] is True
        assert result["cases"] == 1
        assert result["coverage_start"] == "2019-12-12"
        assert (
            result["cases_sha256"]
            == hashlib.sha256((output / "complaints.csv").read_bytes()).hexdigest()
        )
