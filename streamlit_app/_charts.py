"""Presentation-only charts and Albanian labels; published model inputs stay unchanged."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from thesis.domain.procedures import classify_procedure_series
from thesis.viz import PALETTE
from thesis.viz import ensemble_contribution_bar as _ensemble_contribution_bar
from thesis.viz import shap_waterfall as _shap_waterfall

CATEGORY_LABELS = {"goods": "Furnizime", "services": "Shërbime", "works": "Punë"}
METHOD_LABELS = {
    "open": "E hapur (sipas burimit)",
    "limited": "E kufizuar (sipas burimit)",
    "selective": "Përzgjedhëse (sipas burimit)",
    "minimum": "Vlerë minimale",
    "direct": "E drejtpërdrejtë",
}
# Names follow the Albanian text of Law No. 04/L-042 (Articles 33 to 37 and 38).
PROCEDURE_LABELS = {
    "standard_open": "Procedurë e hapur",
    "restricted": "Procedurë e kufizuar",
    "price_quotation": "Kuotim i çmimeve",
    "minimum_value": "Procedurë për vlerë minimale",
    "design_contest": "Konkurs projektimi",
    "negotiated_without_notice": "Procedurë e negociuar pa publikimin e njoftimit të kontratës",
    "negotiated_with_notice": "Procedurë konkurruese me negociata",
    "framework_mini_tender": "Mini-tender në kontratë publike kornizë",
    "selective": "Procedurë përzgjedhëse",
    "unknown": "E papërcaktuar",
}
# The unsupervised models, named once for every page.
MODEL_LABELS_SQ = {
    "iso": "Isolation Forest",
    "lof": "LOF (Local Outlier Factor)",
    "ee": "Elliptic Envelope",
    "ocsvm": "One-Class SVM",
    "pca": "PCA (reconstruction error)",
    "gmm": "GMM (Gaussian Mixture Model)",
    "knn": "KNN (k-Nearest Neighbors)",
    "hbos": "HBOS (Histogram-Based Outlier Score)",
}
# Inputs of the unsupervised models and of the comparison with similar tenders.
FEATURE_LABELS_SQ = {
    "log_estimated_eur": "Vlera e parashikuar (logaritëm)",
    "num_lots": "Numri i loteve",
    "num_bidders": "Numri i ofertuesve",
    "num_parties": "Numri i palëve të regjistruara",
    "n_awards": "Numri i vendimeve për dhënien e kontratës",
    "n_supplier_identities": "Numri i fituesve",
    "log_awarded_eur": "Vlera sipas vendimeve (logaritëm)",
    "awarded_value_ratio": "Vlera në vendime / vlera e parashikuar",
    "days_to_first_award": "Ditë nga mbyllja e ofertave te vendimi i parë",
    "days_tender_open": "Afati për oferta (ditë)",
    "winner_top_share": "Pjesa e vlerës që mori fituesi kryesor",
    "value_rank_within_category": "Renditja e vlerës brenda kategorisë",
    "value_rank_within_method": "Renditja e vlerës brenda procedurës",
    "value_rank_within_entity": "Renditja sipas vlerës në institucion",
    "entity_tender_count": "Numri i tenderëve të institucionit",
    "is_single_bidder": "Vetëm një ofertues",
    "is_zero_bidder": "Asnjë ofertues i regjistruar",
    "was_awarded": "Ka vendim për dhënien e kontratës",
    "lot_value_mismatch": "Shuma e loteve ndryshon nga vlera e tenderit",
    "end_before_start": "Afati mbaron para datës së fillimit",
    # Comparison with similar tenders: distance from the group's usual value (z-score).
    "log_value_z_within_entity": "Vlera krahasuar me tenderët e institucionit",
    "log_value_z_within_category": "Vlera krahasuar me tenderët e kategorisë",
    "log_value_z_within_method": "Vlera krahasuar me tenderët e së njëjtës procedurë",
    "bidders_z_within_entity": "Ofertues krahasuar me tenderët e institucionit",
    "bidders_z_within_category": "Ofertues krahasuar me tenderët e kategorisë",
    "awarded_ratio_z_within_category": "Raporti i vlerave krahasuar me tenderët e kategorisë",
}


def _label(value: object, labels: dict[str, str]) -> str:
    if pd.isna(value) or not str(value).strip():
        return "E papërcaktuar"
    return labels.get(str(value), str(value))


def category_label(value: object) -> str:
    return _label(value, CATEGORY_LABELS)


def method_label(value: object) -> str:
    return _label(value, METHOD_LABELS)


def procedure_label(value: object) -> str:
    return _label(value, PROCEDURE_LABELS)


def model_label(family: object) -> str:
    """One Albanian name per unsupervised model; an unknown code is shown as given."""
    return MODEL_LABELS_SQ.get(str(family), str(family))


def feature_label(name: object) -> str:
    """Readable name of a model input; an unknown column keeps its technical name."""
    return FEATURE_LABELS_SQ.get(str(name), str(name))


# A no-break space: «75 710» and «10,49 miliardë €» are never split at the end of a line.
NBSP = "\u00a0"


def fmt_number(value: float | None, decimals: int = 0) -> str:
    if value is None or pd.isna(value):
        return "—"
    return f"{value:,.{decimals}f}".translate(str.maketrans({",": NBSP, ".": ","}))


def fmt_eur(value: float | None) -> str:
    if value is None or pd.isna(value):
        return "—"
    sign = -1 if value < 0 else 1
    # A unit is used from the amount that the smaller unit would already print as a full
    # thousand, so that 999 960 € reads «1,00 milion €» and not «1 000,0 mijë €».
    for threshold, one, many, digits, below, below_digits in (
        (1e9, "miliard", "miliardë", 2, 1e6, 2),
        (1e6, "milion", "milionë", 2, 1e3, 1),
        (1e3, "mijë", "mijë", 1, 1, 0),
    ):
        if round(abs(value) / below, below_digits) * below >= threshold:
            scaled = max(round(abs(value) / threshold, digits), 1.0)
            unit = one if scaled == 1 else many
            return f"{fmt_number(sign * scaled, digits)}{NBSP}{unit}{NBSP}€"
    return f"{fmt_number(value)}{NBSP}€"


def fmt_eur_full(value: float | None) -> str:
    """A tender's full price, including cents when present."""
    return "—" if value is None or pd.isna(value) else f"{_money(value)}{NBSP}€"


