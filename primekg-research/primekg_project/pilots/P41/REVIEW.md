# P41: predicting a description of the missing members. Review of a delivered pilot

Reviewed by Claude (Anthropic), 23 November 2026, for Carol Kiekhaefer. The pilot was planned, coded and run
by another AI assistant working for Carol. It was not run by Claude. It is stored unedited in `received/`
(see `received/SOURCE.md`). Its own account is `received/P41_Fixed_Target_Results.docx`; its plan is
`received/P41_Fixed_Target_Protocol.md`.

## In plain language

**A different question from the project's main one.** The project ranks individual proteins. P41 asks
something earlier: given the five supplied proteins, can a graph network predict a *description* of the
missing members? A description is 64 numbers that summarise a protein's function annotations and its
interaction partners. The target is the average description of four hidden members.

**The test.** The network's prediction is compared with the true hidden set and with a decoy set from
another pathway. The score is how often the true set is the closer one. Chance is 50%.

**Why it was run.** In the previous pilot, P40, the target was produced by a second network that kept
changing during training (the JEPA recipe). Its output collapsed onto a single direction. P41 gave the
network a fixed target instead and asked whether that repairs the collapse, and whether the result beats two
controls: the same network trained on wrong pairings, and a plain average of the five inputs' descriptions
with no network at all.

**What it found.** Fixing the target repaired the collapse (78.0% against 60.0%) and beat wrong pairings.
It did not beat the plain average (79.2%). By the rule set in advance the pilot stopped there. It never
ranked proteins, so it has no Recall@20 and does not bear on the current system's 46.14%.

**What it means.** A trained network recovered about what an average of its inputs already carries. Pathway
members resemble one another in function and partners, and an average captures that. This is the third
negative result for predicting hidden representations, after the project's own P22 and P23.

**How far to trust it.** Every reported contrast recomputes exactly from the pilot's tables. It covers one
fold of five and is exploratory. No model was re-run here.

## Figures

![Against the plain average](figures/fig1_against_plain_average.png)

