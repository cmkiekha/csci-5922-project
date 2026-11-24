# P38 · Five-clue student from a seven-clue graph teacher

The untouched prespecified protocol is P38_Protocol.md. The outer evaluation is training fold 1. The nested fold is encoded in each checkpoint name. Models use seed 11 for the selector, backbone and evidence scorer, and 11, 17 and 31 for the three paired student initializations.

## Reproducing the run

Use the strict primekg-pathway-completion checkout and its Linux CPU environment with the pinned MOTIF installation. The archive supplies the new P38 source with the historical pilot helper modules used by the run. From the extracted archive root, substitute your package path in these commands.

```sh
package=/path/to/primekg-pathway-completion
python code/pilots/P38/verify_p38.py "$package" smoke
python code/pilots/P38/run_p38.py "$package" all
python code/pilots/P38/verify_p38.py "$package"
```

The default work folder is the package's cache/p38_fold1. P38_WORK overrides that path. The Linux launcher runs up to six CPU workers and stores each completed fit or preparation shard atomically. Use one launcher per work folder. To reproduce from fitting, start with a fresh work folder. With a compatible P35 excluded-fold 0–1 MOTIF checkpoint in the standard package cache, that checkpoint is reused. Its hash is in the support manifest. This is the only historical fitted component reused. Starting without that checkpoint refits it. The remaining models are fitted in this run. The reference seed is fixed across students.

Stages are `support` (nested graph fits), `examples` (teacher supervision and ordinary held-out observations), and `study` (student fits, rankings and summaries). A repeat with an existing work folder trusts its inputs and checkpoints. Any data or recipe change calls for a fresh work folder. To verify the supplied results without retraining, point P38_WORK to the extracted archive root, which contains results/ alongside models/, then run verify_p38.py with the original package path. Only load the trusted model files distributed with the research package.

## Reading the archive

- results/scores.csv and contrasts.csv contain pathway-macro rates and paired differences in percentage points. A positive difference favors the arm named first. The table includes clean inputs and four- and three-clue omission cases.
- queries.csv.gz and rankings.npz are in identical row order. Each rankings row is a full 256-candidate order. Protein indices map to original PrimeKG identifiers through protein_index.csv.gz. The first 20 are the returned answers. The current and union reference orders are repeated for pairing across student seeds.
- The five arms are current (existing 256 with frozen graph scoring), union (frozen graph scoring on the two lists combined), labels, genuine, and substitute. The last three use identical students. In queries.csv.gz, new_hits and lost_hits count recorded candidates that enter or leave the top 20 relative to current. The union size is the pool before cutoff. Pair accuracy is available for arms that score the entire union.
- per_pathway.csv.gz averages repeated draws and seeds. by_seed.csv preserves seed differences. reference_audit.csv.gz compares hard and clean hit counts with archived historical results.
- results/training_preferences.npz stores the post-exclusion candidate IDs (padding = −1), recorded membership booleans, sampled comparison indices, and averaged true/substitute-teacher preferences aligned to training_index.csv.gz. The two axes in each pair specify the preferred-direction comparison. Training extras are encoded as [draw, genuine/substitute, protein]. teacher_diagnostics.csv.gz gives the teacher results per pathway, view and extra draw. The teacher scores and paired contrasts report the comparisons by input condition.
- models/ contains nine student checkpoints (weights and loss traces) and the 21 support checkpoints. fit_manifest.csv specifies their holdouts and checksums. SHA256.json verifies each archive member except the hash manifest itself. Runtime environment, protocol hash and structural verification appear in checks.json.

The descriptive results also include hard_decomposition.csv (reference, union and student changes), hard_pathway_changes.csv (paired changes per pathway), hard_turnover.csv (raw gains and losses per seed) and named_top20_changes.csv. The named table reports every gained or displaced recorded member at the fixed hard draw 20 and student seed 11, relative to labels-only and current. A missing rank means beyond that system's first 256. These are changes in predictions against recorded membership.

admitted_members_by_rank.csv.gz is a post hoc count of recorded members entering the genuine-teacher student's 256-candidate list in four rank bands. Each row corresponds to one hard query and student seed and is paired to the current ordering. It also records whether a previous top-20 member was lost entirely and the within-list ideal Recall@20 limits.