def fmt_eur_exact(value: float | None) -> str:
    """Keep amounts under 100 000 € in full for comparisons near a cutoff."""
    if value is not None and pd.notna(value) and abs(value) < 100_000:
        return fmt_eur_full(value)
    return fmt_eur(value)


def _natural(value: object) -> str:
    """Up to three decimals, none of them a trailing zero: «49 000», «42 772,63», «0,932»."""
    if value is None or pd.isna(value):
        return "—"
    text = fmt_number(value, 3)
    return text.rstrip("0").rstrip(",") if "," in text else text


# For `sq_table`: an amount in euro, written whole or with its cents.
MONEY = "money"


def _money(value: object) -> str:
    """Whole amounts without decimals, the others with cents: «49 000», «3 951 175,80»."""
    if value is None or pd.isna(value):
        return "—"
    return fmt_number(value, 0 if float(value).is_integer() else 2)


def _writer(places: int | str | None):
    if places is None:
        return _natural
    if places == MONEY:
        return _money
    return lambda value: fmt_number(value, places)


def sq_table(frame: pd.DataFrame, decimals: dict[str, int | str | None]):
    """The table with its numbers written as in the text: «42 772,63», «0,53».

    Streamlit's own number formats follow the language of the browser or print a decimal point.
    A column named here is still sorted as a number, but it must not also get a `format` in
    `column_config`, which would be used instead. A number fixes the decimals, `MONEY` writes
    an amount whole or with its cents, and `None` shows decimals only where the value has them.
    """
    shown = frame if frame.index.is_unique else frame.reset_index(drop=True)
    return shown.style.format(
        {column: _writer(places) for column, places in decimals.items() if column in shown.columns}
    )


def count_phrase(count: float, one: str, many: str) -> str:
    """«1 tender», «2 tenderë»: the noun agrees with the number."""
    return f"{fmt_number(count)} {one if pd.notna(count) and int(count) == 1 else many}"


# Month and year as numbers at every zoom level; Plotly's own date labels are English.
_DATE_TICKS = [
    {"dtickrange": [None, "M1"], "value": "%d.%m.%Y"},
    {"dtickrange": ["M1", "M12"], "value": "%m.%Y"},
    {"dtickrange": ["M12", None], "value": "%Y"},
]


