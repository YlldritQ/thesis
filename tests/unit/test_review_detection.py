import pandas as pd
import pytest

from procurement_review.review_detection import flag_metrics, link_cases, ranking_metrics


def cases():
    return pd.DataFrame(
        {
            "case_id": ["c1", "c2", "c3"],
            "tender_id": [" A-20-1 ", "a-20-1", "missing-20-2"],
            "filed_date": ["2020-02-01", "2020-03-01", "2020-04-01"],
            "status": ["dismissed", "pending", "withdrawn"],
            "source_url": ["https://example.test/register"] * 3,
            "source_sha256": ["a" * 64] * 3,
        }
    )


def tenders():
    return pd.DataFrame(
        {
            "ocid": ["one", "two", "older"],
            "tender_id": ["a-20-1", "b-20-2", "c-18-3"],
            "year": [2020, 2020, 2018],
            "start_date": ["2020-01-01", "2020-01-02", "2018-01-01"],
        }
    )


def link(t, c, complete=True):
    return link_cases(
        t, c, coverage_start="2019-12-12", observed_through="2026-11-11", complete_census=complete
    )


def test_review_registration_counts_regardless_of_disposition_and_deduplicates_tenders():
    labels, linked = link(tenders(), cases())
    labels = labels.set_index("ocid")
    assert labels.at["one", "label_any_review"] == 1
    assert labels.at["one", "registry_case_count"] == 2
    assert labels.at["two", "label_any_review"] == 0
    assert pd.isna(labels.at["older", "label_any_review"])
    assert linked.match_status.tolist() == ["exact", "exact", "not_in_archive"]


def test_incomplete_census_cannot_create_negative_labels():
    labels, _ = link(tenders(), cases(), complete=False)
    assert labels.label_any_review.dropna().tolist() == [1]


def test_future_or_missing_archive_dates_cannot_create_negative_labels():
    for date in ["2026-11-11T23:30:00Z", None]:
        t = tenders()
        t.loc[1, ["year", "start_date"]] = [2026, date]
        labels, _ = link(t, cases())
        assert pd.isna(labels.set_index("ocid").at["two", "label_any_review"])


def test_ambiguous_identity_never_guesses_a_tender():
    t = tenders()
    t.loc[1, "tender_id"] = "A-20-1"
    labels, linked = link(t, cases())
    assert labels.label_any_review.isna().all()
    assert linked.match_status.tolist()[:2] == ["ambiguous_archive_identifier"] * 2


def test_documented_identity_bridge_and_unresolved_identity_are_distinct():
    options = {
        "coverage_start": "2019-12-12",
        "observed_through": "2026-11-11",
        "complete_census": True,
    }
    labels, _ = link_cases(tenders(), cases(), uncertain_ocids=("two",), **options)
    assert pd.isna(labels.set_index("ocid").at["two", "label_any_review"])
    bridge = pd.DataFrame(
        [
            {
                "case_id": "c3",
                "ocid": "two",
                "evidence_url": "https://example.test/pdf",
                "evidence_sha256": "b" * 64,
                "reason": "Official complaint prints canonical tender number",
            }
        ]
    )
    labels, linked = link_cases(
        tenders(), cases(), identity_bridges=bridge, uncertain_ocids=("two",), **options
    )
    assert labels.set_index("ocid").at["two", "label_any_review"] == 1
    assert linked.set_index("case_id").at["c3", "match_status"] == "documented_identity_bridge"
    bridge.loc[0, "case_id"] = "c1"
    with pytest.raises(ValueError, match="conflicts"):
        link_cases(tenders(), cases(), identity_bridges=bridge, **options)


def test_invalid_dates_future_cases_and_duplicate_cases_fail():
    for bad in ["invalid", "2026-11-12"]:
        c = cases()
        c.loc[0, "filed_date"] = bad
        with pytest.raises(ValueError):
            link(tenders(), c)
    with pytest.raises(ValueError):
        link(tenders(), pd.concat([cases(), cases()]))


def test_all_flags_have_full_recall_but_report_full_workload_and_base_rate():
    labels = pd.Series([1, 0, 0, 1], index=list("abcd"))
    result = flag_metrics(labels, pd.Series(True, index=labels.index))
    assert result["registered_review_recall"] == 1
    assert result["registered_review_precision"] == 0.5
    assert result["workload_fraction"] == 1
    assert result["flagged_without_registered_review"] == 2


def test_rank_ties_are_stable_and_missing_scores_do_not_silently_remove_misses():
    labels = pd.Series([1, 0, 1], index=list("bac"))
    labels.index.name = "ocid"
    scores = pd.Series([0.5, 0.5, 0.1], index=list("bac"))
    scores.index.name = "ocid"
    result = ranking_metrics(labels, scores, budgets=(1,), fractions=())
    assert result["budgets"]["top_1"]["flagged_registered_reviews"] == 0
    with pytest.raises(ValueError):
        ranking_metrics(labels, scores.iloc[:2])
    with pytest.raises(ValueError):
        ranking_metrics(labels, scores.where(scores.gt(0.1)))
