# Maintenance scripts

## Reproduce the registered-review benchmark

The current target is any documented OSHP complaint registration, regardless
of its outcome. The published census, identity decisions, frozen model
selection and evaluation are in `data/external/review_evaluation/registration/`.
The dashboard's dataset-bound model and scores are in
`data/models/review_registration/`. This model is a retrospective study artifact;
the daily Airflow pipeline does not automatically refresh or promote it.

Recompute the published test metrics without fitting a model:

```bash
.venv/bin/python scripts/evaluate_review_registration.py \
  --labels data/external/review_evaluation/registration/labels.csv \
  --scores data/external/review_evaluation/registration/heldout-scores.csv \
  --baselines data/external/review_evaluation/registration/operational-baselines.csv \
  --freeze data/external/review_evaluation/registration/heldout-freeze.json \
  --output /tmp/review-registration-results.json
```

Fit the selected model again with the optional `review-ranking` dependencies
installed. Training uses 2020–2024; cutoffs come from the frozen 2024 selection:

```bash
.venv/bin/python scripts/train_registration_ranker.py \
  --gold data/gold/tender_summary.parquet \
  --labels data/external/review_evaluation/registration/labels.csv \
  --selection data/external/review_evaluation/registration/selected-freeze.json \
  --output /tmp/registration-reproduction
```

Add `--all-source --model data/models/review_registration/model.joblib` to
score all dated archive tenders with the trusted frozen model without fitting.
Older and uncertain-identity rows retain their outside-evaluation status;
missing-year rows are listed as unscored. All output destinations must be new.
`prepare_review_registration.py --help` documents source linking, and
`python -m procurement_review.review_registry --help` documents census capture.
The [study](../docs/review-ranking-experiment.md) explains coverage, provenance,
misses and the distinction between review retrieval and fraud detection.

### Updated ranker with bidder histories (v2)

The promoted model adds histories of the bidding operators and similar earlier
tenders. It was selected on rolling folds 2022–2024 for workload at 80–95%
recall and confirmed once on 2025; evidence is in
`data/external/review_evaluation/registration_v2/` and the demo model in
`data/models/review_registration_v2/`. The v1 commands above still reproduce
the preserved baseline. Training and recomputing explanations need the optional CatBoost dependency:
`uv pip install -e '.[review-ranking]'`. Evaluation and the dashboard use only
the stored files.

```bash
.venv/bin/python scripts/train_registration_history_ranker.py \
  --gold data/gold/tender_summary.parquet \
  --raw data/raw/kosovo_ocds.jsonl \
  --labels data/external/review_evaluation/registration/labels.csv \
  --cases data/external/review_evaluation/registration/linked-cases.csv \
  --selection data/external/review_evaluation/registration_v2/selected-freeze.json \
  --output /tmp/registration-v2-reproduction

.venv/bin/python scripts/evaluate_registration_history.py \
  --labels data/external/review_evaluation/registration/labels.csv \
  --v1-scores data/external/review_evaluation/registration/heldout-scores.csv \
  --v2-scores data/external/review_evaluation/registration_v2/confirmation-scores.csv \
  --selection data/external/review_evaluation/registration_v2/selected-freeze.json \
  --output /tmp/registration-v2-results.json
```

Add `--all-source --awards data/silver/awards.parquet --model
data/models/review_registration_v2/model.joblib` to score every dated archive
tender with the frozen model. Refitting reproduces the 57,558 frozen
confirmation scores for 2020–2026 exactly
(`registration_v2/reproduction-check.json`); the published
`confirmation-scores.csv` holds the 9,624 rows of 2025 and 2026. Neither model
is refreshed by the daily Airflow pipeline.

The unsupervised anomaly signals are tested against registered complaints by
refitting every detector year by year on earlier years only, with notice-time
inputs, and by learning signal weights from earlier years' complaints; the plan
is frozen in `data/external/review_evaluation/anomaly_signals/plan.json`:

```bash
.venv/bin/python scripts/evaluate_anomaly_signals.py \
  --plan data/external/review_evaluation/anomaly_signals/plan.json \
  --gold data/gold/tender_summary.parquet \
  --awards data/silver/awards.parquet \
  --labels data/external/review_evaluation/registration/labels.csv \
  --champions data/models/benchmark/champions.json \
  --folds data/external/review_evaluation/registration_v2_accuracy/folds \
  --model data/models/review_registration_v2 \
  --output /tmp/anomaly-signals/results \
  --demo /tmp/anomaly-signals/demo

.venv/bin/python scripts/evaluate_anomaly_signal_baselines.py \
  --gold data/gold/tender_summary.parquet \
  --labels data/external/review_evaluation/registration/labels.csv \
  --rolling /tmp/anomaly-signals/results/rolling-detector-scores.parquet \
  --output /tmp/anomaly-signals/posthoc-baselines.json
```

