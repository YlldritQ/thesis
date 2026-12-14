"""A first-time visitor reaches a flagged tender in three steps: signal, tender, reason."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "streamlit_app"))

ARTIFACT = ROOT / "data/models/anomaly_overview"
PAGE = ROOT / "streamlit_app/pages/0_Gjej_anomali.py"
DETAIL = ROOT / "streamlit_app/pages/3_Anomalies.py"
HOME = ROOT / "streamlit_app/Home.py"
from procurement_review.anomaly_overview import SIGNALS as ALL_SIGNALS  # noqa: E402

# The signals this build could compute; the bid comparison may not have been built yet.
_AVAILABLE = json.loads((ARTIFACT / "manifest.json").read_text())["available_signals"]
SIGNALS = tuple(key for key in ALL_SIGNALS if key in _AVAILABLE)


def _number(text: str) -> int:
    return int("".join(text.split()))


def _listed(at) -> int:
    """The number of tenders the page says are in the list."""
    line = next(b.value for b in at.markdown if " në listë**" in b.value)
    return _number(re.match(r"\*\*([\d\s]+) tenderë? në listë\*\*", line).group(1))


def _table(at) -> pd.DataFrame:
    return next(frame.value for frame in at.dataframe if "Titulli i tenderit" in frame.value)


def _overview() -> pd.DataFrame:
    return pd.read_csv(ARTIFACT / "tenders.csv", dtype={"split_group": "string"})


def _first(overview: pd.DataFrame) -> pd.Series:
    """The tender at the top of the list of all signals."""
    return overview.sort_values(
        ["red_flags", "signals", "estimated_value_eur", "ocid"],
        ascending=[False, False, False, True],
    ).iloc[0]


def test_guided_page_leads_from_a_signal_to_a_tender_and_its_reasons() -> None:
    from streamlit.testing.v1 import AppTest

    overview = _overview()
    counts = json.loads((ARTIFACT / "manifest.json").read_text())["counts"]
    at = AppTest.from_file(str(PAGE), default_timeout=300)
    at.run()
    assert not at.exception

    # Three numbered steps, in order.
    assert [heading.value[0] for heading in at.subheader] == ["1", "2", "3"]

    # Step 1: every kind of signal with its number of tenders; all of them to begin with.
    choice = at.radio(key="demo_signal")
    assert choice.value == "all" and len(choice.options) == 1 + len(SIGNALS)
    for label, key in zip(choice.options[1:], SIGNALS):
        assert _number(label.rsplit("·", 1)[1].replace("tenderë", "")) == counts[key]["tenders"]
    assert _number(choice.options[0].rsplit("·", 1)[1].replace("tenderë", "")) == len(overview)
    # The explanation says what the signal is, why it matters, what to check and what it
    # does not show.
    assert any(b.value.startswith("**Pse ka rëndësi.**") for b in at.markdown)
    assert any(b.value.startswith("**Çfarë të kontrolloni.**") for b in at.markdown)
    assert any(c.value.startswith("Çfarë nuk tregon:") for c in at.caption)

    # Step 2: with no filter, the list holds exactly the number promised in step 1.
    assert at.selectbox(key="demo_value").value == 0
    assert _listed(at) == len(overview)
    table = _table(at)
    # How many red flags and signals a tender has sits beside its title.
    assert list(table.columns[:5]) == [
        "Titulli i tenderit",
        "Flamuj të kuq",
        "Votimi",
        "CatBoost",
        "Numri i sinjaleve",
    ]
    assert table["Llojet e sinjaleve"].str.len().gt(0).all()
    assert table["Titulli i tenderit"].ne("").all()
    # No supplier is named in a list of signals.
    assert not [column for column in table.columns if "furnizues" in column.lower()]
    assert any("Klikoni kutinë në fillim të një rreshti" in c.value for c in at.caption)

    # Step 3: the first tender of the list is explained without any further click.
    most = _first(overview)
    reasons = [block.value for block in at.markdown if "**Burimi** ·" in block.value]
    assert any(f"Sinjalet e këtij tenderi ({most['signals']})" in b.value for b in at.markdown)
    # Every signal has a visible next step. Only rules have a published source.
    assert sum("**Çfarë të kontrolloni** ·" in b.value for b in at.markdown) == most["signals"]
    assert len(reasons) == most["red_flags"]
    assert all("**Kufizimi** ·" in reason for reason in reasons)
    assert any("](https://" in reason for reason in reasons)
    assert any(b.value.startswith("Vlera e parashikuar: **") for b in at.markdown)
    assert any("Vendimi për dhënien e kontratës: **" in b.value for b in at.markdown)
    assert any(most["ocid"] in caption.value for caption in at.caption)
    assert any("Po shfaqet tenderi i parë i listës" in caption.value for caption in at.caption)
    notice = at.get("link_button")
    if isinstance(most["notice_url"], str) and most["notice_url"]:
        assert len(notice) == 1 and notice[0].proto.url == most["notice_url"]
        assert notice[0].proto.url.startswith("https://e-prokurimi.rks-gov.net/")
    else:
        assert not notice
        assert any("Të dhënat nuk kanë lidhje" in caption.value for caption in at.caption)
    assert any("jo konstatim shkeljeje" in caption.value for caption in at.caption)

    # Choosing one kind of signal shows that list in full, in its own order, with its own
    # fact beside the title and the source under the explanation.
    from _signals import ORDER

    first_fact = {
        "expensive_bid_won": "Dallimi (€)",
        "short_period": "Afati (ditë)",
        "far_above_estimate": "Tejkalimi (€)",
        "no_public_call": "Vlera sipas vendimit (€)",
        "late_award": "Vendimi pas (ditë)",
        "one_bidder_at_estimate": "Çmimi (% e vlerës",
        "split_below_threshold": "Tenderë në grup",
        "identical_bids": "Çmimi identik (€)",
        "buyer_concentration": "Pjesa e fituesit (%)",
        "likely_complaint": "Vlerësimi i modelit",
        "unusual_for_models": "Modele që përputhen",
    }
    assert set(first_fact) == set(ALL_SIGNALS)
    for key in SIGNALS:
        columns, ascending, _ = ORDER[key]
        at.radio(key="demo_signal").set_value(key).run()
        assert not at.exception
        assert _listed(at) == counts[key]["tenders"]
        table = _table(at)
        assert table.columns[1].startswith(first_fact[key]) and "Numri i sinjaleve" in table.columns
        first = (
            overview.loc[overview[key]]
            .sort_values([*columns, "ocid"], ascending=[*ascending, True])
            .iloc[0]
        )
        assert any(first["ocid"] in caption.value for caption in at.caption), key
        assert any(caption.value.startswith("Burimi: ") for caption in at.caption), key

    # A value filter narrows the list and says out of how many.
    at.radio(key="demo_signal").set_value("unusual_for_models").run()
    at.selectbox(key="demo_value").set_value(100_000).run()
    unusual = overview.loc[overview["unusual_for_models"]]
    large = unusual.loc[unusual["estimated_value_eur"].ge(100_000)]
    assert _listed(at) == len(large)
    assert any(
        f"nga {len(unusual):,}".replace(",", "\u00a0") + " para filtrimit" in b.value
        for b in at.markdown
    )
    # Year and search narrow it further; a search with no match explains what to do.
    year = int(large["year"].max())
    at.selectbox(key="demo_year").set_value(year).run()
    assert _listed(at) == int(large["year"].eq(year).sum())
    at.text_input(key="demo_query").input("[").run()
    assert not at.exception
    at.text_input(key="demo_query").input("__no_such_tender_275841963__").run()
    assert not at.exception
    assert any("Asnjë tender nuk përputhet" in notice.value for notice in at.info)
    assert any("Të gjitha vitet" in notice.value for notice in at.info)
    assert not at.get("link_button")


def test_search_finds_names_typed_without_albanian_letters() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(PAGE), default_timeout=300)
    at.run()
    at.text_input(key="demo_query").input("Prishtinë").run()
    with_letters = _listed(at)
    at.text_input(key="demo_query").input("prishtine").run()
    assert not at.exception
    assert _listed(at) == with_letters > 100


def test_examples_and_reset_work_without_enabling_speaker_notes() -> None:
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(PAGE), default_timeout=180).run()
    for label, number in [
        ("Liceu Artistik", "616-25-4150-5-1-1"),
        ("Brezovicë", "210-25-8078-1-2-1"),
    ]:
        next(button for button in app.button if button.label == label).click().run()
        assert not app.exception and not app.get("component_instance")
        assert _listed(app) == 1 and any(number in c.value for c in app.caption)
    app.text_input(key="demo_query").input("210-25-8078-1-2-1").run()
    assert _listed(app) == 1
    next(
        button for button in app.button if button.label == "Pastro filtrat dhe kërkimin"
    ).click().run()
    assert not app.exception and _listed(app) == len(_overview())


def test_guided_page_opens_on_the_signal_chosen_on_the_home_page() -> None:
    from streamlit.testing.v1 import AppTest

    overview = _overview()
    at = AppTest.from_file(str(PAGE), default_timeout=300)
    at.session_state["demo_signal"] = "short_period"
    at.run()
    assert not at.exception
    assert at.radio(key="demo_signal").value == "short_period"
    listed = overview.loc[overview["short_period"]]
    assert _listed(at) == len(listed)
    from _signals import ORDER

    columns, ascending, _ = ORDER["short_period"]
    first = listed.sort_values([*columns, "ocid"], ascending=[*ascending, True]).iloc[0]
    reasons = [block.value for block in at.markdown if "**Burimi** ·" in block.value]
    assert any("Tenderi pranoi oferta për" in block.value for block in at.markdown)
    assert any("Ligji për Prokurimin Publik" in reason for reason in reasons)
    assert any(first["ocid"] in caption.value for caption in at.caption)

    # A value left over from an older session never stops the page.
    at = AppTest.from_file(str(PAGE), default_timeout=300)
    at.session_state["demo_signal"] = "a_signal_that_no_longer_exists"
    at.run()
    assert not at.exception and at.radio(key="demo_signal").value == "all"


def test_home_page_starts_with_the_way_to_the_flagged_tenders() -> None:
    from streamlit.testing.v1 import AppTest

    counts = json.loads((ARTIFACT / "manifest.json").read_text())["counts"]
    at = AppTest.from_file(str(HOME), default_timeout=300)
    at.run()
    assert not at.exception
    labels = [button.label for button in at.button]
    assert labels[0] == "Shiko anomalitë →"
    assert labels.count("Shiko listën →") == len(SIGNALS)
    shown = {metric.label: metric.value for metric in at.metric}
    red = counts["any_red_flag"]
    assert _number(shown["Tenderë me të paktën një flamur të kuq"]) == red["tenders"]
    several = sum(n for k, n in red["by_number_of_red_flags"].items() if int(k) >= 2)
    assert _number(shown["Tenderë me dy ose më shumë flamuj të kuq"]) == several
    assert any(b.value == "### Flamujt e kuq sipas rregullave të publikuara" for b in at.markdown)
    assert [e.label for e in at.expander][:1] == ["Sinjale statistikore (pa rregull të publikuar)"]
    # The start card comes before the general statistics of the dataset.
    headings = [b.value for b in at.markdown if b.value.startswith("### ")]
    assert headings.index("### Filloni këtu") < headings.index("### Të dhënat në një vështrim")
    assert any("jo konstatim shkeljeje" in caption.value for caption in at.caption)


def test_pages_work_without_the_overview() -> None:
    """A missing or stale overview removes only the guided start, never a whole page."""
    from streamlit.testing.v1 import AppTest

    with patch("_signals.overview", return_value=({}, pd.DataFrame())):
        home = AppTest.from_file(str(HOME), default_timeout=300)
        home.run()
        guided = AppTest.from_file(str(PAGE), default_timeout=300)
        guided.run()
    assert not home.exception
    assert "Shiko anomalitë →" not in [button.label for button in home.button]
    assert "Tenderë të përfshirë" in {metric.label for metric in home.metric}
    assert not guided.exception
    assert any("nuk përputhet me këtë version" in notice.value for notice in guided.warning)
    assert not guided.radio


def test_a_damaged_table_is_treated_like_a_missing_one() -> None:
    import _signals

    with patch("_signals.load_anomaly_overview", side_effect=ValueError("Invalid")):
        manifest, table = _signals._overview("a stamp no real file state produces")
    assert manifest == {} and table.empty


def test_navigation_separates_the_guided_page_from_the_detailed_one() -> None:
    assert 'app_link("pages/0_Gjej_anomali.py"' in DETAIL.read_text()
    navigation = (ROOT / "streamlit_app/_bootstrap.py").read_text()
    # The guided page is the first entry after the home page; the detailed view says what it is.
    assert navigation.index('"0_Gjej_anomali.py"') < navigation.index('"1_Overview.py"')
    assert '"Sinjalet për shqyrtim (në hollësi)"' in navigation
    # The start button of the home page opens the guided page.
    from _signals import PAGE as GUIDED

    assert GUIDED == "pages/0_Gjej_anomali.py"
    assert "st.switch_page(PAGE)" in HOME.read_text()


def test_detailed_page_says_where_a_tender_chosen_elsewhere_is() -> None:
    """Arriving from the guided page, the visitor is told where the tender is on the long page."""
    from streamlit.testing.v1 import AppTest

    ocid = _first(_overview())["ocid"]
    at = AppTest.from_file(str(DETAIL), default_timeout=300)
    at.session_state["review_ocid"] = ocid
    at.run()
    assert not at.exception
    # A linked tender and its evidence now come before the list picker.
    assert any("Sinjalet e këtij tenderi" in note.value for note in at.markdown)
    assert at.header[0].proto.anchor == "tenderi"
    assert at.text_input(key="anomaly_manual_ocid").value == ocid
    # Without a chosen tender the page offers the short way instead.
    plain = AppTest.from_file(str(DETAIL), default_timeout=300)
    plain.run()
    assert not plain.exception and not plain.success
    assert any("Për një fillim të shpejtë hapni faqen Anomalitë" in n.value for n in plain.info)


def test_helpers_for_titles_search_and_the_chosen_row() -> None:
    from _signals import NO_TITLE, chosen_position, clean_title, plain_markdown, search_key

    assert clean_title(None) == clean_title(float("nan")) == clean_title("  \t ") == NO_TITLE
    assert clean_title("Ndërtimi i  rrugës në Zubin\nPotok") == "Ndërtimi i rrugës në Zubin Potok"
    # A title from the source is shown as written, never as a link, heading, emphasis or formula.
    assert plain_markdown("[LOT 1] *Furnizim* #2 $5") == r"\[LOT 1\] \*Furnizim\* \#2 \$5"
    assert search_key("PRISHTINË, Çagllavicë") == "prishtine, cagllavice"
    # The ticked row is explained; with none ticked, or a stale index, the first row is.
    assert chosen_position([4], 10) == 4
    assert chosen_position([], 10) == 0
    assert chosen_position([12], 10) == 0
    assert chosen_position([-1], 10) == 0


def test_reason_sentences_use_the_tender_s_own_figures_and_survive_missing_facts() -> None:
    from _signals import reasons, short_names, sources_markdown

    manifest = json.loads((ARTIFACT / "manifest.json").read_text())
    row = pd.Series(dict.fromkeys(ALL_SIGNALS, False))
    for name, value in {
        "short_period": True,
        "far_above_estimate": True,
        "no_public_call": True,
        "late_award": True,
        "split_below_threshold": True,
        "buyer_concentration": True,
        "likely_complaint": True,
        "unusual_for_models": True,
        "procedure_subtype": "standard_open",
        "open_days": 2.6,
        "shortest_legal_days": 10.0,
        "legal_days": 20.0,
        "num_bidders": 1,
        "price_share": 1.42,
        "awarded_eur": 2_847_777.73,
        "estimated_value_eur": 2_000_000.0,
        "excess_eur": 847_777.73,
        "days_to_award": 181.0,
        "typical_award_days": 38.5,
        "award_fence_days": 119.4,
        "split_group_size": 4,
        "split_group_days": 83,
        "split_group_value_eur": 39_996.0,
        "split_threshold_eur": 10_000.0,
        "concentration_share": 0.45,
        "concentration_share_without_largest": 0.42,
        "suppliers": 1,
        "complaints_registered": 3,
        "concentration_year": 2024,
        "concentration_supplier_tenders": 9,
        "concentration_buyer_tenders": 20,
        "complaint_score": 0.564,
        "models_agreeing": 4,
    }.items():
        row[name] = value
    sentences = dict(reasons(row, manifest))
    assert list(sentences) == [
        "short_period",
        "far_above_estimate",
        "no_public_call",
        "late_award",
        "split_below_threshold",
        "buyer_concentration",
        "likely_complaint",
        "unusual_for_models",
    ]
    assert "Tenderi pranoi oferta për 2,6 ditë" in sentences["short_period"]
    assert "të paktën 10 ditë edhe kur afati shkurtohet" in sentences["short_period"]
    assert "Ofertoi vetëm një operator ekonomik" in sentences["short_period"]
    assert (
        "2,85\u00a0milionë\u00a0€ kundrejt 2,00\u00a0milionë\u00a0€"
        in sentences["far_above_estimate"]
    )
    assert "42,0%" in sentences["far_above_estimate"]
    assert "pa publikimin e njoftimit" in sentences["no_public_call"]
    assert "181 ditë pas afatit" in sentences["late_award"]
    assert "procedurën e hapur" in sentences["late_award"]
    assert "një nga 4 tenderë" in sentences["split_below_threshold"]
    assert "pragun ligjor prej 10\u00a0000\u00a0€" in sentences["split_below_threshold"]
    assert "39\u00a0996\u00a0€" in sentences["split_below_threshold"]
    assert "Në vitin 2024 fituesi i këtij tenderi" in sentences["buyer_concentration"]
    assert "pa kontratën e tij më të madhe, pjesa mbetet 42%" in sentences["buyer_concentration"]
    assert "Regjistri i OSHP-së ka 3 ankesa" in sentences["late_award"]
    assert "45%" in sentences["buyer_concentration"]
    assert "9 nga 20 tenderë" in sentences["buyer_concentration"]
    assert "0,56 në shkallën 0–1" in sentences["likely_complaint"]
    assert "nuk është probabilitet" in sentences["likely_complaint"]
    assert "4 nga 4 modele" in sentences["unusual_for_models"]
    assert short_names(row).count("·") == 7
    # Red flags name their published sources; the statistical signals say they have none.
    assert "Ligji për Prokurimin Publik" in sources_markdown("short_period")
    assert "R003" in sources_markdown("short_period")
    assert "Nuk mbështetet në një rregull të publikuar" in sources_markdown("likely_complaint")

    # A price quotation names its own lawful period.
    quote = row.copy()
    quote["procedure_subtype"] = "price_quotation"
    assert "5 ditë për kuotimin e çmimeve" in dict(reasons(quote, manifest))["short_period"]

    # A tender flagged only by the models, published without an estimate or bidders.
    bare = pd.Series(dict.fromkeys(ALL_SIGNALS, False))
    bare["unusual_for_models"], bare["models_agreeing"] = True, 4
    bare["estimated_value_eur"], bare["num_bidders"] = float("nan"), float("nan")
    (only,) = reasons(bare, manifest)
    assert only[0] == "unusual_for_models"
    assert "Vlera e parashikuar nuk është publikuar" in only[1] and "nan" not in only[1].lower()

    # The example of the thesis author: a cheaper bid met the terms, a dearer one won.
    dearer = pd.Series(dict.fromkeys(ALL_SIGNALS, False))
    for name, value in {
        "expensive_bid_won": True,
        "lowest_bid_eur": 400_000.0,
        "second_lowest_bid_eur": 500_000.0,
        "winning_bid_eur": 500_000.0,
        "bid_difference_eur": 100_000.0,
        "bid_difference_share": 0.25,
        "lowest_bid_vs_estimate": 0.8,
        "bids_mean_eur": 466_666.67,
        "lowest_abnormally_low": False,
        "winner_rank": 2,
        "bids_compared": 3,
        "lots_compared": 1,
        "winner_wins_at_buyer": 6,
        "buyer_awarded_tenders": 40,
    }.items():
        dearer[name] = value
    (only,) = reasons(dearer, manifest)
    assert only[0] == "expensive_bid_won"
    sentence = only[1]
    assert sentence.startswith(
        "Oferta fituese ishte 500,0\u00a0mijë\u00a0€, ndërsa oferta më e lirë ishte 400,0\u00a0mijë\u00a0€"
    )
    assert "dallimi është 25,0% (100,0\u00a0mijë\u00a0€) mbi ofertën më të lirë" in sentence
    assert "oferta fituese ishte e dyta më e lirë nga 3 oferta" in sentence
    assert "80% e vlerës së parashikuar" in sentence
    assert "nuk e klasifikoi ofertën më të lirë si jashtëzakonisht të ulët" in sentence
    assert "neni 41.3" in sentence and "udhëzuesit të KRPP-së" in sentence
    assert "nuk publikohet cilat prej tyre ishin të përgjegjshme" in sentence
    assert "Përveç ofertës më të lirë" not in sentence
    fourth = dearer.copy()
    fourth["winner_rank"], fourth["bids_compared"] = 4, 5
    assert (
        "nuk u zgjodhën as 2 oferta të tjera më të lira"
        in dict(reasons(fourth, manifest))["expensive_bid_won"]
    )
    assert "ka fituar 6 nga 40 tenderët" in sentence
    # The winning offer here is second out of three, not the most expensive offer.
    assert "Fitoi një ofertë më e shtrenjtë" in short_names(dearer)
    assert "Fitoi oferta më e shtrenjtë" not in short_names(dearer)
    # The KRPP test finds the lowest bid abnormally low: it may have been rejected lawfully.
    low = dearer.copy()
    low["lowest_abnormally_low"] = True
    assert "mund ta refuzonte me të drejtë" in dict(reasons(low, manifest))["expensive_bid_won"]
    # With two bids the KRPP test does not apply; far below the estimate the World Bank
    # guidance applies. A second lot is named as such.
    dearest = dearer.copy()
    dearest["winner_rank"], dearest["bids_compared"] = 2, 2
    dearest["lowest_abnormally_low"] = pd.NA
    dearest["lowest_bid_vs_estimate"], dearest["lots_compared"] = 0.5, 2
    (only,) = reasons(dearest, manifest)
    assert only[1].startswith("Në lotin me dallimin më të madh: oferta fituese")
    assert "ishte më e shtrenjta nga 2 oferta" in only[1]
    assert "nuk zbatohet, sepse u krahasuan më pak se tri oferta" in only[1]
    assert "Bankës Botërore" in only[1]


def test_compared_tenders_without_the_bid_signal_say_what_the_comparison_found() -> None:
    from _signals import bid_note

    row = pd.Series(
        {
            "expensive_bid_won": False,
            "bids_compared": 4,
            "winner_rank": 2,
            "bid_difference_share": 0.08,
            "bid_difference_eur": 9_000.0,
        }
    )
    assert "8,0% (9\u00a0000\u00a0€) mbi ofertën më të lirë, nën pragun" in bid_note(row)
    assert bid_note(row.copy().replace({2: 1})) == (
        "Krahasimi me ofertat e KRPP-së: fitoi oferta më e lirë."
    )
    not_compared = row.copy()
    not_compared["bids_compared"] = pd.NA
    assert bid_note(not_compared) == ""


@pytest.mark.parametrize("signal", SIGNALS)
def test_every_listed_tender_has_the_facts_its_sentence_quotes(signal: str) -> None:
    from _signals import reasons

    manifest = json.loads((ARTIFACT / "manifest.json").read_text())
    overview = _overview()
    for _, row in overview.loc[overview[signal]].iterrows():
        sentence = dict(reasons(row, manifest))[signal]
        assert "—" not in sentence and "nan" not in sentence.lower(), row["ocid"]
