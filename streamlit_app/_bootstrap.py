"""Shared bootstrap for every Streamlit page.

* Adds ``src/`` to ``sys.path`` so the ``thesis`` package imports resolve.
* Exposes Streamlit-cached data loaders.
* Provides shared helpers: filter sidebar, KPI rows, page header, the
  always-on "Anomalia ≠ mashtrim" disclaimer.

NB: code identifiers stay in English (industry convention); user-facing
strings are in Albanian.
"""

from __future__ import annotations

import os
import sys
from html import escape
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
from _charts import (  # noqa: E402,F401
    category_label,
    fmt_eur,
    fmt_number,
    method_label,
    procedure_label,
)
from streamlit.errors import StreamlitPageNotFoundError  # noqa: E402

from procurement_review import evaluate_tenders, policy_fingerprint  # noqa: E402
from thesis import paths  # noqa: E402,F401
from thesis.io import readers  # noqa: E402
from thesis.release import canonical_release_contract, validate_canonical_release  # noqa: E402

# ---------------------------------------------------------------- cached loads

SOURCE_TZ = "Etc/GMT-1"  # fixed UTC+01:00, the offset the KRPP source publishes


def _to_source_local_time(frame: pd.DataFrame) -> pd.DataFrame:
    """Show and bucket dates in the source's published +01:00 offset, not UTC.

    The stored instants are unchanged; only their display zone moves. ``year``
    and ``month`` are presentation buckets and follow the local publication date.
    Naive date columns are left as they are.
    """
    out = frame.copy()
    for column in out.columns:
        if isinstance(out[column].dtype, pd.DatetimeTZDtype):
            out[column] = out[column].dt.tz_convert(SOURCE_TZ)
    if "release_date" in out and isinstance(out["release_date"].dtype, pd.DatetimeTZDtype):
        local = out["release_date"]
        if "year" in out:
            out["year"] = local.dt.year.astype("Int64")
        if "month" in out:
            out["month"] = local.dt.strftime("%Y-%m").where(local.notna())
    return out


# What a release validation reads besides the data folder: the package source and, in the
# checkout that holds the imported package, these files.
_PACKAGE_ROOT = Path(paths.__file__).resolve().parent
_DEPENDENCY_FILES = ("pyproject.toml", "requirements.txt", "requirements-lock.txt", "uv.lock")
# Manifest path -> (state of the files when it was validated, validated token).
_validated_tokens: dict[str, tuple[tuple[tuple[str, int, int], ...], str]] = {}


def _disk_state() -> tuple[tuple[str, int, int], ...]:
    """Path, size and modification time of every file a release validation depends on.

    The publication lock is left out: it is not a bound artifact, and a publisher that takes it
    also rewrites files that are listed here.
    """
    found: list[tuple[str, int, int]] = []
    folders = [Path(paths.DATA), _PACKAGE_ROOT]
    while folders:
        folder = folders.pop()
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    if entry.is_dir(follow_symlinks=False):
                        if entry.name != "__pycache__":
                            folders.append(Path(entry.path))
                    elif entry.name != ".pipeline.lock":
                        try:
                            info = entry.stat()
                            found.append((entry.path, info.st_size, info.st_mtime_ns))
                        except OSError:
                            found.append((entry.path, -1, -1))
        except OSError:
            found.append((str(folder), -1, -1))
    # Provenance takes them from the checkout of the imported package, not from the
    # configured project root, so the same place is watched here.
    checkout = _PACKAGE_ROOT.parent.parent
    for name in _DEPENDENCY_FILES:
        try:
            info = (checkout / name).stat()
            found.append((name, info.st_size, info.st_mtime_ns))
        except OSError:
            found.append((name, -1, -1))
    return tuple(sorted(found))


def _release_token(manifest: Path) -> str:
    """Validate the release chain, then return its exact manifest cache key.

    Validation happens before Streamlit can return a cached frame. A changed
    artifact with an unchanged manifest therefore fails closed instead of
    remaining hidden behind a prior cache entry.

    A full validation hashes every bound file and takes seconds, so its result is reused while
    the files on disk are the ones it read: as soon as any file under the data folder, in the
    package source or among the dependency files has another size or modification time, the
    chain is validated again before any cached frame is returned.
    """
    key = str(manifest)
    state = _disk_state()
    known = _validated_tokens.get(key)
    if known is not None and known[0] == state:
        return known[1]
    for stage in ("bronze", "silver", "gold", "benchmark", "ml"):
        if canonical_release_contract(stage).manifest.resolve() == manifest.resolve():
            token = validate_canonical_release(
                stage,
                require_current_provenance=True,
            ).manifest_sha256
            # The state was read before the validation: a file that changed meanwhile will
            # not match it at the next call.
            _validated_tokens[key] = (state, token)
            return token
    raise ValueError(f"not a canonical release manifest: {manifest}")


