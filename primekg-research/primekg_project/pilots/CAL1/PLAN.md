# CAL1: is the 95% interval we report a 95% interval?

Written 22 November 2026 by Claude (Anthropic) for Carol Kiekhaefer, before any calibration number was computed.
No model is fitted and no development or reserved pathway is read.

## In plain language

Every comparison in this project is reported with a "95% interval" obtained by resampling groups of overlapping
pathways. A 95% interval should contain the true value 95 times in 100. Whether ours does has been an open
item since P26; a note there described it as "mildly liberal", meaning slightly too narrow. This check
measures it, so that the interval method can be fixed before P32 and before the reserved pathways are opened.

**How.** We cannot know the true value, so we use a standard device (the double bootstrap). Treat the 746
pathways we have as if they were the whole population, where the "truth" is then known exactly. Draw many
pretend studies from that population by resampling groups, compute the interval in each pretend study exactly
as we do in practice, and count how often the interval contains the known truth.

## What is computed

Five paired contrasts from committed per-query tables, each as one value per pathway (mean over clue draws
and seeds), with the pathway's overlap group:

1. MOTIF plus rules minus learned rules, hard input (P26 amendment 1; about +6 points).
2. Path evidence minus MOTIF plus rules, hard input (P27a; about +1 point).
3. 256-candidate list minus today's list, hard input (P31, B minus A; about +0.5 points).
4. The same on clean input.
5. Refitted scorer minus frozen scorer on the 256-candidate list, hard input (P31, C minus B; about zero).

For each contrast: 4,000 pretend studies (resamples of the 436 groups), and inside each one 1,000 resamples
to form the interval. Four interval methods, all at nominal 95%:

- **percentile**: the 2.5th and 97.5th percentiles of the resampled means (the method used so far);
- **basic**: the percentile interval reflected about the estimate;
- **t with a group standard error**: estimate plus or minus the t quantile (435 degrees of freedom) times a
  standard error computed from group totals;
- **bootstrap-t**: the same standard error, with the quantiles taken from the resampled t statistics.

Reported for each contrast and method: how often the interval contains the truth (target 95%), and how often
its lower end lies above the truth (target 2.5%). The second number is the one that matters for our decision
rule, which passes a change when the lower end is above zero. Monte Carlo error of a coverage estimate from
4,000 studies is about 0.35 points. Random seed 20261122.

## Decision rule

Keep the simplest method that, on all five contrasts, has coverage of at least 94.0% and a lower-end error of
at most 3.5%. Order of simplicity: percentile, t with a group standard error, basic, bootstrap-t. If the
percentile method qualifies it is kept and described as checked. If no method qualifies, report that and
propose a wider nominal level for the confirmation.

## What this cannot show

- It measures sampling error from which pathways happen to be in the study. Clue draws and seeds are averaged
  within a pathway, as in every analysis so far, and are not resampled separately.
- It says nothing about the effect of having run many experiments on the same training pathways. That is
  what the reserved pathways are for.
- The pretend population is the 746 pathways themselves. If the real population has heavier tails than this
  sample shows, coverage could be lower than estimated.
