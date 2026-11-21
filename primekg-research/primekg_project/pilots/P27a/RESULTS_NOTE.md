# P27a: results

21 November 2026. Plan: `EXPERIMENT_PLAN.md`, committed before any evidence arm was fitted.

## In plain language

**What this experiment was.** The system to beat combines a graph neural network's score with two simple
rules. The rules already look at *paths*, chains of recorded connections from a supplied protein to a
candidate, but each rule boils them down to one number per candidate. P27a asked whether keeping more of that
evidence helps: what kind of connection it is, and which of the five supplied proteins it comes from. The
graph network itself was not changed.

**Objective.** Test whether this evidence is a useful ingredient, and which part of any gain survives two
controls, before trying to build it into the network.

**How it was tested.** Four systems ranked the same candidate lists for the same queries. One was the
baseline. One received path evidence added up over the five supplied proteins. One received it separately for
each supplied protein. The last was the same model as the third, but every candidate was handed another
candidate's evidence, so the model had the same size and the same kind of numbers with the wrong owner.

**What we found.**

![Gain over MOTIF plus rules for three evidence systems and the descriptor reference, on hard and clean input](figures/fig1_path_evidence.png)

- **Path evidence adds about one point.** With evidence kept separate by supplied protein, recall rises from
  44.65% to 45.68%: **+1.03 points [0.72, 1.41]**. The declared screen (interval above zero) is passed. The
  three seeds give 1.04, 1.03 and 1.03.
- **It is the evidence, not the bigger model.** The same model with scrambled evidence does no better than the
  baseline: −0.01 [−0.09, +0.07].
- **Most of the gain comes from having the evidence at all.** Summed over supplied proteins it already adds
  +0.77 [0.48, 1.10].
- **Keeping the source adds a further quarter point on hard input.** Separate minus summed is +0.26
  [0.11, 0.42]. On clean input this difference is +0.11 [−0.07, +0.30], which is not established.
- **Clean input is not harmed.** With five genuine clues the gain is +0.53 [0.22, 0.88]; the safeguard only
  required that it not fall below −0.5.
- **It is not explained by simple protein statistics.** Against the baseline that also knows each protein's
  number of partners and annotations, the gain is +0.89 [0.65, 1.18].

**How to read this.** Explicit path evidence carries information that the network's final score and the two
rules together do not use. By the decision table written beforehand, all four conditions hold, so this
evidence goes forward to P27b, which will test whether it helps more inside the network than added at the end.

**What this does not show.** The network was frozen and the evidence was added afterwards, so this is not yet
an architectural result. It is a comparison on training pathways and not a confirmation on untouched data.
The scrambling control shows that the gain depends on each candidate having its own evidence. It does not show
that any particular path explains a prediction, and a path in the database is not a biological mechanism.

## Record

- **Experiment:** P27a, path evidence kept separate by supplied protein, added after a frozen graph network.
- **Status:** Completed. Training pathways only (746 pathways, 436 overlap groups), nested group folds, strict
  evidence policy, seeds 11, 17, 31, clue draws 20 to 23. No development or reserved pathway was read.
- **Deviation from the plan:** None.
- **Frozen inputs:** MOTIF scores, rule scores, candidate lists and checkpoints from P26 amendment 1.
- **Evidence:** eight path types as degree-weighted counts of simple paths (damping 0.5), from the reduced
  membership records. 14,920 hard-input tables and 2,984 clean-input tables.
- **Fits:** 30 comparator fits and 45 evidence fits. About 15 minutes on two CPU cores.

### Recall@20

| System | Parameters | Hard input | Clean input |
| --- | ---: | ---: | ---: |
| Baseline: MOTIF + rules | 129 | 44.65% | 48.66% |
| Baseline + descriptors | 177 | 44.79% | 48.76% |
| Evidence, scrambled (control) | 457 | 44.64% | 48.66% |
| Evidence, summed over supplied proteins | 457 | 45.42% | 49.07% |
| Evidence, by supplied protein | 457 | 45.68% | 49.19% |

### Declared contrasts

Percentage points with 95% paired group-bootstrap intervals.