@st.cache_data(show_spinner="Po ngarkohen tenderët…")
def _cached_tenders(release_token: str) -> pd.DataFrame:
    del release_token
    return _to_source_local_time(readers.load_silver_tenders())


def cached_tenders() -> pd.DataFrame:
    return _cached_tenders(_release_token(paths.SILVER_RELEASE))


@st.cache_data(show_spinner="Po ngarkohen vendimet për dhënien e kontratës…")
def _cached_awards(release_token: str) -> pd.DataFrame:
    del release_token
    return _to_source_local_time(readers.load_silver_awards())


def cached_awards() -> pd.DataFrame:
    return _cached_awards(_release_token(paths.SILVER_RELEASE))


@st.cache_data(show_spinner="Po ngarkohet përmbledhja e tenderëve…")
def _cached_gold(release_token: str) -> pd.DataFrame:
    del release_token
    return _to_source_local_time(readers.load_gold_tenders())


def cached_gold() -> pd.DataFrame:
    return _cached_gold(_release_token(paths.ML_RELEASE))


@st.cache_data(show_spinner="Po ngarkohet përmbledhja e operatorëve ekonomikë…")
def _cached_suppliers(release_token: str) -> pd.DataFrame:
    del release_token
    return _to_source_local_time(readers.load_gold_suppliers())


def cached_suppliers() -> pd.DataFrame:
    return _cached_suppliers(_release_token(paths.GOLD_RELEASE))


@st.cache_data(show_spinner="Po ngarkohen autoritetet kontraktuese…")
def _cached_entities(release_token: str) -> pd.DataFrame:
    del release_token
    return _to_source_local_time(readers.load_gold_entities())


def cached_entities() -> pd.DataFrame:
    return _cached_entities(_release_token(paths.GOLD_RELEASE))


@st.cache_data(show_spinner="Po ngarkohen metrikat mujore…")
def _cached_monthly(release_token: str) -> pd.DataFrame:
    del release_token
    return readers.load_monthly()


def cached_monthly() -> pd.DataFrame:
    return _cached_monthly(_release_token(paths.GOLD_RELEASE))


@st.cache_data(show_spinner="Po ngarkohen vlerat SHAP…")
def _cached_shap(release_token: str) -> pd.DataFrame:
    del release_token
    return readers.load_shap_values()


def cached_shap() -> pd.DataFrame:
    return _cached_shap(_release_token(paths.ML_RELEASE))


@st.cache_data(show_spinner="Po ngarkohen të dhënat e panelit…")
def _cached_dashboard_bundle(
    silver_release_token: str,
    gold_release_token: str,
    ml_release_token: str,
    include_shap: bool,
    include_model_metadata: bool,
    review_policy_sha256: str | None,
) -> dict[str, Any]:
    del silver_release_token, gold_release_token, ml_release_token
    bundle = readers.load_dashboard_bundle(
        include_shap=include_shap,
        include_model_metadata=include_model_metadata,
    )
    if review_policy_sha256 is not None:
        gold = bundle["gold"]
        bundle["gold"] = gold.join(evaluate_tenders(gold, bundle["awards"]))
    return {
        key: _to_source_local_time(value) if isinstance(value, pd.DataFrame) else value
        for key, value in bundle.items()
    }


def cached_dashboard_bundle(
    *,
    include_shap: bool = False,
    include_model_metadata: bool = False,
    include_review: bool = False,
) -> dict[str, Any]:
    """Return cross-stage page inputs from one guarded release-chain read."""
    return _cached_dashboard_bundle(
        _release_token(paths.SILVER_RELEASE),
        _release_token(paths.GOLD_RELEASE),
        _release_token(paths.ML_RELEASE),
        include_shap,
        include_model_metadata,
        policy_fingerprint() if include_review else None,
    )


@st.cache_data(show_spinner="Po ngarkohet raporti i kontrolleve…")
def _cached_validation_report(release_token: str) -> dict:
    del release_token
    return readers.load_validation_report()


def cached_validation_report() -> dict:
    return _cached_validation_report(_release_token(paths.ML_RELEASE))


# -------------------------------------------------------------------- filters

UNKNOWN_FILTER_OPTION = "E papërcaktuar"


