# P31 results: a wider candidate list helps a little; retraining the final scorer for it does not

Written 22 November 2026 by Claude (Anthropic) for Carol Kiekhaefer. Plan: `EXPERIMENT_PLAN.md`, committed
before any code. Code and gates were committed before anything was measured. The external review that
proposed this experiment is stored unedited in `review_sources/`.

## In plain language

**The experiment.** Our system works in two steps. Two fixed rules first choose which proteins to consider
(about 115 of the 10,843 available). A trained ranker, made of a graph neural network, the two rules and
path evidence, then orders them, and the top 20 are reported. P30 suggested that giving the ranker 256
proteins to consider instead of 115 raised the final score, on one of the four sets of supplied proteins we
use. P31 tests that properly, and asks whether the small final scoring model should be retrained for the
longer list.

A clinical analogy: the first step writes the differential, the second decides which 20 diagnoses to work
up. A longer differential contains more of the true diagnoses and also more distractors. Whether it helps
depends on whether the person prioritising can pick the true ones out.

**Three systems were compared** on the same 746 training pathways, each scored by models that had not seen
it.

| System | Proteins considered | What was trained for this experiment |
| --- | --- | --- |
| **A. Original** | today's list (about 115) | nothing; this is the frozen P27a system |
| **B. Wider list** | 256, chosen by the same two rules | nothing |
| **C. Adapted scorer** | the same 256 | the final scoring model (457 weights), refitted on 256-candidate lists |

The graph network's weights are the same in all three.

**Objectives.** (1) Does the wider list help across all four sets of supplied proteins and on clean input?
(2) Does refitting the final scorer add anything beyond the wider list? (3) Is the gain produced by having
more candidates, or by side effects of rebuilding the graph around a different list?

**What we found.**

1. **The wider list helps, modestly and consistently.** Recall@20 on hard input rose from 45.68% to 46.14%,
   a difference of +0.46 points (95% interval 0.24 to 0.71), with nothing retrained. On clean input the
   difference is +0.57 (0.26 to 0.94). All three seeds agree.
2. **Refitting the final scorer adds nothing detectable.** C minus B is −0.01 points (−0.15 to +0.13) on hard
   input. The declared screen was not passed.
3. **P30's +0.77 was the most favourable of four draws.** The four clue draws give +0.77, +0.23, +0.27 and
   +0.56. The reviewer's insistence on all four was warranted.
4. **The gain comes from the extra candidates themselves,** not from the rebuilt graph or rescaled features
   (diagnostic below).
5. **Most of the newly listed members are not picked out.** The wider list holds 9.6 more points of the
   hidden members, but only about one in ten of those reaches the reported 20, and each one that does pushes
   something else out.

**Decision under the rule declared in advance:** keep the wider list with the original frozen scorer
(system B). The extra training was unnecessary.

![Figure 1](figures/fig1_wider_list.png)

**Figure 1.** Each row is a paired difference in Recall@20 between two systems on the same pathways. The dot
is the estimate and the line is the 95% interval from resampling groups of overlapping pathways. A line that
does not touch zero is a difference the data can distinguish from none.

## How to read the numbers

*Recall@20* is the share of a pathway's hidden members that appear among the 20 proteins reported. It is
averaged over pathways, so every pathway counts equally.

*A paired difference* compares two systems on the same pathway, the same supplied proteins and the same
seed. Pairing removes the large variation between easy and hard pathways, which is why a difference of half
a point can be distinguished from zero when the systems themselves score near 46%.

*A worked example with round numbers (illustrative, not data).* A pathway has 30 hidden members. Today's
list of 115 contains 19 of them and the ranker places 14 in its top 20, so Recall@20 is 14/30 = 46.7%. The
list of 256 contains 22 of them. If the ranker now places one of the three newcomers in its top 20 and
keeps the other 14, the result is 15/30 = 50.0%. If the newcomer instead displaces a member that was
there before, nothing changes. If a newly listed non-member displaces a member, the result falls to 13/30.
All three happen in the real data; the net is slightly positive.

