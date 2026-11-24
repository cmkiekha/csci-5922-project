# P27b: results

21 November 2026. Plan: `EXPERIMENT_PLAN.md`, committed before any arm was fitted.

**Read with the section "Corrections and checks after review" at the end.** Three statements below were
narrowed, one self-test criterion was corrected, and two checks of the training code were added. No number in
the tables changed.

## In plain language

**What this experiment was.** P27a showed that path evidence adds about a point when a small model uses it to
adjust the network's finished answers. P27b asked whether the evidence helps more when the network can use it
while it works. In the "inside" design the evidence is added to each candidate's own numbers before the last
two rounds of message passing, so it can also influence the candidates linked to it. In the "late" design it
only adjusts the final score. To make the comparison fair, both designs trained the network in exactly the
same way.

**Objective.** Find out whether the place where the evidence enters matters.

**What we found.**

![Declared contrasts of P27b on hard and clean input](figures/fig1_inside_or_late.png)

- **Where the evidence enters makes no measurable difference.** Inside minus late is **−0.08 points
  [−0.20, +0.05]** on hard input and +0.02 [−0.10, +0.15] on clean input. The interval is narrow: an advantage
  of even a quarter point for the inside design is ruled out.
- **The evidence still matters in both designs.** Late evidence adds +0.74 [0.48, 1.03] over the same training
  without evidence, and inside evidence adds +0.66 [0.45, 0.90]. With scrambled evidence the inside design
  gains nothing: −0.01 [−0.07, +0.05].
- **Neither jointly trained design beats the frozen P27a system.** On hard input they fall short of it by
  −0.28 [−0.49, −0.09] and −0.36 [−0.59, −0.14].
- **Training the rule scorer together with the network changes nothing by itself.** Without evidence the
  jointly trained system matches the frozen baseline: +0.01 [−0.13, +0.16].

**How to read this.** By the decision table written beforehand, the result is "no advantage for inside
evidence: keep the simpler late form", and the system carried forward is the frozen P27a system. The
hypothesis that building the evidence into the network's computation would help more was tested fairly and
not supported. That is a useful finding about architecture: for this evidence and this network, the simple
design is as good as the more complex one.

**What this does not show.** Only two layers were trainable, so evidence could spread one step. Deeper
integration was not tested. This is a comparison on training pathways and not a confirmation.

## Record

- **Experiment:** P27b, path evidence inside the graph network against path evidence added at the end.
- **Status:** Completed. 746 training pathways, the five folds each held out once, strict evidence policy,
  seeds 11, 17, 31, clue draws 20 to 23. No development or reserved pathway was read.
- **Deviation from the plan:** None.
- **Training:** 60 runs of about 22 seconds. Every arm started from the pretrained checkpoint and trained the
  last two layers and scoring head with the P18 recipe.

### Recall@20

| System | New parameters | Hard input | Clean input |
| --- | ---: | ---: | ---: |
| Frozen baseline: MOTIF + rules (reference) | | 44.65% | 48.66% |
| Frozen P27a: path evidence at the end (reference) | | 45.68% | 49.19% |
| Joint, no evidence | 97 | 44.67% | 48.56% |
| Joint, inside, scrambled (control) | 1,193 | 44.66% | 48.55% |
| Joint, late evidence (comparator) | 425 | 45.41% | 49.10% |
| Joint, inside evidence (primary) | 1,193 | 45.33% | 49.12% |

### Declared contrasts

| Contrast | Hard input | Clean input |
| --- | --- | --- |
| **Primary: inside minus late** | **−0.08 [−0.20, +0.05]** | +0.02 [−0.10, +0.15] |
| Control: inside minus scrambled | +0.67 [0.46, 0.91] | +0.57 [0.36, 0.80] |
| Late minus no evidence | +0.74 [0.48, 1.03] | +0.54 [0.31, 0.80] |
| Inside minus no evidence | +0.66 [0.45, 0.90] | +0.56 [0.34, 0.80] |
| Scrambled minus no evidence | −0.01 [−0.07, +0.05] | −0.01 [−0.07, +0.05] |
| Joint, no evidence minus frozen baseline | +0.01 [−0.13, +0.16] | −0.10 [−0.26, +0.06] |
| Joint late minus frozen P27a | −0.28 [−0.49, −0.09] | −0.08 [−0.31, +0.13] |
| Joint inside minus frozen P27a | −0.36 [−0.59, −0.14] | −0.07 [−0.31, +0.15] |