*Figure 1 (drawn by Claude from the pilot's per-pathway table). Each method against the plain average of
the inputs' descriptions.*

![Representation geometry](received/figures/P41_representation_geometry.png)

*Figure 2 (the pilot's own). How many directions the learned codes use. The moving-target network puts
nearly all its variation on one direction.*

## Objectives and design, from the protocol and code

- **Scope.** Training-cohort fold 4 held out: 210 pathways in 87 overlap groups, 2,100 queries, of which 840
  with one wrong input are primary. Fitted on the other four folds (536 pathways, 349 groups). Three seeds.
  Development and reserved pathways are not used.
- **Inputs.** Each protein has 64 hashed coordinates (32 from function terms, 32 from interaction partners)
  and two counts. The encoder has one message-passing layer over the supplied proteins (direct interaction,
  shared function, shared permitted pathway) and pools to 24 numbers.
- **Target.** The average description of four hidden members, projected onto 24 fixed axes found by PCA on
  training targets and scaled to equal variance. Squared-error loss. No second network.
- **Arms.** Fixed target; fixed target trained on reassigned (wrong) pairs; fixed target with links among
  the supplied proteins removed; the P40 moving-target recipe and its wrong-pair version, refitted on this
  split; an untrained encoder.
- **Readout.** One ridge regression per method, fitted on training examples, maps its code to the
  64-number hidden description. Baselines pass the plain average of the inputs' descriptions (64 numbers, or
  24 after PCA) through the same readout.
- **Declared rule.** Advance to protein ranking only if the fixed-target network exceeds both the plain
  average and the wrong-pair network, each with the lower end of the interval above zero.

## Results (recomputed here from the pilot's per-pathway table)

| Method | One input wrong | All genuine | First place among about 196 sets (one input wrong) |
| --- | --- | --- | --- |
| Moving-target network (P40 recipe) | 59.96% | 61.19% | 1.71% |
| Untrained network | 62.94% | 64.88% | 2.70% |
| Fixed target, wrong pairings | 69.80% | 71.59% | 6.55% |
| Plain average squeezed to 24 numbers | 75.95% | 78.33% | 16.19% |
| Fixed target, links among inputs removed | 76.39% | 78.93% | 15.63% |
| **Fixed-target network** | **78.02%** | **79.37%** | **16.39%** |
| Plain average of the inputs (64 numbers) | 79.17% | 81.07% | 22.14% |
| Fixed-target network plus the plain average | 79.72% | 81.15% | 21.90% |

| Contrast, one input wrong (points) | Estimate |
| --- | --- |
| Fixed target minus wrong pairings (**declared**) | +8.21 [+4.87, +11.36] |
| Fixed target minus plain average (**declared**) | −1.15 [−3.74, +1.45] |
| Fixed target minus moving target | +18.06 [+12.60, +23.30] |
| Fixed target minus the same network without links among inputs | +1.63 [−0.05, +3.70] |
| Fixed target minus plain average squeezed to 24 numbers | +2.06 [+0.08, +4.01] |
| Adding the fixed-target code to the plain average | +0.56 [−1.55, +2.89] |
| Moving target minus untrained network (added here) | −2.98 [−9.17, +1.08] |
| Wrong pairings minus untrained network (added here) | +6.87 [+2.81, +9.44] |

On the many-way test the plain average is ahead of the fixed-target network: mean reciprocal rank 0.321
against 0.266 (−0.056 [−0.082, −0.031]). The learned codes use more directions with a fixed target
(effective rank 9.25 against 1.02).

**Decision by the declared rule:** one of the two required comparisons failed. Stopped. No protein ranking.

## What was checked, and what came out

| Check | Result |
| --- | --- |
| Package manifest | 134 of 134 files match. |
| Protocol | The copy attached separately, both copies in the package and the hash in `decision.json` agree. |
| All 144 published contrasts and intervals, recomputed from `pathway_metrics.csv.gz` with the project's bootstrap | Identical (largest difference 7e-15). |
| Pathways used | All 746 in the episode table belong to the training cohort. None is a development or reserved pathway. |
| The package's copy of the project code | Ten of ten files identical to the repository. |
| Not checked | No model was refitted or re-run. The pilot's `verify41.py` replay was not executed. Whether the protocol preceded the results rests on the pilot's own record; no commits for P38 to P41 are in the repository. |

## Corrections and cautions

1. **The report's opening sentence oversells.** "Substantially improved" is measured against the moving-target
   recipe, which was no better than an untrained network (59.96% against 62.94%, −2.98 [−9.17, +1.08]). The
   untrained network is in the pilot's tables and absent from the report's table. The fair headline is the
   declared comparison: no gain over a plain average of the inputs.
2. **Much of the score does not come from what training taught.** A network trained on wrong pairings still
   scores 69.80%, and an untrained one 62.94%, because the readout is fitted on true outcomes and the inputs
   carry the information.
3. **The test is partly circular.** The target is an average of the same 64 coordinates the inputs carry.
   The report says so. A method that preserves those coordinates is favoured by construction.
4. **"Fixing the target" is not isolated as the cause.** The fixed arm changes the target, its scaling, the
   loss and the predictor together. The report says so.
5. **One marginal secondary result.** Fixed target minus the 24-number average is +2.06 [+0.08, +4.01] with
   one input wrong and +1.03 [−1.75, +3.82] with all genuine. Among 144 contrasts this is not evidence.
6. **A different yardstick.** Pair accuracy against a decoy from another overlap group is an easy task and is
   not Recall@20. Nothing here can be compared with the current system's scores.
7. **One fold, exploratory.** Folds 0 to 4 have now each served once as the held-out fold of a different
   exploratory pilot (P37, P38, P39, P40, P41) and as training data in the others.

## How it relates to the project's own results

| Project result | P41 |
| --- | --- |
| P22, P23: latent teacher targets and a latent-prediction encoder gave no advantage over matched controls | Same family of method, same outcome. |
| P28, P30, P37: path weight alone, the rule list and the rule selector were as good as or better than trained alternatives | The plain average is the simple baseline that was not beaten. |
| P34b: keeping the five inputs' signals separate gains +0.13 points; no advantage over a model without a graph shown | Links among the supplied proteins add +1.63 [−0.05, +3.70] here. Neither shows a clear gain from graph steps alone. |

## Follow-up

1. Accept the stop. No change to the current system or to the plan.
2. **P38, P39 and P40 are not in the repository.** This package holds some of their code and P40's protocol,
   but none of their results or write-ups, and P39 is named as the comparator for this line of work.
3. If this line is revisited: a target that an average of the inputs cannot reach, and a verdict in
   Recall@20 against the current system on five folds.