def numeric_date_axis(fig: go.Figure) -> go.Figure:
    fig.update_xaxes(tickformatstops=_DATE_TICKS)
    return fig


def fmt_datetime(value: object) -> str:
    """Show an ISO timestamp as «19.07.2026 12:28 UTC»; keep unparseable text as given."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return "—"
    try:
        stamp = pd.Timestamp(value)
    except (TypeError, ValueError):
        return str(value)
    if pd.isna(stamp):
        return "—"
    if stamp.tzinfo is None:
        return stamp.strftime("%d.%m.%Y %H:%M")
    return stamp.tz_convert("UTC").strftime("%d.%m.%Y %H:%M UTC")


def fmt_columns(frame: pd.DataFrame, decimals: dict[str, int]) -> pd.DataFrame:
    """Display copy with Albanian number text (e.g. «0,375») in the named columns."""
    view = frame.copy()
    for column, digits in decimals.items():
        if column in view:
            view[column] = view[column].map(lambda value, d=digits: fmt_number(value, d))
    return view


def ensemble_contribution_bar(explanation: pd.DataFrame, title: str = "") -> go.Figure:
    """Localize presentation text without changing the published score components."""
    fig = _ensemble_contribution_bar(explanation, title=title)
    fig.update_layout(
        title=title or "Si u llogaritën pikët e kombinuara?",
        xaxis_title="Pikët që shton secila pjesë",
        separators=", ",
        margin={"r": 60},
    )
    fig.update_traces(
        text=[fmt_number(value, 4) for value in explanation["direct_contribution"]],
        cliponaxis=False,
        hovertemplate=(
            "%{y}<br>Vlera në formulë: %{customdata[0]:.4f}"
            "<br>Pesha: %{customdata[1]:.4f}"
            "<br>Kontributi: %{x:.4f}<extra></extra>"
        ),
    )
    return fig


def shap_waterfall(
    feature_names: list[str], values: np.ndarray, base_value: float, x_value: float, title: str = ""
) -> go.Figure:
    """Keep SHAP values and ordering; translate only chart labels and number text."""
    fig = _shap_waterfall(feature_names, values, base_value, x_value, title=title)
    fig.update_layout(
        title=title
        or (
            "SHAP · Modeli i trajnuar sipas rregullave"
            f"<br>Rezultati {fmt_number(x_value, 3)} · "
            f"baza {fmt_number(base_value, 3)}"
        ),
        xaxis_title="Ndikimi në rezultat (log-odds)",
        separators=", ",
    )
    for trace in fig.data:
        trace.text = [f"{'+' if value >= 0 else ''}{fmt_number(value, 3)}" for value in trace.x]
    return fig


def registration_contribution_bar(contributions: pd.Series, *, top: int = 8) -> go.Figure:
    """Largest contributions to one tender's complaint-model log-odds; the rest are pooled."""
    shown = contributions.iloc[:top]
    rest = contributions.iloc[top:]
    if len(rest):
        shown = pd.concat(
            [shown, pd.Series({f"Të dhënat e tjera ({len(rest)})": float(rest.sum())})]
        )
    shown = shown.iloc[::-1]
    fig = go.Figure(
        go.Bar(
            x=shown.to_numpy(),
            y=shown.index.tolist(),
            orientation="h",
            marker_color=[PALETTE["bad"] if value > 0 else PALETTE["primary"] for value in shown],
            text=[f"{'+' if value >= 0 else '−'}{fmt_number(abs(value), 2)}" for value in shown],
            textposition="outside",
            cliponaxis=False,
            customdata=[
                "I rrit pikët për ankesë"
                if value > 0
                else "I ul pikët për ankesë"
                if value < 0
                else "Nuk i ndryshon pikët"
                for value in shown
            ],
            hovertemplate="%{y}<br>%{customdata}<br>%{x:+.3f} log-odds<extra></extra>",
        )
    )
    fig.update_layout(
        title_text="Ndikimi te modeli i ankesave",
        xaxis_title="← Ul pikët për ankesë     |     Rrit pikët për ankesë →",
        yaxis_title="",
        showlegend=False,
    )
    fig.add_vline(x=0, line_width=1, line_color=PALETTE["neutral"])
    # Room at both ends, so that a value written beside its bar never runs into the feature names.
    low, high = min(float(shown.min()), 0.0), max(float(shown.max()), 0.0)
    room = 0.23 * ((high - low) or 1.0)
    fig.update_xaxes(range=[low - room, high + room])
    return style_chart(fig, height=90 + 34 * len(shown))