The second command adds the post-hoc baselines (value alone, bidder count,
both together) that were defined after the plan was frozen.

The list of open tenders with one bidder awarded at the estimate states
recorded facts (no model, no labels) and links each case to its official
notice:

```bash
.venv/bin/python scripts/build_competition_review.py \
  --gold data/gold/tender_summary.parquet \
  --awards data/silver/awards.parquet \
  --raw data/raw/kosovo_ocds.jsonl \
  --labels data/external/review_evaluation/registration/labels.csv \
  --output /tmp/competition-review

.venv/bin/python scripts/check_competition_official_bids.py \
  --cases data/models/competition_review/cases.csv \
  --output /tmp/official-bid-check.json
```

The second command asks the public KRPP service for the bids of the 40 largest
listed tenders and counts the distinct bidders; it needs network access and
takes about fifteen minutes.

The comparison of the winning bid with the lowest bid needs the official bid
records. The first command writes a plan (population and rule) before any bid
of the population is requested, then asks the KRPP Bid endpoint for each
tender, largest estimates first, and keeps the exact responses in a SQLite
store. It is paced: one request at a time by default; two at a time worked,
four overloaded the service. It pauses for five minutes when the service keeps
failing, and can be run again to continue where it stopped. The full run over
4,078 tenders on 27–28 November 2026 took about eighteen and a half hours with
two workers; 605 tenders failed in the first pass and all were answered in the
second. The second command builds the comparison from the store. The third,
an exploratory check outside the plan, counts registered complaints by bid
outcome and gives the odds ratio for listed tenders within strata of the
complaint model's score:

```bash
.venv/bin/python scripts/capture_lowest_bid_bids.py \
  --gold data/gold/tender_summary.parquet \
  --plan data/external/review_evaluation/lowest_bid/plan.json \
  --store /path/outside/the/repository/bids.sqlite3 \
  --workers 2 --interval 2 --timeout 60 --passes 5

.venv/bin/python scripts/build_lowest_bid_review.py \
  --gold data/gold/tender_summary.parquet \
  --awards data/silver/awards.parquet \
  --plan data/external/review_evaluation/lowest_bid/plan.json \
  --store /path/outside/the/repository/bids.sqlite3 \
  --output /tmp/lowest-bid-review

.venv/bin/python scripts/evaluate_lowest_bid_complaints.py \
  --comparison data/models/lowest_bid_review \
  --gold data/gold/tender_summary.parquet \
  --awards data/silver/awards.parquet \
  --model data/models/review_registration_v2 \
  --labels data/external/review_evaluation/registration/labels.csv \
  --output /tmp/lowest-bid-complaints.json
```

