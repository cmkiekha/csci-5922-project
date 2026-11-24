# Current findings

**Last updated 23 November 2026, after P34, P34b and the reviews of P35 and P37 to P41.** This page states only what stands now. It
is rewritten after every experiment. The dated notes under `primekg_project/pilots/` are the record behind
it, and each number below names the file it comes from.

The runnable code for the current system is `../primekg-pathway-completion/` (the mentor's refactored package,
extended). Refitted from scratch it reproduces every per-query result of the strict rerun, P27a and P31
(107,424 of 107,424 rows). `../alsayed_original/` is version 1.0 of that package, unchanged.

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
one in ten of those reaches the reported 20 (`P31/results/descriptive.json`). Audited by identity over all four
draws, 4,204 previously recovered members left the top 20 while 2,324 other members from the same list and
2,562 newly listed members entered it; of the newly listed proteins that reach the top 20, about one in
five is a recorded member (`P31/results/identity_audit_all_draws.json`). The two ceilings are upper bounds,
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
| A learned estimate of each supplied protein's reliability, used as a weight in the rules, the network's query links and the evidence pooling; nothing retrained | −0.29 [−0.45, −0.14] hard; −0.85 [−1.04, −0.69] clean | P33 |
| A trained selector over all proteins using pathway co-membership, lists ordered by the frozen ranker (external pilot, one fold of five, replayed here from its weights and code) | −0.52 [−1.00, +0.03] hard; no gain shown | P37 |
| Training the P34b graph correction with contrast pairs (answers that should switch, answers that should stay), against ordinary training (external pilot, one fold, 48 or 84 training pathways) | −0.18 [−0.38, −0.01] hard; −0.34 [−0.57, −0.17] clean | P35 |
| A network that reads the five inputs six ways (all five, and each four) and learns a weighting, against the full reading alone (external pilot, one fold, one seed) | −0.015 [−0.110, +0.080] hard; largest learned weight 16.8% against 16.7% for an equal share | P35 |
| A graph network trained to predict a description of the missing members, against a plain average of the inputs' descriptions (external pilot, one fold; scored by choosing the true hidden set over a decoy, not by Recall@20) | −1.15 [−3.74, +1.45] points of pair accuracy; stopped before protein ranking | P41 |
| A five-input student taught the preferences of a teacher given two extra true members, against the current system (external pilot, one fold) | −0.05 [−0.35, +0.35] hard | P38 |
| Pretraining an encoder of the supplied proteins to predict a code for hidden members (JEPA style), against the same model trained on ranking alone (external pilot, one fold) | 0.00 [−0.35, +0.32] hard; +0.08 [−0.52, +0.72] against the current system | P40 |

## What the wrong input costs (P33)

Telling the current system which supplied protein is wrong and giving it zero weight gains +1.11 points
[+0.92, +1.34] on hard input. This is what the intervention is worth in this frozen system, not a bound on
other architectures. Doing so in the graph
network alone gains +0.91, in the rules alone +0.87, in the path evidence alone +0.61: the single-stage gains
overlap and cannot be added. About 2.50 points then remain between hard input (46.14%) and clean input
(49.75%). A trained estimator separates substitutes from genuine inputs with an area under the
curve of 0.93, but the substitutes it catches do little damage and the ones it misses do the most
(`primekg_project/pilots/P33/RESULTS_NOTE.md`; the last statement is from an undeclared breakdown).

With no wrong input and fewer genuine ones, the frozen fold-0 system scores 49.75%, 46.30% and 42.46% with
five, four and three inputs: about 3.6 points per genuine input removed (P35; one fold, one draw, one seed).

## Keeping the five inputs' signals separate (P34, P34b)

A small graph network trained from scratch adds a correction to the current system's score on the fixed
256-candidate list. With each supplied protein sending its own signal it scores +0.13 points [+0.05, +0.21]
above the identical network with the signals merged, on hard input, at equal training and with no training
length selected (P34b). All nine pairs of training lengths and all three seeds are positive, and the gap
grows with training (+0.07, +0.14, +0.20 after 5, 10 and 15 passes). On clean input no difference is shown,
and no advantage over a same-sized model with no graph is shown. P34's first figure (+0.23) compared networks
trained for different lengths and is superseded. No system change follows: the current system is still
P31-B at 46.14% and 49.75%.

