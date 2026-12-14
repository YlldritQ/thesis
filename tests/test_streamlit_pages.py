"""Smoke-test every Streamlit page renders without raising an exception.

Uses streamlit.testing.v1.AppTest which executes the page script in-process.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "streamlit_app"))

PAGES = sorted(
    [
        str(p.relative_to(ROOT))
        for p in [
            ROOT / "streamlit_app" / "Home.py",
            *(ROOT / "streamlit_app" / "pages").glob("*.py"),
        ]
    ]
)


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page: str) -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / page), default_timeout=120)
    at.run()
    assert not at.exception, f"{page} raised: {at.exception}"


def test_explore_handles_literal_search_and_no_matches() -> None:
    """Punctuation in user search must not be interpreted as a regular expression."""
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "streamlit_app/pages/2_Explore.py"), default_timeout=120)
    at.run()
    assert not at.exception
    at.text_input[0].input("[").run()
    assert not at.exception
    at.text_input[0].input("__no_such_tender_275841963__").run()
    assert not at.exception
    assert any("Nuk u gjet asnjë tender" in notice.value for notice in at.info)
    assert next(box for box in at.selectbox if box.label == "Zgjidh nga rezultatet").disabled


def test_explore_tender_selector_changes_visible_details() -> None:
    """A visitor can open a different tender without copying an OCID by hand."""
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "streamlit_app/pages/2_Explore.py"), default_timeout=120)
    at.run()
    assert not at.exception
    chooser = next(box for box in at.selectbox if box.label == "Zgjidh nga rezultatet")
    previous = chooser.value
    displayed_choice = chooser.options[1]
    # AppTest select_index uses display strings; the widget's actual value is an OCID.
    chooser.set_value(displayed_choice.rsplit(" · ", 1)[-1]).run()
    assert not at.exception
    assert (
        next(box for box in at.selectbox if box.label == "Zgjidh nga rezultatet").value != previous
    )
    assert any(heading.value in displayed_choice for heading in at.subheader)


def test_explore_opens_explanations_for_the_selected_tender(monkeypatch) -> None:
    """Opening explanations must preserve the searched tender, not show the top-ranked one."""
    from streamlit.runtime.pages_manager import PagesManager
    from streamlit.testing.v1 import AppTest

    # A prior standalone page test can set Streamlit's process-wide navigation mode.
    monkeypatch.setattr(PagesManager, "uses_pages_directory", None)
    at = AppTest.from_file(str(ROOT / "streamlit_app/Home.py"), default_timeout=120)
    at.switch_page("pages/2_Explore.py").run()
    assert not at.exception
    chooser = next(box for box in at.selectbox if box.label == "Zgjidh nga rezultatet")
    displayed_choice = chooser.options[1]
    selected_ocid = displayed_choice.rsplit(" · ", 1)[-1]
    chooser.set_value(selected_ocid).run()
    next(
        button for button in at.button if button.label == "Shpjego pikët e këtij tenderi →"
    ).click().run()
    assert not at.exception
    assert at.text_input(key="anomaly_manual_ocid").value == selected_ocid
    # The linked tender is the main heading above the list settings.
    assert at.header[0].proto.anchor == "tenderi"
    assert at.header[0].value in displayed_choice


def test_anomaly_signal_view_can_show_tenders_below_the_default_threshold() -> None:
    """Selecting a zero-weight diagnostic exposes its matches without lowering the threshold."""
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "streamlit_app/pages/3_Anomalies.py"), default_timeout=120)
    at.run()
    assert not at.exception

    def review_table():
        return next(table.value for table in at.dataframe if "rule_score" in table.value.columns)

    short_open_ocid = "ocds-uhzcmx-616-21-9973-1-1-1"
    # Another view is the default; this checks the retained rule view.
    at.selectbox(key="anomaly_review_view").set_value("priority").run()
    assert at.selectbox(key="anomaly_review_view").value == "priority"
    assert (
        next(metric for metric in at.metric if metric.label == "Tenderë në listë").value
        == "1\u00a0255"
    )

    routine_ocid = "ocds-uhzcmx-00220-24-670-1-1-1"
    at.selectbox(key="anomaly_review_view").set_value("threshold").run()
    historical = review_table().set_index("ocid")
    assert len(historical) == 235
    assert short_open_ocid not in historical.index
    assert historical.at[routine_ocid, "review_priority_score"] == 0.0
    assert historical.at[routine_ocid, "screen_status"].startswith("Përparësi e ulët")

    at.selectbox(key="anomaly_review_view").set_value("signal").run()
    at.multiselect(key="anomaly_review_signals").set_value(["ULTRA_SHORT_OPEN"]).run()
    assert not at.exception

    matches = review_table().set_index("ocid")
    assert len(matches) == 41
    assert matches.at[short_open_ocid, "rule_score"] == 0.0


@pytest.mark.parametrize("page", PAGES)
def test_every_page_shows_caveat(page: str) -> None:
    """Governance promise (review M-24/AM-01): the 'anomaly ≠ fraud' caveat
    must appear on EVERY page, including the ones naming real entities."""
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / page), default_timeout=120)
    at.run()
    import contextlib

    blobs = []
    for attr in ("markdown", "caption", "warning", "info"):
        with contextlib.suppress(Exception):
            blobs += [getattr(e, "value", "") or getattr(e, "body", "") for e in getattr(at, attr)]
    text = " ".join(str(b) for b in blobs).lower()
    assert "anomalia ≠ mashtrim" in text, f"{page} is missing the anomaly-is-not-fraud caveat"


def test_validation_page_omits_invalid_external_claims() -> None:
    """Independent remedy retrieval must remain separate from fraud accuracy."""
    source = (ROOT / "streamlit_app" / "pages" / "6_Validation.py").read_text().lower()
    assert "diskualif" not in source
    assert "etiketa të pavarura" in source
    assert "nuk matin saktësinë e" in source
    assert "load_review_evaluation" in source


def test_dimension_filters_keep_missing_values_explicit_and_selected() -> None:
    """Null and blank metadata must be a visible filter bucket, not dropped."""
    import pandas as pd
    from _bootstrap import (
        UNKNOWN_FILTER_OPTION,
        _dimension_options,
        _selected_filter_mask,
    )

    values = pd.Series(["goods", None, "", "services"])
    options = _dimension_options(values)
    assert options[-1] == UNKNOWN_FILTER_OPTION
    assert _selected_filter_mask(values, options).all()
    assert _selected_filter_mask(values, [UNKNOWN_FILTER_OPTION]).tolist() == [
        False,
        True,
        True,
        False,
    ]


def test_streamlit_cache_token_validates_current_release_before_cache(monkeypatch) -> None:
    """A prior cached frame must not conceal a changed bound artifact."""
    import _bootstrap

    calls: list[tuple[Path, bool]] = []

    class Validated:
        manifest_sha256 = "a" * 64

    def fake_contract(stage: str):
        return type("Contract", (), {"manifest": manifest})()

    def fake_validate(stage: str, *, require_current_provenance: bool):
        calls.append((Path(stage), require_current_provenance))
        return Validated()

    manifest = Path("generation.release.json")
    monkeypatch.setattr(_bootstrap, "_validated_tokens", {})
    monkeypatch.setattr(_bootstrap, "canonical_release_contract", fake_contract)
    monkeypatch.setattr(_bootstrap, "validate_canonical_release", fake_validate)
    assert _bootstrap._release_token(manifest) == "a" * 64
    assert calls == [(Path("bronze"), True)]


def test_streamlit_cache_token_is_revalidated_when_a_bound_file_changes(
    monkeypatch, tmp_path
) -> None:
    """The validated token is reused only while the files on disk are the validated ones."""
    import _bootstrap

    calls: list[str] = []

    class Validated:
        manifest_sha256 = "b" * 64

    def fake_validate(stage: str, *, require_current_provenance: bool):
        calls.append(stage)
        return Validated()

    manifest = tmp_path / "data" / "watched.release.json"
    artifact = tmp_path / "data" / "gold" / "table.parquet"
    package = tmp_path / "src" / "thesis"
    artifact.parent.mkdir(parents=True)
    package.mkdir(parents=True)
    manifest.write_text("{}")
    artifact.write_bytes(b"first")
    (package / "module.py").write_text("VALUE = 1\n")
    # The dependency files are watched in the checkout that holds the package.
    dependency_files = ("pyproject.toml", "requirements.txt", "requirements-lock.txt", "uv.lock")
    for name in dependency_files:
        (tmp_path / name).write_text("first\n")
    monkeypatch.setattr(_bootstrap.paths, "DATA", tmp_path / "data")
    monkeypatch.setattr(_bootstrap, "_PACKAGE_ROOT", package)
    monkeypatch.setattr(_bootstrap, "_validated_tokens", {})
    monkeypatch.setattr(
        _bootstrap,
        "canonical_release_contract",
        lambda stage: type("Contract", (), {"manifest": manifest})(),
    )
    monkeypatch.setattr(_bootstrap, "validate_canonical_release", fake_validate)

    assert _bootstrap._release_token(manifest) == "b" * 64
    assert _bootstrap._release_token(manifest) == "b" * 64
    assert calls == ["bronze"]

    # The publication lock is not a bound artifact.
    (tmp_path / "data" / ".pipeline.lock").write_text("held")
    _bootstrap._release_token(manifest)
    assert calls == ["bronze"]

    artifact.write_bytes(b"changed artifact")
    _bootstrap._release_token(manifest)
    assert calls == ["bronze", "bronze"]

    (package / "module.py").write_text("VALUE = 22\n")
    _bootstrap._release_token(manifest)
    assert calls == ["bronze", "bronze", "bronze"]

    for position, name in enumerate(dependency_files, start=4):
        (tmp_path / name).write_text("changed dependency declaration\n")
        _bootstrap._release_token(manifest)
        assert len(calls) == position, name

    # The same size with another modification time is a change as well.
    before = artifact.stat()
    os.utime(artifact, ns=(before.st_atime_ns, before.st_mtime_ns + 2_000_000_000))
    assert artifact.stat().st_size == before.st_size
    validated = len(calls)
    _bootstrap._release_token(manifest)
    assert len(calls) == validated + 1
    _bootstrap._release_token(manifest)
    assert len(calls) == validated + 1

    # So is another size under the old modification time.
    before = artifact.stat()
    artifact.write_bytes(b"another size under the old time")
    os.utime(artifact, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert artifact.stat().st_mtime_ns == before.st_mtime_ns
    _bootstrap._release_token(manifest)
    assert len(calls) == validated + 2

    # A failed validation is never remembered: the next call validates again.
    def failing_validate(stage: str, *, require_current_provenance: bool):
        calls.append("failed")
        raise RuntimeError("release integrity")

    artifact.write_bytes(b"broken")
    monkeypatch.setattr(_bootstrap, "validate_canonical_release", failing_validate)
    for _ in range(2):
        with pytest.raises(RuntimeError):
            _bootstrap._release_token(manifest)
    assert calls[-2:] == ["failed", "failed"]


def test_methodology_uses_canonical_dq_artifacts() -> None:
    source = (ROOT / "streamlit_app" / "pages" / "5_Methodology.py").read_text()
    for filename in (
        "silver_tenders.dq.md",
        "silver_awards.dq.md",
        "gold_tender_features.dq.md",
        "gold_tender_summary.dq.md",
    ):
        assert filename in source
    assert 'paths.DQ / "summary.md"' not in source
    assert 'paths.DQ / "summary_silver.md"' not in source


def test_ui_does_not_overstate_proxy_or_supplier_identity_evidence() -> None:
    benchmark = (ROOT / "streamlit_app" / "pages" / "7_Krahasimi_i_Modeleve.py").read_text().lower()
    entities = (ROOT / "streamlit_app" / "pages" / "4_Entities.py").read_text().lower()
    assert "me ndërtim" not in benchmark
    assert "identitet robust" not in entities
    assert "nuk vërteton identitetin juridik" in entities


def test_anomaly_page_separates_exact_ensemble_xai_from_rule_proxy_shap() -> None:
    source = (ROOT / "streamlit_app" / "pages" / "3_Anomalies.py").read_text().lower()
    home = (ROOT / "streamlit_app" / "Home.py").read_text().lower()
    assert "si u llogaritën pikët e kombinuara" in source
    assert "riprodhon saktësisht pikët e publikuara" in source
    assert "nuk shpjegon pikët e kombinuara" in source
    assert "krahasimi i veçorive të tenderit" in source
    assert "3/4 detektorë" not in source
    assert 'model_agreement_count"] >= 3' not in source
    assert 'model_agreement_count"] >= minimum_model_agreement' in source
    assert "katër detektorëve" not in home
    assert "{ensemble_family_count} modele për zbulimin e anomalive" in home


def test_benchmark_page_cache_is_keyed_by_release_digest() -> None:
    source = (ROOT / "streamlit_app" / "pages" / "7_Krahasimi_i_Modeleve.py").read_text()
    assert "def load_benchmark_bundle(release_sha256: str)" in source
    assert "manifest_sha256" in source
    assert "readers.load_benchmark_bundle()" in source
    assert ".__wrapped__" not in source


@pytest.mark.parametrize(
    ("page", "forbidden"),
    [
        ("Home.py", "11 rregulla"),
        ("Home.py", "pragun 0.7"),
        ("Home.py", "të gjithë tenderët publikë të kosovës"),
        ("pages/7_Krahasimi_i_Modeleve.py", "kjo simulon përdorimin real"),
        ("pages/8_Fjalori.py", "të gjithë tenderët publikë të kosovës"),
    ],
)
def test_cautious_ui_claims_do_not_regress(page: str, forbidden: str) -> None:
    source = (ROOT / "streamlit_app" / page).read_text().lower()
    assert forbidden not in source


@pytest.mark.parametrize(
    ("page", "forbidden"),
    [
        ("Home.py", "vlera totale e kontraktuar"),
        ("pages/1_Overview.py", "tenderë të kontraktuar"),
        ("pages/1_Overview.py", "vlera e kontraktuar"),
        ("pages/2_Explore.py", "detajet e kontratës"),
        ("pages/2_Explore.py", "vlera e kontraktuar"),
        ("pages/3_Anomalies.py", "kontraktuar në fund"),
        ("pages/3_Anomalies.py", "vlera e kontraktuar"),
    ],
)
def test_award_objects_are_not_presented_as_contracts(page: str, forbidden: str) -> None:
    source = (ROOT / "streamlit_app" / page).read_text().lower()
    assert forbidden not in source

    home = (ROOT / "streamlit_app" / "Home.py").read_text().lower()
    assert "vendim për dhënien e kontratës" in home
    assert all(status in home for status in ("nënshkruar", "zbatuar", "kryer pagesa"))


def test_anomaly_page_explains_the_complaint_model_score() -> None:
    """The complaint view shows what raised or lowered the selected tender's score."""
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "streamlit_app/pages/3_Anomalies.py"), default_timeout=120)
    at.run()
    assert not at.exception
    # The page opens on the one-bidder list; the complaint model is its own view.
    at.selectbox(key="anomaly_review_view").set_value("complaint_model").run()
    assert not at.exception
    assert any(
        expander.label == "Çfarë e ngriti ose e uli vlerësimin e modelit?"
        for expander in at.expander
    )
    assert any("E ngritën më shumë" in block.value for block in at.markdown)
    caption = next(c.value for c in at.caption if "vlera SHAP të modelit të ankesave" in c.value)
    assert "+0,40 nuk do të thotë rritje prej 40%" in caption
    assert any(
        "Votat e katër modeleve për anomali llogariten veçmas" in m.value for m in at.markdown
    )
    # The explanation must not be read as a cause or as evidence about the tender.
    assert "nuk është" in caption and "provë për tenderin" in caption
    assert "pas hapjes së ofertave" in caption


def test_municipality_page_compares_all_38_municipalities() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "streamlit_app/pages/9_Komunat.py"), default_timeout=120)
    at.run()
    assert not at.exception
    metrics = {metric.label: metric.value for metric in at.metric}
    assert metrics["Komuna me tenderë në përzgjedhje"] == "38 / 38"
    table = at.dataframe[0].value
    assert len(table) == 38 and table["Komuna"].is_unique
    assert {"Me një ofertues (%)", "Me ankesë (%)", "Banorë (2024)"} <= set(table.columns)
    assert int(table["Banorë (2024)"].sum()) == 1602515
    # The comparison must not be read as a ranking of legality.
    assert any("nuk është renditje e ligjshmërisë" in block.value for block in at.info)
    # The map carries the attribution its licence requires.
    assert any("geoBoundaries" in c.value and "OpenStreetMap" in c.value for c in at.caption)
    at.selectbox(key="municipality_metric").set_value("Tenderë me ankesë të regjistruar (%)").run()
    at.selectbox(key="municipality_selected").set_value("Mitrovicë e Veriut").run()
    assert not at.exception