def municipality_map(
    shapes: dict[str, list[np.ndarray]],
    values: pd.Series,
    *,
    title: str,
    decimals: int = 1,
    suffix: str = "",
) -> go.Figure:
    """Municipalities shaded by ``values``; drawn as plain polygons, with no map service.

    A municipality without a value is left grey. Longitude is scaled by the
    cosine of the mean latitude so that shapes keep their proportions.
    """
    from plotly.colors import sample_colorscale

    known = values.dropna().astype(float)
    low, high = (float(known.min()), float(known.max())) if len(known) else (0.0, 1.0)
    span = (high - low) or 1.0
    latitude = np.mean([ring[:, 1].mean() for rings in shapes.values() for ring in rings])
    squeeze = float(np.cos(np.radians(latitude)))
    fig = go.Figure()
    for name, rings in shapes.items():
        value = values.get(name)
        missing = value is None or pd.isna(value)
        colour = (
            "#e3e6e8"
            if missing
            else sample_colorscale("Blues", [0.15 + 0.85 * (float(value) - low) / span])[0]
        )
        label = "pa të dhëna" if missing else f"{fmt_number(float(value), decimals)}{suffix}"
        for ring in rings:
            fig.add_trace(
                go.Scatter(
                    x=ring[:, 0] * squeeze,
                    y=ring[:, 1],
                    mode="lines",
                    fill="toself",
                    fillcolor=colour,
                    line={"color": "white", "width": 0.8},
                    name=name,
                    text=f"{name}: {label}",
                    hoverinfo="text",
                    hoveron="fills",
                    showlegend=False,
                )
            )
    fig.add_trace(
        go.Scatter(
            x=[None],
            y=[None],
            mode="markers",
            showlegend=False,
            hoverinfo="skip",
            marker={
                "colorscale": [
                    [0.0, sample_colorscale("Blues", [0.15])[0]],
                    [1.0, sample_colorscale("Blues", [1.0])[0]],
                ],
                "cmin": low,
                "cmax": high,
                "color": [low],
                "showscale": True,
                "colorbar": {
                    "title": {"text": title, "side": "right"},
                    "thickness": 14,
                    "tickformat": ",~f",
                },
            },
        )
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False, scaleanchor="x", scaleratio=1)
    fig.update_layout(plot_bgcolor="rgba(0,0,0,0)")
    return style_chart(fig, height=560)


SIGNAL_TYPE_LABELS = {
    "review": "Shqyrtim i tenderit",
    "data_quality": "Cilësia e të dhënave",
    "operational": "Ecuria e procedurës",
}
RULE_TABLE_COLUMNS = {
    "code": "Kodi",
    "description": "Përshkrimi",
    "weight": "Pesha",
    "reference": "Referenca",
    "score_enabled": "Ndikon në pikët sipas rregullave",
    "signal_type": "Lloji",
    "threshold_rationale": "Arsyetimi i pragut",
    "limitations": "Kufizimet",
}
RULE_TABLE_CAPTION = (
    "Përshkrimet dhe shpjegimet janë në shqip. Kodet, peshat dhe referencat "
    "ruhen si në përkufizimin teknik të rregullave."
)


def rule_table_sq(rules: pd.DataFrame) -> pd.DataFrame:
    """Albanian headers and labels for the published rule registry; values stay as published."""
    from _rule_text import RULE_TEXT_SQ

    view = fmt_columns(rules, {"weight": 2})
    for column in ("description", "threshold_rationale", "limitations"):
        if column in view:
            view[column] = [
                RULE_TEXT_SQ.get(code, {}).get(column, value)
                for code, value in zip(view["code"], view[column])
            ]
    if "score_enabled" in view:
        view["score_enabled"] = view["score_enabled"].map({True: "Po", False: "Jo"})
    if "signal_type" in view:
        view["signal_type"] = view["signal_type"].map(
            lambda value: SIGNAL_TYPE_LABELS.get(value, value)
        )
    return view.rename(columns=RULE_TABLE_COLUMNS)


