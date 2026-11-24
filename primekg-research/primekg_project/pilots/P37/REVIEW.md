# P37: whole-universe pathway retrieval. Review of a delivered pilot

Reviewed by Claude (Anthropic), 23 November 2026, for Carol Kiekhaefer. The pilot was planned, coded and run
by another AI assistant working for Carol. It was not run by Claude. This is the second version of the
review. The first (commit `6a678c1`) had the results only.

**Sources.** The pilot reached the repository in three parts, all stored unedited:

| Part | What it holds | Where |
| --- | --- | --- |
| `P37_Rankings_and_Trained_Models.zip` | Result tables, 19,800 ranked lists, six retriever weight files | `received/` |
| Branch `research/pathway-disambiguation`, commits `b87c913` to `adaad88` | Plan, teacher plan, code | merged into this folder with its history |
| `P37_Repository_Package.zip` | Final code (as a patch), write-up, the ranker's weights and their origin, restore and check tools | this folder; guide and manifest in `provenance/recovery_package/` |

**Is the record complete?** Yes for P37. The plan, the code, the write-up and every weight needed to
re-score the pilot are now in the repository, and re-scoring them here reproduced the delivered lists (see
"The replay"). What is still outside the repository is listed at the end.

## In plain language

**What the pilot did.** The current system uses two fixed rules to pick 256 candidate proteins out of about
10,800, and a trained ranker then orders them. P37 asked whether a small trained model could pick a better
256. Its model looks at pathways that contain the supplied proteins and lets each pathway nominate its other
members. One version is told how many of the five supplied proteins a pathway contains; another is not. Every
list of 256, whoever picked it, was then ordered by the same frozen ranker.

**What it found.** No trained selector beat the rules. The main version scored 0.52 points lower when one
input is wrong, with an interval that just reaches zero. Telling the model how many supplied proteins a
pathway contains made no measurable difference to the answers.

**Why, according to its own breakdown.** The trained selectors replaced almost half of each list but found no
more hidden members than the rules did. And changing the list made the frozen ranker order the proteins that
stayed on it worse. That reordering, not the proteins added or dropped, accounts for the loss.

**What it means for the project.** This is the third result pointing the same way (after P30 and P31): the
choice of candidates cannot be improved on its own while the ranker stays frozen, because the ranker's view
of every candidate depends on which other candidates are on the list.

**How far to trust it.** The numbers are sound and now reproduced: the delivered weights and code, run on a
different machine, returned the same top 20 for 19,799 of 19,800 lists. The pilot covers one fold of five
(132 of 746 pathways), so its intervals are wide, and it is exploratory.

## Figures (drawn by Claude from the delivered tables)

![Retrievers against the rule list](figures/fig1_retrievers_against_rule_list.png)

*Figure 1. Change in Recall@20 against the rule list for each selector.*

![Where the loss comes from](figures/fig2_where_the_loss_comes_from.png)

*Figure 2. The pilot's own decomposition of the main result.*

## The design, confirmed from the plan and the code

- **Scope.** Outer fold 0 only. Selectors fitted on folds 1 to 4 (614 pathways in 348 groups, 2,456 examples);
  tested on 132 pathways in 88 groups; three seeds. Hard and clean input on four draws; two reduced-input
  conditions on one draw. The protocol calls the design exploratory.
- **`current`.** The package's own 256-candidate rule list (`evaluate.py` asserts equality with
  `retrieval.wide_pool`).
- **`set`.** 437 trainable weights. Each visible training pathway that contains a supplied protein sends a
  message to its members. The message weight depends on how many supplied proteins the pathway contains (one
  to five) and on its size band (10 to 24, 25 to 49, 50 to 100). A small head combines the messages with the
  vote rank, walk rank, degree and membership frequency and adds a bounded correction to the rule ordering.
  The correction starts at zero.
