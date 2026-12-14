"""Local sensitivity uses the released votes, never complaint labels or a new fit."""

from pathlib import Path

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from procurement_review.vote_explanations import (
    BLOCKS,
    COHORTS,
    CUTOFF,
    FAMILIES,
    load_trials,
    references,
    replacement_ranks,
)
from thesis import paths

DIR = paths.MODELS / "vote_explanations"
ISTOG = "ocds-uhzcmx-633-25-5958-1-2-1"


def test_one_replacement_at_a_time_and_average_ties():
    scores = np.array([0.1, 0.2, 0.3, 0.3, 0.8, 1.0])
    trials = np.array([0.3, 0.8, 0.0, 0.3, 0.225, 2.0])
    expected = []
    for i, value in enumerate(trials):
        copy = pd.Series(scores.copy())
        copy.iloc[i] = value
        expected.append(copy.rank(pct=True).iloc[i])
    np.testing.assert_allclose(replacement_ranks(scores, scores, trials), expected)


def test_release_coverage_and_proof_of_istog():
    trials = load_trials(DIR, paths.ML_RELEASE)
    gold = pd.read_parquet(paths.GOLD_TENDERS)
    ids = gold.index[gold.high_confidence.eq(1)]
    chosen = gold.loc[ids].set_index("ocid")
    assert len(trials) == len(ids) * len(BLOCKS)
    assert set(chosen.index) == set(trials.index)
    assert set(trials.block) == set(BLOCKS)
    assert not trials.reference_ocid.eq(trials.index).any()
    full = gold.set_index("ocid")
    for scope, group in trials.groupby("scope"):
        fields = COHORTS[scope]
        pd.testing.assert_frame_equal(
            chosen.loc[group.index, fields].reset_index(drop=True),
            full.loc[group.reference_ocid, fields].reset_index(drop=True),
        )
    offsets = trials.loc[ISTOG].set_index("block")
    assert chosen.at[ISTOG, "model_agreement_count"] == 4
    assert (offsets.loc["structure", list(FAMILIES)] >= CUTOFF).sum() == 0
    assert (offsets.loc["participation", list(FAMILIES)] >= CUTOFF).sum() == 3
    ref = full.loc[offsets.at["structure", "reference_ocid"]]
    assert (ref.num_lots, ref.n_awards) == (1, 1)
    assert (chosen.loc[ISTOG, "num_lots"], chosen.loc[ISTOG, "n_awards"]) == (19, 19)
    assert all(
        chosen.at[ISTOG, k] == ref[k]
        for k in BLOCKS["structure"]
        if k not in {"num_lots", "n_awards"}
    )
    assert len(references(gold, pd.Index([ids[0]]))) == len(BLOCKS)


def test_missing_or_inconsistent_sensitivity_stays_unavailable(tmp_path):
    assert load_trials(tmp_path, paths.ML_RELEASE).empty
    (tmp_path / "manifest.json").write_bytes((DIR / "manifest.json").read_bytes())
    (tmp_path / "trials.parquet").write_bytes(b"partial write")
    assert load_trials(tmp_path, paths.ML_RELEASE).empty
    assert load_trials(DIR, tmp_path / "manifest.json").empty


def test_istog_display_explains_an_actual_vote_without_a_red_flag():
    root = Path(__file__).resolve().parents[1]
    app = AppTest.from_file(
        str(root / "streamlit_app/pages/0_Gjej_anomali.py"), default_timeout=180
    )
    app.query_params["walkthrough"] = "lotet"
    app.run()
    assert not app.exception
    frame = app.dataframe[0].value
    assert (
        len(frame) == 1
        and frame.iloc[0]["Flamuj të kuq"] == 0
        and frame.iloc[0]["Numri i sinjaleve"] == 1
    )
    assert any(ISTOG in c.value for c in app.caption)
    shown = " ".join(" ".join(b.value.split()) for b in app.markdown)
    for fact in [
        "19 lote",
        "468 € për lot",
        "4 nga 4 modelet e veçuan",
        "Vetëm për testim",
        "Asnjë nga 4 modelet nuk e veçoi",
        "A lejohej oferta për një lot të vetëm?",
        "1 lot · 1 vendim",
        "HBOS",
        "Isolation Forest",
        "One-Class SVM",
        "KNN",
    ]:
        assert fact in shown
