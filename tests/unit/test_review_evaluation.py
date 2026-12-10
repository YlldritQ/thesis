import json
from pathlib import Path

import pandas as pd

from procurement_review.evaluation import (
    load_registration_evaluation,
    load_registration_scores,
    load_review_evaluation,
)
from procurement_review.review_detection import flag_metrics, ranking_metrics
from thesis.lineage import file_sha256


def test_historical_metrics_are_hidden_when_source_dataset_changes(tmp_path):
    gold = tmp_path / "gold"
    awards = tmp_path / "awards"
    report = tmp_path / "report.json"
    gold.write_text("original tenders")
    awards.write_text("original awards")
    payload = {
        "schema_version": 1,
        "endpoint": "official_corrective_order",
        "gold_sha256": file_sha256(gold),
        "awards_sha256": file_sha256(awards),
        "studies": [],
    }
    report.write_text(json.dumps(payload))
    assert load_review_evaluation(report, gold, awards) == payload
    awards.write_text("new award evidence")
    assert load_review_evaluation(report, gold, awards) == {}
    assert load_review_evaluation(tmp_path / "missing", gold, awards) == {}


def test_registration_queue_is_bound_to_the_snapshot_and_actual_score_file(tmp_path):
    gold, awards = tmp_path / "gold.parquet", tmp_path / "awards"
    pd.DataFrame({"ocid": ["a", "b"], "year": [2025, 2025]}).to_parquet(gold)
    awards.write_text("award snapshot")
    queue = tmp_path / "queue"
    queue.mkdir()
    frame = pd.DataFrame(
        {
            "ocid": ["a", "b"],
            "year": [2025, 2025],
            "review_score": [0.9, 0.2],
            "rank": [1, 2],
            "flag_recall80": [True, False],
            "flag_recall90": [True, True],
            "flag_recall95": [True, True],
        }
    )
    frame.to_csv(queue / "scores.csv", index=False)
    manifest = {
        "schema_version": 1,
        "endpoint": "documented_OSHP_complaint_registration_regardless_of_outcome",
        "status": "validated_retrospective_demo",
        "gold_sha256": file_sha256(gold),
        "awards_sha256": file_sha256(awards),
        "scores_sha256": file_sha256(queue / "scores.csv"),
    }
    (queue / "manifest.json").write_text(json.dumps(manifest))
    metadata, loaded = load_registration_scores(queue, gold, awards)
    assert metadata == manifest and loaded.ocid.tolist() == ["a", "b"]
    (queue / "scores.csv").write_text("changed scores")
    assert load_registration_scores(queue, gold, awards)[1].empty
    frame.to_csv(queue / "scores.csv", index=False)
    awards.write_text("changed source")
    assert load_registration_scores(queue, gold, awards)[1].empty


def test_published_retrieval_counts_match_frozen_case_judgments():
    """The dashboard cannot silently publish a better result than its case evidence."""
    root = Path(__file__).resolve().parents[2]
    payload = json.loads((root / "data/models/review_evaluation.json").read_text())
    for study in payload["studies"]:
        directory = root / study["results_path"]
        directory = directory.parent
        judgments = pd.read_csv(directory / "reviews.csv").set_index("ocid")
        rankings = pd.read_csv(directory / "rankings.csv").set_index("ocid")
        frozen = json.loads((directory / "freeze.json").read_text())
        for name in ("cohort", "rankings"):
            assert file_sha256(directory / f"{name}.csv") == frozen[f"{name}_sha256"]
        result = study["results"]
        for row in study["rows"]:
            displayed = result["strategies"][row["strategy"]][str(row["budget"])]
            assert row["budget"] == displayed["review_budget"]
            assert "confirmed" not in row and "unresolved" not in row
        assert file_sha256(directory / "reviews.csv") == result["inputs_sha256"]["reviews"]
        assert set(judgments.index) == set(rankings.index)
        assert len(judgments) == result["cohort_size"]
        selection_path = directory / "selection-manifest.json"
        if selection_path.exists():
            selection = json.loads(selection_path.read_text())
            for name, digest in selection["files"].items():
                assert file_sha256(directory / "selection" / name) == digest
            population = pd.read_csv(directory / "selection/rankings.csv").set_index("ocid")
            assert len(population) == selection["cohort_n"]
            selected_union = set()
            for strategy in selection["methods"]:
                selected = set(population[strategy].nsmallest(selection["primary_budget"]).index)
                assert selected == set(
                    rankings[strategy].nsmallest(selection["primary_budget"]).index
                )
                selected_union.update(selected)
            assert selected_union == set(judgments.index)
        for strategy, budgets in result["strategies"].items():
            for budget, metrics in budgets.items():
                selected = judgments.loc[rankings[strategy].nsmallest(int(budget)).index]
                assert (
                    int(selected.outcome.eq("corrective").sum()) == metrics["verified_corrective"]
                )
                assert int(selected.outcome.eq("unresolved").sum()) == metrics["unresolved"]


