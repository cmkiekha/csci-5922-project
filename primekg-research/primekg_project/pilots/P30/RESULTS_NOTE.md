# P30: results

22 November 2026. Plan: `EXPERIMENT_PLAN.md`, committed before any code; code and gates committed before any
measurement. Review that led here: `REVIEW_ASSESSMENT.md` and `review_sources/`.

## In plain language

**What this experiment was.** Our system works in two steps. A *retriever* picks about 115 proteins out of
10,843 to consider, using two fixed rules. A *ranker* (the graph neural network, the rules and the path
evidence scorer) orders them and reports 20. Only 63% of a pathway's hidden members are on the list the
retriever hands over. P30 asked three things: what a longer list would give, whether a small trained model
picks a better list than the rules at the same size, and whether a better list becomes better final answers.

**Objective.** Separate "consider more proteins" from "choose them better", and see which, if either,
reaches the final top 20.

**What we found.**

![Coverage by list size, and final Recall@20 from the unchanged ranker](figures/fig1_retrieval.png)

- **The trained retrievers were worse than the rules.** At today's list size the best of them put 58.4% of
  hidden members on the list against 63.4% for the rule list: **−4.9 points [−6.3, −3.5]**. The declared
  screen is not passed, and the difference is in the wrong direction.
- **A longer rule list helps, and the benefit reaches the final answers.** Doubling the list to 256 raises
  the share of hidden members on it from 63% to 73%. Passed through our existing ranker, with nothing
  retrained, it raised final Recall@20 by **+0.77 points [0.38, 1.19]**.
- **Almost no hidden member is out of reach.** 99.6% have at least one counted path to a supplied protein and
  all have a non-zero rule score. They are outranked, not invisible.

**How to read this.** By the rule fixed in advance, we keep the rule retriever. The result is about *this*
trained retriever, and its weakness is probably in how I built it (see "Why the trained retrievers lost").
The practical finding is the other one: the ranker has been choosing among too few candidates, and a simple
change to the retriever gave about three quarters of the gain that all of the path-evidence work gave.

**What this does not show.** It does not show that learning cannot improve retrieval. The longer-list gain
is a secondary result on one clue draw, measured with a ranker that was never trained on long lists. It is
development evidence on training pathways; the reserved pathways were not read.

## Record

- **Status:** Completed. 746 training pathways, five outer folds, strict evidence policy (nested), hard
  input. Retrieval evaluated on all four clue draws (2,984 queries); the complete-system stage on clue draw
  20 (746 queries, three seeds). No development or reserved pathway was read.
- **Trained retrievers:** 45 models (three kinds, five folds, three seeds) with 97, 425 and 425 weights,
  fitted with P27a's fitting functions on 5,968 training queries. A training query supplied 367 proteins on
  average, of which 26 were hidden members. Each fit took about 35 seconds.

### Stage A: a longer rule list

| Candidates on the list | Hidden members on it | Best possible Recall@20 from it |
| ---: | ---: | ---: |
| 115 (today, average) | 63.4% | 57.5% |
| 128 | 64.7% | 58.4% |
| 256 | 72.9% | 63.7% |
| 512 | 79.4% | 67.5% |

With every hidden member available the best possible Recall@20 is 79.35%, because many queries have more
hidden members than 20 answers can hold (25.7 on average).

### Stage B: trained retrievers against the rule list at equal size

Hidden members on the list (coverage):

| Retriever | Today's size | 128 | 256 |
| --- | ---: | ---: | ---: |
| Rule list | 63.4% | 64.7% | 72.9% |
| Trained, rule scores only | 57.1% | 57.5% | 60.2% |
| Trained, + path evidence merged over supplied proteins | 58.1% | 59.0% | 64.6% |
| Trained, + path evidence kept apart by supplied protein | 58.4% | 59.3% | 65.3% |

