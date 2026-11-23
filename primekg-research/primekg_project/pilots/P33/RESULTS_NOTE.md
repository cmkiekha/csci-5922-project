# P33: learned input reliability. Results

**Completed 22 November 2026. Training pathways only, out of fold, strict rule. Not adopted.**
Plan: `EXPERIMENT_PLAN.md` (committed before the code). Gates and two corrections: `AMENDMENT_1.md` (committed
before any measurement). Prepared by Claude (Anthropic) with Carol Kiekhaefer.

## In plain language

**What we did.** We give the system five proteins and ask which other proteins belong to the same pathway. In
the hard version of the test, one of the five has been swapped for a protein that does not belong. We trained
a small model to look at the five proteins and estimate, for each, how likely it is to be genuine, and then let
the system listen to each protein in proportion to that estimate. We also measured the best that any such
scheme could do, by telling the system which protein was wrong.

**What we found.**

1. If the system is told which protein is wrong and ignores it, Recall@20 rises by 1.1 points. That is the
   whole prize. The rest of the difference between hard and clean input (2.5 points) is the cost of having
   four genuine proteins instead of five, which no reliability scheme can recover.
2. The estimator recognises substitutes well on average. It ranks a substitute below a genuine protein 93% of
   the time.
3. Using its estimates made the answers worse: by 0.3 points when one input was wrong and by 0.9 points when
   all five were genuine.

**Why.** The substitutes that are easy to recognise are the ones with no connections to the other four
proteins, and those do almost no damage: the system already gets nothing from them. The substitutes that do
damage are well connected to the pathway and look like members. And when all five proteins are genuine, the
one that looks least like the others is the most informative of the five, so discounting it is costly.
Connection to the other inputs measures how typical a protein is. It does not measure whether listening to it
helps.

**What it means for the project.** Learned reliability in this form is not adopted. The result sets a ceiling
(1.1 points) on anything that handles the wrong input, and it says what the next network should not do:
it should not be taught to trust inputs by how much they agree with each other.

## Objectives

1. Locate where in the current system the substituted input does its damage (Stage A).
2. Measure how well the substituted input can be detected from the permitted graph (Stage B).
3. Test whether weights from a learned estimator improve the final 20 answers without harming clean input
   (Stage C; the declared primary comparison).

## Figures

![Damage and detection](figures/fig1_damage_and_detection.png)

*Figure 1. Left: the gain when the wrong protein is given zero weight, everywhere or in one stage only. Each
single stage recovers more than half of the total, so the three stages carry the same damage redundantly.
Right: the estimator's output. Genuine proteins pile up near 1; substitutes are spread between 0.2 and 1.*

![Declared comparisons](figures/fig2_declared_comparisons.png)

*Figure 2. The declared comparisons against the current system. Learned weights are below zero on both inputs.
The dashed line is the clean-input limit of −0.5 points.*

![Detectability and damage](figures/fig3_detectability_and_damage.png)

*Figure 3 (exploratory). Hard queries grouped by the probability the estimator gave the substitute. Where the
estimator is confident the protein is wrong (left), ignoring it gains almost nothing. Where the estimator
believes it is genuine (right), ignoring it gains 2.8 points.*

## Results

All figures: 746 training pathways, five grouped folds, four input draws, three seeds, 256 candidates,
Recall@20 macro over pathways, paired 95% percentile intervals from 5,000 resamples of overlap groups.
The current system (`base`), recomputed through the weighted code, equals the record in 17,904 of 17,904 rows:
46.14% hard, 49.75% clean.

### Stage A: where the substituted input does its damage (hard input; upper bounds)

| Substitute given zero weight in | Recall@20 | Gain over current system | Share of the total |
| --- | --- | --- | --- |
| Rules, graph network and path evidence | 47.26% | +1.11 [+0.92, +1.34] | 100% |
| The two rules only | 47.01% | +0.87 [+0.72, +1.05] | 78% |
| The graph network only | 47.05% | +0.91 [+0.77, +1.07] | 82% |
| The path evidence only | 46.75% | +0.61 [+0.50, +0.74] | 55% |

By seed, the total is +1.16, +1.13, +1.04. With the substitute ignored by the rules, 74.0% of hidden members
are on the list instead of 72.9%. The gap between hard and clean input is 3.61 points; 1.11 of it is the
damage done by the substitute and 2.50 is the missing fifth member (47.26% against 49.75%).

P24 measured +1.88 [+1.63, +2.15] for the earlier system (original rule, union list, score combiner). The
systems differ in three ways, so the two figures are not a measured decline.

### Stage B: detection

| Measure | Value |
| --- | --- |
| Area under the ROC curve, hard queries | 0.926 |
| The lowest-probability input is the substitute | 73.8% of hard queries (chance 20%) |
| Mean probability given to a substitute | 0.61 |
| Mean probability given to a genuine input, hard queries | 0.94 |
| Mean probability given to a genuine input, clean queries | 0.93 |
| Hard queries in which the substitute is below 0.5 | 34.5% |
| Clean queries in which some input is below 0.5 | 13.0% |

### Stage C: the declared comparisons

| Arm | Hard: Recall@20 | Hard: against current | Clean: Recall@20 | Clean: against current |
| --- | --- | --- | --- | --- |
| Current system | 46.14% | | 49.75% | |
| Learned weights (primary) | 45.86% | −0.29 [−0.45, −0.14] | 48.90% | −0.85 [−1.04, −0.69] |
| Weights on the wrong inputs | 45.62% | −0.52 [−0.69, −0.36] | 49.70% | −0.05 [−0.16, +0.05] |
| Remove the least likely input if below 0.5 | 46.13% | −0.01 [−0.13, +0.10] | 49.37% | −0.39 [−0.52, −0.28] |

