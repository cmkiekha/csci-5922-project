# What P28 establishes, and why the next pilot should test an architecture

Reviewed against PR8 commit `00367b6276166fd6837849cc1bcb606eaff303c1`: amendment, source code, result note, selection table, contrasts, subgroups and decision. Population counts were recalculated. The deletion pipeline was not independently refitted, and the compressed raw deletion rows were not available through the GitHub connector used for this review. Do not describe this review as independent reproduction of every P28 result.

## Main finding in plain language

For selected predictions that explicit evidence had moved into the top 20, deleting three high-impact records damaged the ranking much more than deleting three comparable records on other supporting paths. The paired difference was 1.07 units of the query's original score standard deviation, with interval 1.02 to 1.13. This is **not 1.07 percentage points of Recall@20**. P28 measured dependence; it did not improve predictive accuracy.

The lead is the candidate's score minus the 20th-highest other candidate's score. All scores were recomputed after deletion while eligible outputs remained fixed. Its change therefore includes both changes to the candidate and changes to competing scores/cutoff. It is not a standardized treatment effect or a causal biological effect.

## Findings worth presenting

| Result | Supported interpretation |
|---|---|
| Cited minus matched deletion: +1.07 [1.02, 1.13] | The selected records matter more to these selected predictions than the matched alternatives do. |
| One cited record removes 82.3% of selected predictions; one matched record removes 12.5% | Strong sensitivity to targeted deletion, conditional on this selected population. |
| Three cited records: 94.0% leave the top 20; matched: 13.8% | The contrast is much more informative than the 94% alone. Report exact paired denominators separately. |
| Path-weight selection beats its own control: +1.12 [1.07, 1.19] | A simple record-selection method is supported in its own right. |
| Cited minus weight-only: -0.042 [-0.074, -0.010] on fall in lead | Prefer the simpler method operationally. It is slightly better on this endpoint; it does not dominate every measure or budget. |
| Evidence-only and full rescoring both show effects | Dependence is not confined to an isolated plotting/explanation component. |

## Corrections and qualifications

1. **2,211 predictions, not 2,211 distinct proteins.** The saved selection table contains 1,115 distinct candidate protein IDs and 1,547 distinct pathway–protein pairs, across 745 pathways, 436 overlap groups and three seeds. The primary matched comparison uses 2,182 predictions in 743 pathways. Averaging repeated seeds within pathways and resampling overlap groups is appropriate; treating 2,211 rows as independent would not be.
2. **Selected predictions are near the boundary.** Their median rank is 17 and median lead is only 0.182 original score-standard-deviation units. Selection also chooses the largest rank improvement among promoted candidates. Exit rates do not estimate fragility of all top-20 predictions. Rank-matched established predictions would be a useful later control, not a prerequisite for P29.
3. **Deletion sensitivity is not a database-error rate.** A record may be correct and highly informative. Removing it can appropriately change a prediction. P28 does not show that 82% of predictions are wrong, or that a random database error would affect 82%. Prefer 'sensitive to targeted removal of high-weight records' to 'one error decides four predictions in five.'
4. **Necessity is conditional.** Removing a chosen set changes the ranking under a particular intervention. It does not establish that each of the three records is individually necessary, that the set is a complete explanation, or that it describes a biological mechanism.
5. **Gradient selection was aimed at the added scorer.** Its sensitivity ignores changes to the frozen network, rules, degree weighting and query-level normalization. Its slight disadvantage under full rescoring is not a general failure of learned explanation methods. The evidence-only contrast with weight selection includes zero at budget three.
6. **The off-path condition is not 'no effect.'** Few proteins leave the top 20, but mean lead changes, often favorably. Competitors and normalization also change. Only 847 of 2,211 selected predictions have the three-record off-path comparison; do not compare unmatched population averages as if everyone had every condition.
7. **73% unrecorded is neither 73% wrong nor 73% novel discoveries.** It is a statement about annotations in this selected set. Biological validation is absent.
8. **Sufficiency was not established.** Keeping isolated records breaks multi-record paths. A future test should retain complete paths, specify a budget in unique records, and distinguish candidate-own-score preservation from competition-dependent ranking and normalization changes. Keeping complete paths alone does not eliminate every confound.
9. **The practical choice of weight-only is reasonable.** The post-result interpretation of an uncovered decision-table case must remain documented. Small secondary differences and multiple contrasts should be described cautiously.
10. **Zero-deletion equivalence is useful but insufficient to verify all changed-graph computation.** Add targeted independently enumerated deletion cases for each record kind and mixed sets; check path weights, reverse removal, rules, representations, final scores and missing-control handling. These bounded checks can accompany P29 preparation rather than delaying all architectural work.

## How P28 shapes P29

Several apparent routes can depend on one shared record. P29 makes that shared structure explicit and asks whether a trainable graph encoder uses it better than summaries or path copies. It does not impose the rule that independent routes must be better, and it does not assume that the database records represent statistically independent biological experiments.

The strongest control is the same GNN with the same paths and attributes, but shared intermediate entities and records copied separately for each path. A gain over this control would support the importance of cross-path sharing. A capacity-matched summary model receives concentration descriptors so the GNN must add more than access to a simple concentration statistic.

Keep the 125 reserved pathways closed. The previous next-step note ('freeze confirmation now') describes confirmation of the current system. If the course's main objective is an innovative architecture, finish the bounded P29 comparison before selecting the system for the single confirmation. Settle interval calibration before that confirmation, not by repeatedly examining the reserved set.

## Mentor paragraph

We have established that a trained graph network improves pathway completion and that explicit biological evidence adds useful predictive information. P28 shows that evidence-promoted predictions often depend on a few high-weight records. Our next experiment will train a graph network that keeps those individual records and their shared connections visible during learning. We will compare it with our strongest current model, a similarly sized summary model, and an identical network that processes the same paths separately. This will tell us whether the organization of evidence—not merely a larger model—improves prediction. The architectural result is not yet known.