| Contrast (coverage, percentage points) | Today's size | 256 | By seed, today's size |
| --- | --- | --- | --- |
| **Evidence by clue minus rule list (primary)** | **−4.94 [−6.30, −3.54]** | −7.59 [−8.82, −6.48] | −3.59, −5.38, −5.85 |
| Rule scores only (trained) minus rule list | −6.24 [−7.60, −5.03] | −12.75 [−13.96, −11.53] | −0.28, −6.93, −11.51 |
| Evidence by clue minus rule scores only | +1.30 [0.20, 2.35] | +5.17 [3.94, 6.39] | −3.31, +1.55, +5.66 |
| Evidence by clue minus evidence merged | +0.33 [−0.27, +0.97] | +0.68 [0.10, 1.28] | +2.41, −1.34, −0.08 |

The list ceilings move the same way (`results/contrasts.csv`).

### Stage C: the unchanged ranker given each list (clue draw 20)

| List | Size | Hidden members on it | Final Recall@20 |
| --- | ---: | ---: | ---: |
| Today's list | 115 | 63.1% | 45.11% |
| Trained retriever, same size | 115 | 57.9% | 45.12% |
| Rule list | 256 | 73.1% | 45.88% |
| Trained retriever | 256 | 64.7% | 45.32% |

| Contrast (final Recall@20, points) | Estimate | By seed |
| --- | --- | --- |
| Trained list minus today's list, same size | +0.01 [−0.51, +0.57] | +0.31, +0.01, −0.28 |
| Rule list of 256 minus today's list | **+0.77 [0.38, 1.19]** | +0.83, +0.79, +0.70 |
| Trained list minus rule list, both 256 | −0.57 [−1.07, −0.09] | −0.52, −0.45, −0.74 |
| Trained list of 256 minus today's list | +0.21 [−0.35, +0.78] | +0.32, +0.34, −0.04 |

With the 256-candidate rule list the ranker found more hidden members than with today's list in 492 of 2,238
pathway-and-seed evaluations, fewer in 321 and the same number in 1,425 (20,453 hits against 20,220).

### Decision, by the table in the plan

Primary: **not passed.** Statement: *learning from these features does not beat the rules at equal list
size; keep the rule retriever.* The conditional graph-network retriever stage depended on the primary
passing and is not triggered.

## Interpretation

1. **Keep the rule retriever.** Every trained retriever was worse than the rule list at every size.
2. **Path evidence does carry retrieval signal.** Adding it to the trained rule-scores model gained 1.3
   points of coverage at today's size and 5.2 points at 256. It was not enough to reach the rule list.
3. **Keeping the supplied proteins apart mattered little here:** a third of a point at today's size, with an
   interval that includes zero, and clearer only at 256. The seeds disagree in sign.
4. **A longer list is the first change since path evidence to move the final number.** The ranker was
   trained on lists of about 115. Given 256 it had to work on inputs it had not seen, and it still gained
   0.77 points. For scale, path evidence gave +1.03 (P27a). This is a secondary contrast on one clue draw,
   so it is a lead, not a finding to build a claim on.
5. **Coverage is not the whole story.** At today's size the trained list held five points fewer hidden
   members than the rule list, yet the ranker returned the same final recall from both. Some members reach a
   list without ever reaching the top 20. Which members a list holds matters, not only how many.
6. **The members are reachable.** Nearly every hidden member has a counted path and a rule score. The limit
   is how they are ordered among 10,843 proteins.

### Why the trained retrievers lost (my design; not tested)

The trained models were given the two rule scores and still could not match a list built from those same
scores. Three features of my design are the likely reasons:

- **Inputs with little resolution at the top.** A protein's rule position was supplied as a fraction of
  10,843. The whole of today's list lies in the first 1% of that scale.
- **A training target that is not the task.** The loss rewards putting members above non-members on average,
  over a sample of about 367 proteins. The task is to get members into the first 115 of 10,843.
- **The rule list is "best of either rule".** A protein enters if *either* rule places it high. A small
  smooth model on standardised scores does not reproduce that. The trained rule-scores model also varied
  widely between seeds (−0.3, −6.9, −11.5), which is a sign of unstable fitting, not of a stable weakness.

So the declared conclusion stands for this retriever, and I would not generalise it to learned retrieval.
A fair second attempt would give the model the rule ordering itself, so that it can at least reproduce
today's list, and would train it for the top of the list.

## What this determines

