# P34b: source preservation under matched training, with no selection. Results

**Completed 23 November 2026. Training pathways only, out of fold, strict rule. A controlled comparison, not
an adoption test.** Plan: `EXPERIMENT_PLAN.md`, committed before any P34b code and before P34's last two folds
were run. Prepared by Claude (Anthropic) with Carol Kiekhaefer.

## In plain language

**What we did.** P34 found that a small graph network scored a little higher when each of the five supplied
proteins sent its own signal than when the five were merged into one. A reviewer pointed out that the two
networks had been trained for different lengths, chosen in a way that used test pathways. Here every model
was trained for the same 15 passes, in every fold, and its answers were recorded after 5, 10 and 15 passes.
Nothing was chosen. The main number is the average over the three lengths.

**What we found.**

1. At equal training, keeping the signals separate still helps when one input is wrong: +0.13 points
   [+0.05, +0.21]. This is the project's first positive result for a change to network architecture with
   training length, weight count and candidate list held equal.
2. The effect is about half of what P34 reported (+0.23). P34's pair of training lengths was the most
   favourable of the nine possible pairs.
3. The advantage grows with training: +0.07 after 5 passes, +0.14 after 10, +0.20 after 15. The separate
   network was still improving when training stopped; the merged one had levelled off.
4. When all five inputs are genuine, no difference is shown (+0.07 [−0.03, +0.17]).
5. No advantage over the no-graph model is shown at any training length.

**What it means.** Keeping track of which supplied protein a signal came from is a real, small advantage for
ordering candidates when one input is wrong. It is an eighth of a point on a score of 46. It is evidence for
the design idea, not a reason to change the system.

## Objectives

1. Compare `separate` with `merged` at equal training, with no selection of training length.
2. Show how much P34's result depended on the lengths that were chosen.
3. Re-examine `separate` against `nongraph` at equal training.

## Figures

![Recall by training length](figures/fig1_recall_by_training_length.png)

*Figure 1. Recall@20 on the held-out folds after 5, 10 and 15 passes. Each panel spans 0.6 points. With one
input wrong (left) the separate network rises throughout; the merged network is flat after 10 passes; the
no-graph model falls back.*

![Matched training](figures/fig2_matched_training.png)

*Figure 2. Separate minus merged at equal training. Left: one input wrong. Right: all inputs genuine.*

![All length pairs](figures/fig3_all_length_pairs.png)

*Figure 3. Separate minus merged for every pair of training lengths, one input wrong. All nine are positive.
The outlined cell is the pair P34 used; it is the largest.*

## Results

746 training pathways, five grouped folds, four input draws, three seeds, 256 candidates, Recall@20 macro
over pathways, paired 95% percentile intervals from 5,000 resamples of overlap groups. Models, weights, loss,
optimiser and data are P34's; the fitting code is P34's `fit`, unchanged.

| Recall@20, one input wrong | After 5 passes | After 10 | After 15 |
| --- | --- | --- | --- |
| Current system | 46.14% | 46.14% | 46.14% |
| `separate` | 46.32% | 46.43% | 46.49% |
| `merged` | 46.25% | 46.30% | 46.29% |
| `nongraph` | 46.28% | 46.32% | 46.18% |

| `separate` minus `merged` (points) | One input wrong | All genuine | Graph-near substitute |
| --- | --- | --- | --- |
| **Mean of the three lengths (primary)** | **+0.13 [+0.05, +0.21]** | +0.07 [−0.03, +0.17] | +0.07 [−0.02, +0.16] |
| After 5 passes | +0.07 [−0.01, +0.15] | +0.03 [−0.06, +0.11] | −0.01 [−0.09, +0.08] |
| After 10 passes | +0.14 [+0.03, +0.23] | +0.10 [−0.02, +0.22] | +0.16 [+0.05, +0.26] |
| After 15 passes | +0.20 [+0.08, +0.32] | +0.07 [−0.08, +0.23] | +0.07 [−0.05, +0.19] |

Primary by seed: +0.25, +0.06, +0.09.

**Every pair of lengths, one input wrong.** All nine estimates are positive, from +0.02 (`separate` after 5
against `merged` after 10) to +0.23 (`separate` after 15 against `merged` after 5, the pair P34 used). Six of
the nine intervals lie above zero: all those with `separate` trained for 10 or 15 passes. The three with
`separate` trained for 5 passes include zero.

| `separate` minus `nongraph`, one input wrong | Estimate |
| --- | --- |
| Mean of the three lengths | +0.15 [−0.11, +0.44] |
| After 5, 10, 15 passes | +0.04 [−0.18, +0.29]; +0.11 [−0.16, +0.41]; +0.30 [−0.03, +0.64] |

