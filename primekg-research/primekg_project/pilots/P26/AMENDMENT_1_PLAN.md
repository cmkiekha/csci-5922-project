# P26 amendment 1: plan

Written 21 November 2026, before any model was fitted under the amended policy. The original plan
(`EXPERIMENT_PLAN.md`), protocol and results are unchanged and stay in place.

## In plain language

P26 asked how much a graph neural network adds to two simple rules, and answered "about six points". An
external review of that result found a gap in how the test was set up.

To test a model fairly we hide a group of pathways from it, then ask it about them. In P26 the hidden
pathways were never used as questions during training. But their membership lists were still sitting in the
background graph that the model looked at while it learned from other questions. As an illustration, the
model might never be asked about glycolysis, yet still see "HK1 belongs to glycolysis" in the background while
answering a question about another pathway. So "held out" did not mean "invisible".

This amendment closes that gap and repeats the comparison. Before anything is computed for a model that holds
out a set of pathways, every membership record of those pathways is deleted. The deletion happens first, so
it flows through everything downstream: which proteins are short-listed, the two rule scores, the graph the
network reads, the training itself, and the scoring. This is how development and reserved pathways were
already treated; the amendment gives the training-fold experiments the same standard.

**Objective.** Find out whether the P26 conclusions hold under the stricter standard, and by how much each
number moves. Nothing about the models, the training recipe, the seeds or the decision rule changes.

**What it cannot show.** Like P26, this is a training-pathway comparison. It guides decisions and is not a
confirmation. It concerns recorded memberships in a knowledge graph, not new biology.

## What changes

| Item | P26 as run ("lenient") | This amendment ("strict") |
| --- | --- | --- |
| Membership records deleted for a query | The query's own overlap group | The query's own overlap group, plus every pathway in the held-out fold or folds of the model in question |
| Candidate list | Built once per query | Rebuilt for each held-out set from the reduced records |
| Rule scores (vote, walk) | Computed once per query | Recomputed for each held-out set |
| Query graph and frozen network layers | Built once per query | Rebuilt for each held-out set |
| Fine-tuned models | 15 MOTIF models reused from P24, 75 fitted in P26 | All 90 refitted (15 held-out sets, 3 seeds, 2 backbones) |
| Combiner training data | Inner scores on the outer-fold list | For outer fold o, fold j is scored with folds j and o both held out and deleted |
| Software check on MOTIF | Must equal P24 on every row | Replaced, see "Software gates" |

Kept on purpose: proteins, protein interactions and function annotations of held-out pathways. Only the
statement "this protein is a member of that pathway" is removed. A held-out pathway's proteins remain in the
graph with all their other links, as they would for a truly new pathway.

## What does not change

Training pathways only (746 pathways, 436 overlap groups). The same five folds, the same nesting, seeds 11,
17 and 31, clue draws 20 to 23, hard input. The same fine-tuning recipe for both backbones. The same ten
combiner arms with the same settings. The same paired group bootstrap (5,000 resamples). No tuning of any
kind. No development or reserved pathway is read.

## Decision rule (unchanged from P26)

Primary contrast: MOTIF plus rules minus learned rules alone, Recall@20, paired within pathway, under the
strict policy.

- **The graph network adds value:** the difference is at least 1.0 point and the 95% interval is above zero.
- **Equivalent:** the whole 95% interval lies within 0.5 points of zero.
- **Otherwise:** unresolved.

Consequences, declared now:

- If the network adds value, the strict harness and its numbers become the baseline for P27a. The P26 numbers
  stay in the record labelled "lenient evidence policy".
- If not, work stops before P27a and the plan is revisited.

## Secondary, all descriptive

1. The other twelve P26 contrasts, re-estimated under the strict policy, including both backbone comparisons.
2. Strict minus lenient for each arm, paired by pathway.
3. The change in each main contrast (a difference of paired differences) with its own interval. Two intervals
   that overlap do not show that two results are the same; this estimates the change directly.
4. Candidate-list coverage and ceiling under each policy, and how often the list changes.

## One design point that needs saying