- **`additive`.** The same network with the count input held constant, so a pathway's message grows in
  proportion to the number of supplied proteins it contains. This is the control for "does the model need to
  know the count".
- **`cooccurrence`.** Not trained. Each candidate scores the sum, over visible pathways that contain it, of
  the number of supplied proteins in the pathway divided by the pathway's size.
- **`protected`.** The first 192 candidates of the rule ordering plus the 64 best others under `set`.
- **Training.** Per pathway: two examples with one wrong input, one with five genuine inputs, one with three.
  All hidden members are ranked against 96 highly ranked and 96 random unrecorded proteins. Pairwise loss, 15
  passes, batches of 32, AdamW at 0.003.
- **Masking.** `retriever.incidence` removes every fold-0 membership and every membership of the query's own
  overlap group, and raises an error if any survives. It is called for every training and test query.
- **Reduced inputs (`omit4`, `omit3`).** The first four or three of the clean query's supplied proteins are
  supplied; the omitted members return to the targets; only supplied proteins are excluded. This is the
  definition the first review inferred from the lists.
- **The ranker.** The fold-0 P31-B system as refitted by P35 on the other assistant's machine: partially
  fine-tuned MOTIF plus the 457-weight path-evidence scorer, one set of weights per seed, the same for all
  five selectors (`RANKER_PROVENANCE.md`).
- **Teacher diagnostic** (`TEACHER_PROTOCOL.md`, declared after the main result). Fold 0, draw 20, seed 11.
  The frozen ranker orders the union of the `current` and `set` lists (327 to 441 candidates) given five
  inputs, five plus two further true members, or five plus two matched non-members. "Cross-list accuracy" is
  the share of pairs, one recorded member found only by one selector and one unrecorded protein found only
  by the other, that the ranker orders correctly.

## Results (all recomputed from the delivered query table)

| Recall@20, fold 0 | One input wrong | All genuine |
| --- | --- | --- |
| `current` | 45.74% | 49.23% |
| `set` | 45.22% | 48.92% |
| `additive` | 45.28% | 48.89% |
| `protected` | 45.60% | 49.17% |
| `cooccurrence` | 43.31% | 46.94% |

