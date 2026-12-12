# Shortlist expansion: does a longer candidate list help the baseline GNN? (shortlist_expansion)

No GBM, no biology re-ranker, no new data. The team package and the other folders are not changed. Same fold (0),
seed (11), queries, decoys, MOTIF layers, training recipe and Recall@20 as `../baseline_gnn/run_baseline.py`.

## How to run (from this folder, same Python environment as the baseline)

```
python step1_shortlist_sweep.py      # ~3 minutes, no GNN: how many hidden members reach each shortlist
python step2_gnn_on_shortlist.py     # ~10-20 minutes: retrains + tests the baseline GNN on 150, 200 and 300-protein lists
```

Both also work in VS Code with "Run Cells Below". Both are resumable: each fold (step 1) and each list size (step 2)
is saved to `results/` as soon as it finishes, and a re-run skips what is already there. Delete a file in `results/`
to redo that part. Step 2 needs the baseline's `../baseline_gnn/results/per_query_fold0_seed11.csv` (run
`../baseline_gnn/run_baseline.py` first). To check step 2 reproduces the baseline, put `0` in `SIZES` (0 = the baseline's own list).

## The idea in plain words

The model works in two stages. First, two simple graph rules ("vote" and "walk") pick a shortlist of about 117
proteins. Then the GNN orders that shortlist and the top 20 are the answer. A protein that misses the shortlist can
never be found, and about 37% of the hidden members miss it. So: make the shortlist better or longer, then see if the
GNN finds more.

## Results (one test run; numbers are % and each pathway counts equally)

**Step 1: hidden members that reach the shortlist.** Fold 1 was used to choose, so the test fold (0) was not used
for any choice. Fold 0 is shown here and agrees.

| How the shortlist is built | ~117 | 150 | 200 | 250 | 300 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Team rules, vote + walk (what the baseline uses) | 62.8 | 66.1 | 68.9 | 71.3 | 73.1 |
| + a third rule: direct protein interactions with the clues | 59.9 | 63.7 | 67.3 | 69.7 | 71.7 |
| Rules run on the 4 clues that fit together best (decoy guessed and dropped) | 62.5 | 65.1 | 68.3 | 70.5 | 71.9 |
| Both: rules on all 5 clues and on the best 4 | 62.7 | 65.8 | 68.9 | 71.6 | 73.2 |

- **New rules did not help.** At the same length, none beat the team's two rules. The decoy guess is right 75% of
  the time (random would be 20%), but dropping it does not help, because the walk rule already averages over the
  clues in a way that mostly ignores a clue that does not fit. "Proteins that share training pathways with the
  clues" is what the vote rule already does, so it was not added again.
- **A longer list does help coverage.** 300 proteins instead of ~117 catches about 10 points more hidden members.

**Step 2: the fine-tuned GNN on the longer lists** (retrained and tested on each length; compared query by query
with the baseline's 42.77%).

| Shortlist | Members on list | Best possible Recall@20 | GNN Recall@20 | Change vs baseline | 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline (~117) | 62.9 | 58.0 | 42.77 | | |
| Baseline list, re-run by this script | 62.9 | 58.0 | 42.81 | +0.04 | [-0.03, +0.11] |
| 150 | 66.1 | 60.3 | 42.95 | +0.18 | [-0.30, +0.67] |
| 200 | 69.0 | 62.0 | 42.76 | -0.01 | [-0.65, +0.50] |
| 300 | 73.1 | 64.2 | 42.64 | -0.12 | [-0.93, +0.54] |

**What this means:** the longer list gives the GNN up to 10 points more true members to choose from, but its top 20
barely changes. Every interval includes 0, so none of the sizes is a real improvement over the baseline. The extra
members sit low in both rules' rankings, and the GNN does not lift them above the many extra wrong proteins that come
with them. The bottleneck is the ordering (the GNN reaches 42.8% of a possible 58%), not the shortlist.

This matches the team's own record: the 256-protein list added only +0.46 points to their full system.

How the comparison works: the same 528 test queries are scored by the baseline and the new run. The difference is
averaged per pathway, then whole groups of overlapping pathways are resampled 5000 times (the team's bootstrap) to get
the 95% interval. If the interval contains 0, the change could be chance.

## Files

- `shortlist_lib.py`: the shortlist rules and the decoy guess (no hidden labels are read).
- `step1_shortlist_sweep.py`: step 1.
- `gnn_lib.py`: the team's query builder line for line, with the list length as the only change.
- `step2_gnn_on_shortlist.py`: step 2.
