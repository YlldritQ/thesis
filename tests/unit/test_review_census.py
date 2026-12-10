import pandas as pd
import pytest
from scripts.evaluate_review_census import assess


def inputs():
    cohort = pd.DataFrame(
        {
            "ocid": ["a", "b", "c", "d"],
            "start_date": ["2026-01-01"] * 4,
            "horizon_end": ["2026-06-30"] * 4,
        }
    )
    rankings = pd.DataFrame(
        {"ocid": ["a", "b", "c", "d"], "baseline": [1, 2, 3, 4], "candidate": [1, 3, 2, 4]}
    )
    reviews = pd.DataFrame(
        {
            "ocid": ["a", "b", "c", "d"],
            "outcome": ["unresolved", "no_order_found", "corrective", "unresolved"],
            "evidence_urls": ["https://example.org/source"] * 4,
            "qualifying_order_date": [None, None, "2026-06-30", None],
        }
    )
    return cohort, rankings, reviews


def run(cohort, rankings, reviews):
    return assess(
        cohort,
        rankings,
        reviews,
        strategies=["baseline", "candidate"],
        baseline="baseline",
        budgets=[2],
    )


def test_shared_unknown_cancels_in_paired_difference():
    result = run(*inputs())
    metrics = result["strategies"]["candidate"]["2"]
    assert metrics["verified_yield"] == 0.5
    assert metrics["yield_bounds"] == [0.5, 1.0]
    assert metrics["difference_bounds_from_baseline"] == [1, 1]
    assert metrics["recorded_order_recall_bounds"] == [0.5, 1.0]
    assert result["unresolved"] == 2


def test_outcome_after_followup_is_rejected():
    cohort, rankings, reviews = inputs()
    reviews.loc[2, "qualifying_order_date"] = "2026-07-01"
    with pytest.raises(ValueError, match="within the horizon"):
        run(cohort, rankings, reviews)


def test_date_formats_and_contradictory_judgments():
    cohort, rankings, reviews = inputs()
    cohort.loc[0, "start_date"] = "2026-01-01T00:00:00.123+01:00"
    assert run(cohort, rankings, reviews)["verified_corrective"] == 1
    reviews.loc[1, "qualifying_order_date"] = "2026-03-01"
    with pytest.raises(ValueError, match="Only corrective"):
        run(cohort, rankings, reviews)


def test_census_cannot_silently_drop_or_duplicate_cases():
    cohort, rankings, reviews = inputs()
    with pytest.raises(ValueError, match="exact frozen cohort"):
        run(cohort, rankings, reviews.iloc[:3])
    with pytest.raises(ValueError, match="duplicate OCIDs"):
        run(cohort, rankings, pd.concat([reviews, reviews.iloc[:1]]))


def test_ranking_must_be_a_full_permutation():
    cohort, rankings, reviews = inputs()
    rankings.loc[2, "candidate"] = 1
    with pytest.raises(ValueError, match="complete ordinal ranking"):
        run(cohort, rankings, reviews)


def test_cohort_fields_cannot_override_independent_judgments():
    cohort, rankings, reviews = inputs()
    cohort["outcome"] = "corrective"
    cohort["qualifying_order_date"] = "2026-03-01"
    assert run(cohort, rankings, reviews)["verified_corrective"] == 1


def test_declared_source_calendar_controls_horizon_boundaries():
    cohort, rankings, reviews = inputs()
    cohort["start_date"] = "2026-01-01T23:40:00Z"
    cohort["horizon_end"] = "2026-06-30T23:40:00Z"
    reviews.loc[2, "qualifying_order_date"] = "2026-07-01"
    result = assess(
        cohort,
        rankings,
        reviews,
        strategies=["baseline"],
        baseline="baseline",
        budgets=[2],
        calendar_timezone="Etc/GMT-1",
    )
    assert result["verified_corrective"] == 1
    reviews.loc[2, "qualifying_order_date"] = "2026-01-01"
    with pytest.raises(ValueError, match="within the horizon"):
        assess(
            cohort,
            rankings,
            reviews,
            strategies=["baseline"],
            baseline="baseline",
            budgets=[2],
            calendar_timezone="Etc/GMT-1",
        )