| Contrast (points) | One input wrong | All genuine |
| --- | --- | --- |
| `set` minus `current` (the pilot's primary) | −0.52 [−1.00, +0.03] | −0.31 [−0.74, +0.06] |
| `additive` minus `current` | −0.46 [−0.94, +0.08] | −0.34 [−0.74, +0.03] |
| `set` minus `additive` | −0.06 [−0.15, +0.02] | +0.03 [−0.05, +0.10] |
| `protected` minus `current` | −0.14 [−0.45, +0.14] | −0.06 [−0.31, +0.17] |
| `cooccurrence` minus `current` | −2.43 [−3.46, −1.24] | −2.29 [−3.48, −1.23] |

`set` minus `current` on hard input by seed: −0.36, −0.68, −0.53. The protocol's threshold for advancing was
a gain of at least 1.5 points with the interval above zero. It was not met.

**Coverage.** `set` lists hold 71.70% of hidden members against 71.61% for the rule list (+0.09
[−1.09, +1.10]). `set` replaces 123 of 256 candidates per list, adding 1.29 recorded members and dropping 1.32.

**The decomposition of −0.52** (the pilot's, arithmetic confirmed): +0.31 from proteins newly on the list,
−0.22 from top-20 members dropped from the list, −0.61 among proteins that stayed on the list. Of 2,043 newly
listed recorded members, 80 reached the top 20 (3.9%).

**Reduced inputs** (one draw; `set` minus `current`): +0.26 [−0.44, +1.14] with four supplied; +0.15
[−0.59, +0.99] with three. `protected` minus `current` with three supplied: +0.42 [+0.05, +0.94].

**Teacher.** With two further true members supplied, recall on the remaining targets is 52.10% against 47.30%
with five inputs (+4.80 [+2.51, +7.55]) and 46.36% with two matched non-members.

## The replay (run by Claude, 23 November 2026)

No model was fitted. The delivered weights were restored with the package's own `tools/restore_ranker.py`
and the pilot's own scoring code was run on a different machine (`replay_check.py`, `compare_replay.py`,
`results_check/replay.json`).

| Replay | Result |
| --- | --- |
| All five selectors, all 12 shards, delivered weights (19,800 lists) | Same 256 candidates, same top 20 and same hit count in 19,799 lists. Same order at all 256 positions in 19,752. Recall@20 of every selector equal to the delivered value on both inputs (one `set` figure differs by 0.001). |
| Rule lists only, **the repository's recorded** fold-0 weights (3,168 ordinary lists) | The recorded hit count in 3,168 of 3,168. Recall 45.733% hard, 49.287% clean, the project's record. |
| Delivered weights against recorded weights | No network tensor identical. Largest difference 0.014 to 0.043 by seed, against a mean absolute weight of 0.074. Scorer weights differ by up to 0.053; its scaling constants are identical. |

Two things follow. First, the delivered files are sufficient to reproduce the pilot. Second, the cause of
the difference between the pilot's baseline and the project's record is now established: the other
assistant's scoring code is equivalent to the package's, and the whole difference comes from refitting the
fold-0 network, which does not reproduce bit for bit across machines. P35's note left this open.

## What was checked, and what came out

| Check | Result |
| --- | --- |
| First archive's checksums | 23 of 23 listed files match. `README.txt` is not in the manifest. |
| Second package's manifest | 96 of 96 files match. |
| Second package's results and retriever weights against the first archive | 23 of 23 files identical. |
| Second package's copy of the project package, `p33.py` and `p34.py` against the repository | 15 of 15 identical. |
| Research branch plus `provenance/P37_Final_Implementation.patch` against the package's code | Identical for all 12 code and note files they share. The patch adds the teacher code and two diagnostics and lets `rank_list` return scores. It does not change the primary evaluation. `RANKER_PROVENANCE.md` and `tools/` are new in the package. |
| Levels and 24 recall contrasts recomputed with the project's bootstrap (5,000 group resamples, seed 20261119) | Identical. |
| Every list against its query (19,800 lists) | No duplicates; no supplied or excluded protein on any list; targets, list coverage and hits all agree. |
| Decomposition arithmetic | +0.310 − 0.221 − 0.612 = −0.523, the primary estimate. |
| The three scorer weight files, which cannot be loaded in PyTorch's safe mode | Inspected without executing them. They call only array and tensor constructors. |
| `tools/restore_ranker.py` | Ran here without error. The package states it had not been executed before. |

## Corrections

1. **The baseline is a refit of P31-B, not the recorded P31-B.** The package now says this itself, correctly.
   Its hit counts differ from the record in 112 of 3,168 rows; recall is 45.744% against 45.733% (hard) and
   49.233% against 49.287% (clean). `checks.json`'s `baseline_256_order_exact_matches: 3168` compares P37
   with P35's own refit, not with the project's record. **Effect on P37's contrasts:** none, since every arm
   uses the same ranker.
2. **The delivered code does not run inside this repository as it stands.** `P35/omission.py` imports a
   module named `analyse`. Here that name resolves to `pilots/P33/analyse.py`, which the P33 and P34 imports
   place earlier on the path, and the import fails with `cannot import name 'interval'`. `evaluate.py` and
   `teacher.py` both depend on it. The other assistant's workspace held only `p33.py` from P33, so the clash
   did not appear there. The delivered files are left unedited. `replay_check.py` shows the workaround (load
   P35's file under that name first). The fix at source is to give P35's module a unique name.
3. **An error in the first version of this review.** It said the first archive was stored unedited. The six
   retriever weight files were in fact left out of the commit by the project rule that ignores `*.pt` files,
   and the review did not notice. They are stored now, with the six ranker weight files, through an exception
   in `.gitignore` (twelve files, 0.7 MB).
4. **Timing of the plan.** The README says the protocol was committed before fitting. The times are
   consistent with that: protocol committed 17:12:07 (Denver); retriever weight files stamped 17:13:48 and
   17:14:00 in the first archive; code committed 17:15:54 to 17:17:24; teacher plan committed 17:21:03 and
   teacher results stamped 17:23:22. They do not prove it, because a file time records the last write and an
   archive stores no time zone. If the order is as stated, the margin is under two minutes and the code was
   committed after the fits. The registration fixes the analysis. It allowed no review before the run.
5. **The Word report is described as illustrated.** It contains tables and no figures.
6. **The scorer files need PyTorch's unsafe loader** because they hold NumPy arrays. Saving the arrays as
   tensors would let them load in safe mode, as the retriever and network files do.
7. **`README.txt` in the first archive is not covered by its checksum manifest.**
8. **Numbering.** P35 is now stored and reviewed (`../P35/REVIEW.md`). The protocol reserves "P36" for a
   study that was proposed and not run; no P36 files exist.

## Cautions on interpretation

- **One fold.** 132 pathways in 88 groups. Intervals are about ±0.5 points, against ±0.15 for five-fold
  experiments. The primary interval reaches +0.03, so the fair statement is "no gain shown; the estimate is
  negative", not "the learned selector is worse".
- **Many comparisons.** The table has 72 contrasts. One recall contrast against the rule list has an interval
  above zero (`protected`, three supplied, one draw). On its own that is not evidence.
- **A detectable difference need not matter.** `set` minus `additive` on list coverage is +0.08 points
  [+0.02, +0.16] on hard input. It is distinguishable from zero and too small to affect the answers.
- **The teacher result is expected, and it is measured outside the ranker's training range.** Supplying two
  more true members gives the ranker more correct information, and the project already knows that replacing
  the wrong input with a true member is worth 3.6 points (46.14% to 49.75%). The ranker was trained on five inputs and 256 candidates; here it
  receives seven inputs and 327 to 441 candidates. One seed, one draw, declared after the main result. It
  shows that a better-informed ranking exists to imitate. It does not show that a five-input model can learn
  to imitate it.
- **The write-up proposes a next experiment (P38, distillation).** That is the other assistant's suggestion,
  not a decision recorded by the project.

## What the result adds

| Experiment | Selection changed by | Final Recall@20 with the frozen ranker |
| --- | --- | --- |
| P30 | Small trained models on rule scores and path counts | Fewer hidden members listed (−4.94 coverage points); not carried to ranking |
| P31 | A longer rule list (256) | +0.46; 9.9% of newly listed members reached the top 20 |
| P37 | A trained model over all proteins, pathway co-membership | −0.52 on one fold; 3.9% of newly listed members reached the top 20 |

The frozen ranker scores each candidate relative to the list it is in (rank and standardised scores within
the list, a query graph built from the list). A different list therefore changes its view of every candidate,
including those that stayed. P37's decomposition shows that effect outweighing what the new candidates bring.
This is a property of the ranker's construction; P37 did not test it directly. It supports judging any new
selector by the complete procedure with the ranker trained on the new lists, which is P32's primary
comparison, or making the ranker's inputs independent of the list.

The replay adds a number the project did not have: refitting the fold-0 system on another machine moves
Recall@20 by 0.01 points on hard input and 0.05 on clean input, and changes 3.5% of hit counts.

## Still outside the repository

1. `P35_Trained_Models_and_Detailed_Results.zip` (P35's trained corrections and per-query outputs). Not
   needed for P37.
2. A description of the machine both pilots ran on. `provenance/P35_environment.json` gives software versions
   and one thread per process.
3. The other four folds. P37 should be cited as "one fold, no gain shown" unless they are run.