Under the strict policy the combiner is trained on scores produced against a background that is missing two
folds (40% of training pathways) and is tested on scores produced against a background missing one fold (20%).
Rule scores are therefore somewhat weaker in the combiner's training data than at test. This cannot be
avoided in a nested design without letting the tested fold leak into the combiner's inputs. It applies equally
to every arm.

## Software gates, run before any strict fit

1. **Self-test** (`p26_strict.py selftest`, result in `results_strict/selftest.json`).
   - *Evidence policy.* With the deletion switched off, the new row builder reproduces the cached P26 rows
     exactly on 40 queries: list, labels, rule scores, and the frozen states of both networks. With it switched
     on, for three held-out sets and 40 queries each: no record of a held-out pathway or of the query's own group
     remains; no kept record is altered; no node for a held-out pathway appears in the query graph; the counts
     of interaction and function edges are unchanged.
   - *Agreement with the released code.* This replaces the P26 self-test, which compared only hit counts. For
     both networks on 40 full-size query graphs and 40 small ones whose final node has connections: candidate
     scores, the state after every layer, and the gradients of every trained parameter are compared between the
     project's implementation, an independent per-edge reference, and the released forward pass run with one
     padding node. A four-node graph reproduces the known defect of the released CPU routine
     (`motif_stage3/CPU_IMPLEMENTATION_NOTE.md`): it drops the incoming messages of the final node.
   - *Criteria.* Scores, layer states and gradients within 1e-4. The top 20 identical and in the same order.
     Any difference in the full ranking confined to candidates whose scores differ by less than 1e-4.
2. **Pipeline equivalence** (`p26_strict.py equivalence`, result in `results_strict/pipeline_equivalence.json`).
   With the deletion switched off, the new build, fit and score code is run for MOTIF with fold 0 held out and
   must reproduce the committed P26 hits on every row. This shows that the policy is the only thing that
   differs between the two sets of results.

Result of the first run of the self-test, recorded in full: the first draft of the check also required the full ranking
of all candidates to be identical, and that failed (identical in 36 and 35 of 40 full-size graphs for MOTIF
against the reference and the release; 35 and 32 for ULTRA). The candidates that changed places differ in score
by at most 2.4e-7 and none is above rank 26. Two correct implementations that add the same numbers in a
different order differ by rounding. The criterion above states what is required of the top 20 and of the scores,
and reports the full-ranking count without gating on it. Scores agree to 8e-6 and gradients to 1.2e-6.

## What has already been seen

- All P26 results under the lenient policy.
- A one-fold exploratory probe under the strict policy on 20 November (fold 0, 132 pathways). MOTIF alone went
  from 43.25% to 42.79%. Against a simplified rules comparator fitted once, the network's advantage went from
  6.07 [3.83, 7.86] to 5.86 [4.12, 7.39]. The probe did not use the nested rules comparator and covered one fold.
- The software gates above.

Nothing else under the strict policy has been fitted or scored.

## Compute and storage

About 75 minutes on two CPU cores: 44,760 rows (2,984 queries for each of 15 held-out sets), 90 fine-tuning
runs, 150 combiner fits. Rows for one held-out set take about 1.5 GB and are deleted after that set is scored.
Cache names carry the policy and the held-out folds (`rows_strict-v1_held1-3`).

## Also committed with this plan

- `planning/power.py`, corrected on 20 November and extended on 21 November. The reserved design now has 125
  pathways in 94 groups. Each probability carries its Monte Carlo error. The rule "the lower end of a two-sided
  95% interval is above zero" has a nominal false-positive rate of 2.5%; in simulation it is 2.7% to 4.6%
  (Monte Carlo error about 0.35 points). The percentile bootstrap is therefore mildly liberal at these sample
  sizes. This does not affect the present amendment's decision, and it is a point to settle before the
  reserved-pathway protocol is frozen.

## Files

`p26_strict.py`, `protocol_amendment1.json`, `results_strict/`. After the run: `recheck_strict.py`,
`figures_strict.py`, `AMENDMENT_1_RESULTS.md`.
