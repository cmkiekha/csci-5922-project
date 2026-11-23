# P34 status: outer run incomplete (3 of 5 folds)

**23 November 2026.** The outer run was stopped by the workspace's two-hour limit on background jobs after
folds 0, 1 and 2. Folds 3 and 4 and the near-substitute detection step have not been run. The stop was a time
limit, not a decision made on the results, and the remaining folds are to be run whatever the interim figures
show.

## What is complete and committed

| Step | State |
| --- | --- |
| Plan and decision rule (`EXPERIMENT_PLAN.md`) | Committed before any code (`a0f3580`). |
| Code and gates (`p34.py`, `results/gates.json`) | All gates passed; committed before any selection or outer result (`425a141`). |
| Training length from inner validation (`results/selection.json`) | 15 passes for `separate`, 5 for `merged`, 5 for `nongraph`; committed before the outer run (`a06138d`). |
| Outer folds 0, 1, 2 | Complete: 400 of 746 pathways, 1,600 queries per input, three seeds. |
| Outer folds 3, 4 | Not run. |
| P33's estimator on near substitutes | Not run. |

## Interim figures: not the declared result

Three folds only. The declared test is on five folds; these figures can move and should not be cited. Intervals
are over the overlap groups of the three folds. Files in `results/interim_3_of_5_folds/`.

The reference recomputed here equals the record in 9,600 of 9,600 rows.

| Contrast (Recall@20, points) | Hard input | Clean input | Near substitute |
| --- | --- | --- | --- |
| `separate` minus `merged` (architectural claim) | +0.23 [+0.08, +0.39] | +0.21 [+0.02, +0.42] | +0.06 [−0.11, +0.21] |
| `separate` minus current system | +0.36 [+0.16, +0.54] | +0.23 [−0.01, +0.48] | +0.26 [−0.01, +0.50] |
| `merged` minus current system | +0.13 [−0.03, +0.28] | +0.02 [−0.18, +0.20] | +0.20 [−0.01, +0.39] |
| `nongraph` minus current system | +0.16 [−0.02, +0.36] | +0.02 [−0.21, +0.27] | +0.22 [+0.00, +0.48] |
| `separate` minus `nongraph` | +0.19 [−0.02, +0.40] | +0.21 [−0.04, +0.45] | +0.04 [−0.23, +0.26] |

`separate` minus `merged` on hard input by seed: +0.32, +0.25, +0.11. `separate` minus current system on hard
input by seed: +0.42, +0.30, +0.35.

Current system on the near substitute against the random substitute, same pathways: +0.30 [−0.01, +0.65]. On
these folds a graph-near substitute is not more damaging than a random one.

Mean fitting time per model on one core: `separate` 925 s, `merged` 116 s, `nongraph` 55 s. The plan's estimate
of under three hours for everything was low; the full run needs about three hours and ten minutes on two
cores.

## To finish

The run resumes from saved folds. Copy `results/interim_3_of_5_folds/fold{0,1,2}.pt` to
`<package>/cache/p34/` if they are not already there, then:

    python p34.py <package directory> run       # folds 3 and 4, about 75 minutes on two cores
    python p34.py <package directory> detect    # about 8 minutes
    python p34.py <package directory> analyse
    python figures34.py

Then the results note, register entry and findings page.
