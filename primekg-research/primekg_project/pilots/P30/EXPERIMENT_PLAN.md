# P30: can a learned retriever find pathway members that our rules never consider?

Plan written 22 November 2026 by Claude (Anthropic) at Carol Kiekhaefer's request, developed from an external
review's proposal (`review_sources/`, `REVIEW_ASSESSMENT.md`). Written **before any P30 code exists and before
anything is measured**. The decision rule below is fixed by this file.

## In plain language

**Two jobs.** Our system works in two steps. A *retriever* picks about 115 proteins out of 10,849 to consider.
A *ranker* then orders those 115 and reports the top 20. Every experiment since P23 has worked on the ranker.
The retriever is still two fixed rules.

**Why that matters.** Only 63% of a pathway's hidden members are on the list the retriever hands over. The
other 37% cannot be found however good the ranker is.

**What P30 does.** It trains a small model to do the retriever's job: score every protein in the graph for a
query and keep the best. It then asks three questions in order.

| Stage | Question | How |
| --- | --- | --- |
| **A. Measure** | How much would we gain just by making the rule list longer? | Extend today's rule to 128, 256 and 512 candidates. Count how many hidden members are on the list. |
| **B. Learn** | At the **same list size**, does a learned retriever bring in more hidden members than the rules? | Train small retrievers on evidence available for every protein. Compare with the rule list at equal size. |
| **C. Use** | Does a better list become better final answers? | Pass the new lists through our existing ranker, unchanged, and measure Recall@20. |

**Objective.** Find out whether learning improves which proteins are considered, separately from considering
more of them, and whether that improvement reaches the final top 20.

**What it cannot show.** A protein that is not a recorded member may still be a true member; the retriever is
trained and scored on recorded membership only. Everything here is development evidence on training pathways.

## Why this, and why a small model first

- P27b and P29 tried three ways of getting more out of the ranker. None improved on frozen P27a by more than
  about 0.15 points. That does not show ranking cannot improve (a perfect ranker would reach 57.50%). It does
  make the untested step the better next investment.
- P29's sharpest lesson: a plain model given summaries did as well as the graph network. So the first
  learned retriever here is the plain one. If it helps, it becomes the comparator that any graph-network
  retriever must beat. If it does not, a graph network working from the same graph has a harder case to make.
- A graph network that propagates signals from the five supplied proteins through the whole graph (the
  NBFNet and BioPathNet family the review recommends) is declared below as the conditional next stage. On
  this project's 2-core machine it cannot be trained at an adequate budget in one session. The small
  retriever can.

Learning to retrieve with path-based evidence is established practice. What is tested here is whether it
helps in this task, under the strict evidence policy, against the project's own rule retriever at equal size.

## What is fixed

- **Data:** the 746 training pathways, five outer folds, strict evidence policy `strict-v1`, hard input.
  Retrieval is evaluated on all four clue draws (2,984 queries). The 134 development and 125 reserved
  pathways are not read.
- **Universe:** for a query, every protein except those the benchmark excludes (the supplied proteins and
  the member that was replaced). About 10,843 proteins.
- **Hidden members:** the pathway's recorded members that are not excluded.
- **Strict evidence:** for a query from fold j used to train the retriever for outer fold o, every membership
  record of folds j and o is deleted before any feature is computed. For evaluation of fold o, every
  membership record of fold o is deleted. This is the nested rule of P26 to P29.

## The retrievers