## Results

Recall@20, macro over 746 training pathways; each pathway's value is its mean over four clue draws and three
seeds. Strict evidence policy, held-out folds. Source: `results/summary.csv`, `results/contrasts.csv`.

| System | Hard input | Hidden members recovered (hard) | Clean input | Hidden members on the list (hard / clean) |
| --- | --- | --- | --- | --- |
| A. Original | 45.68% | 81,343 | 49.19% | 63.35% / 67.57% |
| B. Wider list, original scorer | 46.14% | 82,025 | 49.75% | 72.92% / 76.81% |
| C. Wider list, refitted scorer | 46.13% | 81,925 | 49.67% | 72.92% / 76.81% |

"Hidden members recovered" is a count over all pathways, clue draws and seeds.

| Contrast | Input | Difference (points) | 95% interval | Seed 11 | Seed 17 | Seed 31 |
| --- | --- | --- | --- | --- | --- | --- |
| **C minus B (primary)** | hard | −0.01 | −0.15 to +0.13 | −0.05 | −0.06 | +0.08 |
| B minus A | hard | +0.46 | 0.24 to 0.71 | +0.48 | +0.45 | +0.44 |
| C minus A | hard | +0.45 | 0.22 to 0.72 | +0.43 | +0.39 | +0.53 |
| C minus B | clean | −0.08 | −0.21 to +0.06 | −0.15 | −0.16 | +0.07 |
| B minus A | clean | +0.57 | 0.26 to 0.94 | +0.61 | +0.49 | +0.60 |
| C minus A | clean | +0.49 | 0.17 to 0.91 | +0.46 | +0.34 | +0.66 |

### The decision, row by row

| Declared condition | Observed | Met |
| --- | --- | --- |
| C beats B on hard input (interval above zero) | −0.01, interval −0.15 to +0.13 | No |
| B beats A on hard input (interval above zero) | +0.46, interval 0.24 to 0.71 | Yes |
| Clean safeguard for B: B minus A on clean input, lower end above −0.5 | lower end +0.26 | Yes |

This is the second row of the plan's table: **keep the wider list with the original frozen scorer.**

The interval for C minus B contains zero, so the plan's caution applies: this does not show that B and C are
equivalent. It does bound what this refit could be worth. A benefit larger than about 0.13 points is outside
the interval.

## Diagnostic without training: more candidates, or a changed computation?

The review pointed out that a different list also changes the local graph the network sees and the
standardised features, so "frozen weights" does not mean "unchanged computation". The scores P30 saved
(clue draw 20, hard input) allow the two to be separated without recomputing anything. The scores computed
on the 256-candidate graph are ranked twice: once with only today's proteins competing, once with all 256.

| Step | Recall@20 | Change (points, 95% interval) |
| --- | --- | --- |
| Today's pipeline | 45.11% | |
| 256-candidate scores, only today's proteins compete | 45.19% | +0.08 (−0.18 to +0.34): changed graph context and feature scaling |
| 256-candidate scores, all 256 compete | 45.88% | +0.70 (0.41 to 1.02): more proteins competing under identical scores |

