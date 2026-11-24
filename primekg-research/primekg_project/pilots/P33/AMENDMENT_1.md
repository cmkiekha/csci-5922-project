# P33 amendment 1: gate results and two corrections to the plan

Written after the gates ran and before the estimator or any arm was measured. No accuracy result existed when
this was written.

## Gate results (`results/gates.json`, `results/gate4_diagnosis.json`)

| Gate | Result |
| --- | --- |
| 1. Weight 1 reproduces the record | 3,168 of 3,168 rows equal (fold 0, hard and clean, three seeds). |
| 2. Oracle weights equal four inputs | Largest difference in vote 0; largest relative difference in walk 0. |
| 3. Masking | Asserted on every query; no failure. |
| 4. Order invariance | Estimator features unchanged (0); estimator outputs permute (6e-08); candidate lists identical. Final scores change by at most 5.8e-04, above the 1e-04 tolerance written in the code. |

## Correction 1: the order-invariance tolerance

The plan requires final scores "unchanged to rounding". The code set an absolute tolerance of 1e-04, and the
largest change was 5.8e-04, which is 0.03% of the spread of scores within the query. The diagnosis, run on 40
queries and three seeds:

- MOTIF scores change by at most 1.9e-06 when the inputs are reordered (float32 rounding from a different node
  order).
- Differences of that size reorder candidates whose MOTIF scores are nearly tied, which moves their rank
  feature by one place (1/256) and their final score by a few ten-thousandths.
- The unmodified system with every weight equal to 1 shows the same behaviour.
- The reported 20 proteins are identical in 120 of 120 cases, with and without weights.

The weighting therefore introduces no order dependence. The tolerance is restated as: identical candidate
lists, identical top 20, and a largest score change below 0.1% of the within-query score spread. All three
hold. The original threshold and the measured value stay in `gates.json`, which records `passed: false`
against the original threshold.

## Correction 2: a count in the plan

The plan says gate 1 covers "1,800 rows each" for hard and clean input. Fold 0 holds 528 queries, so the
correct count is 1,584 rows for each input, 3,168 in all. All were checked.

## Unchanged

Arms, estimator, weights, measures and the decision rule are as declared.
