# P28: does a prediction depend on the records we would cite for it?

Plan written 21 November 2026, before any code for this experiment exists and before anything is measured.
Status: **declared, not started.** The decision rule below is fixed by this file.

## In plain language

**What this experiment is.** Our best system ranks candidate proteins for a pathway using three sources: two
rules, a graph neural network, and path evidence (counts of the connections that join a candidate to the five
supplied proteins). P27a showed that the path evidence improves the ranking. It did not show that any
particular connection explains any particular prediction.

P28 tests that directly. We take proteins that the path evidence lifted into the top 20. For each one we
name a few database records, for example "this candidate interacts with supplied protein 2", that the system
appears to rely on most. Then we delete those records from the graph and score the candidate again. If the
named records really support the prediction, the candidate should fall. To make the test fair we also delete
the same number of similar records that were not named, and compare.

A clinical parallel: to learn whether an assessment rests on one laboratory value, remove that value from the
chart and see whether the assessment changes more than when a comparable value is removed.

**Objective.** Find out whether the records the system would cite for a prediction matter to that prediction
more than matched records do, and whether a short list of records carries the support or the support is
spread over many.

**What it can and cannot show.** It can show that a prediction depends on particular database records. This
is called explanation faithfulness: the explanation reflects what the model uses. It cannot show that those
records describe a real biological mechanism, or that the protein belongs to the pathway.

## Why this, and why now

- P27a: correctly assigned path evidence adds +1.03 points [0.72, 1.41]; scrambled evidence adds nothing.
- P27b: adding the evidence inside the network did no better than adding it at the end, so the frozen P27a
  system is carried forward.
- The research question is whether *traceable* evidence helps. So far the evidence has been shown to help.
  Whether what we would show a reader is what the model used has not been tested.

Deleting the inputs an explanation names, and checking the effect against other deletions, is an established
way to evaluate explanations of graph networks. GraphFramEx (Amara et al., Learning on Graphs 2022)
separates explanations that are *necessary* (removing them changes the prediction) from those that are
*sufficient* (keeping only them preserves it), for node classification. P28 adapts that distinction to a
ranking task and adds matched controls. The method is not new; the adaptation and its controls are ours.

## What is fixed

- **System:** frozen P27a (`evidence_by_clue`): fine-tuned MOTIF, the two rules, and the 457-parameter
  evidence scorer, for each of the five outer folds and seeds 11, 17, 31. **Nothing is retrained.**
- **Data:** the 746 training pathways, each scored by the models that held out its fold, strict evidence
  policy (`strict-v1`), hard input, the first clue draw (draw 20). One draw keeps the compute bounded and
  still covers every pathway group.
- **Closed:** the 134 development and 125 reserved pathways are not read.
- **Candidate lists** are those of the original run and are never rebuilt.

## Which predictions are examined

For each pathway and each seed: the candidates in the top 20 of frozen P27a that are **not** in the top 20 of
the baseline (MOTIF + rules) for the same seed. If there are several, the one whose rank improved most; ties
by the project's fixed tie-break. One prediction for each pathway and seed that has any.

- The rule never consults the answer labels. The label field is removed from the records before selection
  and before explanations are built.
- Recorded members and unrecorded candidates are both included. Results are reported for the two groups
  separately as well as together.
- The number of eligible pathway-and-seed pairs is not known yet. It will be counted by gate 1 and written
  into this file before any deletion is evaluated.

These are the predictions for which the path evidence changed the outcome. They are not a sample of all
top-20 predictions, and the conclusions apply to them.

## What can be deleted

A **record** is one unique entry of the graph the query is allowed to see:

| Kind | One record is |
| --- | --- |
| Interaction | one interacting protein pair (both stored directions removed together) |
| Annotation | one protein and one molecular-function term |
| Membership | one protein and one visible training pathway |

For a candidate, its **on-path records** are all records that lie on at least one counted path, of any of the
eight types, between any of the five supplied proteins and the candidate. Paths are listed one by one, with
their intermediate proteins, terms or pathways, and saved.

## How records are chosen

Budgets: **k = 1, 3, 10** records. The primary budget is 3.

| Name | How the k records are chosen | Uses the trained scorer? |
| --- | --- | --- |
| **Cited** | On-path records ranked by how much the candidate's score is predicted to fall if the record is removed: for each supplied protein and path type, the scorer's sensitivity to that evidence value times the path weight that runs through the record, summed. | Yes |
| **Weight-only** | On-path records ranked by the path weight that runs through them, each path type divided by its mean in the query. | No |
| **Matched, on other paths** | One on-path record for each cited record: same kind, not among the cited, chosen at random from the five nearest in endpoint connectivity. Three draws. | No |
| **Matched, off the paths** | One record for each cited record: same kind, sharing a protein with it, on no counted path for this candidate, chosen at random from the five nearest in endpoint connectivity. Three draws. | No |
| **All** | Every on-path record. A reference for scale, in the evidence-only test. | No |

Random draws use seeds derived from the pathway, candidate, budget and draw number, so they can be repeated.
If no record of the same kind is available for a match, the nearest record of another kind is used and
counted. A prediction enters the primary comparison only if its candidate has at least six on-path records,
so that three cited and three matched records are distinct. Predictions left out are counted.

"Cited" is one way of building an explanation: a first-order estimate from the trained scorer. A negative
result would be a result about this method.

## Two tests, kept apart

| Test | What is recomputed after deletion | What it answers |
| --- | --- | --- |
| **Evidence only** | The path-evidence table for every candidate in the query, with connectivity weights recomputed on the reduced graph. Network and rule scores are held at their original values. | Does the added evidence scorer depend on these records? |
| **Whole pipeline** | Everything that reads the graph: both rule scores, the local graph, the network's representations (weights unchanged), the six base features, the evidence table, and the final score. | Does the complete predictor depend on these records? |

