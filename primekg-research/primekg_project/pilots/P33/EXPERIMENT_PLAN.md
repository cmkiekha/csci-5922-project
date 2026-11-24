# P33: learned input reliability

**Status: plan. Written and committed before any P33 code and before anything is measured.** The arms,
controls and decision rule below are fixed by this file. Timing was measured beforehand with the package's
existing functions only (one query through the current system takes 0.19 s on one core).

Prepared by Claude (Anthropic) with Carol Kiekhaefer, 22 November 2026. Source of the idea: the mentor's
version 1.0 design, section 7 ("learn input reliability during training").

## In plain language

**The situation.** We give the system five proteins and ask which other proteins belong to the same pathway.
On "hard" input one of the five has been swapped for a look-alike that does not belong. The system is not told
which one. With one wrong protein the current system scores 46.14%; with five genuine proteins it scores 49.75%.

**The idea.** Before the system searches, let a small trained model look at the five proteins together and
estimate, for each one, how likely it is to be genuine. A protein that has few recorded connections to the other
four is suspect. The system then listens to each protein in proportion to that estimate: a protein judged 90%
likely to be genuine has nine-tenths of a vote, one judged 10% likely has a tenth.

**Why earlier attempts failed, and what is different.** In P25, fixed rules that discounted the odd one out
gained 0.52 points on hard input and lost 2.30 points when all five were genuine. A rule that always discounts
the odd one out cannot tell whether anything is wrong. Here the estimate is learned from examples of both
kinds (queries with a substitute and queries without), it is a probability, not a verdict, and it is applied
as a partial weight at every stage, not as removal.

**What we will learn.** Three things, in order: where in the system the wrong protein does its damage; how
well the wrong protein can be detected from the graph; and whether weighting by the learned estimate improves
the final 20 answers without harming queries in which nothing is wrong.

## What is already known

| Source | Finding |
| --- | --- |
| P24 | Removing the substituted input with knowledge of which one it is gains +1.88 points [+1.63, +2.15] (original rule, union list). An upper bound. |
| P25 | Fixed discounting rules: +0.52 [+0.30, +0.74] on hard input, −2.30 [−2.84, −1.83] on clean input. Not adopted. Among genuine inputs, the least plausible is the most costly to remove (3.09 against 1.32 points). |
| A-P2 | Hard removal breaks even at roughly 79% identification accuracy (early system). |
| P31 | Current system (P31-B): 46.14% hard, 49.75% clean; strict rule, 256 candidates. |

None of these measured the current system under the strict rule, located the damage by stage, or tested a
learned, soft weight.

## Mechanism under test

A weight vector `w` with one entry in [0, 1] per supplied protein enters the three stages that read the
supplied proteins. With every weight equal to 1 each stage is exactly the current system.

| Stage | Current system | With weights |
| --- | --- | --- |
| Rules (R) | Vote: pathway weight from the Jaccard overlap with the five inputs. Walk: geometric mean of five per-input walks. | Overlap and input count become weighted sums; the geometric mean becomes a weighted geometric mean. The candidate list is the first 256 of the resulting rule ordering. |
| Graph network (G) | The query node is linked to the five inputs with weight 1. | Each of the five query links, in both directions, carries its input's weight, in the frozen and the fine-tuned layers. No MOTIF weight is retrained. |
| Path evidence (E) | Evidence is pooled over the five inputs by mean and maximum; scaled by the query mean. | Weighted mean; maximum of weighted values; weighted query mean. The P27a scorer's weights are unchanged. |

A supplied protein is never a candidate, whatever its weight. The frozen MOTIF networks and P27a scorers are
those of the committed strict run (pull request 13). The system is therefore used outside its training
conditions, as in P31-B; this is declared, not hidden.

## Stages and arms

All arms: 746 training pathways, five grouped folds, strict rule, four input draws (20 to 23), three seeds
(11, 17, 31), 256 candidates, 20 answers. Development and reserved pathways are not read.

### Stage A: where does the substituted input do its damage? (no training)

The oracle weight sets the substituted input to 0 and the four genuine inputs to 1. Hard input only.

| Arm | R | G | E |
| --- | --- | --- | --- |
| `base` | 1 | 1 | 1 |
| `oracle_rules` | oracle | 1 | 1 |
| `oracle_graph` | 1 | oracle | 1 |
| `oracle_evidence` | 1 | 1 | oracle |
| `oracle_all` | oracle | oracle | oracle |

These are upper bounds that use the answer to "which input is wrong". They locate the damage; they are not
candidate systems.

### Stage B: how well can the substituted input be detected?

A reliability estimator gives each supplied protein a probability of being genuine.

- **Inputs, per supplied protein (18 numbers).** The eight kinds of degree-weighted path between it and each
  of the other four supplied proteins, scaled as in P27a and pooled over the four by mean and by maximum (16);
  and its leave-one-out vote: its rank fraction among all proteins under the vote rule run from the other four,
  and whether that vote is positive (2). All are computed from the masked graph the query is allowed to see.
