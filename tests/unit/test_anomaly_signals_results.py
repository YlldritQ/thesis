"""The published anomaly-signal study recomputes from its stored scores and inputs."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from procurement_review.anomaly_signals import (
    FAMILIES,
    NOTICE_RULES,
    context_score,
    contributions,
    fit_signal_weights,
    load_weighted_anomalies,
    rolling_detector_scores,
    rule_score,
    signal_inputs,
    signal_metrics,
    unsupervised_combinations,
    within_year_rank,
)
from thesis.lineage import file_sha256

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "data/external/review_evaluation/anomaly_signals"
RESULTS = EVIDENCE / "results/results.json"
DEMO = ROOT / "data/models/anomaly_signals"
GOLD, AWARDS = ROOT / "data/gold/tender_summary.parquet", ROOT / "data/silver/awards.parquet"
LABELS = ROOT / "data/external/review_evaluation/registration/labels.csv"


@pytest.fixture(scope="module")
def study():
    results = json.loads(RESULTS.read_text())
    gold = pd.read_parquet(GOLD).set_index("ocid", verify_integrity=True)
    gold = gold.loc[gold["year"].notna()].copy()
    gold["year"] = gold["year"].astype(int)
    stored = pd.read_parquet(EVIDENCE / "results/rolling-detector-scores.parquet")
    labels = pd.read_csv(LABELS).set_index("ocid", verify_integrity=True)
    covered = labels.index[labels.coverage_status.eq("covered")]
    truth = labels.loc[covered, "label_any_review"].astype(int)
    return results, gold, stored, truth


def test_the_study_follows_its_frozen_plan_and_inputs(study):
    results, *_ = study
    assert results["plan_sha256"] == file_sha256(EVIDENCE / "plan.json")
    for name, path in (("gold", GOLD), ("awards", AWARDS), ("labels", LABELS)):
        assert results["inputs_sha256"][name] == file_sha256(path)
    decision = results["decision"]
    # D1 failed: the four-detector ensemble does not beat the single detector of the year before.
    assert decision["D1_ensemble_beats_single_detector"] is False
    assert results["comparisons"]["D1_mean4_vs_best_previous"]["high"] < 0
    assert decision["D2_weighted_view_added"] is True


def test_metrics_recompute_from_the_stored_rolling_scores(study):
    results, gold, stored, truth = study
    year = gold["year"]
    notice = stored[[f"notice_time__{f}" for f in FAMILIES]]
    notice.columns = list(FAMILIES)
    ranks = within_year_rank(notice, year)
    combos = unsupervised_combinations(
        ranks, rule_score(gold, NOTICE_RULES), context_score(gold), year
    )
    inputs = signal_inputs(ranks, context_score(gold), gold, NOTICE_RULES)
    for target in (2022, 2024, 2025):
        ids = truth.index[year.reindex(truth.index).eq(target)]
        shown = results["per_year"][str(target)]
        for name in ("mean4", "vote4", "mean8", "published_formula"):
            assert signal_metrics(truth.loc[ids], combos.loc[ids, name]) == pytest.approx(
                shown[name]
            )
        assert signal_metrics(truth.loc[ids], notice.loc[ids, "knn"]) == pytest.approx(
            shown["single_knn"]
        )
        train = truth.index[year.reindex(truth.index).between(2020, target - 1)]
        model = fit_signal_weights(inputs.loc[train], truth.loc[train])
        weighted = pd.Series(
            model.predict_proba(inputs.loc[ids].to_numpy(dtype=float))[:, 1], index=ids
        )
        assert signal_metrics(truth.loc[ids], weighted) == pytest.approx(shown["weighted_all"])


def test_demo_scores_are_the_final_weights_applied_to_the_stored_signals(study):
    results, gold, stored, truth = study
    manifest, scores, loaded = load_weighted_anomalies(DEMO, RESULTS, GOLD, AWARDS)
    assert manifest and loaded == results and len(scores) == len(gold)
    year = gold["year"]
    notice = stored[[f"notice_time__{f}" for f in FAMILIES]]
    notice.columns = list(FAMILIES)
    inputs = signal_inputs(within_year_rank(notice, year), context_score(gold), gold, NOTICE_RULES)
    train = truth.index[year.reindex(truth.index).between(2020, 2024)]
    model = fit_signal_weights(inputs.loc[train], truth.loc[train])
    weights = pd.Series(model.named_steps["logit"].coef_[0], index=inputs.columns)
    assert weights.to_dict() == pytest.approx(manifest["weights_per_standard_deviation"])
    scores = scores.set_index("ocid").loc[inputs.index]
    expected = model.predict_proba(inputs.to_numpy(dtype=float))[:, 1]
    np.testing.assert_allclose(scores["anomaly_score"], expected, atol=5e-7)
    parts = contributions(model, inputs).round(4)
    np.testing.assert_allclose(
        scores[[f"contribution__{c}" for c in inputs.columns]].to_numpy(), parts.to_numpy()
    )
    # Exactly the top 5% of every year from 2020 is flagged; earlier years are not listed.
    listed_years = scores.loc[scores.year.ge(2020)]
    sizes = listed_years.groupby("year")["flag_top5"].sum()
    counts = listed_years.groupby("year").size()
    assert (sizes == np.ceil(0.05 * counts).astype(int)).all()
    assert not scores.loc[scores.year.lt(2020), "flag_top5"].any()
    # Single-bidder flags weigh against a complaint: the marker's blind spot is visible.
    assert manifest["weights_per_standard_deviation"]["SINGLE_BIDDER"] < 0


# The local outlier factor and the elliptic envelope do not refit to the last digit on
# every processor. The numeric library rounds intermediate results differently on each
# processor type; the choice among nearly equal neighbour distances and the robust
# covariance fit turn that into visible differences. Against the stored scores, which
# come from an Apple processor, two processor types of GitHub's machines gave: at most
# 0.0008 on the scale from 0 to 1 and a rank correlation of 0.9995 or more. For the
# elliptic envelope that is what another random seed does as well. One neighbour fewer,
# another share of variance or a year less of history moves a score by 0.014 or more.
PROCESSOR_DEPENDENT = ("lof", "ee")


def test_one_year_of_detectors_refits(study):
    _, gold, stored, _ = study
    params = {
        family: spec["params"]
        for family, spec in json.loads((ROOT / "data/models/benchmark/champions.json").read_text())[
            "unsupervised"
        ].items()
    }
    refit = rolling_detector_scores(gold, "notice_time", params, [2025])
    published = stored.loc[refit.index, [f"notice_time__{f}" for f in FAMILIES]]
    published.columns = list(FAMILIES)
    same_everywhere = [f for f in FAMILIES if f not in PROCESSOR_DEPENDENT]
    np.testing.assert_allclose(
        refit[same_everywhere].to_numpy(),
        published[same_everywhere].to_numpy(),
        rtol=0,
        atol=1e-9,
    )
    for family in PROCESSOR_DEPENDENT:
        np.testing.assert_allclose(
            refit[family].to_numpy(),
            published[family].to_numpy(),
            rtol=0,
            atol=5e-3,
            err_msg=family,
        )
        assert refit[family].rank().corr(published[family].rank()) >= 0.995, family


def test_evidence_files_and_post_hoc_baselines_reproduce(tmp_path):
    from scripts.evaluate_anomaly_signal_baselines import evaluate

    for name, digest in json.loads((EVIDENCE / "artifact-manifest.json").read_text()).items():
        assert file_sha256(EVIDENCE / name) == digest
    rerun = evaluate(
        GOLD,
        LABELS,
        EVIDENCE / "results/rolling-detector-scores.parquet",
        tmp_path / "posthoc.json",
    )
    assert rerun == json.loads((EVIDENCE / "posthoc-baselines.json").read_text())
    assert rerun["status"].startswith("post hoc")
    macro = rerun["macro_average_precision_2022_2024"]
    # Ranking by value alone beats every anomaly signal; the docs and pages must say so.
    assert macro["value_only"]["all"] > macro["weighted_all"]["all"] > macro["mean4"]["all"]
    assert rerun["value_only_vs_weighted_all"]["low"] > 0


def test_listed_reasons_are_strong_anomalies_the_tender_has():
    from procurement_review.anomaly_signals import PRESENT_CONTEXT, PRESENT_RANK, top_reasons

    manifest, scores, _ = load_weighted_anomalies(DEMO, RESULTS, GOLD, AWARDS)
    signals = scores.filter(like="signal__").rename(columns=lambda c: c.removeprefix("signal__"))
    parts = scores.filter(like="contribution__").rename(
        columns=lambda c: c.removeprefix("contribution__")
    )
    present = signals.copy().astype(bool)
    for column in signals:
        level = (
            PRESENT_RANK if column in FAMILIES else PRESENT_CONTEXT if column == "context" else 1
        )
        present[column] = signals[column].ge(level - 5e-5)
    recomputed = top_reasons(parts, present)
    assert recomputed.equals(scores["top_reasons"].rename(None)) or (
        (recomputed != scores["top_reasons"]).mean() < 0.001
    )
    for codes, row in zip(scores["top_reasons"], signals.itertuples(index=False)):
        for code in filter(None, codes.split(";")):
            value = getattr(row, code)
            level = (
                PRESENT_RANK if code in FAMILIES else PRESENT_CONTEXT if code == "context" else 1
            )
            assert value >= level - 5e-5
    # Lists start in 2020 and every listed year flags exactly its top 5%.
    listed = scores.loc[scores.flag_top5]
    assert listed.year.min() >= 2020 and listed.fitted_on_earlier_years.all()