| Contrast | Hard input | Clean input |
| --- | --- | --- |
| **Primary: by supplied protein minus baseline** | **+1.03 [0.72, 1.41]** | +0.53 [0.22, 0.88] |
| Mechanism: by supplied protein minus summed | +0.26 [0.11, 0.42] | +0.11 [−0.07, +0.30] |
| Mechanism: by supplied protein minus scrambled | +1.04 [0.74, 1.41] | +0.53 [0.23, 0.88] |
| Summed minus baseline | +0.77 [0.48, 1.10] | +0.41 [0.17, 0.70] |
| Scrambled minus baseline | −0.01 [−0.09, +0.07] | −0.00 [−0.08, +0.08] |
| By supplied protein minus baseline + descriptors | +0.89 [0.65, 1.18] | +0.42 [0.18, 0.70] |
| Descriptors minus baseline | +0.14 [−0.03, +0.31] | +0.10 [−0.06, +0.27] |

### Decision, by the table declared in the plan

| Condition | Result |
| --- | --- |
| Primary screen: interval above zero on hard input | Passed |
| Clean-input safeguard: lower end above −0.5 | Passed (lower end +0.22) |
| By supplied protein beats scrambled | Passed |
| By supplied protein beats summed | Passed on hard input, the declared condition |

**Verdict: advance evidence kept separate by supplied protein to P27b and to the evidence-deletion test.**

### What one point looks like

Of 8,952 query-and-seed rows on hard input, the evidence system did better than the baseline on 2,580, worse
on 1,477 and the same on 4,895, for 1,928 more recovered memberships over three seeds (81,343 against 79,415).
The rows repeat pathways across seeds and draws and are not independent trials.

## Interpretation

1. **Explicit evidence is a useful ingredient.** A frozen network plus rules leaves about a point on the table
   that typed path counts recover. Together with P26, the sequence on hard input is: MOTIF alone 43.66%, with
   the two rules 44.65%, with path evidence 45.68%. The best any reordering of these lists could reach is 57.50%.
2. **The gain is tied to correct evidence.** The control with the same model and the same kind of numbers,
   assigned to other candidates of similar connectivity, sits on the baseline. Extra parameters alone explain
   none of the gain.
3. **Typed evidence matters more than its source.** Three quarters of the gain is present when contributions
   are summed. Knowing which supplied protein the support came from adds a quarter point on hard input.
4. **The gain is larger when one clue is wrong.** It is +1.03 on hard input and +0.53 on clean input. After
   the fact, the difference between the two is +0.50 [0.32, 0.70]. The corresponding difference for the benefit
   of separation is +0.15 [−0.01, +0.31], which is suggestive and not established. Both are exploratory.
5. **The descriptors do not account for it.** They add +0.14 [−0.03, +0.31] to the baseline, and the evidence
   system beats the descriptor baseline by +0.89.

## What this determines

- By the declared table, P27b is the next experiment: put the same evidence inside the network and compare
  with adding it at the end, at matched size, with a control that lacks correctly assigned evidence. It needs
  its own committed protocol.
- The evidence-deletion test follows the same rule: delete the evidence a prediction cites and compare with
  deleting a matched number and type of unique graph edges.
- Reserved pathways stay closed.

## Checks

- **Self-test** (`results/selftest.json`), passed before any evidence arm was fitted. All eight path counts
  equal a separately written brute-force enumeration of simple paths on 1,045 pairs (largest difference 6e-17).
  The scrambling is one-to-one, leaves nobody with their own evidence and preserves the set of tables. The
  module ignores the order of supplied proteins. The first run failed on a scrambling bug, which was fixed.
- **Comparator gate** (`results/comparator_gate.json`), passed before any evidence arm was fitted. Both
  refitted comparators reproduce the committed strict hits on all 8,952 rows.
- **Independent recheck** (`recheck.py`, written before the results; `results/independent_recheck.json`). All
  contrasts agree and the verdict re-derived from the decision table is the same. Evidence tables recomputed
  with separately written masking and a different arrangement of the arithmetic agree to 1.5e-8 on 80 sampled
  records. The baseline and all three evidence arms, refitted for one fold and seed with separately written
  scaling, scrambling, module and training loop, give the same hits on all 1,056 rows each.

## Limits

- Training pathways with nested folds: development and selection evidence, not confirmation.
- The network is frozen; this is an evidence-representation result. Path features and networks over unordered
  sets are established methods.
- The path types overlap with what the two rules already use (shared pathways, interaction walks). Which
  types carry the gain was not tested.
