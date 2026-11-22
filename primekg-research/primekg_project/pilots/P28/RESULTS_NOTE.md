# P28: results

21 November 2026. Plan: `EXPERIMENT_PLAN.md`. Governing amendment: `AMENDMENT_1.md`. Both were committed, with
the code and its gate results, before any deletion was measured.

## In plain language

**What this experiment was.** Our best system ranks candidate proteins for a pathway from two rules, a graph
neural network, and path evidence (counts of the database connections that join a candidate to the five
supplied proteins). P27a showed that path evidence improves the ranking. P28 asked a different question: when
the system lifts a protein into its top 20, does that prediction really depend on the few database records
we would point to?

We took 2,211 such predictions. For each one we named a handful of records, for example "this candidate
carries the same molecular-function term as supplied protein 3". We deleted those records from the graph,
rescored every candidate, and looked at where the protein landed. For comparison we deleted the same number
of similar records from the candidate's other paths. Nothing was retrained.

**Objective.** Find out whether the records we would cite matter to a prediction more than matched records
do, and how many records the prediction rests on.

**What we found.**

![Fall in lead and share leaving the top 20 after deleting 1, 3 or 10 records](figures/fig1_evidence_deletion.png)

- **The named records carry the prediction.** Deleting three of them lowers the candidate's lead by
  **1.07 units more [1.02, 1.13]** than deleting three matched records (a unit is the spread of the query's
  scores). In everyday terms: **94% of the proteins leave the top 20**, against 14% when matched records are
  deleted, and they fall 38 places on average instead of 2.
- **One record is usually enough.** Deleting a single named record removes 82% of these proteins from the
  top 20, against 13% for a single matched record.
- **A simple way of choosing records works as well as the trained one.** Ranking records by path weight
  alone, with no trained model, does as well as ranking them by the trained scorer's sensitivity, and
  slightly better on the main measure (difference −0.04 [−0.07, −0.01]). The share leaving the top 20 is the
  same (93% and 94%).
- **Deleting records off the candidate's paths does nothing.** Fewer than 1% leave the top 20.

**How to read this.** For proteins that path evidence promoted, the records on their heaviest paths are
records the prediction depends on. That is what explanation faithfulness asks for. By the decision table
both ways of choosing records beat their matched controls, and the simpler one is at least as good, so the
**weight-only method is carried forward**.

There is a second reading, and it matters for the research question. These predictions are fragile: in four
cases out of five a single database record decides whether the protein is in the top 20. If that record
were wrong or missing, the prediction would change. The same result that makes the predictions traceable
shows how much each one leans on individual records.

**What this does not show.** It does not show that the records describe a real biological mechanism, or
that the promoted proteins belong to the pathway: 73% of them are not recorded members, which does not make
them wrong. It shows necessity, not sufficiency: the check meant to test whether the named records alone
would preserve the prediction turned out not to be interpretable (see below). It applies to promoted
proteins, not to all top-20 predictions, and it is development evidence on training pathways.

## Record

- **Experiment:** P28, evidence deletion on the frozen P27a system.
- **Status:** Completed. 746 training pathways, clue draw 20, seeds 11, 17, 31, strict evidence policy, hard
  input. No development or reserved pathway was read. Nothing was retrained.
- **Population:** 2,211 predictions in 745 pathways (of 2,238 possible pathway-and-seed pairs). 599 are
  recorded members and 1,612 are not. Before deletion the median prediction sits 17th, with a lead of 0.18
  units over the cutoff. A candidate has a median of 727 on-path records (84 at the 10th percentile, 2,770 at
  the 90th).
- **Units:** a candidate's lead is its score minus the 20th-highest score among the other candidates,
  divided by the standard deviation of the query's scores before deletion. The fall is the lead before minus
  the lead after, with every score recomputed.

### Full rescoring with candidates fixed

Rule scores, the local graph, the network's representations (weights unchanged), the evidence table and the
final score are all recomputed on the reduced graph.

| Records deleted | Fall in lead | Leave the top 20 | Places lost |
| --- | ---: | ---: | ---: |
| 1 cited | 0.73 | 82.3% | 23.0 |
| 1 weight-only | 0.74 | 81.3% | 23.7 |
| 1 matched, other paths | 0.07 | 12.5% | 2.2 |
| 1 matched, off the paths | −0.04 | 0.2% | −0.6 |
| **3 cited** | **1.13** | **94.0%** | **37.9** |
| 3 weight-only | 1.17 | 92.9% | 39.7 |
| 3 matched, other paths | 0.05 | 13.8% | 1.7 |
| 3 matched, off the paths | −0.11 | 0.1% | −1.6 |
| 10 cited | 1.70 | 99.1% | 60.4 |
| 10 weight-only | 1.82 | 99.3% | 64.8 |
| 10 matched, other paths | −0.02 | 10.9% | 0.2 |
| 10 matched, off the paths | −0.18 | 0.3% | −2.7 |

"Matched, other paths" is the control matched to the cited set. Each row is over the predictions that have
that condition.

### Declared contrasts, three records

