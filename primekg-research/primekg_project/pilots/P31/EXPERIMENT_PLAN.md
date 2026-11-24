# P31: can the final scorer be adapted to a wider candidate list?

Plan written 22 November 2026 by Claude (Anthropic) at Carol Kiekhaefer's request, following an external
review of P30 (`review_sources/`, written by an OpenAI assistant). Written **before any P31 code exists and
before anything is measured**. The decision rule below is fixed by this file.

## In plain language

**Where we are.** Our system first picks about 115 proteins to consider, then ranks them and reports 20. In
P30, handing the ranker 256 proteins instead of 115 put ten points more of the hidden members on the list,
and the final score rose by 0.77 points, although the ranker had never been trained on lists that long.

**What P31 asks.** Two things. First, does that gain hold across all four clue draws and on clean input, not
only on the one draw P30 used? Second, if we retrain the small final scoring model on 256-candidate lists,
does it do better still?

**Three systems are compared.**

| System | Candidate list | What is trained | Why it is here |
| --- | --- | --- | --- |
| **A. Original** | today's rule list (about 115) | nothing new | The established reference, frozen P27a. |
| **B. Wider list** | 256 proteins by the same rules | nothing new | What changing the list alone gives, as a complete procedure. |
| **C. Adapted scorer** | the same 256 | the final scoring model (457 weights) | Whether adapting to the wider list adds anything beyond B. |

The graph neural network's weights are not changed in any system. Its internal representations are
recomputed for whatever list it is given.

**Objective.** Decide between three outcomes: keep today's procedure, adopt the wider list as it is, or adopt
the wider list with a retrained final scorer.

**What it cannot show.** Everything is development evidence on training pathways. A refit of a 457-weight
scorer is a baseline improvement, not the architectural experiment; that one is scheduled below.

## Assessment of the review

Accepted, and acted on here:

1. **A failed small retriever is not a veto on a graph-network retriever.** My P30 plan made that stage
   conditional on the small models passing. The review is right that this was a matter of cost, not of
   science. The graph retriever is scheduled below without that condition.
2. **My explanations for the small retrievers' loss were hypotheses, and one was wrong.** Dividing a rank by
   10,843 and then standardising it does not remove resolution, and a small network can represent "the better
   of two ranks". What the result shows is that this recipe did not *learn* it reliably. Corrected in the P30
   note.
3. **Frozen weights are not unchanged computation.** The +0.77 is a benefit of the whole wider-list
   procedure: a different list also changes the local graph, the candidate representations and the
   standardised features. The diagnostic below separates the two.
4. **Reachable is not identifiable.** 99.6% of hidden members have some counted path; so do many
   non-members. Corrected in the P30 note.
5. **The three-system design, with C against B as the primary comparison,** and the outcome table.

Where this plan adds to the review:

- **The nesting is spelled out.** The scorer for outer fold o is trained on rows whose network scores come
  from the models that held out both that row's fold and o, exactly as in P27a. Those 30 pair-held
  checkpoints exist from P26.
- **System A is taken from the committed P27a rows,** and the code must first reproduce a sample of them on
  the original list, for hard and clean input.
- **Cost is stated before the run:** about 18,000 list rebuilds and 15 small fits, under an hour here.

## What is fixed

- 746 training pathways, five outer folds, strict evidence policy `strict-v1` with the nested rule, all four
  clue draws, seeds 11, 17, 31. Hard input is primary; clean input is the safeguard. The 134 development and
  125 reserved pathways are not read.
- **Wider list:** the 256 best eligible proteins under today's rule written as a ranking (the better of a
  protein's two rule positions), as in P30. Computed separately for the hard and the clean supplied proteins.
- **B:** the frozen P27a scorer saved by P28, applied to features rebuilt on the wider list.
- **C:** the same scorer architecture refitted with P27a's fitting function, unchanged recipe, on wider-list
  rows. Feature scaling comes from training rows only.
- Training rows use hard input, as in P27a.

## Diagnostic first, no training

From the scores P30 saved (clue draw 20, hard input): take the scores computed on the 256-candidate graph and
evaluate them twice, once letting all 256 compete and once letting only today's proteins compete, without
recomputing anything. The difference is the effect of **more proteins competing under identical scores**. The
restricted version against today's pipeline is the effect of **changed graph context and feature scaling**.
Reported descriptively; it decides nothing.

## Measures and decision rule

Recall@20, macro over pathways (a pathway's value is the mean over its clue draws and seeds), 95% intervals
from 5,000 resamples of overlap groups. Reported with recovered-hit counts and the estimate for each seed.

**Primary:** C minus B, hard input. Screen: lower end of the interval above zero.
**Clean safeguard,** for whichever of B or C would be carried forward: its difference from A on clean input
must have the lower end of its interval above −0.5 points.

| Outcome | Decision |
| --- | --- |
| C beats B (interval above zero) and C passes the clean safeguard | Adaptation helps. Carry C forward. |
| B beats A on hard input (interval above zero) and passes the clean safeguard, but C does not beat B | Keep the wider list with the original frozen scorer. The extra training was unnecessary. |
| B does not beat A over four clue draws, or fails the clean safeguard, and C does not qualify | Keep the original reference. P30's positive result is limited to the conditions it tested. |

An interval for C minus B that includes zero leaves the benefit of adaptation unresolved. It is not evidence
that B and C are equivalent.

## Gates before any measurement

1. On the original list the code reproduces committed P27a hit counts, hard and clean, on a sample across all
   four clue draws.
2. The wider list equals the rule list P30 saved, on a sample.
3. Every pair-held network checkpoint loads.
4. An independent recheck is written before the results: hit counts from saved scores, System A from the
   committed file, its own bootstrap.

## Scheduled next: the architectural experiment (P32)

Declared now so that P31 does not become one more prerequisite. **It does not depend on P31's outcome.**

- A query-conditioned graph network used as a retriever: signals start at the five supplied proteins and
  travel through the permitted graph by learned transformations.
- **Retrieval score = fixed rule score + learned correction.** The fixed part reproduces today's rule
  ordering exactly. The correction starts at zero, so the model begins as the rule retriever and has one job:
  learn useful exceptions to it.
- Training concentrates on proteins near the list cutoff and includes hidden members that today's list
  misses.
- Comparators at the same list size: the rule list, and a correction learned from summary features without
  graph propagation.
- It begins with a real-data timing gate. On this project's 2-core machine a whole-graph network may need a
  larger machine for an adequate budget; that is a constraint to report, not a reason to skip the experiment.
- After P32 the complete procedure is chosen, the interval's calibration is settled and the reserved-pathway
  protocol is frozen. No further experiment family is opened before confirmation.

## Limits known in advance

- Only the final scorer is refitted. Whether retraining the graph network on wider lists helps is not tested.
- The new scorer is fitted on scores from pair-held networks, as in P27a; all accuracy is on held-out folds.
- Development evidence. Intervals unadjusted for the number of contrasts; calibration still open.

## What has already been seen

All results of P26 to P30, including P30's clue-draw-20 comparison of today's list with a 256-candidate rule
list through the frozen ranker. No wider-list result on other clue draws or on clean input, and no refitted
scorer.