On this draw the changed context and scaling made no detectable difference. The gain came from the
additional candidates. Every protein on today's list is also on the wider list. Source:
`results/diagnostic.json`. (The total, +0.77 with interval 0.39 to 1.20, is P30's figure; the interval's
ends differ from P30's by 0.01 because the resampling seed differs.)

## Where the gain comes from (descriptive, computed after the declared results)

![Figure 2](figures/fig2_where_gain.png)

**Figure 2.** Left: hidden members in the top 20, hard input. System B recovers 2,562 members that were not
on today's list and recovers 1,880 fewer of the members on today's list (a net figure; see the corrections
at the end). Right: where the 25,998 newly listed members
finish in B's ranking of 256.

| Quantity, hard input | Value |
| --- | --- |
| Hidden members added to the list by widening it | 9.57 points (63.35% to 72.92%) |
| Of the newly listed members, share reaching the reported 20 | 9.9% |
| Share finishing in the top 50 / top 100 of 256 | 34.5% / 68.3% |
| Median finishing position of a newly listed member | 69 of 256 |
| For comparison: share of members on today's list that system A places in its top 20 | 61.6% |
| Gain from newly listed members, in Recall@20 | +1.22 points |
| Net change among members on today's list, in Recall@20 | −0.76 points |
| Pathways better / worse / unchanged under B | 351 / 255 / 140 |
| B minus A by clue draw (20, 21, 22, 23) | +0.77, +0.23, +0.27, +0.56 |

Clean input gives the same picture: +1.23 from newly listed members, −0.67 net among members on today's list; 364 pathways better,
246 worse, 136 unchanged; by clue draw +0.58, +0.34, +0.68, +0.67. Source: `results/descriptive.json`,
`results/descriptive_hits.csv.gz`.

The ranker does recognise the newly listed members to a degree: their median position is 69 of 256, well
above the middle. It does not recognise them strongly enough to place them in the first 20.

## Interpretation and inference

**Established on training pathways under the strict evidence policy.**

- Considering 256 proteins instead of about 115 raises Recall@20 by about half a point on hard and on clean
  input, across four clue draws and three seeds, with no retraining of any component.
- The frozen final scorer transfers to the longer list. Refitting it with the same recipe on 256-candidate
  lists gives no detectable improvement.
- On the one draw where it can be checked, the gain is produced by the additional candidates, not by the
  rebuilt graph context.

**Inferred, not tested.**

- *Both stages still lose a great deal, and few of the members added by the rules are reported.* The most any system
  could score on hard input is 79.35%, because many pathways have more than 20 hidden members. Of the 33.2
  points between that and system B's 46.14%, 15.7 are lost because hidden members are not on the
  256-candidate list (the best reordering of that list would score 63.68%; P30, `P30/results/summary.csv`)
  and 17.5 are lost in ordering the list. On today's list the ordering loss was 11.8 points (57.50% against
  45.68%). Widening the list added to what could be found much faster than to what was found: 9.6 points of
  members listed, 0.46 points of final score. The net gain in recall is about 5% of the gain in coverage.
- *Why the refit did not help.* Two possibilities, neither tested: the scorer's inputs are standardised
  within each list (scores as z-values and rank fractions), which may already adapt them to a list of any
  length; and a 457-weight model fitted with a loss over all member and non-member pairs may have no
  capacity or incentive to specialise for the top of a longer list. These are hypotheses.

**Not shown.**

- Nothing is confirmed on untouched data. All results are development evidence on training pathways that
  every experiment since P26 has also used.
- Whether retraining the *graph network* on wider lists would help. Only the final scorer was refitted.
- Whether 512 candidates would add more. P30 found 79.4% of hidden members on a 512-candidate rule list; that
  list has not been passed through the ranker. The ratio above suggests a small return.
- Whether the gain reflects biology. A longer list contains more recorded members of a database's pathways.

## What this means for the next experiment (P32)

The plan scheduled a graph-network retriever (retrieval score = fixed rule score + learned correction that
starts at zero) regardless of P31's outcome. That stands. P31 adds three design points, to be declared in
P32's own plan before any code:

1. **The primary measure should be final Recall@20 of the complete procedure, not the share of members on
   the list.** P31 shows that the net gain in final recall was about 5% of the gain in list coverage. A retriever
   could raise list coverage by several points and leave the final answer unchanged.
2. **The whole-graph network's score should be tested in two roles, in matched arms:** forming the list, and
   as an additional input to the final ranking. Ordering the list loses as much as forming it, and a network
   that learns how to propagate from the five supplied proteins through the whole graph may carry
   information the present ranker lacks: its graph network sees only the local graph around the candidates,
   and its whole-graph inputs (the two rules and the path counts) are fixed formulas. Which role produces a
   gain is the isolating comparison.