| Secondary contrast | Hard | Clean |
| --- | --- | --- |
| Learned minus weights on the wrong inputs | +0.24 [+0.03, +0.43] | −0.80 [−1.02, −0.61] |
| Learned minus removal | −0.28 [−0.43, −0.14] | −0.47 [−0.61, −0.34] |

Learned minus current by seed: −0.30, −0.21, −0.36 on hard input; −0.84, −0.79, −0.93 on clean input. By
input draw: −0.33, −0.15, −0.46, −0.21 on hard input. By identity, on hard input the learned weights keep
78,869 of the current system's 82,025 recorded-member hits, lose 3,156 and gain 2,951 (net −205); on clean
input they lose 3,041 and gain 1,757 (net −1,284).

### Exploratory breakdown (not declared; `results/exploratory_breakdown.json`)

Per-query averages over three seeds, in points; not the pathway macro.

| Probability given to the substitute | Hard queries | Gain from ignoring it (oracle) | Learned weights against current |
| --- | --- | --- | --- |
| 0 to 0.25 | 80 | +0.09 | −0.02 |
| 0.25 to 0.5 | 948 | +0.36 | −0.25 |
| 0.5 to 0.75 | 1,069 | +1.02 | −0.04 |
| 0.75 to 0.9 | 554 | +1.74 | −0.44 |
| 0.9 to 1 | 333 | +2.77 | −0.98 |

| What the removal rule did | Queries | Change against current |
| --- | --- | --- |
| Hard: removed the substitute | 1,005 (33.7%) | +0.34 |
| Hard: removed a genuine input | 133 (4.5%) | −2.73 |
| Hard: removed nothing | 1,846 (61.9%) | 0 |
| Clean: removed a genuine input | 388 (13.0%) | −2.97 |
| Clean: removed nothing | 2,596 (87.0%) | 0 |

On hard input the removal rule was right in 88.3% of its removals and needed 89.0% to break even. On clean
queries in which the least likely input was below 0.5, the learned weights cost 2.30 points and the same
weights moved to other inputs cost 0.24.

## Interpretation and inference

1. **The prize is 1.1 points, and it is available at any one stage.** Ignoring the substitute in the graph
   network alone recovers 82% of what ignoring it everywhere does. The stages do not add: each already
   compensates for much of the damage once another is corrected. A mechanism for the wrong input therefore
   needs to act in one place only.
2. **Most of the hard-input penalty is lost information, not misinformation.** 2.5 of the 3.6 points
   separating hard from clean input remain after the substitute is ignored perfectly.
3. **Detection is good on average and poor where it matters.** The estimator separates substitutes from
   genuine inputs with an area under the curve of 0.93. But the substitutes it catches are nearly harmless
   (+0.09 to +0.36 points if ignored), and the ones it passes as genuine are the damaging ones (+2.77). The
   likely reason, which the breakdown supports but does not test directly: a
   substitute with no recorded connection to the other four contributes almost nothing to the vote, the walk,
   the network's messages or the path counts, so the system already ignores it. A substitute that happens to
   be connected to the pathway's neighbourhood pulls the ranking toward its own neighbours and cannot be told
   from a member by connectivity.
4. **Among genuine inputs, the least typical is the most valuable.** On clean input, correctly assigned
   weights cost 0.85 points and the same weights on other inputs cost 0.05. The doubted protein is the one
   that reaches parts of the pathway the other four do not. This repeats P25's exploratory observation with a
   learned, soft weight and a control.
5. **The frozen system can use weights; the weights were the problem.** The oracle arms gain, and removal
   gains when it removes the substitute. This is not a case of a frozen network failing outside its training
   conditions.
6. **Inference for the next network.** "Is this input genuine?" is the wrong training target. The useful
   question is "does listening to this input improve the ranking?", and only the ranking objective can teach
   that. A network that keeps the five sources separate (the P32 proposal) should learn how to combine them
   from the ranking loss, with no genuineness label and no pressure toward agreement among sources.
7. **The random substitute understates the problem.** A realistic mistake, such as a protein from a related
   pathway, would be better connected: more damaging and harder to detect. The current hard input averages
   over many harmless substitutes.

## Decision

By the declared table: the primary comparison fails (the interval lies below zero) and the clean safeguard
fails. `oracle_all` shows room (+1.11). Detection is strong overall and weak for the substitutes that do
damage, so the limit is detection, not the frozen system. **Learned input reliability in this form is not
adopted.** Stage D is not proposed in its declared form: its condition was that the frozen system could not use
the weights, and it can.

## Checks

- Plan committed before code (`bb311f5`); code, gates and amendment committed before any measurement
  (`edade65`).
- Gates: weight 1 reproduces the record on 3,168 of 3,168 rows before the run and 17,904 of 17,904 in it;
  oracle weights equal a four-input query exactly; masking asserted on every query; order invariance holds to
  rounding (amendment 1 documents a tolerance that was set too tightly and why).
- The list coverage and ceiling computed here for the current system (72.92%, 63.68%) equal P31's.

## Limits

- Nothing was retrained. Weights were used exactly as declared, with no threshold or sharpening; a tuned
  transformation of the probabilities was not tried and would be a new hypothesis.
- The estimator sees connections among the five inputs and their leave-one-out vote. Other features were not
  tested.
- The breakdown by probability band was not declared. It explains the declared result; it is not a second
  test.
- The substitute is random among proteins with similar interaction and annotation counts.
- Training pathways only; intervals are not adjusted for the number of experiments on these pathways (CAL1).
  No development or reserved pathway was scored.

## What follows

1. P32 proceeds as the next architectural experiment, with this constraint on its design: source combination
   learned from the ranking loss only.
2. A realistic-substitute input is worth declaring as an additional test condition before P32 is scored.
3. No further work on connectivity-based input weighting.