def _is_missing_dimension(series: pd.Series) -> pd.Series:
    """Treat nulls and blank strings as the explicit missing-value bucket."""
    blank = series.astype("string").str.strip().eq("").fillna(False)
    return series.isna() | blank


def _selected_filter_mask(
    series: pd.Series, selected: list[object] | tuple[object, ...]
) -> pd.Series:
    """Return a dimension mask that preserves an explicit missing bucket.

    An empty selection retains the historical UI meaning of "all values".
    """
    if not selected:
        return pd.Series(True, index=series.index)
    include_missing = UNKNOWN_FILTER_OPTION in selected
    known = [value for value in selected if value != UNKNOWN_FILTER_OPTION]
    mask = series.isin(known)
    if include_missing:
        mask |= _is_missing_dimension(series)
    return mask.fillna(False)


def _dimension_options(series: pd.Series) -> list[object]:
    """Return sorted nonblank values plus the always-visible missing bucket."""
    values = [value for value in series.dropna().unique().tolist() if str(value).strip()]
    return [*sorted(values, key=lambda value: str(value)), UNKNOWN_FILTER_OPTION]


def sidebar_filters(df: pd.DataFrame) -> pd.DataFrame:
    """Sidebar standarde me filtra: vit / kategori / metodë / autoritet.

    Filtrat ruhen ndërmjet faqeve përmes ``st.session_state``.
    """
    with st.sidebar:
        st.divider()
        st.markdown("### Filtro të dhënat")
        st.caption(
            "Lëreni një filtër bosh për t’i përfshirë të gjitha vlerat. "
            "Filtrat vlejnë për këtë faqe."
        )
        if st.button("Hiq filtrat", use_container_width=True):
            for key in (
                "filter_years",
                "filter_cats",
                "filter_methods",
                "filter_ent",
                "filter_value_min",
                "filter_value_max",
            ):
                st.session_state.pop(key, None)
        years = sorted([int(y) for y in df["year"].dropna().unique()])
        year_options = [*years, UNKNOWN_FILTER_OPTION]
        sel_years = st.multiselect(
            "Viti",
            year_options,
            key="filter_years",
            placeholder="Të gjitha vitet",
            help="Viti i publikimit. «E papërcaktuar» përfshin tenderët pa datë publikimi.",
        )
        cats = _dimension_options(df["category"])
        sel_cats = st.multiselect(
            "Kategoria",
            cats,
            key="filter_cats",
            format_func=category_label,
            placeholder="Të gjitha kategoritë",
        )
        methods = _dimension_options(df["method"])
        sel_methods = st.multiselect(
            "Metoda e prokurimit",
            methods,
            key="filter_methods",
            format_func=method_label,
            placeholder="Të gjitha metodat",
            help="Klasifikimi i përgjithshëm i metodës në burimin e të dhënave. "
            "Grafikët sipas procedurës përdorin klasifikimin më të hollësishëm, kur ai është i disponueshëm.",
        )

        ent_names = sorted([str(x) for x in df["procuring_entity_name"].dropna().unique()])
        sel_ent = st.multiselect(
            "Autoriteti kontraktues",
            ent_names,
            key="filter_ent",
            placeholder="Të gjitha autoritetet",
            help="Nëse nuk zgjidhni asnjë autoritet, përfshihen të gjithë.",
        )

        with st.expander("Vlera e parashikuar (€)"):
            min_value = st.number_input(
                "Vlera minimale (€)",
                min_value=0.0,
                value=None,
                step=1000.0,
                key="filter_value_min",
                placeholder="Pa kufi të poshtëm",
            )
            max_value = st.number_input(
                "Vlera maksimale (€)",
                min_value=0.0,
                value=None,
                step=1000.0,
                key="filter_value_max",
                placeholder="Pa kufi të sipërm",
            )
            st.caption(
                "Kur vendosni një kufi, lista përjashton tenderët për të cilët "
                "nuk është publikuar vlera e parashikuar."
            )
        if min_value is not None and max_value is not None and min_value > max_value:
            st.warning("Vlera minimale nuk mund të jetë më e madhe se vlera maksimale.")
            return df.iloc[:0].copy()

    out = df.copy()
    if sel_years:
        out = out[_selected_filter_mask(out["year"], sel_years)]
    if sel_cats:
        out = out[_selected_filter_mask(out["category"], sel_cats)]
    if sel_methods:
        out = out[_selected_filter_mask(out["method"], sel_methods)]
    if sel_ent:
        out = out[out["procuring_entity_name"].isin(sel_ent)]
    if "estimated_value_eur" in out.columns:
        if min_value is not None:
            out = out[out["estimated_value_eur"].ge(min_value)]
        if max_value is not None:
            out = out[out["estimated_value_eur"].le(max_value)]
    return out


