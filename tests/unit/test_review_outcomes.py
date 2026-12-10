import json

import pandas as pd
import pytest
from scripts.prepare_review_outcomes import (
    aggregate_outcomes,
    bind_identity,
    frozen_metadata,
    identity_maps,
    label_available_at,
    prepare,
    reconcile_decisions,
)


def test_outcome_aggregation_does_not_treat_unknown_as_negative_or_vote_conflicts():
    rows = []
    for ocid, states in {
        "positive": ["verified_remedy", "unresolved"],
        "negative": ["no_found", "no_found"],
        "unknown": ["no_found", "unresolved"],
        "conflict": ["verified_remedy", "no_found", "no_found"],
    }.items():
        for index, state in enumerate(states):
            rows.append(
                {
                    "ocid": ocid,
                    "outcome": state,
                    "available_at": "2026-11-12T00:00:00+00:00",
                    "evidence_urls": "https://example.org/source",
                    "provenance": f"source:{index}",
                }
            )
    result = aggregate_outcomes(pd.DataFrame(rows)).set_index("ocid")
    assert result.loc["positive", "label"] == 1
    assert result.loc["negative", "label"] == 0
    assert pd.isna(result.loc["unknown", "label"])
    assert result.loc["conflict", "outcome"] == "conflict"
    assert pd.isna(result.loc["conflict", "label"])


def test_label_availability_requires_publication_and_decision_and_takes_later_date():
    assert label_available_at("2020-01-01", "2021-02-03") == "2021-02-03T00:00:00+00:00"
    assert label_available_at("2021-02-03", "2020-01-01") == "2021-02-03T00:00:00+00:00"
    assert label_available_at("2020-01-01", "") == ""
    assert label_available_at("", "2021-02-03") == ""
    assert label_available_at("invalid", "2021-02-03") == ""


def test_identity_binding_rejects_ambiguous_or_conflicting_ids():
    gold = pd.DataFrame({"ocid": ["one", "two"], "tender_id": ["A-25-1", "B-25-2"]})
    by_number, by_ocid = identity_maps(gold)
    assert bind_identity({"tender_id": " a-25-1 "}, by_number, by_ocid) == "one"
    assert bind_identity({"tender_id": "A-25-10"}, by_number, by_ocid) is None
    with pytest.raises(ValueError, match="Conflicting"):
        bind_identity({"ocid": "two", "tender_id": "A-25-1"}, by_number, by_ocid)
    with pytest.raises(ValueError, match="unique normalized"):
        identity_maps(pd.DataFrame({"ocid": ["one", "two"], "tender_id": ["A-1", "a-1"]}))


def test_frozen_endpoint_must_be_explicit_and_hash_must_match(tmp_path):
    review = tmp_path / "frozen-reviews.csv"
    review.write_text("ocid,judgement\na,documented_concern\n")
    metadata = tmp_path / "summary.json"
    metadata.write_text(json.dumps({"interpretation": "looks official"}))
    assert frozen_metadata(review)[0] == ""
    metadata.write_text(
        json.dumps({"endpoint": "official_corrective_action", "frozen_reviews_sha256": "incorrect"})
    )
    with pytest.raises(ValueError, match="hash mismatch"):
        frozen_metadata(review)


def test_opposite_dispositions_conflict_only_for_same_complaint_not_shared_pdf():
    rows = pd.DataFrame(
        [
            {"decision_id": "A", "outcome": "corrective"},
            {"decision_id": "B", "outcome": "no_corrective"},
            {"decision_id": "C", "outcome": "corrective"},
            {"decision_id": "C", "outcome": "no_corrective"},
            {"decision_id": "A", "outcome": "corrective"},
        ]
    ).assign(
        ocid="one",
        evidence_url="https://example.org/combined-panel.pdf",
        decision_date="2025-01-01",
        publication_date="2025-01-02",
    )
    clean, conflicts = reconcile_decisions(rows)
    assert set(clean.decision_id) == {"A", "B"}
    assert len(clean) == 2
    assert set(conflicts.decision_id) == {"C"}
    assert len(conflicts) == 2


def _study_fixture(tmp_path, reviewed="old"):
    gold = tmp_path / "gold.parquet"
    pd.DataFrame(
        {
            "ocid": ["old", "held"],
            "tender_id": ["A-25-1", "B-26-2"],
            "year": [2025, 2026],
            "start_date": ["2025-01-01", "2026-01-01"],
        }
    ).to_parquet(gold)
    study = tmp_path / "study"
    prior = study / "prior"
    prior.mkdir(parents=True)
    pd.DataFrame(
        {
            "ocid": [reviewed],
            "judgement": ["documented_concern"],
            "evidence_urls": ["https://oshp.rks-gov.net/decision"],
        }
    ).to_csv(prior / "frozen-reviews.csv", index=False)
    (prior / "study.json").write_text(json.dumps({"endpoint": "official_corrective_action"}))
    return gold, study


def test_preparation_never_opens_sealed_output_and_freezes_input_hashes(tmp_path):
    gold, study = _study_fixture(tmp_path)
    output = study / "new-study"
    sealed = output / "sealed-evaluation"
    sealed.mkdir(parents=True)
    (sealed / "outcomes.csv").write_bytes(b"\xff\xff invalid CSV must never be opened")
    result = prepare(gold, study, output, holdout_year=2026, review_freeze="2026-11-12")
    assert result["holdout_size"] == 1
    assert result["development_counts"] == {"verified_remedy": 1}
    assert all("new-study" not in source["path"] for source in result["inputs"])
    assert len(result["outputs"]["holdout-2026.csv"]["sha256"]) == 64
    with pytest.raises(ValueError, match="existing reserved"):
        prepare(gold, study, output, holdout_year=2026, review_freeze="2026-11-12")


def test_preparation_refuses_prior_exposure_in_holdout(tmp_path):
    gold, study = _study_fixture(tmp_path, reviewed="held")
    with pytest.raises(ValueError, match="previously reviewed"):
        prepare(gold, study, study / "new-study", holdout_year=2026, review_freeze="2026-11-12")
