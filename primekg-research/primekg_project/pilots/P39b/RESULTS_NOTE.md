# P39b results: the candidate-message network on five folds

Run by Claude on 23 November 2026 under `EXPERIMENT_PLAN.md`, which was committed before any code was run
(commit `4bc1968`; runner `3d416f3`). Training pathways only; development and reserved pathways not read.

## In plain language

**The experiment.** The current system scores each of the 256 candidate proteins on its own. An external
pilot (P39) added a small network that lets each candidate read its closest fellow candidates along three
biological relations, and reported a gain on one fold; a second pilot (P40) repeated it on another fold.
P39b ran that network, unchanged, on all five folds against the project's recorded system, together with two
versions that differ only in the neighbour lists: one trained with the messages switched off, one trained
with each candidate's neighbours drawn at random.

**The objectives, declared in advance.** Does the gain hold on five folds? Does it need the messages? Does
it need the neighbours to be the real ones?

**What it found.** Yes to all three, at about half the size the pilots suggested. With one input wrong the
network gains 0.36 points of Recall@20 over the current system [+0.16, +0.58]. Trained without messages it
gains 0.05; with random neighbours 0.09. With all inputs genuine no gain over the current system is shown.

**Why it is smaller than the pilots' 0.7.** The two folds the pilots happened to test are the two most
favourable of the five (+0.73 and +0.80). The other three give +0.11 to +0.27.

**What it means.** A change inside the network, isolated to messages along recorded biological relations,
improves the system when one input is wrong. It is the second such isolated effect in the project, after
keeping the supplied proteins' signals separate (P34b, +0.13), and the larger of the two. The recorded
current system is not changed by this experiment: the reference used one of its three seeds.

**How far to trust it.** All three gates passed, including an exact match of the frozen scores to the
project's record. The comparisons and the decision rule were fixed beforehand. Nothing here is confirmed on
untouched pathways.

## Figures

![Five folds](figures/fig1_messages_five_folds.png)

*Figure 1. Each version of the network against the current system.*

![By fold](figures/fig2_by_fold.png)

*Figure 2. The network with real messages against the current system, fold by fold.*

## Results

746 pathways in 436 overlap groups, five outer folds, draws 20 to 23, three ranker seeds, reference seed 11.

| Recall@20 | One input wrong | All genuine |
| --- | --- | --- |
| Current system (recorded, seed 11) | 46.18% | 49.85% |
| Network with real messages | 46.54% | 49.95% |
| Same network, trained with messages off | 46.23% | 49.73% |
| Same network, trained with random neighbours | 46.27% | 49.76% |

| Declared comparison (points) | One input wrong | All genuine | Reading under the plan |
| --- | --- | --- | --- |
| **Primary:** real messages minus current system | +0.36 [+0.16, +0.58] | +0.10 [−0.11, +0.32] | Supported |
| **Secondary 1:** real messages minus messages off | +0.31 [+0.15, +0.48] | +0.22 [+0.07, +0.37] | Attributed to messages |
| **Secondary 2:** real messages minus random neighbours | +0.28 [+0.13, +0.43] | +0.19 [+0.04, +0.34] | Attributed to the biological relations |

| Descriptive (points) | One input wrong | All genuine |
| --- | --- | --- |
| Messages off minus current system | +0.05 [−0.12, +0.22] | −0.13 [−0.30, +0.06] |
| Random neighbours minus current system | +0.09 [−0.09, +0.27] | −0.10 [−0.30, +0.12] |
| Real-message network scored with messages off at test, minus current system | −0.25 [−0.57, +0.06] | −0.35 [−0.68, −0.01] |

Primary comparison by ranker seed, one input wrong: +0.47, +0.27, +0.36. The real-message network recovers
more members than the current system in 365 pathways, the same number in 146 and fewer in 235.

| Fold (pathways) | Real minus current | Messages off minus current | Random minus current |
| --- | --- | --- | --- |
| 0 (132) | +0.27 | −0.12 | −0.08 |
| 1 (150) | +0.12 | +0.02 | +0.05 |
| 2 (118), tested by P39 | +0.73 | +0.62 | +0.61 |
| 3 (136), tested by P40 | +0.80 | +0.04 | +0.19 |
| 4 (210) | +0.11 | −0.14 | −0.14 |

With four and with three genuine inputs (one draw): real minus current +0.23 [−0.08, +0.55] and +0.19
[−0.09, +0.48].

## Gates

| Gate | Result |
| --- | --- |
| 1. This pilot's training function against the delivered `joint39.fit`, same rows, 15 passes | Identical weights (largest difference 0.0). |
| 2. Frozen "current system" hit counts against the project's recorded seed-11 rows | 5,968 of 5,968 equal. |
| 3. Complete folds | 746 pathways, 8 hard-and-clean queries each, three seeds per arm. |

## Cautions

1. **One reference seed.** The result is about the seed-11 system (46.18% and 49.85%, against 46.14% and
   49.75% for three seeds). The plan declared this.
2. **About half the pilots' estimate.** P39 and P40 each reported one fold; those folds are the two largest
   of five here. A single-fold estimate should be read with that in mind.
3. **The attribution to messages is a pooled result.** On fold 2 the network trained without messages gains
   as much as the one with them (+0.62 against +0.73). On fold 3 it gains nothing (+0.04 against +0.80).
   Per-fold intervals are wide (Figure 2), so fold-level differences should not be interpreted.
4. **Switching messages off in a trained model overstates their role.** The real-message network scored with
   messages off falls 0.62 points [+0.34, +0.91]; a network trained without them is 0.31 points lower. The
   review of P39 used the first kind of check and said so. This run supplies the second.
5. **No gain is shown with all inputs genuine,** though the lower end (−0.11) is inside the declared
   tolerance of −0.5 and the network stays above both controls.
6. **Three comparisons were declared.** Intervals are not adjusted across the project's other experiments.

## What was run, and one change after the first analysis

P39's model, input construction and training loop, unedited (`../P39/received/code/`); the package's own
fine-tuning for ten new three-fold networks; the delivered code for ten two-fold scorers; recorded networks
and scorers for everything else. About two hours on two cores: 45 minutes for the networks, 30 for the
scorers, 9 per outer fold. Inputs were deleted after each fold was scored; per-query results and the 45
ranker networks are kept in `results/`.

The analysis was run twice. The second run changed only the number of decimals stored in `contrasts.csv`
(four in place of three), after the primary estimate fell on a rounding boundary (0.3648).

## Next

1. Decide whether to adopt the network into the current system. That needs the three reference seeds.
2. Test it together with P34b's separate signals: both are changes inside a network, measured separately.
3. The one evaluation on the development pathways, under a rule declared in advance, is still outstanding.
