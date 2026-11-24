# P29 amendment 1: staged execution at a budget this machine can run

21 November 2026. Written by Claude (Anthropic) at Carol Kiekhaefer's request, after running the declared
real-data timing gate and **before any accuracy of any new arm was computed**. `EXPERIMENT_PLAN.md` was
written with OpenAI Codex assistance and is unchanged. Where this file and the plan differ, this file governs.
Everything in the plan that is not mentioned here stands.

## In plain language

The plan trains four new models, five times over (once per held-out fold), with three random seeds each: 60
training runs. Before training, the plan requires a timing check on 20 real queries. That check has now been
run on the real study files. The code works, but the declared amount of training would take this project's
2-core machine about a week. The plan anticipated this and says to amend before looking at any accuracy.

This amendment keeps the scientific question, the models, the data splits and the decision rule. It changes
how much training each model gets and the order in which the models are run:

- **Stage 1** answers the primary question: does the new shared-record network improve on our best system?
  It also runs the cheapest control, a plain model of the same size that is given summary statistics.
- **Stage 2** runs the two controls that say *why* a gain occurred. They cost two and a half times as much
  as stage 1 and matter only for attributing a gain to shared structure.

## What the gate showed (no accuracy)

| Measured on real training queries of outer fold 0 | Value |
| --- | ---: |
| Adapter: rebuilt reference against P27a's committed hit counts | all exported evaluation queries match |
| Software checks in this environment (PyTorch 2.8.0) | 20 of 20 pass |
| Declared timing gate, per query (load, build, forward, backward) | 0.32 s |
| Of which: loading and checking the query file | 0.07 s |
| Of which: building the graph in Python, shared / separate copies | 0.20 s / 0.25 s |
| Of which: forward and backward, shared / separate copies | 0.09 s / 0.14 s |
| Candidates per query | 117 |
| Graph size, shared | 16,600 nodes, 43,800 directed links |
| Graph size, separate copies | 29,300 nodes, 70,700 directed links |
| Complete paths per candidate: listed (median) / kept (median, maximum) | 424 / 56, 114 |
| Share of total path weight carried by the kept paths | 91% |
| Export time per query | about 3.5 s |

**Cost of the plan as declared.** One fit is 15 passes over about 2,388 training queries, 35,820 query steps.
Across the four arms a query step costs about 1.0 s as written (graphs rebuilt each step), so 15 fold-and-seed
jobs come to roughly 150 core-hours, plus about 17 core-hours to export. With graphs built once and cached, a
query step costs 0.31 s across the four arms and the total is about 47 core-hours. On two cores that is one
to four days.

## Changes

### 1. Graphs are built once and cached (engineering only)

`prepare_stage1.py` lists paths, keeps the same number per cell, and calls this pilot's own
`evidence_graph.validate_paths`, `descriptors`, `build_graph` and `models.pack`, unchanged, once per query.
It stores the packed graph in compact integer arrays that reproduce the tensors exactly. Two gates run before
anything is prepared: the faster path listing must equal P28's listing path for path, and the two heaviest
paths per cell must be the ones `evidence_graph.retain_paths` keeps. The reference model must again reproduce
P27a's committed hit count for every evaluation query.

### 2. The hash that picks the two additional paths

The plan keeps, per cell, the two heaviest paths and two more "selected by a stable hash". The declared code
uses SHA-256 of a text form of every path, which is the slowest part of the export. Stage 1 uses a fixed
64-bit integer hash of the path's records instead. It is equally label-free and repeatable. The two heaviest
paths are unchanged; the two additional paths are generally different ones from those the declared code
would pick. Every arm uses the same kept paths.

### 3. Training budget

| | Declared | Stage 1 and stage 2 |
| --- | --- | --- |
| Training clue draws | 20, 21, 22, 23 | 20, 21 |
| Training queries per fold | about 2,388 | about 1,194 |
| Passes | 15 | 8 |
| Queries averaged per optimiser step | 16 | 4 |
| Optimiser steps per fit | about 2,239 | about 2,388 |
| Query steps per fit | 35,820 | 9,552 |
| Optimiser, learning rate, weight decay, loss, seeds, initial weights | as declared | unchanged |
| Evaluation | all four draws, hard and clean, five folds | unchanged |

The number of optimiser steps is kept. Each step averages 4 queries instead of 16, so its gradient is noisier,
and the models see half the clue draws. This is less training evidence than declared. Under-training would
bias every new arm toward "no gain" and cannot be excluded in advance. To make it visible, the mean training
loss of every pass is saved and reported.

### 4. Two stages

- **Stage 1:** `baseline` (frozen P27a), `summary`, `shared`. All five folds, seeds 11, 17, 31.
- **Stage 2:** `unrolled` (separate path copies) and `scrambled` (exchanged evidence), same budget, same
  cached paths, same code.

The plan reports the structure controls "even if the primary fails". This amendment changes that: stage 2 is
**required** before any statement that shared structure is the reason for a gain, and is **optional** if the
stage-1 primary screen does not pass. Looking at stage 1 before stage 2 changes nothing in stage 2: its code,
paths and budget are fixed here.

### 5. Decision in stage 1

The primary contrast and the clean safeguard are exactly as declared: `shared - baseline` on hard input with
the lower end of the 95% interval above zero, and on clean input with the lower end above -0.5 points.

| Stage 1 outcome | Statement |
| --- | --- |
| Primary and clean safeguard pass | Predictive screen passed at the stage-1 budget. Attribution to shared structure is unresolved until stage 2. `shared - summary` is reported. |
| Primary does not pass | Screen not passed at the stage-1 budget. Report the estimate, the interval and the training-loss curves. No claim of equivalence, and no claim that the architecture cannot help with more training. |

The plan's first row ("advance the evidence-sharing architecture") cannot be reached in stage 1.

## Observations about the design that do not change it

These affect how results should be read. None is a change to the protocol.

1. **The shared-versus-separate comparison is narrow by construction.** Every node in both networks carries
   the share of kept path weight that passes through it, and both networks receive the 30 descriptors, which
   include how concentrated the weight is on single records. So the separate-copies control already knows how
   heavily each record is shared. The two differ only in whether messages can meet at a shared node. A tie in
   stage 2 would not show that sharing is unimportant; it would show that merging nodes adds nothing beyond
   those attributes.
2. **Each candidate has its own graph.** No message passes between candidates, so the network cannot learn
   by comparing candidates. This matches the declared design and differs from P27b's inside design.
3. **The new part is fitted on scores that the frozen head has already seen.** The plan states this. It is
   the same for every arm, and all reported accuracy is on the held-out fold.
4. **The new network sees 91% of path weight, not all of it.** The frozen reference keeps its full evidence.

## What has been seen at the time of this amendment

The timing and size figures above, and that the rebuilt reference matches committed hit counts.

One code test touched real queries: the stage runner was run on six queries per split of outer fold 0 for 12
query steps, to check that it runs end to end. The new arms' residuals were still essentially zero and their
hit totals equalled the baseline's (40 hard, 44 clean) in every arm. Apart from that test, no score, loss or
accuracy of `summary`, `shared`, `unrolled` or `scrambled` on any real query has been computed.

## Files added by this amendment

`prepare_stage1.py` (graphs, once), `run_stage1.py` (fit, evaluate, analyse), `recheck_stage1.py` (independent
recomputation of Recall@20 and the contrasts). The declared files are not edited.
