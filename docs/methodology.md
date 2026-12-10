# Methodology

This document explains *why* the pipeline does what it does. The
**architecture** doc covers *how*; the **findings** doc reports
*what we learned*.

This document describes the original exploratory models and their rule-based
proxy target. The current evaluation target is **a formally registered OSHP
complaint, regardless of its outcome**. This measures retrieval of documented
review cases, not fraud detection. A census of the register through
11 November 2026 supplies the labels. The **current ranker (v2,
`history_d8_s5`)** adds the histories of the bidding operators, their earlier
complaints and earlier similar tenders; it was selected on rolling yearly
folds 2022–2024 under a protocol frozen before training and confirmed once on
2025. The **earlier ranker (v1)**, chosen among 20 configurations on 2024
development data, is preserved unchanged as the baseline. Both, the smaller
2026 audit and the earlier study of corrective orders are documented in the
[ranking study](review-ranking-experiment.md). The
[review foundation](procurement-review-foundation.md) describes the current
context-aware policy, daily source capture and evidence-backed bid comparisons.
These layers must not be interpreted as a single calibrated fraud classifier.

## Purpose and contributions

The project asks how far openly published Kosovo procurement records
(OCDS Publication 115) can support a **transparent, reproducible review
queue**, and what such a queue can and cannot show without independently
verified outcomes.

### Research questions

1. **RQ1 – Data.** Can the published OCDS records be turned into a
   reproducible, quality-checked analytical base, and which published fields
   are reliable enough to compare tenders (§1–§2)?
2. **RQ2 – Unlabelled ranking.** What do transparent rules and unsupervised
   anomaly detectors rank as unusual when no outcome labels exist, and what do
   those rankings actually measure (§3–§4)?
3. **RQ3 – External target.** How well can a supervised model retrieve tenders
   with a registered OSHP complaint, measured by the share of tenders that
   must be reviewed to reach 80–95% of them, under temporal validation
   ([ranking study](review-ranking-experiment.md))?
4. **RQ4 – Explanation.** Can every score shown to a reviewer be traced to
   named inputs: by hand for the rules, by an exact decomposition for the
   combined anomaly score, and by feature contributions for the complaint
   ranker ([explainability](explainability.md))?

### What "anomaly" means here

The title speaks of anomalies. In this project the word is used operationally
and never means a proven irregularity. Three layers produce a ranking, and
each is validated differently:

| Layer | A high value means | Validation | Role |
|---|---|---|---|
| Rule layer | A documented red-flag condition holds (for example one bidder in an open procedure) | None against outcomes; recomputable by hand | Auditable baseline |
| Unsupervised detectors and combined score | The record is statistically unusual in this snapshot, largely by size, lots and missing fields | None against outcomes; stability and sensitivity only | Exploratory, data-quality triage |
| Legacy supervised model | The record resembles rule-flagged records | Circular: its labels are derived from its own inputs | Kept only as a rule approximation for SHAP illustration |
| Complaint ranker v1 and v2 | The tender resembles earlier tenders that received a registered complaint | External: OSHP register, temporal folds, one confirmation on 2025 | Current review queue |

A complaint is not a finding of wrongdoing, and a tender without a complaint
is not shown to be regular.

### Contributions

1. **A reproducible data pipeline** (bronze → silver → gold) with typed
   contracts, data-quality suites and hash-bound releases, so every
   published number can be traced to its inputs and code.
2. **Procedure-aware competition statistics.** The coarse OCDS method `open`
   mixes 39,650 standard-open records with 18,383 price quotations; separating
   them by the official procedure code (Regulation 001/2022, Art. 12.13) and
   keeping unpublished bidder data missing (never zero) changes the
   single-bidder picture materially (§2 of the findings).
3. **A transparent rule layer** whose score can be recomputed by hand, used as
   the auditable review baseline.
4. **An exploratory unsupervised ranking with an exact score decomposition**,
   reported together with an honest assessment of what it measures (§4): on
   this snapshot it mostly ranks large, multi-lot and incompletely published
   records as unusual and is not validated against outcomes.
5. **An external registration benchmark** with preserved case identities,
   source hashes, unknown matches, temporal model comparisons, and frozen
   predictions. On the 2025 cohort (9,049 tenders, 723 with a complaint) the
   earlier ranker v1 retrieves 680 while flagging 4,023 tenders. The current
   ranker v2 retrieves 688 with the same 4,023 flags, or the same 680 with
   3,639 flags; its own 95% development cutoff flags 4,130 tenders and
   retrieves 689. Judged by plain accuracy, where a flagged tender without a
   complaint and a missed complaint are both errors, flagging nothing is
   already 92.0% correct on this cohort; the cutoff with the fewest errors on
   the 2024 fold reaches 92.4% (162 flags, 99 with a complaint, 63 without,
   624 complaints missed) and is the default cutoff of the complaint view,
   while the 95% cutoff is 61.6% correct. In the much smaller 2026 cohort
   (20 complaints) v2 retrieves
   18 with 156 flags and v1 15 with 143. Limits that apply to every one of
   these figures: the evaluation is retrospective on a compiled archive; 2025
   had been inspected in the v1 round before it confirmed v2; a fresh cohort
   could not be obtained; bidder histories exist only after bid opening,
   while about one complaint in eight is filed earlier; reaching 95% still
   means reviewing 42–46% of tenders. None of the results establishes
   population-wide suspiciousness or wrongdoing.
6. **Explanations for every published score.** Rule points are recomputable
   by hand, the combined anomaly score has an exact decomposition, and the
   complaint ranker v2 publishes per-tender TreeSHAP contributions grouped
   into nine named feature groups ([explainability](explainability.md)).
7. **A ready-to-use manual audit protocol and frozen sample** for independent
   assessment beyond the recorded complaints. No independent reviewer has
   completed that assessment; unrecorded cases cannot be certified clean.

## 1. Source data

The raw data is published in **OCDS 1.1** (Open Contracting Data
Standard) by Kosovo's Public Procurement Regulatory Commission. The
**Open Contracting Partnership** mirrors and re-publishes the feed at
`data.open-contracting.org/en/publication/115`. We download the
all-time JSONL bundle once and treat it as bronze. The submitted analysis
is a **static snapshot of Publication 115**: 75,710 records, with data in
118 of the 121 calendar months from 2016-03 through 2026-03. It is the
coverage of this publication, not a claim to contain every procurement
procedure conducted in Kosovo.

Each line in the JSONL is a *compiled OCDS release*: a single object
describing one contracting process from the tender publication through
to (zero or more) award decisions. An initial raw-source audit observed
60 distinct JSON paths; canonical run evidence is the current
`data/dq/*.dq.{json,md}` suite output.

