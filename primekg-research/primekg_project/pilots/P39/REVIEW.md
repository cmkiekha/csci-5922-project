# P39: letting the candidates inform one another. Review of a delivered pilot

Reviewed by Claude (Anthropic), 23 November 2026, for Carol Kiekhaefer. Planned, coded and run by another AI
assistant working for Carol; not run by Claude. Stored unedited in `received/` (see `received/SOURCE.md`).
Its own account is `received/P39_Joint_Ranking_Results.docx`; its plan is `received/P39_Protocol.md`.

## In plain language

**The idea.** The current system scores each of the 256 candidates on its own. But pathway members are
related to one another: they interact, share functions and share other pathways. P39 lets each candidate
look at its closest fellow candidates and adjust its score according to what it sees there.

**How it works.** Each candidate starts with the current system's score. It reads up to eight neighbours
among the other candidates under each of three relations (direct interaction, shared functions, shared
pathways) and a small network (666 weights) turns what the neighbours send into a correction. This is done
twice. Three versions differ only in how much a neighbour counts: equally (the plain version), more if it
ranked near the top at the start, or more if it ranks near the top after the first round (feedback).

**What it found.** With one input wrong, the plain version scored 46.47% against 45.79% for the current
system: +0.68 points [+0.22, +1.10]. Feedback added little on top (+0.18 [−0.16, +0.51]). P40 then reran
the plain version on a different fold and found +0.76 [+0.19, +1.40].

**A check made for this review.** The delivered plain model was scored again with its neighbour messages
switched off, and with each candidate's neighbours replaced by random candidates. Both removed the gain
(+0.08 and +0.09). So with one input wrong the gain comes from messages along real biological relations,
not from the extra scoring layer.

**What it means.** This is the largest gain over the current system since path evidence (P27a, +1.03), it
appeared on two different folds, and it is a change inside the network of the kind the project is looking
for. It is not yet established: it is below the pilot's own bar of 1.5 points, each result is one fold with
one reference seed, and the check above is not the same as training a model without messages.

**How far to trust it.** Every reported contrast recomputes exactly, and the delivered models, scored here,
reproduce the pilot's per-pathway results exactly.

## Figures (drawn by Claude)

![Against the current system](figures/fig1_against_current_system.png)

*Figure 1. Each version against the current system, from the pilot's per-pathway table.*

![Messages matter](figures/fig2_messages_matter.png)

*Figure 2. The delivered plain model scored here with its messages changed. Nothing was refitted.*

## Design, confirmed from the protocol and code

- **Scope.** Fold 2 held out: 118 pathways in 87 overlap groups. Fitted on the other four folds (628
  pathways; 2,505 usable questions). Development and reserved pathways unused.
- **Starting point.** The current system refitted for this fold (reference seed 11) and frozen. Training
  scores for a pathway come from a refit that excludes that pathway's fold as well.
- **Candidates.** The fixed 256-candidate rule list, identical for every version.
- **Inputs per candidate.** Four numbers (the current system's standardised score, its rank, the vote rank,
  the walk rank) and the eight kinds of path evidence per supplied protein.
- **Neighbours** (`graphs39.py`). For each candidate, the eight strongest other candidates under direct
  interaction, shared function terms (cosine) and shared visible training pathways (cosine). Weights sum to
  one per relation. The held-out fold and the query's own overlap group are masked from the pathway relation.
- **Model** (`joint39.py`), 666 weights. Evidence encoder per supplied protein (8 to 6, ReLU), averaged and
  maximised over the supplied proteins; local layer (16 to 12, tanh); a first correction (12 to 1); each
  candidate sends three numbers to its neighbours; a readout (21 to 16 to 1) turns the nine received numbers
  and the local layer into a second correction bounded at two score units. Two rounds. Both corrections
  start at zero, so training starts from the current system's ranking.
- **Versions.** Plain (`disabled`): every neighbour has weight one. Once: a neighbour's weight is a smooth
  function of its first score relative to the twentieth. Feedback (`joint`): the same, recomputed after the
  first round. At test, the feedback model is also run with its weights shuffled among candidates.
- **Training.** Four questions per pathway (two with a wrong input, one all genuine, one with three or four
  genuine inputs). 256 member against non-member pairs per question, half from the current system's top 64.
  Pairwise logistic loss, AdamW, learning rate 0.002, batches of 16, 15 passes, seeds 11, 17, 31.