| Against the current system (points) | After 5 | After 10 | After 15 |
| --- | --- | --- | --- |
| `separate`, one input wrong | +0.18 [+0.07, +0.28] | +0.29 [+0.15, +0.43] | +0.34 [+0.18, +0.51] |
| `separate`, all genuine | +0.02 [−0.11, +0.15] | +0.06 [−0.12, +0.25] | +0.05 [−0.15, +0.27] |
| `separate`, graph-near substitute | +0.16 [+0.05, +0.28] | +0.30 [+0.13, +0.47] | +0.21 [+0.02, +0.39] |
| `merged`, one input wrong | +0.11 [−0.00, +0.22] | +0.16 [+0.03, +0.28] | +0.15 [−0.00, +0.30] |
| `nongraph`, one input wrong | +0.14 [−0.12, +0.38] | +0.18 [−0.14, +0.48] | +0.04 [−0.35, +0.43] |
| `nongraph`, all genuine | −0.04 [−0.33, +0.27] | −0.03 [−0.38, +0.34] | −0.13 [−0.55, +0.35] |

Mean time for one 15-pass fit on one core, including three scorings of the test fold: `separate` 874 s,
`merged` 306 s, `nongraph` 145 s. Five signals cost 2.9 times one.

## Interpretation and inference

1. **Source preservation has an isolated, small effect.** The two networks have the same weights, the same
   training, the same data and the same candidates, and differ only in whether the five inputs' signals are
   kept apart. The separate network leads by +0.13 points on hard input, with the interval above zero, with
   every seed positive, and with every one of the nine length pairs positive.
2. **P34 overstated the size, not the direction.** Its tuned contrast (+0.23) used the longest training for
   one network and the shortest for the other. The matched average is 57% of that.
3. **The advantage needs training to appear, and had not stopped growing.** After 5 passes it cannot be told
   from zero; by 15 it is +0.20. The separate network's recall was still rising at 15 passes. Whether longer
   training widens the gap, or the merged network catches up, is not known; P34b did not test beyond 15.
4. **It is specific to a wrong input.** With five genuine inputs no difference is shown. This fits the
   reading that separate signals let the network give less weight, candidate by candidate, to a source that
   points elsewhere. P34b does not test that reading directly.
5. **The graph is not shown to be necessary.** `separate` minus `nongraph` has an interval from −0.11 to
   +0.44. That is not evidence of equivalence: the no-graph model's results vary widely across pathways, so
   this comparison has much less power than the comparison with `merged`. What P34b isolates is the value of
   keeping sources apart inside a graph network, not the value of the graph network over path counts.
6. **Strength of the evidence.** The lower end of the primary interval is +0.05. CAL1 found these intervals
   slightly narrow, and they are not adjusted for the number of experiments on these pathways. The pattern
   (nine of nine pairs positive, three of three seeds, rising with training) is what makes the result
   credible; the single interval alone would be borderline.

## Decision

By the plan's table: the primary is supported, and `separate` leads at each matched length in its estimate
(the interval at 5 passes includes zero). The direction of P34's result did not depend on the choice of
lengths; its size did. **Conclusion: keeping sources separate helps ordering on the local candidate graph at
equal training, by about an eighth of a point on hard input.** No system change follows: P34b selects no
training length and is not an adoption test.

## Checks

- Plan committed before code and before P34's last two folds; code and gate before any fold.
- Gate 1: the 5-pass checkpoint of a 15-pass fit is bit-identical to a 5-pass fit, for all three arms.
- Gate 2: for folds 0 to 2, the rows at P34's declared lengths equal P34's saved rows in 43,200 of 43,200
  cases. The fits are deterministic at full scale.
- The reference recomputed in every fold equals the record (17,904 of 17,904 rows, in P34's check).

## Limits

- The design was written after P34's interim tables for three folds had been seen (`separate` after 15,
  `merged` and `nongraph` after 5). Everything else in the tables above was unseen.
- One network size; the candidates' local graph; ordering only; training stops at 15 passes.
- The correction is trained against a reference score that is in-sample for the 457-weight scorer on
  training queries. The direction of any effect is unknown and is the same for every arm.
- Training pathways only. No development or reserved pathway was read.

## What follows

1. **Wider context at fixed outputs.** Let signals travel through permitted proteins outside the 256
   candidates while the 256 outputs stay fixed, with `separate` against `merged` at matched training. This
   separates seeing more connections from considering more answers, and is the step between this pilot and
   P32. It also extends training beyond 15 passes at declared lengths. The graphs are larger, so it needs
   more than this two-core workspace.
2. **Adoption, if wanted later,** needs training length selected inside each outer training partition and the
   interval procedure fixed by CAL2.