Primary by seed: −0.05, −0.19, +0.01. Of 8,952 query-and-seed rows on hard input, inside did better than late
on 1,274, worse on 1,396 and the same on 6,282.

### Decision, by the table declared in the plan

- Primary screen: not passed. The interval includes zero and lies within half a point on either side.
- **Verdict: no advantage for inside evidence. Keep the simpler late form.**
- System carried forward: neither jointly trained system beats frozen P27a, so **frozen P27a remains the best
  system.**
- The predefined extension is not triggered: the interval is narrow, not unresolved.

## Interpretation

1. **The location of the evidence is not the lever.** With matched training, adding path evidence to the
   candidates' nodes and adding it to the final score give the same result, to within about a tenth of a point.
2. **The evidence itself remains useful wherever it enters.** Correctly assigned evidence is worth about
   two thirds to three quarters of a point under joint training, and scrambled evidence nothing. This repeats
   P27a's control in a second setting.
3. **The simplest system is the best one so far.** A frozen network with a small scorer trained on held-out
   scores beats both jointly trained evidence systems on hard input by about a third of a point. Without
   evidence, joint and frozen training are equal. So joint training does not hurt the rule scorer, but the
   jointly trained evidence parts extract less than the separately trained ones. The plan named one possible
   reason in advance: a scorer trained with the network sees the network's answers to its own training
   questions. The systems also differ in the scorer's form and training schedule, so the cause is not isolated.
4. **The spreading that "inside" allows did not help.** The self-test confirmed that inside evidence reaches
   linked candidates (22 of 119 in the test query). Having that ability made no difference to recall.

## What this determines

- The system to carry toward confirmation is frozen P27a: MOTIF, the two rules, and path evidence added at
  the end by a scorer trained on held-out scores.
- An architectural claim for evidence inside the network is not supported and should not be made.
- Next by the declared sequence: the evidence-deletion test on the frozen P27a system, then planning of the
  single reserved-pathway confirmation. Whether to test deeper integration (more trainable layers) is a new
  question that needs its own justification and protocol.
- Reserved pathways stay closed.

## Checks

- **Self-test** (`results/selftest.json`), passed before any arm was fitted. New rows reproduce the saved
  strict records and the P27a evidence; every arm starts from exactly the pretrained scores; gradients reach
  every new part; one candidate's evidence moves other candidates' scores only in the inside arm.
- **Pipeline gate** (`results/pipeline_gate.json`), passed before any arm was fitted. With nothing added, the
  new rows and training loop reproduce the committed strict MOTIF hits on all 1,584 rows of fold 0, with
  identical training losses.
- **Independent recheck** (`recheck.py`, written before the results). All 16 contrasts agree; the verdict and
  the system carried forward are re-derived identically; all 71,616 hits of the jointly trained arms were
  recomputed from saved scores against labels written by earlier experiments, with zero mismatches.

## Limits

- Training pathways with held-out folds: development and selection evidence, not confirmation.
- One form of integration, two trainable layers, one step of spreading. A null here does not rule out deeper
  integration.
- The joint training was not refitted independently; it rests on the pipeline gate and the self-test.
- The inside arms have 768 more parameters than the late arm. The learning rate of the new parts (1e-3) was
  chosen in advance and not tuned; a different schedule could change the comparison with frozen P27a.
- Intervals are not adjusted for multiple comparisons. CPU only.

## Files

`EXPERIMENT_PLAN.md`, `protocol.json`, `p27b.py`, `recheck.py`, `figures.py`, `results/` (`decision.json`,
`summary.csv`, `contrasts.csv`, `scores.csv.gz`, `joint_scores.csv.gz`, `training.csv`, `selftest.json`,
`pipeline_gate.json`, `independent_recheck.json`), `figures/fig1_inside_or_late.{png,svg}`.

## Corrections and checks after review

Added 21 November 2026 after an external review of this note. The text above is left as first written.

### Three statements narrowed

1. **"The location of the evidence is not the lever" is too general.** What the experiment supports is: this
   particular way of introducing evidence into the last two graph layers did not improve ranking over adding
   it at the end. Other ways of integrating evidence were not tested.
