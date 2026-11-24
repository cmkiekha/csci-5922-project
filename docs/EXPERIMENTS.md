# Experiment index and current conclusions
## Latest architectural phase: P26–P29

The earlier rows below remain the historical record. The current summary is [CURRENT_FINDINGS.md](../primekg-research/CURRENT_FINDINGS.md).

| Experiment | Objective | Current result or status |
|---|---|---|
| P26 strict amendment | Establish the graph-network contribution after deleting held-out membership evidence throughout the pipeline | MOTIF + rules exceeds learned rules by +6.03 points [5.23, 6.81]. Development evidence. |
| P27a | Preserve typed path evidence and its supplied-protein source | +1.03 points [0.72, 1.41] over MOTIF + rules. Current strongest predictor. |
| P27b | Move aggregated evidence into the trainable graph layers | Inside minus late: -0.08 points [-0.20, 0.05]; this integration did not help. |
| P28 | Delete named versus matched records | +1.07 original score-spread units [1.02, 1.13] in additional lead loss. Conditional dependence, not recall improvement. 2,211 selected prediction instances, not distinct proteins. |
| P29 | Learn from explicit shared records and intermediates rather than only summaries or separate path copies | [Protocol and code](../primekg-research/primekg_project/pilots/P29/README.md) created. Artificial software checks passed. Real PrimeKG timing and fits remain to be run; no architecture performance claim. |

The immediate next experiment is P29. The previous planned teacher-objective work is historical; JEPA can be revisited as a separate comparison on a fixed encoder. Keep the 125 reserved pathways closed until the architecture choice and confirmation protocol are fixed.


This page is a short guide to the completed work. The full history is in the [central CSV register](../primekg-research/docs/Experiment_Register.csv), [JSON register](../primekg-research/docs/Experiment_Register.json) and [HTML register](../primekg-research/docs/PrimeKG_Experiment_Register.html). Older experiment numbers were reused in some packages; retain the register's namespaces when referring to that history.

## Read the results correctly

Recall@20 measures the fraction of hidden recorded pathway members found among the first 20 predictions. Each pathway receives equal weight in the reported mean. Raw recovered-member totals count repeated target occurrences across queries and fitted models; they are not counts of distinct biological discoveries.

Differences below are in percentage points. The 95% intervals use paired bootstrap resampling of whole overlap groups, averaging prescribed clue draws and seeds within pathway first. They are exploratory development intervals conditional on the fitted seeds, not multiplicity-adjusted confirmation. An interval including zero does not establish which method is better.

## Main sequence

| Stage | What was changed | What we learned | Where to inspect |
| --- | --- | --- | --- |
| Early audits and P15–P17 | Evidence masks, candidate lists, model adaptation, clue weighting and link removal | Candidate retrieval and answer shortcuts mattered; an added weighting mechanism did not automatically improve the reference | [Detailed explanation](../primekg-research/docs/MOTIF_Explained_Models_Data_and_Experiments.html) and [prior result tables](../primekg-research/motif_stage3/prior_results/) |
| P18 | Train only the scoring head, or also the last two graph layers | Adapting graph computations improved hard-input recall by +1.53 points [+0.76, +2.32] | [Protocol](../primekg-research/motif_stage3/next_protocol.json) · [contrasts](../primekg-research/motif_stage3/results/contrasts.csv) |
| P19 and P19b | Train with whole categories of links missing; compare with random deletion and the refined biological-only random control | Compared with ordinary training, family deletion helped missing-link queries. Its advantage over the stronger biological-random control was +0.29 points [−0.50, +1.11], so specificity of the policy remains uncertain | [P19b follow-up protocol](../primekg-research/motif_stage3/P19b_followup_protocol.json) · [contrasts](../primekg-research/motif_stage3/results/contrasts.csv) |
| P20 | Add an adaptive weighting network for aggregated relation messages | The primary hard-input difference from the ungated model was −0.07 points [−0.20, +0.05] | [Protocol](../primekg-research/motif_stage3/next_protocol.json) · [contrasts](../primekg-research/motif_stage3/results/contrasts.csv) |
| P21 | Delete evidence before retrieving candidates and rebuild the question graph | Family-deletion training exceeded ordinary training by +0.87 points [+0.10, +1.85], but its +0.36-point difference from biological random deletion remained uncertain [−0.21, +1.03] | [Protocol](../primekg-research/primekg_project/pilots/P21/protocol.json) · [contrasts](../primekg-research/primekg_project/pilots/P21/results/contrasts.csv) · [coverage](../primekg-research/primekg_project/pilots/P21/results/coverage_summary.csv) |
| P22 | Add aligned latent teacher targets and compare with ranking alone and shuffled targets | The primary gain over ranking alone was −0.03 points [−0.12, +0.05]; the progression criterion was not met | [Protocol](../primekg-research/primekg_project/pilots/P22/protocol.json) · [contrasts](../primekg-research/primekg_project/pilots/P22/results/contrasts.csv) · [decision](../primekg-research/primekg_project/pilots/P22/results/decision.json) |

