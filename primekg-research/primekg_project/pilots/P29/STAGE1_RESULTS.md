# P29 stage 1: results

22 November 2026. Plan: `EXPERIMENT_PLAN.md` (written with OpenAI Codex assistance). Governing amendment:
`AMENDMENT_1.md` (Claude), committed with the stage code before any fit. Background and vocabulary:
`P28_TO_P29_EXPLAINED.md`.

## In plain language

**What this experiment was.** Our best system ranks candidate proteins for a pathway with a graph neural
network, two rules, and a small scorer that reads totals of path evidence. Several paths to a candidate often
run through the same database record, and the scorer cannot see that. P29 trains a new small graph neural
network on a drawing of each candidate's evidence in which every record is a node of its own, so that shared
records are visible. Its output is added to the best system's score.

Stage 1 trained two additions and compared each with the best system as it stands:

- the **shared-record network** (4,657 trainable weights), and
- a **summary model**, a plain network of the same size (4,591 weights) that is given 30 summary numbers
  about the same evidence instead of the graph.

**Objective.** Find out whether the shared-record network improves pathway completion over our best system,
and whether it does better than a same-sized model that only sees summaries.

**What we found.**

![Stage 1 contrasts](figures/fig1_stage1.png)

- **No demonstrated gain.** On the hard input the shared-record network scored 45.83% against 45.68% for the
  best system: **+0.14 points [−0.03, +0.31]**. The interval includes zero, so the declared screen is not
  passed.
- **The plain summary model did the same.** It gained +0.15 points [0.00, 0.32], and the network differs
  from it by −0.01 [−0.15, +0.13]. On the hard input, seeing the graph gave nothing beyond the summaries.
- **No harm on clean input.** With five genuine supplied proteins the network changed the score by +0.02
  [−0.14, +0.17], inside the declared safeguard.

**How to read this.** At the amount of training this machine allowed, drawing the evidence with shared
records did not improve prediction. The estimate is positive but small, and the same small amount comes from
a model with no graph at all. The interval rules out a gain as large as the half point the plan was designed
to detect, at this budget.

**What this does not show.** It does not show that the architecture cannot help. Training was a quarter of
what the plan declared, and the training loss was still falling at the last pass. It says nothing about
*why* a gain would occur, because the two structure controls belong to stage 2 and were not run. It is
development evidence on training pathways; reserved pathways were not read.

## Record

- **Status:** Stage 1 completed. Stage 2 not run; by amendment 1 it is optional when the primary screen is
  not passed.
- **Data:** 746 training pathways, five outer folds, strict evidence policy. Evaluation on all four clue
  draws, hard and clean (2,984 queries each). Training on clue draws 20 and 21 (5,968 query preparations,
  1,072 to 1,256 training queries per fold).
- **Budget:** 8 passes, 4 queries per optimiser step, AdamW at 0.001, seeds 11, 17, 31. About 9,485 query
  steps per fit. 30 fits (15 per arm). 1,920 query visits in total were skipped for having no usable pair.
- **Evidence given to the new parts:** at most four complete paths per supplied protein and path type. Over
  all prepared queries that is 66 of 1,102 paths per candidate on average, carrying **84.8%** of total path
  weight. (The 20-query gate sample gave 91%; the full figure is lower.) A query's graphs have 19,353 nodes
  and 51,582 directed links on average.

### Recall@20

| System | Hard input | Clean input |
| --- | ---: | ---: |
| Frozen P27a (current best) | 45.68% | 49.19% |
| + summary model | 45.84% | 49.07% |
| + shared-record network | 45.83% | 49.21% |

### Contrasts (percentage points, 95% intervals over 436 overlap groups)

| Contrast | Hard input | Clean input | By seed, hard |
| --- | --- | --- | --- |
| **Shared-record network minus current best** | **+0.14 [−0.03, +0.31]** (primary) | +0.02 [−0.14, +0.17] (safeguard) | +0.07, +0.16, +0.19 |
| Summary model minus current best | +0.15 [0.00, 0.32] | −0.12 [−0.29, +0.05] | +0.08, +0.17, +0.20 |
| Shared-record network minus summary model | −0.01 [−0.15, +0.13] | +0.14 [0.01, 0.28] | −0.01, −0.01, −0.01 |

Of 8,952 hard-input rows the network found more hidden members than the best system on 1,545, fewer on 1,349
and the same number on 6,058.

### Decision, by amendment 1

Primary screen: **not passed.** Clean safeguard: passed. Statement: *screen not passed at the stage-1 budget;
no claim of equivalence and no claim that more training could not help.*

### Training loss, mean over the 15 fits of each arm

| Pass | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Shared-record network | 0.2423 | 0.2333 | 0.2307 | 0.2286 | 0.2268 | 0.2253 | 0.2239 | 0.2225 |
| Summary model | 0.2414 | 0.2303 | 0.2274 | 0.2252 | 0.2235 | 0.2222 | 0.2208 | 0.2195 |