- One module size, chosen in advance and not tuned. A different size could give a different answer.
- Intervals are not adjusted for multiple comparisons. One contrast is primary. The percentile bootstrap is
  mildly liberal in simulation (2.0% to 3.8% against a nominal 2.5%); the primary's lower end is 0.72.
- CPU only.

## Files

`EXPERIMENT_PLAN.md`, `protocol.json`, `p27a.py`, `recheck.py`, `figures.py`, `results/` (`decision.json`,
`summary.csv`, `contrasts.csv`, `scores.csv.gz`, `comparator_scores.csv.gz`, `evidence_scores.csv.gz`,
`selftest.json`, `comparator_gate.json`, `independent_recheck.json`), `figures/fig1_path_evidence.{png,svg}`.

## Corrections after review (appended 21 November 2026)

Nothing above has been edited. A review found three statements that say more than the experiment shows.

1. **"It is the evidence, not the bigger model" is too absolute.** Correct reading: the improvement depends on
   correctly assigning evidence to candidates in the tested model; the same architecture with scrambled
   evidence did not reproduce it. This does not rule out every interaction between capacity, representation
   and training.
2. **"Keeping the source" is imprecise.** The module ignores the order of the supplied proteins by design, so
   it cannot know which protein is which and does not identify the substituted one. Correct reading: keeping
   the supplied proteins' contributions separate until after a learned transformation improves hard-input
   ranking by about 0.26 points. It preserves the pattern of support across supplied proteins.
3. **"Typed evidence" was not isolated.** No arm removed the distinction between path types, and the summed arm
   differs from the baseline in more than one way. Correct reading: richer path evidence helps even when
   contributions are summed. Addendum 1 (`ADDENDUM_1_PLAN.md`) tests the narrower questions.

A one-point gain here is 2.3% in relative terms. It is an average over pathways, not a gain in every pathway,
and the interval describes uncertainty in that average.

## Addendum 1: which path evidence carries the gain? (appended 21 November 2026)

Plan: `ADDENDUM_1_PLAN.md`, committed before these fits. Descriptive; no decision depends on it.

**In plain language.** The eight kinds of path fall into two families. Five use only molecular facts: which
proteins interact and which share a function. Three use the recorded membership of other pathways. We refitted
the P27a model with each family alone, and once more with the eight kinds merged into a single number.

**What we found.** The gain comes mainly from the molecular family. Pathway-membership paths alone add
nothing to the baseline, which already contains a rule built on shared membership. They do add a little once
the molecular paths are present. And the kind of connection matters: merging the eight kinds into one number
keeps about half of the gain.

| Evidence given to the model | Parameters | Hard input, gain over baseline | Full evidence minus this | Clean input, gain over baseline |
| --- | ---: | --- | --- | --- |
| All eight types (P27a) | 457 | +1.03 [0.72, 1.41] | | +0.53 [0.22, 0.88] |
| Molecular only: P, PP, F, PF, FP | 433 | +0.75 [0.44, 1.09] | +0.28 [0.11, 0.45] | +0.35 [0.06, 0.69] |
| Pathway only: M, PM, MP | 417 | +0.07 [−0.06, +0.21] | +0.96 [0.65, 1.32] | −0.20 [−0.37, −0.03] |
| One number: the eight types added together | 401 | +0.48 [0.28, 0.70] | +0.55 [0.29, 0.84] | +0.08 [−0.13, +0.30] |

Molecular minus pathway on hard input: +0.68 [0.35, 1.03].

**Interpretation.**

1. The gain is not mainly a transfer of recorded pathway knowledge. Interaction and function paths give
   +0.75 on their own, about three quarters of the full gain.
2. Membership paths are not useless: the full model beats the molecular-only model by +0.28 [0.11, 0.45]. They
   help in combination and not alone. Alone, on clean input, they slightly hurt.
3. The distinction between kinds of path carries information. With the kinds merged, the gain falls from
   +1.03 to +0.48.

**Limits.** Three more comparisons on the same data, unadjusted for multiplicity. The versions differ slightly
in size (401 to 457 parameters). No independent refit was made for the addendum; the fitting code is the code
that the P27a recheck reproduced. Files: `p27a_addendum.py`, `results/addendum1_scores.csv.gz`,
`results/addendum1_contrasts.csv`.
