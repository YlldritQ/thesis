"""Model selection shown as an internal comparison, never as fraud accuracy."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import plotly.express as px
import streamlit as st
from _bootstrap import app_link, page_header
from _charts import MODEL_LABELS_SQ, fmt_columns, fmt_datetime, fmt_number, model_label

from thesis import paths
from thesis.io import readers
from thesis.release import validate_canonical_release
from thesis.viz import PALETTE

st.set_page_config(
    page_title="Krahasimi i modeleve · Prokurimi në Kosovë", page_icon="🏁", layout="wide"
)
page_header(
    "Krahasimi i modeleve",
    "Si i zgjodhëm modelet që veçojnë tenderët e pazakontë? "
    "Këtu krahasojmë sa shpesh zgjedhin të njëjtët tenderë dhe sa përputhen me rregullat.",
)
link_cols = st.columns(3)
with link_cols[0]:
    app_link("pages/6_Validation.py", "Vlerësimi i modeleve")
with link_cols[1]:
    app_link("pages/0_Gjej_anomali.py", "Anomalitë")


@st.cache_data(show_spinner="Po ngarkohen rezultatet e krahasimit…")
def load_benchmark_bundle(release_sha256: str) -> tuple[pd.DataFrame, dict]:
    # One release digest binds the leaderboard and selected configurations.
    del release_sha256
    return readers.load_benchmark_bundle()


if paths.BENCHMARK_RELEASE.exists():
    benchmark_release_sha256 = validate_canonical_release(
        "benchmark", require_current_provenance=True
    ).manifest_sha256
    lb, champions = load_benchmark_bundle(benchmark_release_sha256)
else:
    lb, champions = pd.DataFrame(), {}

if lb.empty:
    st.info("Rezultatet e krahasimit të modeleve nuk janë të disponueshme.")
    with st.expander("Udhëzime për mirëmbajtjen"):
        st.code("thesis pipeline benchmark", language="bash")
        st.caption(
            "Ekzekutimi i plotë mund të zgjasë. Ekzekutimi i shkurtër (--quick) nuk "
            "zëvendëson rezultatet e plota."
        )
    st.stop()

# Display-only spelling fix for a released label (Albanian sentence case).
lb["family_label_sq"] = lb["family_label_sq"].replace(
    {"Regresion Logjistik": "Regresion logjistik"}
)
# One Albanian name per unsupervised model, the same as on the page «Vlerësimi i modeleve».
known_models = (lb["kind"] == "unsupervised") & lb["family"].isin(MODEL_LABELS_SQ)
lb.loc[known_models, "family_label_sq"] = lb.loc[known_models, "family"].map(model_label)
unsup = lb[lb["kind"] == "unsupervised"].copy()
sup = lb[lb["kind"] == "supervised"].copy()
selected_families = champions.get("ensemble_families") or []
protocol = champions.get("benchmark_protocol") or {}
election_settings = protocol.get("election_settings") or {}
thresholds = protocol.get("thresholds") or {}
train_end = election_settings.get("benchmark_oot_train_max_year", 2023)
test_start = int(train_end) + 1
precision_k = thresholds.get("benchmark_precision_at", 500)

priority_cutoff = fmt_number(thresholds.get("rule_score_priority_threshold", 0.7), 1)
label_cutoff = fmt_number(thresholds.get("rule_label_threshold", 0.4), 1)
st.info(
    "Këto teste përdorin rregullat e projektit. Nuk kemi raste të konfirmuara mashtrimi "
    "për të matur sa mirë do t’i zbulonte secili model. Për të parë sa tenderë me ankesë "
    "gjetëm në regjistrin e OSHP-së, hapni **Vlerësimi i modeleve**."
)
c1, c2, c3 = st.columns(3)
c1.metric(
    "Lloje modelesh",
    str(lb["family"].nunique()),
    help="Një familje përfshin të gjitha variantet e të njëjtit lloj modeli.",
)
c2.metric(
    "Variante të testuara",
    fmt_number(len(lb)),
    help="Kur ndryshojmë parametrat e një modeli, marrim një variant tjetër (konfigurim).",
)
c3.metric(
    "Modele që përdorim bashkë",
    str(len(selected_families)),
    help="Për secilin model në kombinim përdorim vetëm variantin me më shumë pikë.",
)
if selected_families:
    st.write(
        "Për të dalluar tenderët e pazakontë kombinojmë këto modele në një grup (**ensemble**)."
    )
    st.markdown(" · ".join(f"**{model_label(family)}**" for family in selected_families))
st.caption(
    f"Nga {fmt_number(len(lb))} variantet, {fmt_number(len(unsup))} kërkojnë tenderë "
    f"të pazakontë pa shembuj të shënuar më parë (unsupervised). "
    f"{fmt_number(len(sup))} variantet e tjera mësojnë të riprodhojnë vendimet e "
    "rregullave tona (supervised)."
)

tab_selection, tab_supervised, tab_details = st.tabs(
    [
        "Modelet për raste të pazakonta",
        "Modelet që mësojnë rregullat",
        "Metoda dhe parametrat",
    ]
)

with tab_selection:
    st.subheader("Cilat modele zgjodhëm dhe pse?")
    st.write(
        "Çdo shirit tregon variantin më të mirë të një lloji modeli. "
        "Ngjyra tregon cilat modele përdorim bashkë. Gjatësia tregon sa pikë mori "
        "secili nga tri testet e mëposhtme."
    )
    if unsup.empty:
        st.info("Nuk ka rezultate për modelet që veçojnë tenderët e pazakontë.")
    else:
        # Keep an actual configuration row; groupby.first() could mix metrics
        # across rows when the best configuration has a missing measurement.
        best_per_family = (
            unsup.sort_values("composite", ascending=False).drop_duplicates("family").copy()
        )
        best_per_family["Përzgjedhja"] = best_per_family["family"].map(
            lambda family: (
                "Përdoret në kombinim" if family in selected_families else "Vetëm për krahasim"
            )
        )
        fig = px.bar(
            best_per_family.sort_values("composite"),
            x="composite",
            y="family_label_sq",
            orientation="h",
            color="Përzgjedhja",
            color_discrete_map={
                "Përdoret në kombinim": PALETTE["primary"],
                "Vetëm për krahasim": PALETTE["neutral"],
            },
            text_auto=".3f",
            labels={"composite": "Pikët e krahasimit (0–1)", "family_label_sq": "Modeli"},
            hover_data={"params": False, "family_label_sq": True, "composite": ":.3f"},
        )
        fig.update_layout(
            height=max(360, 45 * len(best_per_family)),
            xaxis_range=[0, 1],
            yaxis_title=None,
            legend={"orientation": "h", "y": 1.13, "title": None},
            margin={"l": 10, "r": 20, "t": 45, "b": 20},
        )
        fig.update_traces(hovertemplate="%{y}<br>Pikët e krahasimit: %{x:.3f}<extra></extra>")
        fig.update_layout(separators=", ")
        st.plotly_chart(fig, use_container_width=True)
        st.markdown(
            "**Si i llogaritëm pikët?** Peshat i caktuam në këtë projekt.\n\n"
            "- **45% · Përputhja me rregullat.** A dalin lart në listë tenderët që rregullat "
            "i shënojnë me përparësi?\n"
            "- **35% · Qëndrueshmëria pas ritrajnimit.** A hyjnë të njëjtët tenderë në listë "
            "kur e trajnojmë modelin me një mostër tjetër?\n"
            "- **20% · Ndikimi i rastësisë.** A ndryshon renditja nëse e përsëritim trajnimin "
            "me të njëjtat të dhëna, por ndryshojmë vlerën fillestare të rastësisë (seed)?"
        )
        st.caption(
            "Këto pikë krahasojnë modelet me njëri-tjetrin. Përqindja e shkeljeve të zbuluara "
            "nuk mund të nxirret nga grafiku."
        )
        compact = best_per_family.sort_values("composite", ascending=False)[
            [
                "family_label_sq",
                "Përzgjedhja",
                "composite",
                "proxy_auc_07",
                "stability_jaccard",
                "seed_consistency",
            ]
        ]
        with st.expander("Rezultati i secilit model në të tria testet"):
            st.dataframe(
                fmt_columns(
                    compact,
                    {
                        "composite": 3,
                        "proxy_auc_07": 3,
                        "stability_jaccard": 3,
                        "seed_consistency": 3,
                    },
                ),
                hide_index=True,
                use_container_width=True,
                column_config={
                    "family_label_sq": st.column_config.TextColumn("Modeli"),
                    "composite": "Pikët e krahasimit",
                    "proxy_auc_07": "Përputhja me rregullat (AUC)",
                    "stability_jaccard": "Qëndrueshmëria (Jaccard)",
                    "seed_consistency": "Qëndrueshmëria ndaj rastësisë",
                },
            )
            st.markdown(
                f"- **AUC** mat sa mirë i rendit modeli tenderët me përparësi përpara të "
                f"tjerëve. Rregullat u japin përparësi tenderëve me së paku {priority_cutoff} pikë.\n"
                "- **Jaccard** mat sa përputhen dy lista. Vlera 1 do të thotë se listat "
                "përmbajnë të njëjtët tenderë. Vlera 0 do të thotë se nuk ka asnjë tender "
                "të përbashkët.\n"
                "- **Qëndrueshmëria ndaj rastësisë** tregon sa ngjajnë renditjet kur ndryshon "
                "vlera fillestare e rastësisë."
            )
            st.caption(
                f"Te skeda «Modelet që mësojnë rregullat», pragu i etiketës është {label_cutoff}. "
                "Te «Vlerësimi i modeleve» përdorim pragje të tjera për të krahasuar listat."
            )
        with st.expander("Të gjitha konfigurimet dhe parametrat"):
            columns = [
                "family_label_sq",
                "params",
                "composite",
                "proxy_auc_07",
                "proxy_auc_04",
                "precision_at_k",
                "stability_jaccard",
                "seed_consistency",
                "spearman_rule",
                "fit_seconds",
                "n_fits",
            ]
            all_configs = unsup.sort_values("composite", ascending=False).reindex(columns=columns)
            # Share of the top-ranked tenders that carry a rule label, shown as a percentage.
            all_configs["precision_at_k"] = 100 * all_configs["precision_at_k"]
            st.dataframe(
                fmt_columns(
                    all_configs,
                    {
                        "composite": 3,
                        "proxy_auc_07": 3,
                        "proxy_auc_04": 3,
                        "precision_at_k": 1,
                        "stability_jaccard": 3,
                        "seed_consistency": 3,
                        "spearman_rule": 3,
                        "fit_seconds": 1,
                        "n_fits": 0,
                    },
                ),
                hide_index=True,
                use_container_width=True,
                column_config={
                    "family_label_sq": "Modeli",
                    "params": "Parametrat",
                    "composite": "Pikët e krahasimit",
                    "proxy_auc_07": f"AUC ndaj rregullave ≥{priority_cutoff}",
                    "proxy_auc_04": f"AUC ndaj rregullave ≥{label_cutoff}",
                    "precision_at_k": f"Tenderë me etiketë sipas rregullave ndër {precision_k} të parët (%)",
                    "stability_jaccard": "Jaccard",
                    "seed_consistency": "Qëndrueshmëria ndaj rastësisë",
                    "spearman_rule": "Spearman ndaj rregullave",
                    "fit_seconds": "Koha (sekonda)",
                    "n_fits": "Trajnime",
                },
            )
            st.caption(
                "AUC përmbledh të gjithë renditjen. Edhe kur AUC është e lartë, "
                f"ndër {precision_k} tenderët e parë mund të ketë pak raste që morën "
                f"së paku {priority_cutoff} pikë sipas rregullave."
            )
            st.download_button(
                "Shkarko tabelën e plotë (CSV)",
                data=unsup.to_csv(index=False).encode("utf-8-sig"),
                file_name="krahasimi_modeleve.csv",
                mime="text/csv",
            )
        with st.expander("Përputhja me rregullat kundrejt qëndrueshmërisë"):
            st.caption(
                "Çdo pikë është një konfigurim. Vendosni kursorin mbi të për të parë parametrat."
            )
            plot_frame = unsup.dropna(subset=["stability_jaccard", "proxy_auc_07"])
            if plot_frame.empty:
                st.info("Nuk ka matje të plota për këtë grafik.")
            else:
                fig = px.scatter(
                    plot_frame,
                    x="stability_jaccard",
                    y="proxy_auc_07",
                    color="family_label_sq",
                    hover_data=["params"],
                    labels={
                        "stability_jaccard": "Qëndrueshmëria (Jaccard)",
                        "proxy_auc_07": f"Përputhja me rregullat ≥{priority_cutoff} (AUC)",
                        "family_label_sq": "Modeli",
                        "params": "Parametrat",
                    },
                )
                fig.update_traces(marker={"size": 9})
                fig.update_layout(
                    height=420,
                    xaxis_range=[0, 1],
                    yaxis_range=[0, 1],
                    margin={"l": 10, "r": 20, "t": 20, "b": 20},
                )
                fig.update_layout(separators=", ")
                st.plotly_chart(fig, use_container_width=True)

with tab_supervised:
    st.subheader("Sa mirë i riprodhon modeli vendimet e rregullave?")
    st.write(
        f"Një tender merr etiketën «po» nëse mbledh të paktën {label_cutoff} pikë sipas "
        "rregullave. Të tjerët marrin «jo». Këto janë përgjigjet që modelet e klasifikimit "
        "mësojnë t’i japin vetë."
    )
    st.markdown(
        f"Modelet i trajnuam me tenderët deri në **{train_end}** dhe i testuam me tenderët "
        f"nga **{test_start}** e tutje. Modeli dhe rregullat përdorin të njëjtat të dhëna. "
        "Prandaj edhe një ROC-AUC afër 1 tregon vetëm se modeli e riprodhon mirë rregullin."
    )
    st.caption(
        "Ky test me të dhënat e arkivit nuk tregon sa shkelje do të gjente modeli në tenderë të rinj."
    )
    if sup.empty:
        st.info("Nuk ka rezultate për modelet e klasifikimit.")
    else:
        supervised_columns = ["family_label_sq", "oot_rocauc", "oot_prauc", "cv_rocauc_mean"]
        supervised_labels = {
            "family_label_sq": "Modeli",
            "params": "Parametrat",
            "oot_rocauc": f"ROC-AUC nga {test_start}",
            "oot_prauc": f"PR-AUC nga {test_start}",
            "oot_ece": f"Gabimi i kalibrimit (ECE) nga {test_start}",
            "cv_rocauc_mean": "ROC-AUC në vlerësimin e kryqëzuar",
            "cv_rocauc_std": "Devijimi standard i ROC-AUC (vlerësim i kryqëzuar)",
            "cv_prauc_mean": "PR-AUC në vlerësimin e kryqëzuar",
            "cv_brier_mean": "Treguesi Brier në vlerësimin e kryqëzuar",
            "fit_seconds": "Koha (sekonda)",
            "n_fits": "Trajnime",
        }
        supervised_decimals = {
            "oot_rocauc": 4,
            "oot_prauc": 4,
            "oot_ece": 4,
            "cv_rocauc_mean": 4,
            "cv_rocauc_std": 4,
            "cv_prauc_mean": 4,
            "cv_brier_mean": 4,
            "fit_seconds": 1,
            "n_fits": 0,
        }
        st.dataframe(
            fmt_columns(
                sup.sort_values("oot_rocauc", ascending=False, na_position="last").reindex(
                    columns=supervised_columns
                ),
                supervised_decimals,
            ),
            hide_index=True,
            use_container_width=True,
            column_config={column: supervised_labels[column] for column in supervised_columns},
        )
        st.caption(
            "Çdo rresht paraqet një variant të modelit. Një qelizë bosh tregon se mungon matja. "
            "ROC-AUC tregon sa mirë i ndan modeli dy grupet. PR-AUC përmbledh marrëdhënien "
            "mes pjesës së rasteve «po» që gjejmë (recall) dhe pjesës së rezultateve "
            "që vërtet kanë etiketën «po» (precision)."
        )
        # Missing future-period evaluations must never be replaced by CV
        # and then relabelled as held-out evidence.
        temporal = sup.dropna(subset=["cv_rocauc_mean", "oot_rocauc"])
        if not temporal.empty:
            with st.expander("Krahaso ndarjen kohore me vlerësimin e kryqëzuar"):
                st.caption(
                    "Boshti horizontal tregon rezultatin kur ndërrojmë pjesët e të dhënave "
                    "për trajnim dhe testim (cross-validation). Boshti vertikal tregon "
                    "rezultatin te tenderët e viteve pasuese. Një pikë mbi vijën e ndërprerë "
                    "ka rezultat më të lartë në vitet pasuese."
                )
                fig = px.scatter(
                    temporal,
                    x="cv_rocauc_mean",
                    y="oot_rocauc",
                    color="family_label_sq",
                    hover_data=["params"],
                    labels={
                        "cv_rocauc_mean": "ROC-AUC në vlerësimin e kryqëzuar",
                        "oot_rocauc": f"ROC-AUC në tenderët nga {test_start}",
                        "family_label_sq": "Modeli",
                        "params": "Parametrat",
                    },
                )
                fig.add_shape(
                    type="line",
                    x0=0,
                    y0=0,
                    x1=1,
                    y1=1,
                    line={"dash": "dash", "color": PALETTE["accent"]},
                )
                fig.update_layout(
                    height=400,
                    xaxis_range=[0, 1],
                    yaxis_range=[0, 1],
                    margin={"l": 10, "r": 20, "t": 20, "b": 20},
                )
                fig.update_layout(separators=", ")
                st.plotly_chart(fig, use_container_width=True)
        with st.expander("Parametrat dhe matjet e plota të modeleve të klasifikimit"):
            st.dataframe(
                fmt_columns(sup.reindex(columns=list(supervised_labels)), supervised_decimals),
                hide_index=True,
                use_container_width=True,
                column_config=supervised_labels,
            )

PARAM_LABELS = {
    "learning_rate": "Shkalla e mësimit",
    "max_depth": "Thellësia maksimale",
    "max_iter": "Iteracione",
}


def _model_summary(info: dict, name: str) -> dict:
    """One labelled row for a chosen supervised model (name, settings, measured scores)."""
    params = info.get("params") or {}
    return {
        "Modeli": name,
        "Parametrat": "; ".join(
            f"{PARAM_LABELS.get(key, key)} {fmt_number(value, 2) if isinstance(value, float) else value}"
            for key, value in params.items()
        ),
        "ROC-AUC nga 2024": info.get("oot_rocauc"),
        "ROC-AUC (vlerësim i kryqëzuar)": info.get("cv_rocauc_mean"),
    }


with tab_details:
    st.subheader("Si i zgjodhëm modelet?")
    st.markdown(
        "1. Për çdo lloj modeli provuam disa variante me parametra të ndryshëm.\n"
        "2. Nga secili lloj mbajtëm variantin me rezultatin më të mirë.\n"
        "3. Krahasuam këta fitues sipas pikëve dhe zgjodhëm modelet për kombinim."
    )
    st.write(
        "Për të parë nëse ndryshonte lista, secilin variant e trajnuam sërish "
        f"**{election_settings.get('benchmark_bootstrap_runs', '—')} herë** me mostra "
        "nga i njëjti arkiv. Për modelet që varen nga rastësia bëmë edhe "
        f"**{election_settings.get('benchmark_extra_seeds', '—')} përsëritje** "
        "duke ndryshuar vetëm vlerën fillestare të rastësisë (seed)."
    )
    st.caption(
        "Pikët vlejnë për këtë arkiv. Numri i përsëritjeve është shumë i vogël për të "
        "llogaritur intervale të besueshme të pasigurisë."
    )
    with st.expander("Konfigurimet e përzgjedhura"):
        rows = [
            {
                "Modeli": model_label(family),
                "Përdoret në kombinim": "Po" if family in selected_families else "Jo",
                "Parametrat": json.dumps(info.get("params", {})),
                "Pikët e krahasimit": info.get("composite"),
                "AUC ndaj rregullave": info.get("proxy_auc_07"),
                "Qëndrueshmëria": info.get("stability_jaccard"),
            }
            for family, info in (champions.get("unsupervised") or {}).items()
        ]
        if rows:
            st.dataframe(
                fmt_columns(
                    pd.DataFrame(rows).sort_values("Pikët e krahasimit", ascending=False),
                    {"Pikët e krahasimit": 3, "AUC ndaj rregullave": 3, "Qëndrueshmëria": 3},
                ),
                hide_index=True,
                use_container_width=True,
            )
        else:
            st.info("Konfigurimet e përzgjedhura nuk janë të disponueshme.")
        if champions.get("supervised_champion"):
            selected = champions["supervised_champion"]
            family = selected.get("family")
            family_labels = sup.drop_duplicates("family").set_index("family")["family_label_sq"]
            readable_family = family_labels.get(family, family) if family else "—"
            st.markdown(f"Për klasifikim zgjodhëm **{readable_family}**.")
            st.dataframe(
                fmt_columns(
                    pd.DataFrame([_model_summary(selected, readable_family)]),
                    {"ROC-AUC nga 2024": 4, "ROC-AUC (vlerësim i kryqëzuar)": 4},
                ),
                hide_index=True,
                use_container_width=True,
            )
        if champions.get("explainer"):
            explainer = champions["explainer"]
            explainer_family = explainer.get("family")
            explainer_name = (
                sup.drop_duplicates("family")
                .set_index("family")["family_label_sq"]
                .get(explainer_family, explainer_family)
                if explainer_family
                else "—"
            )
            st.markdown(
                f"Me **SHAP** shohim cilat të dhëna ndikuan në rezultatin e modelit "
                f"**{explainer_name}**. Ky model mëson nga etiketat e rregullave. "
                "SHAP këtu nuk shpjegon pikët e kombinuara të të gjitha modeleve."
            )
            st.dataframe(
                fmt_columns(
                    pd.DataFrame([_model_summary(explainer, explainer_name)]),
                    {"ROC-AUC nga 2024": 4, "ROC-AUC (vlerësim i kryqëzuar)": 4},
                ),
                hide_index=True,
                use_container_width=True,
            )

    with st.expander("A ndryshon përzgjedhja nëse ndryshojnë peshat?"):
        sensitivity = champions.get("model_election_sensitivity") or {}
        scenarios = sensitivity.get("alternate_weight_scenarios") or {}
        scenario_labels = {
            "balanced": "Pesha të balancuara",
            "stability_emphasis": "Më shumë peshë për qëndrueshmërinë",
            "proxy_emphasis": "Më shumë peshë për përputhjen me rregullat",
        }
        sensitivity_rows = [
            {
                "Skenari": scenario_labels.get(name, name),
                "Modelet e përzgjedhura": ", ".join(
                    model_label(family) for family in value.get("ensemble_families", [])
                ),
                "Jaccard ndaj përzgjedhjes bazë": value.get("top_k_jaccard_vs_declared"),
                "Konfigurime të ndryshuara": value.get("changed_family_configuration_count"),
            }
            for name, value in scenarios.items()
        ]
        precision = sensitivity.get("precision_at_k_ranking") or {}
        if precision:
            sensitivity_rows.append(
                {
                    "Skenari": f"Vetëm përputhja në {precision_k} tenderët e parë",
                    "Modelet e përzgjedhura": ", ".join(
                        model_label(family) for family in precision.get("ensemble_families", [])
                    ),
                    "Jaccard ndaj përzgjedhjes bazë": precision.get("top_k_jaccard_vs_declared"),
                    "Konfigurime të ndryshuara": None,
                }
            )
        if sensitivity_rows:
            st.dataframe(
                fmt_columns(
                    pd.DataFrame(sensitivity_rows),
                    {"Jaccard ndaj përzgjedhjes bazë": 3, "Konfigurime të ndryshuara": 0},
                ),
                hide_index=True,
                use_container_width=True,
            )
            st.caption(
                "Kur Jaccard është 1, pesha të ndryshme na çojnë te të njëjtat lloje modelesh. "
                "Këtu matim sa varet përzgjedhja nga peshat që caktuam."
            )
        else:
            st.info("Skenarët alternativë nuk janë të disponueshëm.")

    with st.expander("Gjurmueshmëria dhe riprodhimi i analizës"):
        st.caption(f"Rezultatet u gjeneruan më {fmt_datetime(champions.get('created_at'))}.")
        st.markdown(
            "Para se të shfaqë rezultatet, aplikacioni kontrollon kodet identifikuese "
            "në tabelën më poshtë. Kështu sigurohemi që tabelat dhe modelet i përkasin "
            "të njëjtit version të analizës. Përfundimet duhen verifikuar veçmas."
        )
        weights = champions.get("composite_weights") or {}
        if weights:
            st.markdown(
                "**Pikët e krahasimit** = "
                f"{fmt_number(weights.get('proxy_auc_07', 0), 2)} × përputhja me rregullat (AUC) + "
                f"{fmt_number(weights.get('stability_jaccard', 0), 2)} × qëndrueshmëria (Jaccard) + "
                f"{fmt_number(weights.get('seed_consistency', 0), 2)} × qëndrueshmëria ndaj "
                "rastësisë"
            )
        st.dataframe(
            pd.DataFrame(
                [
                    {"Gjurma": "Të dhënat", "Kodi": champions.get("data_fingerprint")},
                    {"Gjurma": "Protokolli", "Kodi": champions.get("protocol_fingerprint")},
                    {
                        "Gjurma": "Zbatimi i kodit",
                        "Kodi": champions.get("implementation_fingerprint"),
                    },
                ]
            ),
            hide_index=True,
            use_container_width=True,
        )
        st.caption(
            "Metodën e plotë e gjeni në `docs/methodology.md`. "
            "Tabela e plotë gjendet në `data/models/benchmark/leaderboard.md`."
        )

    with st.expander("Të dhëna teknike (në anglisht)"):
        st.json(
            {
                "supervised_champion": champions.get("supervised_champion"),
                "explainer": champions.get("explainer"),
                "composite_formula": champions.get("composite_formula"),
                "protocol": protocol,
            }
        )