# -------------------------------------------------------------------- helpers

CAVEAT_TEXT = (
    "**Anomalia ≠ mashtrim.** Një sinjal tregon çfarë të kontrolloni në dosjen e tenderit."
)

STUDENT_DISCLAIMER = (
    "Punim diplome (Bachelor) · Të dhëna të ruajtura, pa përditësim automatik. "
    "Paneli nuk është shërbim zyrtar i institucioneve."
)


def show_caveat(verbose: bool = False) -> None:
    """Mospranim i përhershëm: shenja anomalie nuk është gjetje mashtrimi."""
    if verbose:
        st.warning(CAVEAT_TEXT)
    else:
        st.caption(CAVEAT_TEXT)


def app_link(filename: str, label: str, *, sidebar: bool = False) -> None:
    """Use in-app navigation, with a link fallback for standalone page previews."""
    target = st.sidebar if sidebar else st
    path = ROOT / "streamlit_app" / filename
    try:
        target.page_link(str(path), label=label, use_container_width=True)
    except (StreamlitPageNotFoundError, KeyError):
        # Standalone page sessions and Streamlit AppTest can omit routing metadata.
        route = path.stem.split("_", 1)[-1] if filename != "Home.py" else ""
        target.markdown(
            f'<a class="nav-item" href="./{route}" target="_self">{escape(label)}</a>',
            unsafe_allow_html=True,
        )