A substitute that interacts with the member it replaces costs the current system 0.42 points less
[+0.17, +0.69] than a random substitute, although it is detected far less well (P34).

## A lead from external pilots: candidates informing one another (P39, P40)

A 666-weight network lets each of the 256 candidates read its closest fellow candidates under direct
interaction, shared function and shared pathway, and adds a bounded correction to the current system's
score. On one fold it scored +0.68 points [+0.22, +1.10] above the frozen current system on hard input
(P39, fold 2) and, rerun on another fold, +0.76 [+0.19, +1.40] (P40, fold 3); on clean input +0.44
[−0.08, +1.00] and +0.43 [−0.24, +1.26]. Scored here with its messages switched off, or with neighbours
replaced at random, the fitted model loses the hard-input gain (+0.08 and +0.09 against the current
system; `primekg_project/pilots/P39/results_check/message_ablation.json`). This is exploratory: one fold
and one reference seed each, run by another assistant, and the message check is an intervention on a
trained model. No system change follows until it is confirmed on five folds.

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
- Fits do not reproduce bit for bit across machines. The fold-0 system refitted elsewhere differs from the
  recorded one in 112 of 3,168 hit counts and by 0.01 points (hard) and 0.05 points (clean) of recall.
  Scoring from the same weights does reproduce: the recorded weights return every recorded hit count
  (`P37/results_check/replay.json`).
- P27b's added training code was checked on one fold and seed. A second implementation gives the same
  losses and gradients at every step (`P27b/results/refit_lockstep.json`). Trained freely it ends 0.03
  points away on the fold's recall, from rounding that grows over training, and it missed one of three
  criteria set beforehand (`P27b/results/refit_check.json`). Differences of a few hundredths of a point
  between jointly trained systems should not be interpreted.

## Next

0. **Proposed after the review of P39: a five-fold confirmation of the candidate-to-candidate network**,
   declared in advance, with the same network trained with messages off and with random neighbours, and
   three reference seeds (`primekg_project/pilots/P39/REVIEW.md`). It is small enough to run on CPU.
1. **P32, the architectural experiment, is designed and not run.** A query-conditioned graph network over
   the whole graph, scored as fixed rule score plus a learned correction that starts at zero, built as arms
   in `../primekg-pathway-completion/`. Primary comparison: the complete procedure (the network used both to
   choose the 256 candidates and as an input to the final ordering) against the current system. Declared
   secondaries: selection only and ordering only. Comparator: a non-graph model given the rule scores and
   the path counts. Added after external review: an arm that keeps the five supplied proteins' signals
   separate against a matched arm that merges them at the start, and a refit control run alongside. From
   P33: the combination of sources is to be learned from the ranking loss as primary objective, with no
   genuineness label.
2. **P32 needs a GPU or a many-core machine.** One training step on the real graph takes 1.0 to 1.4 seconds
   on two cores (`primekg_project/pilots/P31/results/p32_timing_probe.json`).
3. **The interval has been checked (CAL1), and the procedure is not yet fixed.** The percentile interval
   contains the truth 92.4% to 94.8% of the time and its lower end is above the truth 2.1% to 3.2% of the
   time; no method met CAL1's full rule. An external review (stored in
   `primekg_project/pilots/P32/review_sources/`) proposes a second calibration for the 94-group confirmation
   design and one primary procedure in place of CAL1's two-level proposal. To be fixed before P32's outer
   folds are read (`primekg_project/pilots/P32/REVIEW_ASSESSMENT.md`).
4. Not yet run: one evaluation of the current system on the development pathways under a rule declared in
   advance. Then choose the complete procedure and score the 125 reserved pathways once.
5. P29's declared training budget remains unrun; stage 1 gave no reason to prioritise it.
