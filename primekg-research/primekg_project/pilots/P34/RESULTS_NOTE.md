# P34: a small trained graph network that keeps the five inputs' signals separate. Results

**Completed 23 November 2026. Training pathways only, out of fold, strict rule. Not adopted; the controlled
follow-up is P34b.** Plan: `EXPERIMENT_PLAN.md` (committed before the code). External review of the interim
results and its assessment: `review_sources/`, `REVIEW_ASSESSMENT.md`. Prepared by Claude (Anthropic) with
Carol Kiekhaefer.

## In plain language

**What we did.** The current system orders 256 candidate proteins. Its graph network treats the five supplied
proteins as one combined question. We added a small network, trained from scratch, in which each of the five
sends its own signal through the connections among the candidates; what arrives at each candidate adjusts
that candidate's score. We compared it with the same network when the five signals are merged into one at
the start, and with a model of the same size that has no graph.

**What we found.**

1. The separate-signal network scored highest: 46.49% against 46.14% for the current system when one input
   is wrong, a gain of a third of a point. It scored 0.23 points above the merged network.
2. When all five inputs were genuine it made no measurable difference (+0.05).
3. The merged network and the no-graph model each gained about a tenth of a point, with intervals that reach
   zero.
4. A substitute that interacts with the member it replaces turned out to cost less than a random substitute,
   not more, although it is harder to detect.

**How far to trust it.** By the rule written in advance, the result passes. Two flaws in the design, found by
an external reviewer, mean it is not yet evidence about architecture. The separate network was trained three
times as long as the merged one, so the difference could come from training length. And the training lengths
were chosen using pathways that were later used for testing. P34b repeats the comparison with equal training
and no choice of length.

## Objectives

1. Test whether a trained graph correction improves the ordering of a fixed candidate list.
2. Test whether keeping the five sources separate during propagation matters (`separate` against `merged`).
3. Test whether a graph is needed at all (`separate` against `nongraph`).
4. Measure the current system on a graph-near substitute.

## Figures

![Declared comparisons](figures/fig1_declared_comparisons.png)

*Figure 1. Top row: the architectural contrast as P34 declared it. Below: each correction against the frozen
current system on the three inputs. The dashed line is the clean-input limit.*

![Three inputs](figures/fig2_three_inputs.png)

*Figure 2. The current system on three inputs. The four genuine proteins are identical in the last two bars.*

## Results

746 training pathways, five grouped folds, four input draws, three seeds, 256 candidates, Recall@20 macro
over pathways, paired 95% percentile intervals from 5,000 resamples of overlap groups. The reference
recomputed here equals the record in 17,904 of 17,904 rows. Training lengths as selected: 15 passes for
`separate`, 5 for `merged`, 5 for `nongraph`. Weights: 23,745, 23,745 and 24,033.

| Recall@20 | One input wrong | All genuine | Graph-near substitute |
| --- | --- | --- | --- |
| Current system | 46.14% | 49.75% | 46.56% |
| `separate` | 46.49% | 49.81% | 46.77% |
| `merged` | 46.25% | 49.74% | 46.73% |
| `nongraph` | 46.28% | 49.72% | 46.67% |

| Contrast (points) | One input wrong | All genuine | Graph-near substitute |
| --- | --- | --- | --- |
| `separate` minus `merged` (declared architectural claim) | +0.23 [+0.10, +0.38] | +0.07 [−0.09, +0.24] | +0.04 [−0.10, +0.17] |
| `separate` minus current system | +0.34 [+0.18, +0.51] | +0.05 [−0.15, +0.27] | +0.21 [+0.02, +0.39] |
| `merged` minus current system | +0.11 [−0.00, +0.22] | −0.01 [−0.14, +0.12] | +0.17 [+0.04, +0.30] |
| `nongraph` minus current system | +0.14 [−0.12, +0.38] | −0.04 [−0.33, +0.27] | +0.11 [−0.15, +0.37] |
| `separate` minus `nongraph` | +0.21 [−0.01, +0.43] | +0.09 [−0.13, +0.32] | +0.10 [−0.14, +0.33] |

By seed, one input wrong: `separate` minus `merged` +0.33, +0.18, +0.19; `separate` minus current system
+0.42, +0.26, +0.36. By identity, `separate` keeps 78,121 of the current system's 82,025 recorded-member hits,
loses 3,904 and gains 4,670 (net +766). Mean fitting time on one core: `separate` 925 s, `merged` 116 s,
`nongraph` 55 s.

