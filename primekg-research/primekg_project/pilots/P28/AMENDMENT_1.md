# P28 amendment 1

21 November 2026. Written after an external review of `EXPERIMENT_PLAN.md` and **before any code for P28 was
run and before anything was measured**. Where this file and the plan differ, this file governs. Everything in
the plan that is not mentioned here stands.

## Why

The review found one logical error in the decision rule, one measure that cannot be read the way the plan
read it, and three places where the checks were weaker than the claim they support. All five are accepted.
Two further changes are mine and are listed last.

## Changes

### 1. Matched sets must be comparable, or the prediction is left out

The plan allowed a record of another kind when no record of the same kind was available. That fallback is
removed. A matched set must have:

- the same number of distinct records as the set it is matched to, drawn without replacement;
- the same kinds, record for record (an interaction for an interaction, and so on);
- no record in common with the set it is matched to.

Closeness in endpoint connectivity is sought as before (random choice among the five nearest) and the
closeness achieved is reported. If such a set cannot be formed for a prediction at a budget, that prediction
is left out of that comparison and counted. The rule "at least six on-path records" is dropped, because it
does not guarantee a match. The counts of predictions left out define the population each result applies to.

### 2. The weight-only method is judged against its own matched control

The plan said: if the cited records beat matched records but do not beat weight-only records, use the
weight-only method. That does not follow. Failing to show a difference between two methods does not show
that both work. The weight-only set now gets its own matched control, built by the same rule, and the
decision table becomes:

| Outcome (full rescoring, k = 3) | Conclusion |
| --- | --- |
| Cited beats its matched control; weight-only does not beat its own | Carry the cited-record method forward. The weight-only method is not validated. |
| Both beat their matched controls, and cited beats weight-only | The evidence favours the cited-record method. |
| Both beat their matched controls, and the difference between them is uncertain | Either is reasonable. Preferring the simpler one is a practical choice, not a finding of equivalence. |
| Neither beats its matched control | Neither method is shown to pick out the records that support a prediction. |

"Beats" means the 95% interval of the paired difference in drop lies above zero. In addition, a method counts
as beating its control only if deleting its records **lowers** the candidate's lead on average (the interval
of its own drop lies above zero). A positive difference from the control is not enough if both deletions
raise the lead.

The row "evidence-only passes, full rescoring does not" stays: claims are then limited to the added scorer.

### 3. The compactness thresholds are withdrawn

The plan divided the drop from k cited records by the drop from all on-path records and read 0.50 and 0.25
as thresholds. The ratio is not a share between zero and one: deleting records also changes connectivity
weights and competitors' scores, so three records can lower the lead more than all records do. The
thresholds and the presentation rule tied to them are withdrawn.

- **Principal presentation:** after deleting 1, 3 or 10 cited records, how much the lead changed and how
  often the candidate left the top 20, beside the same figures for the matched control.
- The ratio is still reported, as the total drop from k records over the total drop from all records, with
  both totals shown. It is descriptive. It is not reported at all if the interval of the denominator
  includes zero.
- Whether a short list may be shown as "the" explanation is now a judgment made in the results note from
  those figures, and labelled as a judgment. No threshold is applied.
- Deleting many records gives the models a graph unlike any they were trained on. The review points to
  Zheng et al., *Towards Robust Fidelity for Evaluating Explainability of Graph Neural Networks*
  (arXiv:2310.01820) for this limit; I have not re-read that paper for this amendment.

### 4. The frozen system is fixed as a saved object, and checked on scores

P27a saved hit counts and never saved a score for each candidate. Reproducing the hit counts therefore does
not show that scores are reproduced, and P28's measure is built from scores. Gate 1 becomes:

- Refit the scorers with P27a's own fitting function and reproduce every committed hit count (17,904 rows).
  This ties the reconstruction to the historical result as closely as the historical record allows.
- Then save the reconstruction as the canonical frozen system, before any deletion: scorer weights and input
  scalings; for every query, the candidates, their order and every final score; the top-20 cutoff; each
  selected prediction with its ranks and lead. Checksums of these files go into the gate report.
- The independent recheck recomputes every final score from the saved weights with a separately written
  forward pass and must agree within 1e-4, with identical top-20 sets.

Gate 3 (zero deletions) is tightened to match: with nothing deleted, full rescoring must reproduce the saved
rule scores, network scores and final scores within 1e-4 and the same top 20, for **every** query used.

### 5. Two different checks of the cited-record selector

- **Software gate:** the scorer's sensitivity to each evidence value, computed by automatic
  differentiation, must agree with a small finite change in that value.
- **Finding, not a gate:** how well the first-order estimate predicts the effect of actually deleting a
  record. A whole record carries several paths, changes connectivity weights and moves competitors' scores,
  so disagreement here is a result about the method.

The selector ranks records by the estimated change in the candidate's **own score**. The primary outcome is
the candidate's **lead over the cutoff**, which also depends on competitors. These are different quantities,
and the experiment tests this selector as it is.

### 6. Name and uncertainty

- The second test is called **full rescoring with candidates fixed**. "Whole pipeline" wrongly suggested
  that the candidate lists are rebuilt.
- For each prediction, matched draws are averaged first. A pathway's value is the mean over its seeds that
  have an eligible prediction. Intervals resample overlap groups, with all pathways of a group moving
  together. Seeds and draws are never counted as independent pathways.

### 7. Scope of the conclusions

- Results apply to the selected population: proteins that the evidence scorer promoted into the top 20.
- A negative P28 does not block confirmation of P27a's predictive gain. Prediction and explanation are
  separate claims.

### 8. Two changes of mine, to bound the compute

- Matched draws: three at the primary budget (k = 3), one at k = 1 and k = 10.
- The off-path control uses one draw at each budget and stays secondary.

## What has been seen at the time of this amendment

Nothing new. No P28 code has been run.

## Gate results, recorded before any deletion was evaluated

- **Eligible predictions** (the count the plan left open): 2,211 of 2,238 pathway-and-seed pairs have a
  candidate that path evidence promoted into the top 20, in 745 of 746 pathways. By seed: 734, 738, 739. The
  median query has three promoted candidates; one is taken.
- **Gate 1** (`results/freeze.json`): the refitted scorers reproduce all 17,904 committed hit counts. The
  frozen system is saved with checksums (`frozen_system.pt`, `frozen_scores.npz`, `selected.csv`).
- **Recheck of the frozen system** (`results/independent_recheck.json`): a separately written forward pass
  reproduces all 4,476 score arrays within 1.5e-6, the same top 20 in 2,238 of 2,238 cases, and the same
  2,211 selections.
- **Self-test** (`results/selftest.json`, 16 queries): evidence on the unchanged graph is identical; on a
  changed graph matrix products and path-by-path enumeration agree to 4e-16; listed paths sum to the saved
  evidence within 4e-8; the derivative agrees with finite differences (median relative difference 3e-9, 99.4%
  of 363 entries within one in a thousand, the rest at kinks of the scorer); zero deletions reproduce the
  saved scores exactly.

No gate failed and no criterion was changed after seeing a gate result.
