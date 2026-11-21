# P26 amendment 1: results

21 November 2026. Plan: `AMENDMENT_1_PLAN.md`, committed before any model was fitted under the amended policy.

## In plain language

**What this experiment was.** P26 measured how much a graph neural network adds to two simple rules for
recovering the hidden members of a biological pathway. A review then found a gap in the test. To test a model
fairly we hide a set of pathways from it. In P26 those pathways were never used as training questions, but
their membership lists were still present in the background graph the model read while it learned. It is like
keeping an exam's questions secret while leaving the answer key in the library.

This amendment removes the answer key. Before anything is computed for a model, every membership record of
the pathways hidden from that model is deleted. Then the whole comparison is repeated: the short-list of
candidate proteins, the two rule scores, the graphs, all 90 fine-tuned models, and the combiners.

**Objective.** Find out whether P26's conclusions survive the stricter test, and by how much each number
moves. The models, the training recipe, the seeds and the decision rule were not changed.

**What we found.**

![Recall at 20 for five systems under the strict policy and as first run](figures/fig2_strict_evidence_policy.png)

- **The main conclusion holds.** Under the strict test, MOTIF with the rules recovers 44.65% of hidden members
  and learned rules alone recover 38.63%. The network adds **+6.03 points [5.23, 6.81]**. The declared rule
  (at least one point, interval above zero) is met. Each of the three seeds gives between 5.96 and 6.11.
- **The shortcut was real, and it cost every system about a point.** Each system scores 0.8 to 1.3 points
  lower than in the first run, and each of those drops is clearly different from zero.
- **It affected all systems alike.** The network's advantage over the rules moved from 6.30 to 6.03. The
  change is −0.27 [−0.64, +0.11], which is not distinguishable from zero.
- **Most of the lost point is the short-list.** With the hidden pathways no longer able to "vote", fewer true
  members reach the list of candidates: 63.3% instead of 64.3%. The best any ranker could do with the list
  falls by 0.9 points, about the size of the drop in every system.
- **The other conclusions are unchanged.** MOTIF stays about one point or less ahead of ULTRA. The rules add
  about one point to either network. Changing the combiner's loss alone still makes no meaningful difference.

**How to read this.** The first run's absolute numbers were about one point too high. Its comparisons between
systems were sound, because the shortcut lifted every system by a similar amount. From here on the strict
numbers are the reference: the baseline a new method must beat is 44.65%, not 45.68%.

**What this does not show.** It is still a comparison on training pathways and guides decisions; it is not a
confirmation on untouched data. It concerns recorded memberships in a knowledge graph, not new biology.

## Record

- **Experiment:** P26 amendment 1, the P26 comparisons under the strict evidence policy (`strict-v1`).
- **Status:** Completed. Training pathways only (746 pathways, 436 overlap groups), nested group folds, hard
  input, clue draws 20 to 23, seeds 11, 17, 31. No development or reserved pathway was read.
- **Deviation from the plan:** None.
- **Policy:** For a model holding out folds H, every membership record of every training pathway in H is deleted
  before candidate retrieval, both rule scores, graph construction, frozen layers, fine-tuning and scoring, in
  addition to the query's own overlap group. Proteins, interactions and function annotations are kept. On
  average 157 of the 746 training pathways are deleted for a one-fold model and 304 for a two-fold model.
- **Rows and fits:** 44,760 rows rebuilt (2,984 queries for each of 15 held-out sets), 90 fine-tuning runs
  (about 17 seconds each), 150 combiner fits. 72 minutes on two CPU cores.

### Recall@20 under each policy

| System | As first run | Strict | Change [95% interval] |
| --- | ---: | ---: | --- |
| Learned rules alone | 39.39% | 38.63% | −0.76 [−1.28, −0.31] |
| ULTRA alone | 43.92% | 42.66% | −1.27 [−1.81, −0.78] |
| MOTIF alone | 44.79% | 43.66% | −1.13 [−1.72, −0.69] |
| ULTRA + rules | 45.06% | 43.88% | −1.18 [−1.72, −0.73] |
| MOTIF + rules | 45.68% | 44.65% | −1.03 [−1.58, −0.61] |
| Learned rules + descriptors | 40.40% | 39.43% | −0.97 [−1.54, −0.51] |
| MOTIF + rules + descriptors | 45.88% | 44.79% | −1.09 [−1.65, −0.65] |

### Contrasts under the strict policy

Percentage points with 95% paired group-bootstrap intervals. "Change" is the strict contrast minus the first
run's, estimated directly as a difference of paired differences.

