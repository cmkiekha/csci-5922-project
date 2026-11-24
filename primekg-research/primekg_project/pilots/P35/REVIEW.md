# P35: paired training, a six-view network and missing inputs. Review of a delivered pilot

Reviewed by Claude (Anthropic), 23 November 2026, for Carol Kiekhaefer. The pilot was not run by Claude.

**Source.** Planned, coded and run by another AI assistant working for Carol. It reached the repository as
eleven commits (`72a14f9` to `953bcc2`) on the branch `research/pathway-disambiguation`, made under Carol's
GitHub account on 23 November 2026, and was merged into this branch unedited. The same 26 code, plan and note
files arrived again in `P37_Repository_Package.zip`; they are byte-identical to the branch. Everything in
this folder except `REVIEW.md`, `review35.py`, `results_check/` and `figures/` is the other assistant's work.
Its own account is [RESULTS_NOTE.md](RESULTS_NOTE.md).

## In plain language

**What the pilot did.** P34b showed that a small graph network which keeps each of the five supplied
proteins' signals apart improves the answers slightly. P35 tried three ways to build on that, all on one
fold of five (132 pathways):

1. **Paired training.** Besides the usual lesson (rank true members above the rest), the network was shown
   pairs of questions. In a *switch* pair one genuine input is exchanged for a member of a different pathway,
   and the answers should change. In a *stability* pair only the wrong input is exchanged, and the answers
   should stay the same.
2. **A six-view network.** A new small network reads the five inputs six ways: all five, and each set of
   four. It then learns how much weight to give each reading. If one input is wrong, the reading that leaves
   it out should be the best one.
3. **Missing inputs.** The frozen system and the six-view network were given five, four or three genuine
   proteins and no wrong one.

**What it found.** None of the three helped. Paired training lowered Recall@20 by 0.18 points with one input
wrong. The six-view network gave all six readings almost equal weight (the largest was 16.8%, against 16.7%
for an equal share) and returned the same answers as the plain version. With inputs missing, the frozen
system stayed ahead at every input count.

**What it means for the project.** Two ideas can be set aside in their tested form: teaching by contrast
pairs, and letting a network vote over leave-one-out readings. The pilot also yields two numbers worth
keeping: each genuine input removed costs about 3.6 points of Recall@20, and the system the other assistant
rebuilt differs slightly from the project's record (see P37's review for the cause).

**How far to trust it.** Every number checked against the pilot's own tables came out exactly. The corrections
were trained on 48 or 84 pathways, against 614 in P34b, and ordinary training gained nothing in that setting
either. So the first result says paired training did not help *where there was little to build on*. The
six-view and missing-input results rest on one seed and are feasibility results.

## Figure (drawn by Claude from the pilot's per-pathway table)

![Corrections against the frozen reference](figures/fig1_corrections_against_reference.png)

*Each correction against the frozen reference. Filled markers: ordinary training. Open markers: paired
training. The pilot's own figure of its two declared comparisons is `results/comparisons.png`.*

## Objectives and design, from the plans and code

