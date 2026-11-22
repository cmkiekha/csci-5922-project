# Current findings

**Last updated 22 November 2026, after P31.** This page states only what stands now. It
is rewritten after every experiment. The dated notes under `primekg_project/pilots/` are the record behind
it, and each number below names the file it comes from.

For a reader new to the project there is a four-page brief with figures:
`mentor_brief/PrimeKG_Findings_Brief.pdf`. It describes the position after P27b; this page is more recent.

## The question

Can explicit, traceable evidence from a biological knowledge graph help a neural network recover missing
pathway members when its inputs are incomplete or partly wrong?

## The test

Given five proteins, four recorded members of a pathway and one deliberately added protein that is not
recorded as a member, name the pathway's other recorded
members. The score is Recall@20: the share of hidden members among the 20 proteins reported, chosen from a
list of candidates that two fixed rules select first (about 115 until P31, 256 since). All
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
| A promoted prediction depends on the records on its heaviest paths: deleting three of them lowers its lead far more than deleting three matched records | +1.07 [1.02, 1.13] units of the query's score spread; 94% leave the top 20 against 14% | P28 | `P28/results/contrasts.csv` |
| One record is usually enough to undo a promoted prediction | 82% leave the top 20 against 13% for a matched record | P28 | `P28/results/contrasts.csv` |
| Path weight alone picks those records as well as the trained scorer does | −0.04 [−0.07, −0.01], trained minus weight-only | P28 | `P28/results/contrasts.csv` |
| Considering 256 candidates instead of about 115 adds about half a point, with nothing retrained, on hard and on clean input | +0.46 [0.24, 0.71] hard; +0.57 [0.26, 0.94] clean. Hidden members on the list: 72.92% against 63.35% | P31 | `P31/results/contrasts.csv` |
| On the one clue draw where it can be checked, most of that gain comes from the additional candidates; the rebuilt graph around them reorders individual proteins with no detectable net effect | +0.70 [0.41, 1.02] from more candidates competing under identical scores; +0.08 [−0.18, +0.34] from changed context | P31 diagnostic | `P31/results/diagnostic.json` |

**The best system so far** is a frozen fine-tuned MOTIF, the two rules, and path evidence added at the end by
a small scorer trained on held-out scores, applied to a 256-candidate rule list. On hard input, step by
step: learned rules 38.63%, MOTIF 43.66%, MOTIF with rules 44.65%, with path evidence 45.68%, with the
256-candidate list 46.14%. On clean input the last two steps are 49.19% and 49.75%. No component was
retrained for the longer list.

**Where the remaining gap is.** The most any system could score on hard input is 79.35%, because many
pathways have more than 20 hidden members. Of the 33.2 points between that and 46.14%, 15.7 are lost because
hidden members are not on the 256-candidate list (the best reordering of that list would reach 63.68%) and
17.5 are lost in ordering the list. Widening the list moved 9.6 points of hidden members onto it, and about
one in ten of those reaches the reported 20 (`P31/results/descriptive.json`). On the one draw audited by
identity, 1,031 previously recovered members left the top 20 while 613 other members from the same list and
651 newly listed members entered it (`P31/results/identity_audit.json`). The two ceilings are upper bounds,
not gains a model is certain to reach.

The P28 rows are in different units from the rows above them (falls in a candidate's lead, not Recall@20) and
apply to one population: 2,211 selected pathway-and-seed predictions on one clue draw: 1,547 distinct pathway–protein pairs and 1,115 distinct proteins across 745 pathways. The primary matched comparison includes 2,182 predictions in 743 pathways.
The explanation procedure carried forward is the simple one: list a prediction's on-path records with the
greatest path weight, described as records the prediction depends on.

P27a and P27b agree that correctly assigned evidence helps and scrambled evidence does not. That is
consistency across two modelling arrangements on the same pathways, folds and clue draws. It is not an
independent replication. "Molecular only" describes the added evidence: the network and rules beneath it
still use the permitted pathway records.

## Tried and not supported

| Idea | Result | Experiment |
| --- | --- | --- |
| Evidence added to candidates' nodes before the last two graph layers, instead of at the end | −0.08 [−0.20, +0.05] | P27b |
| A graph network over each candidate's evidence with every record as a node, added to the best system (reduced training budget) | +0.14 [−0.03, +0.31] | P29 stage 1 |
| A same-sized summary model given concentration statistics of the same evidence (reduced training budget) | +0.15 [0.00, 0.32] hard; −0.12 [−0.29, +0.05] clean | P29 stage 1 |
| A small trained retriever over all 10,843 proteins (rule scores and path evidence), against the rule list at the same size | −4.94 [−6.30, −3.54] points of hidden members on the list | P30 |
| Refitting the final scorer on 256-candidate lists, against the unchanged scorer on the same lists | −0.01 [−0.15, +0.13] hard; −0.08 [−0.21, +0.06] clean | P31 |
| Jointly training network and evidence scorer, against the frozen system | −0.28 [−0.49, −0.09] | P27b |
| A learned gate on the network's messages | −0.07 [−0.20, +0.05] | P20 |
| Latent teacher targets; a latent-prediction encoder | No advantage over matched controls | P22, P23 |
| Rules that detect and remove the wrong clue | Gain on hard input, loss on clean input | P25 |

## Not yet established

- Nothing has been confirmed on untouched data. The reserved pathways are closed and the development pathways
  have been used by several experiments.
- These are recorded memberships in a database. A path is traceable evidence, not a biological mechanism.
- Whether the named records are sufficient for a prediction. P28 shows conditional dependence under the specified deletions; its sufficiency
  check was not interpretable, because a single kept record usually carries no complete path.
- Whether confidently ranked proteins, which P28 did not examine, depend on single records as promoted ones do.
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

1. **P32, the architectural experiment, is scheduled and does not depend on any further result.** A
   query-conditioned graph network over the whole graph, scored as fixed rule score plus a learned correction
   that starts at zero. P31 sets three points for its plan: the primary measure is final Recall@20, because
   the net gain in recall was about 5% of the gain in list coverage; the network's score is tested both for
   forming the list and as an input to the final ranking, in matched arms; and the reference is the
   256-candidate system above (`primekg_project/pilots/P31/RESULTS_NOTE.md`).
2. **P32 needs a GPU or a many-core machine.** One training step on the real graph takes 1.0 to 1.4 seconds
   on this project's 2-core machine, which puts one retriever at about 5.6 hours and the 15 to 45 the design
   needs at 3.5 to 10.5 days (`primekg_project/pilots/P31/results/p32_timing_probe.json`).
3. Settle the interval's calibration. This needs no new model and can proceed on the present machine while
   P32's compute is arranged. Then choose the complete procedure and freeze the protocol for the single
   reserved-pathway confirmation. Prediction and explanation remain separate declared claims.
4. P29's declared training budget (about two days of an 8-core machine) remains unrun; stage 1 gave no
   reason to prioritise it.