def test_published_registration_results_match_frozen_predictions_and_demo():
    """Recompute displayed claims from the heldout scores, including unknown IDs."""
    root = Path(__file__).resolve().parents[2]
    directory = root / "data/external/review_evaluation/registration"
    for name, digest in json.loads((directory / "artifact-manifest.json").read_text()).items():
        assert file_sha256(directory / name) == digest
    gold, awards = root / "data/gold/tender_summary.parquet", root / "data/silver/awards.parquet"
    report = load_registration_evaluation(
        root / "data/models/review_registration_evaluation.json", gold, awards
    )
    assert report
    labels = pd.read_csv(directory / "labels.csv").set_index("ocid", verify_integrity=True)
    scores = pd.read_csv(directory / "heldout-scores.csv", float_precision="round_trip").set_index(
        "ocid", verify_integrity=True
    )
    baseline = pd.read_csv(
        directory / "operational-baselines.csv", float_precision="round_trip"
    ).set_index("ocid", verify_integrity=True)
    freeze = json.loads((directory / "heldout-freeze.json").read_text())
    assert file_sha256(directory / "heldout-scores.csv") == freeze["scores_sha256"]
    results = json.loads((directory / "results.json").read_text())
    assert report["results"] == results
    for row in report["comparisons"]:
        assert row["metrics"] == results["years"][str(row["year"])]["flags"][row["strategy"]]
    for year in (2025, 2026):
        ids = labels.index[labels.year.eq(year) & labels.coverage_status.eq("covered")]
        assert set(ids) == set(scores.index[scores.year.eq(year)])
        truth = labels.loc[ids, "label_any_review"].astype(int)
        old = baseline.loc[ids]
        current = scores.loc[ids]
        flags = {
            "strict_priority": old.screen_status.eq("review"),
            "priority_or_source_check": old.screen_status.isin(["review", "source_check"]),
            "original_rules": old.rule_score.ge(0.5),
            "original_ensemble": old.ensemble_score.ge(0.5),
            **{f"candidate_recall{k}": current[f"flag_recall_{k}"] for k in (80, 90, 95)},
        }
        expected = results["years"][str(year)]
        assert len(ids) == expected["n"] and int(truth.sum()) == expected["positive"]
        assert {name: flag_metrics(truth, value) for name, value in flags.items()} == expected[
            "flags"
        ]
        work = int(old.ensemble_score.ge(0.5).sum())
        assert (
            ranking_metrics(truth, current.candidate, budgets=(85, 100, 235, work))
            == expected["rankings"]["new_candidate"]
        )
    manifest, demo = load_registration_scores(
        root / "data/models/review_registration", gold, awards
    )
    demo = demo.set_index("ocid", verify_integrity=True)
    assert demo.loc[scores.index, "review_score"].equals(scores.candidate.rename("review_score"))
    for cutoff in (80, 90, 95):
        assert (
            demo.loc[scores.index, f"flag_recall{cutoff}"].eq(scores[f"flag_recall_{cutoff}"]).all()
        )
    unscored = pd.read_csv(root / "data/models/review_registration/unscored.csv")
    assert set(demo.index).isdisjoint(unscored.ocid)
    assert set(demo.index) | set(unscored.ocid) == set(labels.index)
    assert unscored.reason.eq("missing_source_year").all()
    assert len(demo) == manifest["scored_cases"]