- **Model.** For each supplied protein, a network reads its own 18 numbers beside the mean of the five
  proteins' numbers (36 inputs, 16 hidden units, one output; 609 weights). The same weights serve all five, so
  the order of the inputs cannot matter.
- **Training.** Every training query in both versions, hard (label 0 for the substitute, 1 for the others) and
  clean (all 1). Binary cross-entropy averaged within query, then the combiner's recipe unchanged: AdamW,
  learning rate 0.003, weight decay 0.0001, 15 passes, 64 queries per step. No setting is tuned.
- **Folds.** The estimator for outer fold *o* is trained on the other four folds with fold *o*'s membership
  records deleted, and applied to fold *o*. Nothing downstream is refitted on its output, so no further nesting
  is needed.
- **Weight used.** The mean of the three seeds' probabilities, used directly as `w`. No threshold, sharpening
  or temperature.

Reported: area under the ROC curve; how often the lowest-probability input is the substitute on hard queries
(chance 20%); the mean probability given to substitutes, to genuine inputs on hard queries and to genuine
inputs on clean queries.

### Stage C: does the learned weight improve the answers?

| Arm | Weights (R, G and E alike) | Input |
| --- | --- | --- |
| `base` | all 1 (P31-B) | hard, clean |
| `learned` | estimator probabilities | hard, clean |
| `shuffled` | the same five probabilities, moved to the wrong inputs by a cyclic shift of 1 to 4 places, seeded by pathway and draw | hard, clean |
| `removal` | 0 for the lowest-probability input if its probability is below 0.5, otherwise all 1 | hard, clean |

`shuffled` separates knowing which input to discount from discounting in general. `removal` is the learned
version of P25's hard rule and shows what soft weighting adds.

### Stage D (declared, not run under this plan)

Retraining with the weights inside: MOTIF layers 5 and 6 and the scorer fitted with weighted query links, and
the estimator trained jointly through the ranking loss. It needs 45 fine-tuning runs and its own plan. It is
proposed only if Stage A shows that a material share of the damage enters at G or E and Stage C shows that the
frozen system cannot use the weights there.

## Measures and decision rule

Recall@20, macro over pathways (a pathway's value is the mean over its input draws and seeds). Paired 95%
percentile intervals from 5,000 resamples of overlap groups, seed 20261119, as in every experiment since P26.
Reported with each seed's estimate, list coverage, the list ceiling and gained and lost hits by identity.

**Primary:** `learned` minus `base`, hard input, complete procedure. Screen: lower end of the interval above
zero.
**Clean safeguard:** `learned` minus `base` on clean input must have the lower end of its interval above −0.5
points.

| Outcome | Decision |
| --- | --- |
| Primary passes and the safeguard passes | Learned input reliability helps in this form. Propose it as an arm of the package; proceed to Stage D to test whether retraining adds to it. |
| Primary passes, safeguard fails | It helps with a wrong input at a cost when nothing is wrong. Not adopted; report the trade. |
| Primary fails, `oracle_all` shows room, detection is weak | The limit is detection. Report what detection accuracy the room requires. |
| Primary fails, detection is strong | The frozen system cannot use soft weights. Stage D becomes the test. |
| `oracle_all` shows little room | The substituted input is not a worthwhile target for the current system. Report the bound and stop. |

**Secondary, declared:** `learned` minus `shuffled`; `learned` minus `removal`; each oracle arm minus `base`;
the share of `oracle_all`'s gain that `learned` attains. Secondary results cannot by themselves justify
adoption. The half-point planning value from earlier plans is unchanged: it is a planning value, not a hurdle.

## Gates before any measurement

1. **Exact reproduction.** The weighted code with every weight equal to 1 must reproduce the recorded P31-B
   hit count for every query and seed of fold 0, hard and clean (1,800 rows each). In the full run the `base`
   arm on hard input is recomputed through the weighted code for all 8,952 rows and must match the record.
2. **Oracle equals four inputs.** For the rules, weights of (1, 1, 1, 1, 0) must give the same rule scores as
   the package's `retrieve` called with the four genuine inputs.
3. **Masking.** The membership matrix behind every feature and score of a query has no entry for the query's
   overlap group or for any pathway of the held-out fold. Checked by assertion on every query.
4. **Order invariance.** Permuting the five inputs permutes the estimator's five outputs and leaves every
   candidate's final score unchanged to rounding.

## Compute

About 27,000 query evaluations at 0.14 to 0.19 s each, and 30,000 estimator feature computations: roughly one
hour on two cores. No GPU.

## Limits known in advance

- The substitute is random among proteins with similar interaction and annotation counts. It is easier to
  detect than a realistic mistake; a positive result here is a result for this kind of error.
- The estimator's labels come from the query generator, which exists only in training. That is the point of
  the experiment, and also its boundary: it shows what supervised reliability learning gives when examples of
  wrong inputs can be simulated.
- Intervals are not adjusted for the number of experiments run on these pathways (CAL1). No development or
  reserved pathway is scored.