- The rule retriever stays. No trained retriever advances.
- The best system is still frozen P27a on today's lists. The 256-candidate result was obtained with a ranker
  working outside its training conditions and is not a new system.
- For the investigators to decide (my view is in the covering message): the most direct follow-up is to
  refit the ranker on 256-candidate rule lists and test it as a complete procedure against P27a.

## Checks

- **Gate, before measurement** (`results/gate.json`, 30 queries): the ranking form of the rule reproduces
  today's saved list in all 30; universe-wide evidence equals the saved P27a evidence exactly on today's
  candidates; the rebuilt ranker reproduces the saved scores.
- **During the run:** for every query the rule ranking is asserted to reproduce today's list and the count
  of hidden members to equal the benchmark's. In stage C the ranker rebuilt on today's list reproduces the
  saved P27a scores exactly and the same top 20 for all 746 queries (`results/stage_c_checks.json`).
- **Independent recheck** (`recheck.py`, written before the results): 92,504 list rows and 8,952 top-20 hit
  counts recomputed with no mismatch; the rows for today's list equal P27a's committed hit counts; 16
  contrasts and the decision are reproduced with a separate bootstrap.
- **Computed once:** the features, the 45 fitted retrievers and the ranker's rescoring of new lists.

## Deviations

None from the plan. The reasons offered for the trained retrievers' loss were formed after seeing the result
and are labelled as untested.

## Limits

- Recorded membership is the only label. A list that brings in true but unrecorded members gets no credit.
- Stage C uses one clue draw and frozen weights. A different list changes the ranker's inputs, so absolute
  changes from today's 45.1% mix better candidates with a ranker off its training conditions.
- Hard input only. Development evidence on training pathways. Intervals are unadjusted for the number of
  contrasts and their calibration is still open.

## Files

`EXPERIMENT_PLAN.md`, `protocol.json`, `REVIEW_ASSESSMENT.md`, `review_sources/`, `p30.py`, `recheck.py`,
`figures.py`, `results/` (`summary.csv`, `contrasts.csv`, `decision.json`, `retrieval.csv.gz`,
`stage_c.csv.gz`, `stage_c_scores.npz`, `stage_c_checks.json`, `gate.json`, `independent_recheck.json`),
`figures/fig1_retrieval.{png,svg}`.

## Corrections after review

Added 22 November 2026 after an external review (`../P31/review_sources/`). The text above is left as first
written. No number changes.

1. **One of my explanations for the trained retrievers' loss was wrong.** I wrote that a rank given as a
   fraction of 10,843 has "little resolution at the top". Dividing by a constant keeps the ordering, and the
   features are standardised afterwards, which largely cancels the rescaling. It may affect optimisation;
   loss of resolution is not demonstrated. Likewise a small network *can* represent "the better of two
   ranks". What the result shows is that this training recipe did not learn it reliably.
2. **The small retrievers' failure is not a reason to require them to succeed before a graph-network
   retriever is tried.** They had 97 or 425 weights and learned from precomputed summaries; they did not
   learn how information travels through the graph. The condition in the plan was a matter of cost.
3. **The +0.77 belongs to the whole wider-list procedure.** A different list also rebuilds the local graph,
   the candidate representations and the standardised features. It is not yet shown to come only from more
   proteins being allowed to compete. Comparing lists of equal size controls size, not composition.
4. **Reachable is not identifiable.** That 99.6% of hidden members have a counted path does not mean they can
   be told apart: many non-members have such paths too. Supported wording: most recorded answers have some
   graph evidence, and the difficulty is distinguishing it from the evidence of competing proteins.
5. **45.11% on clue draw 20 is not a fall from 45.68%.** The two summarise different sets of clue draws.

## Update after P31 (22 November 2026)

P31 passed the 256-candidate rule list through the frozen ranker on all four clue draws and on clean input.
The gain over today's list is +0.46 points of Recall@20 (95% interval 0.24 to 0.71) on hard input and +0.57
(0.26 to 0.94) on clean input. The +0.77 reported above, on clue draw 20 alone, was the most favourable of
the four draws (+0.77, +0.23, +0.27, +0.56). Refitting the final scorer on 256-candidate lists added nothing
detectable. See `../P31/RESULTS_NOTE.md`.
