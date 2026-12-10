# Rejected market-context challenger

This archive preserves the complete declared development comparison (13 strategies), the selected `market_close_catboost` model, and its frozen scores. The candidate underperformed in the untouched comparison and **was not promoted**. Official outcome counts and any subsequent document recovery are recorded in `../results.json`; they must not be substituted into this development set.

The model targets retrieval of documented OSHP corrective orders. A high score is neither a calibrated probability nor a finding of fraud. Training combines 1,384 resolved recent reviews (119 documented orders) with 885 older adjudicated cases weighted 0.25. Recent reviews mix any-time and fixed 180-day endpoints and were selectively collected. Development includes 2025 and 2026 cases; the new 2025 cohort is case-disjoint, not a prospective temporal forecast.

`market-protocol.json` records the first fixed candidate set; `graph-protocol-addendum.json` records the observed co-participation extension declared before it was fitted. `combined-selection.json` preserves all 13 development summaries. Selection maximized the weaker of two buyer-group validation repetitions at 18 reviews, then mean average precision. `queue-freeze.json` predates outcome review. The original experiment files retain their original paths and hashes as provenance; reproduction uses the repository paths below.

## Reproduction

Install the project's optional `review-ranking` dependency in the intended environment. From the repository root, choose a new output directory:

```sh
python scripts/train_market_ranker.py \
  --gold data/gold/tender_summary.parquet \
  --awards data/silver/awards.parquet \
  --feature-decisions data/external/review_labels/feature-decisions.csv \
  --auxiliary-decisions data/external/review_labels/auxiliary-decisions.csv \
  --development data/external/review_labels/market-development-outcomes.csv \
  --eligible data/external/review_evaluation/market2025/experiment/eligible-2025.csv \
  --score-year 2025 \
  --output /tmp/market-ranker-reproduction
```

The CLI rejects existing output directories and training/cohort overlap. It recomputes features, fits the fixed seed-7 and seed-19 CatBoost models, and saves scores, ranks, a serialized model, the computed feature table, and an input/output manifest. It never changes the operational pipeline or dashboard. `market-auxiliary-labels.csv` is an audit copy of the derived older labels; the CLI derives them again from `auxiliary-decisions.csv`.

Fresh extraction reproduced all 10,356 × 48 original feature values exactly. Fresh training reproduced all 8,087 frozen candidate scores and ranks exactly, with maximum score difference zero. See `reproduction-check.json` and `reproduction-manifest.json`. The frozen gold, awards and decision input hashes must match those in the manifest for exact reproduction.

## What failed

The selected model used 29 numeric fields and four categorical fields. Product-market peers came from completed awards in the preceding three calendar years with compatible recorded category, procedure and approximate value, using title similarity when sufficient support existed. A minimum of five observations was required for comparison statistics. Observed bidder lists were not treated as complete responsive-bid records. Current-tender award amount, winner, award status and award delay were excluded from the selected columns, but compiled source fields can still reflect later revisions.

The post-lock descriptive audit in `post-test-shift.json` identified a strong time proxy: the archive-age feature received 43.7% of internal model importance. The two development top-18 queues had median archive ages of 22 and 31 days and median notice durations of 71 and 65 days; the untouched selected 100 had corresponding medians of 238 and 22.5 days. Development also overrepresented expensive, previously reviewed tenders. These associations are consistent with selection and snapshot shift; they do not prove a causal explanation. No model was refitted or retuned after examining the new results.

The archive reference is the latest observed release or award event, a lower bound on capture time rather than an actual capture timestamp. This feature is snapshot-sensitive and does not establish what would have been known prospectively. Buyer grouping alone did not prevent these time and selection effects. A development score of 10 verified orders among 18 selected reviews therefore did not predict the untouched yield.

`legal-case-ranks.csv` is a separate post-lock descriptive audit across full annual cohorts. Three rows were already in older auxiliary training, and all ranks use models trained on later years. Legal status and finality belong to the separate legal source register. These ranks must not be reported as independent fraud recall; an absent tender receives no invented rank.