| Question | Strict | As first run | Change |
| --- | --- | ---: | --- |
| **Primary: what MOTIF adds to learned rules** | **+6.03 [5.23, 6.81]** | +6.30 | −0.27 [−0.64, +0.11] |
| What the rules add to MOTIF | +0.99 [0.71, 1.28] | +0.89 | +0.10 [−0.05, +0.24] |
| What ULTRA adds to learned rules | +5.25 [4.54, 5.92] | +5.68 | −0.42 [−0.83, −0.02] |
| What the rules add to ULTRA | +1.22 [0.90, 1.55] | +1.14 | +0.09 [−0.09, +0.25] |
| MOTIF against ULTRA, networks alone | +1.01 [0.65, 1.38] | +0.87 | +0.14 [−0.10, +0.37] |
| MOTIF against ULTRA, each with rules | +0.77 [0.50, 1.04] | +0.62 | +0.15 [−0.02, +0.31] |
| With descriptors: what MOTIF adds to learned rules | +5.36 [4.61, 6.21] | +5.49 | not estimated |
| What the descriptors add to learned rules | +0.80 [0.39, 1.24] | +1.01 | not estimated |
| Matched loss check: pairwise minus pointwise | +0.07 [−0.01, +0.15] | −0.01 | not estimated |

**Decision (rule unchanged from P26):** the graph network adds value. By seed: 6.11, 6.01, 5.96.

### The candidate list

| Quantity | As first run | Strict | Change |
| --- | ---: | ---: | --- |
| Hidden members that reach the list (coverage) | 64.31% | 63.35% | −0.97 [−1.41, −0.57] |
| Best possible Recall@20 given the list (ceiling) | 58.39% | 57.50% | −0.88 [−1.33, −0.49] |
| Mean list size | 113.7 | 114.8 | |

The list is identical to the first run's for 386 of the 2,984 scored queries. It holds fewer true members in
453 queries, more in 266, and the same number in 2,265.

## Interpretation

1. **The foundation result stands.** A fine-tuned graph network adds about six points to learned rules when
   held-out memberships are removed from everything the system can read.
2. **Absolute levels were about a point optimistic.** The drops are 0.8 to 1.3 points and their intervals
   exclude zero. The same is probably true of the training-fold numbers in P24 and the first stage of P25,
   which used the same setup and have not been rerun.
3. **The drop is mainly retrieval.** The ceiling falls by 0.88 points, close to the fall in each system. The
   network's advantage over the rules changes by −0.27 [−0.64, +0.11]. There is no evidence that the network
   had learned to exploit the leaked records beyond what the rules also gained from them.
4. **The strict test is the faithful one, and slightly conservative.** A scored query now sees a background
   built from four fifths of the training pathways, and nothing from its own fold. That mirrors how a
   development or reserved pathway is scored. Part of the lost point therefore reflects a smaller background,
   which any honest hold-out shares, and not only the removal of leaked records. The two cannot be separated
   with this design.
5. **The backbone remains a small lever.** MOTIF leads ULTRA by 1.01 alone and 0.77 with rules. ULTRA's
   advantage over the rules shrank slightly more than MOTIF's (−0.42 [−0.83, −0.02]).
6. **The loss check is unchanged in substance.** Changing the loss alone produced no meaningful difference
   under the matched recipe (+0.07 [−0.01, +0.15]).

## What this determines

- The strict harness is the baseline for P27a. The comparator on training folds is MOTIF + rules under the
  strict policy, 44.65%.
- P26's first-run numbers stay in the record, labelled "lenient evidence policy".
- P25's development result is not affected by this defect: development pathways' memberships were never in
  the training graph. Its training-fold stage shares the lenient setup.
- Reserved pathways stay closed.

## Checks

- **Self-test** (`results_strict/selftest.json`), passed before any strict fit. Evidence policy: with the
  deletion off the new builder reproduces the cached rows on 40 of 40 queries (list, labels, rule scores,
  frozen states of both networks); with it on, over 120 checks, no held-out record remains, no kept record
  changes, no interaction or function edge changes. Agreement with the released code: scores within 8e-6,
  layer states within 1e-5 and gradients of all trained parameters within 1.2e-6, between the project's
  implementation, a per-edge reference and the padded released forward pass, for both networks on 40 full-size
  and 40 small graphs; top 20 identical and in order on every graph. The released CPU routine without padding
  differs on 39 or 40 of 40 graphs, and a four-node graph reproduces its defect.