Both are still falling by about 0.6% a pass at the end. Neither had finished learning the training set. A
lower training loss does not have to mean better held-out ranking, so this shows that more training is
possible, not that it would help. The summary model reaches a lower training loss than the network at every
pass.

## Interpretation

1. **The primary question has a provisional answer: no demonstrated gain.** The estimate is about a seventh
   of a point. The interval includes zero and excludes half a point.
2. **The network did not beat a model without a graph.** On hard input the two are indistinguishable. This
   is the comparison that matters for an architectural claim, and it is the reason a larger run is hard to
   justify on this evidence alone: even if more training lifted both above zero, the network would still
   have to pull ahead of the summary model.
3. **One secondary contrast favours the network** (clean input, +0.14 [0.01, 0.28] over the summary model),
   because the summary model slightly lowered clean-input recall and the network did not. It is one of six
   unadjusted contrasts and its interval nearly touches zero. I would not build on it.
4. **A pattern across three experiments.** P27b (evidence inside the network), the summary model and the
   shared-record network were three different attempts to get more out of the same path evidence than the
   small P27a scorer does. None improved on it by more than about 0.15 points. The simplest reading is that
   the P27a scorer already extracts most of what these path counts hold for ranking a fixed candidate list.
5. **Where the remaining room is.** No reordering of the current candidate lists can exceed 57.50%, because
   only 63.35% of hidden members are on the lists at all (P26). Rescoring architectures work under that
   ceiling. The larger unexplored quantity is which proteins reach the list.

## What this determines

- No evidence-sharing architecture advances to confirmation planning.
- Stage 2 is not required. It would be needed only to explain a gain, and there is none to explain.
- Whether to spend about two days of an 8-core machine on the declared budget is a judgment for the
  investigators. My view is in the covering message and in `P28_TO_P29_EXPLAINED.md`, section 8.
- The best system remains frozen P27a.

## Checks

- **Before any fit:** the pilot's 20 software checks pass in this environment; the declared adapter and
  timing gate ran on real data (`results/real_data_timing_gate.json`); the fast path listing equals P28's
  listing on 173,599 paths, and the two heaviest paths per cell equal those of the declared retention code
  in 3,406 cells.
- **During preparation:** the rebuilt reference reproduces P27a's committed hit count on all 17,904
  evaluation rows; every kept path passes the pilot's completeness and forbidden-record checks; no overlap
  group is on both sides of an outer fold.
- **Independent recheck** (`recheck_stage1.py`, written before the results): 53,712 hit counts recomputed
  from saved scores with no mismatch; the baseline rows equal committed P27a; all six contrasts and the
  decision are reproduced with a separate bootstrap.
- **Not checked twice:** the fits themselves. Each model was trained once.

## Deviations from the declared plan

All are in `AMENDMENT_1.md` and were fixed before any accuracy was seen: half the training clue draws, 8
passes instead of 15 with 4 queries per step instead of 16, graphs built once, an integer hash for the two
additional paths per cell, and two stages. One figure in the amendment proved optimistic after it was
committed: the share of path weight kept is 84.8% over all queries, not the 91% of the 20-query sample.

## Limits

- Reduced training budget; under-training cannot be excluded.
- The new parts were fitted on scores the frozen head had already seen (stated in the plan; the same for
  both arms; all accuracy is on held-out folds).
- Each candidate has its own graph, and the network sees 85% of path weight.
- Development evidence only. Intervals are unadjusted for the number of contrasts and use the percentile
  bootstrap whose calibration is still open.

## Files

`AMENDMENT_1.md`, `prepare_stage1.py`, `run_stage1.py`, `recheck_stage1.py`, `figures_stage1.py`,
`results/real_data_timing_gate.json`, `results/stage1/` (`summary.csv`, `contrasts.csv`, `decision.json`,
`fits.json`, `query_scores.csv.gz`, `scores/`, `checkpoints/`, `independent_recheck.json`),
`figures/fig1_stage1.{png,svg}`.

## Correction after review

Added 22 November 2026 after an external review (`../P30/review_sources/`). The text above is left as first
written. No number changes.

- **"Close to exhausted" is withdrawn.** Interpretation point 4 read three small results as a sign that the
  P27a scorer "already extracts most of what these path counts hold". The evidence is narrower: three
  particular extensions of the ranker added little. A perfect ordering of today's candidate lists would reach
  57.50% against 45.68% now, so 11.82 points of ranking room remain in principle. Candidate selection is a
  larger and less explored limit, and that is the reason for P30; it is not shown that ranking cannot improve.
- **The summary model's interval is not a positive finding.** Its unrounded lower end is +0.001 points, the
  interval's calibration is open, and six contrasts were examined.
- **Supported one-sentence summary:** at the amended training budget, explicitly connecting shared evidence
  records did not improve pathway completion beyond a comparably sized model given evidence summaries.
