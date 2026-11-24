# P34b: source preservation under matched training, with no selection

**Status: plan. Written and committed before any P34b code and before P34's last two folds were run.**

**What had been seen when this was written.** P34's interim tables for folds 0 to 2 (400 of 746 pathways):
`separate` after 15 passes, `merged` and `nongraph` after 5. Not seen: any result for folds 3 and 4; any arm
at any other training length. The design below was prompted by an external review of those interim tables
(`../P34/review_sources/`, assessed in `../P34/REVIEW_ASSESSMENT.md`).

Prepared by Claude (Anthropic) with Carol Kiekhaefer, 23 November 2026.

## In plain language

**The situation.** P34 compares a small graph network that keeps the five supplied proteins' signals separate
with the same network that merges them. Its interim result favours keeping them separate. Two things stand
between that result and a claim about architecture. The two networks were trained for different lengths (15
passes against 5), so the difference could come from longer training. And the lengths were chosen using
pathways that were later used for testing.

**The repair.** Train every model for the same 15 passes, everywhere, and record its answers after 5, 10 and
15 passes. Compare the networks at equal training. Choose nothing: the main comparison is the average over
the three lengths, and every combination of lengths is reported.

**What it will show.** Whether keeping the sources separate still helps when training is matched, and how
much P34's result depended on which lengths happened to be picked.

## Design

Everything except training length is P34: the frozen reference (P31-B), the 256 candidates, the local graph,
the three corrections (`separate`, `merged`, `nongraph`) and their weights, the loss and optimiser, hard-input
training, the nesting of training and test queries, the three test inputs (hard, clean, graph-near), 746
training pathways, five grouped folds, four input draws, three seeds. The code is P34's `fit` function,
unchanged, called for 15 passes with the test fold scored at passes 5, 10 and 15.

P34's declared models are checkpoints of these fits (`separate` at 15, `merged` at 5, `nongraph` at 5). For
folds 3 and 4 they are taken from here, which completes P34 without changing its models, lengths or
thresholds. For folds 0 to 2 they must equal P34's saved results row for row, which is a check on
determinism at full scale.

No training length is selected. There is no inner validation.

## Measures

Recall@20, macro over pathways; paired 95% percentile intervals from 5,000 resamples of overlap groups, seed
20261119 (the procedure used since P26; CAL2 not yet run).

**Primary (architectural claim under matched training).** For each pathway, each arm's recall is averaged
over the three training lengths; the contrast is `separate` minus `merged` on hard input. Supported if the
lower end of the interval is above zero.

**Secondary, declared.**
- `separate` minus `merged` at each matched length (5, 10, 15), on hard, clean and graph-near input.
- The three-by-three grid of `separate` at one length minus `merged` at another, hard input: its smallest
  and largest estimates, and how many of the nine intervals lie above zero.
- `separate` minus `nongraph`, averaged over lengths and at each matched length. An interval that includes
  zero will be reported as "no advantage shown", not as equivalence.
- Each correction minus the current system at each length, on each input.
- By seed for the primary; recovered and lost recorded members by identity at 15 passes; fitting time per arm.

| Outcome | Conclusion |
| --- | --- |
| Primary supported, and `separate` leads at each matched length | Keeping sources separate helps ordering on the local graph at equal training. P34's result did not depend on the choice of lengths. Proceed to the wider-context experiment. |
| Primary not supported, but P34's tuned contrast is positive | P34's advantage depends on training length, not shown to be architectural. |
| Grid estimates change sign | The comparison is sensitive to length; no architectural claim. |

P34b is a controlled comparison, not an adoption test. It does not choose a training length for a system.
Adoption would need nested selection and the interval procedure fixed by CAL2.

## Gates

1. **Same fits.** On a sample of training queries, a 5-pass fit by P34's code and the 5-pass checkpoint of a
   15-pass fit with test scoring in between give identical corrections.
2. **Full-scale determinism.** For folds 0 to 2, the rows at P34's declared lengths equal P34's saved rows.
   Reported as a count; any difference is investigated before P34b's results are read.
3. P34's gates (reference reproduction, masking) apply unchanged and are re-checked on every prepared query.

## Limits

- The design was written after P34's interim tables for three folds had been seen.
- The correction is trained against a reference score that is in-sample for the 457-weight scorer on training
  queries and out-of-sample on test queries. The direction of any effect is unknown; it is the same for every
  arm.
- One network size, the local candidate graph, training pathways only, intervals unadjusted for the number of
  experiments. No development or reserved pathway is read.

## Compute

About 43 minutes per fold on two cores, 3.7 hours in all, run as three jobs because of the workspace's
two-hour limit on a job.