| Name | What ranks the universe | Trained? |
| --- | --- | --- |
| **Rule list** | Today's method written as a ranking: a protein's better position under the two rules (pathway vote, network walk). At today's size it must reproduce today's list exactly. | No |
| **Learned, rules only** | A small network on the two rule scores (standard score and rank position of each, over the universe). | Yes |
| **Learned, evidence merged** | The same plus the eight path-evidence types summed over the five supplied proteins. | Yes |
| **Learned, evidence by clue** | The same plus the eight path-evidence types kept apart by supplied protein and pooled without regard to order (the P27a scorer's design). | Yes |

- Path evidence is the P27a quantity, computed here for every protein instead of 115. It is scaled within a
  query by its mean over the universe.
- Training: the P27a fitting procedure unchanged (query-balanced pairwise loss, 15 passes, learning rate
  0.003, 64 queries per step), seeds 11, 17, 31, clue draws 20 and 21. For each training query the model
  sees all hidden members, the 128 best proteins under each rule, and 128 proteins drawn at random. The
  draw uses a fixed seed and no label.
- The three learned retrievers have 97, 425 and 425 weights.

## Sizes

Three list sizes for every retriever: **matched** (exactly the number of candidates today's list has for
that query, about 115), **128** and **256**. Stage A also reports the rule list at 512.

## Measures

- **Coverage:** share of a query's hidden members that are on the list.
- **List ceiling:** the best Recall@20 any ranker could reach from the list: min(20, hidden members on the
  list) divided by hidden members.
- **Stage C, final Recall@20:** from the existing ranker applied to the list.

A pathway's value is the mean over its clue draws and seeds. Intervals are 95%, from 5,000 resamples of
overlap groups, as in P26 to P29.

## Stage C in detail

The existing ranker (MOTIF, the two rules, the P27a scorer; weights frozen) is applied to a new candidate
list: the local graph is rebuilt around the list, the network's representations and all features are
recomputed, and the top 20 are read off. Clue draw 20 only, three seeds, 746 pathways. Four lists:

| List | Size |
| --- | --- |
| Today's list (must reproduce the saved P27a scores) | matched |
| Learned, evidence by clue | matched |
| Rule list | 256 |
| Learned, evidence by clue | 256 |

The ranker was trained on today's lists. A different list changes its inputs, so an absolute change from
today's 45.7% mixes two things: better candidates, and a ranker working off its training conditions. The
comparison that separates them is **rule list against learned list at the same size**, both through the same
frozen ranker.

## Decision rule, declared now

**Primary:** coverage at matched size, learned retriever with evidence by clue minus the rule list. Screen:
the lower end of the 95% interval above zero.

| Outcome | Reading | Action |
| --- | --- | --- |
| Primary passes, and at matched size the learned list gives higher final Recall@20 than today's list through the frozen ranker (interval above zero) | Learned retrieval finds more members and the existing ranker can use them without retraining. | The learned retriever with the frozen ranker becomes a candidate complete procedure. Run the conditional next stage. |
| Primary passes, final Recall@20 does not improve | The list is better but the frozen ranker does not exploit it. | One declared follow-up: refit the ranker on the new lists. No claim of an end-to-end gain. |
| Primary does not pass | Learning from these features does not beat the rules at equal size. | Keep the rule retriever. A graph-network retriever would need to bring information these features lack. |

Reported whatever the row: learned rules-only minus rule list (does learning to combine the rules help),
evidence by clue minus rules only (does path evidence help retrieval), by clue minus merged (does keeping
the supplied proteins apart help), all at each size, with list ceilings.

**Conditional next stage, declared for the record and not part of this run:** a query-conditioned graph
network that propagates from the five supplied proteins over the whole permitted graph, in merged and
clue-preserving forms, judged against the best learned retriever of this pilot **at the same list size**.
It starts with a real-data timing gate. After it, the complete procedure is chosen and the
reserved-pathway protocol is frozen. No further retrieval family is opened.

## Gates before any measurement

1. **The rule list reproduces today's list.** At matched size, the ranking form of the rule must give
   exactly the saved candidate list for every query checked.
2. **Universe-wide evidence is right.** For the candidates of today's list it must equal the evidence P27a
   saved, to floating-point precision.
3. **Hidden members.** The number of non-excluded recorded members must equal the benchmark's count for
   every query.
4. **Folds.** No overlap group is on both sides of an outer fold; every training feature is computed with
   both folds' membership records deleted.
5. **Stage C reproduces the saved system.** With today's list, the rebuilt pipeline must reproduce the saved
   P27a scores within 1e-4 and the same top 20, for every query.
6. **Recheck written before the results.** It recomputes coverage, ceilings and Recall@20 from the saved
   lists and scores with separate code and its own bootstrap.

## What has already been seen

All results of P26 to P29, including today's coverage (63.35%), list ceiling (57.50%) and the best possible
Recall@20 with every member available (79.35%). The time to compute rule scores for one query (0.06 s). No
rule list longer than today's has been measured, no universe-wide evidence has been computed, and no
retriever has been trained.

## Limits known in advance

- Recorded membership is the only label. A retriever that brings in true but unrecorded members gets no
  credit.
- The learned retrievers do not use the graph network. Stage C does, through the ranker.
- Stage C uses one clue draw and frozen weights; its absolute numbers carry the caveat above.
- Hard input only. Clean input is not evaluated in this pilot.
- Training pathways only: selection evidence, not confirmation. Intervals unadjusted for the number of
  contrasts; calibration of the interval is still open.

## Compute

About one hour on two CPU cores.

## Files

Now: `EXPERIMENT_PLAN.md`, `protocol.json`, `REVIEW_ASSESSMENT.md`, `review_sources/`. Before measurement:
`p30.py`, `recheck.py`, gate results. After: `results/`, `figures/`, `RESULTS_NOTE.md`.