An OCDS `award` object is treated here as a **recorded award decision**.
The extract contains no evidence that a corresponding contract was signed,
executed or paid, so `awarded_value_eur` is described as recorded award value,
not contracted expenditure or actual spending.

### Additional sources

* **OSHP complaint register** (review body): 9,533 registered complaints
  through 11 November 2026, linked to tenders by procurement number. It is the
  only independent outcome source and supplies the labels of the complaint
  ranker ([ranking study](review-ranking-experiment.md)).
* **Kosovo Agency of Statistics (ASK), 2024 census, first final results**
  (December 2024): usually resident population of the 38 municipalities,
  stored in `data/external/municipalities/` with the source URL, the hash of
  the publication and sum checks against the printed totals (1,585,566
  enumerated; 1,602,515 including ASK's estimate for the four northern
  municipalities, where the census was largely boycotted). It is used only as
  context on the municipality page (tenders and estimated value per
  resident). The population is a 2024 figure, while tenders span 2016–2026.
* **geoBoundaries** (gbOpen, Kosovo ADM2; Runfola et al., 2020), derived
  from OpenStreetMap: simplified outlines of the 38 municipalities, stored
  unmodified under their own licence and used only to draw the map. No area
  or distance is computed from them.

### Municipalities

All 38 municipalities appear as buyers, each under exactly one buyer
identifier; together they account for 29,526 of the 75,710 records (39.0%).
A tender is attributed to a municipality only when the municipal
administration itself is the buyer. Hospitals, universities, public
enterprises and other bodies located in a municipality are separate
contracting authorities. The mapping is a fixed list of names in
`src/procurement_review/municipalities.py`, not text similarity. Shares on
the municipality page carry 95% Wilson intervals because small municipalities
have few tenders; the page is descriptive and is not a ranking of legality.

### Sources considered and not used

The thesis proposal also named three context sources. They were examined on
14 November 2026:

* **Prokurimi i Hapur** (`prokurimihapur.org`): online, but its front page
  reports the last data update as April 2023; no bulk download or documented
  API was found, and its contracts derive from the same KRPP e-procurement
  data used here. It would add no independent information and was not used.
* **GAP Institute**: no machine-readable planned-versus-spent budget per
  municipality was found. The verified material is a PDF with planned 2025
  budgets for 15 of the 38 municipalities and a budget-transparency index
  (a score for published budget documents, not spending). Comparing
  procurement with budget execution would need the Treasury's annual
  financial reports as the primary source; that was not done.
* **ASK socio-economic series**: beyond population, the census tables give
  age structure, education and households per municipality. Only population
  is used, because the other series have no defined relation to a tender.

## 2. Bronze → silver design choices

### One row per tender, one row per award

OCDS releases are heavily nested (`parties[]`, `tender.lots[]`,
`tender.tenderers[]`, `award[].suppliers[]`). For analytical use we
flatten into two relational tables:

* `silver.tenders` — one row per OCID (= per contracting process).
* `silver.awards` — one row per *(award, supplier)* combination, joined
  back to tenders via OCID.

One-to-many is the right relationship because:

* A single tender may contain recorded award decisions for multiple suppliers
  (the current post-dedup silver table has up to 53 award-supplier rows per
  OCID).
* Some tenders have zero recorded awards (28.5 %); the extract alone does not
  distinguish cancellation, an incomplete process, or an unpublished award.

Awards expose a free-text `lotTitle`, not a shared lot identifier. Silver
therefore records whether that title has one exact tender-lot match, several
exact matches, no exact match, or is missing. It never silently joins translated
or corrected titles. Award totals, value ratios, and winner shares remain
tender-level measures; they do not establish lot-level price comparability.

### Date semantics

The OCDS spec says `tender.tenderPeriod.startDate` is when bidding
opens and `endDate` is the submission deadline. In this publication,
`end_before_start` is strongly associated with the coarse method field:
0.02 % for **`open`**, versus 99.97 % and 99.09 % for **`minimum`** and
**`limited`**. The extract does not establish why those date orderings differ,
so no contract-performance or process-delay explanation is inferred.

We don't try to "fix" the source. Instead we expose:

* `start_date`, `end_date` — exactly as published.
* `duration_reported_days` — publisher's reported number.
* `duration_computed_days` — `(end_date - start_date)` in days, signed.
* `end_before_start` — boolean flag.