- **Pipeline equivalence** (`results_strict/pipeline_equivalence.json`), passed before any strict fit. With the
  deletion off, the new build, fit and score code reproduces the committed P26 hits on all 1,584 rows for
  MOTIF with fold 0 held out.
- **Independent recheck** (`recheck_strict.py`, `results_strict/independent_recheck.json`). Every contrast
  recomputed with separate averaging and a separate bootstrap agrees. The networks' hits were recomputed from
  saved scores on 17,904 rows with zero mismatches. The two primary combiner arms were refitted with a
  separately written training loop for one fold and seed with zero mismatches. With separately written masking
  code, all 14,920 saved records carry the required number of deleted pathways, and for 150 sampled records the
  saved list and rule scores equal those computed from the reduced records (147 of those lists differ from the
  first run's).

## Limits

- Training pathways with nested folds: development and selection evidence, not confirmation.
- CPU only. Agreement of the released code on a GPU has not been tested.
- The self-test's full ranking of all candidates is identical on 32 to 36 of 40 full-size graphs. The
  candidates that change places differ in score by at most 2.4e-7 and none is above rank 26.
- The combiner is trained against a background missing two folds and tested against one missing one fold.
  This applies equally to every arm.
- Intervals are not adjusted for multiple comparisons. One contrast is primary; the rest are descriptive.

## Also in this amendment

`planning/power.py` now matches the reserved design (125 pathways in 94 groups) and reports its own
calibration. The rule "the lower end of a two-sided 95% interval is above zero" has a nominal false-positive
rate of 2.5%. In simulation it is 2.7% to 4.6% (Monte Carlo error about 0.35 points), so the percentile
bootstrap is mildly liberal at these sample sizes. With 436 training groups the simulated rate is 2.7% to 3.3%.
This should be settled, for example by choosing a better-calibrated interval, before the reserved-pathway
protocol is frozen.

## Files

`AMENDMENT_1_PLAN.md`, `protocol_amendment1.json`, `p26_strict.py`, `recheck_strict.py`, `figures_strict.py`,
`results_strict/` (`decision.json`, `summary.csv`, `contrasts.csv`, `policy_comparison.csv`, `coverage.csv`,
`scores.csv.gz`, `rows_built.csv.gz`, `backbone_training.csv`, `selftest.json`, `pipeline_equivalence.json`,
`independent_recheck.json`), `figures/fig2_strict_evidence_policy.{png,svg}`.

## Corrections after review (appended 21 November 2026)

Nothing above has been edited. A review of this note found three readings that say more than the data show,
and one flaw in the power simulation.

1. **"It affected all systems alike" is too strong.** The stricter policy lowered every system's score and the
   network's advantage remained substantial. But the change in that advantage, −0.27 [−0.64, +0.11], reaches
   beyond a half-point equivalence range, and ULTRA's advantage over the rules fell by −0.42 [−0.83, −0.02].
   Correct reading: the network's advantage persisted; the effects on the different systems were not shown to
   be equal.
2. **"Most of the lost point is the short-list" is not established.** The ceiling fell by 0.88 points and
   MOTIF plus rules by 1.03, but a similar size is not an attribution: a member dropped from the list might
   never have reached the top 20, and removing background records also changes the ranking of what remains. A
   descriptive split, made after the fact, shows both at work. Averaged over seeds, MOTIF plus rules lost 542
   hits across the 2,984 scored queries. Of these, 392 fall in the 453 queries whose list lost true members and
   159 in the 2,265 queries whose list kept the same number; the 266 queries whose list gained members gave
   back 10. Learned rules alone lost 312 hits in the first group and gained in the other two. Correct reading:
   candidate selection became less favourable and coincides with most of the decline; this experiment does not
   separate its contribution from changes in ranking.
3. **"The baseline a new method must beat is 44.65%" is misleading.** The comparator is a procedure, not a
   number: MOTIF plus rules on the same queries, candidate lists, evidence policy and training splits, compared
   pair by pair. The descriptor variant (44.79%) is carried as a secondary comparator, so that an advance which
   only reproduces what degree and annotation counts provide is not counted as one.
4. **Power simulation.** Pathway effects were centred over training pathways, but the reserved design samples
   training groups by size, so the simulated "no improvement" condition had an expected gain of +0.006 to
   +0.034 points instead of zero. `planning/power.py` now removes that shift and reports both versions. With
   the null centred, the simulated false-positive rate of the rule is 2.0% to 3.8% against a nominal 2.5%
   (Monte Carlo error about 0.4 points); the 2.7% to 4.6% reported above was partly this artefact. A mild
   excess remains in some settings and is still to be settled before the reserved protocol is frozen.
