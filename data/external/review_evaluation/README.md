# Review evaluation evidence

Frozen records of the complaint-ranking experiments. They document what was
run and when; they are not the supported way to run the models.

| Folder | Content |
|---|---|
| `registration/` | OSHP register census, labels, linked cases, coverage, and the frozen results of the earlier ranker (v1) |
| `registration_v2/` | Protocol, amendments, leakage audits, stage results, frozen confirmation scores and later negative rounds of the current ranker (v2) |
| `competition_review/` | Official KRPP bid records requested for the 40 largest tenders of the one-bidder list, with request addresses and response hashes |
| `anomaly_signals/` | Frozen plan and results of the test of the unsupervised anomaly signals against registered complaints (rolling refits, notice-time inputs, complaint-weighted signals); an addendum, not part of the frozen protocols |
| `lowest_bid/` | Plan of the comparison of the winning bid with the lowest bid (population of 4,078 tenders and the rule of at least 20% and EUR 20,000), written before any bid of the population was requested, and its dated addenda: `addendum-2026-11-27.json` (corrected award-criteria facts and pilot figures, lot-by-lot comparison, best-value awards left out) and `addendum-2026-11-30.json` (display-only: the KRPP abnormally-low test of the lowest bid and identical bid prices; the listing is unchanged); the captured responses are kept outside the repository |
| `flag_outcomes/` | Plan of the flag-first check (do complaints of flagged tenders succeed more often?), its frozen sample of 611 tenders, three dated addenda (outcome sources: the OSHP register's decision categories, which stop after 2022, and decision PDFs, which the service holds only from mid-2025; the 'changed procedure' measure), the collected categories, the automatic and blind readings of 396 decisions and the procedure-change marks; the PDFs and their texts are kept outside the repository |
| `registration_v2_accuracy/` | Out-of-sample fold scores of the promoted v2 configuration (2021–2024) and the accuracy cut-offs derived from them after the confirmation; an addendum, not part of the frozen protocol |
| `development/`, `confirmation2025/`, `2026/`, `market2025/`, `legal_cases/` | Earlier studies with other targets (corrective orders, market features, court cases) |

**Paths.** Archived harness programs (`registration_v2/harness/*.py`,
`registration/experiment.py`) and several manifests contain absolute paths of
the author's machine (`/Users/...`) and of a working folder outside this
repository. They are kept unchanged because their hashes are part of the
frozen record. To reproduce results, use the repository scripts described in
[`scripts/README.md`](../../../scripts/README.md), which take every path as
an argument.

**Integrity.** `registration_v2/artifact-manifest.json` lists the SHA-256 of
every file in that folder and is checked by
`tests/unit/test_registration_history.py`. `registration_v2_accuracy/` has its
own manifest, checked by `tests/unit/test_operating_points.py`.

**Sources and personal data.** The records come from the public OSHP register
and public procurement documents. Names of economic operators are part of the
public register. Text snippets quoted from complaint documents in
`registration/audit/alias-document-results*.json` are evidence for identity
matching only and are not used as features. Two of those snippets quote the
complainant block of a complaint form; the contact details printed there
(telephone number, e-mail address, street address and the name of the
company's representative) are replaced by `[redacted]` in this repository,
while the name of the complaining operator, which the register publishes, is
kept. A sole proprietorship (B.I.) is registered under its owner's name, so
some operator names contain a person's name; they appear only as operator
names, as the register and the award data publish them.