3. **System B is the reference.** Comparators are evaluated at 256 candidates with the frozen scorer. That
   scorer transferred to a longer rule list without refitting. If the list-forming arm uses it frozen in the
   same way, that arm needs only the 15 single-held retrievers (five folds, three seeds), not the 45 that
   nested training requires. The score-as-input arm does need the nested 45.

**Feasibility, measured on the real graph** (`p32_timing_probe.py`, `results/p32_timing_probe.json`; time
only, random targets, training-pathway records only). The whole graph has 15,727 nodes and 487,160 directed
edges. One training step (one query, forward and backward) of a generic network of the scheduled family
takes 1.05 s with 4 layers and 32 hidden units, 1.44 s with 6 layers, and 3.25 s with 6 layers and 64 hidden
units on this project's 2-core machine. Taking eight passes over about 2,400 training queries as an
illustrative budget (the number of passes in P29's reduced budget), one retriever takes roughly 5.6 hours
here. Fifteen retrievers would take about 3.5 days and forty-five about 10.5 days.
**P32 needs a GPU or a many-core machine.** On a single GPU the same work is expected to take hours; that
expectation is an estimate, and P32's own timing gate must be run where it will train. This probe is not
that gate.

## Checks

- **Gates before measurement** (`results/gate.json`): on the original list the rebuilt pipeline reproduced
  312 of 312 committed P27a hit counts (hard and clean, all four clue draws, three seeds, a sample of 13
  pathways); 52 of 52 wide lists equal the rule lists P30 saved; all 45 network checkpoints load.
- **Independent recheck** (`recheck.py`, written before the results; `results/independent_recheck.json`):
  35,808 hit counts for B and C recomputed from saved scores with a separately written ranking, 0
  mismatches; system A taken from P27a's committed rows, 17,904 of 17,904 matched; all six contrasts
  reproduced (estimates identical, interval ends within 0.02 points under a different resampling seed and
  20,000 resamples); the decision re-derived independently is the same.
- **Not rechecked:** the rebuilt features and the refitted scorers. Each was computed once.
- **Cost:** 17,904 list rebuilds in 24 minutes and 15 fits in 4 minutes on two cores, as estimated in the
  plan.
- **Reserved and development pathways** were not read by any P31 command; `analyze` asserts it.
- **Written after the declared results were read:** `describe_gain.py` and the P32 timing probe. Both are
  labelled descriptive and decide nothing.

## Corrections after review (22 November 2026)

An external review of this note (stored unedited in
`review_sources/2026-11-22_external_review_of_P31_with_P32_design.md`) asked for four refinements. All four are
accepted. None changes the decision to keep system B.

1. **"+0.46" is the four-draw estimate, not a true size.** It is better supported than P30's single-draw
   +0.77 and it is still an estimate from these 746 pathways. Draw 20 happened to be the most favourable of
   the four; it was not chosen for that.
2. **The 9.9% and the "about 5%" are different quantities.** 9.9% is the share of newly listed
   member occurrences that reach the top 20. The 5% is the net change in average Recall@20 (0.46 points)
   divided by the increase in average list coverage (9.6 points). It includes offsetting losses and averages
   by pathway, so it is not a fraction of proteins recovered. The note's wording has been corrected in place.
3. **"1,880 no longer recovered" was a net figure, not a count of displaced members.** `describe_gain.py`
   subtracts B's hits among members on today's list from A's hits. It does not compare identities. The
   audit below does, on the one draw for which every candidate's score under A was saved.
4. **The diagnostic supports a narrower statement.** On clue draw 20 the additional candidates account for
   most of the gain. The estimate for changed context and scaling, +0.08 (−0.18 to +0.34), leaves a small
   contribution uncertain, and the audit below shows that the changed context does reorder individual
   proteins. It does not show that context never matters.

### Identity-level audit (clue draw 20, hard input, three seeds)

`audit_identities.py`, `results/identity_audit.json`. System A is today's list and system B the
256-candidate list, both from the scores P30 saved; nothing is recomputed.

| Hidden members in the top 20 | Count | Recall@20 (points) |
| --- | --- | --- |
| In A's top 20 | 20,220 | |
| Kept by B | 19,189 | |
| **Lost:** in A's top 20, not in B's | 1,031 | −1.60 |
| **Gained from today's list:** on today's list, in B's top 20, not in A's | 613 | +1.03 |
| **Gained from the newly listed proteins** | 651 | +1.34 |
| In B's top 20 | 20,453 | net +0.77 |

The net reduction among members on today's list is 418 on this draw (1,031 lost, 613 gained), so the gross
movement is about two and a half times the net figure this note reported. Two further observations:

- Members already on today's list move in both directions when the list is widened. That is the changed
  graph context and feature scaling at work on individual proteins, even though its net effect on recall was
  not distinguishable from zero.
- Of B's top-20 places, 1.5% are taken by newly listed members and 5.2% by newly listed proteins that are
  not recorded members. A newly listed protein that reaches the top 20 is a recorded member about one time
  in five. Unrecorded is not the same as wrong.

### The same audit on all four clue draws (added the same evening)

`audit_identities_all_draws.py`, `results/identity_audit_all_draws.json`. Both lists' scores come from the
refactored package's strict run, in which every model was refitted from scratch; its hit counts equal the
committed ones for all 17,904 rows of each system. Draw 20 agrees exactly with the table above, which was
computed from different saved files.

| Hidden members in the top 20, four draws, three seeds | Hard input | Recall@20 (points) | Clean input | Recall@20 (points) |
| --- | --- | --- | --- | --- |
| In A's top 20 | 81,343 | | 87,410 | |
| Kept by B | 77,139 | | 83,378 | |
| **Lost** | 4,204 | −1.69 | 4,032 | −1.62 |
| **Gained from today's list** | 2,324 | +0.93 | 2,558 | +0.96 |
| **Gained from the newly listed proteins** | 2,562 | +1.22 | 2,333 | +1.23 |
| In B's top 20 | 82,025 | net +0.46 | 88,269 | net +0.57 |

By clue draw, hard input (lost / gained from today's list / gained from newly listed / net): draw 20, 1,031 /
613 / 651 / +233; draw 21, 1,032 / 581 / 585 / +134; draw 22, 1,059 / 527 / 661 / +129; draw 23, 1,082 /
603 / 665 / +186. The gross movement is steady across draws; the net varies.

- The net reduction of 1,880 among members on today's list is 4,204 lost less 2,324 gained. About 5% of the
  members A recovered are not recovered by B, and somewhat more than half of that is made up from the same
  list.
- Of the newly listed proteins that B places in the top 20, 2,562 are recorded members and 9,395 are not
  (hard input): about one in five is a recorded member. On clean input it is 2,333 against 6,487, about one
  in four.
- For P32 this gives a concrete target. A network that helps must either raise the share of recorded members
  among the proteins it promotes, or stop promoted non-members from displacing members the system already
  had. Both are properties of the ordering as well as of the list.

## Limits

- Development evidence. Intervals are not adjusted for the number of contrasts, and the bootstrap interval is
  known to be mildly liberal; its calibration is still open.
- System A's rows are the committed P27a rows; B and C were computed by code written for P31. The gate shows
  that this code reproduces P27a on the original list.
- The diagnostic and the descriptive breakdown each rest on one computation. The diagnostic covers one clue
  draw.

## Files

| File | Content |
| --- | --- |
| `EXPERIMENT_PLAN.md` | Declared design and decision rule, with the assessment of the review |
| `review_sources/` | The external review, unedited, with its source |
| `p31.py`, `recheck.py`, `figures.py` | Experiment, independent recheck, figures |
| `describe_gain.py`, `p32_timing_probe.py` | Descriptive follow-ups written after the results |
| `results/summary.csv`, `contrasts.csv`, `decision.json` | Declared results |
| `results/diagnostic.json`, `descriptive.json` | Diagnostic and descriptive breakdown |
| `results/query_scores.csv.gz`, `results/scores/` | One row per query and seed; every candidate's score |