- **Declared rule.** Advance only with a gain of at least 1.5 points over the current system with the
  interval above zero, feedback above plain with the interval above zero, and clean loss at most 0.5.

## Results (recomputed here)

| Recall@20, fold 2 | One input wrong | All genuine | Four genuine | Three genuine |
| --- | --- | --- | --- | --- |
| Current system | 45.79% | 49.72% | 46.72% | 41.75% |
| Plain | 46.47% | 50.17% | 47.57% | 42.51% |
| Weighted once | 46.57% | 50.26% | 47.53% | 42.24% |
| Feedback | 46.65% | 50.24% | 47.41% | 42.34% |
| Feedback, weights shuffled at test | 46.16% | 50.05% | 46.66% | 41.89% |

| Contrast (points) | One input wrong | All genuine |
| --- | --- | --- |
| Plain minus current system | +0.68 [+0.22, +1.10] | +0.44 [−0.08, +1.00] |
| Feedback minus current system (**primary**) | +0.86 [+0.39, +1.26] | +0.52 [−0.04, +1.08] |
| Feedback minus plain | +0.18 [−0.16, +0.51] | +0.07 [−0.26, +0.40] |
| Feedback minus weights shuffled | +0.49 [+0.02, +0.91] | +0.19 [−0.27, +0.64] |

Plain version by seed, one input wrong: 46.51%, 46.42%, 46.48%, against 45.79%.

**On a second fold** (P40, fold 3, 136 pathways, 21 passes): plain minus current system +0.76
[+0.19, +1.40] with one input wrong and +0.43 [−0.24, +1.26] with all genuine; seeds 46.29%, 46.11%, 46.06%
against 45.40%.

Decision by the pilot's declared rule: not advanced (below 1.5 points; feedback not shown above plain).
By the project's standing rule since P27a (interval above zero on hard input, clean-input lower end above
−0.5) the plain version qualifies on both folds.

## The message check (run by Claude; `message_ablation.py`, `results_check/message_ablation.json`)

The delivered models were scored on fold 2 from the delivered inputs. Scored as delivered they reproduce the
pilot's per-pathway recall exactly (largest difference 2e-14).

| Plain model, one input wrong | Recall@20 | Against the current system |
| --- | --- | --- |
| As delivered | 46.47% | +0.68 [+0.22, +1.10] |
| Neighbour messages switched off | 45.87% | +0.08 [−0.46, +0.59] |
| Neighbours replaced by random candidates | 45.89% | +0.09 [−0.34, +0.54] |

As delivered minus messages off: +0.60 [+0.18, +1.03]. As delivered minus random neighbours: +0.58
[+0.21, +0.95]. With all inputs genuine the same differences are +0.34 [−0.09, +0.80] and +0.10
[−0.27, +0.48], so no dependence on messages is shown there.

## What was checked

| Check | Result |
| --- | --- |
| Package manifest | 160 of 160 files match. |
| 28 published Recall@20 contrasts, recomputed from `per_pathway.csv.gz` | Identical (largest difference 1.2e-15). |
| Weight count | 666, from the model code. |
| Delivered models re-scored here on fold 2 | Per-pathway recall of the current system, plain and feedback versions reproduced. |
| Reference against the project's record | The pilot reports 900 of 944 hit counts equal. Its frozen system scores 45.79% against 45.71% on record for seed 11. |
| Not checked | No model was refitted. |

## Cautions

1. **The message check is an intervention on a trained model.** A model trained without messages could learn
   to use its local layer differently. Only a refit with the messages off settles how much is due to them.
2. **One fold each, one reference seed.** The project's standard is five folds with three reference seeds.
   The two folds are independent of each other, which is the main reason to take the result seriously.
3. **The frozen comparator is a refit.** It differs from the recorded system by 0.06 to 0.08 points on these
   folds, far less than the gain.
4. **Feedback is not established.** Its advantage over the plain version is +0.18 [−0.16, +0.51].
5. **Below the pilot's own bar.** The pilot's 1.5-point rule was not met, and its report correctly says so.

## Follow-up proposed

Confirm on all five folds, under the project's standing rule, declared before running:

1. the plain version against the frozen current system (primary);
2. the same network trained with messages off (isolates the messages);
3. the same network trained with neighbours drawn at random (isolates the biology of the relations);
4. three reference seeds as well as three ranker seeds.

The network has 666 weights. The cost is in the nested refits of the current system, most of which the
project's cache already holds.