### The graph-near substitute

| Current system, same pathways | Difference in Recall@20 |
| --- | --- |
| Graph-near substitute minus random substitute | +0.42 [+0.17, +0.69] |
| All genuine minus random substitute | +3.61 [+3.06, +4.24] |
| All genuine minus graph-near substitute | +3.19 [+2.75, +3.71] |

| P33's estimator, refitted identically | Random substitute (P33) | Graph-near substitute |
| --- | --- | --- |
| Area under the ROC curve | 0.926 | 0.782 |
| Lowest-scored input is the substitute | 73.8% | 50.1% |
| Mean probability given to the substitute | 0.61 | 0.79 |

The near substitute could be drawn for 2,919 of 2,984 queries; the other 65 used the standard substitute and
are included in the recall figures and excluded from the detection figures.

## Interpretation and inference

1. **As tuned, the separate-signal correction adds a third of a point when one input is wrong.** The gain is
   present for each seed. It is small: of the same order as keeping path counts by source in P27a (+0.26) and
   smaller than the wider list (+0.46).
2. **The gain is specific to a wrong input.** On clean input every correction is within a tenth of a point
   of the current system. One reading is that separate signals let the network give less weight, candidate by
   candidate, to a source that points elsewhere, which a merged signal cannot do. P34 does not test that
   reading.
3. **No advantage over the no-graph model is shown.** `separate` minus `nongraph` is +0.21 with an interval
   from −0.01 to +0.43. That is not evidence that the two are equivalent, and not evidence that message
   passing is what helps.
4. **The declared architectural contrast is confounded.** `separate` was trained for 15 passes and `merged`
   for 5, on a validation margin of 0.009 points, and the lengths were selected on folds 1 to 4, which were
   then tested. The contrast compares two tuned procedures. P34b removes both problems.
5. **A graph-near substitute is not a harder input for this system.** It costs 0.42 points less than a random
   one, although the estimator detects it far less well. A protein that interacts with a pathway member often
   carries real information about that pathway, so it may act partly as a genuine input. That explanation is
   untested. The inference drawn from P33's breakdown, that connected substitutes are the damaging ones, does
   not hold for substitutes chosen this way.

## Decision

By the rule declared in the plan: the architectural claim is supported (lower end +0.10) and the system
conditions pass (hard input lower end +0.18; clean input lower end −0.15, above the −0.5 limit).

**Not acted on.** The correction is not adopted and the architectural claim is not made, because of the two
design flaws in point 4. P34 is exploratory evidence that source separation may help. P34b is the controlled
comparison; adoption would in addition need nested selection of training length and the interval procedure
fixed by CAL2.

## Checks

- Plan committed before code; code and gates before any selection; selection before the outer run.
- Gates passed: zero correction equals the record (17,904 of 17,904 rows in the full run); order invariance
  (largest change 9e-08); gradients reach the layers; masking asserted on every query; near substitutes valid.
- **Two sittings.** Folds 0 to 2 were run on 22 to 23 November and the job was stopped by a two-hour limit.
  Folds 3 and 4 were completed the next day as checkpoints of P34b's fits, which use P34's `fit` function
  unchanged; a gate showed the 5-pass checkpoint is bit-identical to a 5-pass fit, and P34b re-derives folds
  0 to 2 as a check at full scale (`../P34b/results/gate2_equal_to_p34.csv`). The interim tables for three
  folds are kept in `results/interim_3_of_5_folds/`; on hard input the main contrasts moved by at
  most 0.02 points with the last two folds; on clean input `separate` minus the current system fell from
  +0.23 to +0.05.
- The analysis now refuses to write a decision from incomplete folds.

## Corrections to the plan

- "No outer fold is read for this choice" was wrong: true only for fold 0.
- The decision table's "the gain comes from more trained capacity" is too strong for a contrast whose
  interval includes zero.
- "The correction may be slightly conservative" is not established; the direction is unknown.
- The compute estimate (under three hours) was low; the full run takes about three hours and ten minutes.

## Limits

- One network size on the candidates' local graph; ordering only; training pathways only.
- The correction is trained against a reference score that is in-sample for the 457-weight scorer on training
  queries.
- Intervals are not adjusted for the number of experiments on these pathways. No development or reserved
  pathway was read.