The flag-first check asks whether complaints of flagged tenders succeed more
often. The first command freezes the plan and the sample before any outcome is
read; the next two collect the Review Panel's decision categories from the OSHP
register and the decision PDFs the service still holds (one request at a time,
with curl, because Python's TLS stack here stalls on that service); the reading
steps classify each ruling and mark whether it changed the procedure; the last
builds the comparison:

```bash
.venv/bin/python scripts/plan_flag_outcomes.py --gold data/gold/tender_summary.parquet \
  --overview data/models/anomaly_overview/tenders.csv \
  --labels data/external/review_evaluation/registration/labels.csv \
  --bid-cases data/models/lowest_bid_review/cases.csv --output /tmp/flag-outcomes-plan
.venv/bin/python scripts/capture_oshp_decision_types.py --store /path/outside/oshp-categories.sqlite3 \
  --output /tmp/flag-outcomes-plan/decision_categories.csv
.venv/bin/python scripts/capture_oshp_decisions.py --sample /tmp/flag-outcomes-plan/sample.csv \
  --store /path/outside/oshp.sqlite3 --decided-from 2025-06-01
.venv/bin/python scripts/read_oshp_decisions.py --sample /tmp/flag-outcomes-plan/sample.csv \
  --store /path/outside/oshp.sqlite3 --texts /path/outside/decision-texts \
  --output /tmp/flag-outcomes-plan/decision_readings.csv
.venv/bin/python scripts/read_oshp_remedies.py \
  --readings /tmp/flag-outcomes-plan/decision_readings.csv \
  --texts /path/outside/decision-texts --output /tmp/flag-outcomes-plan/decision_remedies.csv
.venv/bin/python scripts/build_flag_outcomes.py --plan-dir /tmp/flag-outcomes-plan \
  --links data/external/review_evaluation/registration/linked-cases.csv \
  --labels data/external/review_evaluation/registration/labels.csv \
  --overview data/models/anomaly_overview/tenders.csv \
  --gold data/gold/tender_summary.parquet --output /tmp/flag-outcomes
```

The blind readings of unclear and audited decisions (`decision_adjudication.csv`)
were made by assistants and are kept with the plan; the build applies them.

The table behind the dashboard's **Anomalitë** page gathers nine red flags and
two statistical signals (nothing is fitted or re-scored) with the facts each
one rests on and the official notice of each tender. Each red flag checks a
recorded fact against a rule that the Kosovo procurement law, the KRPP
regulation or an international body publishes; `procurement_review.red_flags`
holds the rules and the sources, and the manifest repeats them. The bid
comparison is optional; without it the two bid flags (much more expensive bid
won, identical prices) are left out:

```bash
.venv/bin/python scripts/build_anomaly_overview.py \
  --gold data/gold/tender_summary.parquet \
  --awards data/silver/awards.parquet \
  --raw data/raw/kosovo_ocds.jsonl \
  --competition data/models/competition_review \
  --model data/models/review_registration_v2 \
  --operating-points data/models/review_registration_v2_operating_points.json \
  --champions data/models/benchmark/champions.json \
  --bid-comparison data/models/lowest_bid_review \
  --labels data/external/review_evaluation/registration/labels.csv \
  --output /tmp/anomaly-overview
```

The `--labels` option adds the number of registered complaints to each tender;
the published overview was built with it.

A system that builds on the project can start from `tenders.csv` in that
folder: one row per tender with at least one signal, a boolean column per
signal, the number of signals, the recorded facts and the notice link.

The cut-offs offered in the dashboard are measured by plain accuracy, with a
flagged tender without a complaint and a missed complaint both counted as
errors. The two accuracy cut-offs are set on the 2024 fold and applied
unchanged; they were added after the 2025 confirmation had been read, so 2025
is a re-used year for them. No model is fitted:

```bash
.venv/bin/python scripts/evaluate_registration_operating_points.py \
  --labels data/external/review_evaluation/registration/labels.csv \
  --folds data/external/review_evaluation/registration_v2_accuracy/folds \
  --selection data/external/review_evaluation/registration_v2/selected-freeze.json \
  --model data/models/review_registration_v2 \
  --gold data/gold/tender_summary.parquet \
  --awards data/silver/awards.parquet \
  --output /tmp/registration-v2-accuracy.json \
  --report /tmp/registration-v2-operating-points.json
```

Per-tender explanations of the promoted model (TreeSHAP contributions of the
frozen fits, bound to the published scores) are rebuilt with:

```bash
.venv/bin/python scripts/explain_registration_history.py \
  --gold data/gold/tender_summary.parquet \
  --raw data/raw/kosovo_ocds.jsonl \
  --labels data/external/review_evaluation/registration/labels.csv \
  --cases data/external/review_evaluation/registration/linked-cases.csv \
  --model-dir data/models/review_registration_v2 \
  --output /tmp/registration-v2-explanations
```

## Reproduce the earlier corrective-order evaluation

The fixed experimental model is trained by `train_review_ranker.py`; its inputs,
method and limitations are documented in
[the ranking study](../docs/review-ranking-experiment.md#ritrajnimi-me-rezultate-të-dokumentuara-dhe-provë-të-re).
It requires the optional `review-ranking` dependency extra. It does not replace
the operational rule-based review queue.

The published case judgments and frozen lists are under
`data/external/review_evaluation/`. To recompute the 2025 confirmation result:

```bash
.venv/bin/python scripts/evaluate_review_census.py \
  --cohort data/external/review_evaluation/confirmation2025/cohort.csv \
  --rankings data/external/review_evaluation/confirmation2025/rankings.csv \
  --reviews data/external/review_evaluation/confirmation2025/reviews.csv \
  --freeze data/external/review_evaluation/confirmation2025/freeze.json \
  --output /tmp/review-confirmation-results.json
```

Use `2026` instead of `confirmation2025` for the first study, or `market2025`
for the new four-method comparison.
The market-aware challenger failed that untouched comparison and was not
promoted. The original model and its earlier results remain preserved.
The output path must not exist. Hash checks protect the frozen cohort and rankings. Outcomes
are assistant-assisted readings of official decisions, not human-certified
fraud labels. No order found does not establish absence of misconduct.

## Recreate the EDA notebook template

From the repository root, in an environment with the `notebooks` extra installed:

```bash
.venv/bin/python scripts/build_notebook.py
```

This rewrites `notebooks/01_eda.ipynb` with the maintained, output-cleared template.
Save any research notes or executed outputs you want to retain before running it.
The destination is resolved relative to the repository, regardless of the shell's
working directory. It does not generate `02_data_quality.ipynb` or run the pipeline.

See [the notebook guide](../notebooks/README.md) for opening and executing the
notebooks, and [CONTRIBUTING.md](../CONTRIBUTING.md) for environment setup.