def style_chart(fig: go.Figure, *, height: int = 350) -> go.Figure:
    fig.update_layout(
        height=height,
        separators=", ",
        font={"family": "sans-serif", "size": 12},
        margin={"l": 12, "r": 24, "t": 48 if fig.layout.title.text else 20, "b": 20},
        legend={"orientation": "h", "y": -0.22, "x": 0, "title_text": ""},
    )
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    return fig


def monthly_summary(frame: pd.DataFrame) -> pd.DataFrame:
    """Recompute every time-series numerator and denominator from the selected rows.

    Unrepresented months stay missing, never evidence of zero national activity.
    Missing bidder lists do not count as zero bidders.
    """
    columns = [
        "release_date",
        "tenders",
        "value_mn",
        "single_bidder_pct",
        "zero_bidder_pct",
        "bidder_data_coverage_pct",
        "observed_bidders",
    ]
    dated = frame.dropna(subset=["release_date"]).copy()
    if dated.empty:
        return pd.DataFrame(columns=columns)
    dated = dated.set_index("release_date").sort_index()
    observed = (
        dated["bidder_data_observed"].fillna(False).astype(bool) & dated["num_bidders"].notna()
    )
    dated["observed"] = observed.astype(int)
    dated["single"] = dated["num_bidders"].eq(1).where(observed)
    dated["zero"] = dated["num_bidders"].eq(0).where(observed)
    grouped = dated.resample("MS")
    counts = grouped.size()
    result = pd.DataFrame(
        {
            "tenders": counts.where(counts.gt(0)),
            "value_mn": grouped["estimated_value_eur"].sum(min_count=1) / 1e6,
            "single_bidder_pct": grouped["single"].mean() * 100,
            "zero_bidder_pct": grouped["zero"].mean() * 100,
            "bidder_data_coverage_pct": grouped["observed"].mean() * 100,
            "observed_bidders": grouped["observed"].sum().where(counts.gt(0)),
        }
    )
    return result.reset_index()[columns]


def time_series_volume(monthly: pd.DataFrame) -> go.Figure:
    fig = go.Figure(
        go.Bar(
            x=monthly["release_date"],
            y=monthly["tenders"],
            name="Tenderë",
            marker_color=PALETTE["primary"],
            hovertemplate="%{x|%m.%Y}<br>%{y:,.0f} tenderë<extra></extra>",
        )
    )
    fig.update_layout(
        title="Sa tenderë janë publikuar çdo muaj?",
        yaxis_title="Numri i tenderëve",
        xaxis_title=None,
    )
    fig.update_yaxes(tickformat=",~f")
    return numeric_date_axis(style_chart(fig))


def time_series_value(monthly: pd.DataFrame) -> go.Figure:
    fig = go.Figure(
        go.Bar(
            x=monthly["release_date"],
            y=monthly["value_mn"],
            name="Vlera e parashikuar",
            marker_color="#13877b",
            hovertemplate="%{x|%m.%Y}<br>%{y:,.2f} milionë €<extra></extra>",
        )
    )
    fig.update_layout(
        title="Sa ishte vlera e parashikuar çdo muaj?", yaxis_title="Milionë euro", xaxis_title=None
    )
    return numeric_date_axis(style_chart(fig))


def category_bar(df: pd.DataFrame, value_col: str, title: str) -> go.Figure:
    view = df.assign(category=df["category"].map(category_label))
    return top_n_bar(view, "category", value_col, n=5, title=title)


def method_bar(df: pd.DataFrame, value_col: str, title: str) -> go.Figure:
    view = df.assign(procedure=classify_procedure_series(df).map(procedure_label))
    # The official procedure names are long; they are shown in full.
    return top_n_bar(view, "procedure", value_col, n=12, title=title, max_label=64)