2. **"Only two layers were trainable, so evidence could spread one step" gives the wrong reason.** The reach
   is one connection because of how the evidence enters, not because of the number of layers. It is added as
   a standing input to both trainable layers. The first layer folds it into the candidate's own state; the
   second passes that state to the candidate's neighbours. A candidate's score can therefore reflect the
   evidence of candidates directly connected to it, and no further. Evidence written into the node state
   before the first trainable layer would travel two connections with the same two layers.
3. **"This repeats P27a's control in a second setting" should not be read as independent replication.** P27a
   and P27b use the same pathways, graph, folds, clue draws and evidence tables. The agreement is consistency
   across two modelling arrangements. Independent confirmation needs the reserved pathways.

The comparison with frozen P27a does not isolate why joint training did worse. The note already says so; the
"over-trusting" explanation stays a hypothesis.

### One self-test criterion corrected

The self-test required every new tensor to receive gradient. One new tensor cannot: the final bias of the rule
scorer adds the same constant to every compared score, and a ranking loss ignores such a constant. This is
the same property already recorded for the final bias of the scoring head. The test had passed that tensor
on rounding noise (gradients of 2e-9 to 7e-9, against 2e-4 or more for the tensors that matter). The
criterion now excludes it and reports its gradient (`results/selftest.json`, rerun; still passes). This is a
correction to a check and does not touch any fitted model.

### Two checks of the added training code

The pipeline gate verifies the training loop with nothing added. It does not verify the added parts. Two
checks were added for the late and inside arms, on fold 0 and seed 11, chosen before running.

**Check 1: a free-running refit** (`refit_check.py`, `results/refit_check.json`). A second implementation,
written separately (modules, message passing edge by edge, loss, training loop, top-20 count), was trained
from the same starting point and compared with the committed result. Criteria set before running: equal hit
counts in at least 98% of rows, fold Recall@20 within 0.10 points, and inside minus late within 0.10 points.

| Arm | Rows with equal hits | Recall@20, refit | Recall@20, committed |
| --- | ---: | ---: | ---: |
| Late | 1,038 of 1,056 (98.3%) | 44.83% | 44.86% |
| Inside | 998 of 1,056 (94.5%) | 45.09% | 45.07% |

Inside minus late on this fold and seed: +0.27 refit, +0.21 committed. No hit count differed by more than
one. **The 98% criterion failed for the inside arm.** The two recall criteria passed.

**Check 2: a step-by-step comparison** (`refit_lockstep.py`, `results/refit_lockstep.json`), written to find
out why. It repeats the committed training run and, at each of the 2,436 steps, gives the second
implementation the same parameters and the same query, then compares the loss and every gradient. Rounding
cannot accumulate, because the second implementation never takes a step of its own. Criteria set before
running, all met in both arms:

| Quantity | Late | Inside | Criterion |
| --- | ---: | ---: | ---: |
| Repeated run against the committed scores | 0 | 0 | below 1e-5 |
| Largest loss difference at any step | 3.6e-7 | 6.0e-7 | below 1e-5 |
| Largest gradient difference at any step | 4.8e-7 | 8.9e-7 | below 1e-5 |
| Score difference with the final parameters | 3.8e-6 | 7.5e-6 | below 1e-4 |
| Rows with equal hits, final parameters | 1,056 of 1,056 | 1,056 of 1,056 | all |

**Reading.** The two implementations compute the same scores and the same gradients. The committed run is
exactly repeatable with its own code. The free-running refit differs because rounding differences of about
1e-7 per step grow over 2,436 optimiser steps. A likely contributor, not tested: the optimiser scales each
update by the recent size of that parameter's gradient, so a parameter whose gradient is near zero can take a
full-sized step in a direction set by rounding. Parameters that start at zero are in that position early in
training; the inside arm has 1,041 of them and the late arm 17.

**What it changes.** Nothing in the tables or the verdict. It adds one caution: an equivalent implementation
moved a fold's Recall@20 by about 0.03 points and the fold's inside-minus-late difference by 0.05 points.
Differences of a few hundredths of a point between these jointly trained systems should not be interpreted.
The primary result, −0.08 [−0.20, +0.05], and its reading (no advantage within half a point) do not rest on
differences of that size.

**Still not done.** The refit covers one fold and one seed of two arms. The other arms and folds, and the
P27a addendum, rest on the gates and on the shared code.