| Contrast | Full rescoring | Evidence only | Predictions |
| --- | --- | --- | ---: |
| **Primary: cited minus matched, fall in lead** | **+1.07 [1.02, 1.13]** | +0.62 [0.58, 0.66] | 2,182 |
| Cited, own fall in lead | +1.13 [1.07, 1.20] | +0.64 [0.60, 0.67] | 2,211 |
| Weight-only minus its matched control | +1.12 [1.07, 1.19] | +0.61 [0.56, 0.65] | 2,184 |
| Weight-only, own fall in lead | +1.17 [1.11, 1.25] | +0.62 [0.58, 0.66] | 2,211 |
| Cited minus weight-only | −0.04 [−0.07, −0.01] | +0.01 [−0.01, +0.03] | 2,211 |
| Cited minus matched, share leaving the top 20 | +80.2 points [77.6, 82.4] | +77.0 points [74.8, 78.9] | 2,182 |
| Cited minus off-path, fall in lead | +1.32 [1.23, 1.42] | +0.72 [0.68, 0.78] | 847 |

Primary by seed: +1.08, +1.10, +1.03. Recorded members: +1.03 [0.95, 1.15]. Not recorded: +1.09 [1.04, 1.15].

At other budgets, full rescoring: cited minus weight-only is −0.01 [−0.03, +0.01] for one record and
−0.13 [−0.16, −0.09] for ten. In the evidence-only test the cited method is slightly ahead for one record:
+0.03 [0.02, 0.04] in lead and +5.6 points [3.8, 7.6] in the share leaving the top 20.

### Decision, by the table in amendment 1

- Cited records beat their matched control, and deleting them lowers the lead: **yes.**
- Weight-only records beat their own matched control, and deleting them lowers the lead: **yes.**
- Cited against weight-only: weight-only is slightly ahead in fall in lead; no difference in the share
  leaving the top 20.
- **Verdict: both methods are validated against matched controls. The weight-only method is carried
  forward.** It needs no trained scorer and is at least as good.
- The limitation "claims apply to the added scorer only" is not triggered: the result holds under full
  rescoring.

The table had no row for "weight-only is ahead of cited". I read that case as the row "both beat their
controls; preferring the simpler is a practical choice", with the added fact that the simpler method is not
worse. This reading was made after seeing the result and is recorded as such.

## Interpretation

1. **The predictions depend on the records we would name.** One record out of a median of 727 removes four
   promoted proteins in five from the top 20. A matched record from another of the same candidate's paths
   does so in about one case in eight, which is the background rate for proteins this close to the cutoff.
2. **Path weight is the useful signal for choosing records.** The trained scorer's sensitivities add nothing
   for the complete predictor. They help a little only when the evidence scorer is tested alone, which is
   the component they were computed from. For the complete predictor the network and the rules also respond
   to the deleted record, and they respond to heavy paths whatever the scorer's sensitivities are.
3. **Support is concentrated.** In the evidence-only test, deleting 1, 3 or 10 cited records produces 41%,
   59% and 84% of the total fall caused by deleting every on-path record. This ratio is descriptive only
   (amendment 1, point 3).
4. **The same finding is a measure of fragility.** A prediction that one record can undo is a prediction
   that one database error can create or remove. This belongs with the project's question about incomplete
   or partly incorrect information.
5. **What kind of record is named.** The top cited record is a function annotation in 54% of predictions,
   an interaction in 27% and a pathway membership in 18%. The heaviest path through it is a shared molecular
   function in 52%, a shared pathway in 18%, a shared interaction partner in 15% and a direct interaction in
   8%.

### A judgment about presentation

Amendment 1 withdrew the thresholds and left this as a judgment. Mine: the top records by path weight may be
shown with a prediction, described as **records this prediction depends on**, together with what happens
when they are removed. They should not be called the reason for the prediction or a mechanism, and no claim
should be made that they are sufficient.

## Two parts of the design that did not work as intended

- **The sufficiency check is not interpretable.** It deleted every on-path record except the k cited ones.
  A path needs two or three records, so a single kept record usually carries no path at all: with one record
  kept the lead fell by 1.07, the same as deleting everything. With ten kept, the lead rose 0.68 above its
  original value, because deleting the rest also removes competitors' evidence and raises the weight of what
  remains. Sufficiency would have to be tested by keeping whole paths. No claim about sufficiency is made.
- **The off-path control exists for a minority of predictions** (1,155, 847 and 666 at the three budgets),
  because a same-kind record that shares a protein and lies on no path often does not exist. It is reported
  as secondary, as declared.

## The first-order estimate against actual deletion

This is a finding about the cited-record method, not a software check (amendment 1, point 5). In the
evidence-only test the estimated fall of the candidate's own score and the actual fall have a rank
correlation of 0.71 for one record, 0.64 for three and 0.49 for ten, over 2,211, 2,211 and 2,202 predictions.
The estimate orders records usefully and loses accuracy as more records are removed together.

## What this determines

- The explanation procedure carried toward confirmation planning is the weight-only one: for a prediction,
  list the on-path records with the greatest path weight.
