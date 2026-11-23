# CAL1 results: the reported interval is slightly narrow; the pass rule behaves as intended

Written 22 November 2026 by Claude (Anthropic) for Carol Kiekhaefer. Plan: `PLAN.md`, committed before any
number was computed. No model was fitted and no development or reserved pathway was read.

## In plain language

**The question.** Every comparison in this project comes with a "95% interval". Does that interval contain
the true value 95 times in 100?

**How it was checked.** The 746 training pathways were treated as a whole population in which the truth is
known. From it 4,000 pretend studies were drawn for each of five comparisons, the interval was computed in
each exactly as we compute it in practice, and we counted how often it contained the truth.

**What we found.**

1. **The interval is a little too narrow.** It contained the truth 92.4% to 94.8% of the time, against a
   target of 95%.
2. **The shortfall is at the upper end.** The upper end fell below the truth 2.7% to 5.3% of the time
   (target 2.5%). The lower end rose above the truth 2.1% to 3.2% of the time (target 2.5%).
3. **So the rule we use to adopt a change behaves about as intended.** That rule asks whether the lower end
   is above zero. Its false-pass rate is at most about 3% where 2.5% was intended.
4. **None of the three alternative methods was better.** By the rule declared in advance, no method
   qualified.

![Figure 1](figures/fig1_calibration.png)

**Figure 1.** Left: how often the interval contains the true value, for the method used so far (blue) and
for the same method at a nominal 98% (orange). Right: how often the lower end lies above the true value.

## Results

Percentile interval at nominal 95%, the method used in every experiment so far (`results/calibration.csv`).

| Comparison | Estimate (points) | Contains the truth | Lower end above truth | Upper end below truth |
| --- | --- | --- | --- | --- |
| Network over learned rules (P26, strict) | +6.03 | 94.3% | 2.2% | 3.5% |
| Path evidence (P27a) | +1.03 | 93.4% | 3.2% | 3.4% |
| Wider list, hard input (P31) | +0.46 | 94.8% | 2.1% | 3.2% |
| Wider list, clean input (P31) | +0.57 | 92.4% | 2.3% | 5.3% |
| Refitted scorer (P31) | −0.01 | 94.5% | 2.9% | 2.7% |

Monte Carlo error of each percentage is about 0.35 points.

Worst case over the five comparisons, by method:

| Method | Lowest coverage | Highest lower-end error | Qualifies (at least 94.0% and at most 3.5%) |
| --- | --- | --- | --- |
| Percentile (used so far) | 92.4% | 3.2% | No |
| t with a group standard error | 93.2% | 2.3% | No |
| Basic (reflected percentile) | 91.6% | 2.9% | No |
| Bootstrap-t | 89.5% | 3.3% | No |

## Decision under the declared rule

No method qualifies, so the plan's fallback applies: a wider nominal level for the percentile interval
(`results/wider_levels.csv`). Lowest coverage over the five comparisons:

| Nominal level | 95% | 96% | 97% | 98% |
| --- | --- | --- | --- | --- |
| Lowest coverage | 92.7% | 93.8% | 95.0% | 96.3% |

The 95% column reads 92.7% here and 92.4% above because this table places the truth by its rank among the
resampled means and the table above uses interpolated percentiles.

**Proposal for P32 and for the reserved-pathway confirmation, to be fixed before either is scored:**

- Report two-sided intervals from the percentile method at a **nominal 98%**, described as "at least 95%
  coverage on five earlier comparisons". At nominal 97% the lowest coverage is 94.98%, which is 95% within
  Monte Carlo error; 98% leaves a margin.
- Keep the adoption rule as it has been used: the lower end of the nominal 95% interval above zero. Its
  one-sided error measured here is 2.1% to 3.2%.

## Interpretation

- Results already reported do not change. Their intervals should be read as roughly 93% to 95% intervals.
- No adoption decision since P26 rested on an upper end. The two adopted changes (path evidence, the wider
  list) passed on their lower ends, where the method is close to nominal. The narrowest case was the P31
  wider list on hard input, lower end +0.24.
- The shortfall is larger at the upper end than at the lower end. The calibration does not identify the
  cause; a right-skewed distribution of pathway differences is one candidate. (Corrected 22 November 2026
  after external review. An earlier version attributed the shortfall to "a symmetric interval"; percentile
  intervals need not be symmetric.)

## Limits

- This measures error from which pathways are in the study. Clue draws and seeds are averaged within a
  pathway and not resampled.
- It does not address the number of experiments already run on these pathways. Only the reserved pathways
  can do that.
- The pretend population is the 746 pathways themselves. Heavier tails in the real population would lower
  coverage further.
- One random seed; each number was computed once.
