# PC-STRICT-V1: the results stated in the manuscript

This directory is the single record of every result the manuscript reports. `PC-STRICT-V1` identifies the
experiment: pathway completion under the strict withholding policy, version 1.

## Protocol constants

| Item | Value |
|---|---|
| Training pathways scored | 746, in 436 overlap groups |
| Folds | 5, grouped by overlap |
| Seeds | 11, 17, 31 |
| Draws of the supplied proteins | 20, 21, 22, 23 |
| Input conditions | `hard` (one of five supplied proteins is a substitute), `clean` (all five are members) |
| Eligible proteins | 10,843 |
| Metric | Recall@20, averaged over pathways |
| Intervals | 95%, percentile bootstrap over the 436 groups, 5,000 resamples, generator seed 20261119 |
| Reserved pathways | 125, not read |

## Files

| File | Content |
|---|---|
| `paper_numbers.csv` | One row per reported number: where the manuscript states it, the estimate, the interval, the unit, the file it was read from and the row selector. |
| `MANIFEST.json` | SHA-256 hash of every source file. |
| `sources/` | Copies of the source files that are not already in this package. |

`paper_numbers.csv`, `MANIFEST.json` and `sources/` are written by `scripts/make_tables.py`, the same
script that writes the manuscript's tables and Figure 3 (to `results/reproduced/paper/`). A number cannot
enter a table without entering this record.

## What belongs to one run and what does not

**One recorded run.** Table 1, the gains shown in Figure 2, the two base contrasts in Figure 3, and the
Recall@20 values in the abstract are computed from one file, `results/recorded/crossval_strict_rows.csv.gz`
(107,424 rows, nine arms, three seeds, five folds, four draws). No number in that group is taken from a
separate run.

**Added arms on the recorded system.** The path-evidence controls (P27a, P27b), the input-reliability
experiment (P33) and the residual network with separate signals (P34b) add arms to the recorded system
under the same pathways, folds, seeds, draws and scoring. Each pilot confirmed that it reproduces the recorded
system before its arms were compared; for example, P33 recomputed 17,904 recorded rows with equal hit counts.
Their rows are in the pilots' own result files, copied to `sources/`.

**Exceptions, each stated in the manuscript where the number appears.**

1. Candidate messages (P39b) use the recorded system at reference seed 11 only. Its baseline is 46.18%
   (hard) and 49.85% (clean), which equals the seed-11 mean of the recorded rows; the three-seed mean is
   46.14% and 49.75%.
2. The deletion test (P28) was run on the earlier candidate list of about 115 proteins, before the list was
   extended to 256.
3. The single-fold exploratory pilots (P35, P37, P38, P39, P40, P41) are separate refits on one fold and are
   labeled as outside the experiment.
4. The two list-coverage figures and the best ordering of the 256 are read from
   `sources/P30__results__summary.csv` and `sources/P31__results__summary.csv`.

Intervals recomputed from the recorded rows can differ from a pilot's own file in the second decimal place
because the bootstrap draws differ (for the longer list: 0.23 to 0.70 here, 0.24 to 0.71 in P31). The
manuscript uses the values in `paper_numbers.csv`.

## Checking the manuscript

```
python scripts/make_tables.py .
git diff --exit-code results/paper
python scripts/check_paper_numbers.py . [manuscript LaTeX directory]
```

The first command rebuilds this record from `results/recorded/` and `sources/`, and writes the tables and
Figure 3; the second confirms that the rebuilt record is identical to the committed one. The third compares
the base contrasts in the recorded rows with each pilot's own file and, given the manuscript's LaTeX
directory, confirms that every recorded number and interval appears in it as printed. It exits with status 1
if any check fails.