- Prediction and explanation remain separate claims. P27a's predictive gain still needs the reserved
  pathways, and this result neither adds to nor subtracts from it.
- Next by the declared sequence: settle the calibration of the interval, then freeze the protocol for the
  single reserved-pathway confirmation. Reserved pathways stay closed.

## Checks

- **Gate 1** (`results/freeze.json`): refitted scorers reproduce all 17,904 committed hit counts. The frozen
  system was saved with checksums before any deletion.
- **Self-test** (`results/selftest.json`), before measurement: changed-graph evidence agrees with
  path-by-path enumeration to 4e-16; the derivative agrees with finite differences; zero deletions reproduce
  the saved scores.
- **During the run** (`results/run_checks.json`): for all 745 queries, full rescoring with nothing deleted
  reproduces the saved rule scores, network scores and final scores exactly and the same top 20. Listed paths
  sum to the saved evidence within 6e-8. Deleting every on-path record leaves the candidate's evidence at
  exactly zero. Every deleted record was confirmed present in the permitted graph.
- **Independent recheck** (`recheck.py`, written before the results): a separate forward pass reproduces
  every frozen score within 1.5e-6 and all 2,211 selections; all ten rechecked contrasts agree; the verdict
  is re-derived identically.
- Selection and explanation code ran on records with the label field removed. Labels were joined afterwards
  for the two subgroup rows only.

## Deviations

- One line of the analysis that counted identical cited and weight-only results crashed on first run and was
  rewritten. It is a bookkeeping field. No declared contrast, table or verdict depends on it.
- The reading of the decision table for a case it did not list, described above.

## Limits

- Training pathways with held-out folds: development evidence, not confirmation. One clue draw.
- The population is proteins promoted by the evidence scorer. They sit close to the cutoff by construction.
  The matched control accounts for that; the absolute exit rates would be lower for confidently ranked
  proteins.
- Deleting records gives the models a graph they were not trained on. For one to ten records the change is
  small.
- Matched records are the same kind and similar in connectivity (mean difference in the log of the
  endpoint-degree product 0.48 for the cited set and 0.58 for the weight-only set). They may differ in ways
  not controlled.
- The rescoring after deletion was not written twice. It rests on the zero-deletion check for every query
  and on the self-test.
- Intervals are not adjusted for multiple comparisons. CPU only.
- Dependence on a record is a statement about the model, not about biology.

## Files

`EXPERIMENT_PLAN.md`, `AMENDMENT_1.md`, `protocol.json`, `p28.py`, `recheck.py`, `figures.py`, `results/`
(`decision.json`, `contrasts.csv`, `subgroups.csv`, `deletions.csv.gz`, `explanations.csv.gz`, `selected.csv`,
`frozen_system.pt`, `frozen_scores.npz`, `freeze.json`, `selftest.json`, `run_checks.json`,
`independent_recheck.json`), `figures/fig1_evidence_deletion.{png,svg}`.

## Corrections after review

Added 22 November 2026 after an external review of this note (`../P29/P28_REVIEW.md`, written with OpenAI Codex
assistance). The text above is left as first written. No number changes.

1. **The statement about database errors is withdrawn.** I wrote that a prediction one record can undo "is a
   prediction that one database error can create or remove", and called the result a measure of fragility.
   The experiment removed records chosen because they carry the most path weight. That measures sensitivity
   to **targeted** removal. It does not estimate what a random or typical database error would do, and a
   record that is correct and informative ought to matter. The supported statement is: these
   evidence-promoted predictions often depend strongly on a small number of high-weight records.
2. **"2,211 predictions" are prediction instances, not 2,211 proteins.** They are pathway-and-seed pairs:
   745 pathways in 436 overlap groups, 1,547 distinct pathway-and-protein pairs, 1,115 distinct proteins. The
   same protein is selected for all three seeds in 166 of the 745 pathways. The analysis already averages
   seeds within a pathway and resamples overlap groups, so the intervals do not treat the rows as
   independent.
3. **The units are not recall.** The +1.07 is a difference in the fall of a candidate's lead, in units of
   the spread of the query's scores. It is not 1.07 percentage points of Recall@20. P28 measured dependence
   and did not change predictive accuracy. Because every score is recomputed, the fall includes movement of
   competitors and of the cutoff, not only of the candidate.
4. **Necessity is conditional on this test.** Removing a set of three records changed the ranking. That does
   not show that each of the three is needed on its own, or that the set is a complete explanation.
5. **The off-path control is not "does nothing".** Few proteins leave the top 20, but the mean lead rises
   (by 0.04, 0.11 and 0.18 units at the three budgets), and only 1,155, 847 and 666 predictions have that
   control. Population averages of conditions with different coverage should not be set side by side as if
   every prediction had every condition.
6. **The trained-sensitivity method was aimed at the added scorer.** Its slight disadvantage under full
   rescoring is not evidence against learned explanation methods in general.
7. **A limit of the checks, stated more plainly.** Zero-deletion rescoring reproduces the saved scores, and
   changed-graph evidence was checked against path-by-path listing. The rule scores and the network's
   representations after a deletion were not checked by a second implementation.
