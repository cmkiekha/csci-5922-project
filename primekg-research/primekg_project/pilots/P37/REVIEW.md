# P37: whole-universe pathway retrieval. Review of a delivered pilot

Reviewed by Claude (Anthropic), 23 November 2026, for Carol Kiekhaefer. The pilot was not run by Claude. It
arrived as `P37_Rankings_and_Trained_Models.zip`, stored unedited in `received/`. This review is based on the
delivered tables, rankings and weight files and on checks against the project's own package
(`verify_delivery.py`, `results_check/`).

**The archive holds results only. The pilot's plan, code and write-up were not in it.** What the experiment
did is therefore partly reconstructed from its files. Everything reconstructed is marked as such below.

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

**How far to trust it.** The numbers are internally sound: every one I could recompute came out exactly. The
pilot covers one fold of five (132 of 746 pathways), so its intervals are wide, and its design cannot be
fully confirmed without the plan and code.

## Figures (drawn by Claude from the delivered tables)

![Retrievers against the rule list](figures/fig1_retrievers_against_rule_list.png)

*Figure 1. Change in Recall@20 against the rule list for each selector.*

![Where the loss comes from](figures/fig2_where_the_loss_comes_from.png)

*Figure 2. The pilot's own decomposition of the main result.*

## What was delivered

| Item | Content |
| --- | --- |
| `results/queries.csv.gz` | 19,800 rows: one per query, seed and arm, with hits, list coverage and turnover counts. |
| `results/rankings.npz` | The 256 candidates of every row, in the order the ranker gave them. |
| `results/scores.csv`, `contrasts.csv`, `by_seed.csv`, `per_pathway.csv` | Levels, 72 paired contrasts with intervals, and breakdowns. |
| `results/turnover*.csv`, `entrant_rank_bins.csv`, `union_opportunity.csv`, `named_changes.csv` | What changed on the lists and where new entrants landed. |
| `results/teacher_*.csv` | A side experiment with extra supplied proteins. |
| `results/checks.json`, `model_checks.json` | The pilot's own checks. |
| `checkpoints/` | Six weight files: `set` and `additive`, three seeds each. |

## The design, as far as the files show it

Stated in the archive or confirmed by recomputation:

- **Scope.** Outer fold 0 only. Fitted on 614 pathways (2,456 queries); tested on 132 pathways in 88 overlap
  groups; three seeds. Hard and clean input on four draws; two reduced-input conditions on one draw.
- **Procedure.** Each arm selects 256 candidates. All lists are ordered by one frozen ranker. Recall@20, list
  coverage and list ceiling are reported, with the project's bootstrap.
- **Arms.** `current` (the rule list), `set`, `additive`, `protected`, `cooccurrence`.

Reconstructed, not stated:

- **`set` and `additive`.** The weight files hold a two-stage model with 437 trainable weights (2 to 16 to 4,
  then 8 to 32 to 1) and a fixed table of fifteen "edge contexts". In `set` the first context value runs from
  0.2 to 1.0; in `additive` it is always 0.2. With `model_checks.json` (features from a hypergraph, pooled as
  an incidence sum, residual starting at zero), the reading is: each visible pathway passes a learned message
  to its member proteins; `set` tells the model what fraction of the five supplied proteins the pathway
  contains, `additive` treats each shared protein the same; the result is added to the rule ordering.
- **`cooccurrence`.** Its lists are identical across seeds, so it is not a trained model.
- **`protected`.** Not defined in the archive. It replaces 47 candidates per list on average, against 123 for
  `set`.
- **Reduced inputs (`omit4`, `omit3`).** Not defined in the archive. Every one of their 3,960 lists is
  consistent with this reading and with no simpler one tried: the first four or three of the clean query's
  supplied proteins are supplied, and the omitted members return to the targets.
- **Teacher tables.** Two further true members are supplied (and removed from the targets), against two
  matched non-members and against five inputs. "Cross-list accuracy" is not defined in the archive.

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

`set` minus `current` on hard input by seed: −0.36, −0.68, −0.53.