| | Paired training (primary) | Six-view network | Missing inputs |
| --- | --- | --- | --- |
| Plan | `EXPERIMENT_PLAN.md` | `SIX_VIEW_PLAN.md` | `OMISSION_PLAN.md` |
| Question | Does adding switch and stability pairs to training raise Recall@20? | Does a learned weighting over six readings beat the full reading alone? | How does recall fall as genuine inputs are removed? |
| Models | P34b's `separate` and `nongraph` corrections, unchanged | New network, 2,856 weights, width 16 | Frozen reference and the six-view fits |
| Training | 15 passes, scored at 5, 10, 15; three seeds; pair loss weight 0.25 | 5 passes, seed 11 | none |
| Data | Fold 0: groups split in two halves; train on one, test on the other (48 or 84 training pathways) | same halves | draw 20, seed 11; first four or three of the clean query's inputs |
| Reference | Fold-0 P31-B refitted by the pilot (not the project's recorded weights) | same | same |
| Declared primary | `separate`, paired minus ordinary, hard input | learned minus full | descriptive |

## Results (recomputed here from the pilot's tables)

| Recall@20, fold 0 | One input wrong | All genuine |
| --- | --- | --- |
| Frozen reference | 45.74% | 49.23% |
| Graph correction, ordinary | 45.77% | 49.41% |
| Graph correction, paired | 45.59% | 49.07% |
| Correction without graph steps, ordinary | 44.08% | 47.45% |
| Correction without graph steps, paired | 44.22% | 47.56% |

| Contrast (points) | One input wrong | All genuine |
| --- | --- | --- |
| Graph correction: paired minus ordinary (**primary**) | −0.18 [−0.38, −0.01] | −0.34 [−0.57, −0.17] |
| Without graph steps: paired minus ordinary | +0.15 [−0.04, +0.36] | +0.11 [−0.07, +0.33] |
| Graph correction, ordinary, minus frozen reference | +0.02 [−0.33, +0.30] | +0.17 [−0.18, +0.46] |
| Without graph steps, ordinary, minus frozen reference (added here) | −1.67 [−2.25, −0.98] | −1.78 [−2.55, −1.11] |
| Graph correction minus without graph steps, ordinary | +1.69 [+0.92, +2.28] | +1.96 [+1.19, +2.68] |

Primary contrast by seed: +0.02, −0.29, −0.25. By training length (5, 10, 15 passes): −0.07, −0.21, −0.26.

**Six-view network** (seed 11, five passes). Full reading 45.85% hard, 49.34% clean. Learned weighting minus
full reading: −0.015 [−0.110, +0.080] hard, −0.008 [−0.025, 0.000] clean. The learned and equal-weight
versions return the same number of hits on all 1,056 queries.

**Missing inputs** (draw 20, seed 11, 132 pathways).

| Genuine inputs supplied | Frozen reference | Six-view, learned | Removed proteins recovered (frozen / six-view) |
| --- | --- | --- | --- |
| 5 | 49.75% | 49.55% | none removed |
| 4 | 46.30% | 45.99% | 56 / 56 of 132 |
| 3 | 42.46% | 42.06% | 101 / 104 of 264 |

**Room left on fold 0** (hard input): the 256-candidate lists hold 71.61% of hidden members; perfect ordering
of those lists would give 63.45%; perfect ordering of all proteins would give 77.64%.

## What was checked, and what came out

| Check | Result |
| --- | --- |
| Package copy of the code and plans against the branch | 26 of 26 files identical. |
| Ten published contrasts and their intervals, recomputed from `results/per_pathway.csv` | Identical (largest difference 1e-15). The pilot used the project's bootstrap. |
| Six-view levels and contrasts, recomputed from `results/six_view/ordinary_predictions.csv.gz` | Identical. |
| Missing-input table, recomputed from `results/omission/predictions.csv.gz` | Identical. |
| The pilot's refitted reference against the project's recorded fold-0 system | Different weights; 112 of 3,168 hit counts differ. Cause established in [P37's review](../P37/REVIEW.md). |
| Not checked | No model was refitted here. The per-query outputs of the primary comparison and all trained weights are in `P35_Trained_Models_and_Detailed_Results.zip`, which is not in the repository. |

## Corrections and cautions

1. **The "graph advantage" of 1.4 to 2.0 points is the other arm falling, not the graph arm rising.** The
   note's table reports the graph correction minus the correction without graph steps and omits the row
   against the frozen reference. Against that reference the graph correction is level (+0.02 hard) and the
   other correction is 1.7 points lower. The note says so in one sentence; the table does not show it. The
   row is added above and drawn in the figure. Read with P34b, where both corrections were trained on 614
   pathways and neither fell below the reference, the fair inference is narrower: with very little training
   data the correction without graph steps overfits and the graph correction does not.
2. **The primary comparison had little to work with.** Ordinary training gained +0.02 points over the frozen
   reference here, against +0.18 to +0.35 in P34b. A training signal that adds nothing is a weak base for
   testing an extra loss. The result supports "paired training did not help in this small setting". It does
   not show that contrast pairs are useless at P34b's scale.
3. **Not a replication of P34b.** The plan says this. The corrections are trained on half of the held-out
   fold rather than on the four training folds, so levels and gains are not comparable with P34b's.
4. **The 49.75% in the missing-input table is not the system's five-fold clean score.** It is fold 0, one
   draw, one seed, with only the supplied proteins excluded. Its equality with P31-B's five-fold 49.75% is a
   coincidence.
5. **The six-view result is a feasibility result.** One seed, five passes, 2,856 weights. The uniform weights
   show that this network received no usable signal about which reading to prefer. They do not show that no
   network could.
6. **Plans and timing.** The eleven commits span 33 minutes (15:51 to 16:24, Denver time). The work they
   describe includes refitting the fold-0 reference, preparing the queries and 30 correction fits whose
   recorded process time alone is 1.4 hours (`results/compute.csv`, `results/six_view/compute.csv`). The
   commits were therefore written after the work, in the order the author declares. That order records
   intent. It is not evidence that each plan preceded its results, so all three parts are exploratory.
7. **Import clash.** `omission.py` imports a module named `analyse`. Inside this repository that name resolves
   to `pilots/P33/analyse.py` and the import fails. See P37's review, correction 2.

## What the result adds

- **Contrast pairs and leave-one-out voting, as tested, are not supported.** Both are entered in the
  experiment register under "tried and not supported", with the scope limits above.
- **The cost of a missing genuine input is about 3.6 points per input** on fold 0 (49.75, 46.30, 42.46).
  P37 measured the same quantity with three seeds: 45.98% with four and 42.15% with three.
- **The noise from refitting the reference is small.** Hard-input recall is 45.744% with the refitted system
  and 45.733% on record; clean-input recall is 49.233% and 49.287%.

## Still missing for P35's own record

1. `P35_Trained_Models_and_Detailed_Results.zip`: the trained corrections, the per-query outputs of the
   primary comparison, the pair results and the named table of gains and losses. `results/checks.json` counts
   41,184 primary records that are not in the repository.
2. A statement of the machine the pilot ran on. `results/environment.json` gives the software versions only.