def page_header(
    title: str, subtitle: str = "", caveat: bool = True, *, compact: bool = False
) -> None:
    """Standard page header. Emits the 'anomaly ≠ fraud' caveat on EVERY page
    (review M-24/AM-01) unless the caller will render the verbose banner
    itself (pass ``caveat=False`` then call ``show_caveat(verbose=True)``)."""
    st.markdown(
        """<style>
      [data-testid="stSidebarNav"] {display:none}
      [data-testid="stHeader"] {background:transparent;pointer-events:none}
      [data-testid="stHeader"] button, [data-testid="stHeader"] a {pointer-events:auto}
      .block-container {padding-top:2.4rem; max-width:1500px}
      h1 {font-size:2.25rem !important; letter-spacing:-.04em; line-height:1.16 !important}
      h2 {font-size:1.5rem !important; letter-spacing:-.025em}
      h3 {font-size:1.13rem !important}
      [data-testid="stMetric"] {border:1px solid rgba(128,128,128,.22);border-radius:12px;padding:16px 18px;min-height:115px}
      [data-testid="stMetric"] {container-type:inline-size}
      [class*="st-key-signal_card_"] [data-testid="stMetric"] {border:none;padding:0;min-height:0}
      [data-testid="stMetricValue"] {font-size:clamp(1.15rem,13cqw,1.65rem);letter-spacing:-.025em}
      [data-testid="stMetricValue"] > div {white-space:normal;overflow:visible;text-overflow:clip;overflow-wrap:anywhere;line-height:1.25}
      [data-testid="stMetricLabel"] {white-space:normal}
      [data-testid="stMetricLabel"] p {white-space:normal;overflow:visible}
      [data-testid^="stMetricDeltaIcon"] {display:none}
      [data-testid="stMetricDelta"] {border-radius:10px}
      [data-testid="stMetricDelta"] > div {white-space:normal;overflow:visible;text-overflow:clip;line-height:1.3}
      .brand {font-size:1.1rem;font-weight:750;letter-spacing:-.025em;margin-bottom:2px}
      .brand-note {font-size:.75rem;opacity:.65;margin-bottom:24px}
      .nav-heading {font-size:.68rem;text-transform:uppercase;letter-spacing:.12em;opacity:.6;margin:20px 0 8px}
      .nav-item {display:block;text-decoration:none !important;color:inherit !important;padding:9px 12px;border-radius:7px;font-size:.89rem}
      .nav-item:hover {background:rgba(19,135,123,.12)}
      .nav-item[aria-current="page"] {background:rgba(19,135,123,.16);font-weight:650}
      [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] > span {white-space:normal;overflow:visible;text-overflow:clip;line-height:1.35;padding:5px 0}
      [data-testid="stSidebar"] [data-testid="stPageLink-NavLink"] > span * {white-space:normal;line-height:1.35}
      .page-kicker {font-size:.73rem;letter-spacing:.12em;text-transform:uppercase;font-weight:650;margin-bottom:12px;opacity:.7}
      .signal-tally {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
      .signal-tally > div {border-radius:10px;padding:12px 16px;border:1px solid #8596a133;
        background-color:#8596a10b;display:flex;flex-direction:column;justify-content:space-between}
      .signal-tally .tally-rule {background-color:#cc790e12;border-color:#cc790e60}
      .signal-tally .tally-vote {background-color:#168b7c10;border-color:#168b7c60}
      .signal-tally .tally-complaint {background-color:#3e76ba10;border-color:#3e76ba60}
      .signal-tally span {font-size:.87rem;font-weight:600}
      .signal-tally strong {font-size:1.27rem;letter-spacing:-.02em;line-height:1.35}
      .signal-tally small {font-size:.82rem;opacity:.8}
      .st-key-signal_results {container-type:inline-size}
      .st-key-signal_results [data-testid="stVerticalBlock"] {gap:.72rem}
      .st-key-findings_grid [class*="st-key-reason_"] {border-top:3px solid #c78632}
      .st-key-findings_grid .st-key-reason_unusual_for_models {border-top-color:#168b7c}
      .st-key-findings_grid .st-key-reason_likely_complaint {border-top-color:#3e76ba}
      @container (max-width:730px) {
        .st-key-findings_grid [data-testid="stHorizontalBlock"] {flex-direction:column}
        .st-key-findings_grid [data-testid="stColumn"] {width:100%;flex:1 1 auto}
      }
      @container (max-width:535px) {
        .signal-tally {grid-template-columns:1fr;gap:6px}
        .signal-tally > div {padding:8px 10px;display:grid;grid-template-columns:1fr auto;align-items:center}
        .signal-tally strong {font-size:1rem}
        .signal-tally small {grid-column:1/-1}
      }
      @media(max-width:700px) {h1 {font-size:1.8rem !important}.block-container {padding-top:1.4rem}}
    </style>""",
        unsafe_allow_html=True,
    )
    groups = [
        (
            "Filloni këtu",
            [
                ("Home.py", "", "Ballina"),
                ("0_Gjej_anomali.py", "Gjej_anomali", "Anomalitë"),
                ("2_Explore.py", "Explore", "Kërko tenderë"),
            ],
        ),
        (
            "Eksploroni të dhënat",
            [
                ("1_Overview.py", "Overview", "Përmbledhja"),
                ("4_Entities.py", "Entities", "Autoritetet dhe operatorët ekonomikë"),
                ("9_Komunat.py", "Komunat", "Komunat"),
            ],
        ),
        (
            "Metodat dhe rezultatet",
            [
                ("3_Anomalies.py", "Anomalies", "Sinjalet për shqyrtim (në hollësi)"),
                ("5_Methodology.py", "Methodology", "Si funksionon analiza"),
                ("6_Validation.py", "Validation", "Vlerësimi i modeleve"),
                ("7_Krahasimi_i_Modeleve.py", "Krahasimi_i_Modeleve", "Krahasimi i modeleve"),
                ("8_Fjalori.py", "Fjalori", "Fjalori i termave"),
            ],
        ),
    ]
    # Self-assignment preserves filter values when visiting a page without widgets.
    for key in (
        "filter_years",
        "filter_cats",
        "filter_methods",
        "filter_ent",
        "filter_value_min",
        "filter_value_max",
    ):
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]
    st.sidebar.markdown(
        '<div class="brand">Prokurimi në Kosovë</div><div class="brand-note">Të dhëna publike · Punim diplome</div>',
        unsafe_allow_html=True,
    )
    for heading, links in groups:
        st.sidebar.markdown(f'<div class="nav-heading">{heading}</div>', unsafe_allow_html=True)
        for filename, route, label in links:
            app_link(f"pages/{filename}" if route else filename, label, sidebar=True)
    if compact:
        st.markdown(f'<div class="page-kicker">{escape(title)}</div>', unsafe_allow_html=True)
    else:
        st.markdown(
            '<div class="page-kicker">Të dhënat e prokurimit publik</div>', unsafe_allow_html=True
        )
        st.markdown(f"# {escape(title)}")
        if subtitle:
            st.markdown(subtitle)
    if caveat:
        show_caveat(verbose=False)


def kpi_row(items: list[tuple[str, str, str | None]]) -> None:
    cols = st.columns(len(items))
    for col, (label, val, delta) in zip(cols, items):
        with col:
            st.metric(label, val, delta, delta_color="off")
