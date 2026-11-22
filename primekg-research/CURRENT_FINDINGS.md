# Current findings

**Last updated 21 November 2026, after P27b and the review of it.** This page states only what stands now. It
is rewritten after every experiment. The dated notes under `primekg_project/pilots/` are the record behind
it, and each number below names the file it comes from.

For a reader new to the project there is a four-page brief with figures:
`mentor_brief/PrimeKG_Findings_Brief.pdf`.

## The question

Can explicit, traceable evidence from a biological knowledge graph help a neural network recover missing
pathway members when its inputs are incomplete or partly wrong?

## The test

Given five proteins, four recorded members of a pathway and one deliberately added protein that is not
recorded as a member, name the pathway's other recorded
members. The score is Recall@20: the share of hidden members among the top 20 of about 115 candidates. All
results below are on 746 training pathways, each scored by models that held out its fold, with every
membership record of the held-out pathways deleted first. The 125 reserved pathways have not been scored.

## What stands

| Finding | Estimate (points, 95% interval) | Experiment | Source under `primekg_project/pilots/` |
| --- | --- | --- | --- |
| A fine-tuned graph network adds about six points to learned rules | +6.03 [5.23, 6.81] | P26 amendment 1 | `P26/results_strict/contrasts.csv` |
| The two rules add about one point to the network | +0.99 [0.71, 1.28] | P26 amendment 1 | `P26/results_strict/contrasts.csv` |
| Which network (MOTIF or ULTRA) is a small lever | +0.77 [0.50, 1.04] | P26 amendment 1 | `P26/results_strict/contrasts.csv` |
| Path evidence adds about one more point | +1.03 [0.72, 1.41] | P27a | `P27a/results/contrasts.csv` |
| The same model with scrambled evidence adds nothing | −0.01 [−0.09, +0.07] | P27a | `P27a/results/contrasts.csv` |
| The gain comes mainly from molecular paths | +0.75 [0.44, 1.09] molecular only; +0.07 [−0.06, +0.21] pathway membership only | P27a addendum 1 | `P27a/results/addendum1_contrasts.csv` |
| Pathway-membership paths still add to molecular ones, so all eight types are kept | +0.28 [0.11, 0.45] all eight over molecular only | P27a addendum 1 | `P27a/results/addendum1_contrasts.csv` |
| The kind of path matters | +0.55 [0.29, 0.84] over one merged number | P27a addendum 1 | `P27a/results/addendum1_contrasts.csv` |
| Adding the evidence inside the last two graph layers did no better than adding it at the end | −0.08 [−0.20, +0.05] | P27b | `P27b/results/contrasts.csv` |

**The best system so far** is a frozen fine-tuned MOTIF, the two rules, and path evidence added at the end by
a small scorer trained on held-out scores. On hard input, step by step: learned rules 38.63%, MOTIF 43.66%,
MOTIF with rules 44.65%, with path evidence 45.68%. The best any reordering of the candidate lists could
reach is 57.50%.

P27a and P27b agree that correctly assigned evidence helps and scrambled evidence does not. That is
consistency across two modelling arrangements on the same pathways, folds and clue draws. It is not an
independent replication. "Molecular only" describes the added evidence: the network and rules beneath it
still use the permitted pathway records.

## Tried and not supported

| Idea | Result | Experiment |
| --- | --- | --- |
| Evidence added to candidates' nodes before the last two graph layers, instead of at the end | −0.08 [−0.20, +0.05] | P27b |
| Jointly training network and evidence scorer, against the frozen system | −0.28 [−0.49, −0.09] | P27b |
| A learned gate on the network's messages | −0.07 [−0.20, +0.05] | P20 |
| Latent teacher targets; a latent-prediction encoder | No advantage over matched controls | P22, P23 |
| Rules that detect and remove the wrong clue | Gain on hard input, loss on clean input | P25 |

## Not yet established

- Nothing has been confirmed on untouched data. The reserved pathways are closed and the development pathways
  have been used by several experiments.
- These are recorded memberships in a database. A path is traceable evidence, not a biological mechanism.
- Whether a prediction depends on the particular paths it could cite (the evidence-deletion test).
- Whether another way of integrating evidence into the network would do better. P27b tested one form, in
  which evidence reaches nodes one connection away.
- Why joint training trails the frozen system.
- Intervals are not adjusted for multiple comparisons, and the bootstrap interval is mildly liberal in
  simulation (2.0% to 3.8% false positives against a nominal 2.5%).
- Everything ran on CPU; agreement of the released code on a GPU is untested.
- P27b's added training code was checked on one fold and seed. A second implementation gives the same
  losses and gradients at every step (`P27b/results/refit_lockstep.json`). Trained freely it ends 0.03
  points away on the fold's recall, from rounding that grows over training, and it missed one of three
  criteria set beforehand (`P27b/results/refit_check.json`). Differences of a few hundredths of a point
  between jointly trained systems should not be interpreted.

## Next

1. **P28, the evidence-deletion test** on the best system. The plan and its decision rule are written and
   committed (`primekg_project/pilots/P28/EXPERIMENT_PLAN.md`). Nothing has been measured.
2. Settle the interval's calibration, then freeze the protocol for the single reserved-pathway confirmation.