The final component of the published procurement identifier is retained as
`procedure_code`. The PPRC [official secondary-legislation
register](https://e-prokurimi.rks-gov.net/HOME/ClanakItemNew.aspx?id=233) lists
[Regulation 001/2022](https://e-prokurimi.rks-gov.net/HOME/Documents/Legislation/SecondaryLegislation/eng/A01%20Regulation%20No.001_2022%20on%20Public%20Procurement.pdf)
and [amending Regulation
002/2024](https://e-prokurimi.rks-gov.net/HOME/Documents/Legislation/Rregulloret/shq/FINAL%20DRAFT%20RRPP%2006.11.2024.pdf)
as official acts. Article 12.13 of Regulation 001/2022 maps codes 1–8,
including code 3 **design contest**, code 6 **price quotation**, and code 8
**mini-competition**. A separate [PPRC-hosted consolidated
text](https://e-prokurimi.rks-gov.net/HOME/Documents/Legislation/Rregulloret/shq/versioni%20i%20konsoliduar%20i%20Rregullores%20Nr.%20001%202022%20i%20plot%C3%ABsuar%20dhe%20ndryshuar%20me%20Rregulloren%20Nr.%20002%202024.pdf)
renumbers this mapping as Article 12.3, but its cover expressly labels it a
non-official convenience text; it is used only as a reading aid, not as legal
authority. The official [predecessor 2016 Rules and
Operational Guidelines
annex](https://e-prokurimi.rks-gov.net/HOME/Documents/Legislation/Aktet%20dyt%C3%ABsore%20te%20shfuqizuara/eng/A01%20Rules%20and%20Operational%20Guidelines%20for%20Public%20Procurement.pdf)
independently maps codes 1–7 for the historical period; source detail labels
for code 8 are also consistently mini-tender/mini-competition. The code is used
as publication semantics, not as a retroactive legal determination, and takes
precedence over the coarser OCDS method/detail text.

Articles 51.3 and 51.5 of official Regulation 001/2022 respectively limit
price quotation to the stated low-value and subject-matter circumstances and
give a five-day minimum. The official [consolidated Public Procurement Law, Article
19](https://e-prokurimi.rks-gov.net/Home/Documents/Legislation/Ligjet/eng/PPL%20consolidated.pdf)
defines low value as at least EUR 1,000 and below EUR 10,000. Code-6 records at
or above EUR 10,000 are therefore surfaced as a zero-weight data-quality review
diagnostic; the generated findings report supplies the live count. This is
never an automated finding of illegality.

The short-period diagnostic applies only to source-identified standard-open
records and remains zero-weight because urgency, corrigenda, historical legal
versions, and all exceptions are not encoded. A hit is not a finding of a
breached deadline.

### Currency, encoding

100 % of tender-value and award-value rows with a published currency are in
EUR. We don't store the currency column
beyond the silver layer to save space.

Most text fields are Albanian. The `tender.procurementMethodDetails`
field, oddly, is in Serbian/Bosnian (`otvoreni postupak`,
`postupak bagatelne nabave`). We expose it as-is rather than
translating.

### Pydantic validation

Both silver tables are validated against
`src/thesis/domain/contracts.py:TenderRecord` and `AwardRecord`. Every row is
validated before publication, undeclared fields are forbidden, and a Pydantic
or Pandera contract error always blocks canonical publication. The
`fail_fast_on_dq` setting controls warning policy; it cannot downgrade a schema
or row-contract error.

## 3. Silver → gold feature engineering

`src/thesis/domain/features.py:build_tender_features` produces the immutable
`tender_features` table. The gold stage adds transparent rule flags and writes
that artifact; the benchmark reads it, and the ML stage is the sole writer of
the scored `tender_summary` table. Highlights:

| Feature                         | What it captures                                    |
|---------------------------------|-----------------------------------------------------|
| `log_estimated_eur`             | Tender size, log-scaled (values span 7 orders)      |
| `awarded_value_ratio`           | `total_awarded_eur / estimated_value_eur`           |
| `winner_top_share`              | Within-tender supplier concentration (0..1)         |
| `value_rank_within_entity`      | Percentile of value among the same entity's tenders |
| `value_rank_within_method`      | Percentile within method (controls for size)        |
| `entity_tender_count`           | How many tenders this entity issues overall         |
| `is_single_bidder`              | Descriptive low-competition indicator               |
| `bidder_data_missing`           | Tenderer list/roles were not published               |
| `is_zero_bidder`                | An explicitly observed count of zero                 |
| `lot_value_mismatch`            | Sum-of-lots ≠ total — a soft data-quality flag      |
| `end_before_start`              | Schema quirk surfaced for downstream filtering      |
| `days_to_first_award`           | Recorded date ordering; negative requires source review |

The authoritative list is `ML_FEATURES` in that module; the current
registry contains **20** numeric features. Documentation and UI counts
should be derived from that constant rather than copied by hand.

### Supplier identity used in aggregation

Known business-ID sentinels are normalised to null while the raw source value
is retained. Reports then expose three different identity assumptions:

1. business ID → normalised name → source party ID/UID (the established,
   name-first supplier-summary view);
2. business ID → source party ID/UID → normalised name (a source-identity
   sensitivity used for tender winner concentration); and
3. business-ID-only.

The source party ID/UID is stable identity inside this publication, not an
externally verified legal-business identifier. Name-first keys can merge firms;
party-first keys can split one legal firm. Entity/category HHI therefore reports
both views, the business-ID-only view, value coverage, and two transparent
unknown-allocation scenarios. Those scenarios are sensitivities, not formal
bounds on the unknown truth, and no HHI is interpreted as a national or
relevant-market measure.

`tender.tenderers[]` is counted when the array is published; tenderer party
roles are a fallback. If neither is published, `num_bidders` remains null and
`bidder_data_observed=false`. Competition rates use only observed records.
Missing publication is never silently recoded as zero bidders.

## 4. Anomaly scoring

We use a **layered ensemble** because each component has distinct strengths
and weaknesses:

### Rule layer — transparent and snapshot-reproducible

The boolean rules are encoded in `src/thesis/anomaly/rules.py:RULES`.
The current registry contains **15** entries; this count is derived from
the registry in the UI. Each rule has:

* a **code** (e.g. `SINGLE_BIDDER`)
* a **description** in plain English
* a **weight** (0 – 1.0) expressing the author's heuristic review
  priority; it is not a calibrated probability

The composite `rule_score` is `clip(sum(weights × triggered) / 2.0, 0, 1)`.

* contextual `SINGLE_BIDDER` contributes `0.25 / 2 = 0.125`
* `SINGLE_BIDDER_OPEN` is mutually exclusive with the generic variant and
  contributes `0.75 / 2 = 0.375`, below the 0.5 review threshold
* zero-weight data-quality/operational indicators remain visible but do not
  contribute to the composite or weak-label target
* the review thresholds are heuristic operating choices, not calibrated
  risk bands
* `score = 1.0` is the saturating ceiling

Rule descriptions and weights are exposed in the Streamlit
**Si funksionon analiza** page and in `rule_descriptions()`.

**What the composite reduces to on this snapshot.** Only four rules carry
weight, and the score moves in steps of 0.125. All 235 records with
`rule_score >= 0.5` are single-bidder records:

| Triggered weighted rules | Records |
|---|---:|
| `SINGLE_BIDDER_OPEN` + `WINNER_TAKES_ALL_LARGE` | 134 |
| `SINGLE_BIDDER_OPEN` + `HIGH_VALUE_SINGLE` | 65 |
| `SINGLE_BIDDER` + `HIGH_VALUE_SINGLE` | 24 |
| `SINGLE_BIDDER_OPEN` + `HIGH_VALUE_SINGLE` + `WINNER_TAKES_ALL_LARGE` | 9 |
| `SINGLE_BIDDER` + `HIGH_VALUE_SINGLE` + `WINNER_TAKES_ALL_LARGE` | 3 |

In effect, the review queue is *single bidder AND (top-1% value within its
category OR a multi-lot standard-open tender of at least €100,000 whose value
goes to one supplier)*. The weights are an ordinal encoding of that
prioritisation. Single bidding is the literature-backed core (Fazekas & Kocsis,
2020); the value and lot conditions are the author's prioritisation by
financial exposure and have no specific literature reference.

**Known limitation — `WINNER_TAKES_ALL_LARGE` overlaps single bidding.** When a
tender has one bidder, one supplier necessarily receives all of the awarded
value, so this rule restates the single-bidder fact for 156 of its 426 hits.
The 134 records in the first row above reach the 0.5 threshold only through
that overlap. Restricting the rule to tenders with at least two bidders would
reduce the `rule_score >= 0.5` queue from 235 to 101 records (and `>= 0.7`
from 77 to 74). The published release keeps the original definition because
changing a rule requires a new, fully revalidated publication; the dashboard
explanation shows which rules fired, so the overlap is visible per tender.

### ML layer — exploratory, unsupervised, **unvalidated**

A benchmark evaluates **23 unsupervised configurations across 8 families**
and **12 supervised configurations across 4 families**, then elects four
champion unsupervised families fitted on the 20-feature matrix. The exact
elected bundle is recorded in `data/models/benchmark/champions.json`. Each
produces a snapshot-relative `[0, 1]` score and an exploratory ranking
of records that are statistically unusual in the current feature matrix.
The elected families are One-Class SVM (Schölkopf et al., 2001), Isolation
Forest (Liu, Ting & Zhou, 2008), HBOS (Goldstein & Dengel, 2012) and
k-nearest-neighbour distance (Ramaswamy, Rastogi & Shim, 2000); the benchmark
also compares LOF (Breunig et al., 2000), Elliptic Envelope (Rousseeuw & Van
Driessen, 1999), a Gaussian mixture and PCA reconstruction error. Averaging
rank-normalised detector scores follows common outlier-ensemble practice
(Zimek, Campello & Sander, 2013; Aggarwal & Sathe, 2017).

Checkpoint reuse is bound to the exact data fingerprint, declared thresholds,
grids/seeds and SHA-256 manifest of the source files that can affect fitting,
evaluation, or election. Full WIP and quick checkpoints are separate. A full
sweep mutates only `results.wip.jsonl`, keeping the prior release valid; after
completeness and semantic checks it atomically snapshots `results.jsonl`. The
full benchmark release hash-binds that snapshot, the leaderboard, champions and a
semantic DQ proof; the ML reader recomputes the complete deterministic election
from those released rows before accepting a champion. This proves generation
consistency and reproducibility of the election, not correctness of its proxy
objective.

**Honest status:** this layer is *exploratory*. Its added value over a
rule-only baseline is **not validated** against external ground truth,
and the benchmark's selection objective rewards agreement with the rules
and reproducibility, not detection. Treat it as a secondary ranking, not
a detector.

The declared 0.45/0.35/0.20 election is accompanied by alternate balanced,
stability-emphasis and proxy-emphasis weights plus a `precision@K`-only rank
comparison. The deployed models are also refit on a lower-derived fact subset
and a pre-outcome-field subset; only Spearman and top-5% membership overlap are
reported. These are **sensitivity analyses**, not validation or hyperparameter
selection against external outcomes. The pre-outcome-field subset still uses a
static full-period snapshot, so it cannot establish temporal generalisation.

The election is reproducible but **not robust to its objective**. Ranking
detectors by `precision@K` alone elects {GMM, Isolation Forest, LOF, Elliptic
Envelope}, a family Jaccard of only 0.14 against the declared set; the
stability- and proxy-emphasis weightings each swap one family. The detectors'
precision at 500 against the 77 records with `rule_score >= 0.7` is 0.000–0.006
(`leaderboard.md`), close to the 0.001 expected by chance, even though their
ROC-AUC against the same labels is 0.69–0.92. The election is therefore
reported as a documented engineering choice, not an optimum.

**What the detectors pick up.** The mean of the four detector ranks is
essentially unrelated to the rule score (Spearman −0.12) but correlates with
the number of missing model features (Spearman 0.42). Records with at least
one missing value among the 20 model features are 29.2% of the snapshot but
44.5% of the records with `ensemble_score >= 0.5`; median imputation with missing-value indicators makes
incompleteness itself unusual. On this snapshot the unsupervised layer is
therefore partly a **publication-completeness and size/lot-structure ranking**.
That is useful for data-quality triage, but it is not evidence of integrity
risk.

### Ensemble — how it relates to the rules

`ensemble_score` is the mean of the four champion detector-rank percentiles,
`rule_score`, and `context_score` (detector scores are rank-transformed within
the current snapshot to be scale-comparable). `high_confidence` is historical
column naming: it means
that at least **3 of the 4** champion detectors place a record in their
current-batch **top 5%**. It is rank agreement, not calibrated confidence
and not evidence of fewer false positives.
The validation report also recomputes this vote at q=0.90, 0.95 and 0.99 and
reports membership Jaccard against the declared threshold. That comparison
measures operating-definition sensitivity only.

The two layers produce **nested sets of very different size**, not
opposing judgements (see the confusion table in `findings.md §5` and
`validation_report.json:rule_only_baseline_and_confusion`):

* All 235 rule-flagged records also have `ensemble_score >= 0.5` (the lowest
  is 0.57); none is demoted. This is largely built in: `rule_score` is one of
  the six equally weighted components, and rule-flagged tenders are large or
  multi-lot, which also raises their other components (mean `context_score`
  0.76 versus 0.55; median detector-rank mean 0.87 versus 0.48).
* The ensemble adds 24,830 further records (99.1% of its set). This is mainly a
  consequence of the threshold: four of the six components are uniform
  percentile ranks, so the snapshot mean of `ensemble_score` is 0.437 and
  **0.5 is its 67th percentile**. `ensemble_score >= 0.5` means "upper third of
  the ranking"; it is descriptive and has no operational meaning as a review
  cut-off.
* At equal queue size, the top 235 ensemble records share 114 records with the
  rule queue; the top 235 by the four detectors alone share none.

The figures in this subsection were recomputed on 14 November 2026 from
`data/gold/tender_summary.parquet`, `data/gold/tender_features.parquet` and
`validation_report.json` of the release dated 12 November 2026.

The generated findings heading still calls this disagreement; the wording above
is the precise reading of the same numbers. Any review based on the ensemble
should take a top-K sized to reviewer capacity rather than the 0.5 cut. We
therefore treat the **rule layer as the auditable heuristic baseline** and the
ensemble as an exploratory add-on, not a corroboration. The initial-analysis
view of the dashboard's review page defaults to the rule score for the same
reason; the page itself opens on the list of one-bidder open tenders awarded
at the estimate.

### Exact XAI for the published hybrid score

The ML release persists the complete-snapshot percentile rank for every
elected detector and a versioned `ensemble_explanation` contract. For the
current four-family election, every row is reconstructed as:

```text
ensemble_score = (
    rank(OCSVM) + rank(Isolation Forest) + rank(HBOS) + rank(KNN)
    + rule_score + context_score
) / 6
```

The family list and denominator are read from the released ML metadata rather
than hard-coded by the dashboard. Ties use pandas' `average` percentile-rank
method over the **complete released snapshot**. The dashboard shows each
component's value, equal weight and direct contribution. It also records a
complete-snapshot mean baseline for every component, giving the exact identity
`baseline_score + sum(effect_vs_baseline) == ensemble_score`. Release DQ and
model-artifact validation reject any rank, family, agreement-count or score
that does not reconstruct.

This is intrinsic, component-level XAI for the score that actually produced
the ordering. It explains **which system layers raised or lowered the score**;
it does not explain causation, prove that the underlying event is improper, or
turn the score into a probability. The rule component is further explained by
the exact triggered weights and clipping arithmetic. The context component is
further explained by the signed z-score(s) attaining `max(abs(z))` in
`tanh(max(abs(z))/2)`. A separate table shows input percentiles and missingness
frequency only as descriptive feature context, not as measured detector
contributions.

### SHAP / supervised rule surrogate — separate proxy-faithfulness explanation

We train a **HistGradientBoostingClassifier** against the binary label
`(rule_score >= 0.4)`. Because no score lies between 0.375 and 0.5, this label
selects exactly the same 235 records (0.31%) as the 0.5 review threshold.
The target is a deterministic proxy built mostly from
the same or heavily overlapping raw features in `X` (although procedure
subtype itself is not supplied to the model). This overlap explains the
near-perfect **ROC-AUC**; the result is proxy-faithfulness, not detection
performance. It says *nothing* about anomaly or fraud.

Its only legitimate use is as an **explanation recovery check**: the rule
function is known, so TreeSHAP attributions (Lundberg & Lee, 2017; Lundberg
et al., 2020) of a model that imitates it show
whether SHAP recovers the expected raw-feature drivers. (Tree models are
piecewise constant; TreeSHAP does not require differentiability.) The
supervised calibration figure uses only two populated bins and should not be
read as evidence of calibration. The waterfall chart shows
contributions to the classifier's raw **log-odds** output; it does **not**
identify which rules fired and does **not** explain `ensemble_score`. Exact
triggered-rule contributions and exact ensemble-component contributions are
displayed separately. Every rule-label metric
in this project (CV AUC, OOT AUC, proxy-AUC, precision@K-vs-rules) is a
**faithfulness-to-rules** measure and must never be presented as
detection performance.

The ≤2023/≥2024 split is therefore a **temporal rule-faithfulness
check**, not a real-use simulation or evidence of temporal generalisation:
the rule-derived target and model inputs overlap heavily, even though the
exact procedure-subtype field is not in the numeric model matrix.

### Anomaly signals judged against registered complaints

The unsupervised layer was later tested against the one external outcome the
project has, a registered OSHP complaint (regardless of outcome). Decision
rules were frozen in a plan before the detectors were refitted, but after the
complaint labels of every year had been read in earlier rounds, so the study is
exploratory with frozen decisions, not a confirmation, and 2025 is not a new
test ([plan](../data/external/review_evaluation/anomaly_signals/plan.json),
[results](../data/external/review_evaluation/anomaly_signals/results/results.json),
[post-hoc baselines](../data/external/review_evaluation/anomaly_signals/posthoc-baselines.json)).

* **No look-ahead in the fit.** For each year Y every detector family is
  refitted, without labels, on the tenders of years before Y only and scores
  year Y, with the published champion settings. An independent refit of 2024
  reproduced the stored scores exactly. The peer statistics of the gold stage
  (value ranks, tender counts per buyer, z-scores) are computed over the whole
  snapshot from estimated values and counts, never from outcomes; recomputing
  them from earlier years changes the 2024 result by 0.0005 AP.
* **Only notice- and bid-opening inputs.** Seven of the 20 published detector
  inputs exist only after the award (number and value of awards, days to the
  first award, winner share, award status, supplier count) and the uncapped
  open period includes later extensions. A complaint delays the award: in
  2020–2024 the median time to the first award is 135 days with a complaint
  and 22 without, and `days_to_first_award` alone ranks 2025 complaints with
  ROC AUC 0.93 (tenders with a recorded award). A detector that sees these
  fields finds the complaint's footprint, not a warning. The test uses 12
  notice- and bid-opening fields, with the open period capped at 45 days.

Average precision (AP, chance level = the complaint rate, 5–7% in 2022–2024)
and the share of complaint tenders among the top 5% of 2025 (9,049 tenders,
8.0% with a complaint):

| Signal | AP 2022–2024 | Top 5% of 2025 with a complaint |
|---|---:|---:|
| Best single detector of the previous year (kNN in every year) | 0.086 | 10.6% |
| Mean of the four published detectors | 0.070 | 16.8% |
| Vote of the four published detectors | 0.069 | 15.7% |
| Mean of all eight detectors | 0.063 | 13.0% |
| Published formula (4 detectors, rules, context) | 0.073 | 17.9% |
| Complaint likelihood from anomaly signals (weights from earlier complaints) | **0.166** | **20.8%** |
| Bidder count alone (post hoc) | 0.136 | 20.8% |
| Estimated value alone (post hoc) | 0.252 | 34.7% |
| Value and bidder count, logistic regression (post hoc) | 0.265 | 37.7% |
| Complaint ranker v2 (supervised), reference | 0.379 | 50.3% |
| Published ensemble, after-award fields included (not valid) | 0.168 | 24.7% |

Paired bootstraps resample tenders within year (2,000 draws) and keep fitted
weights fixed, so the intervals below are somewhat narrower than the true
uncertainty.

1. **Statistical unusualness is not what gets contested.** On notice-time
   inputs every detector sits near the chance level, and several point the
   other way: ROC AUC in 2022–2024 is 0.36–0.42 for Isolation Forest and
   One-Class SVM and 0.31–0.34 for the published rule score. These detectors
   rank single-bidder tenders as unusual (Spearman +0.34 and +0.26 with the
   single-bidder flag in 2024), and single-bidder tenders rarely draw a
   complaint. kNN, the only family clearly above 0.5 (0.57–0.65), follows
   tender size (+0.46 with log value). The published ensemble looks better
   mainly because of its after-award fields: the same formula with those
   fields but detectors fitted on earlier years reaches 0.140; the rest of the
   gap to 0.168 comes from published detectors fitted on the tenders they
   score.
2. **Whether the ensemble beats one detector depends on the metric.** On AP
   the mean of the four published detectors is 0.016 below the single
   detector chosen on the previous year (95% interval −0.020 to −0.013; per
   year −0.012, −0.019, −0.018 and −0.006 in 2025), and voting instead of
   averaging changes nothing (−0.001). In the top 5% the mean is ahead of kNN
   by 1.0 percentage point (0.3 to 1.8), and its AP (0.070) is above the
   average of its four members (0.068). The ensemble therefore beats the
   typical detector but not the best one. This is the usual case for outlier
   ensembles: without labels nobody knows which detector is best, and an
   ensemble limits the damage of a poor choice (Zimek et al., 2013; Aggarwal &
   Sathe, 2017). Here the four members also disagree in direction (two lean
   towards single-bidder tenders, kNN towards large ones), so an equal vote
   partly cancels. Once an outcome exists the choice can be tested, and the
   test favours learned weights over equal votes.
3. **Weights learned from earlier complaints help the anomaly signals, but
   not past a plain baseline.** A logistic regression over the eight detector
   ranks, the notice-time context score and the eight notice-time rule flags,
   trained each year on 2020 to Y−1 only, lifts AP by 0.093 over the published
   formula (0.082 to 0.103). Ranking by estimated value alone, the baseline of
   the earlier complaint study, does better still (0.086 AP above the weighted
   score, 0.070 to 0.103), also among tenders with at least two bidders (0.310
   against 0.172). Complaints concentrate on large, contested tenders, and the
   supervised complaint ranker remains far ahead (0.213 AP above the weighted
   score).

The complaint marker has a blind spot. Single-bidder tenders draw a complaint
0.3% (single bidder outside standard open procedures) and 2.9% (in standard
open procedures) of the time against 6.4% overall, because complaints come from
losing bidders. Weights learned from complaints therefore make these red flags
negative, and the top 5% of the weighted score holds 2–3% single-bidder
tenders against 40–45% of all tenders. This shows what complaints can see,
not that single bidding is harmless; the published rule weights were not
changed.

In this project anomaly detection is therefore the source of explainable
reasons to look at a tender (which detectors place it in the top 10% of its
year, which peer comparisons and rules hold), not the best way to predict a
complaint; that is the supervised ranker's role. The dashboard shows the
weighted score as a separate view called complaint likelihood from anomaly
signals, lists the top 5% of each year from 2020, names only anomalies the
tender has as reasons, and states the single-bidder caveat beside every
explanation. Its weights are in-sample for 2020–2024. The published release,
its ensemble, the rule weights and the default list are unchanged.

### Open tenders without competition priced at the estimate

The complaint marker cannot see a tender in which nobody lost. A separate list
therefore states recorded facts, with no model and no labels: a standard open
procedure, exactly one recorded bidder, and a contract awarded within 2% of
the published estimate, where the review policy calls the recorded price
comparable with the estimate
([cases](../data/models/competition_review/cases.csv),
[figures](../data/models/competition_review/manifest.json)).

Why this combination of facts deserves a reader's attention is visible in the
archive. In open procedures for works, where the contract price is a full price
and not a unit price, the price falls with every added bidder:

| Bidders | Tenders (works) | Median price, % of estimate | Awarded within 2% of the estimate |
|---|---:|---:|---:|
| 1 | 1,159 | 99.3% | 69.5% |
| 2 | 1,311 | 95.3% | 35.2% |
| 3 | 1,233 | 90.9% | 19.1% |
| 4–5 | 1,947 | 84.6% | 9.0% |
| 6 or more | 2,921 | 75.7% | 1.9% |

The same gradient holds over all categories (99.1% with one bidder, 75.9% with
six or more; 19,209 priced open awards). The gap between one bidder and three
or more is not carried by large tenders, one period or a few buyers: it is
18.5, 17.7, 14.6 and 11.8 points in works below EUR 100,000, up to 500,000, up
to 1 million and above; 18.9, 19.1 and 11.9 points in 2016–2019, 2020–2022 and
2023–2026; and positive inside each of the 46 buyers with enough works tenders
(median 14.6 points).

The gradient is descriptive and partly mechanical. The lowest of several bids
falls as bids are added even when bidders act independently, the published
estimate works as an upper limit that a lone bidder can approach, and a low
estimate both deters bidders and leaves no room below it. The table therefore
shows where the price was not compared with other bids; it does not show what
the price should have been, and it is not evidence of overpayment.

The list holds 2,669 tenders with estimates of EUR 413 million in total, 63%
of all one-bidder open awards with a comparable price. 830 have an estimate of
at least EUR 100,000 (EUR 342 million; 364 works tenders, EUR 165 million) and
60 of at least EUR 1 million (EUR 135 million). Every case links to its
official notice, and the list is the view the review page opens on. One bidder appears in 24.0% of the 36,036 open procedures
with a recorded bidder count. For the 40 largest listed tenders (estimates of
EUR 111 million) the official KRPP bid records were requested: all 40 show
bids from exactly one operator, with the bid within 2% of the estimate
([check](../data/external/review_evaluation/competition_review/official-bid-check.json)).
In 305 cases (EUR 60 million; 150 goods, 135
services, 20 works) the award equals the estimate exactly; in supplies and
services priced per unit this can be a way of recording the contract budget,
so those cases carry a flag and works are the headline.

The other lists of the project measure other things and do not surface these
cases. Of the 830 tenders of at least EUR 100,000, the complaint ranker's
default list holds 3; the review priority list holds 1, labels 405 as low
priority and 424 as needing a source check, because it gives a lone bidder no
points; and 100 reach the rule score of 0.5 (the single-bidder rule alone adds
0.375). Among the 731 with register coverage (2020–2026), 31 drew a complaint
(4.2% against 6.6% of all covered tenders).

Limits. **No outcome shows that the listed tenders are more problematic than
others**; the list is a screen for reading tender files, not a validated
finding. It proves no violation: a specialised market can have one qualified
bidder, and a sole distributor can be a lawful reason for a single bid. None
of the seven tenders tied to court cases has this combination (they had three
to eight bidders), so the list covers one kind of risk, not all. The number of
bidders and the estimate come from the compiled archive; buyer shares and
repeated winners are counted over all years. Whether a listed tender had
restrictive requirements can only be judged from its tender file, which the
archive does not contain. The next evidence would be a blind review of the
tender files of a random sample of listed tenders against matched tenders
with three or more bidders.

### Manual-audit status

After the final ML build, `python -m thesis report audit-sample` creates a
deterministic, frozen sample from all four rule×ensemble quadrants. The output
is deliberately **unlabelled**: blank review fields mean “not reviewed,” not a
negative outcome. It provides the queue and provenance needed for a future
document review; it does not validate the ML layer. Until reviewers complete
and independently check those judgements, the ranking remains unvalidated
against tender-level outcomes. See `docs/manual_audit_protocol.md`.

## 5. What this approach can and cannot do

**Can do**

* Compute transparent heuristic review signals (single-bidder, ratio
  diagnostics, date inconsistencies, winner concentration) at the
  publication-snapshot level.
* Produce an exploratory rank of unusual feature combinations for human
  inspection, without claiming that the ranking detects misconduct.
* Reconstruct the published hybrid score exactly from its detector-rank,
  rule and context components, including effects relative to the released
  snapshot baseline.
* Show exact triggered-rule and context arithmetic, descriptive feature
  percentiles, and separately labelled raw-feature SHAP contributions to the
  rule-proxy surrogate.
* Generate a reproducible, unlabelled four-quadrant queue for subsequent
  human document review.

**Cannot do**

* Confirm fraud. Indicators can prompt source-quality, operational, or
  contextual review; only an auditor with documents in hand can assess
  misconduct.
* Estimate precision or a false-positive rate before the manual queue has
  actually been reviewed; unlabelled rows are not negative examples.
* Detect collusion. Bidder-coordination patterns require cross-tender
  analysis (network features) that we haven't yet engineered.
* Adapt without retraining. The rule weights and the contamination
  parameter are static. Peer ranks, quantiles and detector calibration are
  recomputed on the current batch, so the same record's score can change
  when the comparison population changes. A live system would need frozen,
  versioned reference statistics and evaluation against auditor labels.

### Known issues in the published release

A final review on 22 October 2026 found the following issues. They are
documented here rather than silently patched, because each fix changes
release-bound code and therefore requires a new, fully revalidated
publication:

* **Rule overlap.** `WINNER_TAKES_ALL_LARGE` restates single bidding for
  single-bidder tenders; see §4. Effect: 134 of the 235 queued records.
* **Time zone of dates.** The source publishes timestamps with a fixed
  `+01:00` offset; silver and gold store them in UTC and derive `year` and
  `month` from the UTC value. Of the 75,679 dated records (excluding 31 missing
  dates), 68,275 (90.2%) fall on the previous calendar day in UTC, 2,315 (3.1%)
  on the previous month and 131 on the previous year. The dashboard converts
  dates back to the published `+01:00` offset
  before displaying or grouping them; the generated findings and
  `gold.monthly_metrics` still use UTC. For awarded standard-open records with
  published bidder counts (the yearly comparison in the findings), annual
  single-bidder rates change by at most 0.052 percentage points for 2016–2025
  and by 0.513 points in partial-year 2026, whose subgroup grows from 13 to 15
  records when grouped in the published offset.
* **Award de-duplication across identically titled lots.** Awards are
  de-duplicated on (lot title, amount, currency, supplier). Where several lots
  share one title, two genuine awards of equal value to the same supplier
  collapse into one. This affects 36 award rows (about €3.2 million, 0.07% of
  recorded award value), e.g. `ocds-uhzcmx-616-20-8405-1-1-5` has five awards
  in the source and four in silver.
* **Procedure-code article.** The generated findings cite Article 12.3 of the
  *consolidated, non-official* text of Regulation 001/2022; the official
  article is 12.13 (see §2).

## 6. Reproducibility checklist

* [x] Analytical table contents and rankings are deterministic given declared
      inputs, parameters, environment and fixed seeds; run timestamps,
      durations and run IDs are evidence metadata and can differ.
* [x] Pydantic contracts on silver inputs; tests on feature engineering
      and rule logic.
* [x] All thresholds and weights live in code, not in notebooks.
* [x] Benchmark rows bind relevant implementation hashes; a release-bound
      semantic check recomputes completeness and champion election.
* [x] Benchmark sensitivity reports are explicitly rank-only: three alternate
      weight schemes, a proxy precision rank, two deployed feature-subset
      refits, and q=0.90/0.95/0.99 vote membership.
* [x] For a frozen bronze snapshot, derived data/model/report artifacts are
      rebuildable with `pipeline bronze`, `pipeline run --from silver --force`
      and `report findings` (see operations.md, "Intentionally rebuild from the
      preserved source"). Do not use `make all` or a plain `pipeline run` for
      this: both check the remote source and can replace the snapshot. Any
      later human audit labels must be preserved separately and are never
      treated as rebuildable output.

## 7. Related work and positioning

Red-flag approaches to procurement risk build on composite indicators computed
from administrative tender data, with single bidding in competitive procedures
as the most widely used element (Fazekas, Tóth & King, 2016; Fazekas &
Kocsis, 2020). Machine-learning studies predict malfeasance from tender
features where labelled outcomes exist (Gallego, Rivero & Martínez, 2021;
Decarolis & Giorgiantonio, 2022). For Kosovo, civil-society projects already
publish procurement red flags, for example the
[Democracy Plus red-flags work](https://dplus.org/en/?p=9958) and
[Lëvizja FOL's portal](https://levizjafol.org/en/?p=14043). This project does
not claim a new risk index. Its contribution is the reproducible, release-bound
OCDS pipeline, the procedure-code correction of competition statistics, explicit
handling of missing bidder data, and a candid evaluation of what an unsupervised
layer adds before outcome labels are available. Later experiments use reviewed
corrective-order outcomes and separately audited court case families; those
targets and their limitations are recorded in the ranking study.

The complaint ranker follows the evaluation practice of high-recall screening:
precision–recall rather than ROC summaries for a rare target (Davis &
Goadrich, 2006; Saito & Rehmsmeier, 2015), workload at a fixed recall in the
sense of work saved over sampling (Cohen et al., 2006), evaluation on later
periods than those used for fitting (Bergmeir & Benítez, 2012), selection
separated from the final estimate (Cawley & Talbot, 2010), and explicit checks
against information that would not be available at prediction time (Kaufman
et al., 2012). The model is gradient boosting with ordered target statistics
for categorical inputs (Prokhorenkova et al., 2018), explained with TreeSHAP
(Lundberg et al., 2020).

## 8. References

**Procurement integrity and red flags**

* Fazekas, M., & Kocsis, G. (2020). Uncovering high-level corruption:
  Cross-national objective corruption risk indicators using public procurement
  data. *British Journal of Political Science*, 50(1), 155–164 (first published
  online 2017).
* Fazekas, M., Tóth, I. J., & King, L. P. (2016). An objective corruption risk
  index using public procurement data. *European Journal on Criminal Policy and
  Research*, 22(3), 369–397.
* Decarolis, F., & Giorgiantonio, C. (2022). Corruption red flags in public
  procurement: New evidence from Italian calls for tenders. *EPJ Data Science*,
  11, 16.
* Gallego, J., Rivero, G., & Martínez, J. (2021). Preventing rather than
  punishing: An early warning model of malfeasance in public procurement.
  *International Journal of Forecasting*, 37(1), 360–377.
* OECD (2007). *Integrity in Public Procurement: Good Practice from A to Z*.
  OECD Publishing.
* OECD (2009). *Guidelines for Fighting Bid Rigging in Public Procurement*.
  OECD Publishing (updated 2025).
* World Bank (2016). *Procurement Guidance: Abnormally Low Bids and Proposals*.
  World Bank.

The short-form `reference` strings inside `src/thesis/anomaly/rules.py` are part
of the hash-bound release and are kept unchanged. Read them against the list
above: the cross-country single-bidding indicator cited for
`SINGLE_BIDDER_OPEN` as "Fazekas et al. (2016)" is from Fazekas & Kocsis (2020);
Fazekas, Tóth & King (2016) is the Hungarian corruption-risk index. "World Bank
(2017)" refers to the guidance dated July 2016. The references attached to the
zero-weight `RATIO_ABOVE_ESTIMATE` and `IMPLAUSIBLE_ESTIMATE` diagnostics
("OECD (2007)", "Fazekas & Kocsis (2017) — estimate manipulation") are general
motivation only; neither source defines those ratio bands.

**Legal and data sources**

* Law No. 04/L-042 on Public Procurement in the Republic of Kosovo, as amended
  by Laws No. 04/L-237, 05/L-068 and 05/L-092 (consolidated text, Article 19).
* Public Procurement Regulatory Commission (2022). Regulation No. 001/2022 on
  Public Procurement (Articles 12.13, 51.3, 51.5), as amended by Regulation
  No. 002/2024.
* Open Contracting Partnership. *Kosovo — Public Procurement Regulatory
  Commission*, Publication 115 (OCDS 1.1).
  <https://data.open-contracting.org/en/publication/115>

**Anomaly detection, ensembles and explanation**

* Aggarwal, C. C., & Sathe, S. (2017). *Outlier Ensembles: An Introduction*.
  Springer.
* Breunig, M. M., Kriegel, H.-P., Ng, R. T., & Sander, J. (2000). LOF:
  Identifying density-based local outliers. In *Proceedings of the 2000 ACM
  SIGMOD International Conference on Management of Data* (pp. 93–104).
* Goldstein, M., & Dengel, A. (2012). Histogram-based outlier score (HBOS): A
  fast unsupervised anomaly detection algorithm. In *KI-2012: Poster and Demo
  Track* (pp. 59–63).
* Liu, F. T., Ting, K. M., & Zhou, Z.-H. (2008). Isolation forest. In
  *Proceedings of the 8th IEEE International Conference on Data Mining*
  (pp. 413–422).
* Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting
  model predictions. In *Advances in Neural Information Processing Systems 30*
  (pp. 4765–4774).
* Lundberg, S. M., Erion, G., Chen, H., DeGrave, A., Prutkin, J. M., Nair, B.,
  Katz, R., Himmelfarb, J., Bansal, N., & Lee, S.-I. (2020). From local
  explanations to global understanding with explainable AI for trees. *Nature
  Machine Intelligence*, 2(1), 56–67.
* Ramaswamy, S., Rastogi, R., & Shim, K. (2000). Efficient algorithms for
  mining outliers from large data sets. In *Proceedings of the 2000 ACM SIGMOD
  International Conference on Management of Data* (pp. 427–438).
* Rousseeuw, P. J., & Van Driessen, K. (1999). A fast algorithm for the
  minimum covariance determinant estimator. *Technometrics*, 41(3), 212–223.
* Schölkopf, B., Platt, J. C., Shawe-Taylor, J., Smola, A. J., & Williamson,
  R. C. (2001). Estimating the support of a high-dimensional distribution.
  *Neural Computation*, 13(7), 1443–1471.
* Zimek, A., Campello, R. J. G. B., & Sander, J. (2013). Ensembles for
  unsupervised outlier detection: Challenges and research questions. *ACM
  SIGKDD Explorations Newsletter*, 15(1), 11–22.

**Ranking evaluation, temporal validation and leakage**

* Bergmeir, C., & Benítez, J. M. (2012). On the use of cross-validation for
  time series predictor evaluation. *Information Sciences*, 191, 192–213.
* Cawley, G. C., & Talbot, N. L. C. (2010). On over-fitting in model selection
  and subsequent selection bias in performance evaluation. *Journal of Machine
  Learning Research*, 11, 2079–2107.
* Cohen, A. M., Hersh, W. R., Peterson, K., & Yen, P.-Y. (2006). Reducing
  workload in systematic review preparation using automated citation
  classification. *Journal of the American Medical Informatics Association*,
  13(2), 206–219.
* Davis, J., & Goadrich, M. (2006). The relationship between precision-recall
  and ROC curves. In *Proceedings of the 23rd International Conference on
  Machine Learning* (pp. 233–240).
* Kaufman, S., Rosset, S., Perlich, C., & Stitelman, O. (2012). Leakage in
  data mining: Formulation, detection, and avoidance. *ACM Transactions on
  Knowledge Discovery from Data*, 6(4), Article 15.
* Prokhorenkova, L., Gusev, G., Vorobev, A., Dorogush, A. V., & Gulin, A.
  (2018). CatBoost: Unbiased boosting with categorical features. In *Advances
  in Neural Information Processing Systems 31*.
* Saito, T., & Rehmsmeier, M. (2015). The precision-recall plot is more
  informative than the ROC plot when evaluating binary classifiers on
  imbalanced datasets. *PLoS ONE*, 10(3), e0118432.

**Context data**

* Kosovo Agency of Statistics (2024). *Population and Housing Census in
  Kosovo 2024: First Final Results*. Prishtina: KAS.
* Runfola, D., Anderson, A., Baier, H., Crittenden, M., Dowker, E., Fuhrig,
  S., et al. (2020). geoBoundaries: A global database of political
  administrative boundaries. *PLoS ONE*, 15(4), e0231866.

**Evaluation statistics**

* Efron, B., & Tibshirani, R. J. (1993). *An Introduction to the Bootstrap*.
  Chapman & Hall.
* Holm, S. (1979). A simple sequentially rejective multiple test procedure.
  *Scandinavian Journal of Statistics*, 6(2), 65–70.

* Cohen, J. (1960). A coefficient of agreement for nominal scales.
  *Educational and Psychological Measurement*, 20(1), 37–46.
* Wilson, E. B. (1927). Probable inference, the law of succession, and
  statistical inference. *Journal of the American Statistical Association*,
  22(158), 209–212.