def top_n_bar(
    df: pd.DataFrame,
    name_col: str,
    value_col: str,
    n: int = 15,
    title: str = "",
    max_label: int = 42,
) -> go.Figure:
    view = df.assign(
        **{name_col: df[name_col].fillna("E papërcaktuar").replace("", "E papërcaktuar")}
    )
    grouped = view.groupby(name_col)[value_col].sum(min_count=1).dropna().nlargest(n).sort_values()
    currency = "eur" in value_col
    scale = 1e6 if currency and not grouped.empty and grouped.max() >= 1e6 else 1
    unit = "Milionë euro" if scale == 1e6 else ("Euro" if currency else "Numri i tenderëve")
    names = [str(name) for name in grouped.index]
    display_names = [
        name if len(name) <= max_label else name[: max_label - 3] + "…" for name in names
    ]
    # Numeric positions keep distinct long names separate even when their prefixes match.
    fig = go.Figure(
        go.Bar(
            x=grouped.values / scale,
            y=list(range(len(grouped))),
            orientation="h",
            marker_color=PALETTE["primary"],
            text=[fmt_eur(v) if currency else fmt_number(v) for v in grouped.values],
            customdata=names,
            textposition="auto",
            hovertemplate="%{customdata}<br>%{text}<extra></extra>",
        )
    )
    fig.update_layout(title=title, xaxis_title=unit, yaxis_title=None)
    fig.update_xaxes(tickformat=",~f")
    fig.update_yaxes(tickmode="array", tickvals=list(range(len(grouped))), ticktext=display_names)
    return style_chart(fig, height=max(280, 32 * len(grouped) + 90))


def value_histogram(values: pd.Series, log: bool = True) -> go.Figure:
    """Familiar euro bands avoid asking readers to interpret logarithms."""
    del log
    valid = values.dropna()
    valid = valid[valid >= 0]
    labels = [
        "Nën 1 mijë €",
        "1–10 mijë €",
        "10–100 mijë €",
        "100 mijë–1 milion €",
        "1–10 milionë €",
        "10 milionë € e lart",
    ]
    bands = pd.cut(valid, bins=[0, 1e3, 1e4, 1e5, 1e6, 1e7, np.inf], labels=labels, right=False)
    counts = bands.value_counts(sort=False)
    fig = go.Figure(
        go.Bar(
            x=labels,
            y=counts.values,
            marker_color=PALETTE["primary"],
            hovertemplate="%{x}<br>%{y:,.0f} tenderë<extra></extra>",
        )
    )
    fig.update_layout(xaxis_title="Vlera e parashikuar", yaxis_title="Numri i tenderëve")
    fig.update_yaxes(tickformat=",~f")
    return style_chart(fig)


def lorenz_curve(values: pd.Series, label: str) -> go.Figure:
    valid = values.dropna().clip(lower=0).sort_values().to_numpy()
    fig = go.Figure()
    if len(valid) and valid.sum() > 0:
        fig.add_trace(
            go.Scatter(
                x=np.r_[0, np.arange(1, len(valid) + 1) / len(valid)],
                y=np.r_[0, np.cumsum(valid) / valid.sum()],
                mode="lines",
                name="Shpërndarja e vlerës",
                line={"color": PALETTE["primary"], "width": 3},
                hovertemplate="%{x:.0%} e operatorëve<br>%{y:.1%} e vlerës<extra></extra>",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=[0, 1],
                y=[0, 1],
                mode="lines",
                name="Ndarje e barabartë",
                line={"color": PALETTE["neutral"], "dash": "dash"},
            )
        )
    else:
        fig.add_annotation(text="Nuk ka vlera pozitive për këtë krahasim.", showarrow=False)
    fig.update_layout(
        title=f"Si shpërndahet vlera? · {label}",
        xaxis_title="Operatorët nga vlera më e ulët te më e larta",
        yaxis_title="Pjesa e vlerës së përgjithshme",
    )
    fig.update_xaxes(tickformat=".0%", range=[0, 1])
    fig.update_yaxes(tickformat=".0%", range=[0, 1])
    return style_chart(fig, height=380)


def anomaly_score_hist(scores: pd.Series, threshold: float | None = None) -> go.Figure:
    fig = px.histogram(x=scores.dropna(), nbins=40, color_discrete_sequence=[PALETTE["primary"]])
    if threshold is not None:
        fig.add_vline(
            x=threshold,
            line_dash="dash",
            line_color=PALETTE["bad"],
            annotation_text=f"Pragu: {fmt_number(threshold, 2)}",
        )
    fig.update_layout(
        title="Si shpërndahen pikët e shqyrtimit?",
        xaxis_title="Pikët (0–1)",
        yaxis_title="Numri i tenderëve",
        showlegend=False,
    )
    fig.update_traces(hovertemplate="Pikët: %{x}<br>%{y:,.0f} tenderë<extra></extra>")
    fig.update_yaxes(tickformat=",~f")
    return style_chart(fig)