In the whole-pipeline test "frozen" means unchanged weights. The network's representations are recomputed on
the reduced graph; reusing stored ones would invalidate the test.

A sufficiency check is added to the evidence-only test: delete every on-path record **except** the k cited
ones, and measure how much of the candidate's support survives.

## What is measured

For a prediction, the **lead** is the candidate's score minus the 20th-highest score among the other
candidates on its list. The candidate is in the top 20 when its lead is positive. Leads are divided by the
spread (standard deviation) of the query's scores before deletion, so that queries and models can be pooled.
The **drop** is the lead before deletion minus the lead after, with every score in the query recomputed.

- **Primary:** mean drop after deleting the 3 cited records minus mean drop after deleting 3 matched records
  on other paths, **whole pipeline**. Paired by prediction; matched draws averaged within a prediction.
- **Secondary, same two conditions:** share of candidates that leave the top 20; rank places lost.
- **Secondary contrasts:** cited against weight-only; cited against matched off the paths; budgets 1 and 10;
  all of the above in the evidence-only test.
- **Compactness** (evidence-only): total drop from the k cited records divided by total drop from all
  on-path records.
- **Sufficiency** (evidence-only): share of the all-records drop that is avoided when only the k cited
  records are kept.
- **Software check, reported and not a finding:** for single records, predicted against actual change in the
  candidate's score.

Intervals: 95%, paired bootstrap over pathway overlap groups, 5,000 resamples, as in P26 to P27b. Reported
beside them: the estimate for each seed, and the spread across the three matched draws.

## Decision rule, declared now

| Outcome | Reading | Action |
| --- | --- | --- |
| Primary interval above zero, and cited beats weight-only (interval above zero, whole pipeline, k = 3) | The cited records matter more than matched ones, and the trained scorer finds them better than path weight does. | Carry the cited-record procedure into confirmation planning. |
| Primary interval above zero, cited does not beat weight-only | Records on heavy paths matter; the scorer's own ranking adds nothing. | Use the weight-only procedure. It is simpler. |
| Primary interval includes zero or lies below it | The cited records are not shown to matter more than matched ones. | Make no claim that cited paths explain predictions. |
| Evidence-only passes, whole pipeline does not | The added scorer depends on the cited records; the complete predictor is not shown to. | Limit every claim to the added scorer. |

Read separately, whatever the row above:

| Compactness at k = 3 | Reading | How explanations may be presented |
| --- | --- | --- |
| 0.50 or more | A short list carries most of the support. | A few records may be shown as the explanation. |
| Between 0.25 and 0.50 | Mixed. | Show the records with the share of support they carry. |
| 0.25 or less | Support is spread over many records. | Do not present a short path as the explanation. Describe distributed support. |

An explanation procedure advances to confirmation planning only under the first or second row. No budget
other than 1, 3 and 10 will be tried. No advancement threshold other than these will be applied.

## Gates, all before any deletion is evaluated

1. **The frozen system is rebuilt exactly.** The scorers are refitted with P27a's own fitting function and
   must reproduce every committed hit count of `baseline` and `evidence_by_clue` on hard input (17,904
   rows). Their weights and input scalings are then saved to files. The count of eligible predictions is
   taken here.
2. **Evidence on a changed graph is right.** The evidence function with the graph passed in must equal
   P27a's on the unchanged graph, and must equal path-by-path enumeration after random records are deleted.
3. **Zero deletions change nothing.** The whole-pipeline code with nothing deleted must reproduce the saved
   candidate lists, rule scores, network scores and final top-20 hits.
4. **Listed paths account for the evidence.** For each of the eight types, the listed paths' weights must
   sum to the evidence value. Every cited record must exist in the query's permitted graph. No record of a
   held-out pathway may appear. Deleting all on-path records must leave the candidate's evidence at zero.
5. **Labels are out of reach.** Selection and explanation code runs on records with the label field removed.
6. **A recheck is written before the results exist.** It recomputes leads, drops, exits and every declared
   contrast from saved score arrays with separate code.

A failed gate stops the experiment until it is fixed, and the failure is recorded here.

## What has already been seen

All results of P26, P27a, P27b and their addenda. The time taken to recompute rule scores, a local graph and
an evidence table for six queries (about 0.06, 0.03 and 0.01 seconds each). No deletion has been evaluated
and no candidate's records have been listed.

## Limits known in advance

- Deleting records gives the models a graph they were not trained on. For three records this is a small
  change; for "all on-path records" it can be large, which is why that condition is a reference only.
- Path weights depend on connectivity. Deleting a record lowers the connectivity of its ends and so raises
  the weight of their other paths. The tests recompute this; the first-order ranking of records ignores it.
- Matching on kind and connectivity is approximate. Cited records may differ from matched ones in ways not
  controlled.
- One clue draw. Training pathways only: selection evidence, not confirmation.
- Dependence on a record is a statement about the model. It is not evidence about biology.

## Compute

Up to 2,238 predictions (746 pathways, three seeds), about 55 evaluations each at 0.03 to 0.2 seconds. About
one and a half hours on two CPU cores.

## Files

Now: `EXPERIMENT_PLAN.md`, `protocol.json`. Before measurement: `p28.py`, `recheck.py`, gate results under
`results/`. After: `explanations.csv.gz` (every cited path with its records), `deletions.csv.gz`,
`contrasts.csv`, `decision.json`, `figures/`, `RESULTS_NOTE.md`.