**Coverage.** `set` lists hold 71.70% of hidden members against 71.61% for the rule list (+0.09
[−1.09, +1.10]). `set` replaces 123 of 256 candidates per list, adding 1.29 recorded members and dropping 1.32.

**The decomposition of −0.52** (the pilot's, arithmetic confirmed): +0.31 from proteins newly on the list,
−0.22 from top-20 members dropped from the list, −0.61 among proteins that stayed on the list. Of 2,043 newly
listed recorded members, 80 reached the top 20 (3.9%).

**Reduced inputs** (one draw; `set` minus `current`): +0.26 [−0.44, +1.14] with four supplied; +0.15
[−0.59, +0.99] with three. `protected` minus `current` with three supplied: +0.42 [+0.05, +0.94].

**Teacher.** With two further true members supplied, recall on the remaining targets is 52.10% against 47.30%
with five inputs (+4.80 [+2.51, +7.55]) and 46.36% with two matched non-members.

## What was checked, and what came out

| Check | Result |
| --- | --- |
| Checksums | 23 of 23 listed files match. `README.txt` is not in the manifest. |
| Levels recomputed from the query table | Identical. |
| 24 recall contrasts and intervals recomputed with the project's procedure (5,000 group resamples, seed 20261119) | Identical. The pilot used the project's bootstrap. |
| Every list against its query (19,800 lists) | No duplicates; no supplied or excluded protein on any list; targets, list coverage and hits all agree. Hard and clean inputs are the package's own queries. |
| Decomposition arithmetic | +0.310 − 0.221 − 0.612 = −0.523, the primary estimate. |
| Weight count | 437 in each weight file, as stated. |
| `current` list membership against the package | Identical for 3,168 of 3,168 lists. |
| `current` ordering against the project's P31-B, recomputed here | **Not identical.** See correction 1. |

## Corrections

1. **The baseline is a close copy of P31-B, not the recorded P31-B.** `checks.json` reports
   `baseline_256_order_exact_matches: 3168` and the README says the lists are "sorted by the frozen P31-B
   ranker". The membership of the lists matches the project's exactly. The order within them does not: it is
   identical in 0 of 3,168 lists, the top 20 is identical in 2,703 (85%), and the hit count equals the
   project's record in 3,056 rows (96.5%), never differing by more than 2. Macro recall over hard and clean
   input is 47.49% against 47.51% on record. Seed 11 accounts for 71 of the 112 differing rows. The likely
   cause is a ranker refitted or run on a different machine; the archive does not say. **Effect:** none on
   P37's contrasts, since every arm uses the same ranker. Its levels sit 0.02 points below the record, and the
   check's name should say "membership", not "order".
2. **The two reduced-input conditions are not defined** in the archive. The definition above is inferred and
   verified against every list, but should be confirmed against the plan.
3. **`README.txt` is not covered by the checksum manifest.**
4. **Numbering.** The repository has no P35 or P36. If those pilots exist, they are not stored.

## Cautions on interpretation

- **One fold.** 132 pathways in 88 groups. Intervals are about ±0.5 points, against ±0.15 for five-fold
  experiments. The primary interval reaches +0.03, so the fair statement is "no gain shown; the estimate is
  negative", not "the learned selector is worse".
- **Many comparisons.** The table has 72 contrasts. One recall contrast against the rule list has an interval
  above zero (`protected`, three supplied, one draw). On its own that is not evidence.
- **A detectable difference need not matter.** `set` minus `additive` on list coverage is +0.08 points
  [+0.02, +0.16] on hard input. It is distinguishable from zero and too small to affect the answers.
- **Not checkable from the archive:** whether the plan preceded the results; masking during training
  (`model_checks.json` asserts it); what `protected` and "cross-list accuracy" are.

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

The teacher table shows that more correct inputs help a great deal (+4.8 points for two). That is consistent
with P33's finding that most of the gap between hard and clean input goes with the missing fifth member.

## To complete the record

1. Add the pilot's plan, code and experiment README to this folder. They cannot be reconstructed here.
2. State where the baseline ranker's weights came from and on which machine the pilot ran.
3. If the result is to be cited beyond "one fold, no gain shown", run the other four folds.