These rows do not form a cumulative improvement curve. The conditions and candidate policies differ. P21 averages three clue draws under each missing-evidence condition; P22's primary missing-evidence comparison uses one. Compare methods within an experiment, rather than subtracting unrelated headline recalls.

## What this supports

The project has evidence that adapting the graph computations contributed beyond adapting only the final score calculator. It also has evidence that candidate selection constrains what a ranker can achieve. These findings justify controlled architecture work; they do not make every additional neural component useful.

P22's aligned targets slightly exceeded shuffled targets but did not improve ranking-only training. That is not sufficient evidence for the auxiliary objective. The next recommended diagnostic asks whether teacher representations contain candidate-specific information worth learning, before testing one bounded objective revision.

## Exact rows behind the short README

CSV values are fractions. Multiply `difference`, `low` and `high` by 100 to obtain the percentage-point values printed above.

| Experiment | CSV | Row selection |
| --- | --- | --- |
| P18 | `motif_stage3/results/contrasts.csv` | `condition=hard`, `left=partial`, `right=head_only` |
| P19b | `motif_stage3/results/contrasts.csv` | `condition=missing_links`, `left=family_drop`, `right=random_bio_drop` |
| P20 | `motif_stage3/results/contrasts.csv` | `condition=hard`, `left=message_gate`, `right=partial` |
| P21 | `primekg_project/pilots/P21/results/contrasts.csv` | `condition=missing_average`, `policy=rebuild_after_deletion`, `left=family_drop`, `right=partial` |
| P22 | `primekg_project/pilots/P22/results/contrasts.csv` | `condition=missing_links`, `left=latent_aligned`, `right=rank_only` |

All CSV paths in this table are relative to `primekg-research`. The next P21 control uses the same row selection except `right=random_bio_drop`.

## Accepted results and historical attempts

P22's [technical amendment](../primekg-research/primekg_project/pilots/P22/TECHNICAL_AMENDMENT.md) describes a rejected technical attempt and the accepted rerun. Files under `technical_attempt_01/` are preserved for audit and are excluded from accepted scientific comparisons. The [saved-result verification](../primekg-research/primekg_project/scientific_verification.json) records accounting and reference-weight checks.

The new [student handoff checks](../primekg-research/validation/) demonstrate that the software exercises run; they are not additional development or reserved-set experiments.

Earlier cold-drug experiments addressed a different endpoint—ranking drugs with limited treatment-label history—and remain in the historical project collection. Their recall figures should not be combined with pathway-member recall as though they measured the same task.

## Planned work

The teacher-information diagnostic and subsequent objective revision are **planned**, not completed. Define their comparisons using the [experiment-plan template](../primekg-research/templates/EXPERIMENT_PLAN.md), tune only within training-group subdivisions, and retain the 125 reserved pathways for the fixed final protocol.

